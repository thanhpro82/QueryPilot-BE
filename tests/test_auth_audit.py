import httpx
import pytest
from fastapi.testclient import TestClient

from querypilot.config import settings
from querypilot.main import app
from querypilot.warehouse import write_audit


@pytest.fixture
def configured(monkeypatch):
    monkeypatch.setenv("SUPABASE_URL", "https://example.invalid")
    monkeypatch.setenv("SUPABASE_ANON_KEY", "test-public")
    monkeypatch.setenv("SUPABASE_SERVICE_ROLE_KEY", "test-private")
    settings.cache_clear()
    yield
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
    def respond(url, headers, timeout):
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

    monkeypatch.setattr(httpx, "get", respond)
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
