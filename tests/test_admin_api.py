import json
from datetime import UTC, datetime, timedelta
from typing import Any
from unittest.mock import AsyncMock, Mock

import httpx
import pytest
from fastapi import HTTPException
from fastapi.testclient import TestClient

from querypilot import warehouse as warehouse_module
from querypilot.admin_api import (
    AdminServices,
    decode_cursor,
    default_services,
    encode_cursor,
    redact,
)
from querypilot.admin_store import (
    NO_FILTER,
    AccountExists,
    AdminStore,
    AdminStoreError,
    LogFilter,
    RuntimePolicy,
    SettingsConflict,
    clear_email_cache,
    load_runtime_policy,
)
from querypilot.config import settings
from querypilot.main import app, current_user
from querypilot.sql_policy import PolicyDenied, checked_tree
from querypilot.warehouse import Warehouse

ADMIN = {
    "id": "11111111-1111-1111-1111-111111111111",
    "email": "a@x.org",
    "role": "admin",
}
ANALYST = {
    "id": "22222222-2222-2222-2222-222222222222",
    "email": "b@x.org",
    "role": "analyst",
}
ORDERS = "SELECT COUNT(*) AS n FROM `querypilot-data01.thelook_ecommerce_dw.orders`"


def seed_rows() -> list[dict[str, Any]]:
    def row(table: str, column: str | None, **extra: Any) -> dict[str, Any]:
        return {
            "id": f"uuid-{table}-{column}",
            "table_name": table,
            "column_name": column,
            "business_name_vi": f"{table}.{column}",
            "description_vi": "Mô tả",
            "sample_values": [],
            "is_allowed": True,
            "updated_by": None,
            "updated_at": "2026-12-01T00:00:00+00:00",
            **extra,
        }

    return [
        row("orders", None),
        row(
            "orders",
            "status",
            sample_values=[{"value": "Complete", "label_vi": "Hoàn tất"}],
        ),
        row("orders", "num_of_item"),
        row("products", None),
        row("products", "category"),
        row("products", "cost"),
        row("users", None, is_allowed=False),
        row("users", "email"),
        row("secret_table", None),
    ]


class FakeStore(AdminStore):
    """Kho trong bộ nhớ, giữ đúng hợp đồng các phương thức của AdminStore."""

    def __init__(self) -> None:
        self.schema = seed_rows()
        self.values: dict[str, int] = {}
        self.saved: list[dict[str, int]] = []
        self.logs: list[dict[str, Any]] = []
        self.log_calls: list[tuple[tuple[str, str] | None, int]] = []
        self.filters: list[LogFilter] = []
        self.emails: dict[str, str] = {}
        self.users: list[dict[str, Any]] = []
        self.created: list[tuple[str, str, str]] = []
        self.email_calls: list[list[str]] = []

    def list_schema(self):
        return [dict(r) for r in self.schema]

    def get_schema(self, table, column):
        for r in self.schema:
            if (r["table_name"], r["column_name"]) == (table, column):
                return dict(r)
        return None

    def patch_schema(self, table, column, values):
        for r in self.schema:
            if (r["table_name"], r["column_name"]) == (table, column):
                r.update(values)
                return dict(r)
        return None

    def read_settings(self):
        base = {
            "hitl_threshold_bytes": 52428800,
            "max_bytes_billed": 209715200,
            "low_stock_threshold": 3,
        }
        return {**base, **self.values}

    def update_settings(self, changes, user_id, now):
        merged = {**self.read_settings(), **changes}
        if merged["hitl_threshold_bytes"] > merged["max_bytes_billed"]:
            raise SettingsConflict("conflict")
        self.save_settings(changes, user_id, now)
        return self.read_settings()

    def save_settings(self, changes, user_id, now):
        self.values.update(changes)
        self.saved.append({"user": user_id, "now": now, **changes})  # type: ignore[dict-item]

    def list_users(self):
        return [dict(u) for u in self.users]

    def create_user(self, email, password, role):
        if any(u["email"] == email for u in self.users):
            raise AccountExists(email)
        if password == "weakpass":
            raise ValueError("weak_password")
        self.created.append((email, password, role))
        item = {"id": U1, "email": email, "role": role, "created_at": "2026-12-11T00:00:00Z", "last_sign_in_at": None}
        self.users.append(item)
        return item

    def user_emails(self, ids):
        self.email_calls.append(sorted(ids))
        return {i: self.emails[i] for i in ids if i in self.emails}

    def list_logs(self, after, limit, filters=NO_FILTER):
        self.log_calls.append((after, limit))
        self.filters.append(filters)

        def utc(r):
            return datetime.fromisoformat(r["created_at"]).astimezone(UTC)

        rows = [
            r
            for r in self.logs
            if (filters.start is None or utc(r) >= datetime.fromisoformat(filters.start))
            and (filters.end is None or utc(r) < datetime.fromisoformat(filters.end))
            and (filters.user_id is None or r["user_id"] == filters.user_id)
        ]
        rows = sorted(rows, key=lambda r: (r["created_at"], r["query_id"]), reverse=True)
        if after is not None:
            rows = [
                r
                for r in rows
                if (
                    datetime.fromisoformat(r["created_at"]).astimezone(UTC).isoformat(),
                    r["query_id"],
                )
                < after
            ]
        return rows[:limit]


@pytest.fixture
def api():
    store = FakeStore()
    reindex = AsyncMock()
    state = {"user": ADMIN}
    app.dependency_overrides[current_user] = lambda: state["user"]
    app.dependency_overrides[default_services] = lambda: AdminServices(store, reindex)
    yield TestClient(app), store, reindex, state
    app.dependency_overrides.clear()


def message(response) -> str:
    return response.json()["error"]["message"]


ENDPOINTS = [
    ("get", "/api/v1/admin/schema", None),
    ("patch", "/api/v1/admin/schema", {"id": "orders", "is_allowed": True}),
    ("get", "/api/v1/admin/settings", None),
    ("patch", "/api/v1/admin/settings", {"low_stock_threshold": 5}),
    ("get", "/api/v1/logs", None),
]


