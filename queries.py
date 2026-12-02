"""Compile a bounded retail analytics intent to a parameterized read-only query."""

from dataclasses import dataclass
from datetime import date

METRICS = {
    "revenue": "SUM(quantity * unit_price)",
    "units": "SUM(quantity)",
    "orders": "COUNT(DISTINCT invoice_no)",
}
DIMENSIONS = {
    "country": "country",
    "product": "stock_code",
    "month": "substr(invoice_date, 1, 7)",
}


@dataclass(frozen=True)
class Intent:
    metric: str
    dimension: str
    since: str | None = None
    country: str | None = None
    limit: int = 20


def compile_query(intent: Intent) -> tuple[str, tuple]:
    """Accept only schema-backed metrics and groups, and bind all filter values."""
    if intent.metric not in METRICS or intent.dimension not in DIMENSIONS:
        raise ValueError("unknown metric or grouping")
    if type(intent.limit) is not int or not 1 <= intent.limit <= 100:
        raise ValueError("limit must be an integer from 1 to 100")
    filters = ["quantity > 0", "unit_price >= 0"]
    parameters = []
    if intent.since is not None:
        if date.fromisoformat(intent.since).isoformat() != intent.since:
            raise ValueError("start date must be ISO YYYY-MM-DD")
        filters.append("invoice_date >= ?")
        parameters.append(intent.since)
    if intent.country is not None:
        filters.append("country = ?")
        parameters.append(intent.country)
    group = DIMENSIONS[intent.dimension]
    metric = METRICS[intent.metric]
    where_clause = " AND ".join(filters)
    sql = (
        f"SELECT {group} AS category, {metric} AS value FROM retail_lines "  # noqa: S608
        f"WHERE {where_clause} GROUP BY 1 ORDER BY value DESC, category ASC LIMIT ?"
    )
    return sql, (*parameters, intent.limit)
