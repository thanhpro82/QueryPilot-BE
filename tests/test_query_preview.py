import re
from pathlib import Path
from unittest.mock import Mock

import pytest

from querypilot.warehouse import APPROVAL, LIMIT, Warehouse

SOURCE = "querypilot-data01.thelook_ecommerce_dw"
ORDERS = f"SELECT COUNT(*) AS n FROM `{SOURCE}.orders`"


def example(letter):
    setup = (Path(__file__).parents[1] / "scripts/bq_setup_thelook.sql").read_text(
        "utf-8"
    )
    return re.search(rf"-- Kịch bản {letter}:.*?\n(.*?);", setup, re.DOTALL)[1]


@pytest.mark.parametrize(
    ("letter", "size", "status"),
    [
        ("A", 1_026_181, "ready"),
        ("B", 150_000_000, "awaiting_approval"),
        ("C", 245_414_620, "blocked"),
        ("D", None, "blocked"),
    ],
)
def test_handoff_examples(letter, size, status):
    client, audit = Mock(), Mock()
    client.query.return_value.total_bytes_processed = size
    result = Warehouse(client, audit).preview(example(letter), "q", "u")
    assert result.status == status
    assert result.estimated_bytes == size
    if letter == "D":
        assert result.error_code == "ACCESS_DENIED"
        client.query.assert_not_called()
    else:
        client.query.assert_called_once()
        sql = client.query.call_args.args[0]
        assert SOURCE in sql and "--" not in sql
        assert client.query.call_args.kwargs["job_config"].dry_run is True
        client.query.return_value.result.assert_not_called()
    if letter == "C":
        assert result.error_code == "COST_LIMIT"
    assert audit.call_args.args[0]["status"] == status


@pytest.mark.parametrize(
    ("size", "status"),
    [
        (0, "ready"),
        (APPROVAL - 1, "ready"),
        (APPROVAL, "awaiting_approval"),
        (LIMIT, "awaiting_approval"),
        (LIMIT + 1, "blocked"),
    ],
)
def test_preview_boundaries(size, status):
    client = Mock()
    client.query.return_value.total_bytes_processed = size
    assert Warehouse(client, Mock()).preview(ORDERS, "q", "u").status == status
    assert client.query.call_count == 1


@pytest.mark.parametrize(
    "sql",
    [
        f"SELECT e.session_id FROM `{SOURCE}.events` e",
        f"SELECT city FROM `{SOURCE}.events`",
        f"SELECT MIN(city) FROM `{SOURCE}.events`",
        f"SELECT COUNT(*) FROM `{SOURCE}.events` GROUP BY session_id",
        f"SELECT COUNT(*) FROM `{SOURCE}.products` WHERE cost > 0",
        f"SELECT COUNT(*) FROM `{SOURCE}.products` ORDER BY cost",
        f"WITH x AS (SELECT cost FROM `{SOURCE}.products`) SELECT COUNT(*) FROM x",
        f"SELECT COUNT(*) FROM `{SOURCE}.orders` o JOIN `{SOURCE}.products` p ON o.order_id=p.cost",
    ],
)
def test_denied_before_dry_run(sql):
    client, audit = Mock(), Mock()
    outcome = Warehouse(client, audit).preview(sql, "q", "u")
    assert outcome.error_code == "ACCESS_DENIED"
    client.query.assert_not_called()
    # #45: nhật ký vẫn ghi SQL bị chặn nhưng đã che literal và tên lạ (safety_and_hitl.md mục 4).
    logged = audit.call_args.args[0]["sql"]
    assert logged and "'" not in logged and '"' not in logged


def test_cte_and_audit_redaction():
    sql = (
        f"WITH x AS (SELECT order_id FROM `{SOURCE}.orders` "
        "WHERE status = 'sensitive text') SELECT COUNT(order_id) FROM x"
    )
    client, audit = Mock(), Mock()
    client.query.return_value.total_bytes_processed = 12
    outcome = Warehouse(client, audit).preview(sql, "q", "u")
    assert outcome.status == "ready"
    assert "sensitive text" in outcome.sql
    assert "sensitive text" not in str(audit.call_args_list)


@pytest.mark.parametrize("size", [None, -1])
def test_missing_estimate_fails_closed(size):
    client, audit = Mock(), Mock()
    client.query.return_value.total_bytes_processed = size
    with pytest.raises(RuntimeError):
        Warehouse(client, audit).preview(ORDERS, "q", "u")
    assert client.query.call_count == 1
    assert audit.call_args.args[0]["status"] == "failed"


