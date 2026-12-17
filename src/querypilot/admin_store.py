"""Kho cấu hình quản trị: schema_metadata, system_settings và nhật ký truy vấn qua PostgREST.

Dùng service role phía server, không bao giờ lộ ra client. Cài đặt đồng bộ để cả endpoint
(`run_in_threadpool`) lẫn `Warehouse.configured` (vốn chạy trong thread) dùng chung.
"""

from __future__ import annotations

import logging
import re
import threading
import time
from collections.abc import Collection, Iterable, Mapping
from dataclasses import dataclass
from typing import Any

import httpx
from fastapi import HTTPException

from .config import settings
from .sql_policy import PUBLIC_COLUMNS

MIB = 1024**2
DEFAULT_HITL_BYTES = 50 * MIB
DEFAULT_MAX_BYTES = 200 * MIB
DEFAULT_LOW_STOCK = 3
DEFAULT_SETTINGS: dict[str, int] = {
    "hitl_threshold_bytes": DEFAULT_HITL_BYTES,
    "max_bytes_billed": DEFAULT_MAX_BYTES,
    "low_stock_threshold": DEFAULT_LOW_STOCK,
}
SCHEMA_FIELDS = (
    "id,table_name,column_name,business_name_vi,description_vi,sample_values,"
    "is_allowed,updated_by,updated_at"
)
LOG_FIELDS = (
    "query_id,conversation_id,user_id,role,question,sql,version,estimated_bytes,"
    "processed_bytes,status,approved_by,job_id,error_code,created_at"
)
Row = dict[str, Any]
UUID = re.compile(r"^[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{12}$")
EMAIL_TTL = 600.0  # giây
_email_cache: dict[tuple[str, str], tuple[float, str | None]] = {}
_email_lock = threading.Lock()


def clear_email_cache() -> None:
    with _email_lock:
        _email_cache.clear()


@dataclass(frozen=True)
class LogFilter:
    """Bộ lọc nhật ký: start gồm, end không gồm (ISO UTC); user_id là UUID đã kiểm tra."""

    start: str | None = None
    end: str | None = None
    user_id: str | None = None


NO_FILTER = LogFilter()


class AdminStoreError(RuntimeError):
    """Dữ liệu cấu hình lưu trữ sai định dạng."""


logger = logging.getLogger(__name__)


class SettingsConflict(ValueError):
    """Cấu hình sau khi ghép có hitl_threshold_bytes > max_bytes_billed."""


class AccountExists(ValueError):
    """Email đã có tài khoản trên Supabase Auth."""


ROLES = ("analyst", "admin")


def _display_name_of(user: Row) -> str | None:
    meta = user.get("user_metadata")
    if not isinstance(meta, dict):
        return None
    for field in ("full_name", "display_name", "name"):
        raw = meta.get(field)
        if isinstance(raw, str) and raw.strip():
            return raw.strip()[:80]
    return None


def account_item(user: Row) -> Row:
    """Chỉ các trường Admin cần xem; không trả metadata khác của Supabase Auth."""
    item: Row = {
        "id": user.get("id"),
        "email": user.get("email"),
        "role": (user.get("app_metadata") or {}).get("role"),
        "created_at": user.get("created_at"),
        "last_sign_in_at": user.get("last_sign_in_at"),
    }
    display_name = _display_name_of(user)
    if display_name is not None:
        item["display_name"] = display_name
    return item


@dataclass(frozen=True)
class RuntimePolicy:
    """Giới hạn đang hiệu lực cho một lượt plan hoặc execute."""

    approval_bytes: int
    limit_bytes: int
    columns: Mapping[str, Collection[str]] | None = None
    low_stock_threshold: int = DEFAULT_LOW_STOCK


def _positive_int(value: object) -> bool:
    return isinstance(value, int) and not isinstance(value, bool) and value > 0


