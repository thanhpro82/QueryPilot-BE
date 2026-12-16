import asyncio
import json
import random
import re
from dataclasses import asdict
from pathlib import Path

import httpx
import pytest

from querypilot.rag_retriever import (
    BLOCKED_COLUMNS,
    CachedEmbedder,
    ExampleRow,
    InMemoryRagStore,
    OpenAIEmbedder,
    RagContextRetriever,
    SchemaRow,
    SupabaseRagStore,
    bridge_tables,
    load_schema_rows,
)
from querypilot.retrieval import RetrievalRequest, RetrievalUnavailableError

ROOT = Path(__file__).resolve().parents[1]
NAMESPACE = "querypilot-data01.thelook_ecommerce_dw"
ROWS = load_schema_rows(ROOT / "seeds/schema_metadata.json")
DIM = 8


def unit(i: int) -> list[float]:
    return [1.0 if j == i else 0.0 for j in range(DIM)]


def mix(*pairs: tuple[int, float]) -> list[float]:
    vector = [0.0] * DIM
    for i, w in pairs:
        vector[i] = w
    return vector


class FakeEmbedder:
    model = "fake"

    def __init__(self, mapping: dict[str, list[float]], fail: bool = False):
        self.mapping = mapping
        self.fail = fail
        self.calls = 0

    async def aembed(self, texts):
        self.calls += 1
        if self.fail:
            raise RetrievalUnavailableError("down")
        return [self.mapping.get(t, unit(7)) for t in texts]


def vectors_for(assignments: dict[tuple[str, str | None], list[float]]) -> dict:
    # Mọi dòng mặc định trỏ vào chiều 7, các dòng được chỉ định nhận vector riêng.
    return {r.key: assignments.get(r.key, unit(7)) for r in ROWS}


def build(
    mode="rag_columns",
    examples=0,
    assignments=None,
    question_vector=None,
    rows=None,
    example_rows=(),
    example_vectors=None,
    embedder=None,
):
    store = InMemoryRagStore(
        rows or ROWS,
        vectors_for(assignments or {}),
        example_rows,
        example_vectors or {},
        include_unverified=True,
    )
    embedder = embedder or FakeEmbedder({"q": question_vector or unit(0)})
    return RagContextRetriever(
        store, embedder, NAMESPACE, schema_mode=mode, examples=examples
    ), embedder


def request(question="q", top_k=15):
    return RetrievalRequest(question=question, role="analyst", top_k_columns=top_k)


def run(coro):
    return asyncio.run(coro)


def all_columns(context):
    return {(t.table_name, c.column_name) for t in context.tables for c in t.columns}


def test_rag_c01_blocked_columns_never_reach_prompt():
    # Cột bị chặn có điểm cao nhất vẫn không được đưa vào ngữ cảnh.
    assignments = {key: unit(0) for key in BLOCKED_COLUMNS}
    assignments[("users", "country")] = mix((0, 0.9), (7, 0.1))
    retriever, _ = build(assignments=assignments)
    context = run(retriever.aretrieve(request()))
    block = json.loads(context.to_prompt_block())
    names = {
        col[block["column_fields"].index("column_name")]
        for table in block["tables"]
        for col in table["columns"]
    }
    assert not all_columns(context) & BLOCKED_COLUMNS
    for column in (
        "first_name",
        "last_name",
        "email",
        "street_address",
        "ip_address",
        "cost",
    ):
        assert column not in names
    assert ("users", "country") in all_columns(context)


@pytest.mark.parametrize("mode", ["full", "full_bare", "rag_tables"])
def test_rag_c01_blocked_columns_excluded_in_every_mode(mode):
    assignments = {("users", "email"): unit(0), ("products", "category"): unit(0)}
    retriever, _ = build(mode=mode, assignments=assignments)
    context = run(retriever.aretrieve(request()))
    assert not all_columns(context) & BLOCKED_COLUMNS


def test_rag_c01_hidden_table_is_excluded():
    rows = [
        SchemaRow(
            r.table_name,
            r.column_name,
            r.data_type,
            r.business_name_vi,
            r.description_vi,
            r.sample_values,
            False if r.key == ("events", None) else r.is_allowed,
        )
        for r in ROWS
    ]
    retriever, _ = build(rows=rows, assignments={("events", "browser"): unit(0)})
    context = run(retriever.aretrieve(request()))
    assert "events" not in {t.table_name for t in context.tables}


