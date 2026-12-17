"""Chấm Execution Accuracy theo evaluation_plan.md mục 2.1, độ đo truy xuất và kiểm định thống kê."""

from __future__ import annotations

import hashlib
import itertools
import math
import random
from collections import Counter
from collections.abc import Iterable, Sequence
from datetime import UTC, date, datetime, time
from decimal import Decimal

import sqlglot
from sqlglot import exp
from sqlglot.optimizer.qualify import qualify
from sqlglot.optimizer.scope import traverse_scope

Row = tuple[object, ...]
MAX_PERMUTED_COLUMNS = 8
MAX_DECIMALS = 6


# ---------------------------------------------------------------- Execution Accuracy


def _is_number(value: object) -> bool:
    return isinstance(value, (int, float, Decimal)) and not isinstance(value, bool)


def _decimals(value: object) -> int:
    if isinstance(value, int) or not _is_number(value):
        return 0
    text = format(Decimal(str(value)).normalize(), "f")
    return min(len(text.split(".")[1]) if "." in text else 0, MAX_DECIMALS)


def column_decimals(gold: Sequence[Row]) -> list[int]:
    width = len(gold[0]) if gold else 0
    return [max((_decimals(row[j]) for row in gold), default=0) for j in range(width)]


def normalize_cell(value: object, decimals: int) -> object:
    if value is None:
        return None
    if isinstance(value, datetime):
        if value.tzinfo is not None:
            value = value.astimezone(UTC).replace(tzinfo=None)
        return value.isoformat()
    if isinstance(value, (date, time)):
        return value.isoformat()
    if _is_number(value):
        number = float(value)  # type: ignore[arg-type]
        if math.isnan(number) or math.isinf(number):
            return None
        rounded = round(number, decimals)
        return 0.0 if rounded == 0 else rounded
    return str(value)


def _column(rows: Sequence[Row], index: int, decimals: int) -> list[object]:
    return [normalize_cell(row[index], decimals) for row in rows]


def _key(value: object) -> tuple[int, str]:
    # Sắp xếp được cả None, số và chuỗi trong cùng một cột.
    return (0, "") if value is None else (1, repr(value))


def result_hash(rows: Sequence[Row], *, order_sensitive: bool = False) -> str:
    """Mã băm của tập kết quả đã chuẩn hóa, không phụ thuộc đáp án, dùng đo Consistency@3."""
    width = len(rows[0]) if rows else 0
    columns = [_column(rows, j, MAX_DECIMALS) for j in range(width)]
    # Xếp cột theo đa tập giá trị để SQL đổi thứ tự cột không làm đổi mã băm.
    columns.sort(key=lambda col: repr(sorted(col, key=_key)))
    lines = [repr(row) for row in zip(*columns, strict=True)]
    if not order_sensitive:
        lines.sort()
    return hashlib.sha256("\n".join(lines).encode("utf-8")).hexdigest()


def results_match(
    predicted: Sequence[Row], gold: Sequence[Row], *, order_sensitive: bool = False
) -> bool:
    """So tập kết quả: bỏ tên cột, thử hoán vị cột, đa tập dòng, làm tròn theo đáp án."""
    if len(predicted) != len(gold):
        return False
    if not gold:
        return True
    width = len(gold[0])
    if any(len(row) != width for row in predicted):
        return False
    decimals = column_decimals(gold)
    gold_cols = [_column(gold, j, decimals[j]) for j in range(width)]

    # Ứng viên cho từng cột đáp án: cột dự đoán có cùng đa tập giá trị sau chuẩn hóa.
    candidates: list[list[int]] = []
    for j in range(width):
        target = sorted(gold_cols[j], key=_key)
        options = [
            i
            for i in range(width)
            if sorted(_column(predicted, i, decimals[j]), key=_key) == target
        ]
        if not options:
            return False
        candidates.append(options)
    if width > MAX_PERMUTED_COLUMNS and any(len(c) > 1 for c in candidates):
        candidates = [[j] if j in c else [] for j, c in enumerate(candidates)]
        if any(not c for c in candidates):
            return False

    gold_rows = [tuple(col[r] for col in gold_cols) for r in range(len(gold))]
    for mapping in itertools.product(*candidates):
        if len(set(mapping)) != width:
            continue
        pred_rows = [
            tuple(normalize_cell(row[mapping[j]], decimals[j]) for j in range(width))
            for row in predicted
        ]
        if order_sensitive:
            if pred_rows == gold_rows:
                return True
        elif Counter(pred_rows) == Counter(gold_rows):
            return True
    return False


