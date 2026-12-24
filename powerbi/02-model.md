# 02 · Model

One fact table in the middle, the order header and five small tables around it, and a table for the measures. It is written as TMDL in `cash-collection.SemanticModel/definition/`; open **Model view** to see it laid out as the diagram below (`diagramLayout.json`: the fact in the middle, Date above it, the chain Orders > State > Region to its right).

![Semantic model: the Instalments fact in the middle, Date twice (cash date active, order date dashed), Payment Method, Instalment Status and the Orders header with State and Region](../docs/star-schema.drawio.svg)

The diagram and `diagramLayout.json` are drawn from the TMDL files by `python powerbi/diagram.py`; the editable draw.io source is inside `docs/star-schema.drawio.svg` ([app.diagrams.net](https://app.diagrams.net)). Row counts come from [`numbers.json`](numbers.json) (`python analysis/baseline.py --counts`).

## Process and grain

| Table | Kind | Business process and grain (one row per) | Rows |
|---|---|---|---|
| `Instalments` | Fact | Cash landing: one row per **instalment of a payment**. A payment of 3 instalments is 3 rows; a payment in one instalment is 1. `Amount` adds up across every dimension, days included. | 296,425 |
| `Orders` | Header | One row per **order**: the state of its customer and whether its payment was confirmed late. | 99,441 |
| `Date` | Dimension, role-playing | One row per **calendar day**, 1 Jan 2016 to 31 Dec 2020. Used as the cash date (active) and the order date (inactive). | 1,827 |
| `Payment Method` | Dimension | One row per **way of paying** (credit card, boleto, voucher, debit card, not defined). | 5 |
| `Instalment Status` | Dimension | One row per **status** an instalment can have: Received, Due, Never paid. | 3 |
| `State` | Dimension, hierarchy level | One row per **state** of the country, with its region. | 27 |
| `Region` | Dimension, hierarchy level | One row per **region** of the country. | 5 |
| `_Measures` | Measures | Holds the 14 measures only (one hidden placeholder column). | 0 |

Why every table is in the model: `Instalments` feeds every amount; `Orders` holds the late flag that Late Payments, Late Rate and Late Amount read and the state that the Region slicer reaches the money through; `Date` is the date slicer and the axes of both pages; `Payment Method` is a slicer and two axes; `Instalment Status` is what Cash In, Still Due and Never Paid filter on; `State` and `Region` are the Region slicers, the region bar and the State and Region columns of the late table. No table is without a relationship and a use.

## Relationships

All one to many, single direction, from the one side to the many side. No bridge, no bidirectional filter, no ambiguous path: there is one inactive relationship, and no two active paths join the same pair of tables.

| From (many) | To (one) | Cardinality | Direction | Active |
|---|---|---|---|---|
| `Instalments`[Cash Date] | `Date`[Date] | many to one | single | yes |
| `Instalments`[Order Date] | `Date`[Date] | many to one | single | **no** (used by `USERELATIONSHIP`) |
| `Instalments`[Order Key] | `Orders`[Order Key] | many to one | single | yes |
| `Instalments`[Payment Method Key] | `Payment Method`[Payment Method Key] | many to one | single | yes |
| `Instalments`[Status Key] | `Instalment Status`[Status Key] | many to one | single | yes |
| `Orders`[State Key] | `State`[State Key] | many to one | single | yes |
| `State`[Region Key] | `Region`[Region Key] | many to one | single | yes |

The longest chain is Region > State > Orders > Instalments: 3 hops from the fact, keys hidden.

## What I checked in the data (S3)

All from the three Olist files, by script (DuckDB, `analysis/baseline.py`):

- **Grain of the fact.** 103,886 payments (order id plus payment number, unique), 99,440 orders with at least one payment, 2,961 orders paid in more than one way. Each payment expands into `payment_installments` rows (0 is read as 1): 296,425 rows.
- **Orders header (M3).** 99,441 orders, each with one customer record, so the header is one row per order and it exists. One order has no payment in the file: it is in the header and has no instalments, which is harmless (a header without lines).
- **Customer table: not added.** The source customer id is 1 to 1 with the order (99,441 ids for 99,441 orders), so a table keyed on it would repeat `Orders` row for row. The person behind it is `customer_unique_id` (96,096 people), but that column is outside the input contract of `load.py` and `data/input/README.md`, it is an unreadable hash with no attribute beside it, and **39 people appear under two different states** (122 under two cities), so their state cannot sit on a customer table. The state belongs to the order, which is where it is. No measure or visual would read a customer table (M10).
- **Region (M4).** `regions.csv` maps each of the 27 state codes to one of 5 regions, so State > Region is a true hierarchy: normalized, 2 levels. The city is in the customers file, but it has 4,119 values and nothing in the report uses it, so it is left out.
- **Small repeating attributes (M7).** The payment method (5 values) and the status (3 values) are their own tables with whole-number keys. The late flag stays on `Orders` as a true/false column, because it is a property of the order, not a list of things.
- **Bridge (M6): none.** An instalment belongs to one order, one payment method and one status; an order has one state. There is no many-to-many in the data, so no bridge and no bidirectional filter.
- **Order status (delivered, canceled, ...).** The orders file has it, but the report asks nothing about it, and every payment counts whatever the order became; it is not in the model (M10).

## The second-fact check (M2)

I checked whether payments and instalments are two processes, as in orders plus payments, and decided on one fact:

- **A payment fact would hold the same money twice.** The instalments are the payment split by an assumed schedule (the source gives the number of instalments, not the dates). The sum of the instalments of a payment is its value to the cent, so a payment fact and the instalment fact would both add up to BRL 16,008,872.12, and a reader adding both would double count.
- **Everything the report asks sits at instalment grain or above.** Money by day, status and method need the instalment; payments confirmed counts the first instalment of each payment (one per payment); late is a property of the order.
- **What would change my mind:** real payment dates per instalment from the client, or refunds and chargebacks. Then a payment fact (grain: payment) and a settlement fact (grain: instalment) would be two processes.

The payment-level attributes (`Payment Id`, the number of instalments) stay on the fact as degenerate columns, because they are labels of the payment, with no other attribute to carry in a header of their own.

## The second date role (M5)

The source has no due date for an instalment (README, Limits). For an instalment that is Due, the cash date is the scheduled date; for one that is Received, it is when the money came. So the "due" role of the brief is the cash date itself. The second role the data really has is the **order date** (the day the order was placed). `Date` is linked once to each:

- `Instalments`[Cash Date] to `Date`[Date]: **active**. Every measure of the report (cash by day, still due by month, the date slicer) reads it.
- `Instalments`[Order Date] to `Date`[Date]: **inactive**. Two measures switch to it with `USERELATIONSHIP`: **Cash In by Order Date** (how much of the money has arrived for the orders placed in a period) and **Still Due by Order Date** (how much is still to come for them). Both sit in the display folder `Order date`.

Both date columns are on the fact, so the two roles are two relationships between the same two tables. Activating one switches the other off for that measure; no second path through `Orders` exists. The two measures are on no page of the 2-page spec; they are there for the analysis "does the cash of an order cohort arrive?" and are checked below.

## Keys (M8)

- Every dimension key is a whole number: `Payment Method Key` (1 to 5, in the order the report shows them), `Status Key` (1 Received, 2 Due, 3 Never paid), `State Key`, `Region Key` and `Order Key` (numbered by sorted source code). The date is its own key: a date is a whole number, and the date table needs the date column to be marked. The source codes (order id, state code) stay in the warehouse dimensions so the fact can be loaded from Gold; the model does not import them, since no visual or measure reads them.
- No fact row has a missing key: `sql/4_semantic.sql` declares the primary and foreign keys, and `python analysis/baseline.py` tests them on the same SQL (every key unique, every foreign key found). So no Unknown member (key -1) was added: it would only put an empty entry in every slicer.
- **One deliberate gap: `Instalments`[Cash Date].** A payment that was never confirmed has no cash date (354 instalment rows, 175 payments, BRL 37,129.77). A date column cannot hold an "Unknown" day without making one up, which would put money on a day in the by-day chart, so those rows keep an empty date. They are still counted by `Never Paid` through their status, and they appear under the blank date member in a chart by month.

## Hidden columns

Every key and foreign key is hidden (the five `... Key` columns of the fact and the dimensions, `Order Date` and `Cash Date`), as are the amounts used only by measures (`Amount`), `Instalment No` and `Weekday No`. `Order Date` is hidden but the late payments table still shows it (a hidden column can be used in a visual). Visible: `Payment Id`, `Payment Instalments`, `Confirmed Late`, the names, `Date`, `Year`, `Year Month`, `Weekday` (`Year` and `Weekday` are calendar attributes that no visual uses yet; they were in the old model too). Implicit measures are off (`discourageImplicitMeasures`): every number comes from a measure in [03-measures.dax](03-measures.dax). Every table, column and measure has a description (Model view tooltips; `python powerbi/check_model.py` counts them: 49 of 49).

## Mark the date table

Select `Date` > Table tools > Mark as date table > Date column: `Date`. The TMDL already holds `dataCategory: Time` and `isKey` on `Date`[Date]; confirm it in Desktop. The date table comes from the Semantic layer (`semantic.dim_date`, a fixed range set in `config/client.yaml`, never the MIN and MAX of the fact); there is no DAX calendar.

## Sort by column and formats

| Column | Sort by | Why |
|---|---|---|
| `Date`[Weekday] | `Date`[Weekday No] | Monday to Sunday, not alphabetical |
| `Payment Method`[Payment Method] | `Payment Method`[Payment Method Key] | Credit card first, the order used everywhere in the repo |
| `Instalment Status`[Status] | `Instalment Status`[Status Key] | Received, Due, Never paid |

Dates `d mmm yyyy`, whole numbers `0`, `Amount` `#,0.00` (Fixed decimal number, set in Power Query).

## Display folders

| Folder | Measures |
|---|---|
| Cash | Payments, Total Paid, Cash In, Still Due, Never Paid, Share of Cash In %, Payments Confirmed |
| Late | Late Payments, Late Rate %, Late Amount, Confirmed Date |
| Dates | Report Date |
| Order date | Cash In by Order Date, Still Due by Order Date |

## Where the tables come from

Power BI reads one table per model table from the Semantic layer of the warehouse (`sql/4_semantic.sql`), through the shared `Warehouse` query: `fact_instalment`, `dim_orders`, `dim_date`, `dim_payment_method`, `dim_instalment_status`, `dim_state`, `dim_region`. Column names in the model are Title Case; the warehouse keeps its snake_case names and each TMDL column names its `sourceColumn` ([01-power-query.md](01-power-query.md)).

## What changed from the old model (5 tables, 3 relationships, one flat fact)

| Old | New | Why |
|---|---|---|
| `fact_instalment` with `payment_type` and `customer_state` text keys, `status` and `is_late` as columns | `Instalments` with whole-number keys to `Orders`, `Payment Method`, `Instalment Status` | M8, M7; the fact is narrower and holds no text keys |
| (no order table) | `Orders` header: state and `Confirmed Late` | M3; the late flag is a property of the order |
| `dim_state` with the region as a column | `State` > `Region` | M4 |
| `status` text on the fact, `is_late` on the fact | `Instalment Status` table, `Orders`[Confirmed Late] | M7, M3 |
| `dim_date` on `cash_date` only; `order_date` with no relationship | `Date` twice: cash date active, order date inactive with two `USERELATIONSHIP` measures | M5 |
| 12 measures, 9 of 21 objects described | 14 measures, every table, column and measure described, folders by question | M11 |
| 3 relationships | 7 (one inactive) | |
| `dim_` and `fact_` names | Title Case table and column names | M11 |

Not added, on purpose: a customer table, a payment fact, a bridge, an order-status table (all explained above), and an Unknown member (no key is missing).

Trade-off: more tables mean more hops. A Region slicer now reaches the money through State, Orders and Instalments (3 hops) instead of one. The model is small (296,425 fact rows, 99,441 order rows), so no speed claim is made and none was measured.

## Rows to check after the first refresh

Table view in Desktop: Instalments 296,425; Orders 99,441; Date 1,827; Payment Method 5; Instalment Status 3; State 27; Region 5. Same as `numbers.json`.
