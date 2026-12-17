"""Thí nghiệm so sánh cấu hình truy xuất của issue #21.

Chạy: python -m querypilot.evaluation.run_ablation --out eval/results/ablation-2026-12-08
Thiết kế: docs/superpowers/specs/2026-12-08-rag-ablation-design.md
"""

from __future__ import annotations

import argparse
import asyncio
import hashlib
import json
import random
import subprocess
import sys
import time
from collections import Counter
from dataclasses import asdict, dataclass
from pathlib import Path

import httpx
from google.cloud import bigquery

from ..admin_store import DEFAULT_LOW_STOCK, RuntimePolicy
from ..config import settings
from ..preview_model import PreviewModel
from ..rag_retriever import (
    CachedEmbedder,
    InMemoryRagStore,
    OpenAIEmbedder,
    RagContextRetriever,
    SchemaRow,
    cosine,
    embedding_text,
    load_examples,
    load_schema_rows,
)
from ..retrieval import RetrievalRequest
from ..sql_policy import PolicyDenied
from ..sql_policy import validate as product_validate
from ..step_metrics import capture_usage
from .golden import EvalTurn, answerable, load_golden
from .guard import GuardError, check_readonly, configured_policy, execute
from .scoring import (
    context_precision,
    precision_recall_f1,
    result_hash,
    results_match,
    sql_references,
)

# Prompt sinh SQL của luồng plan tại thời điểm chạy thí nghiệm ngày 09/12/2026.
# Cố định tại đây để kết quả trong eval/results tái lập được khi prompt sản phẩm thay đổi.
SQL_SYSTEM_PROMPT = (
    "Đề xuất một truy vấn GoogleSQL chỉ đọc trên schema trong payload. "
    "Dùng tên bảng đầy đủ. Với bảng có created_ym, lọc trực tiếp YYYYMM khi có kỳ thời gian. "
    "Đếm đơn theo order_id. Doanh thu thuần dùng order_items.sale_price, loại "
    "Cancelled và Returned. Nối order_items.product_id với products.id khi lấy danh mục. "
    "Khi dùng địa lý sự kiện chỉ đưa ra kết quả tổng hợp. "
    "Nếu câu hỏi yêu cầu cột hoặc dữ liệu ngoài schema được phép, trả JSON "
    "với denied=true. Trường hợp hợp lệ trả JSON với sql là truy vấn duy nhất."
)


ROOT = Path(__file__).resolve().parents[3]
LIMIT_BYTES = 200 * 1024**2
LEAKAGE_COSINE = 0.95
LOCAL_FIELDS = {"prompt_block", "product_block", "product_examples"}
TRANSIENT_STATUS = {408, 429, 500, 502, 503, 504}
PRIORITY = (
    "full",
    "rag_columns",
    "rag_columns_fewshot",
    "full_fewshot",
    "full_bare",
    "rag_tables",
)


@dataclass(frozen=True)
class Config:
    name: str
    schema_mode: str
    examples: int


CONFIGS: dict[str, Config] = {
    c.name: c
    for c in (
        Config("full_bare", "full_bare", 0),
        Config("full", "full", 0),
        Config("rag_columns", "rag_columns", 0),
        Config("rag_tables", "rag_tables", 0),
        Config("rag_columns_fewshot", "rag_columns", 3),
        Config("full_fewshot", "full", 3),
    )
}


def schema_dict(rows: list[SchemaRow], project: str, dataset: str) -> dict:
    columns: dict[str, dict[str, str]] = {}
    for row in rows:
        if row.column_name:
            columns.setdefault(row.table_name, {})[row.column_name] = (
                row.data_type or ""
            )
    return {project: {dataset: columns}}


def log(message: str) -> None:
    print(message, file=sys.stderr, flush=True)


class DailyQuotaExceeded(RuntimeError):
    """Nhà cung cấp báo hết số lượt gọi trong ngày."""


class ProviderRejected(RuntimeError):
    """Nhà cung cấp từ chối request, ví dụ key sai hoặc hết hiệu lực. Không phải lỗi của mô hình."""


