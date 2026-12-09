from pathlib import Path

import pytest

from querypilot.config import settings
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
    assert len(examples) == 28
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
