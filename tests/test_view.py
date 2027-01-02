"""The one call the browser page makes."""

import json

import pytest

from datasentinel.view import inspect, spoil

GOOD = "id,city,amount\n" + "\n".join(f"a{i},Delhi,{i + 10}" for i in range(20))


def write(tmp_path, name: str, text: str) -> str:
    path = tmp_path / name
    path.write_text(text, encoding="utf-8")
    return str(path)


def test_reports_columns_cells_and_findings(tmp_path):
    good = write(tmp_path, "good.csv", GOOD)
    broken = GOOD.replace("a3,Delhi,13", "a3,Delhi,").replace("a4,Delhi,14", "a4,Delhi,x")
    new = write(tmp_path, "new.csv", broken)
    result = inspect([good], new)
    json.dumps(result)
    assert [c["name"] for c in result["expected"]] == ["id", "city", "amount"]
    amount = result["columns"][2]
    assert (amount["name"], amount["status"]) == ("amount", "problem")
    states = {cell["row"]: cell["state"] for cell in amount["cells"]}
    assert states[5] == "empty" and states[6] == "odd" and states[2] == "ok"
    assert {"rule": "type", "column": "amount"}.items() <= next(
        f for f in result["findings"] if f["rule"] == "type"
    ).items()


def test_renamed_missing_and_new_columns_are_labelled(tmp_path):
    good = write(tmp_path, "good.csv", GOOD)
    renamed = write(tmp_path, "new.csv", GOOD.replace("id,city,amount", "id,city,value"))
    result = inspect([good], renamed)
    assert result["columns"][2]["status"] == "renamed" and result["columns"][2]["was"] == "amount"


def test_long_files_are_sampled_but_keep_the_bad_rows(tmp_path):
    body = "n\n" + "\n".join(str(i % 50) for i in range(5000))
    good = write(tmp_path, "good.csv", body)
    new = write(tmp_path, "new.csv", body + "\nwrong")
    cells = inspect([good], new)["columns"][0]["cells"]
    assert len(cells) <= 160
    assert any(c["state"] == "odd" for c in cells)


@pytest.mark.parametrize(
    ("break_", "rule"),
    [
        ("swap", "column-order"),
        ("drop", "missing-column"),
        ("total", "summary-row"),
        ("hundred", "scale"),
        ("semicolons", "delimiter"),
        ("accents", "encoding"),
        ("blanks", "nulls"),
    ],
)
def test_each_demo_breakage_is_something_the_checks_see(tmp_path, break_, rule):
    body = "id,name,amount\n" + "\n".join(f"a{i},José,{i + 10}" for i in range(40))
    good = write(tmp_path, "good.csv", body)
    new = write(tmp_path, "new.csv", spoil(body, [break_]))
    assert rule in {f["rule"] for f in inspect([good], new)["findings"]}