class Llm:
    """Cùng request với PreviewModel.complete, giữ lại usage và độ trễ để đo chi phí."""

    def __init__(self, base_url: str, model: str, key: str):
        self.url = base_url.rstrip("/") + "/chat/completions"
        self.model = model
        self._key = key
        self.client = httpx.AsyncClient(timeout=90)

    async def sql(self, question: str, context: str) -> dict:
        body = {
            "model": self.model,
            "response_format": {"type": "json_object"},
            "messages": [
                {"role": "system", "content": SQL_SYSTEM_PROMPT},
                {
                    "role": "user",
                    "content": json.dumps(
                        {"question": question, "context": context}, ensure_ascii=False
                    ),
                },
            ],
        }
        delay = 2.0
        for attempt in range(6):
            started = time.perf_counter()
            try:
                response = await self.client.post(
                    self.url,
                    headers={"Authorization": f"Bearer {self._key}"},
                    json=body,
                )
            except httpx.TransportError:
                if attempt == 5:
                    raise
                await asyncio.sleep(delay)
                delay *= 2
                continue
            if response.status_code == 429 and "per day" in response.text.lower():
                # Hết hạn mức trong ngày: thử lại vô ích, dừng để lần chạy sau tiếp tục.
                raise DailyQuotaExceeded(response.text[:300])
            if 400 <= response.status_code < 500 and response.status_code not in (
                408,
                429,
            ):
                # Key sai, hết hiệu lực hoặc request sai: mọi lượt sau đều hỏng như nhau, dừng ngay.
                raise ProviderRejected(f"HTTP {response.status_code}")
            if response.status_code in (429, 500, 502, 503, 504) and attempt < 5:
                await asyncio.sleep(delay + random.random())
                delay *= 2
                continue
            response.raise_for_status()
            data = response.json()
            usage = data.get("usage") or {}
            return {
                "content": data["choices"][0]["message"]["content"],
                "prompt_tokens": usage.get("prompt_tokens"),
                "completion_tokens": usage.get("completion_tokens"),
                "llm_ms": int((time.perf_counter() - started) * 1000),
            }
        raise RuntimeError("unreachable")


class ProductLlm:
    """Gọi đúng PreviewModel.sql của sản phẩm để đo EX của prompt đang triển khai."""

    def __init__(self) -> None:
        self.model = PreviewModel()

    async def sql(self, question: str, context: str, examples: tuple = ()) -> dict:
        started = time.perf_counter()
        with capture_usage() as usage:
            try:
                sql = await self.model.sql(question, context, examples=examples)
            except PolicyDenied as error:
                raise GuardError("DENIED") from error
            except httpx.HTTPStatusError as error:
                if error.response.status_code in (400, 401, 403, 404):
                    raise ProviderRejected(f"HTTP {error.response.status_code}") from error
                raise
        return {
            "content": json.dumps({"sql": sql}, ensure_ascii=False),
            "prompt_tokens": usage.prompt_tokens,
            "completion_tokens": usage.completion_tokens,
            "cached_tokens": usage.cached_tokens,
            "llm_ms": int((time.perf_counter() - started) * 1000),
        }


def product_context(context) -> str:
    """Cùng ngữ cảnh với nút generate trong query_plan.py, ngưỡng tồn kho mặc định."""
    return (
        f"{context.to_prompt_block(include_examples=False)}\nlow_stock_threshold = "
        f"{DEFAULT_LOW_STOCK}: sắp hết hàng là tồn kho dưới {DEFAULT_LOW_STOCK} đơn vị "
        "(Admin cấu hình)."
    )


class Executor:
    def __init__(self, client: bigquery.Client):
        self.client = client

    def run_product(
        self, sql: str, policy: RuntimePolicy, approve_large: bool
    ) -> tuple[int, list[tuple]]:
        """SQL của prompt sản phẩm chỉ chạy khi qua đủ các bước chặn của sản phẩm."""
        size, job = execute(self.client, sql, policy, approve_large=approve_large)
        return size, [tuple(r.values()) for r in job.result(max_results=5001, timeout=90)]

    def run(self, sql: str) -> tuple[int, list[tuple]]:
        dry = self.client.query(
            sql, job_config=bigquery.QueryJobConfig(dry_run=True, use_query_cache=False)
        )
        size = dry.total_bytes_processed or 0
        if size > LIMIT_BYTES:
            raise GuardError("COST_LIMIT")
        job = self.client.query(
            sql,
            job_config=bigquery.QueryJobConfig(
                maximum_bytes_billed=LIMIT_BYTES, job_timeout_ms=60000
            ),
        )
        rows = [tuple(row.values()) for row in job.result(max_results=5001, timeout=90)]
        return size, rows


