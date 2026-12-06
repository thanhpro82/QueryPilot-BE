from collections.abc import Callable

import httpx
from google.cloud import bigquery
from sqlglot import exp, parse
from sqlglot.errors import ParseError

from .config import settings

MIB = 1024**2
APPROVAL = 50 * MIB
LIMIT = 200 * MIB
COLUMNS = {
    "orders": {"order_id", "status", "created_at", "num_of_item"},
    "order_items": {"order_id", "product_id", "status", "created_at", "sale_price"},
    "products": {"id", "category", "brand", "retail_price", "department"},
}
NODES = (
    exp.Select,
    exp.Column,
    exp.Identifier,
    exp.From,
    exp.Table,
    exp.Count,
    exp.Star,
    exp.Alias,
    exp.Group,
    exp.Sum,
    exp.Avg,
    exp.Min,
    exp.Max,
)


def validate(sql: str) -> str:
    """Compile the supported aggregate/projection subset back to GoogleSQL."""
    try:
        statements = parse(sql, read="bigquery")
    except ParseError as exc:
        raise ValueError("Invalid SQL") from exc
    if len(statements) != 1 or type(statements[0]) is not exp.Select:
        raise ValueError("Expected one SELECT")
    tree = statements[0]
    tables = list(tree.find_all(exp.Table))
    if len(tables) != 1:
        raise ValueError("Expected one source")
    table = tables[0]
    if (table.catalog, table.db) != (
        settings().bigquery_project,
        settings().bigquery_dataset,
    ):
        raise ValueError("Source is not authorized")
    allowed = COLUMNS.get(table.name)
    if not allowed:
        raise ValueError("Unknown source")
    for node in tree.walk():
        if type(node) not in NODES:
            raise ValueError("Unsupported expression")
        if isinstance(node, exp.Column) and (
            node.name not in allowed or len(node.parts) != 1
        ):
            raise ValueError("Column is not authorized")
        if type(node) is exp.Star and type(node.parent) is not exp.Count:
            raise ValueError("Wildcard projection")
        if isinstance(node, exp.Select) and node is not tree:
            raise ValueError("Nested query")
    return tree.sql(dialect="bigquery", comments=False)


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
    def __init__(self, client: bigquery.Client, audit: Callable[[dict], None]):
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

    def run(
        self, sql: str, query_id: str, user_id: str, approved: bool = False
    ) -> dict:
        """Trusted caller supplies persisted ownership and approval for this exact SQL version."""
        event = {"query_id": query_id, "user_id": user_id}
        self.audit({**event, "status": "planning"})
        try:
            checked = validate(sql)
        except ValueError:
            self.audit({**event, "status": "blocked", "error_code": "INVALID_SQL"})
            raise
        event["sql"] = checked
        try:
            config = bigquery.QueryJobConfig(dry_run=True, use_query_cache=False)
            size = self.client.query(checked, job_config=config).total_bytes_processed
            if size is None or size < 0:
                raise RuntimeError("Missing scan estimate")
            event["estimated_bytes"] = size
            if size > LIMIT or (size >= APPROVAL and not approved):
                status = "blocked" if size > LIMIT else "awaiting_approval"
                self.audit({**event, "status": status})
                return {"status": status, "estimated_bytes": size}
            job_id = "qp_" + query_id
            event.update(
                job_id=job_id, approved_by=user_id if size >= APPROVAL else None
            )
            self.audit({**event, "status": "executing"})
            job = self.client.query(
                checked,
                job_id=job_id,
                job_config=bigquery.QueryJobConfig(maximum_bytes_billed=LIMIT),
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
