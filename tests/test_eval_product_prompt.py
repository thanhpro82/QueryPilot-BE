"""Chế độ --prompt product phải gửi đúng thông điệp mà sản phẩm gửi."""

import asyncio
import json

import pytest

from querypilot import step_metrics
from querypilot.evaluation.guard import GuardError
from querypilot.evaluation.run_ablation import ProductLlm, product_context
from querypilot.preview_model import GLOSSARY_DEFAULTS, PreviewModel
from querypilot.retrieval import RetrievalContext
from querypilot.sql_policy import PolicyDenied

CONTEXT = RetrievalContext((), (), (), False, "test", 0)


def test_uses_product_prompt_and_reports_usage(monkeypatch):
    sent = {}

    async def complete(self, system, payload):
        sent.update(system=system, payload=payload)
        step_metrics.gateway_attempt()
        step_metrics.record_usage({"prompt_tokens": 12, "completion_tokens": 3})
        return {"sql": "SELECT 1"}

    monkeypatch.setattr(PreviewModel, "complete", complete)
    reply = asyncio.run(ProductLlm().sql("Doanh thu?", product_context(CONTEXT)))
    assert GLOSSARY_DEFAULTS in sent["system"]
    assert "low_stock_threshold = 3" in sent["system"]
    assert sent["payload"] == {"question": "Doanh thu?"}
    assert json.loads(reply["content"]) == {"sql": "SELECT 1"}
    assert (reply["prompt_tokens"], reply["completion_tokens"]) == (12, 3)


def test_denied_is_recorded_as_guard(monkeypatch):
    async def sql(self, *_args, **_kwargs):
        raise PolicyDenied("restricted")

    monkeypatch.setattr(PreviewModel, "sql", sql)
    with pytest.raises(GuardError):
        asyncio.run(ProductLlm().sql("Email khách?", "{}"))