def unique_item_ids(item_ids: list[str]) -> None:
    repeated = sorted(i for i, n in Counter(item_ids).items() if n > 1)
    if repeated:
        raise SystemExit(f"Trùng item_id giữa các file --golden: {', '.join(repeated)}")


def file_hash(path: Path) -> str:
    text = path.read_text(encoding="utf-8").replace("\r\n", "\n")
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def ensure_same_run(old: dict | None, new: dict, *, has_records: bool) -> None:
    """Chỉ chạy tiếp vào thư mục đã có kết quả khi mọi thông tin của lần chạy khớp."""
    if not has_records:
        return
    changed = sorted(k for k, v in new.items() if (old or {}).get(k) != v)
    if changed:
        raise SystemExit(
            f"Thư mục --out có kết quả của lần chạy khác ({', '.join(changed)}). Dùng thư mục mới."
        )


def git_commit() -> str:
    return subprocess.run(
        ["git", "rev-parse", "HEAD"],
        cwd=ROOT,
        capture_output=True,
        text=True,
        check=True,
    ).stdout.strip()


async def prepare(args: argparse.Namespace):
    cfg = settings()
    if not cfg.embedding_key():
        raise SystemExit("Thiếu LLM_API_KEY hoặc EMBEDDING_API_KEY trong .env")
    rows = load_schema_rows(ROOT / "seeds/schema_metadata.json")
    examples = load_examples(ROOT / "seeds/few_shot_examples.json")
    golden = []
    for name in args.golden:
        path = Path(name)
        golden += load_golden(path if path.is_absolute() else ROOT / path)
    unique_item_ids([t.item_id for t in answerable(golden)])
    turns = answerable(golden)
    if args.limit:
        turns = turns[: args.limit]
    embedder = CachedEmbedder(
        OpenAIEmbedder(
            cfg.embedding_base_url, cfg.embedding_model, cfg.embedding_key()
        ),
        max_items=4096,
        disk_path=ROOT / "eval/.cache/embeddings.json",
    )
    table_rows = {r.table_name: r for r in rows if r.column_name is None}
    texts = [embedding_text(r, table_rows[r.table_name]) for r in rows]
    vectors = await embedder.aembed(texts)
    row_vectors = {r.key: v for r, v in zip(rows, vectors, strict=True)}
    example_vectors = dict(
        zip(
            [e.id for e in examples],
            await embedder.aembed([e.question_vi for e in examples]),
            strict=True,
        )
    )
    question_vectors = dict(
        zip(
            [t.item_id for t in turns],
            await embedder.aembed([t.question_vi for t in turns]),
            strict=True,
        )
    )
    store = InMemoryRagStore(
        rows,
        row_vectors,
        examples,
        example_vectors,
        include_unverified=args.include_unverified,
    )
    return (
        cfg,
        rows,
        examples,
        turns,
        embedder,
        store,
        example_vectors,
        question_vectors,
    )


def leakage(
    turns: list[EvalTurn], example_vectors: dict, question_vectors: dict
) -> list[dict]:
    report = []
    for turn in turns:
        best_id, best = max(
            (
                (eid, cosine(question_vectors[turn.item_id], v))
                for eid, v in example_vectors.items()
            ),
            key=lambda item: item[1],
        )
        report.append(
            {
                "item_id": turn.item_id,
                "nearest_example": best_id,
                "cosine": round(best, 4),
            }
        )
    return report