# ---------------------------------------------------------------- tham chiếu bảng và cột trong SQL


def nested_schema(
    columns: dict[str, dict[str, str]], project: str, dataset: str
) -> dict:
    return {project: {dataset: columns}}


def sql_references(
    sql: str, schema: dict | None = None
) -> tuple[set[str], set[tuple[str, str]]]:
    """Trả về bảng vật lý và cặp (bảng, cột) vật lý mà câu SQL đọc, đi xuyên qua CTE và truy vấn con."""
    tree = sqlglot.parse_one(sql, dialect="bigquery")
    if schema is not None:
        tree = qualify(
            tree, schema=schema, dialect="bigquery", validate_qualify_columns=False
        )
    tables: set[str] = set()
    columns: set[tuple[str, str]] = set()
    for scope in traverse_scope(tree):
        for source in scope.sources.values():
            if isinstance(source, exp.Table):
                tables.add(source.name)
        for column in scope.columns:
            source = scope.sources.get(column.table)
            if isinstance(source, exp.Table):
                columns.add((source.name, column.name))
    return tables, columns


# ---------------------------------------------------------------- độ đo truy xuất


def precision_recall_f1(
    retrieved: Iterable[object], relevant: Iterable[object]
) -> tuple[float, float, float]:
    got, want = set(retrieved), set(relevant)
    if not want:
        return (1.0 if not got else 0.0), 1.0, (1.0 if not got else 0.0)
    hit = len(got & want)
    precision = hit / len(got) if got else 0.0
    recall = hit / len(want)
    f1 = 2 * precision * recall / (precision + recall) if precision + recall else 0.0
    return precision, recall, f1


def context_precision(
    ranked: Sequence[object], relevant: Iterable[object]
) -> float | None:
    """Context Precision kiểu Ragas: trung bình precision@k tại các vị trí liên quan, nhãn lấy từ SQL chuẩn."""
    want = set(relevant)
    if not ranked or not want:
        return None
    hits = 0
    total = 0.0
    for k, item in enumerate(ranked, start=1):
        if item in want:
            hits += 1
            total += hits / k
    return total / hits if hits else 0.0


# ---------------------------------------------------------------- thống kê


def mcnemar_exact(b: int, c: int) -> float:
    """Kiểm định McNemar chính xác hai phía. b và c là số câu chỉ đúng ở một trong hai cấu hình."""
    n = b + c
    if n == 0:
        return 1.0
    k = min(b, c)
    tail = sum(math.comb(n, i) for i in range(k + 1)) / 2**n
    return min(1.0, 2 * tail)


def bootstrap_diff_ci(
    a: Sequence[bool],
    b: Sequence[bool],
    *,
    iterations: int = 10_000,
    seed: int = 21,
    alpha: float = 0.05,
) -> tuple[float, float]:
    """Khoảng tin cậy của EX(b) - EX(a) bằng bootstrap ghép cặp trên câu hỏi, đơn vị điểm phần trăm."""
    if len(a) != len(b) or not a:
        raise ValueError("Paired samples must have the same non-zero length")
    rng = random.Random(seed)
    n = len(a)
    diffs = []
    for _ in range(iterations):
        idx = [rng.randrange(n) for _ in range(n)]
        diffs.append(sum(b[i] - a[i] for i in idx) / n * 100)
    diffs.sort()
    lo = diffs[int(alpha / 2 * iterations)]
    hi = diffs[int((1 - alpha / 2) * iterations) - 1]
    return lo, hi


def wilson_ci(successes: int, n: int, z: float = 1.959964) -> tuple[float, float]:
    if n == 0:
        return 0.0, 0.0
    p = successes / n
    denom = 1 + z * z / n
    centre = (p + z * z / (2 * n)) / denom
    half = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / denom
    return max(0.0, centre - half) * 100, min(1.0, centre + half) * 100


def majority(values: Sequence[bool]) -> bool:
    return sum(values) * 2 > len(values)
