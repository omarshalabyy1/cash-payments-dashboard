# Power BI report: cash collection

A finished Power BI Project (PBIP): `cash-collection.pbip`, with the model as TMDL in `cash-collection.SemanticModel/` and the report as PBIR in `cash-collection.Report/`. Open the `.pbip` file in Power BI Desktop. No data is stored in it: Desktop reads the warehouse on the first refresh.

It is the repo's own spec for the report: 2 pages and 22 visuals at the positions in [04-pages.md](04-pages.md), the 14 measures of [03-measures.dax](03-measures.dax), the queries of [01-power-query.md](01-power-query.md) (one per table, plus the `_Measures` table). The model was redesigned on 2026-12-09 from one fact and three dimensions into a header-and-line model of 8 tables and 7 relationships: [02-model.md](02-model.md) says what each table is, its grain and why it is there, and `baseline.json` holds the numbers that did not change, the theme [05-theme.json](05-theme.json) and the interactions of [07-interactions.md](07-interactions.md). The wording changed earlier: the page tabs and every visual title are now the owner's question, who shipped and invoiced but cannot see when the cash arrives.

## Pages

| Page | Question | Hero |
|---|---|---|
| Daily cash (spec name) | When does the cash actually arrive? | Cash in by day (#10), under the KPI row: Cash in so far, Payments confirmed, Payments that came late, Late rate |
| Due and late (spec name) | What is still due, and who pays late? | The instalments still due, month by month (#8), and the list of late payments (#10), under the KPI row: Still due on instalments, Never paid, Money in late payments |

The hero visuals have an accent bar on their card. Titles by visual number (the numbers of 04-pages.md):

| # | Page 1: When does the cash actually arrive? | Page 2: What is still due, and who pays late? |
|---|---|---|
| 2 | Cash counted up to (the report date) | same |
| 3, 4, 5 | Date, Payment method, Region slicers | Payment method, Region slicers (#3, #4) |
| 6 to 9 | Cash in so far, Payments confirmed, Payments that came late, Late rate | #5 to #7: Still due on instalments, Never paid, Money in late payments |
| 10 | When does the cash land, day by day? | Which payments came late? |
| 11 | Which payment method brings the cash? | #8 How much is still due, month by month? |
| 12 | Which region brings the cash? | #9 Which payment method pays late? (late rate coloured white to light blue) |

## What is checked, and what is not

Checked on the files, after the redesign: `pbip_check.py` (0 errors, 0 warnings), `validate_pbip.py` (0 errors), `python powerbi/check_model.py` (every field a visual, filter or sort uses exists in the model; every table, column and measure described, 49 of 49; every table used), `python analysis/baseline.py` (the new tables joined back together give every baseline figure, to the cent, and the keys of `sql/4_semantic.sql` hold), and the `pbip-validator` agent (see `state.md`).

**Checked with the real data on 2026-12-25.** `python load.py` loaded the Olist files into PostgreSQL 17 and ended with `check passed`: 296,425 instalments, 16,008,872.12 paid, 14,415,391.61 cash in, 103,711 payments confirmed, 2,301 late. The report was then opened and refreshed in Power BI Desktop on a CSV export of the same warehouse tables: no table or measure error, and the cards, the payment method and region charts and the late rate table show the numbers of [06-checks.md](06-checks.md) (C2, C4, C5 and the page 2 cards). The pages are in `docs/screenshots/`.

**Not checked:** the database sign-in in Desktop (the refresh read CSV exports, not PostgreSQL directly), the check with the date slicer on May 2018 (C3), and the tooltips.

## Your steps

1. Warehouse: put the three Olist CSV files in `data/input/`, `cp .env.example .env`, `docker compose up -d`, `python load.py` (ends with `check passed`).
2. Close other heavy apps, then open `powerbi/cash-collection.pbip`. If Desktop shows an error, note the exact message and file and send it back.
3. Credentials: Database, user `cash`, password = `DB_PASSWORD` from `.env`; if it asks about encryption, connect without it. Home > Refresh.
4. Table view row counts: Instalments 296,425; Date 1,827; Payment Method 5; Instalment Status 3; State 27. Then check every card against [06-checks.md](06-checks.md) (C1 to C8; the card numbers are the same, only the labels are questions).
5. File > Options > Current file > Data load: Auto date/time unticked (the model sets it; confirm).
6. Screenshots, one per page, slicers cleared, View > Fit to page, crop to the canvas only (1336 x 740 or larger, no Power BI window, no logos): `docs/screenshots/daily-cash.png` and `docs/screenshots/due-and-late.png`.
7. Save in Desktop (the `.pbi/cache.abf` it writes is git-ignored), then commit.

## Differences from 04-pages.md, on purpose

- Page tabs and visual titles are questions (the table above). Card labels are shown under friendlier names ("Cash in so far (BRL)").
- Each visual sits exactly on its specified rectangle on a drawn white rounded card (page background image, 2560 x 1440 PNG in `cash-collection.Report/StaticResources/RegisteredResources/`, source SVG in `backgrounds/`), with an icon tile on every KPI. Their containers are transparent; the report date and the slicers have their own white rounded container.
- The late-rate colour scale ends in light blue #8DB0FF, not the theme's accent, so the dark text stays readable on the darkest cell.
- Report Date shows as "Cash counted up to".
- The files were written by hand because the pbir CLI is not allowed for client work; formats were copied from a report saved by Desktop. Desktop may rewrite them on first save.

## To change X, edit Y

| Change | Where |
|---|---|
| Server, port, database | `expression Warehouse` in `cash-collection.SemanticModel/definition/expressions.tmdl` |
| A measure | `definition/tables/_Measures.tmdl` (each has a `///` description); keep `03-measures.dax` in step |
| The model layout | `python powerbi/diagram.py` redraws `docs/star-schema.drawio.svg` and `diagramLayout.json` from the TMDL |
| Late threshold, calendar, cash rules | Not in the report: `config/client.yaml` and `sql/3_gold.sql`, then `python load.py` |
| Colours | `05-theme.json` (`python theme.py` rewrites it from `config/client.yaml`), then copy it over `cash-collection.Report/StaticResources/RegisteredResources/DailyCashTheme.json`; the drawn cards use `brand/brand.json` |
| A visual | `cash-collection.Report/definition/pages/<page>/visuals/<name>/visual.json` (names `p1v06CashIn` = page 1, visual #06), or in Desktop |

## Known gaps

- Property values the validator could not confirm without Desktop (Desktop ignores unknown ones silently): line `lineStyles.lineChartType` smooth (about 80% sure), the day axis type `Scalar` (about 65%), the matrix colour rule (`values` with a `FillRule`, about 80%), the Between date slicer (about 85%). If a line is not smooth or a cell is not coloured, that is the property to fix.
- Found by the independent review and unchanged by the redesign (same as before): a filter on Date sets Never Paid to zero and cuts Late Amount to the instalments landing in the range, because those rows are read through the cash date (page 2 has no date slicer, so it is safe today); Late Payments is dated by the confirmation day, Late Amount by each instalment's day; Report Date is the latest received cash date, which equals the Gold report date here.
- `semantic.dim_date` builds the calendar with `generate_series` on dates, which Postgres evaluates in the session time zone; run `show timezone` in the warehouse (the postgres:17 image defaults to UTC, where it is correct).
- Months with payments never confirmed have no cash date, so they fall under the blank date member in charts by month.
- Table and column names are Title Case in the model; each column names its warehouse column in `sourceColumn`, so a rename in the warehouse needs the TMDL updated.
- The two `Order Date` measures and the inactive relationship are on no page; they are checked in [06-checks.md](06-checks.md) (C9) and need Desktop to confirm.