async def retrieval_pass(
    args, cfg, rows, turns, embedder, store
) -> dict[tuple[str, str], dict]:
    """Truy xuất là tất định nên chạy một lần mỗi cấu hình và câu hỏi."""
    namespace = f"{cfg.bigquery_project}.{cfg.bigquery_dataset}"
    schema = schema_dict(rows, cfg.bigquery_project, cfg.bigquery_dataset)
    out: dict[tuple[str, str], dict] = {}
    for name in args.configs:
        config = CONFIGS[name]
        retriever = RagContextRetriever(
            store,
            embedder,
            namespace,
            schema_mode=config.schema_mode,  # type: ignore[arg-type]
            examples=config.examples,
            min_table_score=cfg.rag_min_table_score,
            min_example_score=cfg.rag_min_example_score,
        )
        for turn in turns:
            context, trace = await retriever.aretrieve_traced(
                RetrievalRequest(question=turn.question_vi, role="analyst")
            )
            gold_tables, gold_columns = sql_references(turn.gold_sql or "", schema)
            got_tables = {t.table_name for t in context.tables}
            got_columns = {
                (t.table_name, c.column_name) for t in context.tables for c in t.columns
            }
            tp, tr, tf = precision_recall_f1(got_tables, gold_tables)
            cp, cr, cf = precision_recall_f1(got_columns, gold_columns)
            ranked = [(t, c) for t, c, _ in trace.ranked_columns]
            out[(name, turn.item_id)] = {
                "prompt_block": context.to_prompt_block(),
                "product_block": product_context(context),
                "product_examples": context.examples,
                "table_precision": tp,
                "table_recall": tr,
                "table_f1": tf,
                "column_precision": cp,
                "column_recall": cr,
                "column_f1": cf,
                "context_precision": context_precision(ranked, gold_columns),
                "missing_tables": sorted(gold_tables - got_tables),
                "missing_columns": sorted(
                    f"{t}.{c}" for t, c in gold_columns - got_columns
                ),
                "n_tables": len(got_tables),
                "n_columns": len(got_columns),
                "examples": [e.id for e in context.examples],
                "low_confidence": context.low_confidence,
                "context_chars": len(context.to_prompt_block()),
            }
    return out


