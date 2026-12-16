import asyncio
import json
import time
from concurrent.futures import ThreadPoolExecutor
from dataclasses import replace
from datetime import UTC, datetime
from threading import Event
from unittest.mock import AsyncMock, Mock

import httpx
import pytest
from fastapi import HTTPException
from fastapi.testclient import TestClient
from google.api_core.exceptions import Conflict, NotFound

from querypilot import query_plan
from querypilot.main import app, current_user
from querypilot.preview_store import PreviewStore
from querypilot.query_plan import (
    EXECUTION_STALE,
    MISSING_CRITERION,
    MISSING_PERIOD,
    Services,
    StaticSchemaRetriever,
    dependencies,
    execution_stalled,
    missing_detail,
    recover_execution,
)
from querypilot.sql_policy import PolicyDenied
from querypilot.warehouse import ScanPreview, Warehouse


class Memory:
    def __init__(self):
        self.rows = {}

    async def history(self, user, conversation):
        return [
            s
            for (owner, _), s in self.rows.items()
            if owner == user and s["conversation_id"] == conversation
        ]

    async def create(self, user, snap):
        self.rows[user, snap["query_id"]] = snap.copy()

    async def save(self, user, snap):
        await self.create(user, snap)

    async def get(self, user, qid):
        return self.rows.get((user, qid))

    async def transition(self, user, current, updated):
        key = user, current["query_id"]
        row = self.rows.get(key)
        # Giống PreviewStore: lượt executing so khớp thêm _job_id và _executing_at.
        fields = ("status", "version")
        if current.get("status") == "executing":
            fields += ("_job_id", "_executing_at")
        if row is None or any(row.get(field) != current.get(field) for field in fields):
            return False
        self.rows[key] = updated.copy()
        return True


@pytest.fixture
def api():
    user = {"id": "u", "role": "analyst"}
    model = AsyncMock()
    warehouse = Mock()
    services = Services(
        Memory(), model, StaticSchemaRetriever(), lambda: warehouse, warehouse.audit
    )
    app.dependency_overrides.update(
        {current_user: lambda: user, dependencies: lambda: services}
    )
    yield TestClient(app), model, warehouse, user
    app.dependency_overrides.clear()


@pytest.mark.parametrize(
    "status,size,error",
    [
        ("ready", 123, None),
        ("awaiting_approval", 52428800, None),
        ("blocked", None, "ACCESS_DENIED"),
        ("blocked", 209715201, "COST_LIMIT"),
    ],
)
def test_http_preview(api, status, size, error):
    client, model, warehouse, user = api
    sql = "SELECT COUNT(*) FROM `querypilot-data01.thelook_ecommerce_dw.orders`"
    model.plan.return_value = {"question": "Đếm đơn quý III/2025"}
    model.sql.return_value = sql
    warehouse.preview.return_value = ScanPreview(status, sql, size, error)
    res = client.post("/api/v1/query/plan", json={"question": "Đếm đơn quý III/2025"})
    assert res.status_code == 202
    data = res.json()
    assert (
        set(data) == {"query_id", "conversation_id", "status"}
        and data["status"] == "analyzing"
    )

    path = "/api/v1/query/" + data["query_id"]
    snap = client.get(path).json()
    assert snap["status"] == status
    if error:
        assert snap["error"]["code"] == error
    else:
        assert (
            snap["version"],
            snap["estimated_bytes"],
            snap["sql"],
            snap["requires_approval"],
        ) == (1, size, sql, status == "awaiting_approval")
    warehouse.audit.assert_not_called()
    assert "event: snapshot" in client.get(path + "/events").text
    user["id"] = "other"
    assert (
        client.get(path).status_code == client.get(path + "/events").status_code == 404
    )
    assert (
        client.post(
            "/api/v1/query/plan",
            json={"question": "tiếp", "conversation_id": data["conversation_id"]},
        ).status_code
        == 404
    )


def start_execution_preview(api, status="awaiting_approval"):
    client, model, warehouse, _ = api
    sql = "SELECT COUNT(*) AS n FROM `querypilot-data01.thelook_ecommerce_dw.orders`"
    model.plan.return_value = {"question": "Đếm đơn Q3/2025"}
    model.sql.return_value = sql
    warehouse.preview.return_value = ScanPreview(status, sql, 52428800)
    receipt = client.post("/api/v1/query/plan", json={"question": "Đếm đơn"})
    assert receipt.status_code == 202
    return receipt.json()["query_id"], sql


def test_execute_requires_owner_approval_and_current_version(api):
    client, _, warehouse, user = api
    query_id, _ = start_execution_preview(api)
    body = {"query_id": query_id, "version": 1, "approved": False}
    response = client.post("/api/v1/query/execute", json=body)
    assert response.status_code == 409
    assert response.json()["error"]["code"] == "APPROVAL_REQUIRED"
    assert (
        client.get(f"/api/v1/query/{query_id}").json()["status"] == "awaiting_approval"
    )
    response = client.post(
        "/api/v1/query/execute", json={**body, "version": 2, "approved": True}
    )
    assert response.status_code == 409
    assert response.json()["error"]["code"] == "STALE_PLAN"
    user["id"] = "other"
    assert client.post("/api/v1/query/execute", json=body).status_code == 404
    warehouse.run.assert_not_called()


