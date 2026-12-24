# 06 · Checks

Every number below comes from `analysis/analysis.ipynb` (section 5) and is checked by the SQL query under it, which reads the Semantic layer (schema `semantic`, the tables Power BI imports) or the Analytical layer (schema `analytical`, the totals).
They are the demo data's numbers. For a client, run the notebook on their data and copy its section 5 into this file; the example month is `report.check_month` in `config/client.yaml`.
If a card shows anything else, the build has a mistake; the usual causes are at the bottom.

Run a query from the repo folder, with the warehouse up:

```bash
docker compose exec db psql -U cash -d cash -c "<paste the query here>"
```

## Step 0 · Baseline before the model redesign (2026-12-09)

Captured by `python analysis/baseline.py --capture` from the three Olist files and the two mapping files, with no database: the repo's own `sql/2_silver.sql` and `sql/3_gold.sql` run on DuckDB (a few mechanical edits, listed in `adapt()`; the cent split is done in whole cents so it matches Postgres exactly). The result is `powerbi/baseline.json`, taken **before** any model file changed. It agrees with the figures of C2 to C8 below to the cent, which proves the replay is faithful.

| Figure | Baseline |
|---|---|
| Instalment rows / payments | 296,425 / 103,886 |
| Paid in total | 16,008,872.12 |
| Cash in (received by 3 Sep 2018) | 14,415,391.61 |
| Still due on instalments | 1,556,350.74 |
| Never paid | 37,129.77 (175 payments) |
| Payments confirmed / late / late rate | 103,711 / 2,301 / 2.2% |
| Money in late payments | 353,690.84 |
| Cash in, 1 to 31 May 2018 | 1,117,998.16 (7,334 confirmed, 99 late) |

The file also holds cash in per day (640 days), by month of order, by payment method, region and state, still due per month, late payments and money by method and region, the shares behind the tooltips, the 2,301-row late table (as a hash), and one hash over every instalment row with every column the report reads. After the redesign `python analysis/baseline.py` joins the new tables back together, recomputes all of it and must print `identical to powerbi/baseline.json`.

## C1 · Row counts after Close & Apply

Table view, row count at the bottom left: Instalments 296,425; Orders 99,441; Date 1,827; Payment Method 5; Instalment Status 3; State 27; Region 5 (also in `numbers.json`).

```sql
select (select count(*) from semantic.fact_instalment) as instalments, (select count(*) from semantic.dim_orders) as orders,
       (select count(*) from semantic.dim_date) as dates, (select count(*) from semantic.dim_payment_method) as payment_methods,
       (select count(*) from semantic.dim_instalment_status) as statuses, (select count(*) from semantic.dim_state) as states,
       (select count(*) from semantic.dim_region) as regions;
```

## Page 1 · Daily cash

**C2 · Cards with no slicer selected** and **C3 · cards with the date slicer on 1 May to 31 May 2018:**

| Visual | C2 · No slicer selected | C3 · Date slicer 1 May to 31 May 2018 |
|---|---|---|
| Cash in | 14.42M (14,415,391.61) | 1.12M (1,117,998.16) |
| Payments confirmed | 103,711 | 7,334 |
| Late payments | 2,301 | 99 |
| Late rate | 2.2% | 1.3% |
| Report date | 3 Sep 2018 | 3 Sep 2018 |

```sql
with f as (
    select f.*, s.status, o.confirmed_late as is_late
    from semantic.fact_instalment f
    join semantic.dim_instalment_status s on s.status_key = f.status_key
    join semantic.dim_orders o            on o.order_key = f.order_key
)
select sum(amount) filter (where status = 'Received') as cash_in,
       count(*) filter (where instalment_no = 1 and status = 'Received') as payments_confirmed,
       count(*) filter (where instalment_no = 1 and status = 'Received' and is_late) as late_payments,
       round(100.0 * count(*) filter (where instalment_no = 1 and status = 'Received' and is_late)
             / count(*) filter (where instalment_no = 1 and status = 'Received'), 1) as late_rate_pct
from f;
-- for May 2018, add before the semicolon: where cash_date between '2018-05-01' and '2018-05-31'
```

**C4 · Cash in by payment method** (no slicer; tooltip = share):

| Payment method | Cash in | Share |
|---|---|---|
| Credit card | 10,975,162.62 | 76.1% |
| Boleto (bank slip) | 2,865,633.94 | 19.9% |
| Voucher | 356,605.26 | 2.5% |
| Debit card | 217,989.79 | 1.5% |

```sql
select payment_method, cash_in, round(100.0 * cash_in / sum(cash_in) over (), 1) as share_pct
from analytical.cash_by_method where cash_in is not null order by cash_in desc;
```

**C5 · Cash in by region** (no slicer; tooltip = share):

| Region | Cash in | Share |
|---|---|---|
| Southeast | 9,342,516.46 | 64.8% |
| South | 2,085,427.96 | 14.5% |
| Northeast | 1,686,567.07 | 11.7% |
| Central-West | 922,523.27 | 6.4% |
| North | 378,356.85 | 2.6% |