@pytest.mark.parametrize(("method", "path", "body"), ENDPOINTS)
def test_requires_login(method, path, body):
    response = getattr(TestClient(app), method)(
        path, **({"json": body} if body else {})
    )
    assert response.status_code == 401
    assert response.json()["error"]["code"] == "UNAUTHENTICATED"


@pytest.mark.parametrize(("method", "path", "body"), ENDPOINTS)
def test_analyst_is_denied(api, method, path, body):
    client, store, _, state = api
    state["user"] = ANALYST
    response = getattr(client, method)(path, **({"json": body} if body else {}))
    assert response.status_code == 403
    assert response.json()["error"]["code"] == "ACCESS_DENIED"
    assert store.saved == [] and store.log_calls == []


def test_get_schema_lists_effective_permissions(api):
    client, *_ = api
    response = client.get("/api/v1/admin/schema")
    assert response.status_code == 200
    items = {i["id"]: i for i in response.json()["items"]}
    assert set(items["orders.status"]) == {
        "id",
        "table_name",
        "column_name",
        "business_name_vi",
        "description_vi",
        "sample_values",
        "is_allowed",
        "updated_by",
        "updated_at",
    }
    assert items["orders"]["column_name"] is None
    assert items["orders.status"]["sample_values"] == ["Complete"]
    assert items["orders.status"]["is_allowed"] is True
    # Chưa từng sửa thì updated_by và updated_at cùng null.
    assert items["orders.status"]["updated_by"] is None
    assert items["orders.status"]["updated_at"] is None
    # Cột bị cấm bởi chính sách server luôn hiệu lực false dù cờ lưu là true.
    assert items["products.cost"]["is_allowed"] is False
    assert items["users.email"]["is_allowed"] is False
    # Bảng bị tắt làm mất quyền các cột.
    assert items["users"]["is_allowed"] is False


def test_patch_schema_saves_and_records_editor(api):
    client, store, reindex, _ = api
    response = client.patch(
        "/api/v1/admin/schema",
        json={
            "id": "orders.status",
            "description_vi": "Trạng thái của đơn theo TheLook",
        },
    )
    assert response.status_code == 200
    body = response.json()
    assert body["id"] == "orders.status"
    assert body["description_vi"] == "Trạng thái của đơn theo TheLook"
    assert body["updated_by"] == ADMIN["id"]
    stamp = datetime.fromisoformat(body["updated_at"])
    assert body["updated_at"].endswith("Z")
    assert abs(datetime.now(UTC) - stamp) < timedelta(seconds=10)
    assert (
        store.get_schema("orders", "status")["description_vi"] == body["description_vi"]
    )
    reindex.assert_awaited_once_with("orders.status")


def test_patch_schema_table_record_and_sample_values(api):
    client, store, _reindex, _ = api
    response = client.patch(
        "/api/v1/admin/schema",
        json={
            "id": "orders.status",
            "sample_values": ["Complete", "Hotline 0912345678 a@b.vn"],
        },
    )
    assert response.status_code == 200
    assert response.json()["sample_values"] == ["Complete", "Hotline [số] [email]"]
    stored = store.get_schema("orders", "status")["sample_values"]
    assert stored[0] == {"value": "Complete", "label_vi": "Hoàn tất"}  # giữ nhãn cũ
    table = client.patch(
        "/api/v1/admin/schema", json={"id": "orders", "business_name_vi": "Đơn hàng"}
    )
    assert table.json()["column_name"] is None
    assert table.json()["business_name_vi"] == "Đơn hàng"


def test_disabling_table_removes_column_permission_without_losing_column_flags(api):
    client, store, reindex, _ = api
    response = client.patch(
        "/api/v1/admin/schema", json={"id": "orders", "is_allowed": False}
    )
    assert response.status_code == 200 and response.json()["is_allowed"] is False
    items = {i["id"]: i for i in client.get("/api/v1/admin/schema").json()["items"]}
    assert items["orders.status"]["is_allowed"] is False
    assert store.get_schema("orders", "status")["is_allowed"] is True
    reindex.assert_not_awaited()  # is_allowed không đổi văn bản nhúng
    client.patch("/api/v1/admin/schema", json={"id": "orders", "is_allowed": True})
    items = {i["id"]: i for i in client.get("/api/v1/admin/schema").json()["items"]}
    assert items["orders.status"]["is_allowed"] is True


def test_patch_column_when_table_disabled_reports_effective_false(api):
    client, *_ = api
    response = client.patch(
        "/api/v1/admin/schema", json={"id": "users.email", "description_vi": "x"}
    )
    assert response.json()["is_allowed"] is False


def test_patch_schema_unknown_id(api):
    client, *_ = api
    for schema_id in ("orders.nope", "nope", "bad id!", "a.b.c"):
        response = client.patch(
            "/api/v1/admin/schema", json={"id": schema_id, "description_vi": "x"}
        )
        assert response.status_code == 404, schema_id
        assert response.json()["error"]["code"] == "NOT_FOUND"


@pytest.mark.parametrize(
    "target", ["products.cost", "users.email", "secret_table", "orders.not_in_policy"]
)
def test_enabling_forbidden_sources_is_denied(api, target):
    client, store, _reindex, _ = api
    if target == "orders.not_in_policy":
        store.schema.append({**seed_rows()[1], "column_name": "not_in_policy"})
    before = [dict(r) for r in store.schema]
    response = client.patch(
        "/api/v1/admin/schema", json={"id": target, "is_allowed": True}
    )
    assert response.status_code == 403
    assert response.json()["error"]["code"] == "ACCESS_DENIED"
    assert store.schema == before


def test_disabling_forbidden_source_is_fine(api):
    client, *_ = api
    response = client.patch(
        "/api/v1/admin/schema", json={"id": "products.cost", "is_allowed": False}
    )
    assert response.status_code == 200 and response.json()["is_allowed"] is False


