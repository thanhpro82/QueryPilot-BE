from decimal import Decimal
from unittest.mock import Mock

import pytest
from fastapi.testclient import TestClient

from querypilot.main import app
from querypilot.warehouse import Warehouse, validate

SQL = "SELECT COUNT(*) AS n FROM `querypilot-data01.thelook_ecommerce_dw.orders`"


def test_health_and_missing_token():
    client = TestClient(app)
    assert client.get("/api/v1/healthz").json() == {"status": "ok"}
    assert client.get("/api/v1/auth/me").status_code == 401


@pytest.mark.parametrize(
    "statement",
    [
        "DELETE FROM orders",
        SQL + "; SELECT 1",
        SQL.replace(
            "querypilot-data01.thelook_ecommerce_dw",
            "bigquery-public-data.thelook_ecommerce",
        ),
        SQL.replace("orders", "secret_table"),
        "SELECT email FROM `querypilot-data01.thelook_ecommerce_dw.users`",
        "SELECT first_name FROM `querypilot-data01.thelook_ecommerce_dw.users`",
        "SELECT cost FROM `querypilot-data01.thelook_ecommerce_dw.inventory_items`",
        "SELECT ip_address FROM `querypilot-data01.thelook_ecommerce_dw.events`",
        SQL.replace("COUNT(*)", "email"),
        SQL.replace("COUNT(*)", "*"),
        SQL.replace("COUNT(*)", "cost"),
        SQL + " WHERE email IS NOT NULL",
    ],
)
def test_validator(statement):
    with pytest.raises(ValueError):
        validate(statement)


@pytest.mark.parametrize(
    ("size", "approved", "status"),
    [
        (0, False, "completed"),
        (52428799, False, "completed"),
        (52428800, False, "awaiting_approval"),
        (209715200, True, "completed"),
        (209715201, True, "blocked"),
    ],
)
def test_cost_and_audit(size, approved, status):
    client = Mock()
    estimate = Mock(total_bytes_processed=size)
    execution = Mock(total_bytes_processed=size)
    execution.result.return_value = [{"n": 3}]
    client.query.side_effect = [estimate, execution]
    audit = Mock()
    result = Warehouse(client, audit).run(SQL, "q1", "u1", approved)
    assert result["status"] == status
    assert client.query.call_args_list[0].kwargs["job_config"].dry_run
    assert audit.call_args.args[0]["status"] == status
    if status == "completed":
        assert (
            client.query.call_args.kwargs["job_config"].maximum_bytes_billed
            == 209715200
        )
        assert result["rows"] == [{"n": 3}]
    else:
        assert client.query.call_count == 1


def test_execution_limits_and_serializes_results():
    client = Mock()
    job = Mock(total_bytes_processed=4096)
    job.result.return_value = [{"n": 2**53, "amount": Decimal("3.15")}] * 1001
    client.query.side_effect = [Mock(total_bytes_processed=4096), job]

    result = Warehouse(client, Mock()).run(SQL, "q1", "u1", job_id="qp_q1_v1")

    assert len(result["rows"]) == 1000
    assert result["rows"][0] == {"n": "9007199254740992", "amount": "3.15"}
    assert result["truncated"] is True
    assert client.query.call_args.kwargs["job_id"] == "qp_q1_v1"
    assert client.query.call_args.kwargs["job_retry"] is None
    assert job.result.call_args.kwargs["max_results"] == 1001


def test_result_cell_serializes_complex_bigquery_types():
    from querypilot.warehouse import result_cell

    assert result_cell(["a", "b"]) == '["a", "b"]'
    assert result_cell({"k": 1}) == '{"k": 1}'
    assert result_cell(True) is True


def test_denied_sql_is_logged_redacted():
    # #45: lượt bị luật chặn trước dry-run vẫn ghi SQL (đã che) vào nhật ký.
    audit = Mock()
    sql = (
        "SELECT u.email FROM `querypilot-data01.thelook_ecommerce_dw.users` u "
        "WHERE u.email = 'an@cty.vn'"
    )
    verdict = Warehouse(Mock(), audit).preview(sql, "q1", "u1")
    assert verdict.error_code == "ACCESS_DENIED"
    blocked = audit.call_args_list[-1].args[0]
    assert blocked["status"] == "blocked"
    assert "an@cty.vn" not in blocked["sql"] and "email" not in blocked["sql"]
    assert "users" in blocked["sql"]

    audit.reset_mock()
    Warehouse(Mock(), audit).preview("DELETE FROM orders WHERE id = 5", "q2", "u1")
    assert audit.call_args_list[-1].args[0]["sql"].startswith("DELETE FROM")

    audit.reset_mock()
    Warehouse(Mock(), audit).preview("SELEC nonsense (", "q3", "u1")
    assert audit.call_args_list[-1].args[0].get("sql") is None
