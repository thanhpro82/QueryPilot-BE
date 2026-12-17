from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime, timedelta
from threading import Event
from types import SimpleNamespace
from uuid import uuid4

from fastapi.testclient import TestClient

from querypilot.main import app, current_user
from querypilot.preview_store import PreviewStore
from querypilot.query_plan import MAX_HISTORY_TURNS, Services, dependencies

SQL_LARGE = (
    "SELECT traffic_source, COUNT(DISTINCT session_id) AS sessions "
    "FROM `querypilot-data01.thelook_ecommerce_dw.events` GROUP BY traffic_source"
)
SQL_SMALL = (
    "SELECT COUNT(*) AS n FROM `querypilot-data01.thelook_ecommerce_dw.orders` "
    "WHERE created_ym = 202507"
)


class FakeStore:
    def __init__(self):
        self.rows: dict[tuple[str, str], dict] = {}
        self.order: list[tuple[str, str]] = []

    async def create(self, user: str, snap: dict) -> None:
        key = (user, snap["query_id"])
        self.rows[key] = {
            **snap,
            "_created_at": datetime.now(UTC).isoformat(),
            "_revision": 1,
        }
        self.order.append(key)

    async def save(self, user: str, snap: dict) -> None:
        key = (user, snap["query_id"])
        existing = self.rows.get(key, {})
        self.rows[key] = {
            **snap,
            "_created_at": existing.get("_created_at", datetime.now(UTC).isoformat()),
            "_revision": existing.get("_revision", 1) + 1,
        }

    async def get(self, user: str, qid: str) -> dict | None:
        row = self.rows.get((user, qid))
        return dict(row) if row else None

    async def transition(self, user: str, current: dict, updated: dict) -> bool:
        key = (user, current["query_id"])
        stored = self.rows.get(key)
        if (
            not stored
            or stored.get("status") != current.get("status")
            or stored.get("version") != current.get("version")
        ):
            return False
        self.rows[key] = {
            **updated,
            "_created_at": stored["_created_at"],
            "_revision": int(stored.get("_revision", 3)) + 1,
        }
        return True

    async def history(self, user: str, conversation: str) -> list[dict]:
        return [
            dict(self.rows[key])
            for key in self.order
            if key[0] == user and self.rows[key]["conversation_id"] == conversation
        ][-10:]

    async def list_conversations(self, user: str) -> list[dict[str, str]]:
        grouped: dict[str, tuple[str, str]] = {}
        for key in self.order:
            if key[0] != user:
                continue
            row = self.rows[key]
            cid = row["conversation_id"]
            if cid not in grouped:
                title = (row.get("question") or "").strip()[:80] or "Hội thoại"
                grouped[cid] = (title, row["_created_at"])
            else:
                grouped[cid] = (grouped[cid][0], max(grouped[cid][1], row["_created_at"]))
        ordered = sorted(grouped.items(), key=lambda item: item[1][1], reverse=True)
        return [{"id": cid, "title": title} for cid, (title, _) in ordered]

    async def conversation_turns(self, user: str, conversation: str) -> list[dict]:
        return [
            dict(self.rows[key])
            for key in self.order
            if key[0] == user and self.rows[key]["conversation_id"] == conversation
        ]


def make_client(
    store: FakeStore,
    *,
    user_id: str = "u1",
    preview_outcome=None,
    model=None,
    role: str = "analyst",
):
    audits: list[dict] = []

    class FakeWarehouse:
        def preview(self, sql: str, query_id: str, uid: str, *, generated=False):
            if callable(preview_outcome):
                return preview_outcome(sql, query_id, uid)
            return preview_outcome or SimpleNamespace(
                status="ready", sql=SQL_SMALL, estimated_bytes=1024, error_code=None
            )

    class FakeModel:
        def __init__(self):
            self.seen_turns: list[list[dict]] = []

        async def plan(self, question: str, turns: list[dict], can_clarify: bool):
            self.seen_turns.append(turns)
            return {"question": question}

        async def sql(self, question: str, context: str, *, examples):
            return SQL_SMALL

    used_model = model or FakeModel()
    services = Services(
        store,
        used_model,
        SimpleNamespace(
            aretrieve=lambda req: _async_ctx(),
        ),
        lambda: FakeWarehouse(),
        audits.append,
    )
    app.dependency_overrides[current_user] = lambda: {
        "id": user_id,
        "email": f"{user_id}@example.org",
        "role": role,
    }
    app.dependency_overrides[dependencies] = lambda: services
    return TestClient(app), audits, used_model


