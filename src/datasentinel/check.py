"""Compare a new batch with a baseline."""

from __future__ import annotations

from collections import Counter
from dataclasses import dataclass
from typing import Any

from .load import Table
from .profile import as_number, fits


@dataclass(frozen=True)
class Finding:
    severity: str  # "error" or "warning"
    rule: str
    column: str
    message: str


@dataclass
class Limits:
    row_change: float = 0.5  # allowed fraction above or below the usual row count
    null_increase: float = 0.05
    range_margin: float = 0.25  # allowed overshoot, as a fraction of the baseline spread


def _examples(numbers: list[int]) -> str:
    return "rows " + ", ".join(map(str, numbers[:5])) + ("..." if len(numbers) > 5 else "")


def check(table: Table, baseline: dict[str, Any], limits: Limits | None = None) -> list[Finding]:
    limits = limits or Limits()
    found: list[Finding] = []

    def add(severity: str, rule: str, column: str, message: str) -> None:
        found.append(Finding(severity, rule, column, message))

    expected: dict[str, Any] = baseline["columns"]
    for name in expected:
        if name not in table.columns:
            add("error", "missing-column", name, "column is missing")
    for name in table.columns:
        if name not in expected:
            add("warning", "new-column", name, "column was not in the baseline")

    total, usual = len(table.rows), baseline["row_count"]
    if total == 0:
        add("error", "row-count", "", "file has no data rows")
        return found
    if abs(total - usual) > usual * limits.row_change:
        add("error", "row-count", "", f"{total} rows, usually about {usual:g}")
    if table.ragged_rows:
        add("error", "ragged-row", "", f"{table.ragged_rows} rows have the wrong number of cells")

    copies = sum(n - 1 for n in Counter(tuple(r) for r in table.rows).values())
    if copies:
        add("error", "duplicate-row", "", f"{copies} rows are exact copies")

    for index, name in enumerate(table.columns):
        if name not in expected:
            continue
        spec = expected[name]
        cells = [(n, row[index]) for n, row in enumerate(table.rows, 2)]  # row 1 is the header
        filled = [(n, v) for n, v in cells if v]
        null_rate = 1 - len(filled) / total
        if null_rate > spec["null_rate"] + limits.null_increase:
            add("error", "nulls", name, f"{null_rate:.0%} empty, baseline {spec['null_rate']:.0%}")

        bad = [n for n, v in filled if not fits(v, spec["type"])]
        if bad:
            add("error", "type", name, f"{len(bad)} values are not a {spec['type']} ({_examples(bad)})")

        if spec["type"] == "number":
            margin = (spec["max"] - spec["min"]) * limits.range_margin
            low, high = spec["min"] - margin, spec["max"] + margin
            if spec["min"] >= 0:
                low = max(low, 0.0)
            outside = [n for n, v in filled if (x := as_number(v)) is not None and not low <= x <= high]
            if outside:
                add("warning", "range", name,
                    f"{len(outside)} values outside {low:g} to {high:g} ({_examples(outside)})")

        if "categories" in spec:
            unknown = sorted({v for _, v in filled} - set(spec["categories"]))
            if unknown:
                add("warning", "category", name, f"new values: {', '.join(unknown[:5])}")

        if spec["unique"]:
            repeated = [v for v, n in Counter(v for _, v in filled).items() if n > 1]
            if repeated:
                add("error", "duplicate-key", name, f"{len(repeated)} values repeat in a unique column")
    return found
