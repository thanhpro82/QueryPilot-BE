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
from querypilot.rag_retriever import SchemaRow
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


POLICY = RuntimePolicy(30 * MIB, 120 * MIB, {"orders": {"order_id", "status"}})


class Client:
    """BigQuery giả, ghi lại SQL của từng job thực thi."""

    def __init__(self, size, gold_size=0):
        self.size, self.gold_size, self.jobs = size, gold_size, []

    def query(self, sql, job_config):
        if job_config.dry_run:
            return SimpleNamespace(total_bytes_processed=self.gold_size if sql == GOLD else self.size)
        assert job_config.maximum_bytes_billed == POLICY.limit_bytes
        self.jobs.append(sql)
        return SimpleNamespace(result=lambda **_kwargs: [{"so_don": 1}])


def generate(monkeypatch, tmp_path, client, sql, *, prompt="product", gold=GOLD, approve=False):
    asked = []

    async def reply(self, *_args):
        asked.append(sql)
        return {"content": json.dumps({"sql": sql})}

    monkeypatch.setattr(
        run_ablation.bigquery.Client, "from_service_account_json", lambda *_a, **_k: client
    )
    monkeypatch.setattr(run_ablation, "configured_policy", lambda: POLICY)
    monkeypatch.setattr(ProductLlm, "sql", reply)
    monkeypatch.setattr(run_ablation.Llm, "sql", reply)
    turn = EvalTurn("E01", "E01", "easy", "approved", "Số đơn?", "completed", gold, (), False)
    contexts = {("full_fewshot", "E01"): {
        "prompt_block": "{}", "product_block": "{}", "product_examples": ()}}
    args = SimpleNamespace(
        prompt=prompt, approve_large=approve, concurrency=1, runs=1, configs=["full_fewshot"]
    )
    rows = [SchemaRow("orders", c, "STRING", "", "", (), True) for c in ("order_id", "status", "user_id")]
    run = run_ablation.generation_pass(
        args, run_ablation.settings(), rows, [turn], contexts, tmp_path
    )
    try:
        asyncio.run(run)
    finally:
        client.asked = asked
    [line] = (tmp_path / "records.jsonl").read_text("utf-8").splitlines()
    return json.loads(line)


FILTERED = GOLD + " WHERE o.status = 'Complete'"


@pytest.mark.parametrize(
    ("sql", "size", "status", "passed"),
    [
        (f"DELETE FROM {ORDERS} WHERE TRUE", 0, "guard:POLICY", False),
        (f"SELECT COUNT(o.user_id) AS n FROM {ORDERS} AS o", 0, "guard:POLICY", False),
        (FILTERED, 120 * MIB + 1, "guard:COST_LIMIT", True),
        (FILTERED, 30 * MIB, "guard:NEEDS_APPROVAL", True),
        (FILTERED, 1, "executed", True),
    ],
)
def test_product_run_stops_when_sql_is_refused(tmp_path, monkeypatch, sql, size, status, passed):
    client = Client(size)
    row = generate(monkeypatch, tmp_path, client, sql)
    executed = status == "executed"
    assert (row["status"], row["product_validator_pass"]) == (status, passed)
    assert row["correct"] is executed
    assert client.jobs[0] == GOLD and len(client.jobs) == 1 + executed
    assert executed or row["block_reason"]


@pytest.mark.parametrize("prompt", ["product", "fixed"])
@pytest.mark.parametrize(
    ("gold", "gold_size", "approve", "code"),
    [
        (f"SELECT COUNT(o.user_id) AS n FROM {ORDERS} AS o", 0, True, "POLICY"),
        (GOLD, 120 * MIB + 1, True, "COST_LIMIT"),
        (GOLD, 30 * MIB, False, "NEEDS_APPROVAL"),
    ],
)
def test_refused_gold_sql_stops_before_any_job_or_model_call(
    tmp_path, monkeypatch, prompt, gold, gold_size, approve, code
):
    client = Client(0, gold_size)
    with pytest.raises(SystemExit, match=f"E01.*{code}"):
        generate(monkeypatch, tmp_path, client, GOLD, prompt=prompt, gold=gold, approve=approve)
    assert client.jobs == [] and client.asked == []


def test_approved_gold_sql_runs_under_configured_limit(tmp_path, monkeypatch):
    client = Client(1, 120 * MIB)
    assert generate(monkeypatch, tmp_path, client, FILTERED, approve=True)["status"] == "executed"
    assert len(client.jobs) == 2


@pytest.mark.parametrize(("size", "code"), [(120 * MIB + 1, "COST_LIMIT"),
                                            (30 * MIB, "NEEDS_APPROVAL")])
def test_fixed_prompt_uses_configured_thresholds(tmp_path, monkeypatch, size, code):
    client = Client(size)
    row = generate(monkeypatch, tmp_path, client, FILTERED, prompt="fixed")
    assert row["status"] == f"guard:{code}"
    assert client.jobs == [GOLD]