async def _async_ctx():
    return SimpleNamespace(to_prompt_block=lambda **kwargs: "{}", examples=())


def teardown_function():
    app.dependency_overrides.clear()


def test_list_and_get_conversations_with_owner_isolation_and_expiry():
    store = FakeStore()
    c1, c2, c_other = str(uuid4()), str(uuid4()), str(uuid4())
    q1, q2, q_other = str(uuid4()), str(uuid4()), str(uuid4())
    expired_at = (datetime.now(UTC) - timedelta(minutes=1)).isoformat()
    store.rows[("u1", q1)] = {
        "query_id": q1,
        "conversation_id": c1,
        "question": "Doanh thu quý 3/2025?",
        "status": "completed",
        "version": 1,
        "_created_at": "2026-12-09T01:00:00+00:00",
        "_revision": 5,
    }
    store.order.append(("u1", q1))
    store.rows[("u1", q2)] = {
        "query_id": q2,
        "conversation_id": c2,
        "question": "Phễu chuyển đổi web?",
        "status": "awaiting_approval",
        "version": 1,
        "_approval_expires_at": expired_at,
        "_created_at": "2026-12-09T02:00:00+00:00",
        "_revision": 3,
    }
    store.order.append(("u1", q2))
    store.rows[("u2", q_other)] = {
        "query_id": q_other,
        "conversation_id": c_other,
        "question": "Phiên của người khác",
        "status": "completed",
        "version": 1,
        "_created_at": "2026-12-09T03:00:00+00:00",
        "_revision": 5,
    }
    store.order.append(("u2", q_other))

    client, _, _ = make_client(store, user_id="u1")
    listed = client.get("/api/v1/conversations")
    assert listed.status_code == 200
    assert listed.json() == {
        "items": [
            {"id": c2, "title": "Phễu chuyển đổi web?"},
            {"id": c1, "title": "Doanh thu quý 3/2025?"},
        ]
    }

    detail = client.get(f"/api/v1/conversations/{c2}")
    assert detail.status_code == 200
    body = detail.json()
    assert body["id"] == c2
    assert len(body["turns"]) == 1
    assert body["turns"][0]["status"] == "cancelled"
    assert "_approval_expires_at" not in body["turns"][0]

    assert client.get(f"/api/v1/conversations/{c_other}").status_code == 404
    assert client.get("/api/v1/conversations/not-a-uuid").status_code == 404


def test_cancel_query_and_stale_plan():
    store = FakeStore()
    cid, qid = str(uuid4()), str(uuid4())
    store.rows[("u1", qid)] = {
        "query_id": qid,
        "conversation_id": cid,
        "question": "Phễu web",
        "status": "awaiting_approval",
        "sql": SQL_LARGE,
        "version": 1,
        "estimated_bytes": 133245462,
        "requires_approval": True,
        "_created_at": datetime.now(UTC).isoformat(),
        "_revision": 3,
    }
    store.order.append(("u1", qid))

    client, audits, _ = make_client(store)
    wrong_version = client.post(f"/api/v1/query/{qid}/cancel", json={"version": 2})
    assert wrong_version.status_code == 409
    assert wrong_version.json()["error"]["code"] == "STALE_PLAN"

    ok = client.post(f"/api/v1/query/{qid}/cancel", json={"version": 1})
    assert ok.status_code == 200
    assert ok.json()["status"] == "cancelled"
    assert "requires_approval" not in ok.json()
    assert audits[-1]["status"] == "cancelled"

    again = client.post(f"/api/v1/query/{qid}/cancel", json={"version": 1})
    assert again.status_code == 409


