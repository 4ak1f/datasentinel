"""Replay JHU CSSE daily reports: learn from the previous 7 files, check the next one.

python scripts/replay_jhu.py path/to/csse_covid_19_daily_reports
"""

import sys
from collections import Counter
from datetime import datetime
from pathlib import Path

from datasentinel.check import check
from datasentinel.load import load
from datasentinel.profile import build


def main(folder: str) -> None:
    files = sorted(Path(folder).glob("*.csv"), key=lambda p: datetime.strptime(p.stem, "%m-%d-%Y"))
    tables = [load(f) for f in files]
    changed = [i for i in range(1, len(tables)) if tables[i].columns != tables[i - 1].columns]
    rules: Counter[tuple[str, str]] = Counter()
    errored = caught = skipped = 0
    for i in range(7, len(tables)):
        window = tables[i - 7 : i]
        same = [t for t in window if t.columns == window[-1].columns]
        try:
            baseline = build(same)
        except ValueError:
            skipped += 1
            continue
        found = check(tables[i], baseline)
        errored += any(f.severity == "error" for f in found)
        rules.update({(f.severity, f.rule) for f in found})
        if i in changed:
            caught += any(f.rule in ("missing-column", "new-column", "renamed-column") for f in found)
    checked = len(tables) - 7 - skipped
    print(f"checked {checked}, no baseline {skipped}, files with an error {errored} "
          f"({errored / checked:.0%}), clean {checked - errored}")
    print("header changes flagged", caught, "of", sum(i >= 7 for i in changed))
    for (severity, rule), count in rules.most_common():
        print(f"  {severity:7} {rule:15} {count}")


if __name__ == "__main__":
    main(sys.argv[1])
