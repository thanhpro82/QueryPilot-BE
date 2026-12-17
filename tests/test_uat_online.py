"""Script UAT chạy trên kho mẫu dùng chung, nên không được ghi lên mẫu của người khác."""

import importlib.util
import json
from pathlib import Path

import httpx
import pytest

SCRIPT = Path(__file__).resolve().parents[1] / "scripts" / "uat_online.py"
spec = importlib.util.spec_from_file_location("uat_online", SCRIPT)
uat = importlib.util.module_from_spec(spec)
spec.loader.exec_module(uat)

EMAIL = "uat@example.com"
BASE = "https://uat.test"


class Server:
    """Kho mẫu giả lập: lọc trùng theo SQL như BE, ghi lại mọi lệnh ghi."""

    def __init__(self, samples=(), *, rating=204, sender=EMAIL, intruder=None):
        self.samples = {x["id"]: x for x in samples}
        self.rating, self.sender, self.intruder = rating, sender, intruder
        self.turns, self.writes, self.sql = {}, [], None
        self.down = False
        self.quota = None  # số lượt 👍 còn lại, None là không giới hạn

    def sample(self, key, question, sql, email, status="pending"):
        self.samples[key] = {
            "id": key,
            "question_vi": question,
            "original_question": question,
            "sql_query": sql,
            "status": status,
            "is_verified": status == "approved",
            "created_by_email": email,
        }

    def ask(self, _client, question, conversation=None, run=True):
        key = f"q{len(self.turns)}"
        sql = self.sql or f"SELECT '{question}'"
        self.turns[key] = (question, sql)
        return {"status": "completed", "query_id": key, "sql": sql}

    def analyst(self, request):
        if request.url.path != "/feedback":
            return httpx.Response(403, json={})
        body = json.loads(request.content)
        question, sql = self.turns[body["query_id"]]
        if body["rating"] == "up":
            if self.quota == 0:
                return httpx.Response(429, headers={"Retry-After": "42"}, json={})
            if self.quota:
                self.quota -= 1
            if self.intruder:
                self.intruder(self, question, sql)
            known = {x["sql_query"] for x in self.samples.values()}
            if self.rating == 204 and sql not in known:
                self.sample("own-" + body["query_id"], question, sql, self.sender)
        return httpx.Response(self.rating)

    def admin(self, request):
        if self.down:
            raise httpx.ConnectError("mất kết nối")
        if request.method == "GET":
            status = request.url.params.get("status", "pending")
            items = [x for x in self.samples.values() if x["status"] == status]
            return httpx.Response(200, json={"items": items, "next_cursor": None})
        key = request.url.path.split("/")[3]
        self.writes.append(key)
        action = request.url.path.rsplit("/", 1)[-1]
        status = {"approve": "approved", "reject": "rejected"}.get(action, "disabled")
        self.samples[key] |= {"status": status, "is_verified": status == "approved"}
        return httpx.Response(200, json=self.samples[key])

    def picked(self, _question):
        return [k for k, x in self.samples.items() if x["is_verified"]]


def run(monkeypatch, server, picked=None, sleep=lambda _seconds: None):
    monkeypatch.setattr(uat, "ask", server.ask)
    monkeypatch.setattr(uat.time, "sleep", sleep)
    clients = [
        httpx.Client(base_url=BASE, transport=httpx.MockTransport(handler))
        for handler in (server.analyst, server.admin)
    ]
    report = uat.Report()
    try:
        uat.feedback_loop(report, *clients, EMAIL, picked or server.picked)
    finally:
        for client in clients:
            client.close()
    return {row["id"]: row["pass"] for row in report.rows}


def only_own(server):
    return all(key.startswith("own-") for key in server.writes)


