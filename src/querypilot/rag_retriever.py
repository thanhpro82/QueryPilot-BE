"""Tầng truy xuất schema và ví dụ mẫu theo docs/rag_design.md.

Một lớp `RagContextRetriever` phục vụ mọi cấu hình của thí nghiệm #21:
- full_bare: mọi cột được phép, chỉ tên và kiểu.
- full: mọi cột được phép kèm mô tả và giá trị mẫu, không cần embedding.
- rag_columns: top cột theo cosine, gom bảng, mở rộng khóa, created_ym và bảng trung gian.
- rag_tables: bảng chọn như rag_columns nhưng giữ mọi cột được phép của bảng.
Số ví dụ mẫu chọn bằng MMR là tham số riêng, 0 thì không truy xuất ví dụ.
"""

from __future__ import annotations

import asyncio
import hashlib
import json
import logging
import math
import time
from collections import OrderedDict, deque
from collections.abc import Sequence
from dataclasses import dataclass, field
from pathlib import Path
from typing import Literal, Protocol

import httpx

from .retrieval import (
    ColumnContext,
    FewShotExample,
    JoinHint,
    RetrievalContext,
    RetrievalRequest,
    RetrievalUnavailableError,
    TableContext,
)
from .step_metrics import gateway_attempt, record_usage

logger = logging.getLogger(__name__)

SchemaMode = Literal["full_bare", "full", "rag_columns", "rag_tables"]
EMBEDDING_DIM = 1536

BLOCKED_COLUMNS: frozenset[tuple[str, str]] = frozenset(
    {
        ("users", c)
        for c in (
            "first_name",
            "last_name",
            "email",
            "street_address",
            "postal_code",
            "latitude",
            "longitude",
        )
    }
    | {("events", "ip_address"), ("inventory_items", "cost"), ("products", "cost")}
)

PRIMARY_KEYS: dict[str, str] = {
    "orders": "order_id",
    "order_items": "id",
    "inventory_items": "id",
    "products": "id",
    "distribution_centers": "id",
    "users": "id",
    "events": "id",
}


@dataclass(frozen=True, slots=True)
class FkEdge:
    left_table: str
    left_column: str
    right_table: str
    right_column: str
    cardinality: Literal["many_to_one", "one_to_one"]
    note_vi: str | None = None

    @property
    def left(self) -> str:
        return f"{self.left_table}.{self.left_column}"

    @property
    def right(self) -> str:
        return f"{self.right_table}.{self.right_column}"


# Thứ tự cạnh theo rag_design.md mục 4.1, dùng để chọn đường khi có nhiều đường ngắn nhất.
FK_EDGES: tuple[FkEdge, ...] = (
    FkEdge(
        "order_items",
        "order_id",
        "orders",
        "order_id",
        "many_to_one",
        "Đếm đơn bằng COUNT(DISTINCT order_id), không dùng SUM(orders.num_of_item) sau khi nối",
    ),
    FkEdge("order_items", "product_id", "products", "id", "many_to_one"),
    FkEdge("order_items", "user_id", "users", "id", "many_to_one"),
    FkEdge("order_items", "inventory_item_id", "inventory_items", "id", "one_to_one"),
    FkEdge("orders", "user_id", "users", "id", "many_to_one"),
    FkEdge("inventory_items", "product_id", "products", "id", "many_to_one"),
    FkEdge(
        "inventory_items",
        "product_distribution_center_id",
        "distribution_centers",
        "id",
        "many_to_one",
        "Dùng cho tồn kho theo kho",
    ),
    FkEdge(
        "products",
        "distribution_center_id",
        "distribution_centers",
        "id",
        "many_to_one",
        "Dùng cho đơn bán theo kho phụ trách",
    ),
    FkEdge(
        "events",
        "user_id",
        "users",
        "id",
        "many_to_one",
        "user_id có thể rỗng, đếm phiên bằng session_id",
    ),
)


