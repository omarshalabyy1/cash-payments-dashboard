# Build state: cash-collection (hub powerbi-dashboard)

## 2026-12-08: first build

Scope (set by the session that started this build): the repo's own spec wins. 2 pages, 22 visuals, 12 measures, 5 queries; no cover page, no extra pages. Titles are business questions.
No client named, no logo (fallback palette: config/client.yaml report.colours).

- S0: PBIP written by hand (TMDL model, PBIR report); formats copied from a Desktop-saved report (pbir-format example K201-MonthSlicer). The hub rule "never create a PBIP from scratch" and the pbip skills' "use the pbir CLI" (banned by licence) were not followed because the task asked for the files directly.
- S1 to S3: brief = README and powerbi/01-08; design brief 03-design-brief.md.
- S4: theme = the repo's 05-theme.json, registered as DailyCashTheme.json.
- S5 to S6: drawn backgrounds (backgrounds/*.svg, 2560 x 1440 PNG), 3D icons on the KPI tiles. No sidebar, no cover, no navigation buttons (04-pages.md).
- S8 to S10: queries and model per 01 and 02, measures per 03, DAX checked with DAX Formatter.
- S11: 22 native visuals at the 04-pages.md positions; interactions per 07-interactions.md.
- S13: README.md.

## 2026-12-09: model redesign (AGENTS.md section 4, M1 to M13)

Not run in Power BI Desktop. Everything below is checked on the files and by script only.

- S0 preflight: the three Olist files were copied from `D:\Learning\Courses\Projects\Olist E commerce\Dataset\` into `data/input/` (git-ignored; originals untouched). Docker stayed off.
- Baseline before any model change: `python analysis/baseline.py --capture` -> `powerbi/baseline.json` (matches the README and 06-checks.md to the cent). Written up in 06-checks.md, "Step 0".
- S2 gaps found: one date role, no order header, region inside the state table, status and late flag as text and boolean on the fact, text keys, 9 of 21 objects described.
- S3 design: 02-model.md (grain, relationships, what was checked, second-fact check). 8 tables, 7 relationships, 14 measures. No customer table, no bridge, no second fact (reasons in 02-model.md).
- S4 pipeline: `sql/4_semantic.sql` and `sql/5_analytical.sql` rewritten, `load.py` closing check and the notebook's first query follow the new tables. Gold and Silver untouched.
- S5/S6 model and report: 8 TMDL tables, `relationships.tmdl`, `model.tmdl`, `diagramLayout.json`; 11 visual.json files re-pointed (fields, filter, sorts); both pages kept.
- S7 numbers: `python analysis/baseline.py` -> "identical to powerbi/baseline.json" (keys hold; analytical views and the load.py check equal the baseline). `numbers.json` holds the row counts.
- S8 docs: 01 to 04, 06 to 08, README, explained.md, the diagram (`python powerbi/diagram.py`), `data-flow.svg`, `how-it-works.svg`, the architecture and data-flow drawings. `docs/data-model.svg` (the old 4-table picture) was deleted: `star-schema.drawio.svg` replaces it.
- Checks that ran: `pbip_check.py` 0 errors 0 warnings; `validate_pbip.py` 0 errors; `powerbi/check_model.py` ok; the `pbip-validator` agent (0 errors, 0 warnings); an independent opus-xhigh verifier re-derived every headline number from the CSVs with plain Python and no repo code: 784 of 784 values equal `baseline.json`, and its read of the DAX and relationships found no ambiguous path.

Pending Docker: `python load.py` against PostgreSQL (the new SQL ran on DuckDB with the keys tested by script; Postgres accepts the same statements, but it was not run), the notebook re-run, the `psql` queries of 06-checks.md.
Pending Desktop (Omar): open the PBIP, refresh, check the row counts and cards against 06-checks.md (C1 to C9), confirm the inactive Order Date relationship and the two `Order Date` measures, confirm Model view shows the saved layout, take the screenshots (including `model-view.png`).
