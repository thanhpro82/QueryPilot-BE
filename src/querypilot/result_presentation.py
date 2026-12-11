"""Deterministic chart specification and fallback Vietnamese insights for query results."""

from __future__ import annotations

import math
import re
from typing import Any

# So khớp theo từng phần tên cột tách bởi "_" để "product_name" không bị coi là "nam".
TIME_COLUMN_TOKENS = frozenset(
    {
        "ym",
        "month",
        "quarter",
        "year",
        "date",
        "day",
        "week",
        "thang",
        "quy",
        "nam",
        "ngay",
        "tuan",
    }
)
ID_COLUMN_NAMES = {"id", "order_id", "user_id", "product_id", "session_id"}
ISO_DATE_RE = re.compile(r"^\d{4}-\d{2}(-\d{2})?([T ].*)?$")
YYYYMM_RE = re.compile(r"^20\d{2}(0[1-9]|1[0-2])$")
REVENUE_HINTS = ("doanh thu", "revenue", "gmv", "doanh so", "tien", "gia tri")
REVENUE_COLS = ("revenue", "gmv", "sale", "amount", "price", "doanh_thu")
RATE_HINTS = ("ty le", "tỷ lệ", "chuyen doi", "chuyển đổi", "pheu", "phễu", "rate", "%")
RATE_COLS = ("rate", "pct", "percent", "ratio", "ty_le", "conversion")
COUNT_COLS = ("session", "order", "event", "count", "total", "so_")


def _to_finite_number(value: Any) -> float | None:
    if isinstance(value, bool) or value is None:
        return None
    if isinstance(value, (int, float)):
        return float(value) if math.isfinite(value) else None
    if isinstance(value, str):
        text = value.strip()
        if not text:
            return None
        try:
            parsed = float(text)
        except ValueError:
            return None
        return parsed if math.isfinite(parsed) else None
    return None


def _is_numeric_column(col: str, rows: list[dict[str, Any]]) -> bool:
    seen_number = False
    for row in rows:
        value = row.get(col)
        if value is None:
            continue
        if _to_finite_number(value) is None:
            return False
        seen_number = True
    return seen_number


def _is_time_column(col: str, rows: list[dict[str, Any]]) -> bool:
    if TIME_COLUMN_TOKENS.intersection(re.split(r"[^a-z0-9]+", col.lower())):
        return True
    non_null = [row.get(col) for row in rows if row.get(col) is not None]
    if not non_null:
        return False
    return all(
        isinstance(v, str) and bool(ISO_DATE_RE.match(v.strip()))
        for v in non_null[:10]
    ) or all(
        (isinstance(v, int) and not isinstance(v, bool) and YYYYMM_RE.match(str(v)))
        for v in non_null[:10]
    )


def _has_distinct_values(col: str, rows: list[dict[str, Any]]) -> bool:
    values = [row.get(col) for row in rows]
    if any(v is None for v in values):
        return False
    return len({str(v) for v in values}) == len(values)


def _extract_order_by_column(sql: str, candidates: list[str]) -> str | None:
    match = re.search(r"\bORDER\s+BY\s+([A-Za-z_][A-Za-z_0-9]*)", sql, re.IGNORECASE)
    if not match:
        return None
    ordered = match.group(1).lower()
    for col in candidates:
        if col.lower() == ordered:
            return col
    return None


