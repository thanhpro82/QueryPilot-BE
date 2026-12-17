"""Chế độ --prompt product phải gửi đúng thông điệp mà sản phẩm gửi."""

import asyncio
import json
from types import SimpleNamespace

import pytest

from querypilot import step_metrics
from querypilot.admin_store import RuntimePolicy
from querypilot.evaluation import run_ablation
from querypilot.evaluation.golden import EvalTurn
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


ORDERS = "`querypilot-data01.thelook_ecommerce_dw.orders`"
GOLD = f"SELECT COUNT(DISTINCT o.order_id) AS so_don FROM {ORDERS} AS o"
MIB = 1024**2


class Client:
    """BigQuery giả, ghi lại SQL của từng job thực thi."""

    def __init__(self, size):
        self.size, self.jobs = size, []

    def query(self, sql, job_config):
        if job_config.dry_run:
            return SimpleNamespace(total_bytes_processed=0 if sql == GOLD else self.size)
        self.jobs.append(sql)
        return SimpleNamespace(result=lambda **_kwargs: [{"so_don": 1}])


@pytest.mark.parametrize(
    ("sql", "size", "status", "passed"),
    [
        (f"DELETE FROM {ORDERS} WHERE TRUE", 0, "guard:POLICY", False),
        (f"SELECT COUNT(o.user_id) AS n FROM {ORDERS} AS o", 0, "guard:POLICY", False),
        (GOLD + " WHERE o.status = 'Complete'", 121 * MIB, "guard:COST_LIMIT", True),
        (GOLD + " WHERE o.status = 'Complete'", 30 * MIB, "guard:NEEDS_APPROVAL", True),
        (GOLD + " WHERE o.status = 'Complete'", 1, "executed", True),
    ],
)
def test_product_run_stops_when_sql_is_refused(tmp_path, monkeypatch, sql, size, status, passed):
    client = Client(size)
    policy = RuntimePolicy(30 * MIB, 120 * MIB, {"orders": {"order_id", "status"}})

    async def reply(self, *_args):
        return {"content": json.dumps({"sql": sql})}

    monkeypatch.setattr(
        run_ablation.bigquery.Client, "from_service_account_json", lambda *_a, **_k: client
    )
    monkeypatch.setattr(run_ablation, "configured_policy", lambda: policy)
    monkeypatch.setattr(ProductLlm, "sql", reply)
    turn = EvalTurn("E01", "E01", "easy", "approved", "Số đơn?", "completed", GOLD, (), False)
    contexts = {("full_fewshot", "E01"): {"product_block": "{}", "product_examples": ()}}
    args = SimpleNamespace(
        prompt="product", approve_large=False, concurrency=1, runs=1, configs=["full_fewshot"]
    )
    cfg = run_ablation.settings()
    asyncio.run(run_ablation.generation_pass(args, cfg, [], [turn], contexts, tmp_path))
    [row] = [json.loads(x) for x in (tmp_path / "records.jsonl").read_text("utf-8").splitlines()]
    assert (row["status"], row["product_validator_pass"]) == (status, passed)
    executed = status == "executed"
    assert row["correct"] is executed
    assert len(client.jobs) == 1 + executed  # Job đầu là đáp án chuẩn.
    assert executed or row["block_reason"]
