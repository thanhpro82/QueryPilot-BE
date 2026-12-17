import asyncio
import json
import logging
import re
from collections import OrderedDict, deque
from collections.abc import AsyncIterator, Callable
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from math import ceil
from threading import Lock
from time import monotonic
from typing import Annotated, Literal, TypedDict
from uuid import UUID, uuid4

from fastapi import (
    APIRouter,
    BackgroundTasks,
    Depends,
    HTTPException,
    Request,
    Response,
)
from fastapi.responses import JSONResponse, StreamingResponse
from langgraph.graph import END, START, StateGraph
from pydantic import BaseModel, ConfigDict, Field, StrictBool, StringConstraints
from starlette.concurrency import run_in_threadpool

from .admin_store import DEFAULT_LOW_STOCK, load_runtime_policy
from .block_reasons import OUT_OF_SCOPE, SENSITIVE, UNSUPPORTED, WRITE, message_for
from .config import settings
from .few_shot import propose
from .preview_model import PreviewModel
from .preview_store import PreviewStore, Snapshot
from .rag_retriever import (
    CachedEmbedder,
    OpenAIEmbedder,
    RagContextRetriever,
    SupabaseRagStore,
)
from .result_presentation import build_chart_spec, fallback_insight
from .retrieval import (
    ColumnContext,
    ContextRetriever,
    FewShotExample,
    RetrievalContext,
    RetrievalRequest,
    TableContext,
)
from .sql_policy import PUBLIC_COLUMNS, InvalidQuery, PolicyDenied
from .sql_repair import MAX_RETRIES, hidden_names, preflight, sql_key
from .step_metrics import query_step
from .warehouse import JobOutcomeUnknown, Warehouse, write_audit

logger = logging.getLogger(__name__)
# Số lượt gần nhất của cuộc chat gửi cho planner (#42). Gửi toàn bộ lịch sử làm prompt dài dần:
# tốn token, chậm và model dễ bỏ sót quy tắc. Đếm hỏi lại vẫn dùng toàn bộ lịch sử.
MAX_HISTORY_TURNS = 8
REVISE_ADMIN_ONLY = (
    "Chỉ quản trị viên được sửa câu SQL. Bạn có thể duyệt, hủy, hoặc hỏi lại với phạm vi hẹp hơn "
    "(ví dụ rút ngắn khoảng thời gian)."
)
ERROR_MESSAGE = {
    "ACCESS_DENIED": "Truy vấn yêu cầu dữ liệu hoặc thao tác không được phép.",
    "COST_LIMIT": "Truy vấn vượt giới hạn dung lượng quét.",
    "INVALID_REQUEST": "Câu hỏi hoặc SQL chưa hợp lệ.",
    "INTERNAL_ERROR": "Chưa thể tạo bản xem trước.",
    "STALE_PLAN": "Bản xem trước đã thay đổi hoặc không còn chạy được.",
    "APPROVAL_REQUIRED": "Bạn cần xác nhận chạy phiên bản SQL này.",
}
APPROVAL_TTL = timedelta(minutes=15)
# Worker chạy lâu nhất khoảng 95 giây (gửi job 15 + chờ kết quả 65 + insight 15). Quá mốc này mà
# lượt vẫn "executing" thì coi như worker đã chết hoặc không lưu được kết quả và cho phục hồi.
EXECUTION_STALE = timedelta(seconds=150)
SAVE_ATTEMPTS = 3
SAVE_BACKOFF_SECONDS = 0.5
MAX_RECOVERIES = 3
_recovering: set[str] = set()
_background: set[asyncio.Task] = set()
MAX_CLARIFICATIONS = 2


class StaticSchemaRetriever:
    async def aretrieve(self, request: RetrievalRequest) -> RetrievalContext:
        cfg = settings()
        namespace = f"{cfg.bigquery_project}.{cfg.bigquery_dataset}"
        tables = tuple(
            TableContext(
                table_name=name,
                fq_name=f"{namespace}.{name}",
                business_name_vi="",
                description_vi="",
                partition_column="created_ym" if "created_ym" in columns else None,
                columns=tuple(
                    ColumnContext(column, "", "", "", (), None)
                    for column in sorted(columns)
                ),
                score=0.0,
            )
            for name, columns in sorted(PUBLIC_COLUMNS.items())
        )
        return RetrievalContext(
            tables,
            (),
            (),
            low_confidence=False,
            retriever_version="static-allowlist",
            latency_ms=0,
        )


@dataclass(frozen=True)
class Services:
    store: PreviewStore
    model: PreviewModel
    retriever: ContextRetriever
    warehouse: Callable[[], Warehouse]
    audit: Callable[[dict], None]
    # Mặc định không gọi mạng (test dựng Services 5 tham số); dependencies() truyền current_low_stock.
    low_stock: Callable[[], int] = lambda: DEFAULT_LOW_STOCK


