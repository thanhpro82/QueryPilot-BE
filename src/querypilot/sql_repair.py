"""Preflight for sharing a failed SQL draft with the model. Never authorizes execution."""

import re
from collections.abc import Collection, Mapping

from google.api_core.exceptions import BadRequest
from sqlglot import exp, parse, tokenize
from sqlglot.errors import ParseError, TokenError

from .block_reasons import DISABLED, EVENT_DETAIL, SENSITIVE, SENSITIVE_COLUMNS, WRITE
from .config import settings
from .sql_policy import PUBLIC_COLUMNS, PolicyDenied, _check_event_column

MAX_RETRIES = 2
SYNTAX = "Sai cú pháp GoogleSQL. Kiểm tra dấu ngoặc, CASE, BETWEEN và LIMIT."
STRUCTURE = (
    "Kiểm tra bảng, tên cột và bí danh theo schema. Không dùng SELECT * hoặc USING. "
    "Dùng JOIN với ON rõ ràng và định danh cột theo bảng."
)
_WRITE = re.compile(
    r"\b(?:insert|update|delete|merge|create|drop|alter|truncate|execute|call|grant|revoke|export|load|replace\s+table)\b",
    re.IGNORECASE,
)


def dry_run_hint(exc: BadRequest) -> str | None:
    """Only known SQL errors. Never forward raw provider text, identifiers or suggestions."""
    if any(e.get("reason") != "invalidQuery" for e in exc.errors or ()):
        return None
    msg = (exc.errors[0].get("message", "") if exc.errors else exc.message).lower()
    for pattern, hint in (
        (
            "neither grouped nor aggregated",
            "Cột trong SELECT cần có trong GROUP BY hoặc hàm tổng hợp.",
        ),
        (
            "analytic function not allowed",
            "Dùng QUALIFY hoặc CTE để lọc kết quả hàm cửa sổ.",
        ),
        (
            "no matching signature",
            "Kiểm tra kiểu dữ liệu, số đối số và chữ ký hàm GoogleSQL.",
        ),
        ("unrecognized name", STRUCTURE),
        ("name not found", STRUCTURE),
        ("syntax error", SYNTAX),
        ("is ambiguous", STRUCTURE),
    ):
        if pattern in msg:
            return hint
    return None


def sql_key(sql: str) -> tuple:
    # sqlglot tokenization works for parser failures too. Preserve string literals.
    try:
        return tuple((t.token_type, t.text) for t in tokenize(sql, read="bigquery"))
    except TokenError:
        return (sql,)


def hidden_names(columns: Mapping[str, Collection[str]] | None) -> set[str]:
    if columns is None:
        return set()
    return (PUBLIC_COLUMNS.keys() - columns.keys()) | {
        c
        for t, names in PUBLIC_COLUMNS.items()
        if t in columns
        for c in names
        if c not in columns[t]
    }


def preflight(sql: str, hidden: set[str]) -> None:
    # Check the full text, including malformed fragments the parser may never visit.
    names = set(re.findall(r"[a-z_][a-z_0-9]*", sql.casefold()))
    if names & SENSITIVE_COLUMNS:
        raise PolicyDenied("Restricted identifier", SENSITIVE)
    if names & hidden:
        raise PolicyDenied("Disabled identifier", DISABLED)
    if _WRITE.search(sql) or ";" in sql.strip().removesuffix(";"):
        raise PolicyDenied("Script or write", WRITE)
    cfg = settings()
    try:
        trees = parse(sql, read="bigquery")
    except (ParseError, TokenError):
        # A broken draft must still have an identifiable, allowed source.
        sources = re.findall(r"\b(?:from|join)\s+(`[^`]+`|[^\s,;()]+)", sql, re.IGNORECASE)
        allowed = {f"{cfg.bigquery_dataset}.{t}" for t in PUBLIC_COLUMNS}
        allowed |= {f"{cfg.bigquery_project}.{t}" for t in allowed}
        if not sources or any(source.strip("`") not in allowed for source in sources):
            raise PolicyDenied("Unverified source", SENSITIVE) from None
        if "events" in names:
            raise PolicyDenied("Unverified event detail", EVENT_DETAIL) from None
        return
    if len(trees) != 1 or not isinstance(trees[0], exp.Select):
        raise PolicyDenied("Expected one SELECT", WRITE)
    tree = trees[0]
    aliases = {c.alias for c in tree.find_all(exp.CTE)}
    for table in tree.find_all(exp.Table):
        if not table.db and not table.catalog and table.name in aliases:
            continue
        if (
            table.name not in PUBLIC_COLUMNS
            or table.db != cfg.bigquery_dataset
            or table.catalog
            and table.catalog != cfg.bigquery_project
        ):
            raise PolicyDenied("Unknown source", SENSITIVE)
        if table.name == "events":
            for select in tree.find_all(exp.Select):
                if any(
                    isinstance(p, exp.Star) or p.is_star for p in select.expressions
                ):
                    raise PolicyDenied("Unverified event detail", EVENT_DETAIL)
                for col in select.find_all(exp.Column):
                    _check_event_column(col, select)
