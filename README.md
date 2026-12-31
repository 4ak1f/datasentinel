# DataSentinel

**Status:** complete (v0.1.0)

Catch a broken weekly export before it reaches your reports.

DataSentinel learns what a healthy CSV or XLSX file looks like, then checks each new batch for missing columns,
empty values, wrong types, unusual numbers, new categories, duplicates and sudden row-count changes. It runs
locally and never modifies the source file.

## Install

```bash
git clone https://github.com/4ak1f/datasentinel && cd datasentinel
python -m venv .venv
source .venv/bin/activate      # Windows: .venv\Scripts\activate
pip install -e ".[dev]"
```

## Demo

```bash
datasentinel baseline examples/orders_good.csv
datasentinel check examples/orders_bad.csv --html report.html --quarantine quarantine
```

Exit codes: `0` passed, `1` errors found, `2` bad input. `--strict` fails on warnings too, so the command can
gate a scheduled job or CI pipeline.

## How it works

```mermaid
flowchart LR
    G[Good files] --> B[baseline.json]
    N[New file] --> C[Checks]
    B --> C --> R[Findings + HTML report]
    C -->|errors| Q[Quarantine copy]
```

## Synthetic benchmark

`python examples/evaluate.py` generates order files, injects nine kinds of defect and counts detections.
Result: **180/180 injected defects caught, 0/20 clean files flagged**.

The data is generated and the defects are the kinds the rules target, so this is a regression test of the
rules, not an estimate of accuracy on real data.

## Limitations

- XLSX: only the first worksheet is read.
- Dates must be ISO format (`YYYY-MM-DD`).
- Files are loaded into memory; the limit is 50 MB.
- Range limits come from the baseline, so learn from several typical files.
- Trends and seasonality are not modelled.
- `baseline.json` stores category values and number ranges. Review it before sharing.

## Development

```bash
ruff check . && mypy && pytest
```
