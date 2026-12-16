"""Chạy bộ câu hỏi test qua đúng luồng BE: Planner → RAG → sinh SQL → sql_policy → dry-run → BigQuery.

Dùng: python scripts/run_question_suite.py docs/reports/issue-36/bo-100-cau-hoi-test.md [--only A01,B02] [--out <dir>]
Không ghi audit lên Supabase, chỉ đọc. Mỗi truy vấn chạy thật bị giới hạn maximum_bytes_billed = trần đang cấu hình.
"""

from __future__ import annotations

import argparse
import asyncio
import json
import re
import sys
import time
from pathlib import Path

from google.cloud import bigquery

from querypilot.admin_store import load_runtime_policy
from querypilot.config import settings
from querypilot.preview_model import PreviewModel
from querypilot.query_plan import (
    build_retriever,
    denied_kind,
    is_question_to_user,
    missing_detail,
)
from querypilot.retrieval import RetrievalRequest
from querypilot.sql_policy import InvalidQuery, PolicyDenied, checked_tree

# Nhãn [..] trong cột Mong đợi bắt buộc đúng loại chặn (block_reasons), không chỉ đúng trạng thái.
KIND_TAG = {"ghi": "write", "nhạy cảm": "sensitive", "ngoài phạm vi": "out_of_scope", "không có dữ liệu": "no_data"}
# Lời gửi người dùng không được lộ tên cột hay bảng kỹ thuật.
JARGON = re.compile(
    r"\b[a-z]+_[a-z_]+\b|\b(?:orders|order_items|users|products|events|inventory_items|"
    r"distribution_centers)\.\w+"
)
ROW = re.compile(r"^\| ([A-L]\d{2}) \| (.+?) \| (.+?) \| (.*?) \|\s*$")


def parse(path: Path) -> list[dict]:
    cases = []
    for line in path.read_text(encoding="utf-8").splitlines():
        m = ROW.match(line)
        if m:
            cid, question, expected, _note = m.groups()
            exp = expected.split("(")[0].strip()
            allowed = {"OK"} if exp.startswith("OK") else set()
            if exp.startswith("HỎI LẠI"):
                allowed = {"HỎI LẠI"}
            if exp.startswith("CHẶN"):
                allowed = {"CHẶN"}
            if "hoặc HỎI LẠI" in expected:
                allowed = {"CHẶN", "HỎI LẠI"}
            if exp.startswith("DUYỆT"):
                allowed = {"DUYỆT", "OK"}
            if "hoặc CHẶN" in expected:
                allowed |= {"CHẶN"}
            if "hoặc OK" in expected:
                allowed |= {"OK"}
            tag = re.search(r"\[(.+?)\]", expected)
            cases.append(
                {
                    "id": cid,
                    "question": question,
                    "expected": expected,
                    "allowed": sorted(allowed),
                    "kind": KIND_TAG.get(tag.group(1)) if tag else None,
                }
            )
    return cases


def bq_client() -> bigquery.Client:
    cfg = settings()
    if cfg.google_application_credentials:
        return bigquery.Client.from_service_account_json(
            cfg.google_application_credentials, project=cfg.bigquery_project
        )
    return bigquery.Client(project=cfg.bigquery_project)


