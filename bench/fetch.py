"""Download the public sources and write successive versions of each feed.

python bench/fetch.py DATA_FOLDER
"""

import json
import shutil
import subprocess
import sys
from datetime import datetime
from pathlib import Path

HERE = Path(__file__).parent
KEEP = 60  # newest versions of each feed


def git(folder: Path, *args: str) -> bytes:
    return subprocess.run(["git", "-C", str(folder), *args], check=True, capture_output=True).stdout


def clone(root: Path, repo: str) -> Path:
    folder = root / repo.split("/")[1]
    if not folder.exists():
        subprocess.run(["git", "clone", "-q", f"https://github.com/{repo}", str(folder)], check=True)
    return folder


def main(data: str) -> None:
    root = Path(data)
    sources = json.loads((HERE / "sources.json").read_text(encoding="utf-8"))
    clone(root, sources["labelled_source"]["repo"])
    for feed in sources["feeds"]:
        out = root / "versions" / feed["name"]
        if out.exists():
            continue
        folder = clone(root, feed["repo"]) if not (root / "jhu").exists() or feed["name"] != "jhu-covid" else root / "jhu"
        out.mkdir(parents=True)
        if "folder" in feed:
            files = sorted((folder / feed["folder"]).glob("*.csv"),
                           key=lambda p: datetime.strptime(p.stem, "%m-%d-%Y"))
            # Evenly spaced days, plus the days around every column change.
            heads = [p.open(encoding="utf-8-sig").readline().strip() for p in files]
            picked = set(range(0, len(files), max(1, len(files) // KEEP)))
            for i in range(1, len(files)):
                if heads[i] != heads[i - 1]:
                    picked.update(range(max(0, i - 6), min(len(files), i + 2)))
            for n, i in enumerate(sorted(picked)):
                shutil.copy(files[i], out / f"{n:04d}.csv")
        else:
            shas = git(folder, "log", "--format=%H", feed["commit"], "--", feed["path"]).decode().split()
            previous = None
            n = 0
            for sha in reversed(shas[:KEEP]):
                try:
                    content = git(folder, "show", f"{sha}:{feed['path']}")
                except subprocess.CalledProcessError:
                    continue
                if content != previous and content.strip():
                    (out / f"{n:04d}.csv").write_bytes(content)
                    previous, n = content, n + 1
        print(feed["name"], len(list(out.glob("*.csv"))), "versions")


if __name__ == "__main__":
    main(sys.argv[1])
