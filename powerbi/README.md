# Power BI report: cash collection

A finished Power BI Project (PBIP): `cash-collection.pbip`, with the model as TMDL in `cash-collection.SemanticModel/` and the report as PBIR in `cash-collection.Report/`. Open the `.pbip` file in Power BI Desktop. No data is stored in it: Desktop reads the warehouse on the first refresh.

It is the repo's own spec, unchanged in content: 2 pages and 22 visuals at the positions in [04-pages.md](04-pages.md), the 12 measures of [03-measures.dax](03-measures.dax), the 5 queries of [01-power-query.md](01-power-query.md) (plus the `_Measures` table), the model of [02-model.md](02-model.md), the theme [05-theme.json](05-theme.json) and the interactions of [07-interactions.md](07-interactions.md). What changed is the wording: the page tabs and every visual title are now the owner's question, who shipped and invoiced but cannot see when the cash arrives.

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

Checked on the files, on this 2-page version: `pbip_check.py` (0 errors; its warnings are the warehouse names kept on purpose), `validate_pbip.py` (0 errors), the `pbip-validator` agent (0 errors: all 28 report JSON files validate against Microsoft's published schemas, visuals on visualContainer 2.13.0; TMDL validator "Valid TMDL, 0 errors"; every field a visual uses exists in the model), and DAX Formatter (the 12 measures valid).

**Not checked: nothing has been opened in Power BI Desktop.** Free RAM was 2.4 to 3.9 GB (the rule asks for more than 6 GB), Docker was not running, and the Olist files, `.env` and the warehouse are not on the machine that built this. So no refresh ran, no number was recomputed and no screenshot exists. The numbers in [06-checks.md](06-checks.md) are the repo's own, from `analysis/analysis.ipynb`.

## Your steps

1. Warehouse: put the three Olist CSV files in `data/input/`, `cp .env.example .env`, `docker compose up -d`, `python load.py` (ends with `check passed`).
2. Close other heavy apps, then open `powerbi/cash-collection.pbip`. If Desktop shows an error, note the exact message and file and send it back.
3. Credentials: Database, user `cash`, password = `DB_PASSWORD` from `.env`; if it asks about encryption, connect without it. Home > Refresh.
4. Table view row counts: fact_instalment 296,425; dim_date 1,827; dim_payment_method 5; dim_state 27. Then check every card against [06-checks.md](06-checks.md) (C1 to C8; the card numbers are the same, only the labels are questions).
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
| A measure | `definition/tables/_Measures.tmdl` (each has a `///` description) |
| Late threshold, calendar, cash rules | Not in the report: `config/client.yaml` and `sql/3_gold.sql`, then `python load.py` |
| Colours | `05-theme.json` (`python theme.py` rewrites it from `config/client.yaml`), then copy it over `cash-collection.Report/StaticResources/RegisteredResources/DailyCashTheme.json`; the drawn cards use `brand/brand.json` |
| A visual | `cash-collection.Report/definition/pages/<page>/visuals/<name>/visual.json` (names `p1v06CashIn` = page 1, visual #06), or in Desktop |

## Known gaps

- Property values the validator could not confirm without Desktop (Desktop ignores unknown ones silently): line `lineStyles.lineChartType` smooth (about 80% sure), the day axis type `Scalar` (about 65%), the matrix colour rule (`values` with a `FillRule`, about 80%), the Between date slicer (about 85%). If a line is not smooth or a cell is not coloured, that is the property to fix.
- Months with payments never confirmed have no cash date, so they fall under the blank date member in charts by month.
- Table and column names stay the warehouse names (`fact_instalment`, `payment_method`), as 02-model.md says, so the checker warns "loose name".
