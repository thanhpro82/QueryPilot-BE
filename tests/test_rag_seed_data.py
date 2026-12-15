import json
import re
from pathlib import Path

import pytest
import sqlglot

from querypilot.evaluation.golden import answerable, load_golden
from querypilot.evaluation.guard import check_readonly
from querypilot.evaluation.scoring import sql_references
from querypilot.rag_retriever import BLOCKED_COLUMNS, load_examples, load_schema_rows

ROOT = Path(__file__).resolve().parents[1]
PROJECT, DATASET = "querypilot-data01", "thelook_ecommerce_dw"
ROWS = load_schema_rows(ROOT / "seeds/schema_metadata.json")
EXAMPLES = load_examples(ROOT / "seeds/few_shot_examples.json")
GOLDEN = load_golden(ROOT / "eval/datasets/golden_vi.yaml")


def documented_columns() -> set[tuple[str, str, str]]:
    text = (ROOT / "docs/data_model.md").read_text(encoding="utf-8")
    section = text.split("### 3.3.")[1].split("\n## 4.")[0]
    found = set()
    for table, body in re.findall(
        r"#### \d+\. Bảng `(\w+)`.*?\n(.*?)(?=\n#### |\Z)", section, re.DOTALL
    ):
        for column, dtype in re.findall(
            r"^\| `(\w+)` \| `(\w+)` \|", body, re.MULTILINE
        ):
            found.add((table, column, dtype))
    return found


def schema() -> dict:
    columns: dict[str, dict[str, str]] = {}
    for row in ROWS:
        if row.column_name:
            columns.setdefault(row.table_name, {})[row.column_name] = (
                row.data_type or ""
            )
    return {PROJECT: {DATASET: columns}}


def test_schema_seed_matches_data_model():
    tables = [r for r in ROWS if r.column_name is None]
    columns = {
        (r.table_name, r.column_name, r.data_type) for r in ROWS if r.column_name
    }
    assert len(tables) == 7
    assert len(ROWS) == 85
    assert columns == documented_columns()


def test_blocked_columns_are_not_allowed():
    blocked = {r.key for r in ROWS if not r.is_allowed}
    assert blocked == set(BLOCKED_COLUMNS)


def test_categorical_columns_have_labelled_samples():
    for key in [
        ("order_items", "status"),
        ("products", "category"),
        ("events", "event_type"),
        ("users", "country"),
    ]:
        row = next(r for r in ROWS if r.key == key)
        assert row.sample_values and all(label for _, label in row.sample_values)
    category = next(r for r in ROWS if r.key == ("products", "category"))
    assert len(category.sample_values) == 26


@pytest.mark.parametrize("example", EXAMPLES, ids=lambda e: e.id)
def test_few_shot_sql_is_safe_and_consistent(example):
    check_readonly(example.sql_query, project=PROJECT, dataset=DATASET, schema=schema())
    tables, _ = sql_references(example.sql_query, schema())
    assert tables == set(example.tables_used)
    assert example.difficulty in {"easy", "medium", "hard"}
    tree = sqlglot.parse_one(example.sql_query, dialect="bigquery")
    for table in tree.find_all(sqlglot.exp.Table):
        if table.db:
            assert (table.catalog, table.db) == (PROJECT, DATASET)


@pytest.mark.parametrize("example", EXAMPLES, ids=lambda e: e.id)
def test_few_shot_time_filters_use_partition(example):
    if "created_at >=" in example.sql_query:
        assert "created_ym" in example.sql_query


def test_few_shot_ids_unique_and_disjoint_from_eval():
    assert len({e.id for e in EXAMPLES}) == len(EXAMPLES)
    eval_questions = {t.question_vi for t in GOLDEN}
    assert not eval_questions & {e.question_vi for e in EXAMPLES}
    eval_sql = {" ".join(t.gold_sql.split()) for t in answerable(GOLDEN)}
    assert not eval_sql & {" ".join(e.sql_query.split()) for e in EXAMPLES}


@pytest.mark.parametrize("turn", answerable(GOLDEN), ids=lambda t: t.item_id)
def test_gold_sql_is_safe_and_lists_its_tables(turn):
    check_readonly(turn.gold_sql, project=PROJECT, dataset=DATASET, schema=schema())
    tables, _ = sql_references(turn.gold_sql, schema())
    assert tables == set(turn.tables_used)


def test_golden_set_shape():
    tiers = {}
    for item in {t.question_id: t for t in GOLDEN}.values():
        tiers[item.tier] = tiers.get(item.tier, 0) + 1
    assert tiers == {
        "easy": 15,
        "medium": 16,
        "hard": 10,
        "ambiguous": 5,
        "followup": 5,
    }
    assert len(answerable(GOLDEN)) == 51


def test_few_shot_metadata_records_verification():
    data = json.loads(
        (ROOT / "seeds/few_shot_examples.json").read_text(encoding="utf-8")
    )
    for example in data["examples"]:
        assert example["dry_run_bytes"] < 52_428_800
        assert example["result_rows"] > 0


GOLDEN_NEW = load_golden(ROOT / "eval/datasets/golden_vi_new_draft.yaml")


def test_golden_new_draft_shape_and_disjoint():
    tiers = {}
    for item in {t.question_id: t for t in GOLDEN_NEW}.values():
        tiers[item.tier] = tiers.get(item.tier, 0) + 1
    assert tiers == {
        "easy": 18,
        "medium": 17,
        "hard": 12,
        "ambiguous": 6,
        "followup": 6,
    }
    old_ids = {t.question_id for t in GOLDEN}
    assert not old_ids & {t.question_id for t in GOLDEN_NEW}
    assert len(answerable(GOLDEN)) + len(answerable(GOLDEN_NEW)) == 110
    questions = {t.question_vi for t in GOLDEN} | {e.question_vi for e in EXAMPLES}
    assert not questions & {t.question_vi for t in GOLDEN_NEW}
    sqls = {" ".join(t.gold_sql.split()) for t in answerable(GOLDEN)} | {
        " ".join(e.sql_query.split()) for e in EXAMPLES
    }
    assert not sqls & {" ".join(t.gold_sql.split()) for t in answerable(GOLDEN_NEW)}


@pytest.mark.parametrize("turn", answerable(GOLDEN_NEW), ids=lambda t: t.item_id)
def test_new_gold_sql_is_safe_and_lists_its_tables(turn):
    check_readonly(turn.gold_sql, project=PROJECT, dataset=DATASET, schema=schema())
    tables, _ = sql_references(turn.gold_sql, schema())
    assert tables == set(turn.tables_used)
