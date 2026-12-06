import asyncio
import json
import logging
from collections.abc import AsyncIterator, Callable
from dataclasses import dataclass
from typing import Annotated, Literal, Protocol, TypedDict
from uuid import UUID, uuid4

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, Request
from fastapi.responses import StreamingResponse
from langgraph.graph import END, START, StateGraph
from pydantic import BaseModel, ConfigDict, StringConstraints
from starlette.concurrency import run_in_threadpool

from .config import settings
from .preview_model import PreviewModel
from .preview_store import PreviewStore, Snapshot
from .sql_policy import PUBLIC_COLUMNS, PolicyDenied
from .warehouse import Warehouse

logger = logging.getLogger(__name__)
ERROR_MESSAGE = {
    "ACCESS_DENIED": "Truy vấn yêu cầu dữ liệu hoặc thao tác không được phép.",
    "COST_LIMIT": "Truy vấn vượt giới hạn dung lượng quét.",
    "INVALID_REQUEST": "Câu hỏi hoặc SQL chưa hợp lệ.",
    "INTERNAL_ERROR": "Chưa thể tạo bản xem trước.",
}


@dataclass(frozen=True, slots=True)
class RetrievalRequest:
    question: str
    role: Literal["analyst", "admin"]
    conversation_id: str | None = None
    top_k_columns: int = 15
    top_k_examples: int = 3


class RetrievalContext(Protocol):
    def to_prompt_block(self) -> str: ...


class ContextRetriever(Protocol):
    async def aretrieve(self, request: RetrievalRequest) -> RetrievalContext: ...


@dataclass(frozen=True, slots=True)
class StaticContext:
    schema: str

    def to_prompt_block(self) -> str:
        return self.schema


class StaticSchemaRetriever:
    async def aretrieve(self, request: RetrievalRequest) -> RetrievalContext:
        cfg = settings()
        namespace = f"{cfg.bigquery_project}.{cfg.bigquery_dataset}"
        return StaticContext(
            "\n".join(
                f"`{namespace}.{name}`: {', '.join(sorted(columns))}"
                for name, columns in PUBLIC_COLUMNS.items()
            )
        )


def baseline() -> ContextRetriever:
    return StaticSchemaRetriever()


@dataclass(frozen=True)
class Services:
    store: PreviewStore
    model: PreviewModel
    retriever: ContextRetriever
    warehouse: Callable[[], Warehouse]


def dependencies() -> Services:
    return Services(PreviewStore(), PreviewModel(), baseline(), Warehouse.configured)


class PlanBody(BaseModel):
    model_config = ConfigDict(extra="forbid")
    question: Annotated[
        str, StringConstraints(strip_whitespace=True, min_length=1, max_length=2000)
    ]
    conversation_id: UUID | None = None


class PlanState(TypedDict, total=False):
    outcome: Snapshot
    standalone_question: str
    context: str
    sql: str


def failure(status: str, code: str) -> Snapshot:
    return {"status": status, "error": {"code": code, "message": ERROR_MESSAGE[code]}}


async def process_plan(
    services: Services, snapshot: Snapshot, user: dict, history: list[Snapshot]
) -> None:
    async def publish(update: Snapshot) -> None:
        await services.store.save(user["id"], {**snapshot, **update})

    async def understand(state: PlanState) -> PlanState:
        previous = [
            {
                key: turn[key]
                for key in ("question", "clarification_question")
                if key in turn
            }
            for turn in history
        ]
        can_clarify = not history or history[-1]["status"] != "clarification"
        decision = await services.model.plan(
            snapshot["question"], previous, can_clarify
        )
        clarification = decision.get("clarification")
        if isinstance(clarification, str) and clarification.strip():
            if can_clarify:
                return {
                    "outcome": {
                        "status": "clarification",
                        "clarification_question": clarification.strip()[:500],
                    }
                }
            return {"outcome": failure("blocked", "INVALID_REQUEST")}
        question = decision.get("question")
        if (
            not isinstance(question, str)
            or not question.strip()
            or len(question) > 4000
        ):
            raise ValueError("Planner response missing standalone question")
        await publish({"status": "generating_sql"})
        return {"standalone_question": question.strip()}

    async def retrieve(state: PlanState) -> PlanState:
        context = await services.retriever.aretrieve(
            RetrievalRequest(
                state["standalone_question"],
                user["role"],
                snapshot["conversation_id"],
            )
        )
        return {"context": context.to_prompt_block()}

    async def generate(state: PlanState) -> PlanState:
        return {
            "sql": await services.model.sql(
                state["standalone_question"], state["context"]
            )
        }

    async def estimate(state: PlanState) -> PlanState:
        def preview():
            return services.warehouse().preview(
                state["sql"], snapshot["query_id"], user["id"]
            )

        verdict = await run_in_threadpool(preview)
        if verdict.error_code:
            return {"outcome": failure("blocked", verdict.error_code)}
        return {
            "outcome": {
                "status": verdict.status,
                "sql": verdict.sql,
                "version": 1,
                "estimated_bytes": verdict.estimated_bytes,
                "requires_approval": verdict.status == "awaiting_approval",
            }
        }

    graph = StateGraph(PlanState)
    graph.add_node("understand", understand)
    graph.add_node("retrieve", retrieve)
    graph.add_node("generate", generate)
    graph.add_node("estimate", estimate)
    graph.add_edge(START, "understand")
    graph.add_conditional_edges(
        "understand",
        lambda state: "done" if "outcome" in state else "retrieve",
        {"done": END, "retrieve": "retrieve"},
    )
    graph.add_edge("retrieve", "generate")
    graph.add_edge("generate", "estimate")
    graph.add_edge("estimate", END)
    try:
        async with asyncio.timeout(75):
            result = await graph.compile().ainvoke({})
        outcome = result["outcome"]
    except PolicyDenied:
        outcome = failure("blocked", "ACCESS_DENIED")
    except Exception as exc:  # noqa: BLE001 - finalize accepted background work
        logger.warning("Preview processing failed: %s", type(exc).__name__)
        outcome = failure("failed", "INTERNAL_ERROR")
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

    @router.get("/{query_id}")
    async def snapshot(
        query_id: str,
        user: Annotated[dict, user_dependency],
        services: Annotated[Services, Depends(dependencies)],
    ):
        return await get_owned(services, user, query_id)

    @router.get("/{query_id}/events")
    async def stream(
        query_id: str,
        request: Request,
        user: Annotated[dict, user_dependency],
        services: Annotated[Services, Depends(dependencies)],
    ):
        initial = await get_owned(services, user, query_id)

        async def events() -> AsyncIterator[str]:
            current = initial
            previous = None
            for attempt in range(180):
                if current != previous:
                    status = current["status"]
                    event_id = {"analyzing": 1, "generating_sql": 2}.get(status, 3)
                    yield f"id: {event_id}\nevent: snapshot\ndata: {json.dumps(current, ensure_ascii=False)}\n\n"
                    previous = current
                    if event_id == 3:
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