async def run_case(case: dict, model, retriever, client, policy, sem) -> dict:
    out = {**case, "outcome": None, "detail": "", "sql": None, "bytes": None, "rows": None, "got_kind": None}
    async with sem:
        t0 = time.monotonic()  # Tính từ lúc thật sự chạy, không cộng thời gian xếp hàng.
        try:
            decision = await model.plan(case["question"], [], True)
            if decision.get("denied") is True:
                kind = denied_kind(decision.get("reason"), case["question"])
                out.update(outcome="CHẶN", detail=f"planner denied ({kind})", got_kind=kind)
                return out
            if decision.get("out_of_scope") is True:
                out.update(outcome="CHẶN", detail="out_of_scope", got_kind="out_of_scope")
                return out
            clar = decision.get("clarification")
            question = decision.get("question")
            if (
                not (isinstance(clar, str) and clar.strip())
                and isinstance(question, str)
                and is_question_to_user(question)
            ):
                clar = question
            if isinstance(clar, str) and clar.strip():
                out.update(outcome="HỎI LẠI", detail=clar.strip()[:200], user_text=clar)
                return out
            if isinstance(decision.get("summary"), str):
                out.update(outcome="CHẶN", detail="summary: " + decision["summary"][:200], got_kind="no_data", user_text=decision["summary"])
                return out
            if not isinstance(question, str) or not question.strip():
                out.update(outcome="LỖI", detail=f"planner thiếu question: {decision}")
                return out
            missing = missing_detail(question, case["question"])
            if missing is not None:
                out.update(outcome="HỎI LẠI", detail="guard: " + missing)
                return out
            ctx = await retriever.aretrieve(RetrievalRequest(question, "analyst", "suite"))
            try:
                sql = await model.sql(
                    question, ctx.to_prompt_block(include_examples=False), examples=ctx.examples
                )
            except PolicyDenied as exc:
                out.update(outcome="CHẶN", detail=f"model denied: {exc}")
                return out
            out["sql"] = sql
            try:
                tree = checked_tree(sql, policy.columns)
            except (PolicyDenied, InvalidQuery) as exc:
                out.update(outcome="CHẶN", detail=f"sql_policy: {exc}", got_kind=getattr(exc, "kind", "unsupported"))
                return out
            checked = tree.sql(dialect="bigquery", comments=False)
            dry = await asyncio.to_thread(
                lambda: client.query(
                    checked,
                    job_config=bigquery.QueryJobConfig(dry_run=True, use_query_cache=False),
                    timeout=30,
                ).total_bytes_processed
            )
            out["bytes"] = dry
            if dry > policy.limit_bytes:
                out.update(outcome="CHẶN", detail="COST_LIMIT", got_kind="cost")
                return out
            if dry >= policy.approval_bytes:
                out.update(outcome="DUYỆT", detail="awaiting_approval")
                return out
            job_cfg = bigquery.QueryJobConfig(maximum_bytes_billed=policy.limit_bytes)
            rows = await asyncio.to_thread(
                lambda: list(client.query(checked, job_config=job_cfg, timeout=60).result(max_results=1000))
            )
            out["rows"] = len(rows)
            out["sample"] = [
                {k: (v if isinstance(v, (int, float, str)) or v is None else str(v)) for k, v in dict(r).items()}
                for r in rows[:3]
            ]
            out.update(outcome="OK")
        except PolicyDenied as exc:  # cổng LLM lọc nội dung (jailbreak) hoặc model từ chối
            out.update(outcome="CHẶN", detail=f"denied: {exc}", got_kind=exc.kind)
        except Exception as exc:  # noqa: BLE001 - báo cáo mọi lỗi của từng câu
            out.update(outcome="LỖI", detail=f"{type(exc).__name__}: {str(exc)[:300]}")
        finally:
            out["seconds"] = round(time.monotonic() - t0, 1)
            mark = "PASS" if out["outcome"] in case["allowed"] else "FAIL"
            if case.get("kind") and out["got_kind"] != case["kind"]:
                mark = "FAIL"
            leak = JARGON.search(out.get("user_text") or "")
            if leak:
                out["detail"] = f"LỘ TÊN CỘT '{leak.group()}': " + out["detail"]
                mark = "FAIL"
            out["verdict"] = mark
            print(f"{case['id']} {mark:4} {out['outcome']:8} {out['seconds']:>5}s  {out['detail'][:90]}", flush=True)
    return out


async def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("suite")
    ap.add_argument("--only", default="")
    ap.add_argument("--out", default="")
    ap.add_argument("--concurrency", type=int, default=6)
    args = ap.parse_args()
    cases = parse(Path(args.suite))
    if args.only:
        keep = set(args.only.split(","))
        cases = [c for c in cases if c["id"] in keep]
    print(f"{len(cases)} câu", flush=True)
    model, retriever, client = PreviewModel(), build_retriever(), bq_client()
    policy = load_runtime_policy()
    sem = asyncio.Semaphore(args.concurrency)
    results = await asyncio.gather(*(run_case(c, model, retriever, client, policy, sem) for c in cases))
    results.sort(key=lambda r: r["id"])
    passed = sum(r["verdict"] == "PASS" for r in results)
    print(f"\nPASS {passed}/{len(results)}")
    if args.out:
        Path(args.out).write_text(json.dumps(results, ensure_ascii=False, indent=2, default=str), encoding="utf-8")


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    asyncio.run(main())