def test_execute_returns_snapshot_and_does_not_submit_twice(api):
    client, _, warehouse, _ = api
    query_id, sql = start_execution_preview(api)
    warehouse.run.return_value = {
        "status": "completed",
        "columns": ["n"],
        "rows": [{"n": 42}],
        "truncated": False,
    }
    body = {"query_id": query_id, "version": 1, "approved": True}
    response = client.post("/api/v1/query/execute", json=body)
    assert response.status_code == 202
    assert response.json()["status"] == "executing"
    result = client.get(f"/api/v1/query/{query_id}").json()
    assert result["status"] == "completed"
    assert result["sql"] == sql
    assert result["result"]["rows"] == [{"n": 42}]
    assert "id: 5" in client.get(f"/api/v1/query/{query_id}/events").text
    replay = client.post("/api/v1/query/execute", json=body)
    assert replay.status_code == 200
    assert replay.json() == result
    warehouse.run.assert_called_once()
    assert warehouse.run.call_args.kwargs["job_id"] == f"qp_{query_id}_v1"


def test_execute_replay_while_job_is_running(api):
    client, _, warehouse, _ = api
    query_id, _ = start_execution_preview(api)
    started = Event()
    finish = Event()

    def run(*args, **kwargs):
        started.set()
        assert finish.wait(timeout=5)
        return {"status": "completed", "columns": ["n"], "rows": [], "truncated": False}

    warehouse.run.side_effect = run
    body = {"query_id": query_id, "version": 1, "approved": True}
    with ThreadPoolExecutor(max_workers=1) as pool:
        first = pool.submit(client.post, "/api/v1/query/execute", json=body)
        try:
            assert started.wait(timeout=5)
            replay = client.post("/api/v1/query/execute", json=body)
            assert replay.status_code == 202
            assert replay.json()["status"] == "executing"
        finally:
            finish.set()
        assert first.result(timeout=5).status_code == 202
    assert client.get(f"/api/v1/query/{query_id}").json()["status"] == "completed"
    warehouse.run.assert_called_once()


def test_cost_increase_requires_new_approval(api):
    client, _, warehouse, _ = api
    query_id, _ = start_execution_preview(api, status="ready")
    warehouse.run.return_value = {
        "status": "awaiting_approval",
        "estimated_bytes": 80 * 1024**2,
    }
    body = {"query_id": query_id, "version": 1, "approved": True}
    assert client.post("/api/v1/query/execute", json=body).status_code == 202
    assert warehouse.run.call_args.args[3] is False
    assert (
        client.get(f"/api/v1/query/{query_id}").json()["status"] == "awaiting_approval"
    )


def test_expired_approval_must_not_execute(api, monkeypatch):
    monkeypatch.setattr(
        "querypilot.query_plan.approval_expires_at", lambda: "2000-01-01T00:00:00+00:00"
    )
    client, _, warehouse, _ = api
    query_id, _ = start_execution_preview(api)
    body = {"query_id": query_id, "version": 1, "approved": True}
    assert client.post("/api/v1/query/execute", json=body).status_code == 409
    assert client.get(f"/api/v1/query/{query_id}").json()["status"] == "cancelled"
    warehouse.run.assert_not_called()


@pytest.mark.parametrize("repair_error", [False, True])
def test_pending_audit_retries_without_overwriting_snapshot(repair_error):
    store = PreviewStore()
    snap = {"status": "completed", "_job_id": "qp_q_v1", "_audit_pending": True}
    initial = Mock(json=lambda: [{"snapshot": snap, "created_at": "now", "revision": 7}])
    store.request = AsyncMock(side_effect=[initial, HTTPException(500) if repair_error else Mock()])
    result = asyncio.run(store.get("u", "q"))
    assert result["status"] == "completed" and result["_revision"] == 7
    assert "_audit_pending" not in query_plan.public_snapshot(result)
    store.request.assert_called_with(
        "PATCH",
        {
            "user_id": "eq.u", "query_id": "eq.q", "revision": "eq.7",
            "snapshot->>_audit_pending": "eq.true",
        },
        json={"revision": 7},
    )


def test_store_transition_filters_owner_status_and_version():
    import asyncio

    store = PreviewStore()
    store.request = AsyncMock(
        side_effect=[Mock(json=lambda: [{"query_id": "q"}]), Mock(json=list)]
    )
    preview = {
        "query_id": "q",
        "version": 1,
        "status": "awaiting_approval",
        "_revision": 4,
    }
    executing = {**preview, "status": "executing", "_job_id": "qp_q_v1"}
    expected_snapshot = {k: v for k, v in executing.items() if k != "_revision"}
    assert asyncio.run(store.transition("u", preview, executing))
    assert executing["_revision"] == 5
    lost = dict(preview)
    assert not asyncio.run(store.transition("u", preview, lost))
    assert lost["_revision"] == 4
    store.request.assert_any_call(
        "PATCH",
        {
            "user_id": "eq.u",
            "query_id": "eq.q",
            "revision": "eq.4",
            "snapshot->>status": "eq.awaiting_approval",
            "snapshot->>version": "eq.1",
            "select": "query_id",
        },
        prefer="return=representation",
        json={"snapshot": expected_snapshot, "revision": 5},
    )


