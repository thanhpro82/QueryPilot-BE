from __future__ import annotations

import json
from dataclasses import asdict, dataclass, fields
from typing import Literal, Protocol

Role = Literal["analyst", "admin"]
Difficulty = Literal["easy", "medium", "hard"]


@dataclass(frozen=True, slots=True)
class RetrievalRequest:
    question: str  # Câu hỏi độc lập do Planner viết lại
    role: Role  # Lấy từ JWT đã xác minh
    conversation_id: str | None = None  # Chỉ dùng để ghi log
    top_k_columns: int = 15
    top_k_examples: int = 3


@dataclass(frozen=True, slots=True)
class ColumnContext:
    column_name: str
    data_type: str
    business_name_vi: str
    description_vi: str
    sample_values: tuple[str, ...]
    score: float | None  # None khi cột được thêm ở bước mở rộng


@dataclass(frozen=True, slots=True)
class TableContext:
    table_name: str
    fq_name: str  # querypilot-data01.thelook_ecommerce_dw.<tên_bảng>
    business_name_vi: str
    description_vi: str
    partition_column: str | None
    columns: tuple[ColumnContext, ...]
    score: float


@dataclass(frozen=True, slots=True)
class JoinHint:
    left: str
    right: str
    cardinality: Literal["many_to_one", "one_to_one"]
    note_vi: str | None = None


@dataclass(frozen=True, slots=True)
class FewShotExample:
    id: str
    question_vi: str
    sql_query: str
    tables_used: tuple[str, ...]
    difficulty: Difficulty
    score: float


@dataclass(frozen=True, slots=True)
class RetrievalContext:
    tables: tuple[TableContext, ...]
    join_hints: tuple[JoinHint, ...]
    examples: tuple[FewShotExample, ...]
    low_confidence: bool
    retriever_version: str
    latency_ms: int

    def to_prompt_block(self, *, include_examples: bool = True) -> str:
        """Dựng khối ngữ cảnh ổn định để chèn vào prompt của SQL Generator."""
        # Send column labels once. Keep the same field order for every row.
        labels = [field.name for field in fields(ColumnContext)]
        tables = [asdict(table) for table in self.tables]
        for table in tables:
            table["columns"] = [[column[name] for name in labels] for column in table["columns"]]
        return json.dumps(
            {
                "column_fields": labels,
                "tables": tables,
                "joins": [asdict(join) for join in self.join_hints],
                **({"examples": [asdict(e) for e in self.examples]} if include_examples else {}),
                "low_confidence": self.low_confidence,
            },
            ensure_ascii=False,
            separators=(",", ":"),
        )


class RetrievalUnavailableError(RuntimeError):
    """Không kết nối được kho vector hoặc dịch vụ embedding."""


class ContextRetriever(Protocol):
    async def aretrieve(self, request: RetrievalRequest) -> RetrievalContext: ...


class SchemaIndexer(Protocol):
    async def areindex(self, schema_id: str) -> None: ...
