from pathlib import Path

import pytest

from querypilot.config import Settings, settings
from querypilot.query_plan import StaticSchemaRetriever, build_retriever
from querypilot.rag_retriever import (
    BLOCKED_COLUMNS,
    RagContextRetriever,
    load_examples,
)
from querypilot.sql_policy import PolicyDenied, validate

ROOT = Path(__file__).resolve().parents[1]
SOURCE = "querypilot-data01.thelook_ecommerce_dw"


def test_all_curated_few_shot_examples_pass_sql_policy():
    examples = load_examples(ROOT / "seeds/few_shot_examples.json")
    assert len(examples) == 41
    for example in examples:
        validated = validate(example.sql_query)
        assert "SELECT" in validated


@pytest.mark.parametrize(("table", "column"), sorted(BLOCKED_COLUMNS))
def test_all_blocked_columns_are_denied_by_sql_policy(table: str, column: str):
    sql = f"SELECT {column} FROM `{SOURCE}.{table}`"
    with pytest.raises(PolicyDenied):
        validate(sql)


def test_build_retriever_uses_rag_when_supabase_configured(monkeypatch):
    monkeypatch.setenv("SUPABASE_URL", "https://example.supabase.co")
    monkeypatch.setenv("SUPABASE_SERVICE_ROLE_KEY", "service-role-key")
    monkeypatch.setenv("LLM_BASE_URL", "https://api.openai.com/v1")
    monkeypatch.setenv("EMBEDDING_BASE_URL", "https://api.openai.com/v1")
    monkeypatch.setenv("LLM_API_KEY", "sk-test-key")
    monkeypatch.delenv("EMBEDDING_API_KEY", raising=False)
    settings.cache_clear()
    try:
        retriever = build_retriever()
        assert isinstance(retriever, RagContextRetriever)
        assert retriever.schema_mode == "full"
        assert retriever.examples == 3
    finally:
        settings.cache_clear()


def test_embedding_key_not_leaked_across_different_hosts(monkeypatch):
    monkeypatch.setenv("SUPABASE_URL", "https://example.supabase.co")
    monkeypatch.setenv("SUPABASE_SERVICE_ROLE_KEY", "service-role-key")
    monkeypatch.setenv("LLM_BASE_URL", "https://codex.fosta.app/v1")
    monkeypatch.setenv("EMBEDDING_BASE_URL", "https://api.openai.com/v1")
    monkeypatch.setenv("LLM_API_KEY", "sk-fosta-secret")
    monkeypatch.delenv("EMBEDDING_API_KEY", raising=False)
    settings.cache_clear()
    try:
        assert settings().embedding_key() == ""
        retriever = build_retriever()
        assert isinstance(retriever, RagContextRetriever)
        assert retriever.schema_mode == "full"
        assert retriever.examples == 0
        assert retriever.embedder is None
    finally:
        settings.cache_clear()


def test_explicit_embedding_key_allowed_for_different_host(monkeypatch):
    monkeypatch.setenv("SUPABASE_URL", "https://example.supabase.co")
    monkeypatch.setenv("SUPABASE_SERVICE_ROLE_KEY", "service-role-key")
    monkeypatch.setenv("LLM_BASE_URL", "https://api.deepseek.com/v1")
    monkeypatch.setenv("EMBEDDING_BASE_URL", "https://api.openai.com/v1")
    monkeypatch.setenv("LLM_API_KEY", "sk-deepseek-secret")
    monkeypatch.setenv("EMBEDDING_API_KEY", "sk-openai-embed")
    settings.cache_clear()
    try:
        assert settings().embedding_key() == "sk-openai-embed"
        retriever = build_retriever()
        assert isinstance(retriever, RagContextRetriever)
        assert retriever.examples == 3
    finally:
        settings.cache_clear()


@pytest.mark.parametrize(
    "sql",
    [
        f"SELECT postal_code FROM `{SOURCE}.events` LIMIT 10",
        f"SELECT user_id, uri FROM `{SOURCE}.events` LIMIT 100",
        f"SELECT user_id FROM `{SOURCE}.events`",
        f"SELECT uri FROM `{SOURCE}.events` LIMIT 10",
        f"SELECT COUNT(*) FROM `{SOURCE}.events` GROUP BY user_id",
    ],
)
def test_events_pii_row_level_queries_are_denied(sql: str):
    with pytest.raises(PolicyDenied):
        validate(sql)


@pytest.mark.parametrize(
    "sql",
    [
        f"SELECT COUNT(DISTINCT user_id) AS users FROM `{SOURCE}.events`",
        f"SELECT uri, COUNT(DISTINCT session_id) AS sessions FROM `{SOURCE}.events` GROUP BY uri",
    ],
)
def test_events_grouped_aggregates_are_allowed(sql: str):
    assert "SELECT" in validate(sql)


def test_build_retriever_uses_schema_only_when_no_embedding_key(monkeypatch):
    monkeypatch.setenv("SUPABASE_URL", "https://example.supabase.co")
    monkeypatch.setenv("SUPABASE_SERVICE_ROLE_KEY", "service-role-key")
    monkeypatch.setenv("LLM_API_KEY", "")
    monkeypatch.setenv("EMBEDDING_API_KEY", "")
    settings.cache_clear()
    try:
        retriever = build_retriever()
        assert isinstance(retriever, RagContextRetriever)
        assert retriever.schema_mode == "full"
        assert retriever.examples == 0
    finally:
        settings.cache_clear()


def test_build_retriever_falls_back_to_static_without_supabase(monkeypatch):
    monkeypatch.setenv("SUPABASE_URL", "")
    monkeypatch.setenv("SUPABASE_SERVICE_ROLE_KEY", "")
    settings.cache_clear()
    try:
        retriever = build_retriever()
        assert isinstance(retriever, StaticSchemaRetriever)
    finally:
        settings.cache_clear()


def test_default_embedding_shares_fpt_gateway_key(monkeypatch):
    for name in ("EMBEDDING_BASE_URL", "EMBEDDING_MODEL", "EMBEDDING_API_KEY"):
        monkeypatch.delenv(name, raising=False)
    cfg = Settings(
        _env_file=None,
        llm_base_url="https://token-api.fpt.ai/v1",
        llm_api_key="sk-fpt-secret",
    )
    assert cfg.embedding_base_url == "https://token-api.fpt.ai/v1"
    assert cfg.embedding_model == "Alibaba:Qwen3.7-Text-Embedding"
    assert cfg.embedding_key() == "sk-fpt-secret"
