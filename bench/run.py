"""Run the three experiments and write bench/results/LABEL.json.

python bench/run.py DATA_FOLDER --label current
"""

from __future__ import annotations

import argparse
import json
import sys
import tempfile
import time
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).parent))
import faults  # noqa: E402
from tools import TOOLS, run  # noqa: E402

HERE = Path(__file__).resolve().parent
HISTORY = 5
CASES = 12


def text_of(path: Path) -> str:
    return path.read_text(encoding="utf-8-sig", errors="replace")


def header(path: Path) -> str:
    with path.open(encoding="utf-8-sig", errors="replace") as handle:
        return handle.readline().strip()


def history(files: list[Path], i: int) -> list[Path]:
    """The previous files that share the most recent header."""
    window = files[max(0, i - HISTORY) : i]
    return [p for p in window if header(p) == header(window[-1])]


def replay(job: tuple[str, str, int | None]) -> dict:
    """Real successive versions: how often each tool raises a problem, and does it see header changes."""
    folder, name, limit = job
    files = sorted((Path(folder) / "versions" / name).glob("*.csv"))[-limit if limit else 0 :]
    out = {}
    for cls in TOOLS:
        tool, seconds = cls(), 0.0
        raised = checked = changes = caught = 0
        for i in range(HISTORY, len(files)):
            with tempfile.TemporaryDirectory() as work:
                started = time.perf_counter()
                try:
                    model = tool.learn(history(files, i), Path(work))
                except Exception:  # noqa: BLE001
                    continue
                found = run(tool, model, files[i])
                seconds += time.perf_counter() - started
            checked += 1
            raised += bool(found)
            if header(files[i]) != header(files[i - 1]):
                changes += 1
                caught += bool(found)
        out[tool.name] = {"checked": checked, "raised": raised, "header_changes": changes,
                          "header_changes_caught": caught, "seconds": round(seconds, 1)}
    print("replay", name, flush=True)
    return {"feed": name, "tools": out}


def injected(job: tuple[str, str]) -> dict:
    """Break real versions on purpose; count a fault as caught only if it adds a new problem."""
    folder, name = job
    files = sorted((Path(folder) / "versions" / name).glob("*.csv"))
    usable = [i for i in range(HISTORY, len(files)) if header(files[i]) == header(files[i - 1])]
    picked = usable[:: max(1, len(usable) // CASES)][:CASES]
    counts: dict = {t.name: {f.__name__: [0, 0] for f in faults.FAULTS} for t in TOOLS}
    for i in picked:
        with tempfile.TemporaryDirectory() as tmp:
            work = Path(tmp)
            broken = {}
            for seed, fault in enumerate(faults.FAULTS):
                content = faults.apply(fault, text_of(files[i]), text_of(files[i - 1]), i * 100 + seed)
                if content is not None:
                    path = work / f"{fault.__name__}.csv"
                    path.write_text(content, encoding="utf-8")
                    broken[fault.__name__] = path
            for cls in TOOLS:
                tool = cls()
                learn_dir = work / "learn"
                learn_dir.mkdir(exist_ok=True)
                try:
                    model = tool.learn(history(files, i), learn_dir)
                except Exception:  # noqa: BLE001
                    continue
                clean = run(tool, model, files[i])
                for fault, path in broken.items():
                    cell = counts[tool.name][fault]
                    cell[0] += bool(run(tool, model, path) - clean)
                    cell[1] += 1
    print("faults", name, flush=True)
    return {"feed": name, "tools": counts}


def labelled(job: tuple[str, str]) -> dict:
    """Raha benchmark tables with published clean and dirty versions. Learn from the clean first half,
    then check 100-row batches of the second half, dirty and clean."""
    folder, name = job
    base = Path(folder) / "raha" / "datasets" / name
    clean = pd.read_csv(base / "clean.csv", dtype=str, keep_default_na=False)
    dirty = pd.read_csv(base / "dirty.csv", dtype=str, keep_default_na=False)
    dirty.columns = clean.columns
    half, size = len(clean) // 2, 100
    out = {}
    with tempfile.TemporaryDirectory() as tmp:
        work = Path(tmp)
        good = []
        for n in range(HISTORY):
            path = work / f"good{n}.csv"
            clean.iloc[n * half // HISTORY : (n + 1) * half // HISTORY].to_csv(path, index=False)
            good.append(path)
        batches = []
        for n, start in enumerate(range(half, len(clean) - size + 1, size)):
            a, b = work / f"dirty{n}.csv", work / f"clean{n}.csv"
            dirty.iloc[start : start + size].to_csv(a, index=False)
            clean.iloc[start : start + size].to_csv(b, index=False)
            wrong = (dirty.iloc[start : start + size].values != clean.iloc[start : start + size].values)
            batches.append((a, b, set(clean.columns[wrong.any(axis=0)])))
        for cls in TOOLS:
            tool = cls()
            learn_dir = work / "learn"
            learn_dir.mkdir(exist_ok=True)
            model = tool.learn(good, learn_dir)
            tp = fp = fn = alarms = 0
            for a, b, truth in batches:
                flagged = {column for _, column in run(tool, model, a) if column in set(clean.columns)}
                tp += len(flagged & truth)
                fp += len(flagged - truth)
                fn += len(truth - flagged)
                alarms += bool(run(tool, model, b))
            out[tool.name] = {"tp": tp, "fp": fp, "fn": fn, "clean_batches": len(batches),
                              "clean_batches_raised": alarms}
    print("labelled", name, flush=True)
    return {"dataset": name, "tools": out}


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("data")
    parser.add_argument("--label", default="current")
    parser.add_argument("--split", choices=["dev", "test", "all"], default="all")
    parser.add_argument("--tools", help="comma separated, default all")
    args = parser.parse_args()
    if args.tools:
        TOOLS[:] = [t for t in TOOLS if t.name in args.tools.split(",")]
    sources = json.loads((HERE / "sources.json").read_text(encoding="utf-8"))
    wanted = {"dev", "test"} if args.split == "all" else {args.split}
    data = str(Path(args.data).resolve())
    feeds = [(data, f["name"]) for f in sources["feeds"] if f["split"] in wanted]
    limits = {f["name"]: f.get("replay_versions") for f in sources["feeds"]}
    tables = [(data, f["name"]) for f in sources["labelled"] if f["split"] in wanted]
    with ProcessPoolExecutor() as pool:
        result = {
            "labelled": list(pool.map(labelled, tables)),
            "faults": list(pool.map(injected, feeds)),
            "replay": list(pool.map(replay, [(*feed, limits[feed[1]]) for feed in feeds])),
        }
    out = HERE / "results" / f"{args.label}.json"
    out.parent.mkdir(exist_ok=True)
    out.write_text(json.dumps(result, indent=1) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