def test_revise_query_increments_version_and_handles_blocked_sql():
    store = FakeStore()
    cid, qid = str(uuid4()), str(uuid4())
    store.rows[("u1", qid)] = {
        "query_id": qid,
        "conversation_id": cid,
        "question": "Phễu web",
        "status": "awaiting_approval",
        "sql": SQL_LARGE,
        "version": 1,
        "estimated_bytes": 133245462,
        "requires_approval": True,
        "_created_at": datetime.now(UTC).isoformat(),
        "_revision": 3,
    }
    store.order.append(("u1", qid))

    client, _, _ = make_client(
        store,
        preview_outcome=SimpleNamespace(
            status="ready", sql=SQL_SMALL, estimated_bytes=36208, error_code=None
        ),
        role="admin",
    )
    res = client.post(
        f"/api/v1/query/{qid}/revise", json={"version": 1, "sql": SQL_SMALL}
    )
    assert res.status_code == 202
    assert res.json()["status"] == "analyzing"
    assert res.json()["version"] == 2

    snap = client.get(f"/api/v1/query/{qid}").json()
    assert snap["status"] == "ready"
    assert snap["version"] == 2
    assert snap["estimated_bytes"] == 36208
    assert snap["requires_approval"] is False

    # Revise again with stale version 1 -> 409
    assert (
        client.post(
            f"/api/v1/query/{qid}/revise", json={"version": 1, "sql": SQL_SMALL}
        ).status_code
        == 409
    )

    # Revise v2 with blocked SQL -> blocked ACCESS_DENIED
    client_denied, _, _ = make_client(
        store,
        role="admin",
        preview_outcome=SimpleNamespace(
            status="blocked",
            sql="",
            estimated_bytes=0,
            error_code="ACCESS_DENIED",
            message="QueryPilot chỉ hỗ trợ đọc và phân tích dữ liệu.",
        ),
    )
    res2 = client_denied.post(
        f"/api/v1/query/{qid}/revise", json={"version": 2, "sql": "DELETE FROM orders"}
    )
    assert res2.status_code == 202
    final = client_denied.get(f"/api/v1/query/{qid}").json()
    assert final["status"] == "blocked"
    assert final["error"]["code"] == "ACCESS_DENIED"
    assert final["error"]["message"].startswith("QueryPilot chỉ hỗ trợ đọc")
    assert "sql" not in final


def test_analyst_cannot_revise_sql():
    store = FakeStore()
    qid = str(uuid4())
    row = {
        "query_id": qid,
        "conversation_id": str(uuid4()),
        "question": "Phễu web",
        "status": "awaiting_approval",
        "sql": SQL_LARGE,
        "version": 1,
        "estimated_bytes": 133245462,
        "requires_approval": True,
        "_created_at": datetime.now(UTC).isoformat(),
        "_revision": 3,
    }
    store.rows[("u1", qid)] = dict(row)
    store.order.append(("u1", qid))
    client, audits, _ = make_client(store)  # analyst
    res = client.post(
        f"/api/v1/query/{qid}/revise", json={"version": 1, "sql": "DELETE FROM orders"}
    )
    assert res.status_code == 403
    assert res.json()["error"]["code"] == "ACCESS_DENIED"
    assert res.json()["error"]["message"].startswith("Chỉ quản trị viên được sửa câu SQL.")
    assert store.rows[("u1", qid)] == row  # bản xem trước giữ nguyên, vẫn duyệt hoặc hủy được
    assert audits == []


