"""Phân loại kết quả planner phải khớp cách sản phẩm xử lý lượt đầu."""

import asyncio
from types import SimpleNamespace

import httpx
import pytest

from querypilot.evaluation import answer_quality as aq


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
        assert job_config.maximum_bytes_billed == 200 * MIB
        self.real += 1
        return "job"


@pytest.mark.parametrize(
    ("sql", "size", "approve", "reason"),
    [
        (f"DELETE FROM {TABLE} WHERE TRUE", 0, True, "chính sách chặn"),
        ("SELECT u.email FROM `querypilot-data01.thelook_ecommerce_dw.users` AS u", 0, True,
         "chính sách chặn"),
        (GOOD, 200 * MIB + 1, True, "vượt trần"),
        (GOOD, 50 * MIB, False, "cần duyệt"),
        (GOOD, None, True, "không ước tính"),
    ],
)
def test_refused_sql_never_creates_a_job(sql, size, approve, reason):
    client = Client(size)
    with pytest.raises(aq.Excluded, match=reason):
        aq.execute(client, sql, approve_large=approve)
    assert client.real == 0


@pytest.mark.parametrize(("size", "approve"), [(50 * MIB - 1, False), (200 * MIB, True)])
def test_allowed_sql_runs_after_dry_run(size, approve):
    client = Client(size)
    assert aq.execute(client, GOOD, approve_large=approve) == "job"
    assert (client.dry, client.real) == (1, 1)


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
        raise aq.Excluded("cần duyệt")

    tasks = [{"item_id": "M07"}]
    assert asyncio.run(aq.resume(tmp_path / "f.jsonl", tasks, ("item_id",), work)) == []
    assert "có 0/1 lượt, thiếu ['M07']" in capsys.readouterr().out
