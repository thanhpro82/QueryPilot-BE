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


USERS = f"`{SOURCE}.users`"
JOIN_USERS = f"FROM {ITEMS} oi JOIN {USERS} u ON oi.user_id = u.id"


@pytest.mark.parametrize(
    "sql",
    [
        # Nhãn nhóm tuổi theo điều kiện trên cột (bộ 100 câu D02, D07).
        ("SELECT CASE WHEN u.age BETWEEN 18 AND 24 THEN '18-24' "
        "WHEN u.age BETWEEN 25 AND 34 THEN '25-34' ELSE '35+' END AS age_group, "
        f"SUM(oi.sale_price) AS revenue {JOIN_USERS} GROUP BY age_group"),
        # Nhãn quý bằng IF (B10, D05).
        ("SELECT IF(EXTRACT(QUARTER FROM oi.created_at) = 1, 'Q1', 'Khác') AS quarter, "
        f"SUM(oi.sale_price) AS revenue FROM {ITEMS} oi GROUP BY quarter"),
        # CASE <cột> WHEN <số> THEN '<nhãn>' (E12).
        ("SELECT CASE EXTRACT(DAYOFWEEK FROM DATE(oi.created_at)) WHEN 1 THEN 'Sunday' "
        "WHEN 2 THEN 'Monday' ELSE 'Khác' END AS weekday, "
        f"SUM(oi.sale_price) AS revenue FROM {ITEMS} oi GROUP BY weekday"),
        # Tham số định dạng của FORMAT_DATE trong cột kết quả (B05, F11).
        ("SELECT FORMAT_DATE('%Y-%m', DATE(oi.created_at)) AS month, "
        f"SUM(oi.sale_price) AS revenue FROM {ITEMS} oi GROUP BY month"),
        # Nhãn thay thế cho cột chữ (A04).
        ("SELECT COALESCE(u.traffic_source, 'Unknown') AS channel, "
        f"SUM(oi.sale_price) AS revenue {JOIN_USERS} GROUP BY channel"),
        # CASE ... ELSE 0 ở từng dòng trong CTE (I05).
        ("WITH base AS (SELECT CASE WHEN oi.status NOT IN ('Cancelled', 'Returned') "
        f"THEN oi.sale_price ELSE 0 END AS revenue FROM {ITEMS} oi) "
        "SELECT SUM(base.revenue) AS revenue FROM base"),
        # Mốc tháng hiện tại tính từ CURRENT_DATE (E04).
        ("SELECT CAST(FORMAT_DATE('%Y%m', CURRENT_DATE('UTC')) AS INT64) AS month_ym, "
        f"SUM(oi.sale_price) AS revenue FROM {ITEMS} oi WHERE {THIS_MONTH}"),
        # LAG so với kỳ trước (E09).
        ("WITH m AS (SELECT oi.created_ym AS ym, SUM(oi.sale_price) AS revenue "
        f"FROM {ITEMS} oi GROUP BY ym) "
        "SELECT m.ym, m.revenue, LAG(m.revenue, 1) OVER (ORDER BY m.ym) AS prev_revenue FROM m"),
        # QUALIFY lấy top N theo alias (I06).
        ("SELECT u.country, SUM(oi.sale_price) AS revenue "
        f"{JOIN_USERS} GROUP BY u.country "
        "QUALIFY ROW_NUMBER() OVER (ORDER BY revenue DESC) <= 5"),
        # Gom theo tuần (E07).
        ("SELECT DATE_TRUNC(DATE(oi.created_at), WEEK(MONDAY)) AS week, "
        f"SUM(oi.sale_price) AS revenue FROM {ITEMS} oi GROUP BY week"),
    ],
)
def test_labels_and_analytic_functions_are_allowed(sql: str):
    assert checked_tree(sql) is not None


