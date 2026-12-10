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
        # tháng này theo khoảng đầu/cuối tháng (lỗi E2E 10/12)
        _revenue(
            "oi.created_ym BETWEEN CAST(FORMAT_DATE('%Y%m', "
            "DATE_TRUNC(CURRENT_DATE('UTC'), MONTH)) AS INT64) "
            "AND CAST(FORMAT_DATE('%Y%m', LAST_DAY(CURRENT_DATE('UTC'), MONTH)) AS INT64)"
        ),
        # 30 ngày qua / đầu tháng theo timestamp
        _revenue("oi.created_at >= TIMESTAMP_SUB(CURRENT_TIMESTAMP(), INTERVAL 30 DAY)"),
        _revenue("oi.created_at >= TIMESTAMP_TRUNC(CURRENT_TIMESTAMP(), MONTH)"),
        _revenue("DATE(oi.created_at) >= PARSE_DATE('%Y%m%d', '20250701')"),
        _revenue("DATE(oi.created_at) >= DATE(2025, 7, 1)"),
        # quý này dựng bằng FORMAT; 30 ngày qua dựng bằng DATETIME
        _revenue(
            "oi.created_ym BETWEEN CAST(FORMAT('%d%02d', "
            "EXTRACT(YEAR FROM CURRENT_DATE('UTC')), "
            "EXTRACT(QUARTER FROM CURRENT_DATE('UTC')) * 3 - 2) AS INT64) "
            "AND CAST(FORMAT('%d%02d', EXTRACT(YEAR FROM CURRENT_DATE('UTC')), "
            "EXTRACT(QUARTER FROM CURRENT_DATE('UTC')) * 3) AS INT64)"
        ),
        _revenue(
            "oi.created_at >= TIMESTAMP_SUB(TIMESTAMP(DATETIME(CAST('2026-12-09' AS DATE), "
            "TIME '00:00:00'), 'UTC'), INTERVAL 30 DAY)"
        ),
    ],
)
def test_relative_date_sql_is_allowed(sql: str):
    assert checked_tree(sql) is not None


THIS_MONTH = "oi.created_ym = CAST(FORMAT_DATE('%Y%m', CURRENT_DATE('UTC')) AS INT64)"


def test_coalesce_zero_fallback_on_aggregate_is_allowed():
    # Lỗi E2E 10/12: model thêm COALESCE(..., 0) cho tháng chưa có dữ liệu.
    sql = (
        "SELECT ROUND(COALESCE(SUM(CASE WHEN oi.status NOT IN ('Cancelled', 'Returned') "
        f"THEN oi.sale_price ELSE 0 END), 0), 2) AS net_revenue FROM {ITEMS} oi "
        f"WHERE {THIS_MONTH}"
    )
    assert checked_tree(sql) is not None


@pytest.mark.parametrize(
    "projection",
    [
        "COALESCE(SUM(oi.sale_price), 1000) AS revenue",  # số tự đặt khác 0
        "COALESCE(NULL, 0) AS revenue",  # không có số liệu thật
        "COALESCE(0, SUM(oi.sale_price)) AS revenue",  # 0 đứng đầu
    ],
)
def test_coalesce_fabricated_values_are_denied(projection: str):
    with pytest.raises(PolicyDenied):
        checked_tree(f"SELECT {projection} FROM {ITEMS} oi")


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
        f"SELECT COUNT(*) AS n FROM `{SOURCE}.users` u WHERE COALESCE(u.email, '') = 'a'",
        f"SELECT COUNT(*) AS n FROM `{SOURCE}.users` u WHERE FORMAT('%s', u.email) = 'a'",
        # the payload key is not a column
        _revenue("oi.created_at >= TIMESTAMP(current_date_utc)"),
        # event timestamps truncated per day still need aggregation
        (
            f"SELECT TIMESTAMP_TRUNC(e.created_at, DAY) AS d, COUNT(e.id) AS n "
            f"FROM `{SOURCE}.events` e GROUP BY d"
        ),
        # SAFE_CAST is not allowlisted
        _revenue("SAFE_CAST(oi.status AS INT64) = 1"),
    ],
)
def test_unsafe_casts_are_denied(sql: str):
    with pytest.raises(PolicyDenied):
        checked_tree(sql)
