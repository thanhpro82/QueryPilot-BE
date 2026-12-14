import json
import logging
from collections.abc import Callable, Collection, Mapping
from dataclasses import dataclass
from datetime import date, time
from decimal import Decimal
from itertools import islice
from math import isfinite
from typing import Literal

import httpx
from google.api_core.exceptions import (
    BadRequest,
    Conflict,
    NotFound,
    RetryError,
    ServerError,
)
from google.api_core.retry import if_transient_error
from google.cloud import bigquery
from requests.exceptions import Timeout

from .admin_store import DEFAULT_HITL_BYTES, DEFAULT_MAX_BYTES, load_runtime_policy
from .block_reasons import UNSUPPORTED, cost_message, message_for
from .config import settings
from .sql_policy import (
    InvalidQuery,
    PolicyDenied,
    audit_denied_sql,
    audit_sql,
    checked_tree,
    validate,
)
from .sql_repair import STRUCTURE, SYNTAX, dry_run_hint

logger = logging.getLogger(__name__)

__all__ = [
    "APPROVAL",
    "LIMIT",
    "MIB",
    "ScanPreview",
    "Warehouse",
    "validate",
    "write_audit",
]

MIB = 1024**2
APPROVAL = DEFAULT_HITL_BYTES
LIMIT = DEFAULT_MAX_BYTES
RESULT_LIMIT = 1000
MAX_SAFE_INTEGER = 2**53 - 1


class JobOutcomeUnknown(RuntimeError):
    """BigQuery có thể đã nhận job, chỉ được phục hồi theo ID đã lưu."""


def _uncertain(exc: Exception) -> bool:
    return isinstance(
        exc, (TimeoutError, ConnectionError, Timeout, RetryError, ServerError)
    ) or if_transient_error(exc)


def result_cell(value: object) -> str | int | float | bool | None:
    if isinstance(value, (date, time)):
        return value.isoformat()
    if isinstance(value, Decimal) or (
        isinstance(value, int) and not isinstance(value, bool) and abs(value) > MAX_SAFE_INTEGER
    ):
        return str(value)
    if isinstance(value, float) and not isfinite(value):
        return None
    if value is None or isinstance(value, (str, int, float, bool)):
        return value
    if isinstance(value, (list, dict, tuple)):
        return json.dumps(value, ensure_ascii=False, default=str)
    return str(value)


@dataclass(frozen=True)
class ScanPreview:
    status: Literal["ready", "awaiting_approval", "blocked"]
    sql: str | None = None
    estimated_bytes: int | None = None
    error_code: str | None = None
    message: str | None = None  # Lời báo chặn cho người dùng (block_reasons)
    kind: str | None = None
    repair_hint: str | None = None


def write_audit(event: dict) -> None:
    cfg = settings()
    key = cfg.supabase_service_role_key.get_secret_value()
    if not key or not cfg.supabase_url:
        raise RuntimeError("Audit configuration missing")
    httpx.post(
        cfg.supabase_url.rstrip("/") + "/rest/v1/query_audit_events",
        json=event,
        headers={"apikey": key, "Authorization": "Bearer " + key},
        timeout=15,
    ).raise_for_status()


