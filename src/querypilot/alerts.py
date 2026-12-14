"""Cảnh báo tồn kho thấp (M03) có bộ nhớ đệm trên máy chủ, ăn theo ngưỡng low_stock_threshold."""

import logging
import threading
import time
from collections.abc import Callable
from datetime import UTC, datetime
from typing import Annotated, Any

from fastapi import APIRouter, Depends, HTTPException, Query
from google.cloud import bigquery
from starlette.concurrency import run_in_threadpool

from .admin_store import DEFAULT_LOW_STOCK, MIB, load_runtime_policy
from .config import settings

logger = logging.getLogger(__name__)

ALERTS_CACHE_TTL = 900.0  # 15 phút
REFRESH_COOLDOWN = 30.0  # tránh bấm Làm mới liên tục làm tốn BigQuery
MAX_ALERT_BYTES = 50 * MIB

_cache_lock = threading.Lock()
_cache_entry: tuple[tuple[str, str, int], float, float, dict[str, Any]] | None = None


def clear_low_stock_cache() -> None:
    """Xóa bộ nhớ đệm cảnh báo (ví dụ khi Admin đổi ngưỡng low_stock_threshold)."""
    global _cache_entry
    with _cache_lock:
        _cache_entry = None


def _utc_now() -> str:
    return datetime.now(UTC).isoformat().replace("+00:00", "Z")


def _fetch_low_stock_from_bigquery(project: str, dataset: str, threshold: int) -> dict[str, Any]:
    cfg = settings()
    if cfg.google_application_credentials:
        client = bigquery.Client.from_service_account_json(
            cfg.google_application_credentials, project=project
        )
    else:
        client = bigquery.Client(project=project)

    inv = f"`{project}.{dataset}.inventory_items`"
    dc = f"`{project}.{dataset}.distribution_centers`"
    job_config = bigquery.QueryJobConfig(
        query_parameters=[bigquery.ScalarQueryParameter("threshold", "INT64", threshold)],
        maximum_bytes_billed=MAX_ALERT_BYTES,
    )

    summary_sql = f"""
    WITH stock AS (
      SELECT
        ii.product_id,
        ANY_VALUE(ii.product_category) AS category,
        COUNTIF(ii.sold_at IS NULL) AS stock_qty
      FROM {inv} AS ii
      GROUP BY ii.product_id
    )
    SELECT
      COUNTIF(stock_qty < @threshold) AS total_low_stock_products,
      COUNTIF(stock_qty = 0) AS out_of_stock_products
    FROM stock
    """

    categories_sql = f"""
    WITH stock AS (
      SELECT
        ii.product_id,
        ANY_VALUE(ii.product_category) AS category,
        COUNTIF(ii.sold_at IS NULL) AS stock_qty
      FROM {inv} AS ii
      GROUP BY ii.product_id
    )
    SELECT
      COALESCE(category, 'Khác') AS category,
      COUNTIF(stock_qty < @threshold) AS low_stock_count,
      COUNTIF(stock_qty = 0) AS out_of_stock_count
    FROM stock
    GROUP BY category
    HAVING low_stock_count > 0
    ORDER BY low_stock_count DESC, out_of_stock_count DESC, category ASC
    LIMIT 5
    """

    items_sql = f"""
    WITH stock AS (
      SELECT
        ii.product_id,
        ANY_VALUE(ii.product_name) AS product_name,
        ANY_VALUE(ii.product_category) AS category,
        ANY_VALUE(d.name) AS warehouse_name,
        COUNTIF(ii.sold_at IS NULL) AS stock_qty
      FROM {inv} AS ii
      LEFT JOIN {dc} AS d
        ON ii.product_distribution_center_id = d.id
      GROUP BY ii.product_id
    )
    SELECT
      product_id,
      COALESCE(product_name, 'Sản phẩm chưa rõ tên') AS product_name,
      COALESCE(category, 'Khác') AS category,
      COALESCE(warehouse_name, 'Không rõ kho') AS warehouse_name,
      stock_qty
    FROM stock
    WHERE stock_qty < @threshold
    ORDER BY stock_qty ASC, product_id ASC
    LIMIT 8
    """

    summary_rows = list(client.query(summary_sql, job_config=job_config).result(timeout=20))
    total_low = int(summary_rows[0]["total_low_stock_products"]) if summary_rows else 0
    out_of_stock = int(summary_rows[0]["out_of_stock_products"]) if summary_rows else 0

    cat_rows = list(client.query(categories_sql, job_config=job_config).result(timeout=20))
    top_categories = [
        {
            "category": str(r["category"]),
            "low_stock_count": int(r["low_stock_count"]),
            "out_of_stock_count": int(r["out_of_stock_count"]),
        }
        for r in cat_rows
    ]

    item_rows = list(client.query(items_sql, job_config=job_config).result(timeout=20))
    sample_items = [
        {
            "product_id": int(r["product_id"]),
            "product_name": str(r["product_name"]),
            "category": str(r["category"]),
            "warehouse_name": str(r["warehouse_name"]),
            "stock_qty": int(r["stock_qty"]),
        }
        for r in item_rows
    ]

    return {
        "threshold": threshold,
        "total_low_stock_products": total_low,
        "out_of_stock_products": out_of_stock,
        "top_categories": top_categories,
        "sample_items": sample_items,
        "checked_at": _utc_now(),
    }


def _current_threshold() -> int:
    try:
        return load_runtime_policy().low_stock_threshold
    except Exception:  # noqa: BLE001
        return DEFAULT_LOW_STOCK


AlertFetcher = Callable[[str, str, int], dict[str, Any]]


def alerts_router(
    current_user: Callable[..., Any],
    *,
    fetcher: AlertFetcher = _fetch_low_stock_from_bigquery,
    threshold_provider: Callable[[], int] = _current_threshold,
) -> APIRouter:
    router = APIRouter(prefix="/api/v1")

    @router.get("/alerts/low-stock")
    async def get_low_stock_alerts(
        user: Annotated[dict, Depends(current_user)],
        refresh: Annotated[bool, Query()] = False,
    ):
        global _cache_entry
        del user  # cả Analyst và Admin đều được xem cảnh báo tồn kho thấp
        cfg = settings()
        threshold = await run_in_threadpool(threshold_provider)
        key = (cfg.bigquery_project, cfg.bigquery_dataset, threshold)
        now = time.monotonic()

        with _cache_lock:
            entry = _cache_entry
        if entry is not None and entry[0] == key:
            _, created_at, expires_at, payload = entry
            if not refresh and expires_at > now:
                return dict(payload)
            if refresh and (now - created_at) < REFRESH_COOLDOWN:
                return dict(payload)

        try:
            payload = await run_in_threadpool(
                fetcher, cfg.bigquery_project, cfg.bigquery_dataset, threshold
            )
        except Exception as exc:
            logger.warning("Low-stock alerts fetch failed: %s", type(exc).__name__)
            if entry is not None and entry[0] == key:
                return dict(entry[3])
            raise HTTPException(
                503, "Chưa thể tải cảnh báo tồn kho thấp từ kho dữ liệu."
            ) from exc

        with _cache_lock:
            _cache_entry = (key, now, now + ALERTS_CACHE_TTL, dict(payload))
        return dict(payload)

    return router
