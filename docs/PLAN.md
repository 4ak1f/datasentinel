# Deepening DataSentinel

## Where it started (v0.1.0)

It compared a new CSV or XLSX file with healthy ones: missing or new columns, blanks, types, ranges, new
categories, duplicates and row count. Its only measurement was on data it generated itself.

## First real measurement

[JHU CSSE COVID-19 daily reports](https://github.com/CSSEGISandData/COVID-19) (CC BY 4.0): 1,143 files, whose
columns changed four times. `scripts/replay_jhu.py` learns from the previous seven files and checks the next.

| | Result |
|---|---|
| Column changes flagged | 4 of 4 |
| Days checked | 1,136 |
| Days with no error | 1,110 (98%) |
| Days with an error | 26: mostly blanks (24 days raised it), also missing columns, a rename and row count |

Reproduce:

```bash
git clone --depth 1 https://github.com/CSSEGISandData/COVID-19 jhu
python scripts/replay_jhu.py jhu/csse_covid_19_data/csse_covid_19_daily_reports
```

These counts say what was flagged, not whether each flag was right. Judging the 26 error days by hand is next.

## Added since

- A renamed column is reported as a rename, when only one missing column can explain the new one.
- ID numbers that lost their leading zeros are an error.
- A file with the same rows as a learned one gets a warning.
- Semicolon, tab and pipe separated files are read as columns.

## Still missing

1. Compare with the previous file by key: cumulative totals that go down, rows that vanish, values that freeze.
2. Dates that change format or swap day and month.
3. Text broken by the wrong encoding, and numbers turned into scientific notation by a spreadsheet.
4. A second and third real feed, from other fields, that the rules were not built against.
5. Speed: replaying the feed takes about six minutes.
6. An interface of its own, so no command line is needed: drop a file, see what changed.
