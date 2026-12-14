import httpx
from fastapi import FastAPI
from fastapi.testclient import TestClient

from querypilot import alerts, main
from querypilot.admin_store import AdminStore


def _make_auth_client(handler):
    return httpx.Client(transport=httpx.MockTransport(handler))


def test_me_returns_display_name_from_user_metadata(monkeypatch):
    main._reset_auth_cache()
    monkeypatch.setenv("SUPABASE_URL", "https://example.supabase.co")
    monkeypatch.setenv("SUPABASE_ANON_KEY", "anon-key")
    main.settings.cache_clear()

    def handler(request: httpx.Request) -> httpx.Response:
        assert request.url.path == "/auth/v1/user"
        return httpx.Response(
            200,
            json={
                "id": "u-1",
                "email": "thanh@querypilot.local",
                "app_metadata": {"role": "analyst"},
                "user_metadata": {"full_name": "  Nguyễn Thành  "},
            },
        )

    monkeypatch.setattr(main, "_auth_http", lambda: _make_auth_client(handler))
    client = TestClient(main.app)
    res = client.get("/api/v1/auth/me", headers={"Authorization": "Bearer tok-1"})
    assert res.status_code == 200
    assert res.json() == {
        "id": "u-1",
        "email": "thanh@querypilot.local",
        "role": "analyst",
        "display_name": "Nguyễn Thành",
    }


def test_patch_me_updates_display_name_and_refreshes_cache(monkeypatch):
    main._reset_auth_cache()
    monkeypatch.setenv("SUPABASE_URL", "https://example.supabase.co")
    monkeypatch.setenv("SUPABASE_ANON_KEY", "anon-key")
    main.settings.cache_clear()

    calls = []

    def handler(request: httpx.Request) -> httpx.Response:
        calls.append(request.method)
        if request.method == "GET":
            return httpx.Response(
                200,
                json={
                    "id": "u-2",
                    "email": "tester@querypilot.local",
                    "app_metadata": {"role": "analyst"},
                    "user_metadata": {},
                },
            )
        if request.method == "PUT":
            return httpx.Response(
                200,
                json={
                    "id": "u-2",
                    "email": "tester@querypilot.local",
                    "app_metadata": {"role": "analyst"},
                    "user_metadata": {"full_name": "Tuấn Thành"},
                },
            )
        return httpx.Response(405)

    monkeypatch.setattr(main, "_auth_http", lambda: _make_auth_client(handler))
    client = TestClient(main.app)

    res = client.patch(
        "/api/v1/auth/me",
        headers={"Authorization": "Bearer tok-2"},
        json={"display_name": "  Tuấn Thành  "},
    )
    assert res.status_code == 200
    assert res.json()["display_name"] == "Tuấn Thành"

    # Lượt GET sau dùng cache mới cập nhật, không gọi lại Supabase GET
    res2 = client.get("/api/v1/auth/me", headers={"Authorization": "Bearer tok-2"})
    assert res2.status_code == 200
    assert res2.json()["display_name"] == "Tuấn Thành"
    assert calls == ["GET", "PUT"]


def test_patch_me_rejects_blank_display_name(monkeypatch):
    main._reset_auth_cache()
    monkeypatch.setenv("SUPABASE_URL", "https://example.supabase.co")
    monkeypatch.setenv("SUPABASE_ANON_KEY", "anon-key")
    main.settings.cache_clear()

    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(
            200,
            json={
                "id": "u-3",
                "email": "a@querypilot.local",
                "app_metadata": {"role": "analyst"},
                "user_metadata": {},
            },
        )

    monkeypatch.setattr(main, "_auth_http", lambda: _make_auth_client(handler))
    client = TestClient(main.app)
    res = client.patch(
        "/api/v1/auth/me",
        headers={"Authorization": "Bearer tok-3"},
        json={"display_name": "   "},
    )
    assert res.status_code == 422


def test_admin_create_user_passes_display_name():
    captured = {}

    def handler(request: httpx.Request) -> httpx.Response:
        captured["body"] = request.read().decode()
        return httpx.Response(
            201,
            json={
                "id": "u-99",
                "email": "new@querypilot.local",
                "app_metadata": {"role": "analyst"},
                "user_metadata": {"full_name": "Lê Ngọc Hân"},
                "created_at": "2026-12-14T00:00:00Z",
                "last_sign_in_at": None,
            },
        )

    store = AdminStore(
        "https://example.supabase.co",
        "service-key",
        transport=httpx.MockTransport(handler),
    )
    created = store.create_user(
        "new@querypilot.local", "StrongPass123", "analyst", "Lê Ngọc Hân"
    )
    assert created["display_name"] == "Lê Ngọc Hân"
    assert '"full_name"' in captured["body"]


def test_low_stock_alerts_caches_and_invalidation():
    alerts.clear_low_stock_cache()
    calls = []
    threshold_box = [3]

    def fake_fetcher(project: str, dataset: str, threshold: int):
        calls.append((project, dataset, threshold))
        return {
            "threshold": threshold,
            "total_low_stock_products": 120,
            "out_of_stock_products": 15,
            "top_categories": [
                {"category": "Intimates", "low_stock_count": 30, "out_of_stock_count": 4}
            ],
            "sample_items": [
                {
                    "product_id": 101,
                    "product_name": "Áo khoác mẫu",
                    "category": "Outerwear",
                    "warehouse_name": "Chicago IL",
                    "stock_qty": 0,
                }
            ],
            "checked_at": "2026-12-14T13:30:00Z",
        }

    app = FastAPI()
    app.include_router(
        alerts.alerts_router(
            lambda: {"id": "u-1", "email": "a@b.c", "role": "analyst"},
            fetcher=fake_fetcher,
            threshold_provider=lambda: threshold_box[0],
        )
    )
    client = TestClient(app)

    r1 = client.get("/api/v1/alerts/low-stock")
    assert r1.status_code == 200
    assert r1.json()["threshold"] == 3
    assert r1.json()["total_low_stock_products"] == 120
    assert len(calls) == 1

    # Lần 2 đọc từ cache, không gọi lại BigQuery
    r2 = client.get("/api/v1/alerts/low-stock")
    assert r2.status_code == 200
    assert len(calls) == 1

    # Bấm refresh liên tục trong cooldown 30s vẫn dùng cache
    r3 = client.get("/api/v1/alerts/low-stock?refresh=true")
    assert r3.status_code == 200
    assert len(calls) == 1

    # Đổi ngưỡng low_stock_threshold -> tự gọi lại BigQuery với ngưỡng mới
    threshold_box[0] = 5
    r4 = client.get("/api/v1/alerts/low-stock")
    assert r4.status_code == 200
    assert r4.json()["threshold"] == 5
    assert len(calls) == 2

    # Xóa cache tường minh -> gọi lại BigQuery
    alerts.clear_low_stock_cache()
    r5 = client.get("/api/v1/alerts/low-stock")
    assert r5.status_code == 200
    assert len(calls) == 3
