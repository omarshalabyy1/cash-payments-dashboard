# 01 · Power Query

Six queries: one connection query, and five that load the model from the Semantic layer (schema `semantic`), one per table. `Instalments` and `State` each run one SQL query that joins a lookup table in, so the model is a star; the first time, Power BI asks **Permission is required to run this native database query** > **Run**. The measures live in a sixth table, `_Measures`. For each one: Home > Get data > Blank query, then Home > Advanced Editor, paste the code, Done, and rename the query (right-click > Rename) to the name in the heading.

The server, database and user are the `warehouse` values in `config/client.yaml`; the code below has the demo values (port 5434, `cash`). For a client, change them in the Warehouse query only.
The first time, Power BI asks for credentials: choose **Database**, user = `warehouse.user`, password = `DB_PASSWORD` in `.env`.
If it asks about encryption, choose to connect without it (the database runs only on your laptop).

| Query | Load | Rows | Why |
|---|---|---|---|
| Warehouse | No (Enable load off) | | The connection, written once so every table uses the same server |
| Instalments | Yes | 296,425 | The fact: one row per instalment, with its customer's state and late flag |
| Date | Yes | 1,827 | The calendar, built in SQL from the fixed range in `config/client.yaml`; used as cash date and as order date |
| Payment Method | Yes | 5 | Readable method names, in the report's order |
| Instalment Status | Yes | 3 | Received, Due, Never paid |
| State | Yes | 27 | State names, each with its region |

Columns are renamed in the model, not in the query: each model column names the warehouse column it reads (`sourceColumn`), so a query, a measure and the SQL checks use the warehouse words and the report uses Title Case.

## Warehouse (connection only, do not load)

Right-click the query and untick **Enable load**, so it does not become a table.

```m
let
    Source = PostgreSQL.Database("127.0.0.1:5434", "cash")
in
    Source
```

## Instalments (load)

Fact. One row per instalment of a payment: the day its cash lands, its amount, its status, its customer's state and whether the payment was confirmed late. The cash rules live in the warehouse (Gold layer); nothing here redefines them.

```m
let
    Source = Value.NativeQuery(Warehouse, "SELECT f.payment_id, f.instalment_no, f.instalments, o.state_key, f.payment_method_key, f.status_key, f.order_date, f.cash_date, f.amount, o.confirmed_late FROM semantic.fact_instalment f JOIN semantic.dim_orders o ON o.order_key = f.order_key"),
    #"Changed Type" = Table.TransformColumnTypes(Source, {
        {"payment_id", type text},
        {"instalment_no", Int64.Type},
        {"instalments", Int64.Type},
        {"state_key", Int64.Type},
        {"payment_method_key", Int64.Type},
        {"status_key", Int64.Type},
        {"order_date", type date},
        {"cash_date", type date},
        {"amount", Currency.Type},
        {"confirmed_late", type logical}
    })
in
    #"Changed Type"
```

## Date (load)

One row per day of the fixed calendar range, whole years. The date table the report marks as its calendar, used twice: for the day cash lands (active) and for the day an order was placed (inactive).

```m
let
    Source = Warehouse,
    Navigation = Source{[Schema = "semantic", Item = "dim_date"]}[Data],
    #"Selected Columns" = Table.SelectColumns(Navigation, {"date", "year", "year_month", "weekday", "weekday_no"}),
    #"Changed Type" = Table.TransformColumnTypes(#"Selected Columns", {
        {"date", type date},
        {"year", Int64.Type},
        {"year_month", type text},
        {"weekday", type text},
        {"weekday_no", Int64.Type}
    })
in
    #"Changed Type"
```

## Payment Method (load)

One row per way of paying, with its readable name, in the order the report shows them.

```m
let
    Source = Warehouse,
    Navigation = Source{[Schema = "semantic", Item = "dim_payment_method"]}[Data],
    #"Selected Columns" = Table.SelectColumns(Navigation, {"payment_method_key", "payment_method"}),
    #"Changed Type" = Table.TransformColumnTypes(#"Selected Columns", {
        {"payment_method_key", Int64.Type},
        {"payment_method", type text}
    })
in
    #"Changed Type"
```

## Instalment Status (load)

One row per status an instalment can have: Received (on or before the report date), Due (after it) or Never paid.

```m
let
    Source = Warehouse,
    Navigation = Source{[Schema = "semantic", Item = "dim_instalment_status"]}[Data],
    #"Selected Columns" = Table.SelectColumns(Navigation, {"status_key", "status"}),
    #"Changed Type" = Table.TransformColumnTypes(#"Selected Columns", {
        {"status_key", Int64.Type},
        {"status", type text}
    })
in
    #"Changed Type"
```

## State (load)

One row per state of the country, with the region it belongs to.

```m
let
    Source = Value.NativeQuery(Warehouse, "SELECT s.state_key, s.state, r.region FROM semantic.dim_state s JOIN semantic.dim_region r ON r.region_key = s.region_key"),
    #"Changed Type" = Table.TransformColumnTypes(Source, {
        {"state_key", Int64.Type},
        {"state", type text},
        {"region", type text}
    })
in
    #"Changed Type"
```

Then Home > Close & Apply. Expected row counts (Table view, bottom left): Instalments 296,425; Date 1,827; Payment Method 5; Instalment Status 3; State 27.

## _Measures (load)

A table that only holds the measures. Home > Enter data, name it `_Measures`, click Load. After you paste the first measure into it (step 03), delete its `Column1`.
