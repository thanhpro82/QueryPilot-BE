"""Evidence for D-10 from the executed query and its complete result."""

from collections import Counter

import sqlglot
from sqlglot import exp
from sqlglot.errors import SqlglotError


def _projection(query: exp.Select, name: str) -> exp.Expression | None:
    matches = [item for item in query.selects if item.alias_or_name == name]
    return matches[0].unalias() if len(matches) == 1 else None


def _rank_source(query: exp.Select) -> exp.Select | None:
    # Only a direct rank filter is safe. A later join could multiply ranked rows.
    source = query.args.get("from_")
    if not source or any(
        query.args.get(k) for k in ("joins", "group", "unnests", "having")
    ):
        return None
    table = source.this
    if isinstance(table, exp.Subquery) and isinstance(table.this, exp.Select):
        return table.this
    if isinstance(table, exp.Table) and not table.db:
        for cte in query.ctes:
            if (
                not cte.alias_column_names
                and cte.alias == table.name
                and isinstance(cte.this, exp.Select)
            ):
                return cte.this
    return None


def top_n_overflow(sql: str, rows: list[dict], truncated: bool) -> bool | None:
    """True if ties push a partition past N. None means insufficient evidence."""
    if truncated or not rows or "rank" not in sql.lower():
        return None
    try:
        query = sqlglot.parse_one(sql, read="bigquery")
    except SqlglotError:
        return None
    if not isinstance(query, exp.Select):
        return None
    qualify = query.args.get("qualify")
    clause = qualify or query.args.get("where")
    if not clause or not isinstance(clause.this, exp.LTE):
        return None
    bound = clause.this.expression
    if not isinstance(bound, exp.Literal) or not bound.is_int:
        return None
    try:
        n = int(bound.name)
    except ValueError:
        return None
    source = query if qualify else _rank_source(query)
    if source is None or n < 1:
        return None
    window = clause.this.this
    if isinstance(window, exp.Column):
        window = _projection(source, window.name)
    elif not qualify:
        return None
    if not isinstance(window, exp.Window) or not isinstance(window.this, exp.Rank):
        return None
    if not window.args.get("order") or window.args.get("alias"):
        return None

    # RANK <= N yields at most N rows per partition unless the cutoff is tied.
    keys = []
    for part in window.args.get("partition_by") or []:
        if not isinstance(part, exp.Column):
            return None
        name = part.name
        for layer in [query] if qualify else [source, query]:
            if (
                len(layer.selects) == 1
                and isinstance(layer.selects[0], exp.Star)
                and not any(layer.selects[0].args.values())
            ):
                continue
            outputs = [
                item.alias_or_name
                for item in layer.selects
                if isinstance(item.unalias(), exp.Column)
                and item.unalias().name == name
            ]
            if len(outputs) != 1:
                return None
            name = outputs[0]
        keys.append(name)
    if not keys:
        return len(rows) > n
    try:
        counts = Counter(tuple(row[key] for key in keys) for row in rows)
    except (KeyError, TypeError):
        return None
    return any(count > n for count in counts.values())