class Warehouse:
    def __init__(
        self,
        client: bigquery.Client,
        audit: Callable[[dict], None],
        *,
        approval_bytes: int = APPROVAL,
        limit_bytes: int = LIMIT,
        allowed_columns: Mapping[str, Collection[str]] | None = None,
    ):
        if not 0 < approval_bytes <= limit_bytes:
            raise ValueError("Invalid warehouse scan thresholds")
        self.approval_bytes = approval_bytes
        self.limit_bytes = limit_bytes
        self.allowed_columns = allowed_columns
        self.client = client
        self.audit = audit

    @classmethod
    def configured(cls):
        cfg = settings()
        if cfg.google_application_credentials:
            client = bigquery.Client.from_service_account_json(
                cfg.google_application_credentials, project=cfg.bigquery_project
            )
        else:
            client = bigquery.Client(project=cfg.bigquery_project)
        # Đọc ngưỡng và quyền schema do Admin chỉnh, áp cho đúng lượt plan hoặc execute này.
        policy = load_runtime_policy()
        return cls(
            client,
            write_audit,
            approval_bytes=policy.approval_bytes,
            limit_bytes=policy.limit_bytes,
            allowed_columns=policy.columns,
        )

    def _assess(self, sql: str, event: dict, *, generated: bool = False) -> ScanPreview:
        self.audit({**event, "status": "planning"})
        try:
            tree = checked_tree(sql, self.allowed_columns)
        except InvalidQuery:
            return ScanPreview(
                "blocked",
                error_code="INVALID_REQUEST",
                message=message_for(UNSUPPORTED),
                kind=UNSUPPORTED,
                repair_hint=SYNTAX if generated else None,
            )
        except PolicyDenied as exc:
            # Log chỉ ghi lý do của luật; nhật ký ghi SQL đã che literal và tên lạ (#45).
            event["sql"] = audit_denied_sql(sql)
            logger.warning("SQL policy denied (%s): %s", exc.kind, exc)
            return ScanPreview(
                "blocked",
                error_code="ACCESS_DENIED",
                message=message_for(exc.kind),
                kind=exc.kind,
                repair_hint=STRUCTURE if generated and exc.kind == UNSUPPORTED else None,
            )
        checked = tree.sql(dialect="bigquery", comments=False)
        event["sql"] = audit_sql(tree)
        try:
            config = bigquery.QueryJobConfig(dry_run=True, use_query_cache=False)
            size = self.client.query(
                checked, job_config=config, timeout=15
            ).total_bytes_processed
            if type(size) is not int or size < 0:
                raise RuntimeError("Missing scan estimate")
        except BadRequest as exc:
            if generated and (hint := dry_run_hint(exc)):
                return ScanPreview(
                    "blocked", error_code="INVALID_REQUEST",
                    message=message_for(UNSUPPORTED), kind=UNSUPPORTED, repair_hint=hint,
                )
            self.audit({**event, "status": "failed", "error_code": "INTERNAL_ERROR"})
            raise
        except Exception:
            self.audit({**event, "status": "failed", "error_code": "INTERNAL_ERROR"})
            raise
        event["estimated_bytes"] = size
        if size > self.limit_bytes:
            return ScanPreview(
                "blocked",
                estimated_bytes=size,
                error_code="COST_LIMIT",
                message=cost_message(size, self.limit_bytes),
            )
        status = "awaiting_approval" if size >= self.approval_bytes else "ready"
        return ScanPreview(status, checked, size)

    def _record_decision(self, event: dict, preview: ScanPreview) -> None:
        self.audit(
            {**event, "status": preview.status, "error_code": preview.error_code}
        )

    def preview(
        self, sql: str, query_id: str, user_id: str, *, generated: bool = False
    ) -> ScanPreview:
        """Validate and estimate. This entry point never submits an execution job."""
        event = {"query_id": query_id, "user_id": user_id}
        preview = self._assess(sql, event, generated=generated)
        # LangGraph owns the final decision while this draft is repairable.
        if not preview.repair_hint:
            self._record_decision(event, preview)
        return preview

    def run(
        self,
        sql: str,
        query_id: str,
        user_id: str,
        approved: bool = False,
        *,
        job_id: str | None = None,
        recover: bool = False,
        estimated_bytes: int | None = None,
    ) -> dict:
        """Trusted caller supplies persisted ownership and approval for this exact SQL version.

        recover=True (phục hồi lượt kẹt): nếu job đã có trên BigQuery thì chỉ kiểm tra lại quyền
        bằng luật tĩnh rồi đọc kết quả job cũ, không dry-run và không hỏi duyệt lại (review 11/12).
        """
        event = {"query_id": query_id, "user_id": user_id}
        if recover and job_id:
            existing = self._existing_job(job_id)
            if existing is not None:
                tree = checked_tree(sql, self.allowed_columns)  # quyền bị thu hồi thì vẫn chặn
                event.update(
                    job_id=job_id,
                    sql=audit_sql(tree),
                    estimated_bytes=estimated_bytes,
                    approved_by=user_id if approved else None,
                )
                return self._collect(existing, event)
        preview = self._assess(sql, event)
        if preview.status == "blocked" or (
            preview.status == "awaiting_approval" and not approved
        ):
            self._record_decision(event, preview)
            if preview.error_code == "ACCESS_DENIED":
                raise PolicyDenied("SQL is not authorized", preview.kind or UNSUPPORTED)
            if preview.error_code == "INVALID_REQUEST":
                raise InvalidQuery("Invalid GoogleSQL syntax")
            return {
                "status": preview.status,
                "estimated_bytes": preview.estimated_bytes,
                "message": preview.message,
            }
        job_id = job_id or "qp_" + query_id
        event.update(job_id=job_id, approved_by=user_id if approved else None)
        # Lỗi audit ở đây xảy ra trước khi gửi, không được kích hoạt phục hồi job.
        try:
            self.audit({**event, "status": "executing"})
        except Exception:
            self._audit_after({**event, "status": "failed", "error_code": "QUERY_FAILED"})
            raise
        try:
            try:
                job = self.client.query(
                    preview.sql,
                    job_id=job_id,
                    job_config=bigquery.QueryJobConfig(
                        maximum_bytes_billed=self.limit_bytes, job_timeout_ms=60000
                    ),
                    timeout=15,
                    job_retry=None,
                )
            except Conflict:
                # Job đã gửi ở lần trước (worker chết hoặc không lưu được kết quả): đọc lại, không chạy lần hai.
                job = self.client.get_job(job_id)
        except Exception as exc:
            if _uncertain(exc):
                raise JobOutcomeUnknown(job_id) from exc
            self._audit_after({**event, "status": "failed", "error_code": "QUERY_FAILED"})
            raise
        return self._collect(job, event)

    def _existing_job(self, job_id: str):
        try:
            return self.client.get_job(job_id, timeout=15)
        except NotFound:
            return None

    def _collect(self, job, event: dict) -> dict:
        try:
            result = job.result(
                max_results=RESULT_LIMIT + 1, timeout=65, job_retry=None
            )
            rows = [
                {name: result_cell(value) for name, value in dict(row).items()}
                for row in islice(result, RESULT_LIMIT + 1)
            ]
        except Exception as exc:
            if _uncertain(exc) and not isinstance(getattr(job, "error_result", None), dict):
                raise JobOutcomeUnknown(event["job_id"]) from exc
            self._audit_after({**event, "status": "failed", "error_code": "QUERY_FAILED"})
            raise
        columns = [field.name for field in getattr(result, "schema", ())]
        if rows and not columns:
            columns = list(rows[0])
        self._audit_after(
            {**event, "status": "completed", "processed_bytes": job.total_bytes_processed}
        )
        return {
            "status": "completed",
            "processed_bytes": job.total_bytes_processed,
            "columns": columns,
            "rows": rows[:RESULT_LIMIT],
            "truncated": len(rows) > RESULT_LIMIT,
        }

    def _audit_after(self, event: dict) -> None:
        """Nhật ký sau khi BigQuery đã chạy không được đổi kết quả đã có (review 11/12 P1).

        Thử ghi 2 lần. Trigger 008 ghi bù sự kiện thiếu khi lưu snapshot cuối.
        """
        for attempt in range(2):
            try:
                self.audit(event)
                return
            except Exception as exc:  # noqa: BLE001 - kết quả truy vấn quan trọng hơn dòng nhật ký
                if attempt:
                    logger.error(
                        "Audit write failed for %s/%s (%s): %s",
                        event.get("query_id"),
                        event.get("job_id"),
                        event.get("status"),
                        type(exc).__name__,
                    )
