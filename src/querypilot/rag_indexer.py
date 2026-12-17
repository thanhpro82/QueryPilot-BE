"""Nạp dữ liệu vector vào Supabase và nhúng lại từng dòng theo docs/rag_design.md.

Chạy thử không ghi: python -m querypilot.rag_indexer --dry-run
Nạp thật sau khi đã chạy migrations/003_rag_vector_store.sql: python -m querypilot.rag_indexer
"""

from __future__ import annotations

import argparse
import asyncio
import uuid
from collections.abc import Sequence
from datetime import UTC, datetime
from pathlib import Path

from .rag_retriever import (
    CachedEmbedder,
    Embedder,
    ExampleRow,
    OpenAIEmbedder,
    SchemaRow,
    SupabaseRagStore,
    embedding_text,
    load_examples,
    load_schema_rows,
)
from .sql_fingerprint import fingerprint

ROOT = Path(__file__).resolve().parents[2]
SEED_NAMESPACE = uuid.UUID("6f1c2a4e-9d3b-5e7a-8c21-0b4d5e6f7a81")


def seed_id(kind: str, *parts: str | None) -> str:
    """UUID v5 ổn định cho dòng nạp, để chạy lại ghi đè đúng dòng cũ."""
    key = "\x1f".join([kind, *("" if p is None else p for p in parts)])
    return str(uuid.uuid5(SEED_NAMESPACE, key))


async def schema_payload(rows: Sequence[SchemaRow], embedder: Embedder) -> list[dict]:
    tables = {r.table_name: r for r in rows if r.column_name is None}
    vectors = await embedder.aembed(
        [embedding_text(r, tables[r.table_name]) for r in rows]
    )
    return [
        {
            "id": seed_id("schema", r.table_name, r.column_name),
            "table_name": r.table_name,
            "column_name": r.column_name,
            "data_type": r.data_type,
            "business_name_vi": r.business_name_vi,
            "description_vi": r.description_vi,
            "sample_values": [
                {"value": v, "label_vi": lbl} for v, lbl in r.sample_values
            ],
            "is_allowed": r.is_allowed,
            "embedding": SupabaseRagStore._vector_literal(vector),
        }
        for r, vector in zip(rows, vectors, strict=True)
    ]


async def example_payload(
    examples: Sequence[ExampleRow], embedder: Embedder
) -> list[dict]:
    vectors = await embedder.aembed([e.question_vi for e in examples])
    return [
        {
            "id": seed_id("example", e.id),
            "question_vi": e.question_vi,
            "sql_query": e.sql_query,
            "sql_hash": fingerprint(e.sql_query),
            "tables_used": list(e.tables_used),
            "difficulty": e.difficulty,
            "source": "curated",
            "is_verified": e.is_verified,
            "embedding": SupabaseRagStore._vector_literal(vector),
        }
        for e, vector in zip(examples, vectors, strict=True)
    ]


class SupabaseRagWriter(SupabaseRagStore):
    """Ghi vào hai bảng vector qua PostgREST bằng service role."""

    async def upsert(self, table: str, payload: list[dict]) -> None:
        await self._call(
            "POST",
            f"/{table}",
            params={"on_conflict": "id"},
            json=payload,
            headers={"Prefer": "resolution=merge-duplicates,return=minimal"},
        )

    async def select(self, table: str, params: dict[str, str]) -> list[dict]:
        return await self._call("GET", f"/{table}", params=params)

    async def update(self, table: str, row_id: str, values: dict) -> list[dict]:
        return await self._call(
            "PATCH",
            f"/{table}",
            params={"id": f"eq.{row_id}"},
            json=values,
            headers={"Prefer": "return=representation"},
        )


SCHEMA_FIELDS = "id,table_name,column_name,data_type,business_name_vi,description_vi,sample_values,is_allowed"


