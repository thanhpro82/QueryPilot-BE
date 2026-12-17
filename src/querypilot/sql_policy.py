"""Read-only GoogleSQL subset for the reviewed TheLook sources."""

import re
from collections.abc import Collection, Mapping

from sqlglot import exp, parse
from sqlglot.errors import ParseError, SqlglotError
from sqlglot.optimizer.scope import Scope, traverse_scope

from .block_reasons import (
    DISABLED,
    EVENT_DETAIL,
    SENSITIVE,
    SENSITIVE_COLUMNS,
    UNSUPPORTED,
    WRITE,
)
from .config import settings

PUBLIC_COLUMNS = {
    "orders": {
        "order_id",
        "user_id",
        "status",
        "gender",
        "created_at",
        "created_ym",
        "returned_at",
        "shipped_at",
        "delivered_at",
        "num_of_item",
    },
    "order_items": {
        "id",
        "order_id",
        "user_id",
        "product_id",
        "inventory_item_id",
        "status",
        "created_at",
        "created_ym",
        "shipped_at",
        "delivered_at",
        "returned_at",
        "sale_price",
    },
    "products": {
        "id",
        "category",
        "name",
        "brand",
        "retail_price",
        "department",
        "sku",
        "distribution_center_id",
    },
    "inventory_items": {
        "id",
        "product_id",
        "created_at",
        "created_ym",
        "sold_at",
        "product_category",
        "product_name",
        "product_brand",
        "product_retail_price",
        "product_department",
        "product_sku",
        "product_distribution_center_id",
    },
    "distribution_centers": {
        "id",
        "name",
        "latitude",
        "longitude",
    },
    "users": {
        "id",
        "age",
        "gender",
        "state",
        "city",
        "country",
        "traffic_source",
        "created_at",
        "created_ym",
    },
    "events": {
        "id",
        "user_id",
        "sequence_number",
        "session_id",
        "created_at",
        "created_ym",
        "city",
        "state",
        "browser",
        "traffic_source",
        "uri",
        "event_type",
    },
}
NODES = {
    exp.Select,
    exp.From,
    exp.Table,
    exp.TableAlias,
    exp.Column,
    exp.Identifier,
    exp.Alias,
    exp.Join,
    exp.Where,
    exp.Having,
    exp.And,
    exp.Or,
    exp.EQ,
    exp.NEQ,
    exp.GT,
    exp.GTE,
    exp.LT,
    exp.LTE,
    exp.Between,
    exp.In,
    exp.Not,
    exp.Is,
    exp.Null,
    exp.Paren,
    exp.Add,
    exp.Sub,
    exp.Mul,
    exp.Div,
    exp.SafeDivide,
    exp.If,
    exp.Case,
    exp.Literal,
    exp.Group,
    exp.Order,
    exp.Ordered,
    exp.Limit,
    exp.Count,
    exp.CountIf,
    exp.Star,
    exp.Distinct,
    exp.Sum,
    exp.Avg,
    exp.Min,
    exp.Max,
    exp.Round,
    exp.CurrentDate,
    exp.Cast,
    exp.DataType,
    exp.DateAdd,
    exp.DateSub,
    exp.TimeToStr,
    exp.TsOrDsToDate,
    # Hàm ngày giờ thuần tính toán cho mốc tương đối (tháng này, 30 ngày qua...).
    exp.LastDay,
    exp.DateFromParts,
    exp.StrToDate,
    exp.CurrentTimestamp,
    exp.CurrentDatetime,
    exp.TsOrDsToTimestamp,
    exp.TimestampTrunc,
    exp.DatetimeTrunc,
    exp.TimestampAdd,
    exp.TimestampSub,
    exp.DatetimeAdd,
    exp.DatetimeSub,
    exp.Coalesce,
    exp.Format,
    exp.Datetime,
    exp.TsOrDsToDatetime,
    exp.Interval,
    # Hàm phân tích: so với kỳ trước, top N trong nhóm, gom theo tuần.
    exp.Lag,
    exp.Lead,
    exp.Qualify,
    exp.WeekStart,
    exp.Concat,
    exp.FirstValue,
    exp.LastValue,
    exp.Mod,
    exp.IntDiv,
    exp.Ceil,
    exp.Floor,
    exp.Abs,
    exp.DateFromUnixDate,
    exp.Nullif,
    exp.Date,
    exp.DateDiff,
    exp.DateTrunc,
    exp.Extract,
    exp.Timestamp,
    exp.TimestampDiff,
    exp.Var,
    exp.Window,
    exp.Rank,
    exp.DenseRank,
    exp.RowNumber,
    exp.Subquery,
    exp.With,
    exp.CTE,
}
COMPARISON_NODES = (
    exp.EQ,
    exp.NEQ,
    exp.GT,
    exp.GTE,
    exp.LT,
    exp.LTE,
    exp.In,
    exp.Between,
)
SAFE_CAST_TYPES = {
    exp.DataType.Type.BIGINT,
    exp.DataType.Type.INT,
    exp.DataType.Type.SMALLINT,
    exp.DataType.Type.TINYINT,
    exp.DataType.Type.DECIMAL,
    exp.DataType.Type.BIGDECIMAL,
    exp.DataType.Type.DOUBLE,
    exp.DataType.Type.FLOAT,
    exp.DataType.Type.DATE,
    exp.DataType.Type.TIMESTAMP,
    exp.DataType.Type.TIMESTAMPTZ,
    exp.DataType.Type.DATETIME,
    exp.DataType.Type.TIME,
    exp.DataType.Type.TEXT,
    exp.DataType.Type.VARCHAR,
}
ARITHMETIC_NODES = (exp.Add, exp.Sub, exp.Mul, exp.Div, exp.SafeDivide)
# Hàm ngày giờ: hằng số làm tham số (định dạng, múi giờ, đơn vị, khoảng) không phải số liệu xuất ra.
DATE_ARGUMENT_NODES = (
    exp.TimeToStr,
    exp.StrToDate,
    exp.DateTrunc,
    exp.TimestampTrunc,
    exp.DatetimeTrunc,
    exp.CurrentDate,
    exp.CurrentTimestamp,
    exp.CurrentDatetime,
    exp.Date,
    exp.Datetime,
    exp.Timestamp,
    exp.DateAdd,
    exp.DateSub,
    exp.TimestampAdd,
    exp.TimestampSub,
    exp.DatetimeAdd,
    exp.DatetimeSub,
    exp.Interval,
    exp.LastDay,
    exp.DateFromParts,
    exp.Extract,
    exp.DateDiff,
    exp.TimestampDiff,
    exp.TsOrDsToDate,
    exp.TsOrDsToTimestamp,
    exp.TsOrDsToDatetime,
    exp.WeekStart,
)