def test_clarify_then_resume(api):
    client, model, warehouse, _ = api
    model.plan.side_effect = [
        {"clarification": "Kỳ nào?"},
        {"question": "Đếm đơn Q3/2025"},
    ]
    model.sql.return_value = "SQL"
    warehouse.preview.return_value = ScanPreview("ready", "SQL", 100)
    first = client.post("/api/v1/query/plan", json={"question": "Đếm đơn"}).json()
    assert (
        client.get("/api/v1/query/" + first["query_id"]).json()[
            "clarification_question"
        ]
        == "Kỳ nào?"
    )
    second = client.post(
        "/api/v1/query/plan",
        json={"question": "Q3/2025", "conversation_id": first["conversation_id"]},
    ).json()
    assert client.get("/api/v1/query/" + second["query_id"]).json()["status"] == "ready"
    assert "Kỳ nào?" in str(model.plan.call_args)


def test_question_key_holding_a_question_to_user_is_a_clarification(api):
    client, model, warehouse, _ = api
    asked = "Bạn muốn doanh thu quý 3 năm 2025 theo tổng toàn công ty hay tách theo danh mục?"
    model.plan.return_value = {"question": asked}
    receipt = client.post("/api/v1/query/plan", json={"question": "Doanh thu Q3"}).json()
    snapshot = client.get("/api/v1/query/" + receipt["query_id"]).json()
    assert snapshot["status"] == "clarification"
    assert snapshot["clarification_question"] == asked
    model.sql.assert_not_called()
    warehouse.preview.assert_not_called()


def test_question_key_question_to_user_is_blocked_when_cannot_clarify(api):
    client, model, _, _ = api
    model.plan.side_effect = [
        {"clarification": "Kỳ nào?"},
        {"clarification": "Tháng nào?"},
        {"question": "Bạn muốn xem theo tháng hay theo quý?"},
    ]
    first = client.post("/api/v1/query/plan", json={"question": "Đếm đơn"}).json()
    for text in ("Gần đây", "Không rõ"):
        last = client.post(
            "/api/v1/query/plan",
            json={"question": text, "conversation_id": first["conversation_id"]},
        ).json()
    snapshot = client.get("/api/v1/query/" + last["query_id"]).json()
    assert snapshot["status"] == "blocked"
    assert snapshot["error"]["code"] == "INVALID_REQUEST"
    model.sql.assert_not_called()


def test_standalone_question_phrased_as_question_still_runs(api):
    client, model, warehouse, _ = api
    model.plan.return_value = {"question": "Doanh thu quý 3/2025 là bao nhiêu?"}
    model.sql.return_value = "SQL"
    warehouse.preview.return_value = ScanPreview("ready", "SQL", 100)
    receipt = client.post("/api/v1/query/plan", json={"question": "Doanh thu Q3"}).json()
    assert client.get("/api/v1/query/" + receipt["query_id"]).json()["status"] == "ready"
    model.sql.assert_called_once()


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("Bạn muốn doanh thu theo tổng hay theo danh mục?", True),
        ("bạn có muốn lọc theo quốc gia không", True),
        ("Anh/chị muốn xem quý nào", True),
        ("Bạn cần xem kỳ nào?", True),
        ("Vui lòng cho biết khoảng thời gian", True),
        ("Doanh thu muốn tính theo tổng hay theo danh mục?", True),
        ("Doanh thu quý 3/2025 là bao nhiêu?", False),
        ("Doanh thu tháng 7 hay tháng 8 cao hơn?", False),
        ("Đếm đơn hàng của bạn bè người dùng", False),
        ("Đếm đơn Q3/2025", False),
        ("Có bao nhiêu đơn bị hủy?", False),
    ],
)
def test_is_question_to_user(text, expected):
    from querypilot.query_plan import is_question_to_user

    assert is_question_to_user(text) is expected


def test_plan_uses_only_a_bigquery_dry_run(api):
    client, model, warehouse, _ = api
    model.plan.return_value = {"question": "Đếm đơn trên toàn bộ dữ liệu"}
    model.sql.return_value = (
        "SELECT COUNT(*) FROM `querypilot-data01.thelook_ecommerce_dw.orders`"
    )
    bigquery, audit = Mock(), Mock()
    bigquery.query.return_value.total_bytes_processed = 1_026_178
    warehouse.preview.side_effect = Warehouse(bigquery, audit).preview

    receipt = client.post(
        "/api/v1/query/plan", json={"question": "Đếm tất cả đơn"}
    ).json()
    result = client.get("/api/v1/query/" + receipt["query_id"]).json()
    assert result["estimated_bytes"] == 1_026_178
    assert result["status"] == "ready"
    bigquery.query.assert_called_once()
    assert bigquery.query.call_args.kwargs["job_config"].dry_run
    bigquery.query.return_value.result.assert_not_called()
    assert audit.call_args.args[0]["status"] == "ready"