class SupabaseSchemaIndexer:
    """Cài đặt SchemaIndexer: nhúng lại đúng dòng Admin vừa sửa qua PATCH /admin/schema."""

    def __init__(self, writer: SupabaseRagWriter, embedder: Embedder):
        self.writer = writer
        self.embedder = embedder

    @staticmethod
    def _filter(schema_id: str) -> dict[str, str]:
        """Nhận id dạng api_spec như `orders.status` hoặc `orders`, hoặc UUID của dòng."""
        try:
            return {"id": f"eq.{uuid.UUID(schema_id)}"}
        except ValueError:
            table, _, column = schema_id.partition(".")
            return {
                "table_name": f"eq.{table}",
                "column_name": f"eq.{column}" if column else "is.null",
            }

    async def areindex(self, schema_id: str) -> None:
        found = await self.writer.select(
            "schema_metadata", {"select": SCHEMA_FIELDS, **self._filter(schema_id)}
        )
        if not found:
            raise LookupError(f"schema_metadata {schema_id} not found")
        row_id = str(found[0]["id"])
        row = SupabaseRagStore._row(found[0])
        table_row = row
        if row.column_name is not None:
            tables = await self.writer.select(
                "schema_metadata",
                {
                    "select": SCHEMA_FIELDS,
                    "table_name": f"eq.{row.table_name}",
                    "column_name": "is.null",
                },
            )
            if not tables:
                raise LookupError(f"Table row for {row.table_name} not found")
            table_row = SupabaseRagStore._row(tables[0])
        [vector] = await self.embedder.aembed([embedding_text(row, table_row)])
        await self.writer.update(
            "schema_metadata",
            row_id,
            {
                "embedding": SupabaseRagStore._vector_literal(vector),
                "updated_at": datetime.now(UTC).isoformat(),
            },
        )


async def seed(
    writer: SupabaseRagWriter,
    rows: Sequence[SchemaRow],
    examples: Sequence[ExampleRow],
    embedder: Embedder,
) -> dict[str, int]:
    schema = await schema_payload(rows, embedder)
    shots = await example_payload(examples, embedder)
    await writer.upsert("schema_metadata", schema)
    # sql_hash là duy nhất: SQL đã có ở mẫu khác (ví dụ từ phản hồi 👍) thì giữ quyết định
    # của Admin và bỏ qua dòng này, không để cả lượt nạp thất bại.
    owners = {
        r["sql_hash"]: str(r["id"])
        for r in await writer.select(
            "few_shot_examples",
            {
                "select": "id,sql_hash",
                "sql_hash": f"in.({','.join(s['sql_hash'] for s in shots)})",
            },
        )
    }
    for shot in shots:
        if owners.get(shot["sql_hash"], shot["id"]) != shot["id"]:
            print(
                f"Bỏ qua mẫu trùng SQL với {owners[shot['sql_hash']]}: {shot['question_vi']}"
            )
    shots = [s for s in shots if owners.get(s["sql_hash"], s["id"]) == s["id"]]
    await writer.upsert("few_shot_examples", shots)
    return {"schema_metadata": len(schema), "few_shot_examples": len(shots)}


async def main(dry_run: bool) -> None:
    from .config import settings

    cfg = settings()
    rows = load_schema_rows(ROOT / "seeds/schema_metadata.json")
    examples = load_examples(ROOT / "seeds/few_shot_examples.json")
    embedder = CachedEmbedder(
        OpenAIEmbedder(
            cfg.embedding_base_url, cfg.embedding_model, cfg.embedding_key()
        ),
        max_items=4096,
        disk_path=ROOT / "eval/.cache/embeddings.json",
    )
    tables = {r.table_name: r for r in rows if r.column_name is None}
    texts = [embedding_text(r, tables[r.table_name]) for r in rows]
    texts += [e.question_vi for e in examples]
    missing = sum(embedder._key(t) not in embedder._disk for t in texts)
    print(
        f"{len(rows)} dòng schema, {len(examples)} ví dụ mẫu, "
        f"{missing} văn bản chưa có embedding trong tệp đệm"
    )
    if dry_run:
        return
    if not cfg.supabase_url or not cfg.supabase_service_role_key.get_secret_value():
        raise SystemExit("Thiếu SUPABASE_URL hoặc SUPABASE_SERVICE_ROLE_KEY trong .env")
    writer = SupabaseRagWriter(
        cfg.supabase_url, cfg.supabase_service_role_key.get_secret_value(), timeout=30
    )
    counts = await seed(writer, rows, examples, embedder)
    print(
        f"Đã nạp {counts['schema_metadata']} dòng schema và {counts['few_shot_examples']} ví dụ mẫu"
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Nạp dữ liệu vector vào Supabase")
    parser.add_argument(
        "--dry-run", action="store_true", help="Chỉ đếm, không ghi Supabase"
    )
    asyncio.run(main(parser.parse_args().dry_run))