# ---------------------------------------------------------------- dữ liệu nạp


@dataclass(frozen=True, slots=True)
class SchemaRow:
    table_name: str
    column_name: str | None
    data_type: str | None
    business_name_vi: str
    description_vi: str
    sample_values: tuple[tuple[str, str], ...]
    is_allowed: bool

    @property
    def key(self) -> tuple[str, str | None]:
        return (self.table_name, self.column_name)

    def sample_strings(self) -> tuple[str, ...]:
        return tuple(
            f"{value} ({label})" if label else value
            for value, label in self.sample_values
        )


@dataclass(frozen=True, slots=True)
class ExampleRow:
    id: str
    question_vi: str
    sql_query: str
    tables_used: tuple[str, ...]
    difficulty: Literal["easy", "medium", "hard"]
    is_verified: bool


def load_schema_rows(path: str | Path) -> list[SchemaRow]:
    data = json.loads(Path(path).read_text(encoding="utf-8"))
    return [
        SchemaRow(
            table_name=r["table_name"],
            column_name=r["column_name"],
            data_type=r["data_type"],
            business_name_vi=r["business_name_vi"],
            description_vi=r["description_vi"],
            sample_values=tuple(
                (s["value"], s.get("label_vi", "")) for s in r["sample_values"]
            ),
            is_allowed=bool(r["is_allowed"]),
        )
        for r in data["rows"]
    ]


def load_examples(path: str | Path) -> list[ExampleRow]:
    data = json.loads(Path(path).read_text(encoding="utf-8"))
    return [
        ExampleRow(
            id=r["id"],
            question_vi=r["question_vi"],
            sql_query=r["sql_query"],
            tables_used=tuple(r["tables_used"]),
            difficulty=r["difficulty"],
            is_verified=bool(r["is_verified"]),
        )
        for r in data["examples"]
    ]


def embedding_text(row: SchemaRow, table_row: SchemaRow) -> str:
    """Văn bản nhúng theo mẫu rag_design.md mục 2.1."""
    if row.column_name is None:
        return f"Bảng {row.table_name} ({row.business_name_vi}). {row.description_vi}"
    text = (
        f"Bảng {row.table_name} ({table_row.business_name_vi}). "
        f"Cột {row.column_name} kiểu {row.data_type}: {row.business_name_vi}. {row.description_vi}."
    )
    if row.sample_values:
        text += " Giá trị mẫu: " + ", ".join(row.sample_strings()) + "."
    return text


# ---------------------------------------------------------------- embedding


class Embedder(Protocol):
    model: str

    async def aembed(self, texts: Sequence[str]) -> list[list[float]]: ...


