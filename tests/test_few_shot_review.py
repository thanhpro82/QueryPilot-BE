"""BE #60: approval, eligibility and the public review contract."""

import asyncio
import json
from types import SimpleNamespace
from unittest.mock import AsyncMock, Mock
from uuid import uuid4

import httpx
import pytest
from fastapi import HTTPException
from fastapi.testclient import TestClient

from querypilot import few_shot as fs
from querypilot.admin_store import RuntimePolicy
from querypilot.main import app, current_user
from querypilot.query_plan import dependencies
from querypilot.rag_retriever import CachedEmbedder, OpenAIEmbedder
from querypilot.sql_policy import PUBLIC_COLUMNS

URL = "/api/v1/admin/few-shot"
SQL = "SELECT COUNT(DISTINCT order_id) AS n FROM `querypilot-data01.thelook_ecommerce_dw.orders` WHERE created_ym = 202509"
ID, USER = str(uuid4()), str(uuid4())


def snapshot():
    return {
        "query_id": ID,
        "question": "Tháng 9 thì sao?",
        "_standalone_question": "Số đơn tháng 9/2025?",
        "status": "completed",
        "sql": SQL,
        "estimated_bytes": 42,
        "_processed_bytes": 42,
        "result": {"rows": [{"n": 42}] * 5},
    }


def test_sql_fingerprint():
    digest = fs.fingerprint(SQL)
    assert digest == fs.fingerprint(
        " -- ignored\n" + SQL.replace("SELECT ", "select    ") + ";"
    )
    assert digest != fs.fingerprint(SQL.replace("202509", "202409"))
    for val in ("M", "f", "F  "):
        assert fs.fingerprint("SELECT 'F'") != fs.fingerprint(f"SELECT '{val}'")


@pytest.mark.parametrize(
    "changes",
    [
        {"estimated_bytes": 50 * 1024**2},
        {"_processed_bytes": 50 * 1024**2},
        {"estimated_bytes": None},
        {"status": "failed"},
        {"result": {"rows": []}},
        {"_standalone_question": None},
        {"question": "test@example.invalid"},
        {"sql": SQL.replace("order_id", "email")},
        {"sql": "DELETE FROM orders"},
    ],
)
def test_skip_ineligible(changes):
    assert fs.candidate({**snapshot(), **changes}, USER, PUBLIC_COLUMNS) is None


def test_safe_sample():
    s = snapshot()
    s["estimated_bytes"] = 50 * 1024**2 - 1
    s["result"]["rows"][0] = {"n": "test@example.invalid", "user_id": 123}
    item = fs.candidate(s, USER, PUBLIC_COLUMNS)
    assert len(item["sample_rows"]) == 3
    assert "test@example" not in str(item) and "user_id" not in item["sample_rows"][0]
    assert item["original_question"] != item["question_vi"]
    assert item["tables_used"] == ["orders"]
    assert fs.candidate(s, USER, {"orders": {"created_ym"}}) is None


@pytest.fixture
def api(monkeypatch):
    from querypilot import query_plan

    # Each scenario starts with an independent quota for the shared test user.
    monkeypatch.setattr(query_plan, "feedback_limit", query_plan.FeedbackLimit())
    row = dict.fromkeys(fs.PUBLIC)
    row.update(fs.candidate(snapshot(), USER, PUBLIC_COLUMNS))
    row.update(
        id=ID,
        created_at="2026-12-14T00:00:00Z",
        updated_at="2026-12-14T00:00:00Z",
        feedback_withdrawn=False,
        embedding="private",
    )

    def rest(req):
        if req.method == "PATCH":
            assert req.url.params["updated_at"] == "eq." + row["updated_at"]
            assert req.url.params["status"] == "eq." + row["status"]
            row.update(json.loads(req.content))
        return httpx.Response(200, json=[row])

    store = fs.ReviewStore(
        "https://example.invalid", "test", transport=httpx.MockTransport(rest)
    )
    store.runtime_policy = Mock(return_value=RuntimePolicy(1, 2, PUBLIC_COLUMNS))
    store.user_emails = lambda ids: {USER: "analyst@example.invalid"}
    user = {"id": str(uuid4()), "role": "admin"}
    monkeypatch.setitem(app.dependency_overrides, current_user, lambda: user)
    monkeypatch.setitem(app.dependency_overrides, fs.review_store, lambda: store)

    def gateway(req):
        body = json.loads(req.content)
        assert body["input"] == [row["question_vi"]] and body["dimensions"] == 1536
        return httpx.Response(
            200, json={"data": [{"index": 0, "embedding": [1] * 1536}]}
        )

    monkeypatch.setattr(
        fs,
        "settings",
        lambda: SimpleNamespace(
            embedding_key=lambda: "test",
            embedding_base_url="https://example.invalid",
            embedding_model="Alibaba:Qwen3.7-Text-Embedding",
        ),
    )
    monkeypatch.setattr(
        fs,
        "OpenAIEmbedder",
        lambda *args: OpenAIEmbedder(*args, transport=httpx.MockTransport(gateway)),
    )
    with TestClient(app) as client:
        yield client, user, row, store


