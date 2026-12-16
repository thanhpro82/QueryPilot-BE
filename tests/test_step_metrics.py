import asyncio
import json
import logging

import httpx
import pytest

from querypilot.rag_retriever import OpenAIEmbedder
from querypilot.step_metrics import gateway_attempt, query_step, record_usage


@pytest.fixture(autouse=True)
def capture(caplog):
    caplog.set_level(logging.INFO, logger="uvicorn.error.querypilot")


def events(caplog):
    return [
        json.loads(r.getMessage())
        for r in caplog.records
        if r.name == "uvicorn.error.querypilot"
    ]


def test_parallel_steps_and_context_reset(caplog):
    async def timed(qid, tokens):
        async with query_step(qid, "planner"):
            gateway_attempt()
            await asyncio.sleep(0)
            record_usage(
                {
                    "prompt_tokens": tokens,
                    "completion_tokens": 0,
                    "prompt_tokens_details": {"cached_tokens": 0},
                    "secret": "PRIVATE",
                }
            )

    async def run():
        await asyncio.gather(timed("a", 5), timed("b", 12))
        gateway_attempt()
        async with query_step("c", "execute"):
            pass

    asyncio.run(run())
    rows = {event["query_id"]: event for event in events(caplog)}
    assert rows["a"]["prompt_tokens"] == 5
    assert rows["b"]["prompt_tokens"] == 12
    assert rows["b"]["cached_tokens"] == rows["a"]["completion_tokens"] == 0
    assert rows["c"]["gateway_calls"] == 0 and rows["c"]["prompt_tokens"] is None
    assert all(row["elapsed_ms"] >= 0 for row in rows.values())
    assert "PRIVATE" not in caplog.text


@pytest.mark.parametrize("error", [TimeoutError, asyncio.CancelledError])
def test_invalid_usage_and_failure_do_not_leak(caplog, error):
    async def run():
        async with query_step("q", "insight"):
            gateway_attempt()
            record_usage(
                {
                    "prompt_tokens": True,
                    "completion_tokens": -5,
                    "prompt_tokens_details": [],
                }
            )
            raise error("PRIVATE")

    with pytest.raises(error):
        asyncio.run(run())
    [row] = events(caplog)
    assert row["error_type"] == error.__name__
    assert (
        row["prompt_tokens"] is row["cached_tokens"] is row["completion_tokens"] is None
    )
    assert row["usage_calls"] == 0
    assert "PRIVATE" not in caplog.text


def test_embedding_batches_report_only_known_usage(caplog):
    def reply(request):
        return httpx.Response(
            200,
            json={
                "usage": {"prompt_tokens": 4},
                "data": [{"index": 0, "embedding": [1.0] * 1536}],
            },
        )

    async def run():
        embed = OpenAIEmbedder(
            "https://example.invalid",
            "test",
            "PRIVATE",
            batch=1,
            transport=httpx.MockTransport(reply),
        )
        async with query_step("q", "rag"):
            await embed.aembed(["PRIVATE", "PRIVATE"])
        await embed.aclose()

    asyncio.run(run())
    [row] = events(caplog)
    assert row["gateway_calls"] == row["usage_calls"] == 2
    assert row["prompt_tokens"] == 8
    assert row["cached_tokens"] is row["completion_tokens"] is None
    assert "PRIVATE" not in caplog.text
