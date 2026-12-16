"""Endpoint quản trị P0: schema, ngưỡng vận hành và nhật ký (docs/api_spec.md, mục G-01)."""

import base64
import binascii
import json
import logging
import re
from collections.abc import Awaitable, Callable
from dataclasses import dataclass
from datetime import UTC, date, datetime, time, timedelta, timezone
from typing import Annotated, Any

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    StrictBool,
    StrictStr,
    StringConstraints,
    model_validator,
)
from starlette.concurrency import run_in_threadpool

from .admin_store import (
    ROLES,
    UUID,
    AccountExists,
    AdminStore,
    AdminStoreError,
    LogFilter,
    Row,
    SettingsConflict,
)
from .alerts import clear_low_stock_cache
from .config import settings
from .sql_policy import is_policy_permitted
from .step_metrics import admin_metrics

logger = logging.getLogger(__name__)

PAGE_SIZE = 50
VIETNAM = timezone(timedelta(hours=7))  # bộ lọc ngày của nhật ký tính theo giờ Việt Nam
ISO_DATE = re.compile(r"^\d{4}-\d{2}-\d{2}$")
MAX_SETTING = 2**53 - 1
SCHEMA_ID = re.compile(r"^([A-Za-z_][A-Za-z0-9_]*)(?:\.([A-Za-z_][A-Za-z0-9_]*))?$")
CURSOR_QUERY_ID = re.compile(r"^[A-Za-z0-9_\-]{1,64}$")
EMAIL = re.compile(r"[\w.+-]+@[\w-]+(?:\.[\w-]+)+")
IPV4 = re.compile(r"\b\d{1,3}(?:\.\d{1,3}){3}\b")
DATE_TIME = (
    r"\d{4}-\d{2}-\d{2}(?:[T ]\d{2}:\d{2}(?::\d{2}(?:\.\d+)?)?(?:Z|[+-]\d{2}:?\d{2})?)?"
)
# Dãy từ 9 chữ số trở lên (có thể ngăn bằng dấu cách, chấm, gạch). Ngày giờ ISO được giữ nguyên.
LONG_NUMBER = re.compile(
    rf"(?P<date>{DATE_TIME})|(?P<num>(?<![\w.])\+?\d(?:[\s.\-]?\d){{8,}}(?![\w.]))"
)
LOG_KEYS = (
    "query_id",
    "conversation_id",
    "user_id",
    "role",
    "question",
    "sql",
    "version",
    "estimated_bytes",
    "processed_bytes",
    "status",
    "approved_by",
    "job_id",
    "error_code",
    "created_at",
)

Reindexer = Callable[[str], Awaitable[None]]


def redact_contact(text: str) -> str:
    """Che email và IPv4. Dùng cho SQL: không động vào số nguyên hay ngày hợp lệ."""
    return IPV4.sub("[ip]", EMAIL.sub("[email]", text))


def redact(text: str) -> str:
    """Che email, IPv4 và dãy từ 9 chữ số (điện thoại, thẻ, giấy tờ), giữ nguyên ngày giờ ISO."""
    text = redact_contact(text)
    return LONG_NUMBER.sub(lambda m: m.group(0) if m.group("date") else "[số]", text)


def utc_text(value: str | None) -> str | None:
    """Chuẩn hóa timestamptz của Postgres thành UTC ISO 8601 dạng ...Z."""
    if not value:
        return None
    moment = datetime.fromisoformat(value).astimezone(UTC)
    return moment.isoformat().replace("+00:00", "Z")


def now_utc() -> str:
    return utc_text(datetime.now(UTC).isoformat()) or ""


Name = Annotated[
    StrictStr, StringConstraints(strip_whitespace=True, min_length=1, max_length=200)
]
Description = Annotated[
    StrictStr, StringConstraints(strip_whitespace=True, min_length=1, max_length=2000)
]
SampleValue = Annotated[
    StrictStr, StringConstraints(strip_whitespace=True, min_length=1, max_length=200)
]
Threshold = Annotated[int, Field(strict=True, gt=0, le=MAX_SETTING)]


class _Patch(BaseModel):
    """PATCH: chỉ nhận trường đã liệt kê, trường có mặt không được null, cần ít nhất một thay đổi."""

    model_config = ConfigDict(extra="forbid")

    @model_validator(mode="after")
    def _check(self) -> "_Patch":
        present = [n for n in self.model_fields_set if n in self._mutable()]
        if not present:
            raise ValueError("Cần ít nhất một trường để cập nhật.")
        if any(getattr(self, n) is None for n in present):
            raise ValueError("Trường cập nhật không được null.")
        return self

    @classmethod
    def _mutable(cls) -> set[str]:
        return {n for n in cls.model_fields if n != "id"}

    def changes(self) -> dict[str, Any]:
        return {
            n: getattr(self, n) for n in self.model_fields_set if n in self._mutable()
        }


