from concurrent.futures import ThreadPoolExecutor
from threading import Event, Lock
from types import SimpleNamespace
from unittest.mock import Mock

import httpx
import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from querypilot import alerts, main
from querypilot.admin_store import AdminStore, RuntimePolicy
from querypilot.sql_policy import PUBLIC_COLUMNS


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

    def fake_fetcher(project: str, dataset: str, threshold: int, *, budget: int):
        calls.append((project, dataset, threshold, budget))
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
            policy_provider=lambda: RuntimePolicy(50, 200, PUBLIC_COLUMNS, threshold_box[0]),
        )
    )
    client = TestClient(app)

    r1 = client.get("/api/v1/alerts/low-stock")
    assert r1.status_code == 200
    assert r1.json()["threshold"] == 3
    assert r1.json()["total_low_stock_products"] == 120
    assert len(calls) == 1
    assert calls[0][3] == 49  # GET cảnh báo không có bước duyệt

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


def test_patch_me_uses_role_from_authoritative_response(monkeypatch: pytest.MonkeyPatch) -> None:
    main._reset_auth_cache()
    monkeypatch.setenv("SUPABASE_URL", "https://example.supabase.co")
    monkeypatch.setenv("SUPABASE_ANON_KEY", "anon-key")
    main.settings.cache_clear()

    def handler(request: httpx.Request) -> httpx.Response:
        role = "analyst" if request.method == "PUT" else "admin"
        return httpx.Response(
            200,
            json={
                "id": "u-profile",
                "email": "profile@example.invalid",
                "app_metadata": {"role": role},
                "user_metadata": {"full_name": "Tên mới"},
            },
        )

    auth_client = _make_auth_client(handler)
    monkeypatch.setattr(main, "_auth_http", lambda: auth_client)
    client = TestClient(main.app)
    headers = {"Authorization": "Bearer profile-test"}
    try:
        response = client.patch(
            "/api/v1/auth/me", headers=headers, json={"display_name": "Tên mới"}
        )
        assert response.status_code == 200
        assert response.json()["role"] == "analyst"
        assert client.get("/api/v1/auth/me", headers=headers).json()["role"] == "analyst"
    finally:
        auth_client.close()
        main._reset_auth_cache()
        main.settings.cache_clear()


@pytest.mark.parametrize("columns", [None, {"inventory_items": {"product_id"}}])
def test_low_stock_checks_current_policy_before_using_cache(
    columns: dict[str, set[str]] | None,
) -> None:
    alerts.clear_low_stock_cache()
    policy = [RuntimePolicy(50, 200, PUBLIC_COLUMNS)]
    fetcher = Mock(return_value={"threshold": 3})
    app = FastAPI()
    app.include_router(
        alerts.alerts_router(
            lambda: {"id": "u-alert", "role": "analyst"},
            fetcher=fetcher,
            policy_provider=lambda: policy[0],
        )
    )
    client = TestClient(app)
    try:
        assert client.get("/api/v1/alerts/low-stock").status_code == 200
        policy[0] = RuntimePolicy(50, 200, columns)
        expected = 503 if columns is None else 403
        assert client.get("/api/v1/alerts/low-stock").status_code == expected
        fetcher.assert_called_once()
    finally:
        alerts.clear_low_stock_cache()


@pytest.mark.parametrize("total", [0, 12])
def test_low_stock_one_dry_run_and_one_capped_job(monkeypatch, total):
    client = Mock()
    items = [
        {"product_id": i, "product_name": "A", "category": "B", "warehouse_name": "C", "stock_qty": 0}
        for i in range(min(total, 8))
    ]
    categories = [
        {"category": "B", "low_stock_count": total, "out_of_stock_count": total}
    ] if total else []
    summary = {
        "total_low_stock_products": total, "out_of_stock_products": total,
        "top_categories": categories, "sample_items": items,
    }
    job = Mock()
    job.result.return_value = [summary]
    client.query.side_effect = [SimpleNamespace(total_bytes_processed=39_937_447), job]
    monkeypatch.setattr(alerts.bigquery, "Client", lambda **_: client)
    monkeypatch.setattr(alerts, "settings", lambda: SimpleNamespace(google_application_credentials=""))
    budget = 50 * 1024**2 - 1
    result = alerts._fetch_low_stock_from_bigquery("test-project", "test_data", 3, budget=budget)
    assert result == {**summary, "threshold": 3, "checked_at": result["checked_at"]}
    dry, run = client.query.call_args_list
    assert dry.args == run.args
    assert dry.kwargs["job_config"].dry_run
    assert not run.kwargs["job_config"].dry_run
    assert run.kwargs["job_config"].maximum_bytes_billed == budget
    for call in (dry, run):
        assert call.kwargs["job_retry"] is None
        assert call.kwargs["job_config"].query_parameters[0].value == 3
    job.result.assert_called_once_with(timeout=20, job_retry=None)


