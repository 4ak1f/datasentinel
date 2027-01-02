# DataSentinel

**Catch a broken weekly export before it reaches your reports.** First version (v0.1.0).

Someone changes a dropdown, a system update renames a column, a script runs twice. The file still opens, the
totals still add up to something, and nobody notices until the numbers in a meeting look strange.

DataSentinel learns what a healthy CSV or XLSX file looks like, then checks each new batch for missing columns,
empty values, wrong types, unusual numbers, new categories, duplicates and sudden row-count changes. It runs
locally and never modifies the source file.

## What it looks like

The repository has a healthy file and a deliberately broken one:

```text
order_id,date,region,quantity,total
B1,2026-12-04,north,2,40.00
B1,2026-12-04,sout,500,15.50
B3,yesterday,north,,99.00
B4,2026-12-05,south,3,N/A
B5,2026-12-05,north,4,82.25
B5,2026-12-05,north,4,82.25
```

```text
ERROR   duplicate-row               1 rows are exact copies
ERROR   duplicate-key  order_id     2 values repeat in a unique column
ERROR   type           date         1 values are not a date (rows 4)
WARNING category       region       new values: sout
ERROR   nulls          quantity     17% empty, baseline 0%
WARNING range          quantity     1 values outside 0 to 6 (rows 3)
ERROR   type           total        1 values are not a number (rows 5)
```

Each line says what is wrong, in which column and, where it can, in which row.

## What it checks

| Check | Raises | When |
|---|---|---|
| Missing column | error | a column from the healthy files is gone |
| New column | warning | a column appears that was not there before |
| Row count | error | the file is empty, or more than 50% bigger or smaller than usual |
| Ragged row | error | a row has the wrong number of cells |
| Duplicate row | error | two rows are exact copies |
| Duplicate key | error | a text column that was always unique now repeats |
| Empty values | error | the share of blanks rose by more than 5 points |
| Type | error | a number or date column holds something else |
| Range | warning | a number is well outside what the healthy files held |
| New category | warning | a column with a few fixed values gains a new one |
| Renamed column | error | one missing column clearly explains a new one |
| Lost leading zeros | error | IDs like 00120 arrive as 120 |
| Same file again | warning | the rows match a file the baseline learned from |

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

## Use it on your own files

1. Collect a few exports you trust, ideally from different weeks, so ordinary variation is learned.
2. `datasentinel baseline week1.csv week2.csv week3.csv -o sales.json`
3. Check each new one: `datasentinel check week4.csv -b sales.json --html week4.html`
4. If your file size swings a lot, loosen the row check with `--row-change 1.0`.
5. When the data changes on purpose (a new region, say), learn the baseline again.

In a script, stop before the bad file goes any further:

```bash
datasentinel check export.csv -b sales.json --quarantine held || exit 1
```

## How it works

```mermaid
flowchart LR
    G[Good files] --> B[baseline.json]
    N[New file] --> C[Checks]
    B --> C --> R[Findings + HTML report]
    C -->|errors| Q[Quarantine copy]
```

On real data: replaying 1,143 Johns Hopkins COVID-19 daily reports flagged all 4 column changes, and 1,110 of
1,136 days raised no error. Details and what is still missing are in [docs/PLAN.md](docs/PLAN.md).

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
