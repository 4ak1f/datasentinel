"""Break a real file the ways people report exports breaking. Each fault returns None when the file has
no column it could happen to. Sources for every fault are listed in docs/RESEARCH.md."""

from __future__ import annotations

import csv
import io
import random
import re

Rows = list[list[str]]
NUMBER = re.compile(r"-?\d+(\.\d+)?$")
ISO = re.compile(r"(\d{4})-(\d{2})-(\d{2})")


def columns_where(rows: Rows, test, share: float = 0.9) -> list[int]:
    found = []
    for i in range(len(rows[0])):
        values = [r[i] for r in rows[1:] if len(r) > i and r[i]]
        if values and sum(map(test, values)) >= share * len(values):
            found.append(i)
    return found


def _map(rows: Rows, column: int, change) -> Rows:
    return [rows[0]] + [[change(v) if i == column and v else v for i, v in enumerate(r)] for r in rows[1:]]


def _filled(rows: Rows) -> list[int]:
    return columns_where(rows, lambda v: True)


def drop_column(rows, rng):
    i = rng.randrange(len(rows[0]))
    return [r[:i] + r[i + 1 :] for r in rows]


def rename_column(rows, rng):
    i = rng.randrange(len(rows[0]))
    head = list(rows[0])
    head[i] = head[i] + "_v2"
    return [head] + rows[1:]


def swap_columns(rows, rng):
    if len(rows[0]) < 2:
        return None
    i, j = rng.sample(range(len(rows[0])), 2)
    order = list(range(len(rows[0])))
    order[i], order[j] = j, i
    return [[r[k] for k in order] for r in rows]


def blank_cells(rows, rng):
    i = rng.choice(_filled(rows) or [0])
    return [rows[0]] + [r[:i] + [""] + r[i + 1 :] if rng.random() < 0.3 else r for r in rows[1:]]


def truncated(rows, rng):
    return rows[: 1 + max(1, (len(rows) - 1) // 5)] if len(rows) > 10 else None


def repeated_block(rows, rng):
    return rows + rows[1 : 2 + (len(rows) - 1) // 10]


def unit_change(rows, rng):
    numeric = columns_where(rows, lambda v: bool(NUMBER.match(v)) and not (len(v) > 1 and v[0] == "0"))
    if not numeric:
        return None
    return _map(rows, rng.choice(numeric), lambda v: f"{float(v) * 100:g}" if NUMBER.match(v) else v)


def scientific_notation(rows, rng):
    long = columns_where(rows, lambda v: v.isdigit() and len(v) >= 6)
    if not long:
        return None
    return _map(rows, rng.choice(long), lambda v: f"{int(v):.2E}" if v.isdigit() else v)


def lost_zeros(rows, rng):
    coded = [i for i in columns_where(rows, str.isdigit)
             if any(r[i].startswith("0") and len(r[i]) > 1 for r in rows[1:])]
    return _map(rows, rng.choice(coded), lambda v: v.lstrip("0") or "0") if coded else None


def date_format(rows, rng):
    dated = columns_where(rows, lambda v: bool(ISO.match(v)))
    return _map(rows, rng.choice(dated), lambda v: ISO.sub(r"\3/\2/\1", v)) if dated else None


def day_month_swap(rows, rng):
    dated = columns_where(rows, lambda v: bool(ISO.match(v)))
    return _map(rows, rng.choice(dated), lambda v: ISO.sub(r"\1-\3-\2", v)) if dated else None


def wrong_encoding(rows, rng):
    odd = [i for i in range(len(rows[0])) if any(i < len(r) and not r[i].isascii() for r in rows[1:])]
    if not odd:
        return None
    return _map(rows, rng.choice(odd), lambda v: v.encode("utf-8").decode("cp1252", "replace"))


def placeholder_text(rows, rng):
    numeric = columns_where(rows, lambda v: bool(NUMBER.match(v)))
    if not numeric:
        return None
    i = rng.choice(numeric)
    picks = set(rng.sample(range(1, len(rows)), max(1, len(rows) // 50)))
    return [r[:i] + ["N/A"] + r[i + 1 :] if n in picks else r for n, r in enumerate(rows)]


def total_row(rows, rng):
    numeric = columns_where(rows, lambda v: bool(NUMBER.match(v)))
    if not numeric:
        return None
    line = [""] * len(rows[0])
    line[0] = "Total"
    for i in numeric:
        if i:
            line[i] = f"{sum(float(r[i]) for r in rows[1:] if NUMBER.match(r[i])):g}"
    return rows + [line]


def stale_resend(rows, rng):
    return "previous"


def semicolons(rows, rng):
    return "semicolons"


FAULTS = [drop_column, rename_column, swap_columns, blank_cells, truncated, repeated_block, unit_change,
          scientific_notation, lost_zeros, date_format, day_month_swap, wrong_encoding, placeholder_text,
          total_row, stale_resend, semicolons]


def apply(fault, text: str, previous: str, seed: int) -> str | None:
    rows = [r for r in csv.reader(io.StringIO(text, newline="")) if r]
    rows = [(r + [""] * len(rows[0]))[: len(rows[0])] for r in rows]
    out = fault(rows, random.Random(seed))
    if out is None:
        return None
    if out == "previous":
        return previous
    buffer = io.StringIO(newline="")
    if out == "semicolons":
        csv.writer(buffer, delimiter=";", lineterminator="\n").writerows(rows)
    else:
        if out == rows:
            return None
        csv.writer(buffer, lineterminator="\n").writerows(out)
    return buffer.getvalue()