def test_rag_c02_fully_qualified_names():
    retriever, _ = build(mode="full")
    context = run(retriever.aretrieve(request()))
    assert len(context.tables) == 7
    for table in context.tables:
        assert re.fullmatch(
            r"querypilot-data01\.thelook_ecommerce_dw\.[a-z_]+", table.fq_name
        )


def test_rag_c03_low_confidence_without_matches():
    retriever, _ = build(question_vector=unit(3))
    context = run(retriever.aretrieve(request()))
    assert context.low_confidence is True
    assert context.tables == ()


def test_rag_c04_embedding_failure_raises_unavailable():
    retriever, _ = build(embedder=FakeEmbedder({}, fail=True))
    with pytest.raises(RetrievalUnavailableError):
        run(retriever.aretrieve(request()))


def test_rag_c04b_full_mode_survives_embedding_failure_without_examples():
    retriever, _ = build(
        mode="full", examples=3, embedder=FakeEmbedder({}, fail=True)
    )
    context = run(retriever.aretrieve(request()))
    assert context.tables
    assert context.examples == ()
    assert context.low_confidence is False


def test_rag_c05_deterministic_under_row_shuffle():
    assignments = {
        ("order_items", "sale_price"): unit(0),
        ("products", "category"): mix((0, 0.8), (7, 0.2)),
    }
    first, _ = build(assignments=assignments)
    shuffled_rows = list(ROWS)
    random.Random(4).shuffle(shuffled_rows)
    second, _ = build(assignments=assignments, rows=shuffled_rows)
    a = run(first.aretrieve(request())).to_prompt_block()
    b = run(second.aretrieve(request())).to_prompt_block()
    assert a == b
    assert a == run(first.aretrieve(request())).to_prompt_block()


def test_compact_schema_preserves_column_metadata():
    retriever, _ = build(mode="full")
    ctx = run(retriever.aretrieve(request()))
    raw = ctx.to_prompt_block()
    block = json.loads(raw)
    assert raw.count('"column_name"') == 1
    assert block["tables"]
    for table, expected in zip(block["tables"], ctx.tables, strict=True):
        table["columns"] = [
            dict(zip(block["column_fields"], col, strict=True)) for col in table["columns"]
        ]
        assert table == json.loads(json.dumps(asdict(expected)))


def test_rag_c06_embedding_cached():
    inner = FakeEmbedder({"q": unit(0)})
    cached = CachedEmbedder(inner)
    store = InMemoryRagStore(ROWS, vectors_for({("orders", "status"): unit(0)}))
    retriever = RagContextRetriever(store, cached, NAMESPACE)
    run(retriever.aretrieve(request()))
    run(retriever.aretrieve(request()))
    assert inner.calls == 1


def test_cached_embedder_disk_cache(tmp_path):
    inner = FakeEmbedder({"a": unit(1)})
    path = tmp_path / "cache.json"
    run(CachedEmbedder(inner, disk_path=path).aembed(["a"]))
    again = CachedEmbedder(inner, disk_path=path)
    assert run(again.aembed(["a"])) == [unit(1)]
    assert inner.calls == 1


def test_rag_columns_expands_keys_partition_and_bridge():
    # Hỏi danh mục theo đơn hàng: orders và products cần order_items làm cầu nối.
    assignments = {
        ("orders", "status"): unit(0),
        ("products", "category"): mix((0, 0.9), (7, 0.1)),
    }
    retriever, _ = build(assignments=assignments)
    context = run(retriever.aretrieve(request(top_k=2)))
    tables = {t.table_name: t for t in context.tables}
    assert set(tables) == {"orders", "products", "order_items"}
    bridge = {c.column_name for c in tables["order_items"].columns}
    assert bridge == {"id", "order_id", "product_id", "created_ym"}
    assert tables["order_items"].score == 0.0
    assert {"order_id", "status", "created_ym"} <= {
        c.column_name for c in tables["orders"].columns
    }
    joins = {(j.left, j.right) for j in context.join_hints}
    assert joins == {
        ("order_items.order_id", "orders.order_id"),
        ("order_items.product_id", "products.id"),
    }