class SchemaPatchBody(_Patch):
    id: Annotated[StrictStr, StringConstraints(min_length=1, max_length=128)]
    business_name_vi: Name | None = None
    description_vi: Description | None = None
    sample_values: Annotated[list[SampleValue], Field(max_length=50)] | None = None
    is_allowed: StrictBool | None = None


class SettingsPatchBody(_Patch):
    hitl_threshold_bytes: Threshold | None = None
    max_bytes_billed: Threshold | None = None
    low_stock_threshold: Threshold | None = None


class CreateUserBody(BaseModel):
    model_config = ConfigDict(extra="forbid")

    email: Annotated[StrictStr, StringConstraints(strip_whitespace=True, max_length=254)]
    password: Annotated[StrictStr, StringConstraints(max_length=72)]
    role: StrictStr
    display_name: Annotated[
        StrictStr, StringConstraints(strip_whitespace=True, min_length=1, max_length=80)
    ] | None = None


ACCOUNT_EMAIL = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
MIN_PASSWORD = 8


@dataclass(frozen=True)
class AdminServices:
    store: AdminStore | None
    reindex: Reindexer | None = None


def default_services() -> AdminServices:
    store = AdminStore.from_settings()
    cfg = settings()
    reindex: Reindexer | None = None
    embedding_key = cfg.embedding_key()
    if store is not None and embedding_key:
        # Nhúng lại đúng dòng vừa sửa bằng SchemaIndexer của rag_indexer.
        from .rag_indexer import SupabaseRagWriter, SupabaseSchemaIndexer
        from .rag_retriever import OpenAIEmbedder

        indexer = SupabaseSchemaIndexer(
            SupabaseRagWriter(
                cfg.supabase_url,
                cfg.supabase_service_role_key.get_secret_value(),
                timeout=30,
            ),
            OpenAIEmbedder(cfg.embedding_base_url, cfg.embedding_model, embedding_key),
        )
        reindex = indexer.areindex
    return AdminServices(store, reindex)


def split_schema_id(schema_id: str) -> tuple[str, str | None] | None:
    match = SCHEMA_ID.match(schema_id)
    return (match.group(1), match.group(2)) if match else None


def schema_id(row: Row) -> str:
    table, column = row["table_name"], row["column_name"]
    return table if column is None else f"{table}.{column}"


def sample_strings(raw: object) -> list[str]:
    values = raw if isinstance(raw, list) else []
    out = [v.get("value") if isinstance(v, dict) else v for v in values]
    return [redact(v) for v in out if isinstance(v, str)]


def schema_item(row: Row, table_allowed: bool) -> dict[str, Any]:
    """is_allowed là quyền hiệu lực: cờ của dòng, cờ của bảng và allowlist cố định của server."""
    edited = row.get("updated_by") is not None
    return {
        "id": schema_id(row),
        "table_name": row["table_name"],
        "column_name": row["column_name"],
        "business_name_vi": row["business_name_vi"],
        "description_vi": row["description_vi"],
        "sample_values": sample_strings(row.get("sample_values")),
        "is_allowed": bool(
            row["is_allowed"]
            and table_allowed
            and is_policy_permitted(row["table_name"], row["column_name"])
        ),
        "updated_by": row.get("updated_by"),
        "updated_at": utc_text(row.get("updated_at")) if edited else None,
    }


def settings_body(values: dict[str, int]) -> dict[str, int]:
    return {
        "hitl_threshold_bytes": values["hitl_threshold_bytes"],
        "max_bytes_billed": values["max_bytes_billed"],
        "low_stock_threshold": values["low_stock_threshold"],
    }


def encode_cursor(created_at: str, query_id: str) -> str:
    raw = json.dumps({"t": created_at, "q": query_id}, separators=(",", ":"))
    return base64.urlsafe_b64encode(raw.encode()).decode().rstrip("=")


def decode_cursor(cursor: str) -> tuple[str, str]:
    try:
        data = json.loads(base64.urlsafe_b64decode(cursor + "=" * (-len(cursor) % 4)))
        created_at = datetime.fromisoformat(data["t"]).astimezone(UTC).isoformat()
        query_id = data["q"]
        if not isinstance(query_id, str) or not CURSOR_QUERY_ID.match(query_id):
            raise ValueError
    except (binascii.Error, ValueError, KeyError, TypeError) as exc:
        raise HTTPException(422, "Con trỏ phân trang không hợp lệ.") from exc
    return created_at, query_id