class OpenAIEmbedder:
    """Gọi endpoint /embeddings tương thích OpenAI."""

    def __init__(
        self,
        base_url: str,
        model: str,
        api_key: str,
        *,
        timeout: float = 20,
        # Qwen embedding trên cổng FPT nhận tối đa 20 văn bản mỗi lần gọi.
        batch: int = 20,
        transport: httpx.AsyncBaseTransport | None = None,
    ):
        self.base_url = base_url.rstrip("/")
        self.model = model
        self._key = api_key
        self.timeout = timeout
        self.batch = batch
        self._transport = transport
        self._client: httpx.AsyncClient | None = None
        self._client_loop: asyncio.AbstractEventLoop | None = None

    async def aclose(self) -> None:
        if self._client:
            await self._client.aclose()

    def _http(self) -> httpx.AsyncClient:
        # Giữ kết nối mở để các câu hỏi sau không phải bắt tay TLS lại với cổng,
        # bước này tốn khoảng 4 đến 5 giây mỗi lần. Client gắn với vòng lặp sự kiện,
        # nên tạo mới khi vòng lặp đổi, ví dụ indexer hoặc test gọi asyncio.run nhiều lần.
        loop = asyncio.get_running_loop()
        if (
            self._client is None
            or self._client.is_closed
            or self._client_loop is not loop
        ):
            self._client = httpx.AsyncClient(
                timeout=self.timeout, transport=self._transport
            )
            self._client_loop = loop
        return self._client

    async def aembed(self, texts: Sequence[str]) -> list[list[float]]:
        out: list[list[float]] = []
        try:
            client = self._http()
            for start in range(0, len(texts), self.batch):
                chunk = list(texts[start : start + self.batch])
                gateway_attempt()
                response = await client.post(
                    self.base_url + "/embeddings",
                    headers={"Authorization": f"Bearer {self._key}"},
                    # Cố định số chiều để khớp cột vector(1536). Mô hình có thể
                    # mặc định ra số chiều khác, ví dụ Qwen embedding ra 1024.
                    json={
                        "model": self.model,
                        "input": chunk,
                        "dimensions": EMBEDDING_DIM,
                    },
                )
                response.raise_for_status()
                body = response.json()
                if isinstance(body, dict):
                    record_usage(body.get("usage"))
                data = sorted(body["data"], key=lambda d: d["index"])
                out.extend([list(map(float, d["embedding"])) for d in data])
        except (httpx.HTTPError, KeyError, TypeError, ValueError) as error:
            raise RetrievalUnavailableError("Embedding service unavailable") from error
        if len(out) != len(texts) or any(len(v) != EMBEDDING_DIM for v in out):
            raise RetrievalUnavailableError("Embedding response has unexpected shape")
        return out


class CachedEmbedder:
    """LRU trong bộ nhớ theo (model, văn bản), tùy chọn lưu đệm ra file JSON để chạy lại không tốn phí."""

    def __init__(
        self,
        inner: Embedder,
        *,
        max_items: int = 512,
        disk_path: str | Path | None = None,
    ):
        self.inner = inner
        self.model = inner.model
        self.max_items = max_items
        self._lru: OrderedDict[str, list[float]] = OrderedDict()
        self._disk_path = Path(disk_path) if disk_path else None
        self._disk: dict[str, list[float]] = {}
        if self._disk_path and self._disk_path.exists():
            self._disk = json.loads(self._disk_path.read_text(encoding="utf-8"))
        self.calls = 0

    def _key(self, text: str) -> str:
        return hashlib.sha256(f"{self.model}\x00{text}".encode()).hexdigest()

    async def aembed(self, texts: Sequence[str]) -> list[list[float]]:
        keys = [self._key(t) for t in texts]
        missing = [
            (k, t)
            for k, t in dict(zip(keys, texts, strict=True)).items()
            if k not in self._lru and k not in self._disk
        ]
        if missing:
            self.calls += 1
            vectors = await self.inner.aembed([t for _, t in missing])
            for (k, _), v in zip(missing, vectors, strict=True):
                self._remember(k, v)
                if self._disk_path is not None:
                    self._disk[k] = v
            if self._disk_path is not None:
                self._disk_path.parent.mkdir(parents=True, exist_ok=True)
                self._disk_path.write_text(json.dumps(self._disk), encoding="utf-8")
        result = []
        for k in keys:
            vector = self._lru.get(k) or self._disk[k]
            self._remember(k, vector)
            result.append(vector)
        return result

    def _remember(self, key: str, vector: list[float]) -> None:
        self._lru[key] = vector
        self._lru.move_to_end(key)
        while len(self._lru) > self.max_items:
            self._lru.popitem(last=False)


def cosine(a: Sequence[float], b: Sequence[float]) -> float:
    dot = sum(x * y for x, y in zip(a, b, strict=True))
    na = math.sqrt(sum(x * x for x in a))
    nb = math.sqrt(sum(y * y for y in b))
    return dot / (na * nb) if na and nb else 0.0


# ---------------------------------------------------------------- kho vector