@pytest.mark.parametrize(
    "body",
    [
        {},
        {"id": "orders"},
        {"id": "orders", "unknown": 1},
        {"id": "orders", "description_vi": 5},
        {"id": "orders", "description_vi": None},
        {"id": "orders", "description_vi": ""},
        {"id": "orders", "is_allowed": "true"},
        {"id": "orders", "is_allowed": 1},
        {"id": "orders", "sample_values": "Complete"},
        {"id": "orders", "sample_values": [1]},
        {"id": 5, "is_allowed": True},
        {"description_vi": "thiếu id"},
        [],
    ],
)
def test_patch_schema_validation(api, body):
    client, store, _reindex, _ = api
    before = [dict(r) for r in store.schema]
    response = client.patch("/api/v1/admin/schema", json=body)
    assert response.status_code == 422
    assert response.json()["error"]["code"] == "INVALID_REQUEST"
    assert response.json()["error"]["message"]
    assert store.schema == before


def test_patch_schema_not_json_is_422(api):
    client, *_ = api
    response = client.patch(
        "/api/v1/admin/schema",
        content=b"not json",
        headers={"content-type": "application/json"},
    )
    assert response.status_code == 422


def test_reindex_failure_does_not_fail_saved_patch(api):
    client, store, reindex, _ = api
    reindex.side_effect = RuntimeError("embedding down")
    response = client.patch(
        "/api/v1/admin/schema", json={"id": "orders", "description_vi": "Mới"}
    )
    assert response.status_code == 200
    assert store.get_schema("orders", None)["description_vi"] == "Mới"


def test_patch_without_reindex_service(api):
    client, store, _, _ = api
    app.dependency_overrides[default_services] = lambda: AdminServices(store, None)
    response = client.patch(
        "/api/v1/admin/schema", json={"id": "orders", "description_vi": "Mới"}
    )
    assert response.status_code == 200


def test_settings_defaults_and_partial_patch(api):
    client, store, _, _ = api
    assert client.get("/api/v1/admin/settings").json() == {
        "hitl_threshold_bytes": 52428800,
        "max_bytes_billed": 209715200,
        "low_stock_threshold": 3,
    }
    response = client.patch(
        "/api/v1/admin/settings", json={"hitl_threshold_bytes": 41943040}
    )
    assert response.status_code == 200
    assert response.json() == {
        "hitl_threshold_bytes": 41943040,
        "max_bytes_billed": 209715200,
        "low_stock_threshold": 3,
    }
    assert store.saved[0]["user"] == ADMIN["id"]
    assert store.saved[0]["now"].endswith("Z")
    assert (
        client.get("/api/v1/admin/settings").json()["hitl_threshold_bytes"] == 41943040
    )


def test_settings_multiple_fields_saved_together(api):
    client, store, _, _ = api
    response = client.patch(
        "/api/v1/admin/settings",
        json={
            "hitl_threshold_bytes": 10,
            "max_bytes_billed": 20,
            "low_stock_threshold": 7,
        },
    )
    assert response.status_code == 200
    assert len(store.saved) == 1  # một lần ghi nguyên tử cho cả ba trường
    assert response.json() == {
        "hitl_threshold_bytes": 10,
        "max_bytes_billed": 20,
        "low_stock_threshold": 7,
    }


def test_settings_equal_threshold_is_valid(api):
    client, *_ = api
    response = client.patch(
        "/api/v1/admin/settings",
        json={"hitl_threshold_bytes": 209715200},
    )
    assert response.status_code == 200


@pytest.mark.parametrize(
    "body",
    [
        {"hitl_threshold_bytes": 209715201},
        {"max_bytes_billed": 52428799},
        {"hitl_threshold_bytes": 100, "max_bytes_billed": 99},
    ],
)
def test_settings_cross_field_validation_uses_merged_config(api, body):
    client, store, *_ = api
    response = client.patch("/api/v1/admin/settings", json=body)
    assert response.status_code == 422
    assert response.json()["error"]["code"] == "INVALID_REQUEST"
    assert "hitl_threshold_bytes" in message(response)
    assert store.saved == []


@pytest.mark.parametrize(
    "body",
    [
        {},
        {"hitl_threshold_bytes": 0},
        {"hitl_threshold_bytes": -5},
        {"hitl_threshold_bytes": 1.5},
        {"hitl_threshold_bytes": 10.0},
        {"hitl_threshold_bytes": "10"},
        {"hitl_threshold_bytes": True},
        {"hitl_threshold_bytes": None},
        {"low_stock_threshold": 0},
        {"max_bytes_billed": 2**60},
        {"unknown": 1},
        {"low_stock_threshold": 5, "unknown": 1},
        [],
    ],
)
def test_settings_patch_validation(api, body):
    client, store, *_ = api
    response = client.patch("/api/v1/admin/settings", json=body)
    assert response.status_code == 422
    assert response.json()["error"]["code"] == "INVALID_REQUEST"
    assert store.saved == []


def test_settings_stored_garbage_is_internal_error(api):
    client, store, *_ = api
    store.read_settings = Mock(side_effect=AdminStoreError("bad"))  # type: ignore[method-assign]
    response = client.get("/api/v1/admin/settings")
    assert response.status_code == 500
    assert response.json()["error"]["code"] == "INTERNAL_ERROR"


def test_missing_store_configuration_is_internal_error(api):
    client, *_ = api
    app.dependency_overrides[default_services] = lambda: AdminServices(None)
    assert client.get("/api/v1/admin/settings").status_code == 500


def log_row(i: int) -> dict[str, Any]:
    stamp = datetime(2026, 12, 4, tzinfo=UTC) + timedelta(minutes=i)
    return {
        "query_id": f"q{i:04d}",
        "conversation_id": "c1",
        "user_id": "u1",
        "role": "analyst",
        "question": "Đếm đơn hàng",
        "sql": ORDERS,
        "version": 1,
        "estimated_bytes": 10,
        "processed_bytes": None,
        "status": "completed",
        "approved_by": None,
        "job_id": None,
        "error_code": None,
        "created_at": stamp.isoformat(),
    }


