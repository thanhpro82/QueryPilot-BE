from querypilot.result_presentation import build_chart_spec, fallback_insight


def test_chart_spec_demo_case_a_prefers_revenue_bar():
    columns = ["category", "total_orders", "net_revenue_usd"]
    rows = [
        {"category": "Outerwear & Coats", "total_orders": 210, "net_revenue_usd": "31245.50"},
        {"category": "Jeans", "total_orders": 260, "net_revenue_usd": "24890.00"},
    ]
    spec = build_chart_spec(
        columns,
        rows,
        question="Doanh thu quý 3/2025 theo danh mục sản phẩm?",
        sql="SELECT category, total_orders, net_revenue_usd FROM t ORDER BY net_revenue_usd DESC",
    )
    assert spec == {"type": "bar", "x": "category", "y": "net_revenue_usd"}


def test_chart_spec_time_series_uses_line():
    columns = ["created_ym", "net_revenue_usd"]
    rows = [
        {"created_ym": 202507, "net_revenue_usd": 12000.5},
        {"created_ym": 202508, "net_revenue_usd": 15400.25},
        {"created_ym": 202509, "net_revenue_usd": 14800.0},
    ]
    spec = build_chart_spec(columns, rows, question="Doanh thu theo tháng quý 3/2025")
    assert spec == {"type": "line", "x": "created_ym", "y": "net_revenue_usd"}


def test_chart_spec_demo_case_b_prefers_rate_for_funnel():
    columns = ["traffic_source", "total_sessions", "conversion_rate_pct"]
    rows = [
        {"traffic_source": "Email", "total_sessions": 12000, "conversion_rate_pct": 8.4},
        {"traffic_source": "Organic", "total_sessions": 9500, "conversion_rate_pct": 6.1},
    ]
    spec = build_chart_spec(
        columns,
        rows,
        question="Phễu chuyển đổi web theo nguồn truy cập từ trước đến nay",
    )
    assert spec == {
        "type": "bar",
        "x": "traffic_source",
        "y": "conversion_rate_pct",
    }


def test_chart_spec_skips_all_zero_metric_columns():
    columns = ["traffic_source", "search_sessions", "product_sessions", "purchase_sessions"]
    rows = [
        {"traffic_source": "Email", "search_sessions": 0, "product_sessions": 307120, "purchase_sessions": 81737},
        {"traffic_source": "Adwords", "search_sessions": 0, "product_sessions": 203828, "purchase_sessions": 54146},
    ]
    spec = build_chart_spec(
        columns,
        rows,
        question="Phễu chuyển đổi web theo nguồn truy cập từ trước đến nay",
    )
    assert spec == {
        "type": "bar",
        "x": "traffic_source",
        "y": "product_sessions",
    }


def test_chart_spec_returns_none_for_single_or_non_chartable_rows():
    assert build_chart_spec(["n"], [{"n": 10}, {"n": 20}]) is None
    assert build_chart_spec(["category", "rev"], [{"category": "Jeans", "rev": 100}]) is None
    assert build_chart_spec(["a", "b"], [{"a": "x", "b": "y"}, {"a": "z", "b": "w"}]) is None
    assert build_chart_spec(["category", "rev"], []) is None


def test_fallback_insight_variants():
    assert fallback_insight(["n"], []) == "Không có dữ liệu phù hợp."
    assert "1.000 dòng" in fallback_insight(["n"], [{"n": 1}], truncated=True)
    single = fallback_insight(["total_orders"], [{"total_orders": 2263}])
    assert "2.263" in single
    multi = fallback_insight(
        ["category", "net_revenue_usd"],
        [
            {"category": "Jeans", "net_revenue_usd": 1200.5},
            {"category": "Outerwear", "net_revenue_usd": 3400.75},
        ],
        chart_spec={"type": "bar", "x": "category", "y": "net_revenue_usd"},
    )
    assert "Outerwear" in multi and "3.400,75" in multi


def test_constant_year_column_is_not_used_as_x_axis():
    # BUG-04 (#36 E2E-12): year lặp 2025 cho cả 12 dòng, trục X phải là month.
    columns = ["year", "month", "net_revenue"]
    rows = [{"year": 2025, "month": m, "net_revenue": 1000.0 + m} for m in range(1, 13)]
    spec = build_chart_spec(columns, rows, question="Doanh thu theo tháng năm 2025")
    assert spec == {"type": "line", "x": "month", "y": "net_revenue"}


def test_time_columns_are_never_the_metric():
    columns = ["category", "year", "orders"]
    rows = [
        {"category": "Jeans", "year": 2025, "orders": 10},
        {"category": "Tops", "year": 2025, "orders": 30},
    ]
    spec = build_chart_spec(columns, rows, question="Số đơn theo danh mục năm 2025")
    assert spec == {"type": "bar", "x": "category", "y": "orders"}


def test_name_columns_are_not_time_columns():
    # "product_name" chứa "nam" nhưng không phải cột năm.
    columns = ["product_name", "revenue"]
    rows = [
        {"product_name": "A", "revenue": 10.0},
        {"product_name": "B", "revenue": 20.0},
    ]
    spec = build_chart_spec(columns, rows, question="Doanh thu theo sản phẩm")
    assert spec == {"type": "bar", "x": "product_name", "y": "revenue"}


def test_no_chart_when_every_time_column_repeats():
    columns = ["year", "month", "category", "revenue"]
    rows = [
        {"year": 2025, "month": 7, "category": c, "revenue": float(i)}
        for i, c in enumerate(["Jeans", "Tops", "Jeans", "Tops"])
    ]
    assert build_chart_spec(columns, rows) is None
