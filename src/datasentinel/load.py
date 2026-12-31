"""Read CSV or XLSX into a header and rows of stripped strings. Source files are only ever read."""

from __future__ import annotations

import csv
from dataclasses import dataclass
from pathlib import Path

from openpyxl import load_workbook

MAX_BYTES = 50 * 1024 * 1024


@dataclass
class Table:
    columns: list[str]
    rows: list[list[str]]
    ragged_rows: int = 0


def load(path: str | Path) -> Table:
    path = Path(path)
    if path.stat().st_size > MAX_BYTES:
        raise ValueError(f"{path.name} is larger than {MAX_BYTES // 1024 // 1024} MB")
    suffix = path.suffix.lower()
    if suffix == ".csv":
        with path.open(newline="", encoding="utf-8-sig") as handle:
            raw = list(csv.reader(handle))
    elif suffix == ".xlsx":
        book = load_workbook(path, read_only=True, data_only=True)
        try:
            raw = [
                ["" if v is None else str(v) for v in row]
                for row in book.worksheets[0].iter_rows(values_only=True)
            ]
        finally:
            book.close()
    else:
        raise ValueError(f"unsupported file type: {suffix or path.name}")
    if not raw:
        raise ValueError(f"{path.name} is empty")
    columns = [c.strip() for c in raw[0]]
    if len(set(columns)) != len(columns) or "" in columns:
        raise ValueError("column names must be present and unique")
    rows, ragged = [], 0
    for record in raw[1:]:
        cells = [c.strip() for c in record]
        if not any(cells):
            continue
        if len(cells) != len(columns):
            ragged += 1
            cells = (cells + [""] * len(columns))[: len(columns)]
        rows.append(cells)
    return Table(columns, rows, ragged)
