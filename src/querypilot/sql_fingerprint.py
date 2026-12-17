"""Stable BigQuery fingerprints for curated and feedback examples."""

import hashlib

import sqlglot


def fingerprint(sql: str) -> str:
    # Parse first. Folding whitespace or lowercasing raw SQL changes literals.
    tree = sqlglot.parse_one(sql, read="bigquery")
    normalized = tree.sql(dialect="bigquery", comments=False)
    return hashlib.sha256(normalized.encode()).hexdigest()
