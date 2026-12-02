"""Answer scoped retail analytics questions with reviewed SQL templates."""

import argparse
import json
import math
import re
import sqlite3
import time
from contextlib import closing
from pathlib import Path

from queries import DIMENSIONS, METRICS, Intent, compile_query

METRIC_ALIASES = {"revenue": "revenue", "sales": "revenue", "units": "units", "orders": "orders"}
GROUP_ALIASES = {"countries": "country", "products": "product", "months": "month"}
QUESTION = re.compile(
    r"(?:(?:show|list)\s+)?(?:top\s+(?P<limit>[0-9]{1,3})\s+)?"
    r"(?P<metric>revenue|sales|units|orders)\s+by\s+"
    r"(?P<group>countr(?:y|ies)|products?|months?)"
    r'(?:\s+in\s+"(?P<country>[^"\r\n]{1,100})")?'
    r"(?:\s+since\s+(?P<since>[0-9]{4}-[0-9]{2}-[0-9]{2}))?\??",
    re.IGNORECASE,
)
DEFINITIONS = {
    "revenue": "Gross positive line revenue in GBP before returns",
    "units": "Units on positive-quantity lines",
    "orders": "Distinct invoice numbers within each group",
}


def schema():
    return {
        "metrics": list(METRICS),
        "groupings": list(DIMENSIONS),
        "aliases": {**METRIC_ALIASES, **GROUP_ALIASES},
        "example": 'show top 10 revenue by product in "United Kingdom" since 2011-01-01',
    }


def parse(question):
    with_bounded_length = question.strip()
    if len(with_bounded_length) > 256:
        raise ValueError("question exceeds 256 characters")
    match = QUESTION.fullmatch(with_bounded_length)
    if not match:
        raise ValueError("unsupported question; see schema and example")
    values = match.groupdict()
    group = values["group"].casefold()
    return Intent(
        METRIC_ALIASES[values["metric"].casefold()],
        GROUP_ALIASES.get(group, group),
        since=values["since"],
        country=values["country"],
        limit=int(values["limit"]) if values["limit"] else 20,
    )


def answer(path, question):
    intent = parse(question)
    query, arguments = compile_query(intent)
    uri = path.resolve(strict=True).as_uri() + "?mode=ro"
    with closing(sqlite3.connect(uri, uri=True, timeout=2)) as connection:
        connection.execute("PRAGMA query_only = ON")
        cutoff = time.monotonic() + 5
        connection.set_progress_handler(lambda: int(time.monotonic() > cutoff), 1000)
        result = connection.execute(query, arguments).fetchall()
    if len(result) > intent.limit or any(
        not isinstance(category, str)
        or not isinstance(value, (float, int))
        or not math.isfinite(value)
        or value < 0
        for category, value in result
    ):
        raise ValueError("query result failed its output contract")
    return {
        "explanation": f"{DEFINITIONS[intent.metric]}, grouped by {intent.dimension}.",
        "sql": query,
        "parameters": arguments,
        "rows": [{"category": category, "value": value} for category, value in result],
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    subs = parser.add_subparsers(dest="command", required=True)
    subs.add_parser("schema")
    ask = subs.add_parser("ask")
    ask.add_argument("--db", required=True, type=Path)
    ask.add_argument("question")
    args = parser.parse_args()
    try:
        payload = schema() if args.command == "schema" else answer(args.db, args.question)
    except (ValueError, OSError, sqlite3.Error) as error:
        parser.exit(2, f"{error}\n")
    print(json.dumps(payload, indent=2))


if __name__ == "__main__":
    main()
