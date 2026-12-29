"""Counts and explains the database queries behind each page."""

import json
import re
from collections import Counter

from django.db import connection
from django.test.utils import CaptureQueriesContext

from testing.config import SLOW_QUERY_MS
from testing.data_testing.shop import Shop


def _capture(case):
    with CaptureQueriesContext(connection) as context:
        status, _ = Shop().get(case["path"], **case["params"])
    assert status == 200, case
    return [q["sql"] for q in context.captured_queries if q["sql"].startswith("SELECT")]


def _shape(sql):
    """The query without its values, to recognise the same query sent again."""
    return re.sub(r"'(?:[^']|'')*'|\b\d+\b", "?", sql)


def _explain(sql):
    with connection.cursor() as cursor:
        cursor.execute(f"EXPLAIN (ANALYZE, BUFFERS, FORMAT JSON) {sql}")
        plan = cursor.fetchone()[0]
    plan = (json.loads(plan) if isinstance(plan, str) else plan)[0]
    scans, read = Counter(), 0
    waiting = [plan["Plan"]]
    while waiting:
        node = waiting.pop()
        waiting += node.get("Plans", [])
        rows = (node["Actual Rows"] + node.get("Rows Removed by Filter", 0)) * node["Actual Loops"]
        if "Relation Name" in node:
            scans[f"{node['Node Type']} {node['Relation Name']} x{node['Actual Loops']:.0f}"] += 1
            read += rows
    return {
        "ms": round(plan["Execution Time"], 1),
        "rows_read": int(read),
        "scans": [name if n == 1 else f"{name} ({n} lần)" for name, n in scans.most_common(8)],
    }


def analyse(plan):
    """One entry per function: query count, repeats, and the plan of its slowest query."""
    result = []
    for function in plan:
        case = function["cases"][len(function["cases"]) // 2]
        _capture(case)  # fill PostgreSQL's cache, as on a site in use
        queries = _capture(case)
        explained = [(_explain(sql), sql) for sql in queries]
        slowest, sql = max(explained, key=lambda pair: pair[0]["ms"])
        repeats = {s: n for s, n in Counter(map(_shape, queries)).items() if n > 1}
        result.append(
            {
                "name": function["name"],
                "queries": len(queries),
                "repeated": sum(repeats.values()) - len(repeats),
                "database_ms": round(sum(e["ms"] for e, _ in explained), 1),
                "slowest": slowest,
                "slow": slowest["ms"] > SLOW_QUERY_MS,
                "sql": sql[:3000],
            }
        )
    return result