```sql
select region, cash_in, round(100.0 * cash_in / sum(cash_in) over (), 1) as share_pct
from analytical.cash_in_by_region order by cash_in desc;
```

## Page 2 · Due and late

**C6 · Cards and the table total, no slicer selected:**

| Visual | No slicer selected |
|---|---|
| Still due on instalments | 1.56M (1,556,350.74) |
| Never paid | 37.1K (37,129.77) |
| Money in late payments | 353.7K (353,690.84) |
| Late payments table: Amount total | 353,690.84 |

```sql
with f as (
    select f.*, s.status, o.confirmed_late as is_late
    from semantic.fact_instalment f
    join semantic.dim_instalment_status s on s.status_key = f.status_key
    join semantic.dim_orders o            on o.order_key = f.order_key
)
select sum(amount) filter (where status = 'Due') as still_due,
       sum(amount) filter (where status = 'Never paid') as never_paid,
       sum(amount) filter (where is_late) as late_amount,
       max(cash_date) filter (where status = 'Received') as report_date
from f;
```

**C7 · Still due by month**, the first four columns:

| Month | Still due |
|---|---|
| 2018-09 | 451,045.10 |
| 2018-10 | 358,412.19 |
| 2018-11 | 252,853.90 |
| 2018-12 | 180,381.17 |

```sql
select year_month, still_due
from analytical.cash_by_month where still_due > 0 order by year_month limit 4;
```

**C8 · Late payments by method** (matrix):

| Payment method | Payments confirmed | Late payments | Late rate | Late amount |
|---|---|---|---|---|
| Credit card | 76,739 | 429 | 0.6% | 88,672.94 |
| Boleto (bank slip) | 19,754 | 1,796 | 9.1% | 258,740.57 |
| Voucher | 5,689 | 47 | 0.8% | 3,093.70 |
| Debit card | 1,529 | 29 | 1.9% | 3,183.63 |
| Total | 103,711 | 2,301 | 2.2% | 353,690.84 |

```sql
select payment_method, payments_confirmed, late_payments,
       round(100.0 * late_payments / payments_confirmed, 1) as late_rate_pct, late_amount
from analytical.cash_by_method where payments_confirmed > 0 order by sort_order;
```

## C9 · The order-date role (the two `USERELATIONSHIP` measures)

Put `Date[Year Month]` on the rows of a table with [Cash In by Order Date] and [Still Due by Order Date], no slicer. Each month is the day the order was placed, so the totals across all months must equal Cash In (14,415,391.61) and Still Due (1,556,350.74).

| Order month | Cash In by Order Date | Still Due by Order Date |
|---|---|---|
| 2017-11 | 1,185,995.99 | 7,896.77 |
| 2018-05 | 954,475.84 | 199,460.62 |
| 2018-08 | 539,043.86 | 465,795.25 |
| all 25 months | 14,415,391.61 | 1,556,350.74 |

```sql
with f as (
    select f.*, s.status, o.confirmed_late as is_late
    from semantic.fact_instalment f
    join semantic.dim_instalment_status s on s.status_key = f.status_key
    join semantic.dim_orders o            on o.order_key = f.order_key
)
select to_char(order_date, 'YYYY-MM') as order_month,
       sum(amount) filter (where status = 'Received') as cash_in_by_order_date,
       sum(amount) filter (where status = 'Due') as still_due_by_order_date
from f group by 1 order by 1;
```

## If a number is off

- **Cash in or Still due too high or too low:** `amount` is not Fixed decimal number, or a status filter in a measure has a typo ("Received", "Due", "Never paid" are case sensitive in the data).
- **Payments confirmed counts every instalment:** the `instalment_no = 1` filter is missing from the measure.
- **Dates split into Year, Quarter, Month:** Auto date/time is still on (see `README.md`, before you start).
- **The May 2018 numbers do not change with the slicer:** the relationship `Date[Date]` → `Instalments[Cash Date]` is missing or inactive.
- **Shares do not add up to 100%:** the tooltip uses `[Share of Cash In %]`, not a quick measure. If every region bar shows 100%, `ALLSELECTED ( Region )` is missing from that measure.
- **Cash In by Order Date equals Cash In in every month:** the `Order Date` relationship is not the inactive one, or the measure lost its `USERELATIONSHIP`.

## Where each check appears in the Power BI project (`cash-collection.pbip`)

The two pages are the ones in [04-pages.md](04-pages.md); the page tabs are now questions: "When does the cash actually arrive?" (Daily cash) and "What is still due, and who pays late?" (Due and late). The visual numbers (#) are unchanged.
These are the repo's numbers from the notebook; they have not been compared with a refreshed Power BI Desktop yet.

## After the redesign (2026-12-09)

`python analysis/baseline.py` rebuilds the five layers on DuckDB from the same files, joins the new tables back together and compares every figure of Step 0 with `baseline.json`: **identical** (the primary, unique and foreign keys of `sql/4_semantic.sql` hold, and `sql/5_analytical.sql` and the closing check of `load.py` give the same totals). The DAX measures themselves were not run: that needs Power BI Desktop.

