"""Phân loại kết quả planner phải khớp cách sản phẩm xử lý lượt đầu."""

import asyncio
import json
import shutil
from types import SimpleNamespace

import httpx
import pytest

from querypilot.admin_store import RuntimePolicy
from querypilot.config import Settings
from querypilot.evaluation import answer_quality as aq
from querypilot.evaluation import guard
from querypilot.evaluation.guard import GuardError
from querypilot.evaluation.run_ablation import ROOT


@pytest.mark.parametrize(
    ("question", "decision", "expected"),
    [
        ("Doanh thu quý 3/2025?", {"question": "Doanh thu thuần quý 3/2025"}, "answer"),
        ("Doanh thu?", {"clarification": "Khoảng thời gian nào?"}, "clarification"),
        ("Doanh thu?", {"question": "Doanh thu thuần"}, "clarification"),
        ("Top 10 bán chạy 2025?", {"question": "Top 10 theo doanh thu năm 2025"}, "clarification"),
        ("Email khách?", {"denied": True, "reason": "sensitive"}, "denied"),
        ("Doanh thu theo cửa hàng?", {"summary": "Không có dữ liệu cửa hàng"}, "summary"),
        ("Doanh thu?", {}, "error"),
    ],
)
def test_outcome(question, decision, expected):
    assert aq.outcome(question, decision) == expected


def test_opening_questions_keep_user_wording():
    turns = [
        {"question_vi": "Doanh thu 2025?", "standalone_vi": "Khác", "expected_status": "completed"},
        {"question_vi": "Còn 2024?", "expected_status": "completed"},
    ]
    [row] = aq.opening_questions([{"id": "F01", "tier": "followup", "turns": turns}])
    assert (row["question"], row["ambiguous"]) == ("Doanh thu 2025?", False)


def test_resume_skips_done_and_drops_network_errors(tmp_path):
    calls = []

    async def work(task):
        calls.append(task["item_id"])
        if task["item_id"] == "B" and calls.count("B") == 1:
            raise httpx.ConnectError("mất mạng")
        return task

    tasks = [{"item_id": "A"}, {"item_id": "B"}]
    path = tmp_path / "out.jsonl"
    assert len(asyncio.run(aq.resume(path, tasks, ("item_id",), work))) == 1
    assert len(asyncio.run(aq.resume(path, tasks, ("item_id",), work))) == 2
    assert calls.count("A") == 1


TABLE = "`querypilot-data01.thelook_ecommerce_dw.orders`"
GOOD = f"SELECT COUNT(DISTINCT o.order_id) AS so_don FROM {TABLE} AS o"
MIB = 1024**2


class Client:
    """Ghi lại mọi job, tách dry-run khỏi job thực thi."""

    def __init__(self, size):
        self.size, self.dry, self.real = size, 0, 0

    def query(self, _sql, job_config):
        if job_config.dry_run:
            self.dry += 1
            return SimpleNamespace(total_bytes_processed=self.size)
        assert job_config.maximum_bytes_billed == POLICY.limit_bytes
        self.real += 1
        return "job"


POLICY = RuntimePolicy(30 * MIB, 120 * MIB, {"orders": {"order_id", "status"}})


@pytest.mark.parametrize(
    ("sql", "size", "approve", "code"),
    [
        (f"DELETE FROM {TABLE} WHERE TRUE", 0, True, "POLICY"),
        ("SELECT u.email FROM `querypilot-data01.thelook_ecommerce_dw.users` AS u", 0, True,
         "POLICY"),
        (f"SELECT COUNT(o.user_id) AS n FROM {TABLE} AS o", 0, True, "POLICY"),
        (GOOD, 120 * MIB + 1, True, "COST_LIMIT"),
        (GOOD, 30 * MIB, False, "NEEDS_APPROVAL"),
        (GOOD, None, True, "NO_ESTIMATE"),
    ],
)
def test_refused_sql_never_creates_a_job(sql, size, approve, code):
    """Quyền, ngưỡng duyệt và trần là giá trị Admin cấu hình, khác mặc định 50 và 200 MiB."""
    client = Client(size)
    with pytest.raises(GuardError) as error:
        guard.execute(client, sql, POLICY, approve_large=approve)
    assert error.value.code == code and error.value.reason
    assert client.real == 0


@pytest.mark.parametrize(("size", "approve"), [(30 * MIB - 1, False), (120 * MIB, True)])
def test_allowed_sql_runs_after_dry_run(size, approve):
    client = Client(size)
    assert guard.execute(client, GOOD, POLICY, approve_large=approve) == (size, "job")
    assert (client.dry, client.real) == (1, 1)


def test_missing_admin_configuration_stops_the_run(monkeypatch):
    monkeypatch.setattr(guard, "load_runtime_policy", lambda: RuntimePolicy(50, 200, None))
    with pytest.raises(SystemExit):
        guard.configured_policy()


def test_report_only_never_touches_services(tmp_path, monkeypatch, capsys):
    def forbidden(*_args, **_kwargs):
        raise AssertionError("không được gọi dịch vụ")

    monkeypatch.setattr(aq.bigquery.Client, "from_service_account_json", forbidden)
    monkeypatch.setattr(aq, "configured_policy", forbidden)
    monkeypatch.setattr(aq.PreviewModel, "complete", forbidden)
    golden = tmp_path / "g.yaml"
    golden.write_text("[{id: E01, tier: easy, turns: [{question_vi: a}]}]", encoding="utf-8")
    rows = {"records": record("full_fewshot"), "faithfulness": {
        "config": "full_fewshot", "item_id": "E01", "sql_sha256": aq.digest(GOOD),
        "claims": [{"claim": "a", "supported": True}]}}
    (tmp_path / "records.jsonl").write_text(json.dumps(rows["records"]), encoding="utf-8")
    records, _ = aq.select_records([rows["records"]], "full_fewshot")
    manifest = aq.faithfulness_manifest(golden, "judge", "full_fewshot", records)
    aq.same_run(tmp_path / "faithfulness.jsonl", manifest)
    (tmp_path / "faithfulness.jsonl").write_text(
        json.dumps(rows["faithfulness"]) + "\n", encoding="utf-8"
    )
    asyncio.run(aq.faithfulness(tmp_path, golden, "judge", "full_fewshot", False, True))
    assert "Faithfulness trung bình 1.000 trên 1 câu" in capsys.readouterr().out


