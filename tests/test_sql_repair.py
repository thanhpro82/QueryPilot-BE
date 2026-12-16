"""Exercise the actual planning graph and warehouse with no external I/O."""

import asyncio
from dataclasses import replace
from unittest.mock import AsyncMock, Mock

import pytest
from google.api_core.exceptions import BadRequest, Forbidden

from querypilot.preview_model import PreviewModel
from querypilot.query_plan import Services, StaticSchemaRetriever, process_plan
from querypilot.retrieval import FewShotExample
from querypilot.sql_policy import PUBLIC_COLUMNS
from querypilot.warehouse import APPROVAL, LIMIT, Warehouse

TABLE = "`querypilot-data01.thelook_ecommerce_dw.orders`"
GOOD = f"SELECT COUNT(*) FROM {TABLE}"
BAD = GOOD + " WHERE"
UNKNOWN = f"SELECT typo FROM {TABLE}"
QUESTION = "Đếm đơn năm 2025"


def run(sql, fixes=(), sizes=(1,), columns=None):
    client, model, store = Mock(), AsyncMock(), AsyncMock()
    model.plan.return_value = {"question": QUESTION}
    model.sql.return_value = sql
    model.repair_sql.side_effect = fixes
    client.query.side_effect = [
        n if isinstance(n, Exception) else Mock(total_bytes_processed=n) for n in sizes
    ]
    events = []
    services = Services(
        store,
        model,
        StaticSchemaRetriever(),
        lambda: Warehouse(client, events.append, allowed_columns=columns),
        events.append,
    )
    asyncio.run(
        process_plan(
            services,
            {"query_id": "q", "conversation_id": "c", "question": QUESTION},
            {"id": "u", "role": "analyst"},
            [],
        )
    )
    snap = store.save.await_args.args[1]
    assert snap["_repair_attempts"] == model.repair_sql.await_count
    steps = [m["step"] for m in snap["_step_metrics"]]
    assert steps.count("sql_repair") == snap["_repair_attempts"]
    assert all(c.kwargs["job_config"].dry_run for c in client.query.call_args_list)
    assert [e["status"] for e in events if e["status"] != "planning"] == [
        snap["status"]
    ]
    return snap, model, client


def test_repair_reuses_examples_outside_shared_context(monkeypatch):
    retrieve = StaticSchemaRetriever.aretrieve
    example = FewShotExample("FS1", "Ví dụ riêng", GOOD, ("orders",), "easy", 1.0)

    async def with_example(self, request):
        return replace(await retrieve(self, request), examples=(example,))

    monkeypatch.setattr(StaticSchemaRetriever, "aretrieve", with_example)
    _, model, _ = run(BAD, [GOOD])
    for call in (model.sql.await_args, model.repair_sql.await_args):
        assert call.kwargs["examples"] == (example,)
        assert example.question_vi not in call.args[1]
        assert '"examples"' not in call.args[1]


@pytest.mark.parametrize("sql", [BAD, UNKNOWN])
def test_second_round_and_hitl(sql):
    snap, model, client = run(sql, [f"SELECT wrong FROM {TABLE}", GOOD], [APPROVAL])
    assert snap["status"] == "awaiting_approval" and snap["requires_approval"]
    assert model.repair_sql.await_count == 2 and client.query.call_count == 1


@pytest.mark.parametrize(
    "sql",
    [
        f"DELETE FROM {TABLE}",
        f"SELECT email FROM {TABLE}",
        GOOD + ";" + GOOD,
        UNKNOWN.replace("typo", "typo, cost"),
        BAD.replace("COUNT(*)", "email"),
        UNKNOWN + "; DROP TABLE foo",
        "SELECT * FROM `unknown.foreign.orders`",
        "SELECT * FROM `thelook_ecommerce_dw.events` WHERE city='x'",
    ],
)
def test_policy_never_retries(sql):
    snap, model, client = run(sql)
    assert snap["error"]["code"] == "ACCESS_DENIED"
    client.query.assert_not_called()
    model.repair_sql.assert_not_awaited()


def test_hidden_column_after_first_error():
    columns = {**PUBLIC_COLUMNS, "orders": PUBLIC_COLUMNS["orders"] - {"gender"}}
    snap, model, _ = run(UNKNOWN.replace("typo", "typo, gender"), columns=columns)
    assert snap["error"]["code"] == "ACCESS_DENIED"
    model.repair_sql.assert_not_awaited()


def test_fix_revalidated_and_no_extra_call():
    snap, model, client = run(BAD, [f"SELECT email FROM {TABLE}"])
    assert snap["error"]["code"] == "ACCESS_DENIED"
    client.query.assert_not_called()
    model.repair_sql.assert_awaited_once()


