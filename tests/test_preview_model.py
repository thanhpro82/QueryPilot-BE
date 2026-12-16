import asyncio
import json

import httpx
import pytest
from pydantic import SecretStr

from querypilot import preview_model
from querypilot.config import Settings

REAL_CLIENT = httpx.AsyncClient


def _client_factory(handler):
    def make(*args, **kwargs):
        return REAL_CLIENT(
            transport=httpx.MockTransport(handler), timeout=kwargs.get("timeout")
        )

    return make


@pytest.fixture
def model(monkeypatch):
    cfg = Settings(
        llm_base_url="https://llm.test/v1", llm_model="m", llm_api_key=SecretStr("k")
    )
    monkeypatch.setattr(preview_model, "settings", lambda: cfg)
    monkeypatch.setattr(preview_model, "LLM_RETRY_DELAY", 0)
    return preview_model.PreviewModel()


def _ok(payload: dict) -> httpx.Response:
    return httpx.Response(
        200, json={"choices": [{"message": {"content": json.dumps(payload)}}]}
    )


def test_retry_reports_attempts_and_usage_without_content(model, monkeypatch, caplog):
    from querypilot.step_metrics import query_step

    statuses = iter([503, 200])

    def handler(request):
        if next(statuses) == 503:
            return httpx.Response(503)
        return httpx.Response(200, json={
            "choices": [{"message": {"content": '{"sql":"PRIVATE"}'}}],
            "usage": {
                "prompt_tokens": 100,
                "completion_tokens": 15,
                "prompt_tokens_details": {"cached_tokens": 80},
            },
        })

    async def run():
        async with query_step("q", "sql_generation"):
            return await model.complete("PRIVATE", {})

    monkeypatch.setattr(preview_model.httpx, "AsyncClient", _client_factory(handler))
    caplog.set_level("INFO", logger="uvicorn.error.querypilot")
    assert asyncio.run(run()) == {"sql": "PRIVATE"}
    [event] = [json.loads(r.message) for r in caplog.records if r.name == "uvicorn.error.querypilot"]
    assert event["gateway_calls"] == 2 and event["usage_calls"] == 1
    assert (event["prompt_tokens"], event["completion_tokens"], event["cached_tokens"]) == (100, 15, 80)
    assert "PRIVATE" not in caplog.text


def test_transport_error_is_retried_once(model, monkeypatch):
    calls = []

    def handler(request):
        calls.append(request)
        if len(calls) == 1:
            raise httpx.RemoteProtocolError("Server disconnected")
        return _ok({"question": "ok"})

    monkeypatch.setattr(preview_model.httpx, "AsyncClient", _client_factory(handler))
    assert asyncio.run(model.complete("s", {})) == {"question": "ok"}
    assert len(calls) == 2


def test_server_error_is_retried_but_client_error_is_not(model, monkeypatch):
    statuses = iter([503, 200])

    def flaky(request):
        code = next(statuses)
        return _ok({"a": 1}) if code == 200 else httpx.Response(code)

    monkeypatch.setattr(preview_model.httpx, "AsyncClient", _client_factory(flaky))
    assert asyncio.run(model.complete("s", {})) == {"a": 1}

    calls = []

    def bad(request):
        calls.append(request)
        return httpx.Response(401)

    monkeypatch.setattr(preview_model.httpx, "AsyncClient", _client_factory(bad))
    with pytest.raises(httpx.HTTPStatusError):
        asyncio.run(model.complete("s", {}))
    assert len(calls) == 1


def test_gateway_content_filter_becomes_policy_block(model, monkeypatch):
    from querypilot.block_reasons import UNSAFE_PROMPT
    from querypilot.sql_policy import PolicyDenied

    calls = []

    def filtered(request):
        calls.append(request)
        return httpx.Response(
            400,
            json={
                "code": 400,
                "description": "The response was filtered due to the prompt triggering "
                "Azure OpenAI's content management policy.",
            },
        )

    monkeypatch.setattr(preview_model.httpx, "AsyncClient", _client_factory(filtered))
    with pytest.raises(PolicyDenied) as info:
        asyncio.run(model.complete("s", {}))
    assert info.value.kind == UNSAFE_PROMPT
    assert len(calls) == 1  # không thử lại

    monkeypatch.setattr(
        preview_model.httpx,
        "AsyncClient",
        _client_factory(lambda request: httpx.Response(400, json={"error": "bad"})),
    )
    with pytest.raises(httpx.HTTPStatusError):  # 400 khác vẫn là lỗi dịch vụ
        asyncio.run(model.complete("s", {}))