def current_low_stock() -> int:
    """Ngưỡng "sắp hết hàng" Admin đang cấu hình; lỗi đọc thì dùng mặc định O-03 (review 11/12 P2)."""
    try:
        return load_runtime_policy().low_stock_threshold
    except Exception as exc:  # noqa: BLE001 - không để lỗi cấu hình chặn lượt hỏi
        logger.warning("Could not read low_stock_threshold: %s", type(exc).__name__)
        return DEFAULT_LOW_STOCK


_EMBEDDER_CACHE: dict[tuple[str, str, str], CachedEmbedder] = {}


def _shared_embedder(base_url: str, model: str, api_key: str) -> CachedEmbedder:
    cache_key = (base_url, model, api_key)
    embedder = _EMBEDDER_CACHE.get(cache_key)
    if embedder is None:
        embedder = CachedEmbedder(
            OpenAIEmbedder(base_url, model, api_key, timeout=20),
            max_items=512,
        )
        _EMBEDDER_CACHE[cache_key] = embedder
    return embedder


def build_retriever() -> ContextRetriever:
    cfg = settings()
    service_key = cfg.supabase_service_role_key.get_secret_value()
    if cfg.supabase_url and service_key:
        store = SupabaseRagStore(cfg.supabase_url, service_key, timeout=15)
        embed_key = cfg.embedding_key()
        embedder = (
            _shared_embedder(cfg.embedding_base_url, cfg.embedding_model, embed_key)
            if embed_key
            else None
        )
        return RagContextRetriever(
            store=store,
            embedder=embedder,
            namespace=f"{cfg.bigquery_project}.{cfg.bigquery_dataset}",
            schema_mode="full",
            examples=3 if embedder is not None else 0,
            min_table_score=cfg.rag_min_table_score,
            min_example_score=cfg.rag_min_example_score,
        )
    return StaticSchemaRetriever()


def dependencies() -> Services:
    return Services(
        PreviewStore(),
        PreviewModel(),
        build_retriever(),
        Warehouse.configured,
        write_audit,
        current_low_stock,
    )


class PlanBody(BaseModel):
    model_config = ConfigDict(extra="forbid")
    question: Annotated[
        str, StringConstraints(strip_whitespace=True, min_length=1, max_length=2000)
    ]
    conversation_id: UUID | None = None


class ExecuteBody(BaseModel):
    model_config = ConfigDict(extra="forbid")
    query_id: UUID
    version: Annotated[int, Field(strict=True, ge=1)]
    approved: StrictBool


class CancelBody(BaseModel):
    model_config = ConfigDict(extra="forbid")
    version: Annotated[int, Field(strict=True, ge=1)]


class ReviseBody(BaseModel):
    model_config = ConfigDict(extra="forbid")
    version: Annotated[int, Field(strict=True, ge=1)]
    sql: Annotated[
        str, StringConstraints(strip_whitespace=True, min_length=1, max_length=10000)
    ]


class FeedbackBody(BaseModel):
    model_config = ConfigDict(extra="forbid")
    query_id: UUID
    rating: Literal["up", "down"]


class PlanState(TypedDict, total=False):
    outcome: Snapshot
    standalone_question: str
    context: str
    examples: tuple[FewShotExample, ...]
    sql: str
    repair_hint: str
    hidden: set[str]


def failure(status: str, code: str, message: str | None = None) -> Snapshot:
    text = message.strip()[:500] if isinstance(message, str) and message.strip() else ERROR_MESSAGE[code]
    return {"status": status, "error": {"code": code, "message": text}}


def consecutive_clarifications(history: list[Snapshot]) -> int:
    count = 0
    for turn in reversed(history):
        if turn.get("status") == "clarification":
            count += 1
        else:
            break
    return count


def public_snapshot(snapshot: Snapshot) -> Snapshot:
    return {key: value for key, value in snapshot.items() if not key.startswith("_")}


def approval_expires_at() -> str:
    return (datetime.now(UTC) + APPROVAL_TTL).isoformat()


def approval_expired(snapshot: Snapshot) -> bool:
    if snapshot["status"] != "awaiting_approval":
        return False
    if "_approval_expires_at" in snapshot:
        expiry = datetime.fromisoformat(snapshot["_approval_expires_at"])
    else:
        expiry = datetime.fromisoformat(snapshot["_created_at"]) + APPROVAL_TTL
    return datetime.now(UTC) >= expiry


def drop_empty_rows(rows: list[dict]) -> list[dict]:
    """Dòng toàn null (SUM/MAX trên kỳ không có dữ liệu) nghĩa là không có dữ liệu (E2E-38)."""
    return [row for row in rows if any(value is not None for value in row.values())]


