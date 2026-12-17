from types import SimpleNamespace

import httpx
import pytest
from fastapi.testclient import TestClient

from querypilot import main as main_module
from querypilot.config import settings
from querypilot.main import app
from querypilot.warehouse import write_audit


@pytest.fixture
def configured(monkeypatch):
    monkeypatch.setenv("SUPABASE_URL", "https://example.invalid")
    monkeypatch.setenv("SUPABASE_ANON_KEY", "test-public")
    monkeypatch.setenv("SUPABASE_SERVICE_ROLE_KEY", "test-private")
    settings.cache_clear()
    monkeypatch.setattr(main_module, "AUTH_RETRY_DELAY", 0)
    main_module._reset_auth_cache()
    yield
    main_module._reset_auth_cache()
    settings.cache_clear()


@pytest.mark.parametrize(
    ("role", "upstream", "expected"),
    [
        ("analyst", 200, 200),
        ("admin", 200, 200),
        (None, 200, 403),
        ("admin", 401, 401),
        ("admin", 500, 503),
    ],
)
def test_auth_roles(configured, monkeypatch, role, upstream, expected):
    def respond(url, headers):
        assert headers["Authorization"] == "Bearer session-token"
        return httpx.Response(
            upstream,
            request=httpx.Request("GET", url),
            json={
                "id": "u1",
                "email": "demo@example.org",
                "app_metadata": {"role": role},
                "user_metadata": {"role": "admin"},
            },
        )

    monkeypatch.setattr(main_module, "_auth_http", lambda: SimpleNamespace(get=respond))
    response = TestClient(app).get(
        "/api/v1/auth/me", headers={"Authorization": "Bearer session-token"}
    )
    assert response.status_code == expected
    if expected == 200:
        assert response.json()["role"] == role


def test_audit_insert(configured, monkeypatch):
    def respond(url, headers, json, timeout):
        assert url.endswith("/rest/v1/query_audit_events")
        assert json["status"] == "blocked"
        assert headers["apikey"] == "test-private"
        return httpx.Response(201, request=httpx.Request("POST", url))

    monkeypatch.setattr(httpx, "post", respond)
    write_audit({"status": "blocked"})


def _user_response(url, status=200, role="analyst"):
    return httpx.Response(
        status,
        request=httpx.Request("GET", url),
        json={"id": "u1", "email": "a@example.org", "app_metadata": {"role": role}},
    )


def _me(token="session-token"):
    return TestClient(app).get(
        "/api/v1/auth/me", headers={"Authorization": "Bearer " + token}
    )


def _fake_client(monkeypatch, outcomes):
    calls = []

    def get(url, headers):
        calls.append(headers["Authorization"])
        outcome = outcomes[min(len(calls), len(outcomes)) - 1]
        if isinstance(outcome, Exception):
            raise outcome
        return _user_response(url, outcome)

    monkeypatch.setattr(main_module, "_auth_http", lambda: SimpleNamespace(get=get))
    return calls


def test_auth_success_is_cached_by_token_hash(configured, monkeypatch):
    calls = _fake_client(monkeypatch, [200])
    assert _me().status_code == 200
    assert _me().status_code == 200
    assert len(calls) == 1
    assert _me("other-token").status_code == 200
    assert len(calls) == 2
    assert all("session-token" not in key for key in main_module._auth_cache)


def test_auth_cache_expires(configured, monkeypatch):
    calls = _fake_client(monkeypatch, [200])
    monkeypatch.setattr(main_module, "AUTH_CACHE_TTL", -1)
    assert _me().status_code == 200
    assert _me().status_code == 200
    assert len(calls) == 2


def test_auth_cache_is_bounded(configured, monkeypatch):
    _fake_client(monkeypatch, [200])
    monkeypatch.setattr(main_module, "AUTH_CACHE_MAX", 2)
    for token in ("t1", "t2", "t3"):
        assert _me(token).status_code == 200
    assert len(main_module._auth_cache) == 2


def test_auth_retries_once_after_transport_error(configured, monkeypatch):
    calls = _fake_client(monkeypatch, [httpx.ConnectError("boom"), 200])
    assert _me().status_code == 200
    assert len(calls) == 2


def test_auth_retries_once_after_5xx(configured, monkeypatch):
    calls = _fake_client(monkeypatch, [502, 200])
    assert _me().status_code == 200
    assert len(calls) == 2


def test_auth_5xx_twice_is_503_and_not_cached(configured, monkeypatch):
    calls = _fake_client(monkeypatch, [500, 500])
    assert _me().status_code == 503
    assert len(calls) == 2
    assert not main_module._auth_cache


def test_auth_transport_error_twice_is_503(configured, monkeypatch):
    calls = _fake_client(monkeypatch, [httpx.ReadTimeout("slow")])
    assert _me().status_code == 503
    assert len(calls) == 2


def test_auth_401_is_not_retried_or_cached(configured, monkeypatch):
    calls = _fake_client(monkeypatch, [401])
    assert _me().status_code == 401
    assert _me().status_code == 401
    assert len(calls) == 2
    assert not main_module._auth_cache


def test_auth_missing_role_is_403_and_not_cached(configured, monkeypatch):
    def get(url, headers):
        return _user_response(url, role=None)

    monkeypatch.setattr(main_module, "_auth_http", lambda: SimpleNamespace(get=get))
    assert _me().status_code == 403
    assert not main_module._auth_cache


# --- Review 11/12 P2: quyền Admin không được giữ trong cache 60 giây ------------------------


def test_admin_operations_always_recheck_auth(configured, monkeypatch):
    calls = []
    state = {"status": 200, "role": "admin"}

    def get(url, headers):
        calls.append(url)
        return _user_response(url, state["status"], state["role"])

    monkeypatch.setattr(main_module, "_auth_http", lambda: SimpleNamespace(get=get))
    client = TestClient(app)
    auth = {"Authorization": "Bearer session-token"}
    assert client.get("/api/v1/auth/me", headers=auth).status_code == 200
    assert client.get("/api/v1/auth/me", headers=auth).status_code == 200
    assert len(calls) == 1  # API thường vẫn dùng cache

    # Admin bị hạ xuống analyst: thao tác quản trị kế tiếp bị chặn ngay, không chờ hết 60 giây.
    state["role"] = "analyst"
    assert client.get("/api/v1/admin/settings", headers=auth).status_code == 403
    assert client.get("/api/v1/logs", headers=auth).status_code == 403
    assert len(calls) == 3

    # Phiên bị thu hồi: API quản trị trả 401 và cache cũ cũng bị xóa cho API thường.
    state["status"] = 401
    assert client.get("/api/v1/admin/users", headers=auth).status_code == 401
    assert client.get("/api/v1/auth/me", headers=auth).status_code == 401