def test_repeat_clarification_blocks_after_two_rounds_with_summary(api):
    client, model, warehouse, user = api
    summary_text = (
        "Mình hiểu bạn muốn xem số liệu đơn hàng, nhưng vẫn thiếu kỳ thời gian. "
        "Bạn có thể thử: (1) Đếm đơn Q3/2025 hoặc (2) Đếm đơn năm 2025."
    )
    model.plan.side_effect = [
        {"clarification": "Bạn muốn xem trong khoảng thời gian nào? Gợi ý: Q3/2025 hoặc năm 2025."},
        {"clarification": "Mình cần rõ hơn tháng hoặc quý cụ thể. Gợi ý: tháng 7/2025 hoặc Q3/2025."},
        {"summary": summary_text},
    ]
    first = client.post("/api/v1/query/plan", json={"question": "Đếm đơn"}).json()
    assert client.get("/api/v1/query/" + first["query_id"]).json()["status"] == "clarification"
    assert model.plan.call_args.args[2] is True

    second = client.post(
        "/api/v1/query/plan",
        json={"question": "Gần đây", "conversation_id": first["conversation_id"]},
    ).json()
    assert client.get("/api/v1/query/" + second["query_id"]).json()["status"] == "clarification"
    assert model.plan.call_args.args[2] is True

    third = client.post(
        "/api/v1/query/plan",
        json={"question": "Không rõ", "conversation_id": first["conversation_id"]},
    ).json()
    snapshot = client.get("/api/v1/query/" + third["query_id"]).json()
    assert snapshot["status"] == "blocked"
    assert snapshot["error"]["code"] == "INVALID_REQUEST"
    assert snapshot["error"]["message"] == summary_text
    assert model.plan.call_args.args[2] is False
    model.sql.assert_not_called()
    warehouse.preview.assert_not_called()
    warehouse.audit.assert_called_once_with(
        {
            "query_id": third["query_id"],
            "user_id": user["id"],
            "status": "blocked",
            "error_code": "INVALID_REQUEST",
        }
    )


def test_execute_generates_chart_spec_and_llm_insight(api):
    client, model, warehouse, _ = api
    query_id, _ = start_execution_preview(api, status="ready")
    warehouse.run.return_value = {
        "status": "completed",
        "columns": ["category", "net_revenue_usd"],
        "rows": [
            {"category": "Outerwear & Coats", "net_revenue_usd": "31245.50"},
            {"category": "Jeans", "net_revenue_usd": "24890.00"},
        ],
        "truncated": False,
    }
    from unittest.mock import DEFAULT

    from querypilot.admin_api import log_item
    from querypilot.step_metrics import gateway_attempt, record_usage

    def report_usage(*args):
        gateway_attempt()
        record_usage({"prompt_tokens": 42, "completion_tokens": 12})
        return DEFAULT

    model.summarize.side_effect = report_usage
    model.summarize.return_value = (
        "Outerwear & Coats dẫn đầu doanh thu thuần quý 3/2025 với 31.245,50 USD "
        "(đã loại đơn hủy và hoàn trả)."
    )
    res = client.post(
        "/api/v1/query/execute",
        json={"query_id": query_id, "version": 1, "approved": False},
    )
    assert res.status_code == 202
    snap = client.get(f"/api/v1/query/{query_id}").json()
    assert snap["status"] == "completed"
    assert snap["result"]["chart_spec"] == {
        "type": "bar",
        "x": "category",
        "y": "net_revenue_usd",
    }
    assert "_step_metrics" not in snap
    stored = app.dependency_overrides[dependencies]().store.rows["u", query_id]
    metrics = log_item({
        "step_metrics": stored["_step_metrics"], "created_at": "2026-12-16T00:00:00Z"
    })["step_metrics"]
    assert metrics[-1]["prompt_tokens"] == 42
    assert metrics[-1]["completion_tokens"] == 12
    assert [m["step"] for m in metrics] == [
        "planner", "rag", "sql_generation", "estimate", "execute", "insight"
    ]
    assert "Outerwear & Coats" in snap["result"]["insight"]
    model.summarize.assert_called_once()


def test_execute_falls_back_to_deterministic_insight_when_llm_fails(api, caplog):
    caplog.set_level("INFO", logger="uvicorn.error.querypilot")
    client, model, warehouse, _ = api
    query_id, _ = start_execution_preview(api, status="ready")
    warehouse.run.return_value = {
        "status": "completed",
        "columns": ["category", "net_revenue_usd"],
        "rows": [
            {"category": "Jeans", "net_revenue_usd": 1000.0},
            {"category": "Tops", "net_revenue_usd": 2500.0},
        ],
        "truncated": False,
    }
    model.summarize.side_effect = TimeoutError("LLM timeout")
    client.post(
        "/api/v1/query/execute",
        json={"query_id": query_id, "version": 1, "approved": False},
    )
    snap = client.get(f"/api/v1/query/{query_id}").json()
    assert snap["status"] == "completed"
    assert snap["result"]["chart_spec"] == {
        "type": "bar",
        "x": "category",
        "y": "net_revenue_usd",
    }
    assert "Tops" in snap["result"]["insight"]
    steps = [json.loads(r.message) for r in caplog.records if r.name == "uvicorn.error.querypilot"]
    assert [event["step"] for event in steps[-2:]] == ["execute", "insight"]
    assert steps[-1]["query_id"] == query_id
    assert steps[-1]["error_type"] == "TimeoutError"
    assert "LLM timeout" not in caplog.text