class RagStore(Protocol):
    async def schema_rows(self) -> list[SchemaRow]: ...

    async def match_columns(
        self, vector: Sequence[float], k: int
    ) -> list[tuple[SchemaRow, float]]: ...

    async def match_examples(
        self, vector: Sequence[float], k: int
    ) -> list[tuple[ExampleRow, float, list[float]]]: ...


class InMemoryRagStore:
    """Tìm kiếm cosine chính xác, cùng điều kiện lọc với hai hàm RPC của migration 003."""

    def __init__(
        self,
        rows: Sequence[SchemaRow],
        row_vectors: dict[tuple[str, str | None], list[float]] | None = None,
        examples: Sequence[ExampleRow] = (),
        example_vectors: dict[str, list[float]] | None = None,
        *,
        include_unverified: bool = False,
    ):
        self.rows = list(rows)
        self.row_vectors = row_vectors or {}
        self.examples = [e for e in examples if e.is_verified or include_unverified]
        self.example_vectors = example_vectors or {}

    async def schema_rows(self) -> list[SchemaRow]:
        return list(self.rows)

    async def match_columns(
        self, vector: Sequence[float], k: int
    ) -> list[tuple[SchemaRow, float]]:
        hidden = {
            r.table_name
            for r in self.rows
            if r.column_name is None and not r.is_allowed
        }
        scored = [
            (row, cosine(vector, self.row_vectors[row.key]))
            for row in self.rows
            if row.column_name is not None
            and row.is_allowed
            and row.table_name not in hidden
            and row.key in self.row_vectors
        ]
        scored.sort(
            key=lambda item: (-item[1], item[0].table_name, item[0].column_name or "")
        )
        return scored[:k]

    async def match_examples(
        self, vector: Sequence[float], k: int
    ) -> list[tuple[ExampleRow, float, list[float]]]:
        scored = [
            (e, cosine(vector, self.example_vectors[e.id]), self.example_vectors[e.id])
            for e in self.examples
            if e.id in self.example_vectors
        ]
        scored.sort(key=lambda item: (-item[1], item[0].id))
        return scored[:k]