@pytest.mark.parametrize(
    "fixes",
    [[BAD.replace("FROM", "  FROM ")], [UNKNOWN, BAD], [UNKNOWN, GOOD + " WHERE ("]],
)
def test_duplicate_or_exhausted(fixes):
    snap, model, _ = run(BAD, fixes)
    assert snap["status"] == "blocked" and model.repair_sql.await_count == len(fixes)


@pytest.mark.parametrize(
    "error", [Forbidden("private"), BadRequest("quota"), TimeoutError()]
)
def test_infrastructure_stops(error):
    snap, model, _ = run(GOOD, sizes=[error])
    assert snap["status"] == "failed"
    model.repair_sql.assert_not_awaited()


def test_cost_after_repair():
    snap, model, _ = run(BAD, [GOOD], [LIMIT + 1])
    assert snap["error"]["code"] == "COST_LIMIT"
    model.repair_sql.assert_awaited_once()


def test_bad_request_uses_safe_hint():
    error = BadRequest("Unrecognized name: typo. Did you mean email? private")
    snap, model, client = run(GOOD + " LIMIT 1", [GOOD], [error, 1])
    assert snap["status"] == "ready" and client.query.call_count == 2
    assert "private" not in str(model.repair_sql.await_args) and "private" not in str(
        snap
    )


def test_repair_prompt():
    model = PreviewModel()
    model.complete = AsyncMock(return_value={"sql": GOOD})
    asyncio.run(model.sql(QUESTION, "orders"))
    asyncio.run(model.repair_sql(QUESTION, "orders", BAD, "syntax", set()))
    (system, _), (repair, body) = [c.args for c in model.complete.await_args_list]
    assert system == repair and body["previous_sql"] == BAD
    assert "email" not in repair.lower() and "cost" not in repair.lower()


def test_literal_whitespace_is_preserved():
    from querypilot.sql_repair import sql_key

    assert sql_key("SELECT 'A B'") != sql_key("SELECT 'A  B'")
    assert sql_key("SELECT   'F'") == sql_key("SELECT 'F'")


def test_cost_before_any_repair():
    snap, model, _ = run(GOOD, sizes=[LIMIT + 1])
    assert snap["error"]["code"] == "COST_LIMIT"
    model.repair_sql.assert_not_awaited()


def test_repair_service_timeout_is_final():
    snap, model, _ = run(BAD, [TimeoutError("private")])
    assert snap["status"] == "failed" and "private" not in str(snap)
    model.repair_sql.assert_awaited_once()


def test_disabled_column_stays_hidden_in_context_glossary_and_sql_error():
    model = PreviewModel()
    model.complete = AsyncMock(return_value={"sql": GOOD})
    asyncio.run(
        model.repair_sql(
            "traffic_source",
            "users.traffic_source, email",
            BAD,
            "traffic_source " + "x" * 350,
            {"traffic_source"},
        )
    )
    system, body = model.complete.await_args.args
    assert len(body["repair_hint"]) <= 300
    assert "traffic_source" not in system and "traffic_source" not in str(body)
    assert "email" not in system.lower()


def test_no_repair_for_non_query_bad_request():
    err = BadRequest(
        "Syntax error", errors=[{"reason": "accessDenied", "message": "Syntax error"}]
    )
    snap, model, _ = run(GOOD, sizes=[err])
    assert snap["status"] == "failed"
    model.repair_sql.assert_not_awaited()


def test_two_dry_run_failures_then_success():
    error = BadRequest("No matching signature for function COUNT")
    snap, model, client = run(
        GOOD + " LIMIT 2", [GOOD + " LIMIT 1", GOOD], [error, error, 2]
    )
    assert snap["status"] == "ready" and model.repair_sql.await_count == 2
    assert client.query.call_count == 3


def test_manual_preview_has_no_repair():
    events = []
    result = Warehouse(Mock(), events.append).preview(UNKNOWN, "q", "u")
    assert not result.repair_hint and events[-1]["status"] == "blocked"


def test_step_log_tracks_each_repair_and_estimate(caplog):
    import json

    caplog.set_level("INFO", logger="uvicorn.error.querypilot")
    run(BAD, [UNKNOWN, GOOD])
    events = [json.loads(r.message) for r in caplog.records if r.name == "uvicorn.error.querypilot"]
    assert [event["step"] for event in events] == [
        "planner", "rag", "sql_generation", "estimate", "sql_repair",
        "estimate", "sql_repair", "estimate",
    ]
    assert all(event["query_id"] == "q" for event in events)