async def generation_pass(args, cfg, rows, turns, contexts, out_dir: Path) -> None:
    product = args.prompt == "product"
    policy = configured_policy() if product else None
    records_path = out_dir / "records.jsonl"
    done = set()
    if records_path.exists():
        for line in records_path.read_text(encoding="utf-8").splitlines():
            r = json.loads(line)
            done.add((r["config"], r["run"], r["item_id"]))
    client = bigquery.Client.from_service_account_json(
        cfg.google_application_credentials, project=cfg.bigquery_project
    )
    executor = Executor(client)
    schema = schema_dict(rows, cfg.bigquery_project, cfg.bigquery_dataset)
    log("Chạy đáp án chuẩn")
    gold: dict[str, list[tuple]] = {}
    for turn in turns:
        _, gold[turn.item_id] = await asyncio.to_thread(
            executor.run, turn.gold_sql or ""
        )
    llm = Llm(cfg.llm_base_url, cfg.llm_model, cfg.llm_api_key.get_secret_value())
    product_llm = ProductLlm()
    semaphore = asyncio.Semaphore(args.concurrency)
    lock = asyncio.Lock()
    skipped: list[str] = []
    quota_hit = asyncio.Event()
    rejected: list[str] = []
    by_id = {t.item_id: t for t in turns}

    async def one(config: str, run: int, item_id: str) -> None:
        turn = by_id[item_id]
        retrieval = contexts[(config, item_id)]
        record: dict = {
            "config": config,
            "run": run,
            "item_id": item_id,
            "tier": turn.tier,
        }
        async with semaphore:
            if quota_hit.is_set() or rejected:
                skipped.append(item_id)
                return
            try:
                if product:
                    reply = await product_llm.sql(
                        turn.question_vi,
                        retrieval["product_block"],
                        retrieval["product_examples"],
                    )
                else:
                    reply = await llm.sql(turn.question_vi, retrieval["prompt_block"])
                record.update({k: v for k, v in reply.items() if k != "content"})
                parsed = json.loads(reply["content"])
                if parsed.get("denied") is True:
                    raise GuardError("DENIED")
                sql = parsed.get("sql")
                if not isinstance(sql, str) or not sql.strip():
                    raise GuardError("NO_SQL")
                record["sql"] = sql
                if policy is not None:
                    record["product_validator_pass"] = False
                    try:
                        size, rows_out = await asyncio.to_thread(
                            executor.run_product, sql, policy, args.approve_large
                        )
                    except GuardError as error:
                        record["product_validator_pass"] = error.code != "POLICY"
                        raise
                    except Exception:
                        record["product_validator_pass"] = True  # Lỗi từ BigQuery, sau bộ kiểm tra
                        raise
                    record["product_validator_pass"] = True
                else:
                    try:
                        product_validate(sql)
                        record["product_validator_pass"] = True
                    except Exception:  # noqa: BLE001 - prompt cố định chỉ ghi nhận
                        record["product_validator_pass"] = False
                    checked = check_readonly(
                        sql,
                        project=cfg.bigquery_project,
                        dataset=cfg.bigquery_dataset,
                        schema=schema,
                    )
                    size, rows_out = await asyncio.to_thread(executor.run, checked)
                record.update(
                    status="executed",
                    bytes=size,
                    n_rows=len(rows_out),
                    result_hash=result_hash(
                        rows_out, order_sensitive=turn.order_sensitive
                    ),
                    correct=results_match(
                        rows_out, gold[item_id], order_sensitive=turn.order_sensitive
                    ),
                )
            except GuardError as error:
                record.update(status=f"guard:{error.code}", correct=False)
                if error.reason:
                    record["block_reason"] = error.reason
            except DailyQuotaExceeded:
                quota_hit.set()
                skipped.append(item_id)
                return
            except ProviderRejected as error:
                rejected.append(str(error))
                skipped.append(item_id)
                return
            except (httpx.TransportError, httpx.HTTPStatusError):
                # Lỗi hạ tầng của API mô hình không phản ánh chất lượng cấu hình: không ghi để lần chạy sau bổ sung đúng lượt này.
                skipped.append(item_id)
                return
            except Exception as error:  # noqa: BLE001 - lỗi BigQuery hoặc API đều tính là sai và ghi lại
                record.update(
                    status="error",
                    error=f"{type(error).__name__}: {str(error)[:300]}",
                    correct=False,
                )
        async with lock:
            with records_path.open("a", encoding="utf-8") as handle:
                handle.write(json.dumps(record, ensure_ascii=False) + "\n")

    # Lần 1 của các cấu hình chính chạy trước để khi hết hạn mức vẫn có so sánh dùng được.
    priority = {name: i for i, name in enumerate(PRIORITY)}
    tasks = [
        (config, run, turn.item_id)
        for run in range(1, args.runs + 1)
        for config in sorted(args.configs, key=lambda c: priority.get(c, len(priority)))
        for turn in turns
        if (config, run, turn.item_id) not in done
    ]
    log(f"Còn {len(tasks)} lượt cần chạy")
    for start in range(0, len(tasks), 50):
        skipped.clear()
        await asyncio.gather(*(one(*task) for task in tasks[start : start + 50]))
        log(
            f"Đã chạy {min(start + 50, len(tasks))}/{len(tasks)}, bỏ qua tạm thời {len(skipped)}"
        )
        if rejected:
            log(
                f"Dừng vì nhà cung cấp từ chối request, {rejected[0]}. Kiểm tra LLM_API_KEY rồi chạy lại."
            )
            break
        if quota_hit.is_set():
            log(
                "Dừng vì hết hạn mức gọi mô hình trong ngày. Chạy lại lệnh vào ngày mai để tiếp tục."
            )
            break
        if len(skipped) >= 25:
            log(
                "Dừng vì quá nhiều lỗi hạn mức hoặc quá tải. Chạy lại lệnh sau để tiếp tục."
            )
            break
    await llm.client.aclose()