def test_feedback_upsert_and_validation():
    store = FakeStore()
    cid, q_done, q_wait = str(uuid4()), str(uuid4()), str(uuid4())
    store.rows[("u1", q_done)] = {
        "query_id": q_done,
        "conversation_id": cid,
        "question": "Doanh thu",
        "status": "completed",
        "version": 1,
        "_created_at": datetime.now(UTC).isoformat(),
        "_revision": 5,
    }
    store.rows[("u1", q_wait)] = {
        "query_id": q_wait,
        "conversation_id": cid,
        "question": "Phễu web",
        "status": "awaiting_approval",
        "version": 1,
        "_created_at": datetime.now(UTC).isoformat(),
        "_revision": 3,
    }

    client, _, _ = make_client(store)
    assert (
        client.post("/api/v1/feedback", json={"query_id": q_done, "rating": "up"}).status_code
        == 204
    )
    assert store.rows[("u1", q_done)]["_feedback"]["rating"] == "up"

    assert (
        client.post("/api/v1/feedback", json={"query_id": q_done, "rating": "down"}).status_code
        == 204
    )
    assert store.rows[("u1", q_done)]["_feedback"]["rating"] == "down"

    # Public snapshot must not expose private _feedback
    assert "_feedback" not in client.get(f"/api/v1/query/{q_done}").json()

    not_done = client.post(
        "/api/v1/feedback", json={"query_id": q_wait, "rating": "up"}
    )
    assert not_done.status_code == 422
    assert not_done.json()["error"]["code"] == "INVALID_REQUEST"

    missing = client.post(
        "/api/v1/feedback", json={"query_id": str(uuid4()), "rating": "up"}
    )
    assert missing.status_code == 404


def test_follow_up_plan_receives_previous_insight():
    store = FakeStore()
    cid, q1 = str(uuid4()), str(uuid4())
    store.rows[("u1", q1)] = {
        "query_id": q1,
        "conversation_id": cid,
        "question": "Doanh thu Q3/2025 theo danh mục?",
        "status": "completed",
        "version": 1,
        "result": {
            "columns": ["category", "net_revenue"],
            "rows": [{"category": "Outerwear & Coats", "net_revenue": 54347.46}],
            "chart_spec": {"type": "bar", "x": "category", "y": "net_revenue"},
            "insight": "Outerwear & Coats dẫn đầu doanh thu Q3/2025 với 54.347,46 USD.",
        },
        "_created_at": datetime.now(UTC).isoformat(),
        "_revision": 5,
    }
    store.order.append(("u1", q1))

    client, _, model = make_client(store)
    res = client.post(
        "/api/v1/query/plan",
        json={"question": "Riêng danh mục top 1 tách theo tháng?", "conversation_id": cid},
    )
    assert res.status_code == 202
    assert len(model.seen_turns) == 1
    assert model.seen_turns[0][0]["insight"].startswith("Outerwear & Coats")


def test_follow_up_plan_sends_only_recent_turns():
    # #42: chat dài không gửi toàn bộ lịch sử cho model, chỉ các lượt gần nhất.
    store = FakeStore()
    cid = str(uuid4())
    start = datetime.now(UTC) - timedelta(hours=1)
    for i in range(20):
        qid = str(uuid4())
        store.rows[("u1", qid)] = {
            "query_id": qid,
            "conversation_id": cid,
            "question": f"Câu {i:02d}",
            "status": "completed",
            "version": 1,
            "result": {"columns": [], "rows": [], "chart_spec": None, "insight": f"Kết quả {i:02d}"},
            "_created_at": (start + timedelta(minutes=i)).isoformat(),
            "_revision": 2,
        }
        store.order.append(("u1", qid))
    client, _, model = make_client(store)
    res = client.post("/api/v1/query/plan", json={"question": "Còn quý 4?", "conversation_id": cid})
    assert res.status_code == 202
    turns = model.seen_turns[0]
    assert len(turns) == MAX_HISTORY_TURNS
    assert [t["question"] for t in turns] == [f"Câu {i:02d}" for i in range(20 - MAX_HISTORY_TURNS, 20)]