def vietnam_day_start(raw: str | None, label: str) -> datetime | None:
    if raw is None:
        return None
    try:
        if not ISO_DATE.match(raw):
            raise ValueError
        day = date.fromisoformat(raw)
    except ValueError as exc:
        raise HTTPException(422, f"Tham số {label} phải là ngày dạng YYYY-MM-DD.") from exc
    return datetime.combine(day, time(), VIETNAM)


def log_filter(start: str | None, end: str | None, user_id: str | None) -> LogFilter:
    """from/to là ngày theo giờ Việt Nam, gồm cả hai đầu; đổi sang [start, end) theo UTC."""
    first = vietnam_day_start(start, "from")
    last = vietnam_day_start(end, "to")
    if first is not None and last is not None and first > last:
        raise HTTPException(422, "Ngày bắt đầu (from) phải trước hoặc bằng ngày kết thúc (to).")
    if user_id is not None and not UUID.match(user_id):
        raise HTTPException(422, "Tham số user_id không hợp lệ.")
    return LogFilter(
        first.astimezone(UTC).isoformat() if first else None,
        (last + timedelta(days=1)).astimezone(UTC).isoformat() if last else None,
        user_id,
    )


def log_item(row: Row, emails: dict[str, str] | None = None) -> dict[str, Any]:
    emails = emails or {}
    item = {key: row.get(key) for key in LOG_KEYS}
    if metrics := admin_metrics(row.get("step_metrics")):
        item["step_metrics"] = metrics
    item["user_email"] = emails.get(row.get("user_id"))  # type: ignore[arg-type]
    item["approved_by_email"] = emails.get(row.get("approved_by"))  # type: ignore[arg-type]
    # sql đã được sql_policy.audit_sql thay literal bằng placeholder và che tên lạ trước khi
    # vào audit; ở đây chỉ thêm lớp che email, IP và không sửa token SQL hợp lệ.
    if isinstance(item["question"], str):
        item["question"] = redact(item["question"])
    if isinstance(item["sql"], str):
        item["sql"] = redact_contact(item["sql"])
    item["created_at"] = utc_text(row.get("created_at"))
    return item


