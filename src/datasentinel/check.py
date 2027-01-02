"""Compare a new batch with a baseline."""

from __future__ import annotations

import statistics
from collections import Counter
from dataclasses import dataclass
from typing import Any

from .load import Table
from .profile import (
    as_number,
    by_key,
    fingerprint,
    fits,
    is_garbled,
    is_summary,
    scientific,
    went_down,
)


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
    vanished: float = 0.05  # allowed fraction of the previous file's keys that may disappear
    scale: float = 50  # a typical value this many times larger or smaller looks like a unit change


def _examples(numbers: list[int]) -> str:
    return "rows " + ", ".join(map(str, numbers[:5])) + ("..." if len(numbers) > 5 else "")


def _looks_like(values: list[str], spec: dict[str, Any]) -> bool:
    """Could these values belong to the column described by spec?"""
    if not values:
        return False
    if spec["type"] == "text":
        seen = set(spec.get("seen", []))
        found = set(values)
        return len(seen) > 0 and len(found & seen) * 2 >= len(found)
    if not all(fits(v, spec["type"]) for v in values):
        return False
    if spec["type"] == "number":
        numbers = [x for v in values if (x := as_number(v)) is not None]
        lowest, highest = float(spec["min"]), float(spec["max"])
        spread = highest - lowest
        return lowest - spread <= min(numbers) and max(numbers) <= highest + spread
    return True


def _spelled(name: str) -> str:
    return "".join(c for c in name.casefold() if c.isalnum())


def _renames(table: Table, expected: dict[str, Any]) -> dict[str, str]:
    """Map new column name to the missing one it replaces, only when there is a single candidate."""
    gone = [name for name in expected if name not in table.columns]
    renames: dict[str, str] = {}
    for name in table.columns:
        same = [old for old in gone if _spelled(old) == _spelled(name)]
        if name not in expected and len(same) == 1 and same[0] not in renames.values():
            renames[name] = same[0]
    for index, name in enumerate(table.columns):
        if name in expected or name in renames:
            continue
        values = [row[index] for row in table.rows if row[index]]
        matches = [old for old in gone if _looks_like(values, expected[old])]
        if len(matches) == 1 and matches[0] not in renames.values():
            renames[name] = matches[0]
    return renames


def _since(table: Table, previous: Table, baseline: dict[str, Any], limits: Limits) -> list[Finding]:
    """Compare a snapshot with the one before it, matching rows by the key column."""
    key = baseline.get("key")
    # Only files that carried nearly every row forward are snapshots; others are batches of new rows.
    if not key or baseline["carried"] < 1 - limits.vanished:
        return []
    if key not in table.columns or key not in previous.columns:
        return []
    old, new = by_key(previous, key), by_key(table, key)
    found = []
    gone = sorted(old.keys() - new.keys())
    if len(gone) > len(old) * limits.vanished:
        message = f"{len(gone)} rows from the previous file are gone, such as {', '.join(gone[:3])}"
        found.append(Finding("error", "vanished-rows", key, message))
    for name in baseline["rising"]:
        if name in table.columns and name in previous.columns and (fallen := went_down(old, new, name)):
            message = f"{len(fallen)} values went down, such as {', '.join(fallen[:3])}"
            found.append(Finding("warning", "decreased", name, message))
    return found


def check(
    table: Table,
    baseline: dict[str, Any],
    limits: Limits | None = None,
    previous: Table | None = None,
) -> list[Finding]:
    limits = limits or Limits()
    found: list[Finding] = []

    def add(severity: str, rule: str, column: str, message: str) -> None:
        found.append(Finding(severity, rule, column, message))

    expected: dict[str, Any] = baseline["columns"]
    renames = _renames(table, expected)
    for name in expected:
        if name not in table.columns and name not in renames.values():
            add("error", "missing-column", name, "column is missing")
    for name in table.columns:
        if name in renames:
            add("error", "renamed-column", renames[name], f"now appears to be called {name}")
        elif name not in expected:
            add("warning", "new-column", name, "column was not in the baseline")

    before = [name for name in expected if name in table.columns]
    if [name for name in table.columns if name in expected] != before:
        add("warning", "column-order", "", "columns are in a different order")
    mark = baseline.get("delimiter")
    if mark and table.delimiter and table.delimiter != mark:
        add("error", "delimiter", "", f"separated by {table.delimiter!r}, baseline used {mark!r}")

    total, usual = len(table.rows), baseline["row_count"]
    if total == 0:
        add("error", "row-count", "", "file has no data rows")
        return found
    if abs(total - usual) > usual * limits.row_change:
        add("error", "row-count", "", f"{total} rows, usually about {usual:g}")
    if table.ragged_rows:
        add("error", "ragged-row", "", f"{table.ragged_rows} rows have the wrong number of cells")

    if not baseline.get("summary_rows", False):
        totals = [n for n, row in enumerate(table.rows, 2) if is_summary(row)]
        if totals:
            add("error", "summary-row", "", f"a total row is mixed in with the data ({_examples(totals)})")

    if fingerprint(table.rows) in baseline.get("files", []):
        add("warning", "stale-file", "", "has the same rows as a file the baseline learned from")

    if previous is not None:
        found += _since(table, previous, baseline, limits)

    copies = sum(n - 1 for n in Counter(tuple(r) for r in table.rows).values())
    if copies:
        add("error", "duplicate-row", "", f"{copies} rows are exact copies")

    for index, header in enumerate(table.columns):
        name = renames.get(header, header)
        if name not in expected:
            continue
        spec = expected[name]
        cells = [(n, row[index]) for n, row in enumerate(table.rows, 2)]  # row 1 is the header
        filled = [(n, v) for n, v in cells if v]
        null_rate = 1 - len(filled) / total
        if null_rate > spec["null_rate"] + limits.null_increase:
            add("error", "nulls", name, f"{null_rate:.0%} empty, baseline {spec['null_rate']:.0%}")

        if not spec.get("garbled", False) and not "".join(v for _, v in filled).isascii():
            broken = [n for n, v in filled if is_garbled(v)]
            if broken:
                add("error", "encoding", name,
                    f"{len(broken)} values look read with the wrong encoding ({_examples(broken)})")

        if spec["type"] in ("number", "code") and not spec.get("scientific", False):
            marks = scientific([v for _, v in filled])
            sci = [n for (n, _), hit in zip(filled, marks, strict=True) if hit]
            if sci:
                add("error", "scientific-notation", name,
                    f"{len(sci)} values are in scientific notation ({_examples(sci)})")

        if spec["type"] == "code":
            short = [n for n, v in filled if v.isdigit() and len(v) < spec["width"]]
            if short:
                add("error", "leading-zero", name,
                    f"{len(short)} values seem to have lost leading zeros ({_examples(short)})")

        bad = [n for n, v in filled if not fits(v, spec["type"])]
        if bad:
            add("error", "type", name, f"{len(bad)} values are not a {spec['type']} ({_examples(bad)})")

        if spec["type"] == "number" and spec.get("median"):
            numbers = [x for _, v in filled if (x := as_number(v)) is not None]
            if len(numbers) >= 5:
                ratio = statistics.median(numbers) / spec["median"]
                if ratio >= limits.scale or 0 < ratio <= 1 / limits.scale:
                    add("error", "scale", name,
                        f"typical value is {ratio:g} times the baseline; has the unit changed?")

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