def test_rag_tables_keeps_all_allowed_columns():
    retriever, _ = build(
        mode="rag_tables", assignments={("events", "browser"): unit(0)}
    )
    context = run(retriever.aretrieve(request()))
    events = next(t for t in context.tables if t.table_name == "events")
    assert len(events.columns) == 13  # 14 cột trừ ip_address


def test_full_bare_has_names_only():
    retriever, _ = build(mode="full_bare")
    context = run(retriever.aretrieve(request()))
    column = context.tables[0].columns[0]
    assert column.description_vi == "" and column.sample_values == ()
    assert context.join_hints == ()
    assert sum(len(t.columns) for t in context.tables) == 68


def test_full_mode_needs_no_embedder_call():
    retriever, embedder = build(mode="full")
    run(retriever.aretrieve(request()))
    assert embedder.calls == 0


def test_bridge_includes_every_shortest_path():
    assert bridge_tables({"distribution_centers", "order_items"}) == {
        "distribution_centers",
        "order_items",
        "inventory_items",
        "products",
    }
    assert bridge_tables({"events"}) == {"events"}


def test_examples_threshold_and_mmr_diversity():
    examples = [
        ExampleRow("FS01", "a", "SELECT 1", ("orders",), "easy", True),
        ExampleRow("FS02", "b", "SELECT 2", ("orders",), "easy", True),
        ExampleRow("FS03", "c", "SELECT 3", ("events",), "easy", True),
        ExampleRow("FS04", "d", "SELECT 4", ("users",), "easy", True),
    ]
    vectors = {
        "FS01": mix((0, 1.0), (1, 0.3)),
        "FS02": mix((0, 1.0), (1, 0.31)),  # gần trùng FS01
        "FS03": mix((0, 1.0), (2, 0.3)),
        "FS04": unit(5),  # dưới ngưỡng 0,50
    }
    retriever, _ = build(
        mode="full", examples=2, example_rows=examples, example_vectors=vectors
    )
    context = run(retriever.aretrieve(request()))
    assert [e.id for e in context.examples] == ["FS01", "FS03"]


def test_unverified_examples_excluded_by_default():
    examples = [ExampleRow("FS01", "a", "SELECT 1", ("orders",), "easy", False)]
    store = InMemoryRagStore(ROWS, {}, examples, {"FS01": unit(0)})
    assert run(store.match_examples(unit(0), 10)) == []


def test_supabase_store_calls_rpc_and_maps_errors():
    seen = {}

    def handler(req: httpx.Request) -> httpx.Response:
        seen["url"] = str(req.url)
        seen["key"] = req.headers.get("apikey")
        body = json.loads(req.content)
        assert body["match_count"] == 15 and body["query_embedding"].startswith("[")
        return httpx.Response(
            200,
            json=[
                {
                    "table_name": "orders",
                    "column_name": "status",
                    "data_type": "STRING",
                    "business_name_vi": "x",
                    "description_vi": "y",
                    "sample_values": [{"value": "Complete", "label_vi": "hoàn tất"}],
                    "score": 0.8,
                }
            ],
        )

    store = SupabaseRagStore(
        "https://example.supabase.co", "service", transport=httpx.MockTransport(handler)
    )
    rows = run(store.match_columns([0.0] * 1536, 15))
    assert (
        seen["url"].endswith("/rest/v1/rpc/match_schema_columns")
        and seen["key"] == "service"
    )
    assert rows[0][0].sample_values == (("Complete", "hoàn tất"),) and rows[0][1] == 0.8

    failing = SupabaseRagStore(
        "https://example.supabase.co",
        "service",
        transport=httpx.MockTransport(lambda r: httpx.Response(500)),
    )
    with pytest.raises(RetrievalUnavailableError):
        run(failing.match_columns([0.0] * 1536, 15))
    with pytest.raises(RetrievalUnavailableError):
        run(SupabaseRagStore("", "").match_columns([0.0] * 1536, 15))