@pytest.mark.parametrize(
    "sql",
    [
        f"SELECT 219310 AS revenue FROM {ITEMS} oi",
        f"SELECT 'Search' AS channel, SUM(oi.sale_price) AS revenue FROM {ITEMS} oi",
        f"SELECT IF(oi.status = 'Complete', 999999, 0) AS fake FROM {ITEMS} oi",
        f"SELECT CASE WHEN oi.status = 'Complete' THEN 5000 ELSE 0 END AS fake FROM {ITEMS} oi",
        f"SELECT CASE oi.status WHEN 'Complete' THEN 777 END AS fake FROM {ITEMS} oi",
        f"SELECT CURRENT_DATE() AS d, 219310 AS revenue FROM {ITEMS} oi",
        f"SELECT DATE_ADD(DATE '2025-01-01', INTERVAL 219310 DAY) AS d FROM {ITEMS} oi",
        # Nhãn vẫn không mở được cột cấm.
        ("SELECT CASE WHEN u.email LIKE '%a' THEN 'A' ELSE 'B' END AS g, COUNT(*) AS n "
        f"FROM {USERS} u GROUP BY g"),
        ("SELECT COALESCE(u.email, 'Unknown') AS e, COUNT(*) AS n "
        f"FROM {USERS} u GROUP BY e"),
    ],
)
def test_fabricated_outputs_stay_denied(sql: str):
    with pytest.raises(PolicyDenied):
        checked_tree(sql)


@pytest.mark.parametrize(
    "sql",
    [
        f"SELECT oi.order_id, COUNT(1) AS items FROM {ITEMS} oi GROUP BY oi.order_id",
        (
            f"WITH r AS (SELECT oi.product_id, COUNT(oi.id) AS cnt FROM {ITEMS} oi "
            "GROUP BY oi.product_id) "
            f"SELECT p.category, COALESCE(r.cnt, 0) AS cnt FROM `{SOURCE}.products` p "
            "LEFT JOIN r ON p.id = r.product_id"
        ),
        (
            "SELECT CONCAT('W', CAST(EXTRACT(WEEK FROM DATE(oi.created_at)) AS STRING)) AS week, "
            f"SUM(oi.sale_price) AS revenue FROM {ITEMS} oi GROUP BY week"
        ),
    ],
)
def test_count_one_coalesce_zero_and_concat_are_allowed(sql: str):
    assert checked_tree(sql) is not None


@pytest.mark.parametrize(
    "sql",
    [
        f"SELECT CONCAT(u.email, '') AS e, COUNT(*) AS n FROM {USERS} u GROUP BY e",
        (
            f"WITH r AS (SELECT oi.product_id, COUNT(oi.id) AS cnt FROM {ITEMS} oi "
            "GROUP BY oi.product_id) "
            f"SELECT p.category, COALESCE(r.cnt, 1000) AS cnt FROM `{SOURCE}.products` p "
            "LEFT JOIN r ON p.id = r.product_id"
        ),
    ],
)
def test_concat_and_coalesce_cannot_fabricate(sql: str):
    with pytest.raises(PolicyDenied):
        checked_tree(sql)


def test_date_literal_inside_comparison_label_is_allowed():
    # Bộ 100 câu E08: so sánh 2 quý bằng CASE trên ngày đầu quý.
    sql = (
        "SELECT CASE WHEN DATE_TRUNC(DATE(oi.created_at), QUARTER) = CAST('2025-07-01' AS DATE) "
        "THEN 'Q3 2025' ELSE 'Q3 2024' END AS period, SUM(oi.sale_price) AS revenue "
        f"FROM {ITEMS} oi WHERE oi.created_ym BETWEEN 202407 AND 202509 GROUP BY period"
    )
    assert checked_tree(sql) is not None


def test_casted_constant_output_stays_denied():
    with pytest.raises(PolicyDenied):
        checked_tree(f"SELECT CAST('219310' AS INT64) AS revenue FROM {ITEMS} oi")


@pytest.mark.parametrize(
    "where",
    [
        # #36 BUG-02 "Doanh thu quý này": các cách tính quý hiện tại hay gặp.
        "DATE(oi.created_at) >= DATE_TRUNC(CURRENT_DATE('UTC'), QUARTER)",
        ("EXTRACT(QUARTER FROM oi.created_at) = EXTRACT(QUARTER FROM CURRENT_DATE('UTC')) "
        "AND EXTRACT(YEAR FROM oi.created_at) = EXTRACT(YEAR FROM CURRENT_DATE('UTC'))"),
        "DIV(MOD(oi.created_ym, 100) - 1, 3) = DIV(EXTRACT(MONTH FROM CURRENT_DATE('UTC')) - 1, 3)",
        "CAST(CEIL(MOD(oi.created_ym, 100) / 3) AS INT64) = EXTRACT(QUARTER FROM CURRENT_DATE('UTC'))",
        "oi.created_at >= TIMESTAMP_TRUNC(CURRENT_TIMESTAMP(), QUARTER)",
    ],
)
def test_this_quarter_filters_are_allowed(where: str):
    assert checked_tree(f"SELECT SUM(oi.sale_price) AS revenue FROM {ITEMS} oi WHERE {where}")