class AdminStore:
    def __init__(
        self,
        url: str,
        service_key: str,
        *,
        timeout: float = 15,
        transport: httpx.BaseTransport | None = None,
    ):
        self.base = url.rstrip("/") + "/rest/v1"
        self._key = service_key
        self._timeout = timeout
        self._transport = transport

    @classmethod
    def from_settings(cls) -> AdminStore | None:
        cfg = settings()
        key = cfg.supabase_service_role_key.get_secret_value()
        if not cfg.supabase_url or not key:
            return None
        return cls(cfg.supabase_url, key)

    def _call(self, method: str, path: str, **kwargs: Any) -> list[Row]:
        headers = {
            "apikey": self._key,
            "Authorization": "Bearer " + self._key,
            **kwargs.pop("headers", {}),
        }
        try:
            with httpx.Client(
                timeout=self._timeout, transport=self._transport
            ) as client:
                response = client.request(
                    method, self.base + path, headers=headers, **kwargs
                )
                response.raise_for_status()
                return response.json() if response.content else []
        except (httpx.HTTPError, ValueError) as exc:
            raise HTTPException(
                500, "Chưa thể truy cập kho cấu hình quản trị."
            ) from exc

    # --- schema_metadata -------------------------------------------------
    def list_schema(self) -> list[Row]:
        return self._call(
            "GET",
            "/schema_metadata",
            params={
                "select": SCHEMA_FIELDS,
                "order": "table_name.asc,column_name.asc.nullsfirst",
                "limit": 1000,
            },
        )

    @staticmethod
    def _schema_filter(table: str, column: str | None) -> dict[str, str]:
        return {
            "table_name": f"eq.{table}",
            "column_name": "is.null" if column is None else f"eq.{column}",
        }

    def get_schema(self, table: str, column: str | None) -> Row | None:
        rows = self._call(
            "GET",
            "/schema_metadata",
            params={"select": SCHEMA_FIELDS, **self._schema_filter(table, column)},
        )
        return rows[0] if rows else None

    def patch_schema(self, table: str, column: str | None, values: Row) -> Row | None:
        """Một PATCH một dòng nên được lưu nguyên tử."""
        rows = self._call(
            "PATCH",
            "/schema_metadata",
            params={"select": SCHEMA_FIELDS, **self._schema_filter(table, column)},
            json=values,
            headers={"Prefer": "return=representation"},
        )
        return rows[0] if rows else None

    def denied_sources(self) -> tuple[set[str], set[tuple[str, str]]]:
        rows = self._call(
            "GET",
            "/schema_metadata",
            params={
                "select": "table_name,column_name",
                "is_allowed": "eq.false",
                "limit": 1000,
            },
        )
        tables = {r["table_name"] for r in rows if r["column_name"] is None}
        columns = {
            (r["table_name"], r["column_name"])
            for r in rows
            if r["column_name"] is not None
        }
        return tables, columns

    # --- system_settings -------------------------------------------------
    def read_settings(self) -> dict[str, int]:
        rows = self._call(
            "GET",
            "/system_settings",
            params={
                "select": "key,value",
                "key": "in.(" + ",".join(DEFAULT_SETTINGS) + ")",
            },
        )
        merged = dict(DEFAULT_SETTINGS)
        for row in rows:
            if row["key"] in merged:
                if not _positive_int(row["value"]):
                    raise AdminStoreError(f"Giá trị {row['key']} không hợp lệ")
                merged[row["key"]] = row["value"]
        return merged

    def update_settings(
        self, changes: Mapping[str, int], user_id: str, now: str
    ) -> dict[str, int]:
        """Khóa, ghép, kiểm tra và ghi trong một transaction (migration 007, review 11/12).

        Hai Admin lưu cùng lúc thì lần sau xếp hàng sau lần trước và được kiểm tra trên kết quả
        của lần trước. Chưa chạy migration 007 thì từ chối ghi (503).
        """
        headers = {"apikey": self._key, "Authorization": "Bearer " + self._key}
        try:
            with httpx.Client(timeout=self._timeout, transport=self._transport) as client:
                response = client.post(
                    self.base + "/rpc/update_system_settings",
                    headers=headers,
                    json={"p_changes": dict(changes), "p_user": user_id, "p_now": now},
                )
        except httpx.HTTPError as exc:
            raise HTTPException(500, "Chưa thể truy cập kho cấu hình quản trị.") from exc
        if response.status_code == 200:
            merged = dict(DEFAULT_SETTINGS)
            for key, value in (response.json() or {}).items():
                if key in merged and _positive_int(value):
                    merged[key] = value
            return merged
        try:
            code = (response.json() or {}).get("code")
        except ValueError:
            code = None
        if code == "22023":
            raise SettingsConflict("hitl_threshold_bytes > max_bytes_billed")
        if response.status_code == 404 or code == "PGRST202":
            # Không ghi theo cách cũ: hai Admin lưu cùng lúc có thể để lại cấu hình hỏng (review 11/12).
            logger.error("update_system_settings missing; run migration 007")
            raise HTTPException(
                503, "Chưa thể lưu cấu hình: máy chủ cần cập nhật cơ sở dữ liệu (migration 007)."
            )
        raise HTTPException(500, "Chưa thể lưu cấu hình quản trị.")

    def save_settings(self, changes: Mapping[str, int], user_id: str, now: str) -> None:
        """Một POST upsert nhiều dòng là một câu lệnh nên các thay đổi được lưu nguyên tử."""
        self._call(
            "POST",
            "/system_settings",
            params={"on_conflict": "key"},
            json=[
                {"key": k, "value": v, "updated_by": user_id, "updated_at": now}
                for k, v in changes.items()
            ],
            headers={"Prefer": "resolution=merge-duplicates,return=minimal"},
        )

    # --- nhật ký ---------------------------------------------------------
    def list_logs(
        self, after: tuple[str, str] | None, limit: int, filters: LogFilter = NO_FILTER
    ) -> list[Row]:
        params: dict[str, Any] = {
            "select": LOG_FIELDS,
            "order": "created_at.desc,query_id.desc",
            "limit": limit,
        }
        bounds = []
        if filters.start is not None:
            bounds.append(f"created_at.gte.{filters.start}")
        if filters.end is not None:
            bounds.append(f"created_at.lt.{filters.end}")
        if bounds:
            params["and"] = "(" + ",".join(bounds) + ")"
        if filters.user_id is not None:
            params["user_id"] = f"eq.{filters.user_id}"
        if after is not None:
            created_at, query_id = after
            params["or"] = (
                f"(created_at.lt.{created_at},"
                f"and(created_at.eq.{created_at},query_id.lt.{query_id}))"
            )
        rows = self._call("GET", "/query_logs", params=params)
        ids = [r["query_id"] for r in rows if UUID.fullmatch(str(r.get("query_id")))]
        if not ids:
            return rows
        try:
            previews = self._call(
                "GET", "/query_previews",
                params={
                    "select": "query_id,user_id,step_metrics:snapshot->_step_metrics",
                    "query_id": "in.(" + ",".join(ids) + ")",
                },
            )
        except HTTPException:
            # The audit trail remains available when telemetry is unavailable.
            return rows
        by_owner = {
            (p["query_id"], p["user_id"]): p.get("step_metrics")
            for p in previews if p.get("query_id") and p.get("user_id")
        }
        for row in rows:
            row["step_metrics"] = by_owner.get((row.get("query_id"), row.get("user_id")))
        return rows

    # --- email tài khoản (Supabase Auth) ---------------------------------
    def user_emails(self, ids: Iterable[str]) -> dict[str, str]:
        """Email tài khoản theo user_id, tra qua Auth admin bằng service role và cache 10 phút.

        Id không phải UUID thì bỏ qua (không ghép vào URL); tra lỗi hoặc tài khoản đã xóa
        thì không có trong kết quả, để nhật ký vẫn hiện được.
        """
        auth = self.base.removesuffix("/rest/v1") + "/auth/v1/admin/users/"
        now = time.monotonic()
        found: dict[str, str] = {}
        for user_id in {i for i in ids if isinstance(i, str) and UUID.match(i)}:
            key = (auth, user_id)
            with _email_lock:
                cached = _email_cache.get(key)
            if cached is not None and cached[0] > now:
                email = cached[1]
            else:
                email = self._fetch_email(auth + user_id)
                with _email_lock:
                    _email_cache[key] = (now + EMAIL_TTL, email)
            if email:
                found[user_id] = email
        return found

    def _auth_request(self, method: str, path: str, **kwargs: Any) -> httpx.Response:
        url = self.base.removesuffix("/rest/v1") + "/auth/v1/admin" + path
        headers = {"apikey": self._key, "Authorization": "Bearer " + self._key}
        try:
            with httpx.Client(timeout=self._timeout, transport=self._transport) as client:
                return client.request(method, url, headers=headers, **kwargs)
        except httpx.HTTPError as exc:
            raise HTTPException(500, "Chưa thể truy cập dịch vụ tài khoản.") from exc

    def list_users(self) -> list[Row]:
        users: list[Row] = []
        for page in range(1, 51):  # tối đa 10.000 tài khoản
            response = self._auth_request("GET", "/users", params={"page": page, "per_page": 200})
            if response.status_code != 200:
                raise HTTPException(500, "Chưa thể đọc danh sách tài khoản.")
            batch = response.json().get("users") or []
            users += [account_item(u) for u in batch]
            if len(batch) < 200:
                break
        return sorted(users, key=lambda u: u.get("created_at") or "", reverse=True)

    def create_user(
        self, email: str, password: str, role: str, display_name: str | None = None
    ) -> Row:
        """Tạo tài khoản đã xác nhận email, vai trò đặt trong app_metadata (người dùng không tự sửa được)."""
        payload: dict[str, Any] = {
            "email": email,
            "password": password,
            "email_confirm": True,
            "app_metadata": {"role": role},
        }
        if display_name:
            payload["user_metadata"] = {"full_name": display_name}
        response = self._auth_request("POST", "/users", json=payload)
        if response.status_code in (200, 201):
            return account_item(response.json())
        try:
            detail = response.json()
        except ValueError:
            detail = {}
        code = str(detail.get("error_code") or detail.get("code") or "")
        text = str(detail.get("msg") or detail.get("message") or "").casefold()
        if code == "email_exists" or "already" in text:
            raise AccountExists(email)
        if code == "weak_password" or "password" in text:
            raise ValueError("weak_password")
        raise HTTPException(500, "Chưa thể tạo tài khoản.")

    def _fetch_email(self, url: str) -> str | None:
        headers = {"apikey": self._key, "Authorization": "Bearer " + self._key}
        try:
            with httpx.Client(timeout=self._timeout, transport=self._transport) as client:
                response = client.get(url, headers=headers)
            if response.status_code != 200:
                return None
            email = response.json().get("email")
        except (httpx.HTTPError, ValueError, AttributeError):
            return None
        return email if isinstance(email, str) and email else None

    # --- chính sách đang hiệu lực ---------------------------------------
    def runtime_policy(self) -> RuntimePolicy:
        values = self.read_settings()
        denied_tables, denied_columns = self.denied_sources()
        columns = {
            table: {c for c in cols if (table, c) not in denied_columns}
            for table, cols in PUBLIC_COLUMNS.items()
            if table not in denied_tables
        }
        hitl, limit = values["hitl_threshold_bytes"], values["max_bytes_billed"]
        if hitl > limit:
            # Cấu hình hỏng (ví dụ ghi trước migration 007) không được làm hỏng mọi lượt hỏi:
            # Warehouse từ chối ngưỡng duyệt lớn hơn trần, nên hạ ngưỡng duyệt về bằng trần.
            logger.error("Invalid settings: hitl_threshold_bytes > max_bytes_billed; clamping")
            hitl = limit
        return RuntimePolicy(hitl, limit, columns, values["low_stock_threshold"])


def load_runtime_policy() -> RuntimePolicy:
    """Chính sách cho lượt plan/execute kế tiếp. Chưa cấu hình Supabase thì dùng mặc định."""
    store = AdminStore.from_settings()
    if store is None:
        return RuntimePolicy(DEFAULT_HITL_BYTES, DEFAULT_MAX_BYTES, None)
    return store.runtime_policy()
