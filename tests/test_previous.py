"""Comparing a snapshot with the one before it, by key."""

from datasentinel.check import check
from datasentinel.load import Table
from datasentinel.profile import build


def snapshot(totals: dict[str, int]) -> Table:
    return Table(["city", "total_cases"], [[city, str(n)] for city, n in totals.items()], 0, ",")


CITIES = [f"city{i}" for i in range(20)]


def week(n: int) -> Table:
    return snapshot({c: 100 + i + n * 5 for i, c in enumerate(CITIES)})


def rules(table: Table, previous: Table, history: list[Table]) -> set[str]:
    return {f.rule for f in check(table, build(history), previous=previous)}


def test_learns_which_column_is_the_key_and_which_only_rises():
    baseline = build([week(1), week(2), week(3)])
    assert baseline["key"] == "city"
    assert baseline["rising"] == ["total_cases"]


def test_rows_that_vanish_from_a_snapshot_are_an_error():
    current = week(4)
    current.rows = current.rows[:16]
    assert "vanished-rows" in rules(current, week(3), [week(1), week(2), week(3)])


def test_a_running_total_that_goes_down_is_reported():
    current = week(4)
    current.rows[2][1] = "1"
    assert "decreased" in rules(current, week(3), [week(1), week(2), week(3)])


def test_an_ordinary_next_snapshot_is_quiet():
    assert not rules(week(4), week(3), [week(1), week(2), week(3)]) & {"vanished-rows", "decreased"}


def test_batches_of_new_rows_are_not_called_vanished():
    def orders(n: int) -> Table:
        return snapshot({f"order{n}-{i}": i for i in range(20)})

    assert "vanished-rows" not in rules(orders(4), orders(3), [orders(1), orders(2), orders(3)])


def test_without_a_previous_file_nothing_changes():
    baseline = build([week(1), week(2)])
    assert not {f.rule for f in check(week(3), baseline)} & {"vanished-rows", "decreased"}
