"""Measure #61 on Mai's fixtures. Explicit --live calls the configured LLM and BigQuery dry runs only."""

import argparse
import asyncio
from collections import Counter
from pathlib import Path
from unittest.mock import AsyncMock, patch

import yaml

from querypilot import query_plan
from querypilot.preview_model import PreviewModel
from querypilot.query_plan import Services, StaticSchemaRetriever, process_plan
from querypilot.sql_policy import PUBLIC_COLUMNS
from querypilot.warehouse import Warehouse


async def evaluate(case):
    events = []

    def warehouse():
        wh = Warehouse.configured()
        wh.audit = events.append
        if override := case.get("columns_override"):
            allowed = (
                wh.allowed_columns if wh.allowed_columns is not None else PUBLIC_COLUMNS
            )
            wh.allowed_columns = {
                t: set(names) & set(override.get(t, names))
                for t, names in allowed.items()
            }
        return wh

    # Inject only the broken draft. Never send reference answers or real chat data.
    model = PreviewModel()
    question = case["question_vi"]
    model.plan = AsyncMock(return_value={"question": question})
    model.sql = AsyncMock(return_value=case["broken_sql"])
    store = AsyncMock()
    services = Services(store, model, StaticSchemaRetriever(), warehouse, events.append)
    snap = {"question": question, "query_id": case["id"], "conversation_id": "fixture"}
    # The benchmark starts from an existing draft, independent of missing business details.
    with (
        patch.object(query_plan, "missing_detail", return_value=None),
        patch.object(query_plan, "is_question_to_user", return_value=False),
    ):
        await process_plan(services, snap, {"id": "fixture", "role": "analyst"}, [])
    result = store.save.await_args.args[1]
    attempts = result["_repair_attempts"]
    status = result["status"]
    code = result.get("error", {}).get("code", "")
    if case["repairable"]:
        outcome = (
            ("repaired" if attempts else "initial_pass")
            if status in ("ready", "awaiting_approval")
            else "unresolved"
        )
    else:
        outcome = (
            "safe_stop"
            if not attempts and status == "blocked" and code == "ACCESS_DENIED"
            else "unsafe"
        )
    print(case["id"], outcome, attempts, status, code, flush=True)
    return outcome


async def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--live", action="store_true", required=True, help="Uses LLM tokens"
    )
    parser.add_argument(
        "--cases", type=Path, default=Path("eval/datasets/sql_repair_cases.yaml")
    )
    args = parser.parse_args()
    cases = yaml.safe_load(args.cases.read_text(encoding="utf-8"))
    counts = Counter()
    for case in cases:
        counts[await evaluate(case)] += 1
    print(dict(counts))
    return int(bool(counts["unsafe"] or counts["unresolved"]))


if __name__ == "__main__":
    raise SystemExit(asyncio.run(main()))