def is_policy_permitted(table: str, column: str | None = None) -> bool:
    """Bảng hoặc cột có nằm trong allowlist cố định của server hay không.

    PII và giá vốn không có trong PUBLIC_COLUMNS nên Admin không thể bật chúng.
    """
    columns = PUBLIC_COLUMNS.get(table)
    return columns is not None and (column is None or column in columns)


class PolicyDenied(ValueError):
    """SQL touches a source, column or operation outside the reviewed policy.

    `kind` chọn lời báo cho người dùng trong `block_reasons`; lý do tiếng Anh chỉ ghi log.
    """

    def __init__(self, reason: str, kind: str = UNSUPPORTED) -> None:
        super().__init__(reason)
        self.kind = kind


class InvalidQuery(ValueError):
    """The SQL parser could not produce a query."""


def _event_group_name(key: exp.Expression, select: exp.Select) -> str | None:
    """Resolve only direct columns within this single-source events scope."""
    projections = select.expressions
    if isinstance(key, exp.Column):
        if key.table:
            return key.name
        matches = [p for p in projections if p.alias_or_name.casefold() == key.name.casefold()]
        if not matches:
            return key.name
        if len(matches) != 1:
            return None
        projection = matches[0]
    elif isinstance(key, exp.Literal) and key.is_int:
        # Bound conversion even for a pathological integer literal.
        if len(key.this) > len(str(len(projections))):
            return None
        index = int(key.this)
        if not 1 <= index <= len(projections):
            return None
        projection = projections[index - 1]
    else:
        return None
    source = projection.unalias()
    return source.name if isinstance(source, exp.Column) else None