@pytest.mark.parametrize(
    "sql",
    [
        f"SELECT COUNT(*) FROM `{SOURCE}.products` JOIN `{SOURCE}.order_items` USING (cost)",
        f"SELECT COUNT(*) FROM `{SOURCE}.products` NATURAL JOIN `{SOURCE}.orders`",
        f"SELECT 'private text' FROM `{SOURCE}.orders`",
        f"SELECT status FROM `{SOURCE}.orders` o JOIN `{SOURCE}.order_items` i ON o.order_id=i.order_id",
        f"WITH x AS (SELECT category FROM `{SOURCE}.products`) SELECT cost FROM x",
    ],
)
def test_unreviewed_or_ambiguous_expressions_are_blocked(sql):
    client = Mock()
    assert (
        Warehouse(client, Mock()).preview(sql, "q", "u").error_code == "ACCESS_DENIED"
    )
    client.query.assert_not_called()


def test_service_error_audited_without_query_execution():
    client, audit = Mock(), Mock()
    client.query.side_effect = TimeoutError()
    with pytest.raises(TimeoutError):
        Warehouse(client, audit).run(ORDERS, "q", "u", approved=True)
    assert client.query.call_count == 1
    assert audit.call_args.args[0]["error_code"] == "INTERNAL_ERROR"


def test_invalid_thresholds_rejected():
    with pytest.raises(ValueError):
        Warehouse(Mock(), Mock(), approval_bytes=11, limit_bytes=10)


def test_ambiguous_range_variable_is_denied():
    client = Mock()
    sql = f"SELECT status FROM `{SOURCE}.orders` AS STATUS"
    assert (
        Warehouse(client, Mock()).preview(sql, "q", "u").error_code == "ACCESS_DENIED"
    )
    client.query.assert_not_called()


def test_invalid_syntax_distinguished_from_access_policy():
    client, audit = Mock(), Mock()
    preview = Warehouse(client, audit).preview("SELECT (", "q", "u")
    assert preview.error_code == "INVALID_REQUEST"
    assert audit.call_args.args[0]["error_code"] == "INVALID_REQUEST"
    client.query.assert_not_called()


def test_configured_limits_apply_to_preview_and_execution():
    client = Mock()
    client.query.return_value.total_bytes_processed = 25
    client.query.return_value.result.return_value = []
    warehouse = Warehouse(client, Mock(), approval_bytes=10, limit_bytes=25)
    assert warehouse.preview(ORDERS, "q", "u").status == "awaiting_approval"
    warehouse.run(ORDERS, "q", "u", approved=True)
    assert client.query.call_args.kwargs["job_config"].maximum_bytes_billed == 25


def test_funnel_and_conversion_rate_expressions_allowed_and_redacted():
    sql = (
        f"SELECT traffic_source, COUNT(DISTINCT session_id) AS total_sessions, "
        "ROUND(SAFE_DIVIDE(COUNT(DISTINCT IF(event_type = 'purchase', session_id, NULL)), "
        "COUNT(DISTINCT session_id)) * 100, 1) AS conversion_rate_pct "
        f"FROM `{SOURCE}.events` GROUP BY traffic_source "
        "HAVING COUNT(DISTINCT session_id) > 10 ORDER BY conversion_rate_pct DESC"
    )
    client, audit = Mock(), Mock()
    client.query.return_value.total_bytes_processed = 120_000_000
    outcome = Warehouse(client, audit).preview(sql, "q", "u")
    assert outcome.status == "awaiting_approval"
    assert "purchase" not in str(audit.call_args_list)


def test_return_rate_countif_allowed():
    sql = (
        f"SELECT p.category, ROUND(SAFE_DIVIDE(COUNTIF(oi.status = 'Returned'), "
        f"COUNTIF(oi.status != 'Cancelled')) * 100, 1) AS return_rate "
        f"FROM `{SOURCE}.order_items` oi "
        f"JOIN `{SOURCE}.products` p ON oi.product_id = p.id "
        "WHERE oi.created_ym BETWEEN 202501 AND 202512 GROUP BY p.category"
    )
    client = Mock()
    client.query.return_value.total_bytes_processed = 500_000
    assert Warehouse(client, Mock()).preview(sql, "q", "u").status == "ready"


@pytest.mark.parametrize(
    "sql",
    [
        f"SELECT IF(COUNT(*) > 0, 'secret', 'x') FROM `{SOURCE}.orders`",
        f"SELECT CASE WHEN COUNT(*) > 0 THEN 'secret' ELSE 'x' END FROM `{SOURCE}.orders`",
        f"SELECT 1 FROM `{SOURCE}.orders`",
    ],
)
def test_string_or_bare_literals_in_projections_still_denied(sql):
    client = Mock()
    assert (
        Warehouse(client, Mock()).preview(sql, "q", "u").error_code == "ACCESS_DENIED"
    )
    client.query.assert_not_called()