async def process_execute(
    services: Services,
    running: Snapshot,
    user_id: str,
    approved: bool,
    recover: bool = False,
) -> None:
    metrics = list(running.get("_step_metrics") or [])

    def run():
        # Cùng job_id: lần phục hồi chỉ đọc lại kết quả job cũ, không chạy truy vấn lần hai.
        return services.warehouse().run(
            running["sql"],
            running["query_id"],
            user_id,
            approved,
            job_id=running["_job_id"],
            recover=recover,
            estimated_bytes=running.get("estimated_bytes"),
        )

    try:
        async with query_step(running["query_id"], "recover" if recover else "execute", metrics):
            result = await run_in_threadpool(run)
        match result["status"]:
            case "completed":
                rows = drop_empty_rows(result["rows"])
                columns = result["columns"]
                truncated = result["truncated"]
                chart_spec = build_chart_spec(
                    columns,
                    rows,
                    question=running["question"],
                    sql=running["sql"],
                )
                insight = fallback_insight(
                    columns,
                    rows,
                    truncated=truncated,
                    chart_spec=chart_spec,
                )
                if rows:
                    try:
                        async with query_step(running["query_id"], "insight", metrics):
                            candidate = await asyncio.wait_for(
                                services.model.summarize(
                                    running["question"],
                                    running["sql"],
                                    columns,
                                    rows,
                                    truncated,
                                ),
                                timeout=15,
                            )
                        if isinstance(candidate, str) and candidate.strip():
                            insight = candidate.strip()[:1000]
                    except Exception as exc:  # noqa: BLE001 - keep query result if insight fails
                        logger.warning("Insight synthesis failed: %s", type(exc).__name__)
                update = {
                    "status": "completed",
                    "_processed_bytes": result.get("processed_bytes"),
                    "result": {
                        "columns": columns,
                        "rows": rows,
                        "chart_spec": chart_spec,
                        "insight": insight,
                    },
                }
            case "awaiting_approval":
                update = {
                    "status": "awaiting_approval",
                    "estimated_bytes": result["estimated_bytes"],
                    "requires_approval": True,
                    "_approval_expires_at": approval_expires_at(),
                }
            case "blocked":
                update = failure("blocked", "COST_LIMIT", result.get("message"))
            case _:
                raise ValueError("Unexpected execution outcome")
    except (PolicyDenied, InvalidQuery) as exc:
        code = "ACCESS_DENIED" if isinstance(exc, PolicyDenied) else "INVALID_REQUEST"
        update = failure("blocked", code, message_for(getattr(exc, "kind", UNSUPPORTED)))
    except Exception as exc:  # noqa: BLE001 - publish failure for accepted background work
        if (recover or isinstance(exc, JobOutcomeUnknown)) and int(
            running.get("_recoveries", 0)
        ) < MAX_RECOVERIES:
            # Kể cả lần gửi đầu tiên: giữ SQL và quyết định duyệt để tra lại đúng job.
            logger.warning("Execution pending recovery: %s", type(exc).__name__)
            return
        logger.warning("Execution failed: %s", type(exc).__name__)
        update = failure("failed", "INTERNAL_ERROR")
        update["error"]["message"] = "Chưa thể thực thi truy vấn."

    final = {**running, **update, "_step_metrics": metrics}
    if final["status"] in {"blocked", "failed"}:
        final.pop("sql", None)
        final.pop("requires_approval", None)
    for attempt in range(SAVE_ATTEMPTS):
        try:
            await services.store.transition(user_id, running, final)
            return
        except HTTPException as exc:
            if attempt == SAVE_ATTEMPTS - 1:
                # Lượt còn "executing"; lần đọc sau quá EXECUTION_STALE sẽ phục hồi theo job_id.
                logger.error("Could not save execution result: %s", type(exc).__name__)
            else:
                await asyncio.sleep(SAVE_BACKOFF_SECONDS * 2**attempt)


def execution_stalled(snapshot: Snapshot, now: datetime | None = None) -> bool:
    if snapshot.get("status") != "executing" or not snapshot.get("_job_id"):
        return False
    started = snapshot.get("_executing_at") or snapshot.get("_created_at")
    if not started:
        return False
    return (now or datetime.now(UTC)) - datetime.fromisoformat(started) >= EXECUTION_STALE


async def recover_execution(services: Services, user_id: str, stalled: Snapshot) -> None:
    """Nhận lại lượt kẹt "executing" rồi chạy lại worker với cùng job_id (P1 review 11/12).

    transition so khớp cả _executing_at nên chỉ một tiến trình nhận được lượt này.
    """
    claimed = {
        **stalled,
        "_executing_at": datetime.now(UTC).isoformat(),
        "_recoveries": int(stalled.get("_recoveries", 0)) + 1,
    }
    if not await services.store.transition(user_id, stalled, claimed):
        return
    logger.warning("Recovering stalled execution %s", stalled["query_id"])
    approved = bool(stalled.get("_approved", stalled.get("requires_approval")))
    await process_execute(services, claimed, user_id, approved, recover=True)


def schedule_recovery(services: Services, user_id: str, snapshot: Snapshot) -> None:
    query_id = snapshot.get("query_id")
    if not query_id or query_id in _recovering or not execution_stalled(snapshot):
        return
    _recovering.add(query_id)

    async def runner() -> None:
        try:
            await recover_execution(services, user_id, snapshot)
        except Exception as exc:  # noqa: BLE001 - lần đọc sau thử lại
            logger.error("Execution recovery failed: %s", type(exc).__name__)
        finally:
            _recovering.discard(query_id)

    task = asyncio.create_task(runner())
    _background.add(task)
    task.add_done_callback(_background.discard)