def test_admin_review(api):
    client, user, row, _ = api
    item = client.get(URL).json()["items"][0]
    assert item["created_by_email"] == "analyst@example.invalid"
    assert (
        "embedding" not in item and "created_by" not in item and "sql_hash" not in item
    )
    path = f"{URL}/{ID}"

    def toggle(value):
        return client.patch(path, json={"is_verified": value})

    assert toggle(True).status_code == 409
    assert toggle(1).status_code == 422
    result = client.post(path + "/approve").json()
    assert result["is_verified"] and result["approved_by"] == user["id"]
    assert len(json.loads(row["embedding"])) == 1536 and "embedding" not in result
    assert client.post(path + "/reject").json()["error"]["code"] == "REVIEW_CONFLICT"
    assert toggle(False).json()["status"] == "disabled"
    assert toggle(True).json()["status"] == "approved"


def test_reject(api):
    client, _, row, _ = api
    path = f"{URL}/{ID}"
    assert client.post(path + "/reject").json()["status"] == "rejected"
    assert client.patch(path, json={"is_verified": True}).status_code == 409
    assert row["embedding"] == "private" and not row["is_verified"]


def test_analyst(api):
    client, user, _, _ = api
    user["role"] = "analyst"
    path = f"{URL}/{ID}"
    for r in [
        client.get(URL),
        client.post(path + "/reject"),
        client.post(path + "/approve"),
        client.patch(path, json={"is_verified": True}),
    ]:
        assert r.status_code == 403 and r.json()["error"]["code"] == "ACCESS_DENIED"


def test_policy_change_embedding_error_and_race(api, monkeypatch):
    client, _, row, store = api
    path = f"{URL}/{ID}/approve"
    store.runtime_policy.return_value = RuntimePolicy(1, 2, {"orders": {"created_ym"}})
    assert client.post(path).status_code == 403
    store.runtime_policy.return_value = RuntimePolicy(1, 2, PUBLIC_COLUMNS)
    with monkeypatch.context() as patch:
        patch.setattr(OpenAIEmbedder, "aembed", AsyncMock(return_value=[[0] * 1536]))
        assert client.post(path).status_code == 503
    assert row["status"] == "pending"
    store._call = Mock(side_effect=[[row], [], []])
    assert client.post(path).status_code == 409
    assert client.post(path).status_code == 404


def test_cursor(api):
    client, _, row, store = api
    store._call = Mock(side_effect=[[row] * 51, []])
    page = client.get(URL).json()
    assert len(page["items"]) == 50 and page["next_cursor"]
    assert (
        client.get(URL, params={"cursor": page["next_cursor"]}).json()["next_cursor"]
        is None
    )
    assert ID in store._call.call_args.kwargs["params"]["or"]
    assert client.get(URL + "?cursor=bad").status_code == 422
    assert client.get(URL + "?status=rejected").status_code == 422


