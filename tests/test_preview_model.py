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
        return REAL_CLIENT(transport=httpx.MockTransport(handler), timeout=kwargs.get("timeout"))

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