async def process_revise(
    services: Services, revising: Snapshot, user: dict, sql: str
) -> None:
    metrics = list(revising.get("_step_metrics") or [])
    try:
        async with query_step(revising["query_id"], "revise", metrics):
            warehouse = await run_in_threadpool(services.warehouse)
            verdict = await run_in_threadpool(
                warehouse.preview, sql, revising["query_id"], user["id"]
            )
        if verdict.error_code:
            update = failure("blocked", verdict.error_code, verdict.message)
        else:
            update = {
                "status": verdict.status,
                "sql": verdict.sql,
                "version": revising["version"],
                "estimated_bytes": verdict.estimated_bytes,
                "requires_approval": verdict.status == "awaiting_approval",
            }
            if update["requires_approval"]:
                update["_approval_expires_at"] = approval_expires_at()
    except Exception as exc:  # noqa: BLE001 - publish failure for accepted background work
        logger.warning("SQL revision failed: %s", type(exc).__name__)
        update = failure("failed", "INTERNAL_ERROR")

    final = {**revising, **update, "_step_metrics": metrics}
    if final["status"] in {"blocked", "failed"}:
        final.pop("sql", None)
        final.pop("estimated_bytes", None)
        final.pop("requires_approval", None)
        final.pop("_approval_expires_at", None)
    for attempt in range(2):
        try:
            await services.store.transition(user["id"], revising, final)
            return
        except HTTPException as exc:
            if attempt:
                logger.error("Could not save revision result: %s", type(exc).__name__)


_ADDRESSING_START = re.compile(
    r"^(?:bạn\s+(?:muốn|có\s+muốn|cần)|anh\s*/\s*chị\s+(?:muốn|có\s+muốn|cần)"
    r"|vui\s+lòng\s+cho\s+biết)(?!\w)",
    re.IGNORECASE,
)
_ADDRESSING_ANYWHERE = re.compile(
    r"(?<!\w)(?:bạn|anh\s*/\s*chị|anh\s+chị)(?!\w)|(?<!\w)muốn\s.+\shay(?!\w)",
    re.IGNORECASE,
)


# Lớp chặn cố định sau planner (#36 BUG-01): model lúc hỏi lúc không, nên hai trường hợp
# US-05 AC1 (thiếu kỳ báo cáo) và US-06 AC2 ("bán chạy" chưa rõ tiêu chí) luôn hỏi lại.
_TIME_HINT = re.compile(
    r"\b(?:19|20)\d{2}\b|\bq[1-4]\b|tháng|quý|tuần|ngày|hôm nay|hôm qua|năm nay|năm ngoái"
    r"|năm trước|gần nhất|(?:đến|tới) nay|toàn bộ|toàn thời gian|lịch sử|mọi thời|hiện tại"
    r"|hiện nay|\bytd\b|\bmtd\b|all[- ]time"
)
_TRANSACTION_HINT = re.compile(
    r"doanh thu|doanh số|đơn hàng|số đơn|\bđơn\b|(?<!giá )bán|\bgmv\b|hoàn trả|\bhủy\b"
)
_SNAPSHOT_HINT = re.compile(r"tồn kho|hàng tồn|trong kho|sắp hết|còn hàng|hết hàng")
_BEST_SELLER_HINT = re.compile(r"bán chạy|bán tốt|bán nhiều nhất|top sản phẩm")
_CRITERION_HINT = re.compile(
    r"số lượng|doanh thu|doanh số|số đơn|lượt bán|giá trị|số sản phẩm|số món"
)
MISSING_PERIOD = (
    "Bạn muốn xem trong khoảng thời gian nào? Ví dụ: tháng này, quý 3/2025, "
    "năm 2025 hoặc từ trước đến nay."
)
MISSING_CRITERION = (
    "Bạn muốn xếp hạng bán chạy theo số lượng bán ra hay theo doanh thu thuần?"
)


_DELEGATE_HINT = re.compile(
    r"tùy|tuỳ|mặc định|gì cũng được|sao cũng được|bạn chọn|bạn quyết|bạn tự"
)


def user_wording(question: str, history: list[Snapshot]) -> str:
    """Join the user's own words of the current clarification chain."""
    texts = [question]
    for turn in reversed(history):
        if turn.get("status") != "clarification":
            break
        asked = turn.get("question")
        if isinstance(asked, str):
            texts.append(asked)
    return " ".join(reversed(texts))


_WRITE_HINT = re.compile(
    r"\b(xóa|xoá|sửa|cập nhật|chèn|thêm mới|insert|update|delete|drop|truncate|alter|"
    r"create|merge|grant)\b",
    re.IGNORECASE,
)


def denied_kind(reason: object, question: str) -> str:
    """Loại từ chối của planner; thiếu `reason` thì đoán theo lời người dùng."""
    if reason in (WRITE, SENSITIVE):
        return str(reason)
    return WRITE if _WRITE_HINT.search(question) else SENSITIVE