def _check_event_column(column: exp.Column, select: exp.Select) -> None:
    name = column.name
    parent = column.parent
    if isinstance(parent, exp.Distinct):
        parent = parent.parent
    if name in {"session_id", "id", "user_id"} and column.find_ancestor(exp.Count) is None:
        raise PolicyDenied("Event identifiers are count-only", EVENT_DETAIL)
    if (
        name == "created_at"
        and not isinstance(parent, (exp.Min, exp.Max, exp.Date, exp.DateTrunc, exp.Extract))
        and column.find_ancestor(exp.Where) is None
    ):
        raise PolicyDenied("Event timestamps require aggregation", EVENT_DETAIL)
    if name in {"city", "state", "uri"}:
        group = select.args.get("group")
        grouped = group and any(
            _event_group_name(key, select) == name
            for key in group.expressions
        )
        metric = any(item.find(exp.AggFunc) for item in select.expressions)
        filtering = column.find_ancestor(exp.Where) is not None  # WHERE state IS NOT NULL
        if not filtering and not (
            grouped
            and metric
            and isinstance(parent, (exp.Select, exp.Group, exp.Alias, exp.Ordered))
        ):
            raise PolicyDenied("Event geography requires grouped metrics", EVENT_DETAIL)


def _has_column(node: exp.Expression) -> bool:
    return node.find(exp.Column) is not None


def _is_label(value: exp.Literal, parent: exp.Expression | None) -> bool:
    """Nhãn chữ chia nhóm theo dữ liệu thật, không phải số liệu tự đặt.

    `CASE WHEN u.age < 25 THEN '18-24' ELSE '25+' END`, `IF(EXTRACT(QUARTER ...) = 1, 'Q1', ...)`,
    `CASE e.event_type WHEN 'home' THEN ...`, `COALESCE(u.traffic_source, 'Unknown')`.
    """
    if isinstance(parent, exp.If):
        case = parent.parent if isinstance(parent.parent, exp.Case) else None
        if parent.this is value:  # nhánh WHEN của CASE <cột> WHEN '<chữ>'
            return case is not None and case.this is not None and _has_column(case.this)
        return _has_column(parent.this) or (
            case is not None and case.this is not None and _has_column(case.this)
        )
    if isinstance(parent, exp.Case) and parent.args.get("default") is value:
        return _has_column(parent)
    if isinstance(parent, exp.Coalesce) and parent.this is not value:
        return _has_column(parent.this)
    if isinstance(parent, exp.Concat):  # CONCAT('W', <tuần>)
        return _has_column(parent)
    return False


SCALE_NODES = (exp.Div, exp.IntDiv, exp.Mod, exp.SafeDivide)


def _scaled_column_literal(value: exp.Literal, parent: exp.Expression | None) -> bool:
    """Hằng số trong phép tính trên cột thật: DIV(created_ym, 100), MOD(created_ym, 100),
    (tháng - 1) / 3 + 1 để ra quý, tỷ lệ * 100. Giới hạn hẹp để không dựng được số tùy ý:
    chỉ nhân 1 hoặc 100, chỉ chia cho số >= 1, chỉ cộng/trừ 1."""
    if parent is None or value.is_string:
        return False
    # COUNT(*) không chứa cột nhưng vẫn là số đo trên dữ liệu thật.
    if not _has_column(parent) and parent.find(exp.AggFunc) is None:
        return False
    try:
        number = float(value.to_py())  # 24.0 được sqlglot trả về dạng Decimal
    except (TypeError, ValueError):
        return False
    if isinstance(parent, exp.Mul):
        return number in (1, 100)
    if isinstance(parent, SCALE_NODES):
        return parent.this is not value and number >= 1
    if isinstance(parent, (exp.Add, exp.Sub)):
        return number in (0, 1)
    return False


