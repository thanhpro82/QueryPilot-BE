"""Kho cấu hình quản trị: schema_metadata, system_settings và nhật ký truy vấn qua PostgREST.

Dùng service role phía server, không bao giờ lộ ra client. Cài đặt đồng bộ để cả endpoint
(`run_in_threadpool`) lẫn `Warehouse.configured` (vốn chạy trong thread) dùng chung.
"""

from __future__ import annotations

from collections.abc import Collection, Mapping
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


class AdminStoreError(RuntimeError):
    """Dữ liệu cấu hình lưu trữ sai định dạng."""


@dataclass(frozen=True)
class RuntimePolicy:
    """Giới hạn đang hiệu lực cho một lượt plan hoặc execute."""

    approval_bytes: int
    limit_bytes: int
    columns: Mapping[str, Collection[str]] | None = None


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
    def list_logs(self, after: tuple[str, str] | None, limit: int) -> list[Row]:
        params: dict[str, Any] = {
            "select": LOG_FIELDS,
            "order": "created_at.desc,query_id.desc",
            "limit": limit,
        }
        if after is not None:
            created_at, query_id = after
            params["or"] = (
                f"(created_at.lt.{created_at},"
                f"and(created_at.eq.{created_at},query_id.lt.{query_id}))"
            )
        return self._call("GET", "/query_logs", params=params)

    # --- chính sách đang hiệu lực ---------------------------------------
    def runtime_policy(self) -> RuntimePolicy:
        values = self.read_settings()
        denied_tables, denied_columns = self.denied_sources()
        columns = {
            table: {c for c in cols if (table, c) not in denied_columns}
            for table, cols in PUBLIC_COLUMNS.items()
            if table not in denied_tables
        }
        return RuntimePolicy(
            values["hitl_threshold_bytes"], values["max_bytes_billed"], columns
        )


def load_runtime_policy() -> RuntimePolicy:
    """Chính sách cho lượt plan/execute kế tiếp. Chưa cấu hình Supabase thì dùng mặc định."""
    store = AdminStore.from_settings()
    if store is None:
        return RuntimePolicy(DEFAULT_HITL_BYTES, DEFAULT_MAX_BYTES, None)
    return store.runtime_policy()
