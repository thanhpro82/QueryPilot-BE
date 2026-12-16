import logging
from typing import Any

import httpx
from fastapi import HTTPException

from .config import settings

Snapshot = dict[str, Any]
logger = logging.getLogger(__name__)


class PreviewStore:
    async def request(
        self, method: str, params: dict, *, prefer: str | None = None, **kwargs
    ):
        cfg = settings()
        key = cfg.supabase_service_role_key.get_secret_value()
        if not cfg.supabase_url or not key:
            raise HTTPException(500, "Chưa cấu hình kho lưu bản xem trước.")
        headers = {"apikey": key, "Authorization": "Bearer " + key}
        if prefer is not None:
            headers["Prefer"] = prefer
        try:
            async with httpx.AsyncClient(timeout=15) as client:
                response = await client.request(
                    method,
                    cfg.supabase_url.rstrip("/") + "/rest/v1/query_previews",
                    params=params,
                    headers=headers,
                    **kwargs,
                )
                response.raise_for_status()
                return response
        except httpx.HTTPError as exc:
            raise HTTPException(
                500, "Chưa thể truy cập kho lưu bản xem trước."
            ) from exc

    async def create(self, user: str, snap: Snapshot) -> None:
        await self.request(
            "POST",
            {},
            json={
                "query_id": snap["query_id"],
                "conversation_id": snap["conversation_id"],
                "user_id": user,
                "snapshot": snap,
            },
        )

    async def save(self, user: str, snap: Snapshot) -> None:
        revision = {"generating_sql": 2}.get(snap["status"], 3)
        await self.request(
            "PATCH",
            {
                "user_id": f"eq.{user}",
                "query_id": f"eq.{snap['query_id']}",
                "revision": f"lt.{revision}",
            },
            json={"snapshot": snap, "revision": revision},
        )

    async def get(self, user: str, qid: str) -> Snapshot | None:
        result = await self.request(
            "GET",
            {
                "user_id": f"eq.{user}",
                "query_id": f"eq.{qid}",
                "select": "snapshot,created_at,revision",
            },
        )
        rows = result.json()
        if not rows:
            return None
        row = rows[0]
        snap = {**row["snapshot"], "_created_at": row["created_at"]}
        if "revision" in row:
            snap["_revision"] = row["revision"]
        if snap.get("_audit_pending") and "revision" in row:
            # Kích hoạt lại trigger 008, không gửi lại dữ liệu hay tăng ID SSE.
            try:
                await self.request(
                    "PATCH",
                    {
                        "user_id": f"eq.{user}",
                        "query_id": f"eq.{qid}",
                        "revision": f"eq.{row['revision']}",
                        "snapshot->>_audit_pending": "eq.true",
                    },
                    json={"revision": row["revision"]},
                )
            except HTTPException:
                logger.warning("Audit repair still pending for %s", qid)
            snap.pop("_audit_pending")
        return snap

    async def transition(self, user: str, current: Snapshot, updated: Snapshot) -> bool:
        """On success, pass the committed revision to the next worker via updated."""
        params = {
            "user_id": f"eq.{user}",
            "query_id": f"eq.{current['query_id']}",
            "snapshot->>status": f"eq.{current['status']}",
            "snapshot->>version": f"eq.{current['version']}",
            "select": "query_id",
        }
        if "_revision" in current:
            params["revision"] = f"eq.{current['_revision']}"
        if current["status"] == "executing":
            params["snapshot->>_job_id"] = f"eq.{current['_job_id']}"
            # Phục hồi lượt kẹt đổi _executing_at; so khớp để worker cũ và người phục hồi không ghi đè nhau.
            started = current.get("_executing_at")
            params["snapshot->>_executing_at"] = f"eq.{started}" if started else "is.null"
        next_revision = int(current.get("_revision", 3)) + 1
        result = await self.request(
            "PATCH",
            params,
            prefer="return=representation",
            json={
                "snapshot": {
                    k: v
                    for k, v in updated.items()
                    if k not in {"_created_at", "_revision"}
                },
                "revision": next_revision,
            },
        )
        if not result.json():
            return False
        updated["_revision"] = next_revision
        return True

    async def history(self, user: str, conversation: str) -> list[Snapshot]:
        result = await self.request(
            "GET",
            {
                "user_id": f"eq.{user}",
                "conversation_id": f"eq.{conversation}",
                "select": "snapshot",
                "order": "created_at.desc,query_id.desc",
                "limit": 10,
            },
        )
        return [row["snapshot"] for row in reversed(result.json())]

    async def list_conversations(self, user: str) -> list[dict[str, str]]:
        page_size = 500
        offset = 0
        grouped: dict[str, tuple[str, str]] = {}
        while True:
            result = await self.request(
                "GET",
                {
                    "user_id": f"eq.{user}",
                    "select": "conversation_id,question:snapshot->>question,created_at",
                    "order": "created_at.asc,query_id.asc",
                    "limit": page_size,
                    "offset": offset,
                },
            )
            rows = result.json()
            for row in rows:
                cid = row["conversation_id"]
                created_at = row.get("created_at") or ""
                if cid not in grouped:
                    question = (
                        row.get("question")
                        or (row.get("snapshot") or {}).get("question")
                        or ""
                    )
                    title = question.strip()[:80] or "Hội thoại"
                    grouped[cid] = (title, created_at)
                else:
                    title, prev_ts = grouped[cid]
                    grouped[cid] = (title, max(prev_ts, created_at))
            if len(rows) < page_size:
                break
            offset += page_size
        ordered = sorted(grouped.items(), key=lambda item: item[1][1], reverse=True)
        return [{"id": cid, "title": title} for cid, (title, _) in ordered]

    async def conversation_turns(self, user: str, conversation: str) -> list[Snapshot]:
        page_size = 200
        offset = 0
        turns: list[Snapshot] = []
        while True:
            result = await self.request(
                "GET",
                {
                    "user_id": f"eq.{user}",
                    "conversation_id": f"eq.{conversation}",
                    "select": "snapshot,created_at,revision",
                    "order": "created_at.asc,query_id.asc",
                    "limit": page_size,
                    "offset": offset,
                },
            )
            rows = result.json()
            for row in rows:
                snap = {**row["snapshot"], "_created_at": row["created_at"]}
                if "revision" in row:
                    snap["_revision"] = row["revision"]
                turns.append(snap)
            if len(rows) < page_size:
                break
            offset += page_size
        return turns