def test_logs_page_shape_and_pagination(api):
    client, store, *_ = api
    store.logs = [log_row(i) for i in range(120)]
    first = client.get("/api/v1/logs").json()
    assert set(first) == {"items", "next_cursor"}
    assert len(first["items"]) == 50
    assert [i["query_id"] for i in first["items"]][:2] == ["q0119", "q0118"]
    assert isinstance(first["next_cursor"], str)
    assert store.log_calls[0] == (None, 51)
    assert set(first["items"][0]) == {
        "query_id",
        "conversation_id",
        "user_id",
        "user_email",
        "approved_by_email",
        "role",
        "question",
        "sql",
        "version",
        "estimated_bytes",
        "processed_bytes",
        "status",
        "approved_by",
        "job_id",
        "error_code",
        "created_at",
    }
    assert first["items"][0]["created_at"] == "2026-12-04T01:59:00Z"
    assert first["items"][0]["processed_bytes"] is None
    seen = [i["query_id"] for i in first["items"]]
    cursor = first["next_cursor"]
    while cursor:
        page = client.get("/api/v1/logs", params={"cursor": cursor}).json()
        assert 0 < len(page["items"]) <= 50
        seen += [i["query_id"] for i in page["items"]]
        cursor = page["next_cursor"]
    assert seen == [f"q{i:04d}" for i in range(119, -1, -1)]


def test_logs_exactly_one_page_has_no_cursor(api):
    client, store, *_ = api
    store.logs = [log_row(i) for i in range(50)]
    body = client.get("/api/v1/logs").json()
    assert len(body["items"]) == 50 and body["next_cursor"] is None
    store.logs = []
    assert client.get("/api/v1/logs").json() == {"items": [], "next_cursor": None}


def test_logs_ties_on_created_at_do_not_skip_rows(api):
    client, store, *_ = api
    same = log_row(1)["created_at"]
    store.logs = [
        {**log_row(1), "query_id": f"q{i:04d}", "created_at": same} for i in range(60)
    ]
    first = client.get("/api/v1/logs").json()
    second = client.get("/api/v1/logs", params={"cursor": first["next_cursor"]}).json()
    ids = [i["query_id"] for i in first["items"] + second["items"]]
    assert len(ids) == 60 == len(set(ids))


def test_logs_filter_sensitive_text_and_drop_unknown_fields(api):
    client, store, *_ = api
    store.logs = [
        {
            **log_row(1),
            "question": "Email a.b@c.com, IP 10.1.2.3, SĐT 0912 345 678",
            "access_token": "secret-jwt",
            "result": [{"email": "x@y.z"}],
        }
    ]
    item = client.get("/api/v1/logs").json()["items"][0]
    assert item["question"] == "Email [email], IP [ip], SĐT [số]"
    assert "access_token" not in item and "result" not in item
    assert "secret-jwt" not in str(item)


@pytest.mark.parametrize("cursor", ["!!!", "e30", "eyJ0IjoieCIsInEiOiJhIn0", "x" * 600])
def test_logs_invalid_cursor(api, cursor):
    client, *_ = api
    response = client.get("/api/v1/logs", params={"cursor": cursor})
    assert response.status_code == 422
    assert response.json()["error"]["code"] == "INVALID_REQUEST"


def test_cursor_round_trip_and_injection_guard():
    token = encode_cursor("2026-12-04T00:00:00.123456+00:00", "q-1")
    assert decode_cursor(token) == ("2026-12-04T00:00:00.123456+00:00", "q-1")
    evil = encode_cursor("2026-12-04T00:00:00+00:00", "q),id.gt.0")
    with pytest.raises(Exception, match="Con trỏ"):
        decode_cursor(evil)


def test_redact_helper():
    assert redact("a@b.co và 192.168.0.1") == "[email] và [ip]"
    assert redact("Đơn 1234 giá 56.7") == "Đơn 1234 giá 56.7"


def test_preflight_allows_patch():
    response = TestClient(app).options(
        "/api/v1/admin/settings",
        headers={
            "Origin": "http://localhost:3000",
            "Access-Control-Request-Method": "PATCH",
            "Access-Control-Request-Headers": "authorization,content-type",
        },
    )
    assert response.status_code == 200
    assert "PATCH" in response.headers["access-control-allow-methods"]


# --- AdminStore qua HTTP giả ---------------------------------------------


def make_store(handler) -> AdminStore:
    return AdminStore(
        "https://example.invalid", "service-key", transport=httpx.MockTransport(handler)
    )


def test_store_logs_request_uses_keyset_filter():
    seen: list[httpx.Request] = []

    def handler(request: httpx.Request) -> httpx.Response:
        seen.append(request)
        return httpx.Response(200, json=[])

    store = make_store(handler)
    store.list_logs(None, 51)
    store.list_logs(("2026-12-04T00:00:00+00:00", "q1"), 51)
    assert seen[0].url.path == "/rest/v1/query_logs"
    assert seen[0].url.params["order"] == "created_at.desc,query_id.desc"
    assert seen[0].url.params["limit"] == "51"
    assert "or" not in seen[0].url.params
    assert seen[1].url.params["or"] == (
        "(created_at.lt.2026-12-04T00:00:00+00:00,"
        "and(created_at.eq.2026-12-04T00:00:00+00:00,query_id.lt.q1))"
    )
    assert seen[0].headers["apikey"] == "service-key"
    assert seen[0].headers["authorization"] == "Bearer service-key"


