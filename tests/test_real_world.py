"""Failures seen in real recurring exports."""

from pathlib import Path

from datasentinel.check import check
from datasentinel.load import load
from datasentinel.profile import build


def write(path: Path, text: str) -> Path:
    path.write_text(text, encoding="utf-8")
    return path


GOOD = "sku,region,units\n00120,north,4\n00345,south,7\n00561,north,2\n"


def rules(tmp_path: Path, good: str, new: str) -> dict[str, str]:
    base = build([load(write(tmp_path / "good.csv", good))])
    return {f.rule: f.message for f in check(load(write(tmp_path / "new.csv", new)), base)}


def test_a_renamed_column_is_reported_as_a_rename(tmp_path: Path) -> None:
    found = rules(tmp_path, GOOD, GOOD.replace("region", "Sales Region").replace("00120", "00121"))
    assert "Sales Region" in found["renamed-column"]
    assert "missing-column" not in found and "new-column" not in found


def test_an_unrelated_new_column_is_not_called_a_rename(tmp_path: Path) -> None:
    new = "sku,note,units\n00121,call back,4\n00345,paid,7\n00561,late,2\n"
    found = rules(tmp_path, GOOD, new)
    assert "renamed-column" not in found
    assert "missing-column" in found and "new-column" in found


def test_lost_leading_zeros_are_an_error(tmp_path: Path) -> None:
    found = rules(tmp_path, GOOD, "sku,region,units\n120,north,4\n345,south,7\n562,north,2\n")
    assert "leading zeros" in found["leading-zero"]
    assert "range" not in found


def test_the_same_file_sent_again_is_reported(tmp_path: Path) -> None:
    assert "same rows" in rules(tmp_path, GOOD, GOOD)["stale-file"]


def test_semicolon_and_tab_files_are_read_as_columns(tmp_path: Path) -> None:
    for mark in (";", "\t"):
        table = load(write(tmp_path / "x.csv", GOOD.replace(",", mark)))
        assert table.columns == ["sku", "region", "units"]


def test_a_single_column_file_with_commas_in_text_stays_one_column(tmp_path: Path) -> None:
    table = load(write(tmp_path / "x.csv", 'note\n"a; b; c"\n"d"\n'))
    assert table.columns == ["note"]
