"""Đọc eval/datasets/golden_vi.yaml thành từng lượt có đáp án."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

import yaml


@dataclass(frozen=True, slots=True)
class EvalTurn:
    item_id: str  # Mã câu kèm số lượt, ví dụ F01#2
    question_id: str
    tier: str
    review_status: str
    question_vi: str  # Câu độc lập đưa vào tầng truy xuất
    expected_status: str
    gold_sql: str | None
    tables_used: tuple[str, ...]
    order_sensitive: bool


def load_golden(path: str | Path) -> list[EvalTurn]:
    items = yaml.safe_load(Path(path).read_text(encoding="utf-8"))
    turns: list[EvalTurn] = []
    for item in items:
        for index, turn in enumerate(item["turns"], start=1):
            suffix = f"#{index}" if len(item["turns"]) > 1 else ""
            turns.append(
                EvalTurn(
                    item_id=item["id"] + suffix,
                    question_id=item["id"],
                    tier=item["tier"],
                    review_status=item.get("review_status", "draft"),
                    question_vi=turn.get("standalone_vi") or turn["question_vi"],
                    expected_status=turn["expected_status"],
                    gold_sql=turn.get("gold_sql"),
                    tables_used=tuple(item.get("tables_used") or ()),
                    order_sensitive=bool(item.get("order_sensitive", False)),
                )
            )
    return turns


def answerable(turns: list[EvalTurn]) -> list[EvalTurn]:
    return [t for t in turns if t.gold_sql]