@pytest.mark.parametrize(
    "exception,status,code",
    [
        (TimeoutError(), "failed", "INTERNAL_ERROR"),
        (PolicyDenied("Restricted"), "blocked", "ACCESS_DENIED"),
    ],
)
def test_dependency_failure_updates_snapshot_and_audits(api, exception, status, code):
    client, model, warehouse, user = api
    model.plan.return_value = {"question": "Đếm đơn Q3/2025"}
    model.sql.side_effect = exception
    receipt = client.post("/api/v1/query/plan", json={"question": "Đếm đơn"}).json()
    snapshot = client.get("/api/v1/query/" + receipt["query_id"]).json()
    assert snapshot["status"] == status
    assert snapshot["error"]["code"] == code
    warehouse.preview.assert_not_called()
    warehouse.audit.assert_called_once_with(
        {
            "query_id": receipt["query_id"],
            "user_id": user["id"],
            "status": status,
            "error_code": code,
        }
    )


def test_plan_denies_write_or_pii_before_sql_generation(api):
    client, model, warehouse, user = api
    model.plan.return_value = {"denied": True}
    receipt = client.post("/api/v1/query/plan", json={"question": "Xóa các đơn bị hủy"}).json()
    snapshot = client.get("/api/v1/query/" + receipt["query_id"]).json()
    assert snapshot["status"] == "blocked"
    assert snapshot["error"]["code"] == "ACCESS_DENIED"
    model.sql.assert_not_called()
    warehouse.preview.assert_not_called()
    warehouse.audit.assert_called_once_with(
        {
            "query_id": receipt["query_id"],
            "user_id": user["id"],
            "status": "blocked",
            "error_code": "ACCESS_DENIED",
        }
    )



@pytest.mark.parametrize(
    ("decision", "question", "code", "starts"),
    [
        ({"denied": True}, "Xóa các đơn bị hủy", "ACCESS_DENIED",
         "QueryPilot chỉ hỗ trợ đọc và phân tích dữ liệu."),
        ({"denied": True, "reason": "sensitive"}, "Email 10 khách mua nhiều nhất",
         "ACCESS_DENIED", "Câu hỏi cần thông tin cá nhân"),
        ({"out_of_scope": True}, "Thời tiết Hà Nội hôm nay", "INVALID_REQUEST",
         "Câu hỏi này nằm ngoài phạm vi của QueryPilot."),
    ],
)
def test_plan_block_states_specific_reason(api, decision, question, code, starts):
    client, model, warehouse, _ = api
    model.plan.return_value = decision
    receipt = client.post("/api/v1/query/plan", json={"question": question}).json()
    snapshot = client.get("/api/v1/query/" + receipt["query_id"]).json()
    assert snapshot["status"] == "blocked"
    assert snapshot["error"]["code"] == code
    assert snapshot["error"]["message"].startswith(starts)
    model.sql.assert_not_called()
    warehouse.preview.assert_not_called()

def test_plan_requires_login_and_valid_body(api):
    client, model, _, _ = api
    response = client.post("/api/v1/query/plan", json={"question": "   "})
    assert response.status_code == 422
    assert response.json()["error"]["code"] == "INVALID_REQUEST"
    app.dependency_overrides.pop(current_user)
    assert (
        client.post("/api/v1/query/plan", json={"question": "Đếm đơn"}).status_code
        == 401
    )
    model.plan.assert_not_called()


@pytest.mark.parametrize(
    ("standalone", "expected"),
    [
        # #36 BUG-01: US-05 AC1 thiếu kỳ báo cáo, US-06 AC2 "bán chạy" chưa rõ tiêu chí.
        ("Doanh thu theo danh mục", MISSING_PERIOD),
        ("Top 10 sản phẩm bán chạy năm 2025", MISSING_CRITERION),
    ],
)
def test_missing_period_or_criterion_is_clarified(api, standalone, expected):
    client, model, warehouse, _ = api
    model.plan.return_value = {"question": standalone}
    receipt = client.post("/api/v1/query/plan", json={"question": standalone}).json()
    snapshot = client.get("/api/v1/query/" + receipt["query_id"]).json()
    assert snapshot["status"] == "clarification"
    assert snapshot["clarification_question"] == expected
    model.sql.assert_not_called()
    warehouse.preview.assert_not_called()