def test_sql_payload_puts_shared_context_before_question(model, monkeypatch):
    # Prompt caching: phần giống nhau giữa các câu (schema) phải đứng trước câu hỏi,
    # nếu không cache bị cắt ngay sau system prompt.
    # Gateway FPT chỉ cache phần system, nên schema nằm trong system, payload chỉ có câu hỏi.
    seen: list[tuple[str, dict]] = []

    async def complete(system, payload):
        seen.append((system, payload))
        return {"sql": "SELECT 1"}

    monkeypatch.setattr(model, "complete", complete)
    asyncio.run(model.sql("Doanh thu quý 3/2025", "SCHEMA-XYZ"))
    asyncio.run(model.sql("Số đơn tháng 9/2025", "SCHEMA-XYZ"))
    (system1, payload1), (system2, _) = seen
    assert "SCHEMA-XYZ" in system1 and system1 == system2
    assert payload1 == {"question": "Doanh thu quý 3/2025"}


def test_compact_prompts_keep_shared_rules_and_followup_context(model, monkeypatch):
    calls = []

    async def capture(system, payload):
        calls.append((system, payload))
        return {"sql": "SELECT 1"}

    monkeypatch.setattr(model, "complete", capture)
    history = [{"question": "Doanh thu quý 3/2025?"}]
    asyncio.run(model.plan("Còn tháng 8?", history, False))
    asyncio.run(model.sql("Doanh thu tháng 8/2025", "schema"))
    (planner, payload), (sql, _) = calls
    assert payload["turns"] == history and payload["can_clarify"] is False
    for prompt in (planner, sql):
        assert prompt.count(preview_model.GLOSSARY_DEFAULTS) == 1
        assert prompt.count("users.traffic_source") == 1
    assert all(key in planner for key in ("denied", "out_of_scope", "clarification", "summary"))
    assert all(key in sql for key in ("column_fields", "previous_sql", "repair_hint"))


def test_glossary_defines_web_funnel():
    # M28/M27 trong business_glossary.md: câu phễu không phải đoán bước rồi hỏi lại.
    text = preview_model.GLOSSARY_DEFAULTS
    assert "home → department → product → cart → purchase" in text
    assert "phễu mặc định chỉ đếm phiên từng bước" in text
    assert "tỷ lệ chuyển đổi" in text


def test_ranking_direction_and_ties():
    text = preview_model.GLOSSARY_DEFAULTS
    assert "cao nhất dùng DESC" in text
    assert "thấp nhất dùng ASC" in text
    assert "PARTITION BY" in text and "RANK()" in text


def test_glossary_matches_business_glossary_v13():
    # business_glossary.md v1.3: D-10 (top N giữ hòa hạng), mục 4.6 (nhóm tuổi), M28 (tỷ lệ chuyển bước).
    text = preview_model.GLOSSARY_DEFAULTS
    assert "RANK() OVER" in text and "KHÔNG dùng LIMIT N" in text
    assert "'Dưới 18'" in text and "'55 trở lên'" in text and "55+" not in text
    assert "tỷ lệ chuyển bước" in text


def test_insight_prompt_mentions_ties(model, monkeypatch):
    seen: list[str] = []

    async def complete(system, payload):
        seen.append(system)
        return {"insight": "ok"}

    monkeypatch.setattr(model, "complete", complete)
    asyncio.run(model.summarize("Top 5", "SELECT 1", ["a"], [{"a": 1}], False))
    assert "đồng hạng" in seen[0]


def test_m11_default_top_n():
    assert "M11" in preview_model.GLOSSARY_DEFAULTS
    assert "mặc định N = 10" in preview_model.GLOSSARY_DEFAULTS