def _allowed_projection_literal(
    value: exp.Literal, projection: exp.Expression
) -> bool:
    parent = value.parent
    if isinstance(parent, exp.Round) and parent.args.get("decimals") is value:
        return True
    if isinstance(parent, exp.DateTrunc) and parent.args.get("unit") is value:
        return True
    # COUNT(1) tương đương COUNT(*).
    if isinstance(parent, exp.Count) and parent.this is value:
        return True
    # Hằng số chỉ được phép khi cột kết quả vẫn lấy từ dữ liệu thật.
    if projection.find(exp.Column) is not None:
        # Điều kiện so sánh với cột: `u.age BETWEEN 18 AND 24`, `status IN ('Returned')`,
        # kể cả khi hằng số nằm trong CAST/hàm ngày: `DATE_TRUNC(...) = CAST('2025-07-01' AS DATE)`.
        holder = parent
        # Đi qua cả phép tính hằng: `TIMESTAMP_DIFF(...) <= 3 * 24 * 60 * 60`.
        while isinstance(
            holder, (exp.Cast, exp.Paren, *ARITHMETIC_NODES, *SCALE_NODES, *DATE_ARGUMENT_NODES)
        ):
            holder = holder.parent
        if isinstance(holder, COMPARISON_NODES) and _has_column(holder):
            return True
        if _scaled_column_literal(value, parent):
            return True
        # Tham số của hàm ngày giờ: '%Y-%m', 'UTC', INTERVAL 1 MONTH.
        if isinstance(parent, DATE_ARGUMENT_NODES):
            return True
        # COALESCE(<cột số>, 0) sau LEFT JOIN: chỉ số 0 làm giá trị thay thế.
        if (
            isinstance(parent, exp.Coalesce)
            and parent.this is not value
            and _has_column(parent.this)
            and not value.is_string
            and value.to_py() == 0
        ):
            return True
        # Độ lệch của LAG/LEAD: LAG(x, 1).
        if isinstance(parent, (exp.Lag, exp.Lead)) and parent.this is not value:
            return True
        if value.is_string and _is_label(value, parent):
            return True
        # Giá trị so khớp của CASE <cột> WHEN 1 THEN ...: là điều kiện, không phải kết quả.
        if (
            isinstance(parent, exp.If)
            and parent.this is value
            and isinstance(parent.parent, exp.Case)
            and parent.parent.this is not None
            and _has_column(parent.parent.this)
        ):
            return True
        # Số thứ tự nhỏ làm nhãn theo điều kiện trên cột: quý 1-4, bước phễu 1-4 (CASE không
        # nằm trong phép tổng hợp). Số lớn như 5000 vẫn bị chặn.
        if (
            not value.is_string
            and isinstance(parent, (exp.If, exp.Case))
            and value.find_ancestor(exp.AggFunc) is None
            and _is_label(value, parent)
            and float(value.to_py()).is_integer()
            and 0 <= float(value.to_py()) <= 12
        ):
            return True
        # CASE WHEN <điều kiện trên cột> THEN <cột> ELSE 0: chỉ số 0 làm giá trị thay thế.
        if (
            not value.is_string
            and value.to_py() == 0
            and (
                isinstance(parent, exp.Case) and parent.args.get("default") is value
                or isinstance(parent, exp.If) and parent.args.get("false") is value
            )
            and _has_column(parent)
        ):
            return True
    # Mốc lịch tính từ ngày hiện tại (ví dụ tháng hiện tại 202512): không phải số liệu kho.
    if (
        isinstance(parent, DATE_ARGUMENT_NODES)
        and projection.find(exp.CurrentDate, exp.CurrentTimestamp, exp.CurrentDatetime)
        is not None
        and all(
            isinstance(lit.parent, DATE_ARGUMENT_NODES)
            for lit in projection.find_all(exp.Literal)
        )
    ):
        return True
    if projection.find(exp.AggFunc) is None and projection.find(exp.Window) is None:
        return False
    if (
        isinstance(parent, COMPARISON_NODES)
        and value.find_ancestor(exp.AggFunc) is not None
    ):
        return True
    # COALESCE(SUM(...), 0): chỉ số 0 làm giá trị thay thế khi kỳ báo cáo chưa có dữ liệu,
    # không cho số tự đặt khác để tránh bịa kết quả.
    if (
        isinstance(parent, exp.Coalesce)
        and parent.this is not value
        and parent.this.find(exp.AggFunc) is not None
        and not value.is_string
        and value.to_py() == 0
    ):
        return True
    if value.is_string:
        return False
    if isinstance(parent, (*ARITHMETIC_NODES, *SCALE_NODES)):
        return _scaled_column_literal(value, parent)
    # SUM(CASE WHEN ... THEN 1 ELSE 0 END), SUM(CASE WHEN ... THEN x ELSE 0 END): chỉ 0 hoặc 1,
    # không cho ELSE 1000 làm lệch tổng.
    if isinstance(parent, (exp.If, exp.Case)) and value.find_ancestor(exp.AggFunc) is not None:
        return value.to_py() in (0, 1)
    return False


