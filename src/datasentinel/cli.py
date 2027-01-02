"""Command line interface."""

from __future__ import annotations

import argparse
import csv
import html
import json
import shutil
import sys
import zipfile
from dataclasses import asdict
from datetime import datetime
from pathlib import Path

from .check import Finding, Limits, check
from .load import load
from .profile import build


def render_html(name: str, findings: list[Finding]) -> str:
    rows = "".join(
        "<tr>" + "".join(f"<td>{html.escape(str(v))}</td>" for v in asdict(f).values()) + "</tr>"
        for f in findings
    )
    body = (
        f"<table><tr><th>Severity</th><th>Rule</th><th>Column</th><th>Detail</th></tr>{rows}</table>"
        if findings
        else "<p>No problems found.</p>"
    )
    return (
        "<!doctype html><meta charset='utf-8'><title>DataSentinel report</title>"
        "<style>body{font:15px system-ui;margin:2rem}td,th{border:1px solid #ccc;padding:.4rem .8rem;"
        "text-align:left}table{border-collapse:collapse}</style>"
        f"<h1>{html.escape(name)}</h1>{body}"
    )


def quarantine(source: Path, folder: Path, findings: list[Finding]) -> Path:
    """Copy a failed batch and its findings aside. The source is never moved or changed."""
    target = folder / f"{datetime.now():%Y%m%d-%H%M%S-%f}-{source.stem}"
    target.mkdir(parents=True)
    shutil.copy2(source, target / source.name)
    (target / "findings.json").write_text(
        json.dumps([asdict(f) for f in findings], indent=2), encoding="utf-8"
    )
    return target


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="datasentinel")
    sub = parser.add_subparsers(dest="command", required=True)
    learn = sub.add_parser("baseline", help="learn from good files, oldest first")
    learn.add_argument("files", nargs="+")
    learn.add_argument("-o", "--output", default="baseline.json")
    run = sub.add_parser("check", help="check a new file (exit 1 on errors)")
    run.add_argument("file")
    run.add_argument("-b", "--baseline", default="baseline.json")
    run.add_argument("--previous", help="the last good snapshot, to find rows and totals that went missing")
    run.add_argument("--html", help="write an HTML report here")
    run.add_argument("--quarantine", help="copy failing files into this folder")
    run.add_argument("--row-change", type=float, default=Limits.row_change)
    run.add_argument("--strict", action="store_true", help="treat warnings as errors")
    args = parser.parse_args(argv)
    try:
        if args.command == "baseline":
            data = build([load(f) for f in args.files])
            Path(args.output).write_text(json.dumps(data, indent=2) + "\n", encoding="utf-8")
            print(f"baseline written to {args.output}")
            return 0
        saved = json.loads(Path(args.baseline).read_text(encoding="utf-8"))
        previous = load(args.previous) if args.previous else None
        findings = check(load(args.file), saved, Limits(row_change=args.row_change), previous)
        for f in findings:
            print(f"{f.severity.upper():7} {f.rule:14} {f.column:12} {f.message}")
        if args.html:
            Path(args.html).write_text(render_html(Path(args.file).name, findings), encoding="utf-8")
        failed = any(f.severity == "error" or args.strict for f in findings)
        if failed and args.quarantine:
            print(f"copied to {quarantine(Path(args.file), Path(args.quarantine), findings)}")
        if not findings:
            print("OK")
        return 1 if failed else 0
    except (OSError, ValueError, KeyError, csv.Error, zipfile.BadZipFile) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
