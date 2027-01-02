"""Read CSV or XLSX into a header and rows of stripped strings. Source files are only ever read."""

from __future__ import annotations

import csv
from dataclasses import dataclass
from pathlib import Path

from openpyxl import load_workbook

MAX_BYTES = 50 * 1024 * 1024


def delimiter(header: str) -> str:
    """Comma, unless the header line has none and is clearly split by something else."""
    if "," not in header:
        for mark in (";", "\t", "|"):
            if mark in header:
                return mark
    return ","


@dataclass
class Table:
    columns: list[str]
    rows: list[list[str]]
    ragged_rows: int = 0
    delimiter: str = ""  # empty for spreadsheets


def load(path: str | Path) -> Table:
    path = Path(path)
    if path.stat().st_size > MAX_BYTES:
        raise ValueError(f"{path.name} is larger than {MAX_BYTES // 1024 // 1024} MB")
    suffix = path.suffix.lower()
    mark = ""
    if suffix == ".csv":
        with path.open(newline="", encoding="utf-8-sig") as handle:
            mark = delimiter(handle.readline())
            handle.seek(0)
            raw = list(csv.reader(handle, delimiter=mark))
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
    return Table(columns, rows, ragged, mark)