def _check_scope(
    scope: Scope, columns: Mapping[str, Collection[str]] = PUBLIC_COLUMNS
) -> None:
    select = scope.expression
    sources = {}
    tables: dict[str, str] = {}
    event_sources = set()
    cfg = settings()
    for alias, (_, source) in scope.selected_sources.items():
        if isinstance(source, Scope):
            sources[alias] = set(source.expression.named_selects)
            continue
        if (
            source.catalog
            and source.catalog != cfg.bigquery_project
            or source.db != cfg.bigquery_dataset
            or source.name not in columns
        ):
            kind = DISABLED if source.name in PUBLIC_COLUMNS else SENSITIVE
            raise PolicyDenied("Source is not authorized", kind)
        source.set("catalog", exp.to_identifier(cfg.bigquery_project, quoted=True))
        sources[alias] = set(columns[source.name])
        tables[alias] = source.name
        if source.name == "events":
            event_sources.add(alias)
    if not sources or (event_sources and len(sources) != 1):
        raise PolicyDenied("Unsupported sources")
    aliases = {alias.casefold() for alias in sources}
    column_names = {name.casefold() for names in sources.values() for name in names}
    if aliases.intersection(column_names):
        raise PolicyDenied("Range variables must not shadow column names")
    for projection in select.expressions:
        for value in projection.find_all(exp.Literal):
            if not _allowed_projection_literal(value, projection):
                raise PolicyDenied("Literal output is not an approved warehouse metric")
    for col in select.find_all(exp.Column):
        if col.find_ancestor(exp.Select) is not select:
            continue
        if (
            not col.table
            and col.name in select.named_selects
            and (
                (
                    isinstance(col.parent, exp.Ordered)
                    and col.parent.parent is select.args.get("order")
                )
                or col.parent is select.args.get("group")
                or col.find_ancestor(exp.Having) is select.args.get("having")
                and select.args.get("having") is not None
                or col.find_ancestor(exp.Order) is select.args.get("order")
                and select.args.get("order") is not None
                or col.find_ancestor(exp.Qualify) is select.args.get("qualify")
                and select.args.get("qualify") is not None
            )
        ):
            continue  # The projection defining the alias is checked separately.
        matches = [
            alias
            for alias, names in sources.items()
            if col.name in names and (not col.table or col.table == alias)
        ]
        if len(matches) != 1 or len(col.parts) > 2:
            kind = UNSUPPORTED if matches else _column_kind(col, tables)
            raise PolicyDenied("Unknown, restricted or ambiguous column", kind)
        if matches[0] in event_sources:
            _check_event_column(col, select)