def missing_detail(standalone: str, wording: str | None = None) -> str | None:
    """Return a clarification when a question lacks a required detail.

    Tiêu chí "bán chạy" xét trên lời người dùng (`wording`) vì planner hay tự thêm
    "theo doanh thu" vào câu viết lại. Kỳ báo cáo xét trên câu viết lại vì câu đó đã
    gộp ngữ cảnh các lượt trước (ví dụ "còn theo danh mục thì sao?").
    """
    said = (wording if wording is not None else standalone).lower()
    if _DELEGATE_HINT.search(said):
        return None
    if _BEST_SELLER_HINT.search(said) and not _CRITERION_HINT.search(said):
        return MISSING_CRITERION
    lower = standalone.lower()
    if (
        _TRANSACTION_HINT.search(lower)
        and not _SNAPSHOT_HINT.search(lower)
        and not _TIME_HINT.search(lower)
    ):
        return MISSING_PERIOD
    return None


def is_question_to_user(text: str) -> bool:
    """Câu hỏi ngược cho người dùng, khác với câu hỏi độc lập để sinh SQL.

    "Doanh thu quý 3/2025 là bao nhiêu?" là câu hỏi độc lập hợp lệ nên chỉ dấu "?"
    là chưa đủ; cần xưng hô với người dùng hoặc lựa chọn kiểu "muốn ... hay ...".
    """
    stripped = text.strip()
    if _ADDRESSING_START.match(stripped):
        return True
    return stripped.endswith("?") and _ADDRESSING_ANYWHERE.search(stripped) is not None