def test_store_schema_filters_and_atomic_patch():
    seen: list[httpx.Request] = []

    def handler(request: httpx.Request) -> httpx.Response:
        seen.append(request)
        return httpx.Response(200, json=[{"table_name": "orders"}])

    store = make_store(handler)
    store.get_schema("orders", None)
    store.get_schema("orders", "status")
    store.patch_schema("orders", "status", {"description_vi": "x"})
    assert seen[0].url.params["column_name"] == "is.null"
    assert seen[1].url.params["column_name"] == "eq.status"
    patch = seen[2]
    assert patch.method == "PATCH"
    assert patch.url.params["table_name"] == "eq.orders"
    assert patch.headers["prefer"] == "return=representation"


def test_store_save_settings_is_a_single_upsert():
    seen: list[httpx.Request] = []

    def handler(request: httpx.Request) -> httpx.Response:
        seen.append(request)
        return httpx.Response(201)

    make_store(handler).save_settings(
        {"hitl_threshold_bytes": 5, "max_bytes_billed": 9}, "u1", "2026-12-09T00:00:00Z"
    )
    assert len(seen) == 1
    assert seen[0].method == "POST"
    assert seen[0].url.params["on_conflict"] == "key"
    assert "merge-duplicates" in seen[0].headers["prefer"]
    import json

    payload = json.loads(seen[0].content)
    assert payload == [
        {
            "key": "hitl_threshold_bytes",
            "value": 5,
            "updated_by": "u1",
            "updated_at": "2026-12-09T00:00:00Z",
        },
        {
            "key": "max_bytes_billed",
            "value": 9,
            "updated_by": "u1",
            "updated_at": "2026-12-09T00:00:00Z",
        },
    ]


def test_store_read_settings_defaults_and_malformed_values():
    rows: list[dict] = []
    store = make_store(lambda request: httpx.Response(200, json=rows))
    assert store.read_settings() == {
        "hitl_threshold_bytes": 52428800,
        "max_bytes_billed": 209715200,
        "low_stock_threshold": 3,
    }
    rows.append({"key": "low_stock_threshold", "value": 8})
    assert store.read_settings()["low_stock_threshold"] == 8
    rows[:] = [{"key": "max_bytes_billed", "value": "lots"}]
    with pytest.raises(AdminStoreError):
        store.read_settings()
    rows[:] = [{"key": "max_bytes_billed", "value": True}]
    with pytest.raises(AdminStoreError):
        store.read_settings()


def test_store_http_failure_becomes_internal_error(api):
    store = make_store(lambda request: httpx.Response(503))
    from fastapi import HTTPException

    with pytest.raises(HTTPException) as excinfo:
        store.list_schema()
    assert excinfo.value.status_code == 500


# --- Áp dụng cho plan và execute ---------------------------------------------


def runtime_store(settings_rows: list[dict], denied: list[dict]) -> AdminStore:
    def handler(request: httpx.Request) -> httpx.Response:
        if request.url.path.endswith("/system_settings"):
            return httpx.Response(200, json=settings_rows)
        assert request.url.params["is_allowed"] == "eq.false"
        return httpx.Response(200, json=denied)

    return make_store(handler)


def test_runtime_policy_removes_disabled_table_and_column():
    store = runtime_store(
        [
            {"key": "hitl_threshold_bytes", "value": 40},
            {"key": "max_bytes_billed", "value": 90},
        ],
        [
            {"table_name": "products", "column_name": None},
            {"table_name": "orders", "column_name": "num_of_item"},
        ],
    )
    policy = store.runtime_policy()
    assert (policy.approval_bytes, policy.limit_bytes) == (40, 90)
    assert policy.columns is not None
    assert "products" not in policy.columns
    assert "num_of_item" not in policy.columns["orders"]
    assert "status" in policy.columns["orders"]


def test_load_runtime_policy_defaults_when_supabase_not_configured(monkeypatch):
    monkeypatch.setenv("SUPABASE_URL", "")
    monkeypatch.setenv("SUPABASE_SERVICE_ROLE_KEY", "")
    settings.cache_clear()
    try:
        policy = load_runtime_policy()
    finally:
        settings.cache_clear()
    assert policy == RuntimePolicy(52428800, 209715200, None)


def test_disabled_source_is_denied_by_sql_policy():
    with pytest.raises(PolicyDenied):
        checked_tree(ORDERS, {"products": {"category"}})
    with pytest.raises(PolicyDenied):
        checked_tree(
            "SELECT status FROM `querypilot-data01.thelook_ecommerce_dw.orders`",
            {"orders": {"order_id"}},
        )
    checked_tree(ORDERS, {"orders": {"order_id"}})


def client_with(size: int) -> Mock:
    client = Mock()
    client.query.return_value.total_bytes_processed = size
    return client


def test_warehouse_uses_admin_columns_on_preview_and_run():
    columns = {"orders": {"order_id"}}
    sql = "SELECT status FROM `querypilot-data01.thelook_ecommerce_dw.orders`"
    warehouse = Warehouse(client_with(1), Mock(), allowed_columns=columns)
    assert warehouse.preview(sql, "q", "u").error_code == "ACCESS_DENIED"
    with pytest.raises(PolicyDenied):
        warehouse.run(sql, "q", "u")
    assert Warehouse(client_with(1), Mock()).preview(sql, "q", "u").status == "ready"


def test_configured_warehouse_applies_new_settings_to_next_plan_and_execute(
    monkeypatch,
):
    policy = RuntimePolicy(10, 100, {"orders": {"order_id", "status"}})
    monkeypatch.setattr(warehouse_module, "load_runtime_policy", lambda: policy)
    monkeypatch.setattr(
        warehouse_module.bigquery, "Client", lambda project: client_with(50)
    )
    monkeypatch.setenv("GOOGLE_APPLICATION_CREDENTIALS", "")
    monkeypatch.setattr(warehouse_module, "write_audit", Mock())
    settings.cache_clear()
    try:
        warehouse = Warehouse.configured()
        assert warehouse.preview(ORDERS, "q", "u").status == "awaiting_approval"
        # execute kiểm tra lại: chưa duyệt thì dừng ở awaiting_approval
        assert warehouse.run(ORDERS, "q", "u")["status"] == "awaiting_approval"
        # nâng trần xuống dưới ước tính thì chặn
        monkeypatch.setattr(
            warehouse_module, "load_runtime_policy", lambda: RuntimePolicy(10, 40, None)
        )
        assert (
            Warehouse.configured().preview(ORDERS, "q", "u").error_code == "COST_LIMIT"
        )
    finally:
        settings.cache_clear()


