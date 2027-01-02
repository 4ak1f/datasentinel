"""Learn what a healthy file looks like from one or more good batches."""

from __future__ import annotations

import hashlib
import json
import math
import re
import statistics
from collections.abc import Sequence
from datetime import date
from typing import Any

from .load import Table

MAX_CATEGORIES = 20
SCIENTIFIC = re.compile(r"\d(\.\d+)?[Ee]\+\d+")
SUMMARY_LABELS = {"total", "totals", "grand total", "subtotal", "sum"}


def as_number(text: str) -> float | None:
    try:
        value = float(text)
    except ValueError:
        return None
    return value if math.isfinite(value) else None


def is_date(text: str) -> bool:
    try:
        date.fromisoformat(text[:10])
    except ValueError:
        return False
    return len(text) >= 10


def is_code(values: list[str]) -> bool:
    """Digits kept as text, such as 00120: at least one starts with a zero."""
    return all(v.isdigit() for v in values) and any(len(v) > 1 and v[0] == "0" for v in values)


def is_garbled(text: str) -> bool:
    """UTF-8 read as Windows-1252, such as JosÃ©, or characters already lost."""
    if text.isascii():
        return False
    if "\ufffd" in text:
        return True
    try:
        text.encode("cp1252").decode("utf-8")
    except UnicodeError:
        return False
    return True


def any_garbled(values: list[str]) -> bool:
    # Most columns are plain ASCII, which one pass over the joined text settles.
    return not "".join(values).isascii() and any(map(is_garbled, values))


def scientific(values: list[str]) -> list[bool]:
    return [("+" in v) and SCIENTIFIC.fullmatch(v) is not None for v in values]


def is_summary(row: list[str]) -> bool:
    first = next((v for v in row if v), "")
    return first.casefold().rstrip(":") in SUMMARY_LABELS


def fingerprint(rows: list[list[str]]) -> str:
    return hashlib.sha256(json.dumps(sorted(rows)).encode()).hexdigest()


def fits(text: str, kind: str) -> bool:
    if kind == "code":
        return text.isdigit()
    if kind == "number":
        return as_number(text) is not None
    if kind == "date":
        return is_date(text)
    return True


def infer_type(values: list[str]) -> str:
    if values and is_code(values):
        return "code"
    for kind in ("number", "date"):
        if values and all(fits(v, kind) for v in values):
            return kind
    return "text"


def by_key(table: Table, key: str) -> dict[str, dict[str, str]]:
    return {row[table.columns.index(key)]: dict(zip(table.columns, row, strict=False)) for row in table.rows}


def went_down(old: dict[str, dict[str, str]], new: dict[str, dict[str, str]], column: str) -> list[str]:
    """Keys whose number is lower in new than in old."""
    fallen = []
    for key in old.keys() & new.keys():
        before, after = as_number(old[key][column]), as_number(new[key][column])
        if before is not None and after is not None and after < before:
            fallen.append(key)
    return sorted(fallen)


def history(tables: Sequence[Table], profile: dict[str, Any]) -> dict[str, Any]:
    """What stays true from one snapshot to the next. Files must be given oldest first."""
    def identifies(index: int) -> bool:
        """Filled and different on every row of each file; snapshots repeat keys across files."""
        cells = [[row[index] for row in t.rows] for t in tables]
        return all(all(file) and len(set(file)) == len(file) for file in cells)

    columns = enumerate(profile.items())
    key = next((name for i, (name, spec) in columns if spec["type"] != "number" and identifies(i)), None)
    if key is None or len(tables) < 2:
        return {}
    keyed = [by_key(t, key) for t in tables]
    pairs = list(zip(keyed, keyed[1:], strict=False))
    carried = min(len(old.keys() & new.keys()) / max(len(old), 1) for old, new in pairs)
    rising = []
    for name, spec in profile.items():
        if spec["type"] != "number":
            continue
        grew = any(went_down(new, old, name) for old, new in pairs)
        if grew and not any(went_down(old, new, name) for old, new in pairs):
            rising.append(name)
    return {"key": key, "carried": carried, "rising": rising}


def build(tables: Sequence[Table]) -> dict[str, Any]:
    if not tables:
        raise ValueError("at least one good file is required")
    columns = tables[0].columns
    if any(t.columns != columns for t in tables[1:]):
        raise ValueError("baseline files have different columns")
    rows = [row for t in tables for row in t.rows]
    if not rows:
        raise ValueError("baseline files have no data rows")
    profile: dict[str, Any] = {}
    for index, name in enumerate(columns):
        filled = [r[index] for r in rows if r[index]]
        column: dict[str, Any] = {"type": infer_type(filled), "null_rate": 1 - len(filled) / len(rows)}
        if column["type"] == "code":
            column["width"] = min(len(v) for v in filled)
        distinct = sorted(set(filled))
        if len(distinct) <= MAX_CATEGORIES:
            column["seen"] = distinct
        if column["type"] == "number":
            numbers = [float(v) for v in filled]
            column.update(min=min(numbers), max=max(numbers), median=statistics.median(numbers))
        elif column["type"] == "text":
            # Only treat a column as categorical when values clearly repeat.
            if len(distinct) <= MAX_CATEGORIES and len(filled) >= 3 * len(distinct):
                column["categories"] = distinct
        distinct_all = len(set(filled)) == len(filled) == len(rows)
        column["unique"] = column["type"] in ("text", "code") and distinct_all
        column["garbled"] = any_garbled(filled)
        column["scientific"] = any(scientific(filled))
        profile[name] = column
    return {
        "version": 1,
        "row_count": statistics.median(len(t.rows) for t in tables),
        "columns": profile,
        "delimiter": tables[0].delimiter,
        "summary_rows": any(map(is_summary, rows)),
        "files": [fingerprint(t.rows) for t in tables],
        **history(tables, profile),
    }