class SupabaseRagStore:
    """Gọi hai hàm RPC của migration 003 qua PostgREST bằng service role."""

    def __init__(
        self,
        url: str,
        service_key: str,
        *,
        timeout: float = 5,
        transport: httpx.AsyncBaseTransport | None = None,
    ):
        self.base = url.rstrip("/") + "/rest/v1"
        self._key = service_key
        self.timeout = timeout
        self.transport = transport

    def _client(self) -> httpx.AsyncClient:
        headers = {"apikey": self._key, "Authorization": f"Bearer {self._key}"}
        return httpx.AsyncClient(
            timeout=self.timeout, headers=headers, transport=self.transport
        )

    async def _call(self, method: str, path: str, **kwargs: object) -> list[dict]:
        if not self._key or not self.base.startswith("http"):
            raise RetrievalUnavailableError("Vector store configuration missing")
        try:
            async with self._client() as client:
                response = await client.request(method, self.base + path, **kwargs)  # type: ignore[arg-type]
                response.raise_for_status()
                # Prefer return=minimal trả thân rỗng khi ghi.
                data = response.json() if response.content else []
        except (httpx.HTTPError, ValueError) as error:
            raise RetrievalUnavailableError("Vector store unavailable") from error
        if not isinstance(data, list):
            raise RetrievalUnavailableError("Vector store returned unexpected payload")
        return data

    @staticmethod
    def _vector_literal(vector: Sequence[float]) -> str:
        if len(vector) != EMBEDDING_DIM:
            raise ValueError("Embedding must have 1536 dimensions")
        return "[" + ",".join(repr(float(x)) for x in vector) + "]"

    @staticmethod
    def _row(r: dict) -> SchemaRow:
        return SchemaRow(
            r["table_name"],
            r["column_name"],
            r.get("data_type"),
            r["business_name_vi"],
            r["description_vi"],
            tuple(
                (s["value"], s.get("label_vi", ""))
                for s in r.get("sample_values") or []
            ),
            bool(r.get("is_allowed", True)),
        )

    async def schema_rows(self) -> list[SchemaRow]:
        try:
            data = await self._call(
                "GET",
                "/schema_metadata",
                params={
                    "select": "table_name,column_name,data_type,business_name_vi,description_vi,sample_values,is_allowed"
                },
            )
            return [self._row(r) for r in data]
        except (KeyError, TypeError) as error:
            raise RetrievalUnavailableError(
                "Vector store returned unexpected payload"
            ) from error

    async def match_columns(
        self, vector: Sequence[float], k: int
    ) -> list[tuple[SchemaRow, float]]:
        data = await self._call(
            "POST",
            "/rpc/match_schema_columns",
            json={"query_embedding": self._vector_literal(vector), "match_count": k},
        )
        try:
            return [(self._row(r), float(r["score"])) for r in data]
        except (KeyError, TypeError, ValueError) as error:
            raise RetrievalUnavailableError(
                "Vector store returned unexpected payload"
            ) from error

    async def match_examples(
        self, vector: Sequence[float], k: int
    ) -> list[tuple[ExampleRow, float, list[float]]]:
        data = await self._call(
            "POST",
            "/rpc/match_few_shot_examples",
            json={"query_embedding": self._vector_literal(vector), "match_count": k},
        )
        try:
            return [
                (
                    ExampleRow(
                        str(r["id"]),
                        r["question_vi"],
                        r["sql_query"],
                        tuple(r["tables_used"]),
                        r["difficulty"],
                        True,
                    ),
                    float(r["score"]),
                    json.loads(r["embedding"])
                    if isinstance(r["embedding"], str)
                    else list(r["embedding"]),
                )
                for r in data
            ]
        except (KeyError, TypeError, ValueError) as error:
            raise RetrievalUnavailableError(
                "Vector store returned unexpected payload"
            ) from error


# ---------------------------------------------------------------- truy xuất


def mmr(
    query: Sequence[float],
    candidates: Sequence[tuple[ExampleRow, float, list[float]]],
    k: int,
    lam: float = 0.7,
) -> list[tuple[ExampleRow, float]]:
    chosen: list[tuple[ExampleRow, float, list[float]]] = []
    pool = list(candidates)
    while pool and len(chosen) < k:

        def gain(item: tuple[ExampleRow, float, list[float]]) -> float:
            redundancy = max((cosine(item[2], c[2]) for c in chosen), default=0.0)
            return lam * item[1] - (1 - lam) * redundancy

        # Hòa điểm thì chọn id nhỏ hơn để kết quả ổn định.
        best = min(pool, key=lambda item: (-gain(item), item[0].id))
        chosen.append(best)
        pool.remove(best)
    return [(e, s) for e, s, _ in chosen]


def _distances(start: str, adjacency: dict[str, list[str]]) -> dict[str, int]:
    dist = {start: 0}
    queue = deque([start])
    while queue:
        node = queue.popleft()
        for nxt in adjacency.get(node, []):
            if nxt not in dist:
                dist[nxt] = dist[node] + 1
                queue.append(nxt)
    return dist


def bridge_tables(selected: set[str], edges: Sequence[FkEdge] = FK_EDGES) -> set[str]:
    """Thêm mọi bảng nằm trên một đường ngắn nhất giữa hai bảng đã chọn.

    Lấy mọi đường ngắn nhất thay vì một đường vì có cặp bảng có hai cách nối khác nghĩa,
    ví dụ distribution_centers với order_items qua products là kho phụ trách, qua inventory_items là kho xuất hàng.
    """
    adjacency: dict[str, list[str]] = {}
    for edge in edges:
        adjacency.setdefault(edge.left_table, []).append(edge.right_table)
        adjacency.setdefault(edge.right_table, []).append(edge.left_table)
    result = set(selected)
    ordered = sorted(selected)
    for i, start in enumerate(ordered):
        from_start = _distances(start, adjacency)
        for goal in ordered[i + 1 :]:
            if goal not in from_start:
                continue
            from_goal = _distances(goal, adjacency)
            length = from_start[goal]
            result |= {
                node
                for node in from_start
                if node in from_goal and from_start[node] + from_goal[node] == length
            }
    return result


