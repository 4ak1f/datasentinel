"""Three checkers behind one interface, each used the way its quickstart shows: learn from good files
with no hand-written rules, then check the next file. A result is a set of (rule, column) problems."""

from __future__ import annotations

import os
import warnings
from pathlib import Path

import pandas as pd

from datasentinel.check import check
from datasentinel.load import load
from datasentinel.profile import build

Problems = set[tuple[str, str]]


def concat(paths: list[Path], out: Path) -> Path:
    """One CSV holding the rows of several files that share a header."""
    with out.open("wb") as handle:
        for n, path in enumerate(paths):
            content = path.read_bytes()
            if not content.endswith(b"\n"):
                content += b"\n"
            handle.write(content if n == 0 else content.split(b"\n", 1)[1])
    return out


class DataSentinel:
    name = "datasentinel"
    warnings = False

    def learn(self, paths: list[Path], work: Path):
        return build([load(p) for p in paths])

    def check(self, model, path: Path) -> Problems:
        return {(f.rule, f.column) for f in check(load(path), model)
                if f.severity == "error" or self.warnings}


class DataSentinelStrict(DataSentinel):
    name = "datasentinel --strict"
    warnings = True


class Frictionless:
    name = "frictionless"

    def learn(self, paths: list[Path], work: Path):
        from frictionless import describe

        joined = concat(paths, work / "good.csv")
        os.chdir(work)
        return describe(joined.name, type="resource").schema

    def check(self, model, path: Path) -> Problems:
        from frictionless import Resource

        os.chdir(path.parent)
        report = Resource(path.name, schema=model).validate(limit_errors=200)
        found: Problems = set()
        for task in report.tasks:
            for error in task.errors:
                found.add((error.type, getattr(error, "field_name", "") or ""))
        found.update(("report-error", "") for _ in report.errors)
        return found


class Pandera:
    name = "pandera"

    def learn(self, paths: list[Path], work: Path):
        import pandera.pandas as pa

        return pa.infer_schema(pd.read_csv(concat(paths, work / "good.csv"), low_memory=False))

    def check(self, model, path: Path) -> Problems:
        import pandera.pandas as pa

        frame = pd.read_csv(path, low_memory=False)
        try:
            model.validate(frame, lazy=True)
        except pa.errors.SchemaErrors as exc:
            cases = exc.failure_cases
            found: Problems = set()
            for context, check_name, column, case in zip(
                cases["schema_context"], cases["check"], cases["column"], cases["failure_case"],
                strict=False,
            ):
                name = column if context == "Column" else case
                found.add((str(check_name).split("(")[0], "" if pd.isna(name) else str(name)))
            return found
        return set()


def run(tool, model, path: Path) -> Problems:
    """A file a tool refuses to read counts as a reported problem."""
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        try:
            return tool.check(model, path)
        except Exception as exc:  # noqa: BLE001
            return {("load-error", type(exc).__name__)}


TOOLS = [DataSentinel, DataSentinelStrict, Frictionless, Pandera]