def test_happy_path_cleans_up_and_reports_missing_rate_limit(monkeypatch):
    server = Server()
    result = run(monkeypatch, server)
    assert result.pop("P1-14") is False  # BE chưa trả 429 nên ca này phải báo lỗi riêng
    assert all(result.values())
    assert {"P1-03", "P1-12", "P1-13", "P1-10", "P1-11"} <= result.keys()
    assert {x["status"] for x in server.samples.values()} == {"disabled", "rejected"}


def test_rate_limit_is_recognised_and_waited_out(monkeypatch):
    server = Server()
    server.quota = 5
    waits = []

    def sleep(seconds):
        waits.append(seconds)
        if seconds > 42:
            server.quota = 5

    result = run(monkeypatch, server, sleep=sleep)
    assert all(result.values())
    assert {"P1-14", "P1-10", "P1-11"} <= result.keys()
    assert waits.count(43) == 1


def test_samples_sent_by_others_during_the_run_are_untouched(monkeypatch):
    def intruder(server, question, sql):
        server.sample("other-question", "Câu khác", "SELECT 2", EMAIL)
        server.sample("other-person", question, sql + " ", "someone@example.com")

    server = Server(intruder=intruder)
    result = run(monkeypatch, server)
    assert result["P1-03"] and result["P1-11"]
    assert server.writes and only_own(server)
    assert server.samples["other-person"]["status"] == "pending"
    assert server.samples["other-question"]["status"] == "pending"


@pytest.mark.parametrize("status", ["pending", "disabled", "approved"])
def test_old_sample_with_same_sql_stops_the_case(monkeypatch, status):
    server = Server()
    server.sql = "SELECT 1"
    server.sample("old", "Câu cũ", "SELECT 1", EMAIL, status)
    result = run(monkeypatch, server)
    assert result["P1-STOP"] is False
    assert server.writes == []
    assert server.samples["old"]["status"] == status


@pytest.mark.parametrize("code", [429, 500])
def test_all_feedback_failing_is_reported(monkeypatch, code):
    server = Server(rating=code)
    result = run(monkeypatch, server)
    assert result["P1-03"] is False and result["P1-STOP"] is False
    assert "P1-12" not in result and "P1-11" not in result
    assert server.writes == []


def test_error_after_enabling_still_disables_own_sample(monkeypatch):
    server = Server()
    server.sample("other-live", "Câu khác", "SELECT 2", "a@example.com", "approved")

    def broken(question):
        if server.samples["own-q0"]["is_verified"]:
            raise httpx.ConnectError("mất kết nối")
        return server.picked(question)

    result = run(monkeypatch, server, broken)
    assert result["P1-STOP"] is False and result["P1-11"] is True
    assert server.samples["own-q0"]["status"] == "disabled"
    assert server.samples["other-live"]["status"] == "approved"
    assert only_own(server)


def test_cleanup_failure_is_reported(monkeypatch):
    server = Server()

    def broken(question):
        if server.samples["own-q0"]["is_verified"]:
            server.down = True
            raise httpx.ConnectError("mất kết nối")
        return []

    assert run(monkeypatch, server, broken)["P1-11"] is False


def test_unexpected_error_still_cleans_up(monkeypatch):
    server = Server()

    def broken(question):
        if server.samples["own-q0"]["is_verified"]:
            raise RuntimeError("lỗi ngoài dự kiến")
        return []

    with pytest.raises(RuntimeError):
        run(monkeypatch, server, broken)
    assert server.samples["own-q0"]["status"] == "disabled"


def test_unknown_sender_stops_the_case(monkeypatch):
    server = Server(sender=None)
    result = run(monkeypatch, server)
    assert result["P1-STOP"] is False
    assert server.writes == []


def test_guard_refuses_unclaimed_id():
    server = Server()
    client = httpx.Client(base_url=BASE, transport=httpx.MockTransport(server.admin))
    own = uat.OwnSamples(client, EMAIL)
    for action in ("approve", "reject", "disable"):
        with pytest.raises(uat.NotOurs):
            own.decide("other-person", action)
    assert server.writes == []
