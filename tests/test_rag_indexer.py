import asyncio
import json
from dataclasses import replace
from pathlib import Path
from urllib.parse import parse_qs, urlparse

import httpx
import pytest

from querypilot.rag_indexer import (
    SupabaseRagWriter,
    SupabaseSchemaIndexer,
    example_payload,
    schema_payload,
    seed,
    seed_id,
)
from querypilot.rag_retriever import embedding_text, load_examples, load_schema_rows
from querypilot.retrieval import RetrievalUnavailableError

ROOT = Path(__file__).resolve().parents[1]
ROWS = load_schema_rows(ROOT / "seeds/schema_metadata.json")
EXAMPLES = load_examples(ROOT / "seeds/few_shot_examples.json")
DIM = 1536


class FakeEmbedder:
    model = "fake"

    def __init__(self) -> None:
        self.texts: list[str] = []

    async def aembed(self, texts):
        self.texts.extend(texts)
        return [[0.5] * DIM for _ in texts]


def run(coro):
    return asyncio.run(coro)


def writer(handler) -> SupabaseRagWriter:
    return SupabaseRagWriter(
        "https://example.supabase.co", "service", transport=httpx.MockTransport(handler)
    )


def test_seed_id_is_stable_and_distinct():
    assert seed_id("schema", "orders", None) == seed_id("schema", "orders", None)
    assert seed_id("schema", "orders", None) != seed_id("schema", "orders", "status")
    assert seed_id("example", "FS01") != seed_id("schema", "FS01", None)
    ids = {seed_id("schema", r.table_name, r.column_name) for r in ROWS}
    assert len(ids) == len(ROWS)


def test_schema_payload_matches_migration_columns():
    embedder = FakeEmbedder()
    payload = run(schema_payload(ROWS, embedder))
    assert len(payload) == len(ROWS)
    first = payload[0]
    assert set(first) == {
        "id",
        "table_name",
        "column_name",
        "data_type",
        "business_name_vi",
        "description_vi",
        "sample_values",
        "is_allowed",
        "embedding",
    }
    assert (
        first["embedding"].startswith("[") and first["embedding"].count(",") == DIM - 1
    )
    tables = {r.table_name: r for r in ROWS if r.column_name is None}
    assert embedder.texts == [embedding_text(r, tables[r.table_name]) for r in ROWS]
    with_samples = next(p for p in payload if p["sample_values"])
    assert set(with_samples["sample_values"][0]) == {"value", "label_vi"}
    blocked = [p for p in payload if not p["is_allowed"]]
    assert blocked, "Dòng bị chặn vẫn được nạp với is_allowed = false"


def test_example_payload_keeps_verification_flag_and_embeds_question():
    embedder = FakeEmbedder()
    examples = [replace(EXAMPLES[0], is_verified=False), *EXAMPLES[1:]]
    payload = run(example_payload(examples, embedder))
    assert len(payload) == len(examples)
    assert [p["is_verified"] for p in payload] == [e.is_verified for e in examples]
    assert any(e.is_verified for e in examples)
    assert not payload[0]["is_verified"]
    assert embedder.texts == [e.question_vi for e in examples]
    assert payload[0]["id"] == seed_id("example", EXAMPLES[0].id)
    assert payload[0]["tables_used"] == list(EXAMPLES[0].tables_used)
    assert payload[0]["source"] == "curated"


def test_seed_upserts_both_tables_idempotently():
    calls = []

    def handler(req: httpx.Request) -> httpx.Response:
        if req.method == "GET":
            return httpx.Response(200, json=[])
        calls.append(req)
        return httpx.Response(201, json=[])

    counts = run(seed(writer(handler), ROWS, EXAMPLES, FakeEmbedder()))
    assert counts == {"schema_metadata": len(ROWS), "few_shot_examples": len(EXAMPLES)}
    assert [urlparse(str(c.url)).path for c in calls] == [
        "/rest/v1/schema_metadata",
        "/rest/v1/few_shot_examples",
    ]
    for c in calls:
        assert c.method == "POST"
        assert parse_qs(urlparse(str(c.url)).query)["on_conflict"] == ["id"]
        assert "resolution=merge-duplicates" in c.headers["prefer"]
        assert c.headers["apikey"] == "service"