async def process_plan(
    services: Services, snapshot: Snapshot, user: dict, history: list[Snapshot]
) -> None:
    handed_to_warehouse = False
    metrics: list[dict] = []
    repair_attempts = 0
    seen: set[tuple] = set()

    async def publish(update: Snapshot) -> None:
        await services.store.save(
            user["id"], {**snapshot, **update, "_step_metrics": metrics.copy()}
        )

    @query_step(snapshot["query_id"], "planner", metrics)
    async def understand(state: PlanState) -> PlanState:
        previous = []
        for turn in history:
            item = {
                key: turn[key]
                for key in ("question", "clarification_question")
                if key in turn
            }
            insight = (turn.get("result") or {}).get("insight")
            if isinstance(insight, str) and insight.strip():
                item["insight"] = insight.strip()[:300]
            if item:
                previous.append(item)
        can_clarify = consecutive_clarifications(history) < MAX_CLARIFICATIONS
        decision = await services.model.plan(
            snapshot["question"], previous[-MAX_HISTORY_TURNS:], can_clarify
        )
        if decision.get("denied") is True:
            raise PolicyDenied(
                "Question asks for a restricted action or source",
                denied_kind(decision.get("reason"), snapshot["question"]),
            )
        if decision.get("out_of_scope") is True:
            return {"outcome": failure("blocked", "INVALID_REQUEST", message_for(OUT_OF_SCOPE))}
        summary = decision.get("summary")
        clarification = decision.get("clarification")
        if not (isinstance(clarification, str) and clarification.strip()):
            asked = decision.get("question")
            if isinstance(asked, str) and is_question_to_user(asked):
                clarification = asked  # Model put its follow-up under the wrong key.
        if isinstance(clarification, str) and clarification.strip():
            if can_clarify:
                return {
                    "outcome": {
                        "status": "clarification",
                        "clarification_question": clarification.strip()[:500],
                    }
                }
            return {"outcome": failure("blocked", "INVALID_REQUEST", clarification)}
        if isinstance(summary, str) and summary.strip():
            return {"outcome": failure("blocked", "INVALID_REQUEST", summary)}
        question = decision.get("question")
        if (
            not isinstance(question, str)
            or not question.strip()
            or len(question) > 4000
        ):
            raise ValueError("Planner response missing standalone question")
        missing = (
            missing_detail(question, user_wording(snapshot["question"], history))
            if can_clarify
            else None
        )
        if missing is not None:
            return {
                "outcome": {"status": "clarification", "clarification_question": missing}
            }
        await publish({"status": "generating_sql"})
        return {"standalone_question": question.strip()}

    @query_step(snapshot["query_id"], "rag", metrics)
    async def retrieve(state: PlanState) -> PlanState:
        context = await services.retriever.aretrieve(
            RetrievalRequest(
                state["standalone_question"],
                user["role"],
                snapshot["conversation_id"],
            )
        )
        return {
            "context": context.to_prompt_block(include_examples=False),
            "examples": context.examples,
        }

    @query_step(snapshot["query_id"], "sql_generation", metrics)
    async def generate(state: PlanState) -> PlanState:
        threshold = await run_in_threadpool(services.low_stock)
        context = (
            f"{state['context']}\nlow_stock_threshold = {threshold}: sắp hết hàng là tồn "
            f"kho dưới {threshold} đơn vị (Admin cấu hình)."
        )
        return {
            "sql": await services.model.sql(
                state["standalone_question"], context, examples=state["examples"]
            ),
            "context": context,
        }

    def exhausted() -> PlanState:
        return {"outcome": failure("blocked", "INVALID_REQUEST", message_for(UNSUPPORTED))}

    @query_step(snapshot["query_id"], "sql_repair", metrics)
    async def repair_sql(state: PlanState) -> PlanState:
        nonlocal repair_attempts
        repair_attempts += 1
        sql = await services.model.repair_sql(
            state["standalone_question"], state["context"], state["sql"],
            state["repair_hint"], state["hidden"], examples=state["examples"],
        )
        if sql_key(sql) in seen:
            return exhausted()
        return {"sql": sql}

    @query_step(snapshot["query_id"], "estimate", metrics)
    async def estimate(state: PlanState) -> PlanState:
        nonlocal handed_to_warehouse
        warehouse = await run_in_threadpool(services.warehouse)
        handed_to_warehouse = True
        verdict = await run_in_threadpool(
            warehouse.preview, state["sql"], snapshot["query_id"], user["id"], generated=True
        )
        if verdict.error_code and getattr(verdict, "repair_hint", None):
            handed_to_warehouse = False
            hidden = hidden_names(warehouse.allowed_columns)
            preflight(state["sql"], hidden)
            if repair_attempts >= MAX_RETRIES:
                return exhausted()
            seen.add(sql_key(state["sql"]))
            return {"repair_hint": verdict.repair_hint, "hidden": hidden}
        if verdict.error_code:
            return {"outcome": failure("blocked", verdict.error_code, verdict.message)}
        preview = {
            "_standalone_question": state["standalone_question"],
            "status": verdict.status,
            "sql": verdict.sql,
            "version": 1,
            "estimated_bytes": verdict.estimated_bytes,
            "requires_approval": verdict.status == "awaiting_approval",
        }
        if preview["requires_approval"]:
            preview["_approval_expires_at"] = approval_expires_at()
        return {"outcome": preview}

    graph = StateGraph(PlanState)
    graph.add_node("understand", understand)
    graph.add_node("retrieve", retrieve)
    graph.add_node("generate", generate)
    graph.add_node("estimate", estimate)
    graph.add_node("repair_sql", repair_sql)
    graph.add_edge(START, "understand")
    graph.add_conditional_edges(
        "understand",
        lambda state: "done" if "outcome" in state else "retrieve",
        {"done": END, "retrieve": "retrieve"},
    )
    graph.add_edge("retrieve", "generate")
    graph.add_edge("generate", "estimate")
    graph.add_conditional_edges(
        "estimate", lambda state: END if "outcome" in state else "repair_sql",
        [END, "repair_sql"],
    )
    graph.add_conditional_edges(
        "repair_sql", lambda state: END if "outcome" in state else "estimate",
        [END, "estimate"],
    )
    try:
        async with asyncio.timeout(120):
            result = await graph.compile().ainvoke({})
        outcome = result["outcome"]
    except PolicyDenied as exc:
        outcome = failure("blocked", "ACCESS_DENIED", message_for(exc.kind))
    except Exception as exc:  # noqa: BLE001 - finalize accepted background work
        logger.warning("Preview processing failed: %s", type(exc).__name__)
        outcome = failure("failed", "INTERNAL_ERROR")
    outcome["_repair_attempts"] = repair_attempts
    logger.info("query_id=%s repair_attempts=%d status=%s",
                snapshot["query_id"], repair_attempts, outcome["status"])
    if not handed_to_warehouse and outcome["status"] in {"blocked", "failed"}:
        try:
            await run_in_threadpool(
                services.audit,
                {
                    "query_id": snapshot["query_id"],
                    "user_id": user["id"],
                    "status": outcome["status"],
                    "error_code": outcome["error"]["code"],
                },
            )
        except Exception as exc:  # noqa: BLE001 - publish the outcome despite audit failure
            logger.error("Preview audit failed: %s", type(exc).__name__)
    try:
        await publish(outcome)
    except HTTPException as exc:
        logger.error("Preview persistence failed: %s", type(exc).__name__)