def test_default_services_wiring(monkeypatch):
    for key in (
        "SUPABASE_URL",
        "SUPABASE_SERVICE_ROLE_KEY",
        "EMBEDDING_API_KEY",
        "LLM_API_KEY",
    ):
        monkeypatch.setenv(key, "")
    settings.cache_clear()
    try:
        assert default_services() == AdminServices(None, None)
        monkeypatch.setenv("SUPABASE_URL", "https://example.invalid")
        monkeypatch.setenv("SUPABASE_SERVICE_ROLE_KEY", "svc")
        settings.cache_clear()
        no_embedding = default_services()
        assert no_embedding.store is not None and no_embedding.reindex is None
        monkeypatch.setenv("EMBEDDING_API_KEY", "emb")
        settings.cache_clear()
        assert default_services().reindex is not None
    finally:
        settings.cache_clear()


@pytest.mark.parametrize(
    "text",
    [
        "2024-01-15",
        "WHERE created_at >= '2026-01-01'",
        "2026-12-09 10:00:00",
        "2026-12-09T10:00:00Z",
        "2026-12-09T10:00:00.123456+00:00",
        "SELECT 12345678",
        "LIMIT 1000",
        "GROUP BY 1, 2 LIMIT 1000",
    ],
)
def test_redact_keeps_dates_and_plain_integers(text):
    assert redact(text) == text


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("Gọi 0912345678 nhé", "Gọi [số] nhé"),
        ("SĐT 0912 345 678", "SĐT [số]"),
        ("SĐT +84 912 345 678", "SĐT [số]"),
        ("mail a.b@c.com", "mail [email]"),
        ("ip 192.168.0.1", "ip [ip]"),
        ("ngày 2024-01-15 gọi 0912345678", "ngày 2024-01-15 gọi [số]"),
    ],
)
def test_redact_still_masks_pii(text, expected):
    assert redact(text) == expected


def test_sql_in_logs_only_masks_email_and_ip(api):
    client, store, *_ = api
    sql = "SELECT 1234567890 FROM t WHERE d >= '2026-01-01' LIMIT 1000"
    store.logs = [{**log_row(1), "sql": sql}]
    assert client.get("/api/v1/logs").json()["items"][0]["sql"] == sql


def test_patch_sample_values_keeps_dates(api):
    client, store, *_ = api
    values = ["2024-01-15", "2026-12-09 10:00:00", "Complete"]
    response = client.patch(
        "/api/v1/admin/schema", json={"id": "orders.status", "sample_values": values}
    )
    assert response.json()["sample_values"] == values
    saved = [v["value"] for v in store.get_schema("orders", "status")["sample_values"]]
    assert saved == values


# --- #40: email người hỏi và lọc theo ngày ------------------------------------

U1 = "22222222-2222-2222-2222-222222222222"
U2 = "33333333-3333-3333-3333-333333333333"


def test_logs_include_account_emails_looked_up_once(api):
    client, store, *_ = api
    store.emails = {U1: "an@cty.vn", ADMIN["id"]: "a@x.org"}
    store.logs = [
        {**log_row(1), "user_id": U1, "approved_by": ADMIN["id"]},
        {**log_row(2), "user_id": U1},
        {**log_row(3), "user_id": U2},  # tài khoản đã xóa: không tra được
    ]
    items = client.get("/api/v1/logs").json()["items"]
    by_id = {i["query_id"]: i for i in items}
    assert by_id["q0001"]["user_email"] == "an@cty.vn"
    assert by_id["q0001"]["approved_by_email"] == "a@x.org"
    assert by_id["q0002"]["approved_by_email"] is None
    assert by_id["q0003"]["user_email"] is None
    assert store.email_calls == [sorted({U1, U2, ADMIN["id"]})]


def test_logs_filter_by_vietnam_dates_and_user(api):
    client, store, *_ = api
    stamps = [
        "2026-12-09T16:59:59+00:00",  # 23:59:59 ngày 9/12 giờ VN
        "2026-12-09T17:00:00+00:00",  # 00:00 ngày 10/12 giờ VN
        "2026-12-10T16:59:59+00:00",  # 23:59:59 ngày 10/12 giờ VN
        "2026-12-10T17:00:00+00:00",  # 00:00 ngày 11/12 giờ VN
    ]
    store.logs = [
        {**log_row(i), "created_at": t, "user_id": U1 if i % 2 else U2}
        for i, t in enumerate(stamps)
    ]
    body = client.get("/api/v1/logs", params={"from": "2026-12-10", "to": "2026-12-10"}).json()
    assert [i["query_id"] for i in body["items"]] == ["q0002", "q0001"]
    assert store.filters[-1] == LogFilter(
        "2026-12-09T17:00:00+00:00", "2026-12-10T17:00:00+00:00", None
    )
    body = client.get("/api/v1/logs", params={"from": "2026-12-10", "user_id": U1}).json()
    assert [i["query_id"] for i in body["items"]] == ["q0003", "q0001"]
    body = client.get("/api/v1/logs", params={"to": "2026-12-09"}).json()
    assert [i["query_id"] for i in body["items"]] == ["q0000"]


def test_logs_filters_keep_working_with_cursor(api):
    client, store, *_ = api
    store.logs = [{**log_row(i), "user_id": U1 if i % 2 else U2} for i in range(130)]
    seen, cursor = [], None
    while True:
        params = {"user_id": U1, **({"cursor": cursor} if cursor else {})}
        page = client.get("/api/v1/logs", params=params).json()
        seen += [i["query_id"] for i in page["items"]]
        cursor = page["next_cursor"]
        if not cursor:
            break
    assert seen == [f"q{i:04d}" for i in range(129, -1, -1) if i % 2]


