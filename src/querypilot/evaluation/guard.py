"""Bộ chặn chỉ đọc của thí nghiệm, độc lập với allowlist của luồng sản phẩm.

Thí nghiệm cần chạy SQL trên cả 7 bảng để đo tầng truy xuất, trong khi `sql_policy` hiện chỉ mở 4 bảng.
Bộ chặn này giữ đúng các nguyên tắc an toàn cốt lõi: một câu SELECT hoặc WITH, chỉ đọc kho
querypilot-data01.thelook_ecommerce_dw, không đọc cột bị chặn, kể cả qua SELECT * hoặc bí danh.
"""

from __future__ import annotations

import sqlglot
from sqlglot import exp
from sqlglot.errors import ParseError

from ..rag_retriever import BLOCKED_COLUMNS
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
    def __init__(self, code: str):
        super().__init__(code)
        self.code = code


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