@pytest.mark.parametrize(
    "text",
    [
        "Doanh thu theo danh mục năm 2025",
        "Doanh thu theo danh mục từ trước đến nay",
        "Doanh thu quý này",
        "Top 10 sản phẩm bán chạy theo số lượng bán ra năm 2025",
        "Sản phẩm sắp hết hàng tại kho Chicago",
        "Chênh lệch giữa giá niêm yết và giá bán trung bình theo danh mục",
        "Số đơn đang xử lý tính đến nay",
        "Số khách hàng theo quốc gia",
    ],
)
def test_complete_questions_pass_the_detail_check(text):
    assert missing_detail(text) is None


def test_best_seller_criterion_is_judged_on_user_words(api):
    # Planner tự thêm "theo doanh thu" nhưng người dùng chưa nói: vẫn phải hỏi lại.
    client, model, _warehouse, _ = api
    model.plan.return_value = {"question": "Top 10 sản phẩm bán chạy theo doanh thu năm 2025"}
    receipt = client.post(
        "/api/v1/query/plan", json={"question": "Top 10 sản phẩm bán chạy năm 2025"}
    ).json()
    snapshot = client.get("/api/v1/query/" + receipt["query_id"]).json()
    assert snapshot["clarification_question"] == MISSING_CRITERION
    model.sql.assert_not_called()


@pytest.mark.parametrize("answer", ["Theo doanh thu", "Tùy bạn"])
def test_best_seller_answer_or_delegation_resumes(api, answer):
    client, model, warehouse, _ = api
    model.plan.side_effect = [
        {"question": "Top 10 sản phẩm bán chạy năm 2025"},
        {"question": "Top 10 sản phẩm bán chạy theo doanh thu năm 2025"},
    ]
    model.sql.return_value = "SQL"
    warehouse.preview.return_value = ScanPreview("ready", "SQL", 100)
    first = client.post(
        "/api/v1/query/plan", json={"question": "Top 10 sản phẩm bán chạy năm 2025"}
    ).json()
    second = client.post(
        "/api/v1/query/plan",
        json={"question": answer, "conversation_id": first["conversation_id"]},
    ).json()
    assert client.get("/api/v1/query/" + second["query_id"]).json()["status"] == "ready"


# --- Review 11/12 P1: lượt kẹt "executing" khi không lưu được kết quả --------------------


def _wait_status(client, query_id, status, tries=100):
    for _ in range(tries):
        snap = client.get(f"/api/v1/query/{query_id}").json()
        if snap["status"] == status:
            return snap
        time.sleep(0.02)
    raise AssertionError(f"still {snap['status']}")


def test_stalled_execution_recovers_result_by_job_id(api, monkeypatch):
    monkeypatch.setattr(query_plan, "SAVE_BACKOFF_SECONDS", 0)
    _, _, warehouse, user = api
    store = app.dependency_overrides[dependencies]().store
    query_id, _ = start_execution_preview(api)
    warehouse.run.return_value = {
        "status": "completed", "columns": ["n"], "rows": [{"n": 7}], "truncated": False,
    }
    real_transition = store.transition
    outage = {"on": True}

    async def flaky(user_id, current, updated):
        if outage["on"] and updated.get("status") == "completed":
            raise HTTPException(500, "Supabase down")
        return await real_transition(user_id, current, updated)

    store.transition = flaky
    body = {"query_id": query_id, "version": 1, "approved": True}
    with TestClient(app) as client:
        assert client.post("/api/v1/query/execute", json=body).status_code == 202
        # Hết 3 lần ghi: lượt vẫn executing, gửi lại chỉ nhận 202 và chưa phục hồi (chưa quá hạn).
        assert client.get(f"/api/v1/query/{query_id}").json()["status"] == "executing"
        assert client.post("/api/v1/query/execute", json=body).status_code == 202
        assert warehouse.run.call_count == 1

        outage["on"] = False
        row = store.rows[user["id"], query_id]
        row["_executing_at"] = (datetime.now(UTC) - EXECUTION_STALE).isoformat()
        snap = _wait_status(client, query_id, "completed")
    assert snap["result"]["rows"] == [{"n": 7}]
    assert warehouse.run.call_count == 2
    jobs = {call.kwargs["job_id"] for call in warehouse.run.call_args_list}
    assert jobs == {f"qp_{query_id}_v1"}
    assert warehouse.run.call_args.args[3] is True  # giữ nguyên quyết định duyệt


def test_recovery_claim_is_exclusive(api):
    _, _, warehouse, user = api
    store = app.dependency_overrides[dependencies]().store
    query_id, _ = start_execution_preview(api)
    stalled = {
        **store.rows[user["id"], query_id],
        "status": "executing",
        "_job_id": f"qp_{query_id}_v1",
        "_executing_at": (datetime.now(UTC) - EXECUTION_STALE).isoformat(),
    }
    store.rows[user["id"], query_id] = dict(stalled)
    warehouse.run.return_value = {
        "status": "completed", "columns": [], "rows": [], "truncated": False,
    }
    services = app.dependency_overrides[dependencies]()

    async def both():
        await asyncio.gather(
            recover_execution(services, user["id"], stalled),
            recover_execution(services, user["id"], stalled),
        )

    asyncio.run(both())
    assert warehouse.run.call_count == 1


