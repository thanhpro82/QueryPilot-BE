"""Bộ chặn chỉ đọc của thí nghiệm, độc lập với allowlist của luồng sản phẩm.

Thí nghiệm cần chạy SQL trên cả 7 bảng để đo tầng truy xuất, trong khi `sql_policy` hiện chỉ mở 4 bảng.
Bộ chặn này giữ đúng các nguyên tắc an toàn cốt lõi: một câu SELECT hoặc WITH, chỉ đọc kho
querypilot-data01.thelook_ecommerce_dw, không đọc cột bị chặn, kể cả qua SELECT * hoặc bí danh.

Đáp án chuẩn và SQL của prompt sản phẩm dùng `execute`: đúng `sql_policy` và quyền bảng, cột đang cấu
hình. Mọi lượt chạy đều qua `submit`, áp ngưỡng duyệt và trần quét Admin đang cấu hình.
"""

from __future__ import annotations

from collections.abc import Collection, Mapping

import sqlglot
from google.cloud import bigquery
from sqlglot import exp
from sqlglot.errors import ParseError

from ..admin_store import RuntimePolicy, load_runtime_policy
from ..rag_retriever import BLOCKED_COLUMNS
from ..sql_policy import InvalidQuery, PolicyDenied, checked_tree
from .scoring import sql_references

WRITE_NODES = (
    exp.Insert,
    exp.Update,
    exp.Delete,
    exp.Merge,
    exp.Drop,
    exp.Create,
    exp.Alter,
    exp.TruncateTable,
    exp.Grant,
    exp.Command,
    exp.Transaction,
)


class GuardError(ValueError):
    def __init__(self, code: str, reason: str = ""):
        super().__init__(f"{code}: {reason}" if reason else code)
        self.code = code
        self.reason = reason


def authorize(sql: str, columns: Mapping[str, Collection[str]] | None = None) -> str:
    """Bộ kiểm tra của sản phẩm. columns là quyền bảng, cột Admin đang cấu hình."""
    try:
        return checked_tree(sql, columns).sql(dialect="bigquery", comments=False)
    except (PolicyDenied, InvalidQuery) as error:
        raise GuardError("POLICY", str(error)) from error


def execute(
    client: bigquery.Client, sql: str, policy: RuntimePolicy, *, approve_large: bool
) -> tuple[int, bigquery.QueryJob]:
    """Không tạo job thực thi khi SQL bị từ chối, vượt trần hoặc cần duyệt mà chưa duyệt."""
    return submit(client, authorize(sql, policy.columns), policy, approve_large=approve_large)


def submit(
    client: bigquery.Client, checked: str, policy: RuntimePolicy, *, approve_large: bool
) -> tuple[int, bigquery.QueryJob]:
    """Dry-run rồi áp ngưỡng duyệt và trần quét đang cấu hình cho SQL đã qua bộ chặn."""
    size = client.query(
        checked, job_config=bigquery.QueryJobConfig(dry_run=True, use_query_cache=False)
    ).total_bytes_processed
    if size is None:
        raise GuardError("NO_ESTIMATE", "không ước tính được dung lượng quét")
    if size > policy.limit_bytes:
        raise GuardError("COST_LIMIT", f"{size} byte, trần {policy.limit_bytes}")
    if size >= policy.approval_bytes and not approve_large:
        raise GuardError("NEEDS_APPROVAL", f"{size} byte, ngưỡng {policy.approval_bytes}")
    return size, client.query(
        checked,
        job_config=bigquery.QueryJobConfig(
            maximum_bytes_billed=policy.limit_bytes, job_timeout_ms=60000
        ),
    )


def configured_policy() -> RuntimePolicy:
    """Chính sách Admin đang cấu hình. Không đọc được thì dừng, không dùng ngưỡng mặc định."""
    policy = load_runtime_policy()
    if policy.columns is None:
        raise SystemExit("Thiếu cấu hình Supabase nên không biết quyền và giới hạn hiện hành")
    return policy


def check_readonly(sql: str, *, project: str, dataset: str, schema: dict) -> str:
    try:
        statements = [
            s for s in sqlglot.parse(sql, dialect="bigquery") if s is not None
        ]
    except ParseError as error:
        raise GuardError("SYNTAX") from error
    if len(statements) != 1:
        raise GuardError("MULTI_STATEMENT")
    tree = statements[0]
    if not isinstance(tree, exp.Query):
        raise GuardError("NOT_SELECT")
    if any(tree.find_all(*WRITE_NODES)):
        raise GuardError("NOT_SELECT")
    cte_names = {cte.alias_or_name for cte in tree.find_all(exp.CTE)}
    for table in tree.find_all(exp.Table):
        if table.name in cte_names and not table.db:
            continue
        if table.catalog != project or table.db != dataset:
            raise GuardError("SOURCE")
        if table.name.upper() in {"INFORMATION_SCHEMA", "__TABLES__"}:
            raise GuardError("SOURCE")
    try:
        _, columns = sql_references(sql, schema)
    except Exception as error:
        raise GuardError("UNRESOLVED") from error
    if columns & BLOCKED_COLUMNS:
        raise GuardError("BLOCKED_COLUMN")
    return tree.sql(dialect="bigquery", comments=False)
