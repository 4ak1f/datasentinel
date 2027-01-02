"""Replay JHU CSSE daily reports: learn from the previous 7 files, check the next one."""
import glob, sys, collections, datetime
from datasentinel.load import load
from datasentinel.profile import build
from datasentinel.check import check
files = sorted(glob.glob(sys.argv[1] + "/*.csv"), key=lambda f: datetime.datetime.strptime(f[-14:-4], "%m-%d-%Y"))
tables = [load(f) for f in files]
changes = [i for i in range(1, len(files)) if tables[i].columns != tables[i-1].columns]
print("files", len(files), "| header changes on", [files[i][-14:-4] for i in changes])
rules = collections.Counter(); errored = usable = nobase = 0
caught = 0
for i in range(7, len(files)):
    same = [t for t in tables[i-7:i] if t.columns == tables[i-1].columns]
    try:
        found = check(tables[i], build(same))
    except ValueError as exc:
        nobase += 1; continue
    usable += 1
    errs = [f for f in found if f.severity == "error"]
    errored += bool(errs)
    for f in {(f.severity, f.rule) for f in found}: rules[f] += 1
    if i in changes: caught += any(f.rule in ("missing-column", "new-column") for f in found)
quiet = usable - errored
print(f"checked {usable}, no baseline {nobase}, files with an error {errored} ({errored/usable:.0%}), clean {quiet}")
print("header changes flagged", caught, "of", sum(i >= 7 for i in changes))
for k, n in rules.most_common(): print(f"  {k[0]:7} {k[1]:15} {n}")