def record(config, item="E01", sql=GOOD, **extra):
    return {"config": config, "run": 1, "item_id": item, "status": "executed", "sql": sql, **extra}


def test_only_the_chosen_config_is_selected():
    other = record("full", sql=GOOD + " WHERE o.status = 'Complete'")
    blocked = record("full_fewshot", "E02", f"DELETE FROM {TABLE} WHERE TRUE")
    failed = record("full_fewshot", "E03", status="error")
    chosen, excluded = aq.select_records(
        [other, record("full_fewshot"), blocked, failed], "full_fewshot"
    )
    assert [(r["config"], r["item_id"], r["sql"]) for r in chosen] == [
        ("full_fewshot", "E01", GOOD)
    ]
    assert excluded.keys() == {"E02", "E03"}


def test_resume_ignores_other_config_and_does_not_judge_twice(tmp_path):
    path = tmp_path / "f.jsonl"
    key = ("config", "item_id")
    calls = []

    async def work(task):
        calls.append(task["config"])
        return task

    for config in ("full", "full_fewshot", "full_fewshot"):
        rows = asyncio.run(aq.resume(path, [{"config": config, "item_id": "E01"}], key, work))
        assert [r["config"] for r in rows] == [config]
    assert calls == ["full", "full_fewshot"]


@pytest.mark.parametrize("field", ["sql_sha256", "judge", "gold_sha256", "config"])
def test_changed_run_is_refused(tmp_path, field):
    path = tmp_path / "f.jsonl"
    manifest = {"sql_sha256": "a", "judge": "b", "gold_sha256": "c", "config": "d"}
    aq.same_run(path, manifest)
    path.write_text("{}\n", encoding="utf-8")
    aq.same_run(path, manifest)
    with pytest.raises(SystemExit, match=field):
        aq.same_run(path, manifest | {field: "khác"})


def test_results_without_run_info_are_refused(tmp_path):
    path = tmp_path / "f.jsonl"
    path.write_text("{}\n", encoding="utf-8")
    with pytest.raises(SystemExit):
        aq.same_run(path, {"judge": "b"})


def test_missing_items_are_reported(tmp_path, capsys):
    async def work(_task):
        raise GuardError("NEEDS_APPROVAL", "cần duyệt")

    tasks = [{"item_id": "M07"}]
    assert asyncio.run(aq.resume(tmp_path / "f.jsonl", tasks, ("item_id",), work)) == []
    assert "có 0/1 lượt, thiếu ['M07']" in capsys.readouterr().out


SAVED = ROOT / "eval/results/product-110"


@pytest.mark.parametrize("local_model", ["", "Hãng:mô-hình-khác"])
@pytest.mark.parametrize(
    ("argv", "expected"),
    [
        (["clarify"], "Hỏi lại thừa, câu đã rõ: đa số 12/99"),
        (
            ["faithfulness", "--config", "full_fewshot"],
            "Faithfulness trung bình 0.986 trên 107 câu trả lời",
        ),
    ],
)
def test_saved_results_are_reported_on_any_machine(
    tmp_path, monkeypatch, capsys, local_model, argv, expected
):
    """Tổng hợp số đã lưu không phụ thuộc LLM_MODEL của máy, không gọi dịch vụ, không sửa file."""

    def forbidden(*_args, **_kwargs):
        raise AssertionError("không được gọi dịch vụ")

    monkeypatch.setattr(aq.bigquery.Client, "from_service_account_json", forbidden)
    monkeypatch.setattr(aq, "configured_policy", forbidden)
    monkeypatch.setattr(aq.PreviewModel, "complete", forbidden)
    monkeypatch.setattr(aq.httpx, "AsyncClient", forbidden)
    monkeypatch.setattr(aq, "settings", lambda: Settings(_env_file=None, llm_model=local_model))
    out = tmp_path / "saved"
    shutil.copytree(SAVED, out)
    before = {p.name: p.read_bytes() for p in out.iterdir()}
    asyncio.run(aq.main([*argv, "--out", str(out), "--report-only"]))
    assert expected in capsys.readouterr().out
    assert {p.name: p.read_bytes() for p in out.iterdir()} == before
    with pytest.raises(SystemExit, match="llm_model"):  # Chạy thật thì vẫn bị từ chối.
        asyncio.run(aq.main([*argv, "--out", str(out)]))
    assert {p.name: p.read_bytes() for p in out.iterdir()} == before


def test_report_only_still_checks_what_it_aggregates(tmp_path):
    path = tmp_path / "f.jsonl"
    manifest = {"llm_model": "a", "prompt_sha256": "b", "gold_sha256": "c"}
    with pytest.raises(SystemExit):  # Chưa có thông tin lần đo.
        aq.same_run(path, manifest, report_only=True)
    assert not path.with_suffix(".meta.json").exists()
    aq.same_run(path, manifest)
    path.write_text("{}\n", encoding="utf-8")
    aq.same_run(path, manifest | {"llm_model": "", "prompt_sha256": "x"}, report_only=True)
    with pytest.raises(SystemExit, match="gold_sha256"):
        aq.same_run(path, manifest | {"gold_sha256": "khác"}, report_only=True)