def test_fresh_execution_is_not_stalled():
    now = datetime.now(UTC)
    snap = {"status": "executing", "_job_id": "j", "_executing_at": now.isoformat()}
    assert not execution_stalled(snap, now + EXECUTION_STALE / 2)
    assert execution_stalled(snap, now + EXECUTION_STALE)
    assert not execution_stalled({**snap, "status": "completed"}, now + EXECUTION_STALE)


def test_warehouse_reads_existing_job_instead_of_running_twice():
    client = Mock()
    client.query.return_value.total_bytes_processed = 10
    sql = "SELECT COUNT(*) AS n FROM `querypilot-data01.thelook_ecommerce_dw.orders` WHERE created_ym = 202507"
    warehouse = Warehouse(client, Mock())

    def query(sql_text, **kwargs):
        if "job_id" in kwargs:
            raise Conflict("Already Exists: Job qp_q_v1")
        return client.query.return_value

    client.query.side_effect = query
    job = client.get_job.return_value
    job.result.return_value = [{"n": 3}]
    job.total_bytes_processed = 10
    out = warehouse.run(sql, "q", "u", job_id="qp_q_v1")
    assert out["status"] == "completed" and out["rows"] == [{"n": 3}]
    client.get_job.assert_called_once_with("qp_q_v1")



# --- Review 11/12 P2: ngưỡng tồn kho lấy từ cấu hình Admin ------------------------------


def test_sql_prompt_uses_configured_low_stock_threshold(api):
    client, model, warehouse, _ = api
    services = app.dependency_overrides[dependencies]()
    services_with_threshold = Services(
        services.store, model, services.retriever, services.warehouse, services.audit,
        lambda: 7,
    )
    app.dependency_overrides[dependencies] = lambda: services_with_threshold
    sql = "SELECT COUNT(*) FROM `querypilot-data01.thelook_ecommerce_dw.inventory_items`"
    model.plan.return_value = {"question": "Sản phẩm sắp hết hàng ở kho Chicago"}
    model.sql.return_value = sql
    warehouse.preview.return_value = ScanPreview("ready", sql, 10)
    client.post("/api/v1/query/plan", json={"question": "Sản phẩm sắp hết hàng ở Chicago"})
    context = model.sql.call_args.args[1]
    assert "low_stock_threshold = 7" in context and "dưới 7 đơn vị" in context


def test_runtime_policy_carries_low_stock_threshold():
    from querypilot.admin_store import AdminStore

    def handler(request):
        if request.url.path.endswith("/system_settings"):
            return httpx.Response(200, json=[{"key": "low_stock_threshold", "value": 9}])
        return httpx.Response(200, json=[])

    store = AdminStore("https://x.invalid", "k", transport=httpx.MockTransport(handler))
    assert store.runtime_policy().low_stock_threshold == 9


def test_current_low_stock_falls_back_on_error(monkeypatch):
    def boom():
        raise RuntimeError("supabase down")

    monkeypatch.setattr(query_plan, "load_runtime_policy", boom)
    assert query_plan.current_low_stock() == 3


# --- Review 11/12 lần 2 -------------------------------------------------------------------

SQL_ORDERS = (
    "SELECT COUNT(*) AS n FROM `querypilot-data01.thelook_ecommerce_dw.orders` "
    "WHERE created_ym = 202507"
)


def _done_job(rows):
    job = Mock()
    job.result.return_value = rows
    job.total_bytes_processed = 10
    return job


@pytest.mark.parametrize("stage", ["submit", "result"])
def test_first_timeout_preserves_job_until_recovery(api, stage):
    client, _, _, user = api
    qid, sql = start_execution_preview(api)
    original = app.dependency_overrides[dependencies]()
    bq = Mock()
    job = _done_job([{"n": 42}])
    bq.get_job.return_value = job
    bq.query.side_effect = [
        Mock(total_bytes_processed=80 * 1024**2),
        TimeoutError() if stage == "submit" else job,
    ]
    if stage == "result":
        job.result.side_effect = [TimeoutError(), [{"n": 42}]]
    events = []
    wh = Warehouse(bq, events.append)
    svc = replace(original, warehouse=lambda: wh)
    app.dependency_overrides[dependencies] = lambda: svc
    body = {"query_id": qid, "version": 1, "approved": True}
    assert client.post("/api/v1/query/execute", json=body).status_code == 202
    row = svc.store.rows[user["id"], qid]
    assert row["status"] == "executing" and row["sql"] == sql and row["_approved"]
    assert [e["status"] for e in events] == ["planning", "executing"]
    row["_executing_at"] = (datetime.now(UTC) - EXECUTION_STALE).isoformat()
    asyncio.run(recover_execution(svc, user["id"], row))
    done = client.post("/api/v1/query/execute", json=body).json()
    assert done["status"] == "completed" and done["result"]["rows"] == [{"n": 42}]
    assert bq.query.call_count == 2  # Một dry-run và một lần gửi.
    bq.get_job.assert_called_once_with(f"qp_{qid}_v1", timeout=15)
    assert events[-1]["estimated_bytes"] == row["estimated_bytes"]
    assert events[-1]["approved_by"] == user["id"]


