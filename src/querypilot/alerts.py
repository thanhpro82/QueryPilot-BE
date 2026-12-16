"""Cảnh báo tồn kho thấp (M16) có bộ nhớ đệm trên máy chủ, ăn theo ngưỡng low_stock_threshold."""

import logging
import threading
import time
from collections.abc import Callable
from datetime import UTC, datetime
from typing import Annotated, Any, Protocol

from fastapi import APIRouter, Depends, HTTPException, Query
from fastapi.responses import JSONResponse
from google.cloud import bigquery
from starlette.concurrency import run_in_threadpool

from .admin_store import MIB, RuntimePolicy, load_runtime_policy
from .block_reasons import cost_message
from .config import settings

logger = logging.getLogger(__name__)

ALERTS_CACHE_TTL = 900.0  # 15 phút
REFRESH_COOLDOWN = 30.0  # tránh bấm Làm mới liên tục làm tốn BigQuery
MAX_ALERT_BYTES = 50 * MIB
# All physical columns used by the fixed SQL below, including filters and joins.
REQUIRED_COLUMNS = {
    "inventory_items": {
        "product_id",
        "product_category",
        "product_name",
        "sold_at",
        "product_distribution_center_id",
    },
    "distribution_centers": {"id", "name"},
}


class AlertCostLimit(RuntimeError):
    """The alert query exceeds its non-approval budget."""

_cache_lock = threading.Lock()
_cache_entry: tuple[tuple[str, str, int, int], float, float, dict[str, Any]] | None = None


class _InFlight:
    def __init__(self) -> None:
        self.event = threading.Event()
        self.result: dict[str, Any] | None = None
        self.error: Exception | None = None


_inflight: dict[tuple[str, str, int, int], _InFlight] = {}


def clear_low_stock_cache() -> None:
    """Xóa bộ nhớ đệm cảnh báo (ví dụ khi Admin đổi ngưỡng low_stock_threshold)."""
    global _cache_entry
    with _cache_lock:
        _cache_entry = None


def _utc_now() -> str:
    return datetime.now(UTC).isoformat().replace("+00:00", "Z")


def _fetch_low_stock_from_bigquery(
    project: str, dataset: str, threshold: int, *, budget: int
) -> dict[str, Any]:
    cfg = settings()
    if cfg.google_application_credentials:
        client = bigquery.Client.from_service_account_json(
            cfg.google_application_credentials, project=project
        )
    else:
        client = bigquery.Client(project=project)

    inv = f"`{project}.{dataset}.inventory_items`"
    dc = f"`{project}.{dataset}.distribution_centers`"
    parameters = [bigquery.ScalarQueryParameter("threshold", "INT64", threshold)]

    # M16: keep sold rows until after grouping so zero-stock pairs survive.
    sql = f"""
    WITH low_stock AS (
      SELECT
        ii.product_id,
        ii.product_distribution_center_id AS warehouse_id,
        COALESCE(ANY_VALUE(ii.product_name), 'Sản phẩm chưa rõ tên') AS product_name,
        COALESCE(ANY_VALUE(ii.product_category), 'Khác') AS category,
        COALESCE(ANY_VALUE(d.name), 'Không rõ kho') AS warehouse_name,
        COUNTIF(ii.sold_at IS NULL) AS stock_qty
      FROM {inv} AS ii
      LEFT JOIN {dc} AS d ON ii.product_distribution_center_id = d.id
      GROUP BY ii.product_id, ii.product_distribution_center_id
      HAVING stock_qty < @threshold
    )
    SELECT
      COUNT(*) AS total_low_stock_products,
      COUNTIF(stock_qty = 0) AS out_of_stock_products,
      ARRAY(
        SELECT AS STRUCT category, COUNT(*) AS low_stock_count,
          COUNTIF(stock_qty = 0) AS out_of_stock_count
        FROM low_stock
        GROUP BY category
        ORDER BY low_stock_count DESC, out_of_stock_count DESC, category
        LIMIT 5
      ) AS top_categories,
      ARRAY(
        SELECT AS STRUCT product_id, product_name, category, warehouse_name, stock_qty
        FROM low_stock
        ORDER BY stock_qty, product_id, warehouse_name, warehouse_id
        LIMIT 8
      ) AS sample_items
    FROM low_stock
    """
    dry_run = bigquery.QueryJobConfig(
        dry_run=True, use_query_cache=False, query_parameters=parameters
    )
    size = client.query(
        sql, job_config=dry_run, timeout=15, job_retry=None
    ).total_bytes_processed
    if type(size) is not int or size < 0:
        raise RuntimeError("Missing alert scan estimate")
    if max(size, 1) > budget:
        raise AlertCostLimit(cost_message(size, budget))

    config = bigquery.QueryJobConfig(query_parameters=parameters, maximum_bytes_billed=budget)
    job = client.query(sql, job_config=config, timeout=15, job_retry=None)
    [row] = job.result(timeout=20, job_retry=None)
    return {
        "threshold": threshold,
        "total_low_stock_products": row["total_low_stock_products"],
        "out_of_stock_products": row["out_of_stock_products"],
        "top_categories": [dict(category) for category in row["top_categories"]],
        "sample_items": [dict(item) for item in row["sample_items"]],
        "checked_at": _utc_now(),
    }