def test_get_conversation_reloads_snapshot_when_expiry_transition_loses_race():
    store = FakeStore()
    cid, qid = str(uuid4()), str(uuid4())
    expired_at = (datetime.now(UTC) - timedelta(minutes=1)).isoformat()
    store.rows[("u1", qid)] = {
        "query_id": qid,
        "conversation_id": cid,
        "question": "Phễu web",
        "status": "awaiting_approval",
        "version": 1,
        "_approval_expires_at": expired_at,
        "_created_at": "2026-12-09T02:00:00+00:00",
        "_revision": 3,
    }
    store.order.append(("u1", qid))

    async def losing_transition(user: str, current: dict, updated: dict) -> bool:
        # Simulate another concurrent request moving this turn to executing.
        store.rows[(user, current["query_id"])]["status"] = "executing"
        return False

    store.transition = losing_transition
    client, _, _ = make_client(store, user_id="u1")
    detail = client.get(f"/api/v1/conversations/{cid}")
    assert detail.status_code == 200
    assert detail.json()["turns"][0]["status"] == "executing"


def test_preview_store_paginates_conversations_and_turns():
    import asyncio

    from querypilot.preview_store import PreviewStore

    store = PreviewStore()
    all_rows = [
        {
            "conversation_id": f"c-{i // 2}",
            "question": f"Câu hỏi {i}",
            "created_at": f"2026-12-09T00:{i // 60:02d}:{i % 60:02d}+00:00",
        }
        for i in range(505)
    ]
    seen_selects: list[str] = []

    async def fake_request(method: str, params: dict, **kwargs):
        seen_selects.append(str(params.get("select", "")))
        offset = int(params.get("offset", 0))
        limit = int(params.get("limit", 500))
        if "conversation_id" in params:
            cid = params["conversation_id"].removeprefix("eq.")
            filtered = [r for r in all_rows if r["conversation_id"] == cid]
        else:
            filtered = all_rows
        page = filtered[offset : offset + limit]
        return SimpleNamespace(json=lambda: page)

    store.request = fake_request
    conversations = asyncio.run(store.list_conversations("u1"))
    assert conversations[0]["id"] == "c-252"
    assert conversations[0]["title"] == "Câu hỏi 504"
    assert len(conversations) == 253
    assert seen_selects[0] == "conversation_id,question:snapshot->>question,created_at"

    # Also test conversation_turns pagination beyond 200 turns.
    long_rows = [
        {
            "conversation_id": "c-long",
            "snapshot": {"query_id": f"q-{i}", "question": f"Lượt {i}"},
            "created_at": f"2026-12-09T00:{i // 60:02d}:{i % 60:02d}+00:00",
            "revision": 3,
        }
        for i in range(205)
    ]
    all_rows[:] = long_rows
    turns = asyncio.run(store.conversation_turns("u1", "c-long"))
    assert len(turns) == 205
    assert turns[-1]["query_id"] == "q-204"


def test_sse_ids_increase_through_reapproval():
    # Review 11/12: ready → execute → dry-run vượt ngưỡng (awaiting_approval) → duyệt → completed.
    # Trước đây id là 3 → 5 → 4 → 5; client lọc sự kiện cũ có thể bỏ mất kết quả cuối.
    store = FakeStore()
    started, release = Event(), Event()
    client, _, _ = make_client(store)
    services = app.dependency_overrides[dependencies]()
    outcomes = iter(
        [
            {"status": "awaiting_approval", "estimated_bytes": 80 * 1024**2},
            {"status": "completed", "columns": ["n"], "rows": [{"n": 1}], "truncated": False},
        ]
    )

    class Gate:
        def preview(self, sql, query_id, uid, *, generated=False):
            return SimpleNamespace(status="ready", sql=SQL_SMALL, estimated_bytes=1024, error_code=None)

        def run(self, *args, **kwargs):
            result = next(outcomes)
            if result["status"] == "completed":
                started.set()
                assert release.wait(timeout=5)
            return result

    app.dependency_overrides[dependencies] = lambda: Services(
        services.store, services.model, services.retriever, lambda: Gate(), services.audit
    )
    query_id = client.post("/api/v1/query/plan", json={"question": "Đếm đơn tháng 7/2025"}).json()[
        "query_id"
    ]

    # Dùng đúng cách tính revision của PreviewStore, chỉ giả lập HTTP tới PostgREST.
    row = store.rows["u1", query_id]

    async def request(method, params, **kwargs):
        if method == "PATCH":
            row.update(kwargs["json"]["snapshot"], _revision=kwargs["json"]["revision"])
            return SimpleNamespace(json=lambda: [{"query_id": query_id}])
        snapshot = dict(row)
        if started.is_set() and snapshot["status"] == "executing":
            release.set()
        return SimpleNamespace(json=lambda: [{
            "snapshot": snapshot, "revision": snapshot["_revision"],
            "created_at": snapshot["_created_at"],
        }])

    real = PreviewStore()
    real.request = request
    store.transition = real.transition
    store.get = real.get

    def event_ids():
        text = client.get(f"/api/v1/query/{query_id}/events").text
        return [int(line[4:]) for line in text.splitlines() if line.startswith("id: ")]

    ids = event_ids()
    body = {"query_id": query_id, "version": 1, "approved": False}
    client.post("/api/v1/query/execute", json=body)
    assert client.get(f"/api/v1/query/{query_id}").json()["status"] == "awaiting_approval"
    ids.extend(event_ids())
    with ThreadPoolExecutor(max_workers=1) as pool:
        future = pool.submit(client.post, "/api/v1/query/execute", json={**body, "approved": True})
        try:
            assert started.wait(timeout=5)
            ids.extend(event_ids())
        finally:
            release.set()
        assert future.result(timeout=5).status_code == 202
    assert client.get(f"/api/v1/query/{query_id}").json()["status"] == "completed"
    assert ids == [3, 5, 6, 7]