@pytest.mark.parametrize("mode", ["cached", "miss", "unavailable", "duplicate"])
def test_feedback_flow(api, monkeypatch, mode):
    client, user, _, store = api
    user.update(id=USER, role="analyst")
    store.insert = Mock()
    store.duplicate = Mock(return_value=mode == "duplicate")
    monkeypatch.setattr(fs, "review_store", lambda: store)
    embed = AsyncMock(return_value=[[1] * 1536])
    cache = CachedEmbedder(SimpleNamespace(model="qwen", aembed=embed))
    snap = snapshot()
    if mode == "cached":
        asyncio.run(cache.aembed([snap["_standalone_question"]]))
        embed.reset_mock()
    if mode == "unavailable":
        embed.side_effect = RuntimeError()
    match = AsyncMock(
        return_value=[(SimpleNamespace(question_vi="Câu tương tự"), 0.99, [])]
    )
    services = SimpleNamespace(
        store=SimpleNamespace(
            get=AsyncMock(return_value=snap), transition=AsyncMock(return_value=True)
        ),
        retriever=SimpleNamespace(
            embedder=cache, store=SimpleNamespace(match_examples=match)
        ),
    )
    monkeypatch.setitem(app.dependency_overrides, dependencies, lambda: services)

    def rate(value):
        return client.post("/api/v1/feedback", json={"query_id": ID, "rating": value})

    assert rate("down").status_code == 204
    store.insert.assert_not_called()
    assert rate("up").status_code == 204
    assert embed.await_count == int(mode in ("miss", "unavailable"))
    if mode == "duplicate":
        store.insert.assert_not_called()
    else:
        store.insert.assert_called_once()
        item = store.insert.call_args.args[0]
        assert (
            item["status"] == "pending"
            and not item["is_verified"]
            and "embedding" not in item
        )
        assert ("similar_example" in item) == (mode != "unavailable")
    services.store.transition.return_value = False
    assert rate("up").status_code == 409


def test_legacy_duplicate():
    store = fs.ReviewStore("https://example.invalid", "test")
    store._call = Mock(side_effect=[[], [{"sql_query": SQL}]])
    assert store.duplicate(fs.fingerprint(SQL))
    with pytest.raises(HTTPException) as e:
        fs.ReviewStore(
            "https://example.invalid",
            "test",
            transport=httpx.MockTransport(lambda req: httpx.Response(500)),
        ).page("pending", None)
    assert e.value.status_code == 503


def test_raw_identifier_alias_has_no_sample():
    snap = snapshot()
    snap["sql"] = SQL.replace("COUNT(DISTINCT order_id)", "order_id")
    item = fs.candidate(snap, USER, PUBLIC_COLUMNS)
    assert item is None or item["sample_rows"] == []


def test_seed_fingerprints_are_unique_and_match_execution_sql():
    from querypilot.rag_indexer import ROOT, load_examples
    from querypilot.sql_policy import validate

    seeds = load_examples(ROOT / "seeds/few_shot_examples.json")
    hashes = {fs.fingerprint(e.sql_query) for e in seeds}
    assert len(hashes) == len(seeds)
    for e in seeds:
        assert fs.fingerprint(validate(e.sql_query)) in hashes


DW = "querypilot-data01.thelook_ecommerce_dw"
TOP = (
    "WITH s AS (SELECT p.id AS product_id, p.name AS product_name, COUNT(*) AS sold "
    f"FROM `{DW}.order_items` AS oi JOIN `{DW}.products` AS p ON oi.product_id = p.id "
    "GROUP BY p.id, p.name) SELECT product_id, product_name, sold FROM s"
)


def test_product_ranking_keeps_its_sample():
    snap = {**snapshot(), "sql": TOP}
    snap["result"] = {"rows": [{"product_id": 7, "product_name": "Áo", "sold": 3}]}
    item = fs.candidate(snap, USER, PUBLIC_COLUMNS)
    assert item["sample_rows"] == snap["result"]["rows"]
    snap["sql"] = f"SELECT id, name FROM `{DW}.products`"
    snap["result"] = {"rows": [{"id": 7, "name": "Áo"}]}
    assert fs.candidate(snap, USER, PUBLIC_COLUMNS)["sample_rows"] == [
        {"id": 7, "name": "Áo"}
    ]


@pytest.mark.parametrize(
    "sql",
    [
        f"SELECT u.id AS product_id FROM `{DW}.users` AS u",
        f"SELECT id FROM `{DW}.users`",
        f"SELECT o.user_id AS product_id FROM `{DW}.orders` AS o",
        f"WITH s AS (SELECT id FROM `{DW}.users`) SELECT id AS product_id FROM s",
        f"WITH p AS (SELECT id AS product_id FROM `{DW}.users`) SELECT p.product_id FROM p",
    ],
)
def test_customer_identifier_never_passes_as_product(sql):
    snap = {**snapshot(), "sql": sql, "result": {"rows": [{"product_id": 7, "id": 7}]}}
    item = fs.candidate(snap, USER, PUBLIC_COLUMNS)
    assert item is None or item["sample_rows"] == []
