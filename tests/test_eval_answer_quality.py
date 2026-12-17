"""Phân loại kết quả planner phải khớp cách sản phẩm xử lý lượt đầu."""

import asyncio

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