@dataclass(frozen=True, slots=True)
class RetrievalTrace:
    """Thông tin phục vụ đo đạc, không đưa vào prompt."""

    ranked_columns: tuple[tuple[str, str, float], ...] = ()
    candidate_examples: tuple[tuple[str, float], ...] = ()
    embed_ms: int = 0
    search_ms: int = 0


@dataclass
class RagContextRetriever:
    store: RagStore
    embedder: Embedder | None
    namespace: str
    schema_mode: SchemaMode = "rag_columns"
    examples: int = 0
    min_table_score: float = 0.30
    min_example_score: float = 0.50
    example_candidates: int = 10
    mmr_lambda: float = 0.7
    _rows: list[SchemaRow] | None = field(default=None, repr=False)

    @property
    def version(self) -> str:
        model = self.embedder.model if self.embedder else "none"
        return f"{self.schema_mode}+fs{self.examples}:{model}"

    async def aretrieve(self, request: RetrievalRequest) -> RetrievalContext:
        context, _ = await self.aretrieve_traced(request)
        return context

    async def _schema(self) -> list[SchemaRow]:
        if self._rows is None:
            self._rows = await self.store.schema_rows()
        return self._rows

    async def aretrieve_traced(
        self, request: RetrievalRequest
    ) -> tuple[RetrievalContext, RetrievalTrace]:
        started = time.perf_counter()
        rows = await self._schema()
        table_rows = {r.table_name: r for r in rows if r.column_name is None}
        allowed_tables = {name for name, r in table_rows.items() if r.is_allowed}
        by_table: dict[str, list[SchemaRow]] = {}
        for row in rows:
            if row.column_name is not None:
                by_table.setdefault(row.table_name, []).append(row)

        needs_vector = (
            self.schema_mode in ("rag_columns", "rag_tables") or self.examples > 0
        )
        vector: list[float] | None = None
        embed_ms = 0
        if needs_vector:
            if self.embedder is None:
                raise RetrievalUnavailableError(
                    "Embedder is required for this retriever mode"
                )
            t0 = time.perf_counter()
            try:
                vector = (await self.embedder.aembed([request.question]))[0]
            except RetrievalUnavailableError:
                if self.schema_mode not in ("full", "full_bare"):
                    raise
                # Chế độ full đã có đủ schema, thiếu ví dụ mẫu vẫn sinh được SQL.
                logger.warning(
                    "Cổng embedding không khả dụng, bỏ ví dụ mẫu và dùng schema đầy đủ",
                    exc_info=True,
                )
                vector = None
            embed_ms = int((time.perf_counter() - t0) * 1000)

        t1 = time.perf_counter()
        column_task = (
            self.store.match_columns(vector, request.top_k_columns)
            if vector is not None and self.schema_mode in ("rag_columns", "rag_tables")
            else _empty()
        )
        example_task = (
            self.store.match_examples(vector, self.example_candidates)
            if vector is not None and self.examples > 0
            else _empty()
        )
        matched, candidates = await asyncio.gather(column_task, example_task)
        search_ms = int((time.perf_counter() - t1) * 1000)

        matched = [
            (r, s)
            for r, s in matched
            if r.key not in BLOCKED_COLUMNS and r.table_name in allowed_tables
        ]
        if self.schema_mode in ("full", "full_bare"):
            scores: dict[str, float] = {t: 0.0 for t in allowed_tables}
            low_confidence = False
        else:
            scores = {}
            for row, score in matched:
                scores[row.table_name] = max(score, scores.get(row.table_name, -1.0))
            scores = {t: s for t, s in scores.items() if s >= self.min_table_score}
            low_confidence = not scores

        final_tables = bridge_tables(set(scores)) & allowed_tables if scores else set()
        matched_scores = {(r.table_name, r.column_name): s for r, s in matched}

        tables: list[TableContext] = []
        for name in final_tables:
            columns = [
                r
                for r in by_table.get(name, [])
                if r.is_allowed and r.key not in BLOCKED_COLUMNS
            ]
            if self.schema_mode == "rag_columns":
                keep = {PRIMARY_KEYS[name], "created_ym"}
                for edge in FK_EDGES:
                    if (
                        edge.left_table in final_tables
                        and edge.right_table in final_tables
                    ):
                        if edge.left_table == name:
                            keep.add(edge.left_column)
                        if edge.right_table == name:
                            keep.add(edge.right_column)
                columns = [
                    r
                    for r in columns
                    if r.key in matched_scores or r.column_name in keep
                ]
            bare = self.schema_mode == "full_bare"

            # Thứ tự cố định không phụ thuộc thứ tự dòng kho trả về: cột truy xuất được theo điểm giảm dần,
            # sau đó khóa chính, còn lại theo tên cột.
            columns.sort(
                key=lambda r: (
                    -matched_scores.get(r.key, -1.0),
                    r.column_name != PRIMARY_KEYS[name],
                    r.column_name or "",
                )
            )
            table = table_rows[name]
            partition = (
                "created_ym"
                if any(r.column_name == "created_ym" for r in by_table.get(name, []))
                else None
            )
            tables.append(
                TableContext(
                    table_name=name,
                    fq_name=f"{self.namespace}.{name}",
                    business_name_vi="" if bare else table.business_name_vi,
                    description_vi="" if bare else table.description_vi,
                    partition_column=partition,
                    columns=tuple(
                        ColumnContext(
                            column_name=r.column_name or "",
                            data_type=r.data_type or "",
                            business_name_vi="" if bare else r.business_name_vi,
                            description_vi="" if bare else r.description_vi,
                            sample_values=() if bare else r.sample_strings(),
                            score=_round(matched_scores.get(r.key)),
                        )
                        for r in columns
                    ),
                    score=round(scores.get(name, 0.0), 4),
                )
            )
        tables.sort(key=lambda t: (-t.score, t.table_name))

        joins = (
            tuple(
                JoinHint(edge.left, edge.right, edge.cardinality, edge.note_vi)
                for edge in FK_EDGES
                if edge.left_table in final_tables and edge.right_table in final_tables
            )
            if self.schema_mode != "full_bare"
            else ()
        )

        examples: tuple[FewShotExample, ...] = ()
        if vector is not None and self.examples > 0:
            eligible = [c for c in candidates if c[1] >= self.min_example_score]
            examples = tuple(
                FewShotExample(
                    e.id,
                    e.question_vi,
                    e.sql_query,
                    e.tables_used,
                    e.difficulty,
                    round(s, 4),
                )
                for e, s in mmr(vector, eligible, self.examples, self.mmr_lambda)
            )

        context = RetrievalContext(
            tables=tuple(tables),
            join_hints=joins,
            examples=examples,
            low_confidence=low_confidence,
            retriever_version=self.version,
            latency_ms=int((time.perf_counter() - started) * 1000),
        )
        trace = RetrievalTrace(
            ranked_columns=tuple(
                (r.table_name, r.column_name or "", round(s, 4)) for r, s in matched
            ),
            candidate_examples=tuple((e.id, round(s, 4)) for e, s, _ in candidates),
            embed_ms=embed_ms,
            search_ms=search_ms,
        )
        return context, trace


async def _empty() -> list:
    return []


def _round(score: float | None) -> float | None:
    return None if score is None else round(score, 4)
