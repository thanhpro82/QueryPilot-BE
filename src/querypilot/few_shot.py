"""Feedback proposals and Admin review. Only verified examples enter retrieval."""

import logging
import math
import re
from typing import Annotated, Literal
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, ConfigDict, StrictBool
from sqlglot import exp
from starlette.concurrency import run_in_threadpool

from .admin_api import decode_cursor, encode_cursor, redact
from .admin_store import AdminStore
from .config import settings
from .rag_retriever import OpenAIEmbedder, SupabaseRagStore
from .sql_fingerprint import fingerprint
from .sql_policy import checked_tree

logger = logging.getLogger(__name__)
TABLE = "/few_shot_examples"
LIMIT = 50 * 1024**2
PUBLIC = (
    "id",
    "original_question",
    "question_vi",
    "sql_query",
    "source",
    "status",
    "is_verified",
    "feedback_withdrawn",
    "similar_example",
    "sample_rows",
    "approved_by",
    "updated_at",
)
SELECT = ",".join((*PUBLIC, "created_by", "created_at"))
PRIVATE_COLUMN = re.compile(
    r"(^|_)(id|ip|ip_address|email|phone|address|first_name|last_name|cost)($|_)",
    re.IGNORECASE,
)

# Catalogue keys describe goods and warehouses, never a customer or an order.
CATALOGUE_TABLES = {"products", "distribution_centers"}
CATALOGUE_KEYS = {"product_id", "distribution_center_id"}


def private_column(col: exp.Column) -> bool:
    if not PRIVATE_COLUMN.search(col.name) or col.name in CATALOGUE_KEYS:
        return False
    if col.name != "id":
        return True
    select = col.find_ancestor(exp.Select)
    tables = [
        t for t in select.find_all(exp.Table) if t.find_ancestor(exp.Select) is select
    ]
    if col.table:
        tables = [t for t in tables if t.alias_or_name == col.table]
    elif select.args.get("joins"):
        return True
    # t.db is empty for a CTE, whose id may come from any table.
    return not (
        len(tables) == 1 and tables[0].db and tables[0].name in CATALOGUE_TABLES
    )


def safe_sample(rows: list[dict], tree: exp.Select) -> list[dict]:
    # A raw identifier can pass through a renamed CTE column. Omit the
    # sample when we cannot safely infer the final output name.
    for select in tree.find_all(exp.Select):
        for projection in select.expressions:
            if any(
                private_column(col) and not col.find_ancestor(exp.Count)
                for col in projection.find_all(exp.Column)
            ):
                return []
    return [
        {
            key: redact(value)[:200] if isinstance(value, str) else value
            for key, value in row.items()
            # Every projected id was proven to be a catalogue key above.
            if (key == "id" or key in CATALOGUE_KEYS or not PRIVATE_COLUMN.search(key))
            and not isinstance(value, (list, dict))
        }
        for row in rows[:3]
    ]


def candidate(snap: dict, user: str, columns) -> dict | None:
    rows = (snap.get("result") or {}).get("rows")
    question = snap.get("_standalone_question")
    original = snap.get("question")
    sql = snap.get("sql")
    if (
        snap.get("status") != "completed"
        or not rows
        or not all((question, original, sql))
    ):
        return None
    sizes = [snap.get("estimated_bytes"), snap.get("_processed_bytes")]
    if not all(type(size) is int and 0 <= size < LIMIT for size in sizes):
        return None
    if any(redact(text) != text for text in (question, original, sql)):
        return None
    try:
        tree = checked_tree(sql, columns)
    except ValueError:
        return None
    tables = sorted({t.name for t in tree.find_all(exp.Table) if t.db})
    return {
        "status": "pending",
        "source": "feedback",
        "is_verified": False,
        "origin_query_id": snap["query_id"],
        "created_by": user,
        "question_vi": question,
        "original_question": original,
        "sql_query": tree.sql(dialect="bigquery", comments=False),
        "sql_hash": fingerprint(sql),
        "tables_used": tables,
        "difficulty": "medium",
        "sample_rows": safe_sample(rows, tree),
    }