@pytest.mark.parametrize(
    "params",
    [
        {"from": "2026-13-01"},
        {"from": "10/12/2026"},
        {"to": "2026-12-10T00:00:00"},
        {"from": "2026-12-11", "to": "2026-12-10"},
        {"user_id": "u1),or(id.gt.0"},
        {"user_id": "not-a-uuid"},
    ],
)
def test_logs_invalid_filters(api, params):
    client, *_ = api
    response = client.get("/api/v1/logs", params=params)
    assert response.status_code == 422
    assert response.json()["error"]["code"] == "INVALID_REQUEST"


def test_store_logs_request_combines_filters_and_cursor():
    seen: list[httpx.Request] = []

    def handler(request: httpx.Request) -> httpx.Response:
        seen.append(request)
        return httpx.Response(200, json=[])

    make_store(handler).list_logs(
        ("2026-12-10T00:00:00+00:00", "q1"),
        51,
        LogFilter("2026-12-09T17:00:00+00:00", "2026-12-10T17:00:00+00:00", U1),
    )
    params = seen[0].url.params
    assert params["and"] == (
        "(created_at.gte.2026-12-09T17:00:00+00:00,created_at.lt.2026-12-10T17:00:00+00:00)"
    )
    assert params["user_id"] == f"eq.{U1}"
    assert params["or"].startswith("(created_at.lt.2026-12-10T00:00:00+00:00,")


def test_store_user_emails_uses_auth_admin_and_caches():
    clear_email_cache()
    seen: list[httpx.Request] = []

    def handler(request: httpx.Request) -> httpx.Response:
        seen.append(request)
        if request.url.path.endswith(U1):
            return httpx.Response(200, json={"id": U1, "email": "an@cty.vn"})
        return httpx.Response(404, json={"msg": "User not found"})

    store = make_store(handler)
    assert store.user_emails([U1, U2, "u1"]) == {U1: "an@cty.vn"}
    assert {r.url.path for r in seen} == {
        f"/auth/v1/admin/users/{U1}",
        f"/auth/v1/admin/users/{U2}",
    }  # "u1" không phải UUID nên không gọi
    assert seen[0].headers["authorization"] == "Bearer service-key"
    assert store.user_emails([U1]) == {U1: "an@cty.vn"}
    assert len(seen) == 2  # lần sau lấy từ cache
    clear_email_cache()


# --- #41: Admin tạo người dùng ------------------------------------------------


def test_admin_creates_and_lists_users(api):
    client, store, *_ = api
    response = client.post(
        "/api/v1/admin/users",
        json={"email": " Moi@Cty.VN ", "password": "matkhau123", "role": "analyst"},
    )
    assert response.status_code == 201
    body = response.json()
    assert body["email"] == "moi@cty.vn" and body["role"] == "analyst"
    assert "password" not in body and "matkhau123" not in response.text
    assert store.created == [("moi@cty.vn", "matkhau123", "analyst")]
    items = client.get("/api/v1/admin/users").json()["items"]
    assert [i["email"] for i in items] == ["moi@cty.vn"]


@pytest.mark.parametrize(
    ("body", "text"),
    [
        ({"email": "khong-phai-email", "password": "matkhau123", "role": "analyst"}, "Email"),
        ({"email": "a@b.vn", "password": "ngan", "role": "analyst"}, "8 ký tự"),
        ({"email": "a@b.vn", "password": "matkhau123", "role": "owner"}, "Vai trò"),
        ({"email": "a@b.vn", "password": "weakpass", "role": "admin"}, "đủ mạnh"),
        ({"email": "a@b.vn", "password": "matkhau123", "role": "admin", "x": 1}, None),
        ({"email": "a@b.vn", "role": "admin"}, None),
    ],
)
def test_create_user_rejects_invalid_input(api, body, text):
    client, store, *_ = api
    response = client.post("/api/v1/admin/users", json=body)
    assert response.status_code == 422
    assert response.json()["error"]["code"] == "INVALID_REQUEST"
    if text:
        assert text in message(response)
    assert store.created == []


def test_create_user_existing_email(api):
    client, store, *_ = api
    store.users = [{"id": U2, "email": "a@b.vn", "role": "analyst"}]
    response = client.post(
        "/api/v1/admin/users", json={"email": "a@b.vn", "password": "matkhau123", "role": "admin"}
    )
    assert response.status_code == 422
    assert message(response) == "Email này đã có tài khoản."


def test_analyst_cannot_manage_users(api):
    client, store, _, state = api
    state["user"] = ANALYST
    assert client.get("/api/v1/admin/users").status_code == 403
    response = client.post(
        "/api/v1/admin/users", json={"email": "a@b.vn", "password": "matkhau123", "role": "admin"}
    )
    assert response.status_code == 403
    assert store.created == []


def test_store_create_user_sets_role_in_app_metadata():
    seen: list[httpx.Request] = []

    def handler(request: httpx.Request) -> httpx.Response:
        seen.append(request)
        body = json.loads(request.content)
        if body["email"] == "trung@cty.vn":
            return httpx.Response(422, json={"code": 422, "error_code": "email_exists", "msg": "x"})
        return httpx.Response(
            200,
            json={
                "id": U1,
                "email": body["email"],
                "app_metadata": {"role": body["app_metadata"]["role"], "provider": "email"},
                "user_metadata": {},
                "created_at": "2026-12-11T00:00:00Z",
                "last_sign_in_at": None,
            },
        )

    store = make_store(handler)
    item = store.create_user("moi@cty.vn", "matkhau123", "admin")
    assert item == {
        "id": U1,
        "email": "moi@cty.vn",
        "role": "admin",
        "created_at": "2026-12-11T00:00:00Z",
        "last_sign_in_at": None,
    }
    sent = json.loads(seen[0].content)
    assert seen[0].url.path == "/auth/v1/admin/users"
    assert sent == {
        "email": "moi@cty.vn",
        "password": "matkhau123",
        "email_confirm": True,
        "app_metadata": {"role": "admin"},
    }
    with pytest.raises(AccountExists):
        store.create_user("trung@cty.vn", "matkhau123", "analyst")