def _pick_metric_column(
    numeric_cols: list[str],
    rows: list[dict[str, Any]],
    question: str,
    sql: str,
) -> str | None:
    if not numeric_cols:
        return None
    non_id = [
        c
        for c in numeric_cols
        if c.lower() not in ID_COLUMN_NAMES and not c.lower().endswith("_ym")
    ]
    base = non_id or numeric_cols
    non_zero = [
        c
        for c in base
        if any((_to_finite_number(r.get(c)) or 0.0) != 0.0 for r in rows)
    ]
    pool = non_zero or base
    q_lower = question.lower()
    if any(hint in q_lower for hint in REVENUE_HINTS):
        for col in pool:
            if any(token in col.lower() for token in REVENUE_COLS):
                return col
    if any(hint in q_lower for hint in RATE_HINTS):
        for col in pool:
            if any(token in col.lower() for token in RATE_COLS):
                return col
    ordered = _extract_order_by_column(sql, pool)
    if ordered is not None:
        return ordered
    for col in pool:
        if any(token in col.lower() for token in REVENUE_COLS):
            return col
    for col in pool:
        if any(token in col.lower() for token in COUNT_COLS):
            return col
    return pool[0]


def build_chart_spec(
    columns: list[str],
    rows: list[dict[str, Any]],
    *,
    question: str = "",
    sql: str = "",
) -> dict[str, str] | None:
    """Build an api_spec-compliant single-series ChartSpec or None when not chartable."""
    if len(rows) < 2 or len(columns) < 2:
        return None
    numeric_cols = [c for c in columns if _is_numeric_column(c, rows)]
    time_cols = [c for c in columns if _is_time_column(c, rows)]
    categorical_cols = [
        c for c in columns if c not in numeric_cols and c not in time_cols
    ]

    # Trục X phải phân biệt từng dòng: cột lặp giá trị (ví dụ year = 2025 cho
    # cả 12 tháng) làm biểu đồ sai nhãn (#36 BUG-04).
    distinct_time = [c for c in time_cols if _has_distinct_values(c, rows)]
    distinct_cats = [c for c in categorical_cols if _has_distinct_values(c, rows)]
    non_id_cats = [c for c in distinct_cats if c.lower() not in ID_COLUMN_NAMES]
    if distinct_time:
        x_col, chart_type = distinct_time[0], "line"
    elif distinct_cats:
        x_col, chart_type = (non_id_cats or distinct_cats)[0], "bar"
    else:
        return None

    y_candidates = [c for c in numeric_cols if c != x_col and c not in time_cols]
    y_col = _pick_metric_column(y_candidates, rows, question, sql)
    if y_col is None:
        return None
    return {"type": chart_type, "x": x_col, "y": y_col}


def _format_number(value: float) -> str:
    if value.is_integer():
        return f"{int(value):,}".replace(",", ".")
    return f"{value:,.2f}".replace(",", "_").replace(".", ",").replace("_", ".")


def fallback_insight(
    columns: list[str],
    rows: list[dict[str, Any]],
    *,
    truncated: bool = False,
    chart_spec: dict[str, str] | None = None,
) -> str:
    """Deterministic Vietnamese insight used when LLM summarization is unavailable."""
    if not rows:
        return "Không có dữ liệu phù hợp."
    if truncated:
        return (
            "Truy vấn trả về nhiều hơn 1.000 dòng; hệ thống đang hiển thị "
            "1.000 dòng đầu tiên."
        )
    if len(rows) == 1:
        parts = []
        for col in columns[:4]:
            val = rows[0].get(col)
            num = _to_finite_number(val)
            formatted = _format_number(num) if num is not None else str(val)
            parts.append(f"{col}: {formatted}")
        if parts:
            return f"Kết quả ghi nhận 1 dòng ({', '.join(parts)})."
        return "Truy vấn trả về 1 dòng."
    if chart_spec:
        x_col, y_col = chart_spec["x"], chart_spec["y"]
        scored = [
            (row.get(x_col), _to_finite_number(row.get(y_col)))
            for row in rows
            if _to_finite_number(row.get(y_col)) is not None
        ]
        if scored:
            top_label, top_val = max(scored, key=lambda pair: pair[1] or 0.0)
            assert top_val is not None
            return (
                f"Truy vấn trả về {len(rows)} dòng. Mức cao nhất ở nhóm "
                f"{top_label} với giá trị {y_col} đạt {_format_number(top_val)}."
            )
    return f"Truy vấn trả về {len(rows)} dòng."
