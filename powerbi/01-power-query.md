# 01 · Power Query

Eight queries: one connection query, and seven that load the model from the Semantic layer (schema `semantic`), one per table. The measures live in a ninth table, `_Measures`. For each one: Home > Get data > Blank query, then Home > Advanced Editor, paste the code, Done, and rename the query (right-click > Rename) to the name in the heading.

The server, database and user are the `warehouse` values in `config/client.yaml`; the code below has the demo values (port 5434, `cash`). For a client, change them in the Warehouse query only.
The first time, Power BI asks for credentials: choose **Database**, user = `warehouse.user`, password = `DB_PASSWORD` in `.env`.
If it asks about encryption, choose to connect without it (the database runs only on your laptop).

| Query | Load | Rows | Why |
|---|---|---|---|
| Warehouse | No (Enable load off) | | The connection, written once so every table uses the same server |
| Instalments | Yes | 296,425 | The fact: one row per instalment |
| Orders | Yes | 99,441 | The order header: state and late flag |
| Date | Yes | 1,827 | The calendar, built in SQL from the fixed range in `config/client.yaml`; used as cash date and as order date |
| Payment Method | Yes | 5 | Readable method names, in the report's order |
| Instalment Status | Yes | 3 | Received, Due, Never paid |
| State | Yes | 27 | State names and the region key |
| Region | Yes | 5 | The five regions |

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

Fact. One row per instalment of a payment: the day its cash lands, its amount and its status. The cash rules live in the warehouse (Gold layer); nothing here redefines them.

```m
let
    Source = Warehouse,
    Navigation = Source{[Schema = "semantic", Item = "fact_instalment"]}[Data],
    #"Selected Columns" = Table.SelectColumns(Navigation, {"payment_id", "instalment_no", "instalments", "order_key", "payment_method_key", "status_key", "order_date", "cash_date", "amount"}),
    #"Changed Type" = Table.TransformColumnTypes(#"Selected Columns", {
        {"payment_id", type text},
        {"instalment_no", Int64.Type},
        {"instalments", Int64.Type},
        {"order_key", Int64.Type},
        {"payment_method_key", Int64.Type},
        {"status_key", Int64.Type},
        {"order_date", type date},
        {"cash_date", type date},
        {"amount", Currency.Type}
    })
in
    #"Changed Type"
```

## Orders (load)

Order header. One row per order, with the state of its customer and whether its payment was confirmed late. The late rule lives in the warehouse (Gold layer).

```m
let
    Source = Warehouse,
    Navigation = Source{[Schema = "semantic", Item = "dim_orders"]}[Data],
    #"Selected Columns" = Table.SelectColumns(Navigation, {"order_key", "state_key", "confirmed_late"}),
    #"Changed Type" = Table.TransformColumnTypes(#"Selected Columns", {
        {"order_key", Int64.Type},
        {"state_key", Int64.Type},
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

One row per state, with the region it belongs to. Level 2 of the chain Region > State > Order > Instalment.

```m
let
    Source = Warehouse,
    Navigation = Source{[Schema = "semantic", Item = "dim_state"]}[Data],
    #"Selected Columns" = Table.SelectColumns(Navigation, {"state_key", "state", "region_key"}),
    #"Changed Type" = Table.TransformColumnTypes(#"Selected Columns", {
        {"state_key", Int64.Type},
        {"state", type text},
        {"region_key", Int64.Type}
    })
in
    #"Changed Type"
```

## Region (load)

One row per region of the country. The top of the chain Region > State > Order > Instalment.

```m
let
    Source = Warehouse,
    Navigation = Source{[Schema = "semantic", Item = "dim_region"]}[Data],
    #"Selected Columns" = Table.SelectColumns(Navigation, {"region_key", "region"}),
    #"Changed Type" = Table.TransformColumnTypes(#"Selected Columns", {
        {"region_key", Int64.Type},
        {"region", type text}
    })
in
    #"Changed Type"
```

Then Home > Close & Apply. Expected row counts (Table view, bottom left): Instalments 296,425; Orders 99,441; Date 1,827; Payment Method 5; Instalment Status 3; State 27; Region 5.

## _Measures (load)

A table that only holds the measures. Home > Enter data, name it `_Measures`, click Load. After you paste the first measure into it (step 03), delete its `Column1`.
