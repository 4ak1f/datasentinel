"""Everything the browser page draws, from the same checks as the command line."""

from __future__ import annotations

import csv
import io
from collections.abc import Sequence
from dataclasses import asdict
from typing import Any

from .check import check
from .load import Table, load
from .profile import as_number, build, fits, is_garbled, scientific

MAX_CELLS = 160


def _state(value: str, spec: dict[str, Any] | None) -> str:
    if not value:
        return "empty"
    if spec is None:
        return "ok"
    if not fits(value, spec["type"]) or (is_garbled(value) and not spec.get("garbled", False)):
        return "odd"
    if not spec.get("scientific", False) and spec["type"] != "text" and scientific([value])[0]:
        return "odd"
    number = as_number(value) if spec["type"] == "number" else None
    if number is not None:
        margin = (spec["max"] - spec["min"]) * 0.25
        if not spec["min"] - margin <= number <= spec["max"] + margin:
            return "odd"
    if "categories" in spec and value not in spec["categories"]:
        return "odd"
    return "ok"


def _sample(states: list[str]) -> list[int]:
    """Row positions to draw: every bad one that fits, then evenly spaced ordinary ones."""
    if len(states) <= MAX_CELLS:
        return list(range(len(states)))
    bad = [i for i, s in enumerate(states) if s != "ok"][: MAX_CELLS // 2]
    rest = MAX_CELLS - len(bad)
    even = [i * len(states) // rest for i in range(rest)]
    return sorted(set(bad) | set(even))


def _column(table: Table, index: int, spec: dict[str, Any] | None) -> list[dict[str, Any]]:
    values = [row[index] for row in table.rows]
    states = [_state(v, spec) for v in values]
    return [{"row": i + 2, "value": values[i][:60], "state": states[i]} for i in _sample(states)]


def inspect(good: Sequence[str], new: str, previous: str | None = None) -> dict[str, Any]:
    baseline = build([load(p) for p in good])
    table = load(new)
    findings = check(table, baseline, previous=load(previous) if previous else None)
    expected = baseline["columns"]
    renames = {
        f.message.removeprefix("now appears to be called "): f.column
        for f in findings
        if f.rule == "renamed-column"
    }
    columns = []
    for index, name in enumerate(table.columns):
        was = renames.get(name, name)
        spec = expected.get(was)
        flagged = any(f.column in (name, was) for f in findings)
        status = "renamed" if name in renames else "new" if spec is None else "problem" if flagged else "ok"
        columns.append(
            {"name": name, "was": was, "status": status, "cells": _column(table, index, spec)}
        )
    return {
        "expected": [{"name": n, "type": s["type"]} for n, s in expected.items()],
        "columns": columns,
        "findings": [asdict(f) for f in findings],
        "rows": len(table.rows),
        "usual_rows": baseline["row_count"],
    }


def _numeric(rows: list[list[str]]) -> int | None:
    body = rows[1:]
    for index in range(len(rows[0])):
        if all(as_number(r[index]) is not None for r in body if r[index]) and any(r[index] for r in body):
            return index
    return None


def spoil(text: str, breaks: Sequence[str]) -> str:
    """Damage a healthy CSV the way real exports get damaged, so the page can be tried safely."""
    rows = [row for row in csv.reader(io.StringIO(text.lstrip("\ufeff"))) if row]
    number = _numeric(rows)
    if "blanks" in breaks:
        for row in rows[1::4]:
            row[1] = ""
    if "hundred" in breaks and number is not None:
        for row in rows[1:]:
            if (value := as_number(row[number])) is not None:
                row[number] = f"{value * 100:g}"
    if "total" in breaks:
        rows.append(["Total"] + [""] * (len(rows[0]) - 1))
    if "swap" in breaks:
        for row in rows:
            row[0], row[1] = row[1], row[0]
    if "drop" in breaks:
        rows = [row[:-1] for row in rows]
    out = io.StringIO()
    csv.writer(out, delimiter=";" if "semicolons" in breaks else ",", lineterminator="\n").writerows(rows)
    result = out.getvalue()
    if "accents" in breaks:
        result = result.encode("utf-8").decode("cp1252", errors="replace")
    return result
