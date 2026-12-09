import pytest

from querypilot.sql_policy import PolicyDenied, checked_tree

SOURCE = "querypilot-data01.thelook_ecommerce_dw"
ITEMS = f"`{SOURCE}.order_items`"


def _revenue(where: str) -> str:
    return f"SELECT SUM(oi.sale_price) AS revenue FROM {ITEMS} oi WHERE {where}"


@pytest.mark.parametrize(
    "sql",
    [
        # tháng này
        _revenue(
            "oi.created_ym = CAST(FORMAT_DATE('%Y%m', CURRENT_DATE('UTC')) AS INT64)"
        ),
        # tháng trước
        _revenue(
            "oi.created_ym = CAST(FORMAT_DATE('%Y%m', "
            "DATE_SUB(CURRENT_DATE(), INTERVAL 1 MONTH)) AS INT64)"
        ),
        # quý này
        _revenue(
            "DATE_TRUNC(DATE(oi.created_at), QUARTER) = DATE_TRUNC(CURRENT_DATE(), QUARTER)"
        ),
        _revenue(
            "EXTRACT(YEAR FROM oi.created_at) = EXTRACT(YEAR FROM CURRENT_DATE()) "
            "AND EXTRACT(QUARTER FROM oi.created_at) = EXTRACT(QUARTER FROM CURRENT_DATE())"
        ),
        # năm nay
        _revenue("EXTRACT(YEAR FROM oi.created_at) = EXTRACT(YEAR FROM CURRENT_DATE())"),
        _revenue("DATE(oi.created_at) >= DATE_ADD(CURRENT_DATE(), INTERVAL -7 DAY)"),
        _revenue("CAST(oi.created_at AS DATE) = CAST(oi.created_at AS DATE)"),
    ],
)
def test_relative_date_sql_is_allowed(sql: str):
    assert checked_tree(sql) is not None


@pytest.mark.parametrize(
    "sql",
    [
        # cast target outside the safe scalar types
        _revenue("CAST(oi.status AS BYTES) IS NOT NULL"),
        _revenue("CAST(oi.status AS ARRAY<STRING>) IS NOT NULL"),
        _revenue("CAST(oi.status AS JSON) IS NOT NULL"),
        # restricted columns stay denied even when wrapped in a cast
        f"SELECT COUNT(*) AS n FROM `{SOURCE}.users` u WHERE CAST(u.email AS STRING) = 'a'",
        f"SELECT MAX(CAST(u.email AS STRING)) AS e FROM `{SOURCE}.users` u",
        # SAFE_CAST is not allowlisted
        _revenue("SAFE_CAST(oi.status AS INT64) = 1"),
    ],
)
def test_unsafe_casts_are_denied(sql: str):
    with pytest.raises(PolicyDenied):
        checked_tree(sql)
