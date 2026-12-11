"""Lời báo chặn nêu rõ lý do (US-15 AC2, US-16 AC1, US-17 AC1; góp ý demo 10/12)."""

from unittest.mock import Mock

import pytest

from querypilot import block_reasons as br
from querypilot.query_plan import denied_kind
from querypilot.sql_policy import PUBLIC_COLUMNS, PolicyDenied, checked_tree
from querypilot.warehouse import Warehouse

SOURCE = "querypilot-data01.thelook_ecommerce_dw"
USERS = f"`{SOURCE}.users`"
ITEMS = f"`{SOURCE}.order_items`"
DC = f"`{SOURCE}.distribution_centers`"
EVENTS = f"`{SOURCE}.events`"


def denied(sql: str, columns=None) -> str:
    with pytest.raises(PolicyDenied) as info:
        checked_tree(sql, columns) if columns is not None else checked_tree(sql)
    return info.value.kind


@pytest.mark.parametrize(
    ("sql", "kind"),
    [
        (f"SELECT u.email FROM {USERS} u", br.SENSITIVE),
        (f"SELECT u.street_address, u.id FROM {USERS} u", br.SENSITIVE),
        ("DELETE FROM orders WHERE status = 'Cancelled'", br.WRITE),
        ("DROP TABLE orders", br.WRITE),
        (f"SELECT 1 AS a FROM {ITEMS} oi; SELECT 2 AS b FROM {ITEMS} oi", br.UNSUPPORTED),
        (f"SELECT e.session_id FROM {EVENTS} e", br.EVENT_DETAIL),
        (f"SELECT oi.made_up_column FROM {ITEMS} oi", br.UNSUPPORTED),
        (f"SELECT x.revenue FROM `{SOURCE}.secret_table` x", br.SENSITIVE),
    ],
)
def test_policy_denial_carries_user_facing_kind(sql: str, kind: str):
    assert denied(sql) == kind


def test_column_disabled_by_admin_is_reported_as_disabled():
    columns = {name: set(cols) for name, cols in PUBLIC_COLUMNS.items()}
    columns["distribution_centers"].discard("name")
    assert denied(f"SELECT dc.name FROM {DC} dc", columns) == br.DISABLED
    del columns["distribution_centers"]
    assert denied(f"SELECT dc.id FROM {DC} dc", columns) == br.DISABLED


def test_each_kind_has_specific_business_message():
    texts = {kind: br.message_for(kind) for kind in br.MESSAGES}
    assert len(set(texts.values())) == len(texts)  # không còn câu chung chung
    assert texts[br.WRITE].startswith("QueryPilot chỉ hỗ trợ đọc và phân tích dữ liệu.")
    assert "tổng hợp" in texts[br.SENSITIVE]  # US-16 AC1: có gợi ý thay thế
    assert "ngoài phạm vi" in texts[br.OUT_OF_SCOPE]
    assert br.message_for(None) == texts[br.UNSUPPORTED]
    for text in texts.values():
        assert "_" not in text and "SELECT" not in text  # không lộ tên cột, SQL


def test_cost_message_states_size_limit_and_suggestion():
    text = br.cost_message(245_414_620, 209_715_200)
    assert "234 MiB" in text and "200 MiB" in text
    assert "rút ngắn khoảng thời gian" in text
    assert "vượt trần" in br.cost_message(None, None)


def test_warehouse_returns_specific_messages():
    client = Mock()
    client.query.return_value.total_bytes_processed = 245_414_620
    verdict = Warehouse(client, Mock()).preview(f"SELECT COUNT(*) AS n FROM {ITEMS} oi", "q", "u")
    assert verdict.error_code == "COST_LIMIT"
    assert "234 MiB" in verdict.message

    verdict = Warehouse(Mock(), Mock()).preview(f"SELECT u.email FROM {USERS} u", "q", "u")
    assert verdict.error_code == "ACCESS_DENIED"
    assert verdict.message == br.message_for(br.SENSITIVE)
    with pytest.raises(PolicyDenied) as info:
        Warehouse(Mock(), Mock()).run(f"SELECT u.email FROM {USERS} u", "q", "u")
    assert info.value.kind == br.SENSITIVE


@pytest.mark.parametrize(
    ("reason", "question", "kind"),
    [
        ("write", "Cho tôi email khách", br.WRITE),
        ("sensitive", "Xóa đơn", br.SENSITIVE),
        (None, "Xóa các đơn bị hủy", br.WRITE),
        (None, "Cập nhật trạng thái đơn 123", br.WRITE),
        (None, "DROP TABLE orders", br.WRITE),
        (None, "Cho tôi email của 10 khách mua nhiều nhất", br.SENSITIVE),
        ("other", "Giá vốn sản phẩm", br.SENSITIVE),
    ],
)
def test_planner_denial_kind(reason, question, kind):
    assert denied_kind(reason, question) == kind