def test_openai_embedder_requests_fixed_dimensions():
    seen = {}

    def handler(req: httpx.Request) -> httpx.Response:
        seen["url"] = str(req.url)
        seen["auth"] = req.headers.get("authorization")
        seen["body"] = json.loads(req.content)
        return httpx.Response(
            200, json={"data": [{"index": 0, "embedding": [0.1] * 1536}]}
        )

    embedder = OpenAIEmbedder(
        "https://token-api.fpt.ai/v1/",
        "Alibaba:Qwen3.7-Text-Embedding",
        "secret",
        transport=httpx.MockTransport(handler),
    )
    vectors = run(embedder.aembed(["Doanh thu tháng 9/2025"]))
    assert seen["url"] == "https://token-api.fpt.ai/v1/embeddings"
    assert seen["auth"] == "Bearer secret"
    assert seen["body"] == {
        "model": "Alibaba:Qwen3.7-Text-Embedding",
        "input": ["Doanh thu tháng 9/2025"],
        "dimensions": 1536,
    }
    assert len(vectors) == 1 and len(vectors[0]) == 1536


def test_openai_embedder_batches_at_most_20_texts_per_request():
    sizes: list[int] = []

    def handler(req: httpx.Request) -> httpx.Response:
        texts = json.loads(req.content)["input"]
        sizes.append(len(texts))
        return httpx.Response(
            200,
            json={
                "data": [
                    {"index": i, "embedding": [0.1] * 1536} for i in range(len(texts))
                ]
            },
        )

    embedder = OpenAIEmbedder(
        "https://token-api.fpt.ai/v1",
        "Alibaba:Qwen3.7-Text-Embedding",
        "secret",
        transport=httpx.MockTransport(handler),
    )
    vectors = run(embedder.aembed([f"câu {i}" for i in range(45)]))
    assert sizes == [20, 20, 5]
    assert len(vectors) == 45


def _counting_client(monkeypatch) -> list[httpx.AsyncClient]:
    created: list[httpx.AsyncClient] = []
    real = httpx.AsyncClient

    class Counting(real):
        def __init__(self, *args, **kwargs):
            super().__init__(*args, **kwargs)
            created.append(self)

    monkeypatch.setattr("querypilot.rag_retriever.httpx.AsyncClient", Counting)
    return created


def _ok_transport() -> httpx.MockTransport:
    def handler(req: httpx.Request) -> httpx.Response:
        texts = json.loads(req.content)["input"]
        return httpx.Response(
            200,
            json={
                "data": [
                    {"index": i, "embedding": [0.1] * 1536} for i in range(len(texts))
                ]
            },
        )

    return httpx.MockTransport(handler)


def test_openai_embedder_reuses_one_connection_across_calls(monkeypatch):
    created = _counting_client(monkeypatch)
    embedder = OpenAIEmbedder(
        "https://token-api.fpt.ai/v1",
        "Alibaba:Qwen3.7-Text-Embedding",
        "secret",
        transport=_ok_transport(),
    )

    async def two_questions():
        await embedder.aembed(["Doanh thu tháng 9/2025"])
        await embedder.aembed(["Số đơn hàng quý 2/2025"])

    run(two_questions())
    assert len(created) == 1


def test_openai_embedder_opens_new_connection_for_new_event_loop(monkeypatch):
    created = _counting_client(monkeypatch)
    embedder = OpenAIEmbedder(
        "https://token-api.fpt.ai/v1",
        "Alibaba:Qwen3.7-Text-Embedding",
        "secret",
        transport=_ok_transport(),
    )
    assert len(run(embedder.aembed(["câu 1"]))) == 1
    assert len(run(embedder.aembed(["câu 2"]))) == 1
    assert len(created) == 2


def test_openai_embedder_rejects_wrong_dimension():
    embedder = OpenAIEmbedder(
        "https://token-api.fpt.ai/v1",
        "Alibaba:Qwen3.7-Text-Embedding",
        "secret",
        transport=httpx.MockTransport(
            lambda r: httpx.Response(
                200, json={"data": [{"index": 0, "embedding": [0.1] * 1024}]}
            )
        ),
    )
    with pytest.raises(RetrievalUnavailableError):
        run(embedder.aembed(["x"]))