def admin_router(
    current_user: Callable[..., Any],
    services: Callable[[], AdminServices] = default_services,
) -> APIRouter:
    router = APIRouter(prefix="/api/v1")

    def admin_user(user: Annotated[dict, Depends(current_user)]) -> dict:
        if user.get("role") != "admin":
            raise HTTPException(403, "Chỉ quản trị viên được truy cập chức năng này.")
        return user

    admin = Depends(admin_user)
    deps = Depends(services)

    def store_of(svc: AdminServices) -> AdminStore:
        if svc.store is None:
            raise HTTPException(500, "Chưa cấu hình kho cấu hình quản trị.")
        return svc.store

    @router.get("/admin/schema")
    async def get_schema(
        user: Annotated[dict, admin], svc: Annotated[AdminServices, deps]
    ):
        rows = await run_in_threadpool(store_of(svc).list_schema)
        tables = {
            r["table_name"]: bool(r["is_allowed"])
            for r in rows
            if r["column_name"] is None
        }
        return {
            "items": [schema_item(r, tables.get(r["table_name"], True)) for r in rows]
        }

    @router.patch("/admin/schema")
    async def patch_schema(
        body: SchemaPatchBody,
        user: Annotated[dict, admin],
        svc: Annotated[AdminServices, deps],
    ):
        store = store_of(svc)
        target = split_schema_id(body.id)
        current = await run_in_threadpool(store.get_schema, *target) if target else None
        if target is None or current is None:
            raise HTTPException(404, "Không tìm thấy bản ghi schema.")
        changes = body.changes()
        if changes.get("is_allowed") is True and not is_policy_permitted(*target):
            raise HTTPException(
                403,
                "Chính sách bảo mật của máy chủ không cho phép bật nguồn dữ liệu này.",
            )
        values: Row = {k: v for k, v in changes.items() if k != "sample_values"}
        if "sample_values" in changes:
            labels = {
                v.get("value"): v.get("label_vi", "")
                for v in current.get("sample_values") or []
                if isinstance(v, dict)
            }
            values["sample_values"] = [
                {"value": v, "label_vi": labels.get(v, "")}
                for v in (redact(s) for s in changes["sample_values"])
            ]
        values.update(updated_by=user["id"], updated_at=now_utc())
        saved = await run_in_threadpool(store.patch_schema, *target, values)
        if saved is None:
            raise HTTPException(404, "Không tìm thấy bản ghi schema.")
        table_row = (
            saved
            if target[1] is None
            else await run_in_threadpool(store.get_schema, target[0], None)
        )
        if svc.reindex is not None and changes.keys() & {
            "business_name_vi",
            "description_vi",
            "sample_values",
        }:
            try:
                await svc.reindex(body.id)
            except Exception as exc:  # noqa: BLE001 - đã lưu, nhúng lại chạy lại được bằng rag_indexer
                logger.warning("Re-embedding failed: %s", type(exc).__name__)
        return schema_item(saved, bool(table_row["is_allowed"]) if table_row else True)

    @router.get("/admin/settings")
    async def get_settings(
        user: Annotated[dict, admin], svc: Annotated[AdminServices, deps]
    ):
        return settings_body(await read_settings(store_of(svc)))

    async def read_settings(store: AdminStore) -> dict[str, int]:
        try:
            return await run_in_threadpool(store.read_settings)
        except AdminStoreError as exc:
            raise HTTPException(500, "Cấu hình đã lưu không hợp lệ.") from exc

    @router.patch("/admin/settings")
    async def patch_settings(
        body: SettingsPatchBody,
        user: Annotated[dict, admin],
        svc: Annotated[AdminServices, deps],
    ):
        store = store_of(svc)
        merged = {**await read_settings(store), **body.changes()}
        if merged["hitl_threshold_bytes"] > merged["max_bytes_billed"]:
            raise HTTPException(
                422,
                "Ngưỡng duyệt hitl_threshold_bytes phải nhỏ hơn hoặc bằng max_bytes_billed.",
            )
        try:
            saved = await run_in_threadpool(
                store.update_settings, body.changes(), user["id"], now_utc()
            )
        except SettingsConflict as exc:
            # Một Admin khác vừa lưu: kiểm tra lại trên cấu hình mới nhất thì không hợp lệ.
            raise HTTPException(
                422,
                "Ngưỡng duyệt hitl_threshold_bytes phải nhỏ hơn hoặc bằng max_bytes_billed.",
            ) from exc
        if "low_stock_threshold" in body.changes():
            clear_low_stock_cache()
        return settings_body(saved)

    @router.get("/admin/users")
    async def list_users(
        user: Annotated[dict, admin], svc: Annotated[AdminServices, deps]
    ):
        return {"items": await run_in_threadpool(store_of(svc).list_users)}

    @router.post("/admin/users", status_code=201)
    async def create_user(
        body: CreateUserBody,
        user: Annotated[dict, admin],
        svc: Annotated[AdminServices, deps],
    ):
        email = body.email.casefold()
        if not ACCOUNT_EMAIL.match(email):
            raise HTTPException(422, "Email không hợp lệ.")
        if len(body.password) < MIN_PASSWORD:
            raise HTTPException(422, f"Mật khẩu cần ít nhất {MIN_PASSWORD} ký tự.")
        if body.role not in ROLES:
            raise HTTPException(422, "Vai trò chỉ được là analyst hoặc admin.")
        try:
            extra = (body.display_name,) if body.display_name is not None else ()
            created = await run_in_threadpool(
                store_of(svc).create_user, email, body.password, body.role, *extra
            )
        except AccountExists as exc:
            raise HTTPException(422, "Email này đã có tài khoản.") from exc
        except ValueError as exc:
            raise HTTPException(422, "Mật khẩu chưa đủ mạnh theo cấu hình Supabase.") from exc
        logger.info("Admin %s created account with role %s", user["id"], body.role)
        return created

    @router.get("/logs")
    async def get_logs(
        user: Annotated[dict, admin],
        svc: Annotated[AdminServices, deps],
        cursor: Annotated[str | None, Query(max_length=512)] = None,
        start: Annotated[str | None, Query(alias="from", max_length=10)] = None,
        end: Annotated[str | None, Query(alias="to", max_length=10)] = None,
        user_id: Annotated[str | None, Query(max_length=36)] = None,
    ):
        filters = log_filter(start, end, user_id)
        after = decode_cursor(cursor) if cursor else None
        store = store_of(svc)
        rows = await run_in_threadpool(store.list_logs, after, PAGE_SIZE + 1, filters)
        page = rows[:PAGE_SIZE]
        next_cursor = None
        if len(rows) > PAGE_SIZE:
            last = page[-1]
            next_cursor = encode_cursor(last["created_at"], last["query_id"])
        ids = {r.get(k) for r in page for k in ("user_id", "approved_by")} - {None}
        emails = await run_in_threadpool(store.user_emails, ids) if ids else {}
        return {"items": [log_item(r, emails) for r in page], "next_cursor": next_cursor}

    from .few_shot import review_router

    router.include_router(review_router(admin_user))
    return router