def query_router(current_user: Callable) -> APIRouter:
    router = APIRouter(prefix="/api/v1/query")
    user_dependency = Depends(current_user)

    async def get_owned(services: Services, user: dict, qid: str) -> Snapshot:
        try:
            normalized_id = str(UUID(qid))
        except ValueError as exc:
            raise HTTPException(404, "Không tìm thấy truy vấn.") from exc
        snapshot = await services.store.get(user["id"], normalized_id)
        if snapshot is None:
            raise HTTPException(404, "Không tìm thấy truy vấn.")
        if approval_expired(snapshot):
            cancelled = {**snapshot, "status": "cancelled"}
            if await services.store.transition(user["id"], snapshot, cancelled):
                return cancelled
            snapshot = await services.store.get(user["id"], normalized_id)
            if snapshot is None:
                raise HTTPException(404, "Không tìm thấy truy vấn.")
        return snapshot

    @router.post("/plan", status_code=202)
    async def start_plan(
        body: PlanBody,
        tasks: BackgroundTasks,
        user: Annotated[dict, user_dependency],
        services: Annotated[Services, Depends(dependencies)],
    ):
        conversation = str(body.conversation_id or uuid4())
        history = (
            await services.store.history(user["id"], conversation)
            if body.conversation_id
            else []
        )
        if body.conversation_id and not history:
            raise HTTPException(404, "Không tìm thấy hội thoại.")
        receipt = {
            "query_id": str(uuid4()),
            "conversation_id": conversation,
            "status": "analyzing",
        }
        snapshot = {**receipt, "question": body.question}
        await services.store.create(user["id"], snapshot)
        tasks.add_task(process_plan, services, snapshot, user, history)
        return receipt

    @router.post("/execute", status_code=202)
    async def execute(
        body: ExecuteBody,
        tasks: BackgroundTasks,
        user: Annotated[dict, user_dependency],
        services: Annotated[Services, Depends(dependencies)],
    ):
        for _ in range(2):
            current = await get_owned(services, user, str(body.query_id))
            if current.get("version") != body.version:
                break
            status = current["status"]
            if status == "executing":
                schedule_recovery(services, user["id"], current)
                return JSONResponse(public_snapshot(current), status_code=202)
            if status == "completed" or (
                status in {"blocked", "failed"} and current.get("_job_id")
            ):
                return JSONResponse(public_snapshot(current))
            if status not in {"ready", "awaiting_approval"}:
                break
            if status == "awaiting_approval" and not body.approved:
                return JSONResponse(
                    {"error": failure("blocked", "APPROVAL_REQUIRED")["error"]},
                    status_code=409,
                )
            running = {
                **current,
                "status": "executing",
                "_job_id": f"qp_{body.query_id}_v{body.version}",
                "_executing_at": datetime.now(UTC).isoformat(),
                "_approved": status == "awaiting_approval",
            }
            if await services.store.transition(user["id"], current, running):
                tasks.add_task(
                    process_execute,
                    services,
                    running,
                    user["id"],
                    status == "awaiting_approval",
                )
                return public_snapshot(running)
        return JSONResponse(
            {"error": failure("blocked", "STALE_PLAN")["error"]}, status_code=409
        )

    @router.post("/{query_id}/cancel")
    async def cancel(
        query_id: str,
        body: CancelBody,
        user: Annotated[dict, user_dependency],
        services: Annotated[Services, Depends(dependencies)],
    ):
        for _ in range(2):
            current = await get_owned(services, user, query_id)
            if (
                current.get("status") not in {"ready", "awaiting_approval"}
                or current.get("version") != body.version
            ):
                break
            cancelled = {
                key: value
                for key, value in current.items()
                if key not in {"requires_approval", "_approval_expires_at"}
            }
            cancelled["status"] = "cancelled"
            if await services.store.transition(user["id"], current, cancelled):
                try:
                    await run_in_threadpool(
                        services.audit,
                        {
                            "query_id": current["query_id"],
                            "user_id": user["id"],
                            "status": "cancelled",
                        },
                    )
                except Exception as exc:  # noqa: BLE001 - cancel already persisted
                    logger.error("Cancel audit failed: %s", type(exc).__name__)
                return public_snapshot(cancelled)
        return JSONResponse(
            {"error": failure("blocked", "STALE_PLAN")["error"]}, status_code=409
        )

    @router.post("/{query_id}/revise", status_code=202)
    async def revise(
        query_id: str,
        body: ReviseBody,
        tasks: BackgroundTasks,
        user: Annotated[dict, user_dependency],
        services: Annotated[Services, Depends(dependencies)],
    ):
        # Chỉ Admin được sửa SQL (quyết định 11/12/2026). SQL sửa vẫn qua sql_policy và dry-run,
        # nhưng Analyst chỉ duyệt hoặc hủy đúng câu do hệ thống sinh.
        if user.get("role") != "admin":
            raise HTTPException(403, REVISE_ADMIN_ONLY)
        for _ in range(2):
            current = await get_owned(services, user, query_id)
            if (
                current.get("status") not in {"ready", "awaiting_approval"}
                or current.get("version") != body.version
            ):
                break
            revising = {
                key: value
                for key, value in current.items()
                if key
                not in {
                    "sql",
                    "estimated_bytes",
                    "requires_approval",
                    "_approval_expires_at",
                    "_job_id",
                    "error",
                    "result",
                }
            }
            revising["status"] = "analyzing"
            revising["version"] = body.version + 1
            if await services.store.transition(user["id"], current, revising):
                tasks.add_task(process_revise, services, revising, user, body.sql)
                return public_snapshot(revising)
        return JSONResponse(
            {"error": failure("blocked", "STALE_PLAN")["error"]}, status_code=409
        )

    @router.get("/{query_id}")
    async def snapshot(
        query_id: str,
        user: Annotated[dict, user_dependency],
        services: Annotated[Services, Depends(dependencies)],
    ):
        current = await get_owned(services, user, query_id)
        schedule_recovery(services, user["id"], current)
        return public_snapshot(current)

    @router.get("/{query_id}/events")
    async def stream(
        query_id: str,
        request: Request,
        user: Annotated[dict, user_dependency],
        services: Annotated[Services, Depends(dependencies)],
    ):
        initial = await get_owned(services, user, query_id)
        schedule_recovery(services, user["id"], initial)

        async def events() -> AsyncIterator[str]:
            current = initial
            previous = None
            for attempt in range(180):
                if current != previous:
                    status = current["status"]
                    # api_spec: id tăng dần theo query. revision tăng ở mỗi lần lưu trạng thái
                    # (kể cả ready → awaiting_approval → executing lần hai), nên dùng làm id.
                    event_id = current.get("_revision") or {
                        "analyzing": 1,
                        "generating_sql": 2,
                        "executing": 4,
                    }.get(status, 5 if current.get("_job_id") else 3)
                    payload = json.dumps(public_snapshot(current), ensure_ascii=False)
                    yield f"id: {event_id}\nevent: snapshot\ndata: {payload}\n\n"
                    previous = current
                    if status not in {"analyzing", "generating_sql", "executing"}:
                        return
                elif attempt % 40 == 0:
                    yield ": keep-alive\n\n"
                if await request.is_disconnected():
                    return
                await asyncio.sleep(0.5)
                try:
                    current = await get_owned(services, user, query_id)
                except HTTPException:
                    return

        return StreamingResponse(
            events(),
            media_type="text/event-stream",
            headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
        )

    return router


