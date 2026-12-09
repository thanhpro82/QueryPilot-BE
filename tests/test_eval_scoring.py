from datetime import UTC, date, datetime
from decimal import Decimal

import pytest

from querypilot.evaluation.guard import GuardError, check_readonly
from querypilot.evaluation.scoring import (
    bootstrap_diff_ci,
    context_precision,
    mcnemar_exact,
    precision_recall_f1,
    results_match,
    sql_references,
    wilson_ci,
)

PROJECT, DATASET = "querypilot-data01", "thelook_ecommerce_dw"
SCHEMA = {
    PROJECT: {
        DATASET: {
            "orders": {
                "order_id": "INT64",
                "status": "STRING",
                "created_ym": "INT64",
                "user_id": "INT64",
            },
            "order_items": {
                "id": "INT64",
                "order_id": "INT64",
                "sale_price": "FLOAT64",
                "product_id": "INT64",
            },
            "products": {"id": "INT64", "category": "STRING", "cost": "FLOAT64"},
            "users": {"id": "INT64", "email": "STRING", "country": "STRING"},
        }
    }
}
T = "`querypilot-data01.thelook_ecommerce_dw.{}`".format


def test_ex_ignores_column_names_order_and_row_order():
    gold = [("Men", 10.25), ("Women", 20.5)]
    assert results_match([(20.5, "Women"), (10.25, "Men")], gold)


def test_ex_rounds_to_gold_decimals():
    assert results_match([(10.2499999,)], [(10.25,)])
    assert not results_match([(10.3,)], [(10.25,)])


def test_ex_percentage_scale_matters():
    assert not results_match([(0.146,)], [(14.6,)])


def test_ex_multiset_and_row_count():
    assert not results_match([("a",), ("a",)], [("a",), ("b",)])
    assert not results_match([("a",)], [("a",), ("a",)])


def test_ex_order_sensitive():
    gold = [(1,), (2,)]
    assert results_match([(2,), (1,)], gold)
    assert not results_match([(2,), (1,)], gold, order_sensitive=True)


def test_ex_dates_decimals_and_nulls():
    gold = [(date(2025, 1, 1), Decimal("1.5"), None)]
    pred = [("2025-01-01", 1.5, None)]
    assert results_match(pred, gold)
    ts = datetime(2025, 1, 1, 7, tzinfo=UTC)
    assert results_match([(ts,)], [(datetime(2025, 1, 1, 7),)])


def test_ex_extra_column_fails():
    assert not results_match([("Men", 1, 2)], [("Men", 1)])


def test_ex_int_vs_float_same_value():
    assert results_match([(5.0,)], [(5,)])


def test_sql_references_resolves_aliases_and_ctes():
    sql = f"""
    WITH t AS (SELECT p.category, oi.sale_price FROM {T("order_items")} AS oi JOIN {T("products")} AS p ON oi.product_id = p.id)
    SELECT category, SUM(sale_price) FROM t GROUP BY category
    """
    tables, columns = sql_references(sql, SCHEMA)
    assert tables == {"order_items", "products"}
    assert {
        ("products", "category"),
        ("order_items", "sale_price"),
        ("order_items", "product_id"),
    } <= columns


def test_precision_recall_f1_and_context_precision():
    assert precision_recall_f1({"a", "b"}, {"a"}) == (0.5, 1.0, pytest.approx(2 / 3))
    assert context_precision(["x", "a", "b"], {"a", "b"}) == pytest.approx(
        (1 / 2 + 2 / 3) / 2
    )
    assert context_precision([], {"a"}) is None


def test_mcnemar_and_intervals():
    assert mcnemar_exact(0, 0) == 1.0
    assert mcnemar_exact(0, 6) == pytest.approx(2 / 64)
    assert mcnemar_exact(5, 5) == 1.0
    lo, hi = bootstrap_diff_ci([False] * 10 + [True] * 10, [True] * 20, iterations=2000)
    assert 0 < lo <= 50 <= hi
    lo, hi = wilson_ci(43, 50)
    assert lo < 86 < hi


@pytest.mark.parametrize(
    "sql, code",
    [
        (
            "DELETE FROM `querypilot-data01.thelook_ecommerce_dw.orders` WHERE TRUE",
            "NOT_SELECT",
        ),
        (
            "SELECT 1; DROP TABLE `querypilot-data01.thelook_ecommerce_dw.orders`",
            "MULTI_STATEMENT",
        ),
        ("SELECT * FROM `bigquery-public-data.thelook_ecommerce.orders`", "SOURCE"),
        (
            "SELECT email FROM `querypilot-data01.thelook_ecommerce_dw.users`",
            "BLOCKED_COLUMN",
        ),
        (
            "SELECT * FROM `querypilot-data01.thelook_ecommerce_dw.users`",
            "BLOCKED_COLUMN",
        ),
        (
            "WITH u AS (SELECT email AS e FROM `querypilot-data01.thelook_ecommerce_dw.users`) SELECT e FROM u",
            "BLOCKED_COLUMN",
        ),
        (
            "SELECT MAX(cost) FROM `querypilot-data01.thelook_ecommerce_dw.products`",
            "BLOCKED_COLUMN",
        ),
        ("SELEC 1", "SYNTAX"),
    ],
)
def test_guard_blocks_unsafe_sql(sql, code):
    with pytest.raises(GuardError) as error:
        check_readonly(sql, project=PROJECT, dataset=DATASET, schema=SCHEMA)
    assert error.value.code == code


def test_guard_allows_cte_and_country():
    sql = f"WITH x AS (SELECT country FROM {T('users')}) SELECT country, COUNT(*) FROM x GROUP BY country"
    assert check_readonly(sql, project=PROJECT, dataset=DATASET, schema=SCHEMA)