def test_seed_skips_sql_already_owned_by_feedback(capsys):
    """Mẫu mới trùng SQL với mẫu từ phản hồi không được làm hỏng cả lượt nạp."""
    taken = run(example_payload(EXAMPLES[:1], FakeEmbedder()))[0]["sql_hash"]
    sent = []

    def handler(req: httpx.Request) -> httpx.Response:
        if req.method == "GET":
            return httpx.Response(200, json=[{"id": "feedback-1", "sql_hash": taken}])
        if req.url.path.endswith("few_shot_examples"):
            sent.extend(json.loads(req.content))
        return httpx.Response(201, json=[])

    counts = run(seed(writer(handler), ROWS, EXAMPLES, FakeEmbedder()))
    assert counts["few_shot_examples"] == len(EXAMPLES) - 1 == len(sent)
    assert taken not in {row["sql_hash"] for row in sent}
    assert EXAMPLES[0].question_vi in capsys.readouterr().out


@pytest.mark.parametrize("api_style", [False, True])
def test_areindex_column_row_uses_table_row_and_patches_embedding(api_style):
    column = next(
        r for r in ROWS if r.column_name == "status" and r.table_name == "orders"
    )
    table = next(r for r in ROWS if r.table_name == "orders" and r.column_name is None)
    column_id = seed_id("schema", "orders", "status")
    patched = {}

    def as_json(row, row_id):
        return {
            "id": row_id,
            "table_name": row.table_name,
            "column_name": row.column_name,
            "data_type": row.data_type,
            "business_name_vi": row.business_name_vi,
            "description_vi": row.description_vi,
            "sample_values": [
                {"value": v, "label_vi": lbl} for v, lbl in row.sample_values
            ],
            "is_allowed": row.is_allowed,
        }

    def handler(req: httpx.Request) -> httpx.Response:
        query = parse_qs(urlparse(str(req.url)).query)
        by_uuid = query.get("id") == [f"eq.{column_id}"]
        by_name = query.get("table_name") == ["eq.orders"] and query.get(
            "column_name"
        ) == ["eq.status"]
        if req.method == "GET" and (by_uuid or by_name):
            return httpx.Response(200, json=[as_json(column, column_id)])
        if req.method == "GET" and query.get("column_name") == ["is.null"]:
            assert query["table_name"] == ["eq.orders"]
            return httpx.Response(200, json=[as_json(table, "t")])
        if req.method == "PATCH":
            assert query["id"] == [f"eq.{column_id}"]
            patched.update(json.loads(req.content))
            return httpx.Response(200, json=[{"id": column_id}])
        return httpx.Response(400)

    embedder = FakeEmbedder()
    # api_spec.md dùng id dạng `orders.status` cho PATCH /admin/schema.
    target = "orders.status" if api_style else column_id
    run(SupabaseSchemaIndexer(writer(handler), embedder).areindex(target))
    assert embedder.texts == [embedding_text(column, table)]
    assert patched["embedding"].startswith("[") and "updated_at" in patched


def test_areindex_missing_row_raises_lookup_error():
    indexer = SupabaseSchemaIndexer(
        writer(lambda req: httpx.Response(200, json=[])), FakeEmbedder()
    )
    with pytest.raises(LookupError):
        run(indexer.areindex(seed_id("schema", "orders", "nope")))


def test_areindex_infrastructure_error_is_unavailable():
    indexer = SupabaseSchemaIndexer(
        writer(lambda req: httpx.Response(503)), FakeEmbedder()
    )
    with pytest.raises(RetrievalUnavailableError):
        run(indexer.areindex(seed_id("schema", "orders", "status")))


def test_areindex_table_id_reads_table_row_only():
    table = next(r for r in ROWS if r.table_name == "orders" and r.column_name is None)
    seen = []

    def handler(req: httpx.Request) -> httpx.Response:
        query = parse_qs(urlparse(str(req.url)).query)
        seen.append((req.method, query))
        if req.method == "GET":
            return httpx.Response(
                200,
                json=[
                    {
                        "id": "11111111-1111-5111-8111-111111111111",
                        "table_name": "orders",
                        "column_name": None,
                        "business_name_vi": table.business_name_vi,
                        "description_vi": table.description_vi,
                        "sample_values": [],
                        "is_allowed": True,
                    }
                ],
            )
        return httpx.Response(200, json=[])

    embedder = FakeEmbedder()
    run(SupabaseSchemaIndexer(writer(handler), embedder).areindex("orders"))
    assert seen[0][1]["column_name"] == ["is.null"]
    assert [m for m, _ in seen] == ["GET", "PATCH"]
    assert seen[1][1]["id"] == ["eq.11111111-1111-5111-8111-111111111111"]
    assert embedder.texts == [embedding_text(table, table)]
