# Research behind DataSentinel

## What people report

Every check and every injected fault comes from a failure someone described. Links were found by search on
2 January 2027.

| Failure | A report | Check | Fault in the benchmark |
|---|---|---|---|
| Two columns swap places | [RevenueCat export, "it broke our importer"](https://community.revenuecat.com/dashboard-tools-52/scheduled-data-export-csv-columns-6407) | `column-order` | `swap_columns` |
| Column order changes without warning | [Intercom CSV export](https://community.intercom.com/inbox-9/has-the-order-of-columns-in-intercom-s-csv-exports-changed-1442) | `column-order` | `swap_columns` |
| A header is renamed | [Shopify report headers, then a KeyError](https://community.shopify.com/t/report-csv-headers-keep-changing-and-shopifys-help/559989) | `renamed-column` | `rename_column` |
| A column disappears | [Square order export](https://community.squareup.com/t5/Payments-Troubleshooting/Order-CSV-export-just-says-quot-Square-Online-quot-instead-of/m-p/687827) | `missing-column` | `drop_column` |
| Long IDs become 1.23E+11 | [Oracle's own documentation](https://docs.oracle.com/en/cloud/saas/sales/faiem/potential-issues-when-opening-csv-files-in-excel.html), [California Department of Education](https://www.cde.ca.gov/ds/dc/createcsvfile.asp) | `scientific-notation` | `scientific_notation` |
| Leading zeros are dropped | [IBM support](https://www.ibm.com/support/pages/node/372437), [Microsoft support](https://support.microsoft.com/en-gb/office/keeping-leading-zeros-and-large-numbers-1bf7b935-36e1-4985-842f-5dfa51f85fe7) | `leading-zero` | `lost_zeros` |
| Day and month swap | [Smartsheet Data Shuttle](https://community.smartsheet.com/discussion/133755/some-dates-importing-incorrectly-through-data-shuttle) | `type` (only when the day is over 12) | `day_month_swap`, `date_format` |
| "José" appears as "JosÃ©" | [Why exported tables have odd characters](https://dev.to/circobit/why-your-exported-table-has-weird-characters-and-how-to-fix-it-2lbk) | `encoding` | `wrong_encoding` |
| Rows go missing | [16,000 COVID cases lost to a spreadsheet row limit](https://www.engadget.com/microsoft-excel-england-covid-19-delay-114634846.html) | `row-count` | `truncated` |
| Values are 100 times too large | [Amplitude revenue](https://community.amplitude.com/discussion/6170/unexpected-100x-more-revenue-data) | `scale` | `unit_change` |
| A total row sits among the data | [SAP SuccessFactors export](https://userapps.support.sap.com/sap/support/knowledge/en/3699177) | `summary-row` | `total_row` |
| Semicolons instead of commas | [Regional list separator](https://forum.inaturalist.org/t/csv-import-does-not-work/38169/13) | `delimiter` | `semicolons` |

## Work this builds on

| Work | What it gave this project |
|---|---|
| Song and He, [Auto-Validate](https://arxiv.org/abs/2104.04659), SIGMOD 2021 | Recurring feeds change upstream and break things silently; rules inferred from data tend to raise false alarms on text |
| Tu and others, [Auto-Validate by-History](https://microsoft.com/en-us/research/uploads/prod/2023/06/Auto-Validate-by-History.pdf), 2023 | Learn from previous runs of the same pipeline, which is what the replay does |
| Vitagliano and others, [Pollock](https://www.vldb.org/pvldb/vol16/p1870-vitagliano.pdf), PVLDB 2023 | Real CSV files are often non-standard, so loading is its own source of failure |

## Data used

Listed with commits and licences in [`bench/sources.json`](../bench/sources.json). No data is copied into
this repository; `bench/fetch.py` downloads it. Labelled errors come from the
[Raha](https://github.com/BigDaMa/raha) tables (Apache-2.0).

The sources were split before any rule was changed: rules may be tuned on the **development** sources only.
The **held-out** sources are measured once, at the end.
