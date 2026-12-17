"""Đối chiếu bộ SQL hỏng của issue #61 với BigQuery bằng dry run, không quét dữ liệu và không tốn phí.

Dùng: python scripts/check_repair_fixtures.py
Kiểm tra hai điều:
  1. Mỗi ca có expected_stage là bq_dry_run thật sự bị BigQuery từ chối bằng 400.
  2. Mọi fixed_sql đều qua sql_policy và dry run thành công.
"""

from __future__ import annotations

import sys
from pathlib import Path

import yaml
from google.api_core.exceptions import BadRequest
from google.cloud import bigquery

from querypilot.config import settings
from querypilot.sql_policy import checked_tree

DATASET = Path(__file__).resolve().parents[1] / "eval" / "datasets" / "sql_repair_cases.yaml"


def client() -> bigquery.Client:
    cfg = settings()
    if cfg.google_application_credentials:
        return bigquery.Client.from_service_account_json(
            cfg.google_application_credentials, project=cfg.bigquery_project
        )
    return bigquery.Client(project=cfg.bigquery_project)


def dry_run(bq: bigquery.Client, sql: str) -> int:
    job = bq.query(
        sql,
        job_config=bigquery.QueryJobConfig(dry_run=True, use_query_cache=False),
        timeout=30,
    )
    return job.total_bytes_processed


def main() -> int:
    cases = yaml.safe_load(DATASET.read_text(encoding="utf-8"))
    bq = client()
    failures = 0
    for case in cases:
        cid = case["id"]
        if case["expected_stage"] == "bq_dry_run":
            try:
                dry_run(bq, case["broken_sql"])
            except BadRequest as exc:
                detail = exc.errors[0]["message"] if exc.errors else exc.message
                print(f"{cid} OK   SQL hỏng bị BigQuery từ chối: {detail[:90]}")
            else:
                failures += 1
                print(f"{cid} LỖI  SQL hỏng lại chạy được trên BigQuery")
        fixed = case.get("fixed_sql")
        if fixed:
            try:
                checked = checked_tree(fixed).sql(dialect="bigquery", comments=False)
                size = dry_run(bq, checked)
                print(f"{cid} OK   SQL đã sửa qua policy và dry run, {size} byte")
            except Exception as exc:  # noqa: BLE001 - báo cáo từng ca
                failures += 1
                print(f"{cid} LỖI  SQL đã sửa không hợp lệ: {type(exc).__name__}: {str(exc)[:120]}")
    print(f"\n{len(cases)} ca, {failures} lỗi")
    return 1 if failures else 0


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    raise SystemExit(main())
