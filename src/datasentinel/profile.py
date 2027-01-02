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
        column["garbled"] = any(map(is_garbled, filled))
        column["scientific"] = any(SCIENTIFIC.fullmatch(v) for v in filled)
        profile[name] = column
    return {
        "version": 1,
        "row_count": statistics.median(len(t.rows) for t in tables),
        "columns": profile,
        "delimiter": tables[0].delimiter,
        "summary_rows": any(map(is_summary, rows)),
        "files": [fingerprint(t.rows) for t in tables],
    }
