from unittest.mock import AsyncMock, Mock

import pytest
from fastapi.testclient import TestClient

from querypilot.main import app, current_user
from querypilot.query_plan import Services, StaticSchemaRetriever, dependencies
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


def test_repeat_clarification_blocks_without_generating_sql(api):
    client, model, warehouse, user = api
    model.plan.return_value = {"clarification": "Kỳ nào?"}
    first = client.post("/api/v1/query/plan", json={"question": "Đếm đơn"}).json()
    second = client.post(
        "/api/v1/query/plan",
        json={"question": "Không rõ", "conversation_id": first["conversation_id"]},
    ).json()
    snapshot = client.get("/api/v1/query/" + second["query_id"]).json()
    assert snapshot["status"] == "blocked"
    assert snapshot["error"]["code"] == "INVALID_REQUEST"
    assert model.plan.call_args.args[2] is False
    model.sql.assert_not_called()
    warehouse.preview.assert_not_called()
    warehouse.audit.assert_called_once_with(
        {
            "query_id": second["query_id"],
            "user_id": user["id"],
            "status": "blocked",
            "error_code": "INVALID_REQUEST",
        }
    )


@pytest.mark.parametrize(
    "exception,status,code",
    [
        (TimeoutError(), "failed", "INTERNAL_ERROR"),
        (PolicyDenied("Restricted"), "blocked", "ACCESS_DENIED"),
    ],
)
def test_dependency_failure_updates_snapshot_and_audits(api, exception, status, code):
    client, model, warehouse, user = api
    model.plan.return_value = {"question": "Đếm đơn"}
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