def test_store_list_users_paginates():
    pages = {1: [{"id": f"id{i}", "email": f"u{i}@x.vn", "app_metadata": {"role": "analyst"},
                  "created_at": f"2026-12-{(i % 28) + 1:02d}T00:00:00Z"} for i in range(200)],
             2: [{"id": "last", "email": "last@x.vn", "app_metadata": {}, "created_at": "2026-12-30T00:00:00Z"}]}

    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(200, json={"users": pages[int(request.url.params["page"])]})

    users = make_store(handler).list_users()
    assert len(users) == 201
    assert users[0]["email"] == "last@x.vn" and users[0]["role"] is None



MIB = 1024 * 1024


# --- Review 11/12 P1: hai Admin cùng lưu cấu hình -------------------------------------


def test_settings_race_second_admin_gets_422(api):
    # Hai PATCH cùng qua bước kiểm tra sớm (đọc cùng cấu hình cũ). Bước ghi trong DB kiểm tra lại
    # trên cấu hình mới nhất nên PATCH thứ hai bị từ chối và cấu hình vẫn hợp lệ.
    client, store, *_ = api
    first = client.patch("/api/v1/admin/settings", json={"hitl_threshold_bytes": 150 * MIB})
    assert first.status_code == 200
    real_read = store.read_settings
    stale = iter([{**real_read(), "hitl_threshold_bytes": 50 * MIB}])
    # Lần đọc đầu (kiểm tra sớm) thấy cấu hình cũ như lúc chưa có PATCH thứ nhất.
    store.read_settings = lambda: next(stale, None) or real_read()
    second = client.patch("/api/v1/admin/settings", json={"max_bytes_billed": 100 * MIB})
    store.read_settings = real_read
    assert second.status_code == 422
    final = store.read_settings()
    assert final["hitl_threshold_bytes"] <= final["max_bytes_billed"]


def test_store_update_settings_calls_atomic_rpc():
    seen: list[httpx.Request] = []

    def handler(request: httpx.Request) -> httpx.Response:
        seen.append(request)
        body = json.loads(request.content)
        if body["p_changes"].get("max_bytes_billed") == 1:
            return httpx.Response(400, json={"code": "22023", "message": "x"})
        return httpx.Response(200, json={"hitl_threshold_bytes": 10, "max_bytes_billed": 20})

    store = make_store(handler)
    merged = store.update_settings({"hitl_threshold_bytes": 10}, U1, "2026-12-11T00:00:00Z")
    assert merged == {"hitl_threshold_bytes": 10, "max_bytes_billed": 20, "low_stock_threshold": 3}
    assert seen[0].url.path == "/rest/v1/rpc/update_system_settings"
    assert json.loads(seen[0].content) == {
        "p_changes": {"hitl_threshold_bytes": 10},
        "p_user": U1,
        "p_now": "2026-12-11T00:00:00Z",
    }
    with pytest.raises(SettingsConflict):
        store.update_settings({"max_bytes_billed": 1}, U1, "2026-12-11T00:00:00Z")


def test_store_update_settings_refuses_without_migration_007():
    # Review 11/12: thiếu RPC thì không ghi theo cách cũ (hai Admin cùng lưu có thể làm hỏng cấu hình).
    calls: list[str] = []

    def handler(request: httpx.Request) -> httpx.Response:
        calls.append(f"{request.method} {request.url.path}")
        return httpx.Response(404, json={"code": "PGRST202", "message": "missing"})

    with pytest.raises(HTTPException) as exc:
        make_store(handler).update_settings({"hitl_threshold_bytes": 10}, U1, "t")
    assert exc.value.status_code == 503
    assert calls == ["POST /rest/v1/rpc/update_system_settings"]


def test_runtime_policy_clamps_broken_thresholds():
    # Cấu hình đã hỏng không được làm Warehouse từ chối khởi tạo cho mọi lượt hỏi.
    store = runtime_store(
        [
            {"key": "hitl_threshold_bytes", "value": 150},
            {"key": "max_bytes_billed", "value": 100},
        ],
        [],
    )
    policy = store.runtime_policy()
    assert (policy.approval_bytes, policy.limit_bytes) == (100, 100)
    Warehouse(Mock(), Mock(), approval_bytes=policy.approval_bytes, limit_bytes=policy.limit_bytes)


def test_admin_metrics_by_owner_and_query():
    from querypilot.admin_api import log_item

    qid = "12222222-2222-2222-2222-222222222222"
    row = {"query_id": qid, "user_id": "u", "created_at": "2026-12-16T00:00:00Z"}
    step = {"step": "planner", "elapsed_ms": 4.25, "gateway_calls": 1, "usage_calls": 1,
            "prompt_tokens": 18, "completion_tokens": 0, "cached_tokens": 3}
    seen = []

    def handler(request):
        seen.append(request)
        if request.url.path.endswith("/query_logs"):
            return httpx.Response(200, json=[row])
        assert request.url.params["select"] == "query_id,user_id,step_metrics:snapshot->_step_metrics"
        return httpx.Response(200, json=[
            {**row, "step_metrics": [{**step, "prompt": "hidden"}, {**step, "step": "hidden"}]},
            {**row, "user_id": "other", "step_metrics": []},
        ])

    result = make_store(handler).list_logs(None, 51)
    assert log_item(result[0])["step_metrics"] == [step]
    assert len(seen) == 2

    def offline(request):
        if request.url.path.endswith("/query_logs"):
            return httpx.Response(200, json=[row])
        return httpx.Response(503)

    assert make_store(offline).list_logs(None, 51) == [row]