def test_pre_submit_audit_timeout_never_submits():
    bq = Mock()
    bq.query.return_value.total_bytes_processed = 1
    audit = Mock(side_effect=[None, TimeoutError(), None])
    with pytest.raises(TimeoutError):
        Warehouse(bq, audit).run(SQL_ORDERS, "q", "u")
    assert bq.query.call_count == 1
    assert bq.query.call_args.kwargs["job_config"].dry_run


def test_recovery_reads_finished_job_without_dry_run():
    client = Mock()
    client.get_job.return_value = _done_job([{"n": 5}])
    audit = Mock()
    out = Warehouse(client, audit).run(SQL_ORDERS, "q", "u", job_id="qp_q_v1", recover=True)
    assert out["rows"] == [{"n": 5}]
    client.query.assert_not_called()  # không dry-run, không gửi job mới, không hỏi duyệt lại
    assert audit.call_args.args[0]["status"] == "completed"


def test_recovery_submits_when_job_never_started():
    client = Mock()
    client.get_job.side_effect = NotFound("no job")
    client.query.return_value.total_bytes_processed = 10
    client.query.return_value.result.return_value = [{"n": 1}]
    out = Warehouse(client, Mock()).run(SQL_ORDERS, "q", "u", job_id="qp_q_v1", recover=True)
    assert out["rows"] == [{"n": 1}]
    assert client.query.call_count == 2  # dry-run rồi chạy thật đúng một lần


def test_recovery_still_checks_permissions():
    client = Mock()
    client.get_job.return_value = _done_job([{"email": "x"}])
    sql = "SELECT email FROM `querypilot-data01.thelook_ecommerce_dw.users`"
    with pytest.raises(PolicyDenied):
        Warehouse(client, Mock()).run(sql, "q", "u", job_id="qp_q_v1", recover=True)


def test_audit_failure_after_success_keeps_result():
    client = Mock()
    client.query.return_value.total_bytes_processed = 10
    client.query.return_value.result.return_value = [{"n": 2}]

    def audit(event):
        if event["status"] == "completed":
            raise TimeoutError("supabase timeout")

    out = Warehouse(client, audit).run(SQL_ORDERS, "q", "u", job_id="qp_q_v1")
    assert out["status"] == "completed" and out["rows"] == [{"n": 2}]


def test_snapshot_keeps_processed_bytes_for_audit_repair(api):
    client, _, _, user = api
    qid, _ = start_execution_preview(api, status="ready")
    svc = app.dependency_overrides[dependencies]()
    bq = Mock()
    bq.query.side_effect = [Mock(total_bytes_processed=100), _done_job([{"n": 2}])]
    audit = Mock(side_effect=[None, None, TimeoutError(), TimeoutError()])
    wh = Warehouse(bq, audit)
    app.dependency_overrides[dependencies] = lambda: replace(svc, warehouse=lambda: wh)
    body = {"query_id": qid, "version": 1, "approved": False}
    assert client.post("/api/v1/query/execute", json=body).status_code == 202
    assert audit.call_count == 4
    row = svc.store.rows[user["id"], qid]
    assert row["status"] == "completed" and row["_processed_bytes"] == 10
    assert "_processed_bytes" not in client.get(f"/api/v1/query/{qid}").json()
    assert bq.query.call_count == 2


def test_transient_error_during_recovery_keeps_executing(api):
    _, _, warehouse, user = api
    services = app.dependency_overrides[dependencies]()
    query_id, _ = start_execution_preview(api)
    stalled = {
        **services.store.rows[user["id"], query_id],
        "status": "executing",
        "_job_id": f"qp_{query_id}_v1",
        "_executing_at": (datetime.now(UTC) - EXECUTION_STALE).isoformat(),
    }
    services.store.rows[user["id"], query_id] = dict(stalled)
    warehouse.run.side_effect = TimeoutError("dry-run timeout")
    asyncio.run(recover_execution(services, user["id"], stalled))
    row = services.store.rows[user["id"], query_id]
    assert row["status"] == "executing" and row["_recoveries"] == 1
    assert warehouse.run.call_args.kwargs["recover"] is True

    # Hết số lần phục hồi thì mới chốt failed.
    exhausted = {**row, "_recoveries": query_plan.MAX_RECOVERIES,
                 "_executing_at": (datetime.now(UTC) - EXECUTION_STALE).isoformat()}
    services.store.rows[user["id"], query_id] = dict(exhausted)
    asyncio.run(recover_execution(services, user["id"], exhausted))
    assert services.store.rows[user["id"], query_id]["status"] == "failed"



def test_aggregate_over_empty_period_returns_no_rows():
    # E2E-38: SUM trên kỳ không có dữ liệu trả 1 dòng toàn null. api_spec: dữ liệu trống trả rows rỗng.
    from querypilot.query_plan import drop_empty_rows

    assert drop_empty_rows([{"net_revenue": None}]) == []
    assert drop_empty_rows([{"n": 0}]) == [{"n": 0}]
    assert drop_empty_rows([{"a": None, "b": 1}]) == [{"a": None, "b": 1}]