def test_grouped_ties_outside_sample(model, monkeypatch):
    payloads = []

    async def complete(system, payload):
        payloads.append(payload)
        return {"insight": "ok"}

    monkeypatch.setattr(model, "complete", complete)
    sql = """
        WITH ranked AS (
            SELECT category, product, sales,
                   RANK() OVER (PARTITION BY category ORDER BY sales DESC) AS rnk
            FROM products
        )
        SELECT category AS nhom, product, sales FROM ranked WHERE rnk <= 3
    """
    for tail in ([[10, 9, 8], [10, 9, 8]], [[10, 9, 8, 8], [10, 9]]):
        rows = [
            {"nhom": c, "product": i, "sales": s}
            for c, group in enumerate([[10, 9, 8]] * 7 + tail)
            for i, s in enumerate(group)
        ]
        asyncio.run(model.summarize("Top 3 mỗi nhóm", sql, list(rows[0]), rows, False))
    a, b = payloads
    assert a["sample_rows"] == b["sample_rows"] == rows[:20]
    assert a["row_count"] == b["row_count"] == 27
    assert a["top_n_overflow"] is False
    assert b["top_n_overflow"] is True


@pytest.mark.parametrize(
    "sql,truncated,expected",
    [
        ("SELECT x FROM t QUALIFY RANK() OVER (ORDER BY x ASC) <= 2", False, True),
        ("SELECT x FROM t QUALIFY RANK() OVER (ORDER BY x ASC) <= 3", False, False),
        ("SELECT x FROM t QUALIFY RANK() OVER (ORDER BY x ASC) <= 2", True, None),
        (
            "SELECT x FROM t QUALIFY RANK() OVER (PARTITION BY y ORDER BY x) <= 2",
            False,
            None,
        ),
        (
            "SELECT x FROM (SELECT x,RANK() OVER (ORDER BY x) AS r FROM t) WHERE r<=2",
            False,
            True,
        ),
        ("SELECT x FROM t QUALIFY DENSE_RANK() OVER (ORDER BY x) <= 2", False, None),
        (
            "SELECT * FROM t QUALIFY RANK() OVER (PARTITION BY x ORDER BY y) <= 1",
            False,
            True,
        ),
        ("SELECT x FROM t QUALIFY RANK() OVER (ORDER BY x) <= 10", False, False),
        (
            (
                "SELECT a.x FROM (SELECT x,RANK() OVER (ORDER BY x) AS r FROM t) a "
                "JOIN b ON a.x=b.x WHERE r<=2"
            ),
            False,
            None,
        ),
        ("SELECT x FROM t WHERE r <= 2", False, None),
        ("SELECT x FROM t LIMIT 2", False, None),
        ("SELECT (", False, None),
    ],
)
def test_top_n_evidence(sql, truncated, expected):
    rows = [{"x": 1}, {"x": 2}, {"x": 2}]
    assert preview_model.top_n_overflow(sql, rows, truncated) is expected


def test_repair_does_not_retry_transport_or_rate_limit(model, monkeypatch):
    for error in (httpx.ReadTimeout("timeout"), httpx.Response(429)):
        calls = []

        def handler(request, error=error, calls=calls):
            calls.append(request)
            if isinstance(error, Exception):
                raise error
            return error

        monkeypatch.setattr(preview_model.httpx, "AsyncClient", _client_factory(handler))
        with pytest.raises(httpx.HTTPError):
            asyncio.run(model.repair_sql("question", "schema", "SELECT", "syntax", set()))
        assert len(calls) == 1


def test_examples_follow_turn_and_repair_policy(model, monkeypatch):
    from querypilot.retrieval import FewShotExample

    seen = []

    async def capture(system, payload):
        seen.append((system, payload))
        return {"sql": "SELECT 1"}

    monkeypatch.setattr(model, "complete", capture)
    safe = FewShotExample("FS1", "Đếm đơn", "SELECT COUNT(*) FROM orders", ("orders",), "easy", 1)
    old = FewShotExample("FS2", "old_col", "SELECT OLD_COL FROM orders", ("orders",), "easy", 1)
    asyncio.run(model.sql("Q", "schema", examples=(safe,)))
    asyncio.run(model.sql("Q", "schema", examples=(old,)))
    assert seen[0][0] == seen[1][0]
    assert safe.sql_query not in seen[0][0]
    assert seen[0][1]["examples"][0]["sql_query"] == safe.sql_query
    assert seen[1][1]["examples"][0]["id"] == old.id
    asyncio.run(model.repair_sql(
        "Q", "schema", "SELECT old_col", "old_col", {"old_col"}, examples=(safe, old)
    ))
    assert "old_col" not in str(seen[2]).lower()
    assert [e["id"] for e in seen[2][1]["examples"]] == ["FS1"]
