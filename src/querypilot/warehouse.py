from collections.abc import Callable
from dataclasses import dataclass
from typing import Literal

import httpx
from google.cloud import bigquery

from .config import settings
from .sql_policy import InvalidQuery, PolicyDenied, audit_sql, checked_tree, validate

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
APPROVAL = 50 * MIB
LIMIT = 200 * MIB


@dataclass(frozen=True)
class ScanPreview:
    status: Literal["ready", "awaiting_approval", "blocked"]
    sql: str | None = None
    estimated_bytes: int | None = None
    error_code: str | None = None


def write_audit(event: dict) -> None:
    cfg = settings()
    key = cfg.supabase_service_role_key.get_secret_value()
    if not key or not cfg.supabase_url:
        raise RuntimeError("Audit configuration missing")
    httpx.post(
        cfg.supabase_url.rstrip("/") + "/rest/v1/query_audit_events",
        json=event,
        headers={"apikey": key, "Authorization": "Bearer " + key},
        timeout=5,
    ).raise_for_status()


class Warehouse:
    def __init__(
        self,
        client: bigquery.Client,
        audit: Callable[[dict], None],
        *,
        approval_bytes: int = APPROVAL,
        limit_bytes: int = LIMIT,
    ):
        if not 0 < approval_bytes <= limit_bytes:
            raise ValueError("Invalid warehouse scan thresholds")
        self.approval_bytes = approval_bytes
        self.limit_bytes = limit_bytes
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
        return cls(client, write_audit)

    def _assess(self, sql: str, event: dict) -> ScanPreview:
        self.audit({**event, "status": "planning"})
        try:
            tree = checked_tree(sql)
        except InvalidQuery:
            return ScanPreview("blocked", error_code="INVALID_REQUEST")
        except PolicyDenied:
            return ScanPreview("blocked", error_code="ACCESS_DENIED")
        checked = tree.sql(dialect="bigquery", comments=False)
        event["sql"] = audit_sql(tree)
        try:
            config = bigquery.QueryJobConfig(dry_run=True, use_query_cache=False)
            size = self.client.query(checked, job_config=config).total_bytes_processed
            if type(size) is not int or size < 0:
                raise RuntimeError("Missing scan estimate")
        except Exception:
            self.audit({**event, "status": "failed", "error_code": "INTERNAL_ERROR"})
            raise
        event["estimated_bytes"] = size
        if size > self.limit_bytes:
            return ScanPreview("blocked", estimated_bytes=size, error_code="COST_LIMIT")
        status = "awaiting_approval" if size >= self.approval_bytes else "ready"
        return ScanPreview(status, checked, size)

    def _record_decision(self, event: dict, preview: ScanPreview) -> None:
        self.audit(
            {**event, "status": preview.status, "error_code": preview.error_code}
        )

    def preview(self, sql: str, query_id: str, user_id: str) -> ScanPreview:
        """Validate and estimate. This entry point never submits an execution job."""
        event = {"query_id": query_id, "user_id": user_id}
        preview = self._assess(sql, event)
        self._record_decision(event, preview)
        return preview

    def run(
        self, sql: str, query_id: str, user_id: str, approved: bool = False
    ) -> dict:
        """Trusted caller supplies persisted ownership and approval for this exact SQL version."""
        event = {"query_id": query_id, "user_id": user_id}
        preview = self._assess(sql, event)
        if preview.status == "blocked" or (
            preview.status == "awaiting_approval" and not approved
        ):
            self._record_decision(event, preview)
            if preview.error_code == "ACCESS_DENIED":
                raise PolicyDenied("SQL is not authorized")
            if preview.error_code == "INVALID_REQUEST":
                raise InvalidQuery("Invalid GoogleSQL syntax")
            return {
                "status": preview.status,
                "estimated_bytes": preview.estimated_bytes,
            }
        try:
            job_id = "qp_" + query_id
            event.update(
                job_id=job_id,
                approved_by=user_id if preview.status == "awaiting_approval" else None,
            )
            self.audit({**event, "status": "executing"})
            job = self.client.query(
                preview.sql,
                job_id=job_id,
                job_config=bigquery.QueryJobConfig(
                    maximum_bytes_billed=self.limit_bytes
                ),
            )
            rows = [dict(row) for row in job.result()]
            self.audit(
                {
                    **event,
                    "status": "completed",
                    "processed_bytes": job.total_bytes_processed,
                }
            )
            return {"status": "completed", "rows": rows}
        except Exception:
            self.audit({**event, "status": "failed", "error_code": "QUERY_FAILED"})
            raise