@pytest.mark.parametrize("estimate", [64_514_175, None, -1, True])
def test_low_stock_stops_before_execution_if_scan_unverified(monkeypatch, estimate):
    client = Mock()
    client.query.return_value = SimpleNamespace(total_bytes_processed=estimate)
    monkeypatch.setattr(alerts.bigquery, "Client", lambda **_: client)
    monkeypatch.setattr(alerts, "settings", lambda: SimpleNamespace(google_application_credentials=""))
    expected = alerts.AlertCostLimit if estimate == 64_514_175 else RuntimeError
    with pytest.raises(expected):
        alerts._fetch_low_stock_from_bigquery("test-project", "test_data", 3, budget=50 * 1024**2 - 1)
    client.query.assert_called_once()
    assert client.query.call_args.kwargs["job_config"].dry_run


def test_delayed_auth_read_does_not_replace_profile_cache(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("SUPABASE_URL", "https://example.supabase.co")
    monkeypatch.setenv("SUPABASE_ANON_KEY", "anon-key")
    main.settings.cache_clear()
    main._reset_auth_cache()
    started, release = Event(), Event()
    lock = Lock()
    reads = 0

    def handler(request: httpx.Request) -> httpx.Response:
        nonlocal reads
        old_read = False
        if request.method == "GET":
            with lock:
                reads += 1
                old_read = reads == 1
            if old_read:
                started.set()
                assert release.wait(timeout=5)
        return httpx.Response(
            200,
            json={
                "id": "u-profile",
                "email": "profile@example.invalid",
                "app_metadata": {"role": "analyst"},
                "user_metadata": {"full_name": "Tên cũ" if old_read else "Tên mới"},
            },
        )

    headers = {"Authorization": "Bearer profile-overlap-test"}
    try:
        with _make_auth_client(handler) as auth_client, ThreadPoolExecutor(1) as worker:
            monkeypatch.setattr(main, "_auth_http", lambda: auth_client)
            read = worker.submit(TestClient(main.app).get, "/api/v1/auth/me", headers=headers)
            try:
                assert started.wait(timeout=5)
                with TestClient(main.app) as client:
                    patched = client.patch(
                        "/api/v1/auth/me", headers=headers, json={"display_name": "Tên mới"}
                    )
                    assert patched.status_code == 200
                    assert patched.json()["display_name"] == "Tên mới"
                    release.set()
                    assert read.result(timeout=5).status_code == 200
                    assert client.get("/api/v1/auth/me", headers=headers).json()["display_name"] == "Tên mới"
                    assert reads == 2  # the late read did not replace the valid cached result
            finally:
                release.set()
    finally:
        main._reset_auth_cache()
        main.settings.cache_clear()


def test_overlapping_profile_writes_do_not_publish_uncertain_cache() -> None:
    key = main._cache_key("profile-concurrent-writes-test")
    with main._cache_fence(key, profile_write=True) as first:
        with main._cache_fence(key, profile_write=True) as second:
            main._cache_put(key, {"display_name": "Mới"}, second, profile_write=True)
            assert main._cache_get(key) is None
        main._cache_put(key, {"display_name": "Cũ"}, first, profile_write=True)
        assert main._cache_get(key) is None
    assert key not in main._auth_inflight


@pytest.mark.parametrize("profile_write", [False, True])
def test_auth_cache_invalidation_fences_inflight_response(profile_write: bool) -> None:
    key = main._cache_key("profile-inflight-invalidation-test")
    with main._cache_fence(key, profile_write=profile_write) as generation:
        main._cache_drop(key)
        main._cache_put(key, {"display_name": "Tên trước đó"}, generation, profile_write=profile_write)
        assert main._cache_get(key) is None
    assert key not in main._auth_inflight


def test_low_stock_alerts_coalesces_concurrent_requests():
    import concurrent.futures
    import threading

    alerts.clear_low_stock_cache()
    started = threading.Event()
    release = threading.Event()
    calls = 0

    def slow_fetcher(project: str, dataset: str, threshold: int, *, budget: int):
        nonlocal calls
        calls += 1
        started.set()
        release.wait(timeout=5)
        return {
            "threshold": threshold,
            "total_low_stock_products": 42,
            "out_of_stock_products": 5,
            "top_categories": [],
            "sample_items": [],
            "checked_at": "2026-12-15T00:00:00Z",
        }

    app = FastAPI()
    app.include_router(
        alerts.alerts_router(
            lambda: {"id": "u-1", "email": "a@b.c", "role": "analyst"},
            fetcher=slow_fetcher,
            policy_provider=lambda: alerts.RuntimePolicy(
                50 * alerts.MIB, 200 * alerts.MIB, alerts.REQUIRED_COLUMNS, 3
            ),
        )
    )
    client = TestClient(app)

    with concurrent.futures.ThreadPoolExecutor(max_workers=2) as pool:
        f1 = pool.submit(client.get, "/api/v1/alerts/low-stock")
        assert started.wait(timeout=5)
        f2 = pool.submit(client.get, "/api/v1/alerts/low-stock")
        release.set()
        r1, r2 = f1.result(timeout=5), f2.result(timeout=5)

    assert r1.status_code == 200
    assert r2.status_code == 200
    assert r1.json()["total_low_stock_products"] == 42
    assert r2.json()["total_low_stock_products"] == 42
    assert calls == 1
