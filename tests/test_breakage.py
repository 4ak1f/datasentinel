"""Failures users report in recurring exports. See docs/RESEARCH.md for the reports."""

import pytest

from datasentinel.check import check
from datasentinel.load import Table, load
from datasentinel.profile import build

GOOD = [["id", "name", "amount", "account"]] + [
    [str(i), name, str(100 + i), str(500000000 + i)]
    for i, name in enumerate(["José", "Anna", "Zoë", "Ravi", "Li", "Noor"] * 5)
]


def write(tmp_path, name, rows, mark=","):
    path = tmp_path / name
    path.write_text("".join(mark.join(r) + "\n" for r in rows), encoding="utf-8")
    return load(path)


@pytest.fixture
def baseline(tmp_path):
    return build([write(tmp_path, "good.csv", GOOD)])


def findings(tmp_path, baseline, rows, mark=","):
    return {(f.severity, f.rule) for f in check(write(tmp_path, "new.csv", rows, mark), baseline)}


def change(column, how):
    return [GOOD[0]] + [[how(v) if i == column else v for i, v in enumerate(r)] for r in GOOD[1:]]


def test_unchanged_data_stays_quiet(tmp_path, baseline):
    assert findings(tmp_path, baseline, GOOD) == {("warning", "stale-file")}


def test_values_multiplied_by_a_hundred(tmp_path, baseline):
    assert ("error", "scale") in findings(tmp_path, baseline, change(2, lambda v: v + "00"))


def test_long_ids_in_scientific_notation(tmp_path, baseline):
    got = findings(tmp_path, baseline, change(3, lambda v: "5.00E+08"))
    assert ("error", "scientific-notation") in got


def test_text_read_with_the_wrong_encoding(tmp_path, baseline):
    broken = change(1, lambda v: v.encode("utf-8").decode("cp1252"))
    assert ("error", "encoding") in findings(tmp_path, baseline, broken)


def test_delimiter_changed(tmp_path, baseline):
    assert ("error", "delimiter") in findings(tmp_path, baseline, GOOD, ";")


def test_total_row_added(tmp_path, baseline):
    got = findings(tmp_path, baseline, GOOD + [["Total", "", "3435", ""]])
    assert ("error", "summary-row") in got


def test_columns_reordered(tmp_path, baseline):
    swapped = [[r[1], r[0], r[2], r[3]] for r in GOOD]
    assert ("warning", "column-order") in findings(tmp_path, baseline, swapped)


def test_old_baseline_without_new_fields_still_works(tmp_path, baseline):
    baseline.pop("delimiter")
    for spec in baseline["columns"].values():
        spec.pop("median", None)
        spec.pop("garbled", None)
    assert findings(tmp_path, baseline, GOOD, ";") == {("warning", "stale-file")}


def test_a_header_that_only_changed_punctuation_is_a_rename():
    baseline = build([Table(["Country/Region", "Last Update"], [["China", "a"], ["Italy", "b"]])])
    table = Table(["Country_Region", "last_update"], [["China", "c"], ["Italy", "d"]])
    renamed = {f.column for f in check(table, baseline) if f.rule == "renamed-column"}
    assert renamed == {"Country/Region", "Last Update"}
