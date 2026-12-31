"""Synthetic benchmark: inject known defects into generated order files and count what is caught."""

import random
from collections.abc import Callable

from datasentinel.check import check
from datasentinel.load import Table
from datasentinel.profile import build

COLUMNS = ["order_id", "date", "region", "quantity", "total"]


def batch(seed: int, size: int = 200) -> Table:
    rng = random.Random(seed)
    rows = [
        [f"O{seed}-{i}", f"2026-{rng.randint(1, 12):02}-{rng.randint(1, 28):02}",
         rng.choice(["north", "south", "east"]), str(rng.randint(1, 20)), f"{rng.uniform(5, 500):.2f}"]
        for i in range(size)
    ]
    return Table(list(COLUMNS), rows)


def _set(column: int, value: str, count: int) -> Callable[[Table], None]:
    def apply(table: Table) -> None:
        for row in table.rows[:count]:
            row[column] = value
    return apply


def _drop_column(table: Table) -> None:
    table.columns.pop()
    for row in table.rows:
        row.pop()


DEFECTS: dict[str, tuple[str, Callable[[Table], None]]] = {
    "empty values": ("nulls", _set(3, "", 40)),
    "text in number column": ("type", _set(4, "N/A", 3)),
    "broken dates": ("type", _set(1, "31/02", 3)),
    "negative quantity": ("range", _set(3, "-4", 1)),
    "unknown region": ("category", _set(2, "NORTH ", 2)),
    "repeated order id": ("duplicate-key", _set(0, "O-same", 2)),
    "copied row": ("duplicate-row", lambda t: t.rows.append(list(t.rows[0]))),
    "missing column": ("missing-column", _drop_column),
    "truncated file": ("row-count", lambda t: t.rows.__delitem__(slice(40, None))),
}


def main(trials: int = 20) -> tuple[int, int, int]:
    baseline = build([batch(i) for i in range(5)])
    caught = injected = false_alarms = 0
    for trial in range(trials):
        seed = 100 + trial
        false_alarms += bool(check(batch(seed), baseline))
        for rule, apply in DEFECTS.values():
            table = batch(seed)
            apply(table)
            injected += 1
            caught += any(f.rule == rule for f in check(table, baseline))
    print(f"caught {caught}/{injected} injected defects; "
          f"{false_alarms}/{trials} clean files raised a finding")
    return caught, injected, false_alarms


if __name__ == "__main__":
    main()
