import json
import sys
from pathlib import Path

import pytest
from openpyxl import Workbook

from datasentinel.check import Finding, check
from datasentinel.cli import main, render_html
from datasentinel.load import Table, load
from datasentinel.profile import build

EXAMPLES = Path(__file__).parent.parent / "examples"
sys.path.insert(0, str(EXAMPLES))
import evaluate  # noqa: E402


def test_end_to_end_quarantine_leaves_source_untouched(tmp_path, capsys):
    base, held = tmp_path / "b.json", tmp_path / "held"
    bad = EXAMPLES / "orders_bad.csv"
    before = bad.read_bytes()
    assert main(["baseline", str(EXAMPLES / "orders_good.csv"), "-o", str(base)]) == 0
    assert main(["check", str(EXAMPLES / "orders_good.csv"), "-b", str(base)]) == 0
    assert main(["check", str(bad), "-b", str(base), "--quarantine", str(held)]) == 1
    assert bad.read_bytes() == before
    (copy,) = held.iterdir()
    assert (copy / "orders_bad.csv").read_bytes() == before
    rules = {f["rule"] for f in json.loads((copy / "findings.json").read_text())}
    assert rules >= {"type", "nulls", "range", "duplicate-row", "duplicate-key"}


def test_xlsx_matches_csv(tmp_path):
    book = Workbook()
    book.active.append(["a", "b"])
    book.active.append([1, None])
    book.save(tmp_path / "f.xlsx")
    table = load(tmp_path / "f.xlsx")
    assert (table.columns, table.rows) == (["a", "b"], [["1", ""]])


@pytest.mark.parametrize("name, content", [("e.csv", ""), ("d.csv", "a,a\n1,2"), ("x.txt", "a")])
def test_bad_input_is_rejected(tmp_path, name, content):
    (tmp_path / name).write_text(content)
    with pytest.raises(ValueError):
        load(tmp_path / name)


def test_corrupt_workbook_exits_2(tmp_path):
    (tmp_path / "x.xlsx").write_text("not a zip")
    assert main(["baseline", str(tmp_path / "x.xlsx")]) == 2


def test_report_escapes_cell_content():
    assert "<script>" not in render_html("f", [Finding("warning", "category", "c", "<script>")])


def test_benchmark_detects_seeded_defects():
    caught, injected, _ = evaluate.main(trials=5)
    assert caught == injected


def test_amounts_that_happen_to_be_unique_are_not_keys():
    profile = build([Table(["total"], [["1.50"], ["2.50"]])])
    assert not check(Table(["total"], [["2.00"], ["2.00"]]), profile)[1:]  # only the copied row