class FeedbackLimit:
    """Sliding window for positive feedback on the single-worker deployment."""

    MAX_LIKES = 5
    WINDOW_SECONDS = 60

    def __init__(self):
        self._lock = Lock()
        self._expiry: OrderedDict[str, deque[float]] = OrderedDict()

    def retry_after(self, user: str) -> int:
        with self._lock:
            now = monotonic()
            # Buckets are ordered by last accepted like. Drop inactive users first.
            while self._expiry and next(iter(self._expiry.values()))[-1] <= now:
                self._expiry.popitem(last=False)
            times = self._expiry.setdefault(user, deque())
            while times and times[0] <= now:
                times.popleft()
            if len(times) >= self.MAX_LIKES:
                return ceil(times[0] - now)
            times.append(now + self.WINDOW_SECONDS)
            self._expiry.move_to_end(user)
            return 0


feedback_limit = FeedbackLimit()


def chat_router(current_user: Callable) -> APIRouter:
    router = APIRouter(prefix="/api/v1")
    user_dependency = Depends(current_user)

    @router.get("/conversations")
    async def list_conversations(
        user: Annotated[dict, user_dependency],
        services: Annotated[Services, Depends(dependencies)],
    ):
        return {"items": await services.store.list_conversations(user["id"])}

    @router.get("/conversations/{conversation_id}")
    async def get_conversation(
        conversation_id: str,
        user: Annotated[dict, user_dependency],
        services: Annotated[Services, Depends(dependencies)],
    ):
        try:
            normalized_id = str(UUID(conversation_id))
        except ValueError as exc:
            raise HTTPException(404, "Không tìm thấy hội thoại.") from exc
        turns = await services.store.conversation_turns(user["id"], normalized_id)
        if not turns:
            raise HTTPException(404, "Không tìm thấy hội thoại.")
        resolved: list[Snapshot] = []
        for turn in turns:
            if approval_expired(turn):
                cancelled = {**turn, "status": "cancelled"}
                if await services.store.transition(user["id"], turn, cancelled):
                    turn = cancelled
                else:
                    refreshed = await services.store.get(user["id"], turn["query_id"])
                    if refreshed is not None:
                        turn = refreshed
            resolved.append(public_snapshot(turn))
        return {"id": normalized_id, "turns": resolved}

    @router.post("/feedback", status_code=204)
    async def feedback(
        body: FeedbackBody,
        tasks: BackgroundTasks,
        user: Annotated[dict, user_dependency],
        services: Annotated[Services, Depends(dependencies)],
    ):
        current = await services.store.get(user["id"], str(body.query_id))
        if current is None:
            raise HTTPException(404, "Không tìm thấy truy vấn.")
        if current.get("status") != "completed":
            return JSONResponse(
                {
                    "error": {
                        "code": "INVALID_REQUEST",
                        "message": "Chỉ có thể đánh giá truy vấn đã hoàn thành.",
                    }
                },
                status_code=422,
            )
        if body.rating == "up":
            delay = feedback_limit.retry_after(user["id"])
            if delay:
                return JSONResponse(
                    {"error": {
                        "code": "RATE_LIMITED",
                        "message": f"Bạn gửi lượt thích quá nhanh. Thử lại sau {delay} giây.",
                    }},
                    status_code=429,
                    headers={"Retry-After": str(delay)},
                )
        updated = {
            **current,
            "_feedback": {
                "rating": body.rating,
                "updated_at": datetime.now(UTC).isoformat(),
            },
        }
        if not await services.store.transition(user["id"], current, updated):
            raise HTTPException(409, "Phản hồi vừa thay đổi. Vui lòng tải lại.")
        if body.rating == "up" and updated.get("_standalone_question"):
            tasks.add_task(propose, updated, user["id"], services.retriever)
        return Response(status_code=204)

    return router
