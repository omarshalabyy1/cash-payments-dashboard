# Build state: cash-collection (hub powerbi-dashboard), 2026-12-08

Scope (set by the session that started this build): the repo's own spec wins. 2 pages, 22 visuals, 12 measures, 5 queries; no cover page, no extra pages. Titles are business questions.
No client named, no logo (fallback palette: config/client.yaml report.colours).

- S0: PBIP written by hand (TMDL model, PBIR report); formats copied from a Desktop-saved report (pbir-format example K201-MonthSlicer). The hub rule "never create a PBIP from scratch" and the pbip skills' "use the pbir CLI" (banned by licence) were not followed because the task asked for the files directly.
- S1 to S3: brief = README and powerbi/01-08; design brief 03-design-brief.md.
- S4: theme = the repo's 05-theme.json, registered as DailyCashTheme.json.
- S5 to S6: drawn backgrounds (backgrounds/*.svg, 2560 x 1440 PNG), 3D icons on the KPI tiles. No sidebar, no cover, no navigation buttons (04-pages.md).
- S8 to S10: queries and model per 01 and 02, measures per 03 (12), DAX checked with DAX Formatter.
- S11: 22 native visuals at the 04-pages.md positions; interactions per 07-interactions.md.
- S12 files checked: pbip_check 0 errors, validate_pbip 0 errors, own parse and field-reference script, pbip-validator agent on the 2-page version (0 errors). Desktop part NOT done: free RAM 2.4 to 3.9 GB (guard: above 6 GB), Docker down, Olist CSVs, .env and warehouse absent. No refresh, no numbers, no screenshots.
- S13: README.md.

Open: Omar starts the warehouse, opens the PBIP, refreshes, checks 06-checks.md, takes the two screenshots.