@pytest.mark.parametrize(
    "sql",
    [
        # Bộ 100 câu trên GLM-5.3-Flash: B10, D05, E11 (năm, quý từ created_ym) và C08 (phần trăm).
        f"SELECT DIV(oi.created_ym, 100) AS nam, SUM(oi.sale_price) AS revenue FROM {ITEMS} oi GROUP BY nam",
        (
            "SELECT DIV(MOD(oi.created_ym, 100) - 1, 3) + 1 AS quy, SUM(oi.sale_price) AS revenue "
            f"FROM {ITEMS} oi GROUP BY quy"
        ),
        (
            "SELECT CAST(FLOOR((MOD(oi.created_ym, 100) - 1) / 3) + 1 AS INT64) AS quy, "
            f"SUM(oi.sale_price) AS revenue FROM {ITEMS} oi GROUP BY quy"
        ),
        (
            "SELECT ROUND(SAFE_DIVIDE(COUNTIF(oi.status = 'Cancelled'), COUNT(*)) * 100, 2) AS pct "
            f"FROM {ITEMS} oi"
        ),
    ],
)
def test_arithmetic_on_real_columns_is_allowed(sql: str):
    assert checked_tree(sql) is not None


@pytest.mark.parametrize(
    "sql",
    [
        f"SELECT oi.sale_price * 0 + 219310 AS revenue FROM {ITEMS} oi",
        f"SELECT SUM(oi.sale_price) / 0.001 AS revenue FROM {ITEMS} oi",
        f"SELECT SUM(oi.sale_price) * 1000 AS revenue FROM {ITEMS} oi",
        f"SELECT SUM(oi.sale_price) + 500 AS revenue FROM {ITEMS} oi",
        f"SELECT 100 / SUM(oi.sale_price) AS r FROM {ITEMS} oi",
    ],
)
def test_arithmetic_cannot_fabricate_numbers(sql: str):
    with pytest.raises(PolicyDenied):
        checked_tree(sql)


def test_event_geography_filter_in_where_is_allowed():
    # H06: lọc bang trong WHERE, kết quả vẫn gom nhóm.
    sql = (
        f"SELECT e.state, COUNT(DISTINCT e.session_id) AS sessions FROM `{SOURCE}.events` e "
        "WHERE e.created_ym = 202612 AND e.state IS NOT NULL GROUP BY e.state"
    )
    assert checked_tree(sql) is not None


def test_event_geography_still_needs_grouping_in_output():
    with pytest.raises(PolicyDenied):
        checked_tree(f"SELECT e.city FROM `{SOURCE}.events` e WHERE e.created_ym = 202612")


def test_case_inside_aggregate_only_counts_zero_or_one():
    ok = (
        "SELECT SUM(CASE WHEN oi.status = 'Complete' THEN 1 ELSE 0 END) AS n, "
        "SUM(CASE WHEN oi.status = 'Complete' THEN oi.sale_price ELSE 0 END) AS r "
        f"FROM {ITEMS} oi"
    )
    assert checked_tree(ok) is not None
    with pytest.raises(PolicyDenied):
        checked_tree(
            "SELECT SUM(CASE WHEN oi.status = 'Complete' THEN oi.sale_price ELSE 1000 END) AS r "
            f"FROM {ITEMS} oi"
        )


@pytest.mark.parametrize(
    "sql",
    [
        # F08 (luna): đổi giờ sang ngày bằng / 24.0.
        (
            "SELECT AVG(TIMESTAMP_DIFF(oi.shipped_at, oi.created_at, HOUR)) / 24.0 AS days "
            f"FROM {ITEMS} oi"
        ),
        # F10 (GLM): ngưỡng 3 ngày viết bằng phép tính hằng trong điều kiện.
        (
            "SELECT COUNT(DISTINCT CASE WHEN TIMESTAMP_DIFF(o.delivered_at, o.created_at, SECOND) "
            "<= 3 * 24 * 60 * 60 THEN o.order_id END) AS n "
            f"FROM `{SOURCE}.orders` o"
        ),
    ],
)
def test_unit_conversions_are_allowed(sql: str):
    assert checked_tree(sql) is not None