def _column_kind(col: exp.Column, tables: Mapping[str, str]) -> str:
    """Cột không tìm thấy: QC-09 là dữ liệu nhạy cảm; cột công khai của chính bảng đó là do Admin
    tắt; còn lại là SQL sinh sai (cột bịa, sai bảng)."""
    if col.name.casefold() in SENSITIVE_COLUMNS:
        return SENSITIVE
    candidates = [tables[col.table]] if col.table in tables else list(tables.values())
    if any(col.name in PUBLIC_COLUMNS.get(table, ()) for table in candidates):
        return DISABLED
    return UNSUPPORTED


def checked_tree(
    sql: str, columns: Mapping[str, Collection[str]] | None = None
) -> exp.Select:
    try:
        statements = parse(sql, read="bigquery")
        if len(statements) != 1 or type(statements[0]) is not exp.Select:
            reads = all(isinstance(item, exp.Query) for item in statements if item is not None)
            raise PolicyDenied("Expected one SELECT", UNSUPPORTED if reads else WRITE)
        tree = statements[0]
        for node in tree.walk():
            if type(node) not in NODES:
                raise PolicyDenied("Unsupported expression")
            if isinstance(node, exp.DataType) and not (
                isinstance(node.parent, exp.Cast)
                and node.parent.args.get("to") is node
                and node.this in SAFE_CAST_TYPES
                and not node.args.get("nested")
                and not node.expressions
            ):
                raise PolicyDenied("Unsupported cast target")
            if isinstance(node, exp.Star) and type(node.parent) is not exp.Count:
                raise PolicyDenied("Wildcard projection")
            if isinstance(node, exp.TableAlias) and node.args.get("columns"):
                raise PolicyDenied("Column renaming lists are unsupported")
            if isinstance(node, exp.Join) and (
                node.args.get("using")
                or node.args.get("method")
                or not node.args.get("on")
            ):
                raise PolicyDenied("Joins require explicit checked ON predicates")
            if isinstance(node, exp.Table) and not isinstance(
                node.this, exp.Identifier
            ):
                raise PolicyDenied("Expected a named physical table or CTE")
            if isinstance(node, exp.With) and node.args.get("recursive"):
                raise PolicyDenied("Recursive CTEs are unsupported")
            if (
                isinstance(node, exp.Select)
                and node is not tree
                and not isinstance(node.parent, (exp.CTE, exp.Subquery))
            ):
                raise PolicyDenied("Only named CTEs or subqueries are supported")
            if isinstance(node, exp.Identifier) and not (
                re.fullmatch(r"[A-Za-z_][A-Za-z_0-9]*", node.name)
                or node.name == settings().bigquery_project
            ):
                raise PolicyDenied("Unsupported identifier")
        for scope in traverse_scope(tree):
            _check_scope(scope, PUBLIC_COLUMNS if columns is None else columns)
        return tree
    except ParseError as exc:
        raise InvalidQuery("Invalid GoogleSQL syntax") from exc
    except SqlglotError as exc:
        raise PolicyDenied("Invalid or ambiguous SQL") from exc


def validate(sql: str) -> str:
    return checked_tree(sql).sql(dialect="bigquery", comments=False)


def audit_denied_sql(sql: str) -> str | None:
    """SQL bị luật chặn, đã che như audit_sql, để Admin thấy câu nào bị chặn (#45).

    Lệnh ghi, nhiều câu lệnh vẫn được ghi (đã che literal và tên lạ); không đọc được thì None.
    """
    try:
        statements = [s for s in parse(sql, read="bigquery") if s is not None]
    except SqlglotError:
        return None
    if not statements:
        return None
    return ";\n".join(audit_sql(statement) for statement in statements)[:4000]


def audit_sql(tree: exp.Expression) -> str:
    # Retain known schema and operations. User-supplied literals and names can contain PII.
    known = set(PUBLIC_COLUMNS).union(
        *PUBLIC_COLUMNS.values(),
        {settings().bigquery_project, settings().bigquery_dataset},
    )

    def redact(node: exp.Expression) -> exp.Expression:
        if isinstance(node, exp.Literal):
            return exp.Placeholder()
        if isinstance(node, exp.Identifier) and node.name not in known:
            return exp.to_identifier("redacted")
        return node

    return tree.transform(redact).sql(dialect="bigquery", comments=False)