def test_feedback_limit(monkeypatch):
    from querypilot import query_plan

    store = FakeStore()
    user = str(uuid4())
    ids = [str(uuid4()) for _ in range(2)]
    for uid in [user, "other-reviewer"]:
        for qid in ids:
            store.rows[uid, qid] = {
                "query_id": qid, "status": "completed", "_revision": 1, "version": 1,
                "_standalone_question": "Doanh thu", "_created_at": datetime.now(UTC).isoformat(),
            }
    calls = []
    monkeypatch.setattr(query_plan, "propose", lambda *args: calls.append(args))
    monkeypatch.setattr(query_plan, "feedback_limit", query_plan.FeedbackLimit())
    now = 10.0
    monkeypatch.setattr(query_plan, "monotonic", lambda: now)
    client, _, _ = make_client(store, user_id=user)

    def send(qid, rating="up"):
        return client.post("/api/v1/feedback", json={"query_id": qid, "rating": rating})

    assert send(str(uuid4())).status_code == 404
    results = [send(ids[0]).status_code for _ in range(20)]
    assert results == [204] * 5 + [429] * 15
    assert len(calls) == 5
    assert send(ids[0], "down").status_code == 204
    now += 59.1
    blocked = send(ids[1])
    assert blocked.status_code == 429
    assert blocked.json()["error"]["code"] == "RATE_LIMITED"
    assert blocked.headers["retry-after"] == "1"
    assert "_feedback" not in store.rows[user, ids[1]]
    assert len(calls) == 5
    client, _, _ = make_client(store, user_id="other-reviewer")
    assert send(ids[1]).status_code == 204
    client, _, _ = make_client(store, user_id=user)
    now = 70.0
    assert send(ids[1]).status_code == 204


def test_feedback_limit_parallel():
    from querypilot.query_plan import FeedbackLimit

    limit = FeedbackLimit()
    with ThreadPoolExecutor(max_workers=10) as pool:
        delays = list(pool.map(limit.retry_after, ["u1"] * 20))
    assert delays.count(0) == 5
    assert all(0 <= delay <= 60 for delay in delays)


def test_feedback_limit_slides(monkeypatch):
    from querypilot import query_plan

    limit = query_plan.FeedbackLimit()
    now = 0
    monkeypatch.setattr(query_plan, "monotonic", lambda: now)
    assert limit.retry_after("a") == 0
    now = 10
    assert limit.retry_after("b") == 0
    now = 20
    assert [limit.retry_after("a") for _ in range(4)] == [0] * 4
    now = 60
    assert limit.retry_after("a") == 0
    assert limit.retry_after("a") == 20
    now = 80
    assert limit.retry_after("a") == 0
    assert "b" not in limit._expiry