@pytest.mark.parametrize(
    "sql",
    [
        # B10 (luna): số quý 1-4 theo khoảng created_ym.
        (
            "SELECT CASE WHEN oi.created_ym BETWEEN 202501 AND 202503 THEN 1 "
            "WHEN oi.created_ym BETWEEN 202504 AND 202506 THEN 2 ELSE 3 END AS quy, "
            f"SUM(oi.sale_price) AS revenue FROM {ITEMS} oi GROUP BY quy"
        ),
        # H03 (luna): thứ tự bước phễu.
        (
            "SELECT e.event_type, CASE e.event_type WHEN 'home' THEN 1 WHEN 'cart' THEN 2 END AS stage, "
            f"COUNT(DISTINCT e.session_id) AS sessions FROM `{SOURCE}.events` e "
            "GROUP BY e.event_type, stage"
        ),
        # D02 (luna): alias dùng trong CASE của ORDER BY.
        (
            "SELECT CASE WHEN u.age < 25 THEN '18-24' ELSE '25+' END AS age_group, "
            f"SUM(oi.sale_price) AS revenue {JOIN_USERS} GROUP BY age_group "
            "ORDER BY CASE age_group WHEN '18-24' THEN 1 ELSE 2 END"
        ),
        # H03 (luna): FIRST_VALUE.
        (
            "WITH m AS (SELECT oi.created_ym AS ym, SUM(oi.sale_price) AS revenue "
            f"FROM {ITEMS} oi GROUP BY ym) "
            "SELECT m.ym, FIRST_VALUE(m.revenue) OVER (ORDER BY m.ym) AS first_revenue FROM m"
        ),
    ],
)
def test_luna_sql_shapes_are_allowed(sql: str):
    assert checked_tree(sql) is not None


def test_large_number_label_stays_denied():
    with pytest.raises(PolicyDenied):
        checked_tree(
            "SELECT CASE WHEN oi.created_ym BETWEEN 202501 AND 202503 THEN 219310 END AS r "
            f"FROM {ITEMS} oi"
        )


def test_event_geography_can_order_grouped_metrics():
    # H06 (luna): ORDER BY cột địa lý đã GROUP BY.
    sql = (
        "SELECT e.state, COUNT(DISTINCT e.session_id) AS sessions "
        f"FROM `{SOURCE}.events` e GROUP BY e.state ORDER BY e.state"
    )
    assert checked_tree(sql) is not None
    with pytest.raises(PolicyDenied):  # chưa gom nhóm thì vẫn chặn
        checked_tree(f"SELECT e.state FROM `{SOURCE}.events` e ORDER BY e.state")


def test_percentage_of_count_star_is_allowed_but_not_scaled():
    share = "SAFE_DIVIDE(COUNT(*), SUM(COUNT(*)) OVER ())"
    base = f"FROM `{SOURCE}.inventory_items` ii GROUP BY ii.product_category"
    assert checked_tree(f"SELECT ii.product_category, {share} * 100 AS pct {base}") is not None
    with pytest.raises(PolicyDenied):
        checked_tree(f"SELECT ii.product_category, COUNT(*) * 1000 AS n {base}")


@pytest.mark.parametrize("name", ["city", "state", "uri"])
@pytest.mark.parametrize("key", ["e.{name}", "nhom", "2"])
def test_event_group_key(name, key):
    assert checked_tree(
        f"SELECT COUNT(DISTINCT e.session_id) AS n, e.{name} AS nhom "
        f"FROM `{SOURCE}.events` e GROUP BY {key.format(name=name)} ORDER BY nhom"
    )


@pytest.mark.parametrize(("projection", "key"), [
    ("e.city AS loc", "loc"),
    ("e.city AS loc, e.state AS other, COUNT(*) AS n", "other"),
    ("e.city AS loc, e.state AS loc, COUNT(*) AS n", "loc"),
    ("e.city AS loc, COUNT(*) AS n", "2"),
    ("e.city AS loc, COUNT(*) AS n", "0"),
    ("e.city AS loc, COUNT(*) AS n", "3"),
    ("e.city AS loc, COUNT(*) AS n", "'1'"),
    ("LOWER(e.city) AS loc, COUNT(*) AS n", "loc"),
    ("e.session_id AS loc, COUNT(*) AS n", "1"),
])
def test_event_group_rejects_unsafe_keys(projection, key):
    with pytest.raises(PolicyDenied):
        checked_tree(f"SELECT {projection} FROM `{SOURCE}.events` e GROUP BY {key}")
