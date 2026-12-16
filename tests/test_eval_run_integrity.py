"""Ba chốt chặn trước lượt đánh giá chính thức của #49: ổn định theo kết quả, đủ lượt, không trộn lần chạy."""

import pytest

from querypilot.evaluation.report import coverage, stability
from querypilot.evaluation.run_ablation import ensure_same_run, unique_item_ids
from querypilot.evaluation.scoring import result_hash


def test_hash_differs_for_different_wrong_results():
    assert len({result_hash([(v,)]) for v in (100, 200, 300)}) == 3


def test_hash_row_order_follows_flag_and_keeps_duplicates():
    a, b = [(1, "x"), (2, "y")], [(2, "y"), (1, "x")]
    assert result_hash(a) == result_hash(b)
    assert result_hash(a, order_sensitive=True) != result_hash(b, order_sensitive=True)
    assert result_hash([(1,), (1,)]) != result_hash([(1,)])


def test_hash_ignores_column_order_and_float_noise():
    assert result_hash([(1, "x")]) == result_hash([("x", 1)])
    assert result_hash([(0.1 + 0.2,)]) == result_hash([(0.3,)])


def record(run, digest=None, item="E01", config="full"):
    return {"config": config, "item_id": item, "run": run, "result_hash": digest}


def test_three_different_wrong_results_are_not_stable():
    records = [record(1, "a"), record(2, "b"), record(3, "c")]
    assert stability(records, ["E01"], 3) == (0, 1, [])


def test_stability_reports_runs_without_result_separately():
    records = [record(1, "a"), record(2, "a"), record(3)]
    assert stability(records, ["E01"], 3) == (0, 0, ["E01"])


def test_coverage_lists_missing_duplicate_and_extra():
    expected = {"configs": ["full", "full_fewshot"], "item_ids": ["E01"], "runs": 1}
    records = [record(1), record(1), record(1, item="E99")]
    result = coverage(records, **expected)
    assert result["missing"] == [("full_fewshot", "E01", 1)]
    assert result["duplicate"] == [("full", "E01", 1)]
    assert result["extra"] == [("full", "E99", 1)]


def test_resume_requires_same_manifest():
    ensure_same_run(
        {"commit": "a", "runs": 3}, {"commit": "a", "runs": 3}, has_records=True
    )
    ensure_same_run({"commit": "a"}, {"commit": "b"}, has_records=False)
    with pytest.raises(SystemExit, match="commit"):
        ensure_same_run({"commit": "a"}, {"commit": "b"}, has_records=True)
    with pytest.raises(SystemExit):
        ensure_same_run(None, {"commit": "b"}, has_records=True)


def test_duplicate_item_ids_are_rejected():
    unique_item_ids(["E01", "E02"])
    with pytest.raises(SystemExit, match="E01"):
        unique_item_ids(["E01", "E01"])