class AlertFetcher(Protocol):
    def __call__(
        self, project: str, dataset: str, threshold: int, *, budget: int
    ) -> dict[str, Any]: ...


def alerts_router(
    current_user: Callable[..., Any],
    *,
    fetcher: AlertFetcher = _fetch_low_stock_from_bigquery,
    policy_provider: Callable[[], RuntimePolicy] = load_runtime_policy,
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
        try:
            policy = await run_in_threadpool(policy_provider)
        except Exception as exc:
            raise HTTPException(503, "Chưa thể xác minh chính sách kho dữ liệu.") from exc
        if policy.columns is None:
            raise HTTPException(503, "Chưa thể xác minh chính sách kho dữ liệu.")
        if any(not required.issubset(policy.columns.get(table, ()))
               for table, required in REQUIRED_COLUMNS.items()):
            raise HTTPException(403, "Cảnh báo sử dụng dữ liệu đã bị tắt trong cấu hình.")
        threshold = policy.low_stock_threshold
        # Unlike chat, fetching an alert has no approval step.
        budget = min(MAX_ALERT_BYTES, policy.limit_bytes, policy.approval_bytes - 1)
        key = (cfg.bigquery_project, cfg.bigquery_dataset, threshold, budget)
        now = time.monotonic()

        with _cache_lock:
            entry = _cache_entry
            if entry is not None and entry[0] == key:
                _, created_at, expires_at, payload = entry
                if not refresh and expires_at > now:
                    return dict(payload)
                if refresh and (now - created_at) < REFRESH_COOLDOWN:
                    return dict(payload)
            flight = _inflight.get(key)
            leader = flight is None
            if leader:
                flight = _InFlight()
                _inflight[key] = flight

        if not leader:
            await run_in_threadpool(flight.event.wait)
            if flight.error is not None:
                if isinstance(flight.error, AlertCostLimit):
                    return JSONResponse(
                        {"error": {"code": "COST_LIMIT", "message": str(flight.error)}},
                        status_code=422,
                    )
                if entry is not None and entry[0] == key:
                    return dict(entry[3])
                raise HTTPException(
                    503, "Chưa thể tải cảnh báo tồn kho thấp từ kho dữ liệu."
                )
            assert flight.result is not None
            return dict(flight.result)

        try:
            payload = await run_in_threadpool(
                fetcher, cfg.bigquery_project, cfg.bigquery_dataset, threshold, budget=budget
            )
        except AlertCostLimit as exc:
            flight.error = exc
            return JSONResponse(
                {"error": {"code": "COST_LIMIT", "message": str(exc)}}, status_code=422
            )
        except Exception as exc:
            flight.error = exc
            logger.warning("Low-stock alerts fetch failed: %s", type(exc).__name__)
            if entry is not None and entry[0] == key:
                return dict(entry[3])
            raise HTTPException(
                503, "Chưa thể tải cảnh báo tồn kho thấp từ kho dữ liệu."
            ) from exc
        else:
            finished = time.monotonic()
            flight.result = dict(payload)
            with _cache_lock:
                _cache_entry = (key, finished, finished + ALERTS_CACHE_TTL, dict(payload))
            return dict(payload)
        finally:
            with _cache_lock:
                if _inflight.get(key) is flight:
                    del _inflight[key]
            flight.event.set()

    return router
