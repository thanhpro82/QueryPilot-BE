"""Per-step runtime telemetry. No request bodies or generated content."""

import json
import logging
from collections.abc import AsyncIterator, Iterator
from contextlib import asynccontextmanager, contextmanager
from contextvars import ContextVar
from dataclasses import asdict, dataclass
from time import perf_counter
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, ValidationError


class StepMetric(BaseModel):
    model_config = ConfigDict(strict=True, allow_inf_nan=False)
    step: Literal[
        "planner",
        "rag",
        "sql_generation",
        "sql_repair",
        "estimate",
        "execute",
        "recover",
        "insight",
        "revise",
    ]
    elapsed_ms: float = Field(ge=0)
    gateway_calls: int = Field(ge=0)
    usage_calls: int = Field(ge=0)
    prompt_tokens: int | None = Field(ge=0)
    completion_tokens: int | None = Field(ge=0)
    cached_tokens: int | None = Field(ge=0)


def admin_metrics(raw: object) -> list[dict]:
    """Expose only known counters, even for older or malformed snapshots."""
    result = []
    if isinstance(raw, list):
        for row in raw:
            try:
                result.append(StepMetric.model_validate(row).model_dump())
            except ValidationError:
                continue
    return result


# Inherit Uvicorn's INFO handler without enabling verbose third-party loggers.
logger = logging.getLogger("uvicorn.error.querypilot")


@dataclass
class _Usage:
    gateway_calls: int = 0
    usage_calls: int = 0
    prompt_tokens: int | None = None
    completion_tokens: int | None = None
    cached_tokens: int | None = None


_current: ContextVar[_Usage | None] = ContextVar("query_step_usage", default=None)


@contextmanager
def capture_usage() -> Iterator[_Usage]:
    """Collect token counts outside the query graph, for offline evaluation."""
    usage = _Usage()
    token = _current.set(usage)
    try:
        yield usage
    finally:
        _current.reset(token)


def gateway_attempt() -> None:
    usage = _current.get()
    if usage is not None:
        usage.gateway_calls += 1


def _count(value: object) -> int | None:
    return value if type(value) is int and 0 <= value <= 2**63 - 1 else None


def record_usage(data: object) -> None:
    """Accumulate reported counts only. Cached tokens are part of prompt tokens."""
    usage = _current.get()
    if usage is None or not isinstance(data, dict):
        return
    prompt = _count(data.get("prompt_tokens"))
    completion = _count(data.get("completion_tokens"))
    if prompt is None and completion is None:
        return
    usage.usage_calls += 1
    if prompt is not None:
        usage.prompt_tokens = (usage.prompt_tokens or 0) + prompt
        details = data.get("prompt_tokens_details")
        if isinstance(details, dict):
            cached = _count(details.get("cached_tokens"))
            if cached is not None and cached <= prompt:
                usage.cached_tokens = (usage.cached_tokens or 0) + cached
    if completion is not None:
        usage.completion_tokens = (usage.completion_tokens or 0) + completion


@asynccontextmanager
async def query_step(
    query_id: str, step: str, metrics: list[dict] | None = None
) -> AsyncIterator[None]:
    usage = _Usage()
    token = _current.set(usage)
    start = perf_counter()
    error_type = None
    try:
        yield
    except BaseException as exc:
        error_type = type(exc).__name__
        raise
    finally:
        _current.reset(token)
        metric = {
            "step": step,
            "elapsed_ms": round((perf_counter() - start) * 1000, 2),
            **asdict(usage),
        }
        if metrics is not None:
            metrics.append(metric)
        logger.info(
            json.dumps(
                {
                    "event": "query_step",
                    "query_id": query_id,
                    "error_type": error_type,
                    **metric,
                }
            )
        )