class ReviewStore(AdminStore):
    def _call(self, method, path, **kwargs):
        try:
            return super()._call(method, path, **kwargs)
        except HTTPException as exc:
            raise HTTPException(503, "Kho mẫu chưa sẵn sàng.") from exc

    def duplicate(self, digest: str) -> bool:
        if self._call(
            "GET",
            TABLE,
            params={"select": "id", "sql_hash": f"eq.{digest}", "limit": "1"},
        ):
            return True
        # Existing rows from migration 003 have no fingerprint until reindexed.
        offset = 0
        while True:
            legacy = self._call(
                "GET",
                TABLE,
                params={
                    "select": "sql_query",
                    "sql_hash": "is.null",
                    "order": "id.asc",
                    "offset": str(offset),
                    "limit": "100",
                },
            )
            if any(fingerprint(r["sql_query"]) == digest for r in legacy):
                return True
            if len(legacy) < 100:
                return False
            offset += len(legacy)

    def insert(self, item: dict) -> None:
        self._call(
            "POST",
            TABLE,
            json=item,
            params={"on_conflict": "sql_hash"},
            headers={"Prefer": "resolution=ignore-duplicates,return=minimal"},
        )

    def page(self, status: str, cursor: str | None) -> dict:
        params = {
            "status": f"eq.{status}",
            "order": "created_at.desc,id.desc",
            "limit": "51",
            "select": SELECT,
        }
        if cursor is not None:
            stamp, key = decode_cursor(cursor)
            try:
                key = str(UUID(key))
            except ValueError as exc:
                raise HTTPException(422, "Con trỏ không hợp lệ.") from exc
            params["or"] = (
                f"(created_at.lt.{stamp},and(created_at.eq.{stamp},id.lt.{key}))"
            )
        rows = self._call("GET", TABLE, params=params)
        nxt = (
            encode_cursor(rows[49]["created_at"], rows[49]["id"])
            if len(rows) > 50
            else None
        )
        return {"items": self.items(rows[:50]), "next_cursor": nxt}

    def items(self, rows: list[dict]) -> list[dict]:
        emails = self.user_emails(r["created_by"] for r in rows if r.get("created_by"))
        return [
            {
                **{key: r[key] for key in PUBLIC},
                "created_by_email": emails.get(r.get("created_by")),
            }
            for r in rows
        ]

    def get(self, row_id: UUID) -> dict:
        rows = self._call("GET", TABLE, params={"id": f"eq.{row_id}", "select": SELECT})
        if not rows:
            raise HTTPException(404, "Không tìm thấy mẫu.")
        return rows[0]

    def change(self, row: dict, updates: dict) -> dict:
        # A concurrent decision or withdrawal invalidates the snapshot read before embedding.
        rows = self._call(
            "PATCH",
            TABLE,
            headers={"Prefer": "return=representation"},
            params={
                "id": "eq." + row["id"],
                "status": "eq." + row["status"],
                "updated_at": "eq." + row["updated_at"],
                "select": SELECT,
            },
            json=updates,
        )
        if not rows:
            raise conflict()
        return self.items(rows)[0]


def conflict():
    return HTTPException(
        409, "Trạng thái mẫu đã thay đổi hoặc không hợp lệ. Vui lòng tải lại."
    )


def review_store() -> ReviewStore:
    store = ReviewStore.from_settings()
    if not store:
        raise HTTPException(503, "Kho mẫu chưa sẵn sàng.")
    return store


async def propose(snap: dict, user: str, retriever) -> None:
    """Best effort after the P0 feedback is durable. Never persist suggestion vectors."""
    try:
        store = review_store()
        policy = await run_in_threadpool(store.runtime_policy)
        item = candidate(snap, user, policy.columns)
        if not item or await run_in_threadpool(store.duplicate, item["sql_hash"]):
            return
        try:
            if retriever.embedder:
                [vector] = await retriever.embedder.aembed([item["question_vi"]])
                matches = await retriever.store.match_examples(vector, 1)
                if matches:
                    example, score, _ = matches[0]
                    if math.isfinite(score):
                        item["similar_example"] = {
                            "question_vi": redact(example.question_vi),
                            "score": round(min(1, max(-1, score)), 4),
                        }
        except Exception as exc:  # noqa: BLE001 - optional similarity never gates a draft
            logger.warning("Few-shot suggestion unavailable (%s)", type(exc).__name__)
        await run_in_threadpool(store.insert, item)
    except Exception as exc:  # noqa: BLE001 - feedback was already committed
        logger.error("Could not propose feedback example (%s)", type(exc).__name__)


async def approved_vector(question: str) -> str:
    cfg = settings()
    key = cfg.embedding_key()
    if not key:
        raise HTTPException(503, "Chưa cấu hình dịch vụ embedding.")
    embedder = OpenAIEmbedder(cfg.embedding_base_url, cfg.embedding_model, key)
    try:
        [v] = await embedder.aembed([question])
        if not all(map(math.isfinite, v)) or not any(v):
            raise ValueError("Invalid vector")
        return SupabaseRagStore._vector_literal(v)
    except Exception as exc:
        raise HTTPException(503, "Chưa tạo được vector. Vui lòng thử lại.") from exc
    finally:
        await embedder.aclose()


class Switch(BaseModel):
    model_config = ConfigDict(extra="forbid")
    is_verified: StrictBool


def review_router(admin_user) -> APIRouter:
    router = APIRouter(prefix="/admin/few-shot")
    Admin = Annotated[dict, Depends(admin_user)]
    Store = Annotated[ReviewStore, Depends(review_store)]

    @router.get("")
    def listing(
        user: Admin,
        store: Store,
        status: Literal["approved", "disabled", "pending"] = "pending",
        cursor: str | None = None,
    ):
        return store.page(status, cursor)

    async def decide(store, user, row_id, before, after):
        row = await run_in_threadpool(store.get, row_id)
        if row["status"] != before:
            raise conflict()
        updates = {
            "status": after,
            "is_verified": after == "approved",
            "reviewed_by": user["id"],
        }
        if after == "approved":
            policy = await run_in_threadpool(store.runtime_policy)
            try:
                checked_tree(row["sql_query"], policy.columns)
            except ValueError as exc:
                raise HTTPException(403, "SQL không còn được phép sử dụng.") from exc
            updates["embedding"] = await approved_vector(row["question_vi"])
            updates["approved_by"] = user["id"]
        return await run_in_threadpool(store.change, row, updates)

    @router.post("/{row_id}/approve")
    async def approve(row_id: UUID, user: Admin, store: Store):
        return await decide(store, user, row_id, "pending", "approved")

    @router.post("/{row_id}/reject")
    async def reject(row_id: UUID, user: Admin, store: Store):
        return await decide(store, user, row_id, "pending", "rejected")

    @router.patch("/{row_id}")
    async def toggle(row_id: UUID, body: Switch, user: Admin, store: Store):
        if body.is_verified:
            return await decide(store, user, row_id, "disabled", "approved")
        return await decide(store, user, row_id, "approved", "disabled")

    return router