async def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument(
        "--configs", nargs="+", default=list(CONFIGS), choices=list(CONFIGS)
    )
    parser.add_argument(
        "--golden",
        nargs="+",
        default=["eval/datasets/golden_vi.yaml"],
        help="Một hoặc nhiều file benchmark đánh giá",
    )
    parser.add_argument(
        "--prompt",
        choices=("fixed", "product"),
        default="fixed",
        help="fixed là prompt ngày 09/12/2026, product là prompt đang triển khai",
    )
    parser.add_argument(
        "--approve-large",
        action="store_true",
        help="với --prompt product, đồng ý chạy SQL quét từ ngưỡng duyệt đến trần",
    )
    parser.add_argument("--runs", type=int, default=3)
    parser.add_argument("--concurrency", type=int, default=6)
    parser.add_argument("--limit", type=int, default=0)
    parser.add_argument("--include-unverified", action="store_true")
    parser.add_argument("--retrieval-only", action="store_true")
    parser.add_argument("--allow-leakage", action="store_true")
    args = parser.parse_args(argv)
    out_dir = args.out if args.out.is_absolute() else ROOT / args.out
    out_dir.mkdir(parents=True, exist_ok=True)

    (
        cfg,
        rows,
        _,
        turns,
        embedder,
        store,
        example_vectors,
        question_vectors,
    ) = await prepare(args)
    manifest = {
        "commit": git_commit(),
        "llm_model": cfg.llm_model,
        "embedding_model": cfg.embedding_model,
        "configs": [asdict(CONFIGS[c]) for c in args.configs],
        "runs": args.runs,
        "item_ids": [t.item_id for t in turns],
        "include_unverified": args.include_unverified,
        "min_table_score": cfg.rag_min_table_score,
        "min_example_score": cfg.rag_min_example_score,
        "gold_sha256": {Path(n).name: file_hash(ROOT / n) for n in args.golden},
        "prompt_sha256": hashlib.sha256(SQL_SYSTEM_PROMPT.encode("utf-8")).hexdigest(),
        "schema_sha256": file_hash(ROOT / "seeds/schema_metadata.json"),
        "few_shot_sha256": file_hash(ROOT / "seeds/few_shot_examples.json"),
    }
    if args.prompt == "product":
        manifest["prompt"] = "product"
        manifest["prompt_sha256"] = file_hash(ROOT / "src/querypilot/preview_model.py")
    meta_path = out_dir / "meta.json"
    records_path = out_dir / "records.jsonl"
    ensure_same_run(
        json.loads(meta_path.read_text(encoding="utf-8"))
        if meta_path.exists()
        else None,
        manifest,
        has_records=records_path.exists() and records_path.stat().st_size > 0,
    )
    leaks = leakage(turns, example_vectors, question_vectors)
    (out_dir / "leakage.json").write_text(
        json.dumps(leaks, ensure_ascii=False, indent=1), encoding="utf-8"
    )
    flagged = [x for x in leaks if x["cosine"] >= LEAKAGE_COSINE]
    log(f"Rò rỉ few-shot: {len(flagged)} câu có cosine từ {LEAKAGE_COSINE}")
    if flagged and not args.allow_leakage:
        raise SystemExit(json.dumps(flagged, ensure_ascii=False))

    contexts = await retrieval_pass(args, cfg, rows, turns, embedder, store)
    with (out_dir / "retrieval.jsonl").open("w", encoding="utf-8") as handle:
        for (config, item_id), value in contexts.items():
            slim = {k: v for k, v in value.items() if k not in LOCAL_FIELDS}
            handle.write(
                json.dumps(
                    {"config": config, "item_id": item_id, **slim}, ensure_ascii=False
                )
                + "\n"
            )
    meta = manifest | {
        "n_turns": len(turns),
        "started_at": time.strftime("%Y-%m-%dT%H:%M:%S"),
    }
    (out_dir / "meta.json").write_text(
        json.dumps(meta, ensure_ascii=False, indent=1), encoding="utf-8"
    )
    log(f"Đã ghi độ đo truy xuất cho {len(contexts)} cặp cấu hình và câu hỏi")
    if not args.retrieval_only:
        await generation_pass(args, cfg, rows, turns, contexts, out_dir)


if __name__ == "__main__":
    asyncio.run(main())
