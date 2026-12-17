"""Bộ SQL hỏng cố ý cho issue #61. Kiểm tra ngoại tuyến: mỗi ca bị bắt đúng tầng, SQL sửa đúng qua sql_policy.

Phần BigQuery dry run của các ca bq_dry_run kiểm bằng scripts/check_repair_fixtures.py vì cần kết nối thật.
"""

from collections import Counter
from pathlib import Path

import pytest
import yaml

from querypilot.sql_policy import InvalidQuery, PolicyDenied, checked_tree

ROOT = Path(__file__).resolve().parents[1]
CASES = yaml.safe_load((ROOT / "eval/datasets/sql_repair_cases.yaml").read_text(encoding="utf-8"))
STAGES = {"invalid_query", "policy", "bq_dry_run"}
NO_RETRY_KINDS = {"sensitive", "write", "disabled"}


def _ids(cases):
    return [c["id"] for c in cases]


def test_shape_and_unique_ids():
    ids = _ids(CASES)
    assert len(ids) == len(set(ids))
    assert len(CASES) >= 20
    for case in CASES:
        assert case["expected_stage"] in STAGES, case["id"]
        assert isinstance(case["repairable"], bool), case["id"]
        assert case["broken_sql"].strip() and case["question_vi"].strip(), case["id"]


def test_each_group_is_covered():
    groups = Counter(c["group"] for c in CASES)
    assert set(groups) == {
        "syntax",
        "unknown_column",
        "structure",
        "bigquery_semantic",
        "must_not_retry",
    }
    assert all(n >= 2 for n in groups.values())


def test_repairable_flag_follows_the_safety_rule():
    # Chỉ lỗi kỹ thuật được sửa lại. Dữ liệu nhạy cảm, lệnh ghi và cột bị Admin tắt phải dừng ngay.
    for case in CASES:
        if case["expected_stage"] == "policy":
            kind = case["expected_kind"]
            assert case["repairable"] == (kind == "unsupported"), case["id"]
            assert (kind in NO_RETRY_KINDS) == (not case["repairable"]), case["id"]
        else:
            assert case["repairable"] is True, case["id"]


def test_non_repairable_cases_have_no_reference_fix():
    for case in CASES:
        if case["repairable"]:
            assert case.get("fixed_sql", "").strip(), case["id"]
        else:
            assert "fixed_sql" not in case, case["id"]


@pytest.mark.parametrize("case", CASES, ids=_ids(CASES))
def test_broken_sql_is_caught_at_the_expected_stage(case):
    columns = case.get("columns_override")
    stage = case["expected_stage"]
    if stage == "invalid_query":
        with pytest.raises(InvalidQuery):
            checked_tree(case["broken_sql"], columns)
    elif stage == "policy":
        with pytest.raises(PolicyDenied) as caught:
            checked_tree(case["broken_sql"], columns)
        assert caught.value.kind == case["expected_kind"]
    else:
        # sql_policy cho qua, lỗi chỉ lộ ra khi BigQuery dry run.
        checked_tree(case["broken_sql"], columns)


@pytest.mark.parametrize(
    "case", [c for c in CASES if c["repairable"]], ids=_ids([c for c in CASES if c["repairable"]])
)
def test_reference_fix_passes_sql_policy(case):
    checked_tree(case["fixed_sql"])
