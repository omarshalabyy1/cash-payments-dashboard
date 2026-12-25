"""Headline numbers of the cash report, computed from the input CSVs, so a redesign cannot change a figure.

The numbers were captured once, before the model was redesigned (`--capture`), and saved in powerbi/baseline.json. After the
rebuild, the default run recomputes them from the redesigned Semantic tables and fails if one differs.

    python analysis/baseline.py --capture   # Gold rules replayed from data/input/*.csv  -> powerbi/baseline.json
    python analysis/baseline.py             # the model's partition queries over sql/4_semantic.sql, joined back to one flat list, vs baseline.json
    python analysis/baseline.py --counts    # row count of every model table -> powerbi/numbers.json

No PostgreSQL and no Docker: the repo's own SQL files (sql/2_silver.sql, 3_gold.sql, 4_semantic.sql) run on DuckDB after a few
mechanical edits (see adapt()). `pip install duckdb pyyaml`. `headline(con)` reads only the view `flat`, so it does not depend on
the table layout: it is the same for the old single fact and for the new tables. It replays what each measure and visual of the
report computes; the DAX itself is not run (that needs Power BI Desktop).
"""
import json
import re
import sys
from pathlib import Path

import duckdb
import yaml

ROOT = Path(__file__).resolve().parent.parent
BASELINE = ROOT / "powerbi" / "baseline.json"
NUMBERS = ROOT / "powerbi" / "numbers.json"
MODEL = ROOT / "powerbi" / "cash-collection.SemanticModel" / "definition" / "tables"
CFG = yaml.safe_load((ROOT / "config" / "client.yaml").read_text(encoding="utf-8"))

# input file -> (table, columns the repo reads), as in load.py
INPUTS = {
    "orders": ("orders", ["order_id", "customer_id", "order_purchase_timestamp", "order_approved_at"]),
    "payments": ("order_payments", ["order_id", "payment_sequential", "payment_type", "payment_installments", "payment_value"]),
    "customers": ("customers", ["customer_id", "customer_state"]),
    "payment_methods": ("payment_methods", ["payment_type", "payment_method", "sort_order"]),
    "regions": ("regions", ["customer_state", "state", "region"]),
}


def adapt(sql):
    """Postgres SQL of this repo -> DuckDB: settings as literals, make_interval and trunc(x, 2) rewritten (the cent split must be exact, as in Postgres numeric)."""
    settings = {"late_after_days": CFG["rules"]["late_after_days"],
                "date_start": f"DATE '{CFG['calendar']['start']}'", "date_end": f"DATE '{CFG['calendar']['end']}'"}
    sql = re.sub(r"current_setting\('client\.(\w+)'\)(::\w+)?", lambda m: str(settings[m.group(1)]), sql)
    sql = re.sub(r"make_interval\(days => (\d+)\)", r"interval '\1 days'", sql)
    sql = re.sub(r"to_char\((\w+), 'YYYY-MM'\)", r"strftime(\1, '%Y-%m')", sql)
    sql = re.sub(r"to_char\((\w+), 'Dy'\)", r"strftime(\1, '%a')", sql)
    sql = re.sub(r"^alter table [^;]*;", "", sql, flags=re.M | re.I)  # DuckDB cannot add keys afterwards: check_keys() tests them
    return sql.replace("trunc(p.payment_value / p.instalments, 2)",
                       "((p.payment_value * 100)::bigint // p.instalments) * 0.01")  # exact cents: DuckDB's / on decimals is a float


def build(files):
    """Load the five input files as Bronze tables (text, as load.py does) and run the given SQL files; returns the connection."""
    con = duckdb.connect()
    con.execute("CREATE SCHEMA bronze")
    for key, (table, columns) in INPUTS.items():
        path = (ROOT / "data" / "input" / CFG["inputs"][key]).as_posix()
        cols = ", ".join(f'"{c}"' for c in columns)
        con.execute(f"CREATE TABLE bronze.{table} AS SELECT {cols} FROM read_csv('{path}', header = true, all_varchar = true, nullstr = '')")
    for name in files:
        con.execute(adapt((ROOT / "sql" / name).read_text(encoding="utf-8")))
    return con


def flat_old(con):
    """The old model: gold.instalment as the old fact, with the method, state and region names the report shows."""
    con.execute("""
        CREATE VIEW flat AS
        SELECT g.payment_id, g.instalment_no, g.instalments, m.payment_method, g.customer_state AS state_code, s.state, s.region,
               g.order_date, g.cash_date, g.amount, g.status, g.is_late
        FROM gold.instalment g
        JOIN silver.payment_methods m USING (payment_type)
        JOIN silver.regions s USING (customer_state)""")


def model_sql(table):
    """The query the model's partition of `table` runs: its native query, or the whole warehouse table."""
    text = (MODEL / f"{table}.tmdl").read_text(encoding="utf-8")
    query = re.search(r'Value\.NativeQuery\(Warehouse, "([^"]*)"', text)
    return query.group(1) if query else "SELECT * FROM " + ".".join(re.search(r'Schema = "(\w+)", Item = "(\w+)"', text).groups())


def flat_new(con):
    """The new model: the fact and every table around it, as the model's queries load them, joined back by key."""
    con.execute(f"""
        CREATE VIEW flat AS
        SELECT f.payment_id, f.instalment_no, f.instalments, m.payment_method, c.state_code, s.state, s.region,
               f.order_date, f.cash_date, f.amount, st.status, f.confirmed_late AS is_late
        FROM ({model_sql("Instalments")}) f
        JOIN ({model_sql("State")}) s                ON s.state_key = f.state_key
        JOIN semantic.dim_state c                    ON c.state_key = f.state_key
        JOIN ({model_sql("Payment Method")}) m       ON m.payment_method_key = f.payment_method_key
        JOIN ({model_sql("Instalment Status")}) st   ON st.status_key = f.status_key""")


# The keys 4_semantic.sql declares for Postgres, tested here because DuckDB cannot add them afterwards.
UNIQUE = {"dim_date": ["date"], "dim_payment_method": ["payment_method_key", "payment_type"], "dim_instalment_status": ["status_key"],
          "dim_region": ["region_key"], "dim_state": ["state_key", "state_code"], "dim_orders": ["order_key", "order_id"]}
FOREIGN = [("fact_instalment", "order_key", "dim_orders", "order_key"),
           ("fact_instalment", "payment_method_key", "dim_payment_method", "payment_method_key"),
           ("fact_instalment", "status_key", "dim_instalment_status", "status_key"),
           ("fact_instalment", "order_date", "dim_date", "date"),
           ("fact_instalment", "cash_date", "dim_date", "date"),
           ("dim_state", "region_key", "dim_region", "region_key"),
           ("dim_orders", "state_key", "dim_state", "state_key")]


def check_keys(con):
    """Primary keys unique and not empty, every foreign key present in its dimension (an empty cash_date is the one allowed gap)."""
    problems = [f"semantic.{t}.{c} is not unique or has an empty value" for t, cols in UNIQUE.items() for c in cols
                if one(con, f"SELECT count(*) - count(DISTINCT {c}) + count(*) - count({c}) FROM semantic.{t}")]
    if one(con, "SELECT count(*) - count(DISTINCT (payment_id, instalment_no)) FROM semantic.fact_instalment"):
        problems.append("semantic.fact_instalment (payment_id, instalment_no) is not unique")
    for t, c, parent, key in FOREIGN:
        if one(con, f"SELECT count(*) FROM semantic.{t} WHERE {c} IS NOT NULL AND {c} NOT IN (SELECT {key} FROM semantic.{parent})"):
            problems.append(f"semantic.{t}.{c} points at a missing semantic.{parent}.{key}")
        empty = one(con, f"SELECT count(*) FROM semantic.{t} WHERE {c} IS NULL")
        if empty and (t, c) != ("fact_instalment", "cash_date"):
            problems.append(f"semantic.{t}.{c} has {empty} empty values")
    return problems


def check_views(con, base):
    """The analytical views of sql/5_analytical.sql and the closing check of load.py, against the baseline."""
    a = base
    got = {
        "cash_by_method": table(con, "SELECT payment_method, cash_in FROM analytical.cash_by_method WHERE cash_in IS NOT NULL ORDER BY 1"),
        "cash_in_by_region": table(con, "SELECT region, cash_in FROM analytical.cash_in_by_region ORDER BY 1"),
        "payments_confirmed": table(con, "SELECT payment_method, payments_confirmed FROM analytical.cash_by_method WHERE payments_confirmed > 0 ORDER BY 1"),
        "late_payments": table(con, "SELECT payment_method, late_payments FROM analytical.cash_by_method WHERE payments_confirmed > 0 ORDER BY 1"),
        "late_amount": table(con, "SELECT payment_method, late_amount FROM analytical.cash_by_method WHERE late_amount IS NOT NULL ORDER BY 1"),
        "still_due_by_month": table(con, "SELECT year_month, still_due FROM analytical.cash_by_month WHERE still_due > 0 ORDER BY 1"),
    }
    want = {
        "cash_by_method": {k: v for k, v in a["cash_in_by_method"].items() if v is not None},
        "cash_in_by_region": a["cash_in_by_region"],
        "payments_confirmed": {k: v for k, v in a["payments_confirmed_by_method"].items() if v},
        "late_payments": {k: v for k, v in a["late_payments_by_method"].items() if k in got["late_payments"]},
        "late_amount": {k: v for k, v in a["late_amount_by_method"].items() if v is not None},
        "still_due_by_month": a["still_due_by_month"],
    }
    problems = compare(want, got)
    # the closing check of load.py, as written there
    payments, received, due, never = con.execute("""
        select count(distinct f.payment_id),
               coalesce(sum(f.amount) filter (where s.status = 'Received'), 0),
               coalesce(sum(f.amount) filter (where s.status = 'Due'), 0),
               coalesce(sum(f.amount) filter (where s.status = 'Never paid'), 0)
        from semantic.fact_instalment f
        join semantic.dim_instalment_status s on s.status_key = f.status_key""").fetchone()
    total = one(con, "SELECT sum(payment_value::numeric(12, 2)) FROM bronze.order_payments")
    if payments != a["payments"] or received + due + never != total:
        problems.append(f"load.py check: payments {payments} vs {a['payments']}, parts {received + due + never} vs source {total}")
    return problems


def one(con, sql):
    return con.execute(sql).fetchone()[0]


def table(con, sql):
    """Two-column query -> {key: number}."""
    return {str(k): float(v) if v is not None else None for k, v in con.execute(sql).fetchall()}


CONFIRMED = "instalment_no = 1 AND status = 'Received'"  # a payment is confirmed once, on its first instalment


def headline(con):
    day1, day2 = "2018-05-01", "2018-05-31"  # report.check_month, the date slicer example of powerbi/06-checks.md
    out = {
        "instalment_rows": one(con, "SELECT count(*) FROM flat"),
        "payments": one(con, "SELECT count(DISTINCT payment_id) FROM flat"),
        "total_paid": one(con, "SELECT sum(amount) FROM flat"),
        "cash_in": one(con, "SELECT sum(amount) FILTER (WHERE status = 'Received') FROM flat"),
        "still_due": one(con, "SELECT sum(amount) FILTER (WHERE status = 'Due') FROM flat"),
        "never_paid": one(con, "SELECT sum(amount) FILTER (WHERE status = 'Never paid') FROM flat"),
        "never_paid_payments": one(con, "SELECT count(DISTINCT payment_id) FILTER (WHERE status = 'Never paid') FROM flat"),
        "payments_confirmed": one(con, f"SELECT count(*) FILTER (WHERE {CONFIRMED}) FROM flat"),
        "late_payments": one(con, f"SELECT count(*) FILTER (WHERE {CONFIRMED} AND is_late) FROM flat"),
        "late_rate": one(con, f"SELECT count(*) FILTER (WHERE {CONFIRMED} AND is_late) * 1.0 / count(*) FILTER (WHERE {CONFIRMED}) FROM flat"),
        "late_amount": one(con, "SELECT sum(amount) FILTER (WHERE is_late) FROM flat"),
        "report_date": str(one(con, "SELECT max(cash_date) FILTER (WHERE status = 'Received') FROM flat")),
        "first_cash_date": str(one(con, "SELECT min(cash_date) FROM flat")),
        "last_cash_date": str(one(con, "SELECT max(cash_date) FROM flat")),
        # page 1 date slicer example: cash_date from 1 to 31 May 2018 (cards C3)
        "may_2018": {
            "cash_in": one(con, f"SELECT sum(amount) FILTER (WHERE status = 'Received') FROM flat WHERE cash_date BETWEEN '{day1}' AND '{day2}'"),
            "payments_confirmed": one(con, f"SELECT count(*) FILTER (WHERE {CONFIRMED}) FROM flat WHERE cash_date BETWEEN '{day1}' AND '{day2}'"),
            "late_payments": one(con, f"SELECT count(*) FILTER (WHERE {CONFIRMED} AND is_late) FROM flat WHERE cash_date BETWEEN '{day1}' AND '{day2}'"),
        },
        "cash_in_by_day": table(con, "SELECT cash_date, sum(amount) FROM flat WHERE status = 'Received' GROUP BY ALL ORDER BY 1"),
        "cash_in_by_method": table(con, "SELECT payment_method, sum(amount) FROM flat WHERE status = 'Received' GROUP BY ALL ORDER BY 1"),
        "cash_in_by_region": table(con, "SELECT region, sum(amount) FROM flat WHERE status = 'Received' GROUP BY ALL ORDER BY 1"),
        "cash_in_by_state": table(con, "SELECT state_code, sum(amount) FROM flat WHERE status = 'Received' GROUP BY ALL ORDER BY 1"),
        # the order-date role: money by the day the order was placed (measures Cash In by Order Date, Still Due by Order Date)
        "cash_in_by_order_month": table(con, "SELECT strftime(order_date, '%Y-%m'), sum(amount) FILTER (WHERE status = 'Received') FROM flat GROUP BY ALL ORDER BY 1"),
        "still_due_by_order_month": table(con, "SELECT strftime(order_date, '%Y-%m'), sum(amount) FILTER (WHERE status = 'Due') FROM flat GROUP BY ALL ORDER BY 1"),
        # the tooltip of the method and region bars: this bar's share of the cash in
        "share_of_cash_in_by_method": table(con, "SELECT payment_method, sum(amount) FILTER (WHERE status = 'Received') / sum(sum(amount) FILTER (WHERE status = 'Received')) OVER () FROM flat GROUP BY ALL ORDER BY 1"),
        "share_of_cash_in_by_region": table(con, "SELECT region, sum(amount) FILTER (WHERE status = 'Received') / sum(sum(amount) FILTER (WHERE status = 'Received')) OVER () FROM flat GROUP BY ALL ORDER BY 1"),
        "still_due_by_month": table(con, "SELECT strftime(cash_date, '%Y-%m'), sum(amount) FROM flat WHERE status = 'Due' GROUP BY ALL ORDER BY 1"),
        "payments_confirmed_by_method": table(con, f"SELECT payment_method, count(*) FILTER (WHERE {CONFIRMED}) FROM flat GROUP BY ALL ORDER BY 1"),
        "late_payments_by_method": table(con, f"SELECT payment_method, count(*) FILTER (WHERE {CONFIRMED} AND is_late) FROM flat GROUP BY ALL ORDER BY 1"),
        "late_amount_by_method": table(con, "SELECT payment_method, sum(amount) FILTER (WHERE is_late) FROM flat GROUP BY ALL ORDER BY 1"),
        "late_amount_by_region": table(con, "SELECT region, sum(amount) FILTER (WHERE is_late) FROM flat GROUP BY ALL ORDER BY 1"),
        # page 2 table: one row per late payment, with the fields the table shows
        "late_table": {
            "rows": one(con, "SELECT count(DISTINCT payment_id) FROM flat WHERE is_late"),
            "amount": one(con, "SELECT sum(amount) FROM flat WHERE is_late"),
            "row_hash_sum": str(one(con, """
                SELECT sum(hash(concat_ws('|', payment_id, order_date, confirmed, payment_method, state, region, instalments, amount))::hugeint)
                FROM (SELECT payment_id, any_value(order_date) AS order_date,
                             min(cash_date) FILTER (WHERE instalment_no = 1) AS confirmed, any_value(payment_method) AS payment_method,
                             any_value(state) AS state, any_value(region) AS region, any_value(instalments) AS instalments,
                             sum(amount) AS amount
                      FROM flat WHERE is_late GROUP BY payment_id)""")),
        },
        # every row, every column the report reads, folded into one number (order does not matter)
        "row_hash_sum": str(one(con, """
            SELECT sum(hash(concat_ws('|', payment_id, instalment_no, instalments, payment_method, state_code, state, region,
                                      order_date, cash_date, amount, status, is_late))::hugeint) FROM flat""")),
    }
    return json.loads(json.dumps(out, default=float))


def compare(a, b, path=""):
    """List every difference between two nested results."""
    if isinstance(a, dict) and isinstance(b, dict):
        return [d for k in sorted(set(a) | set(b)) for d in compare(a.get(k), b.get(k), f"{path}/{k}")]
    if isinstance(a, float) and isinstance(b, float):
        return [] if abs(a - b) < 1e-9 else [f"{path}: baseline {a} vs now {b}"]
    return [] if a == b else [f"{path}: baseline {a} vs now {b}"]


if __name__ == "__main__":
    if "--capture" in sys.argv:
        con = build(["2_silver.sql", "3_gold.sql"])
        flat_old(con)
        BASELINE.write_text(json.dumps(headline(con), indent=2), encoding="utf-8")
        print("baseline saved:", BASELINE)
    else:
        con = build(["2_silver.sql", "3_gold.sql", "4_semantic.sql", "5_analytical.sql"])
        keys = check_keys(con)
        print(chr(10).join(keys) if keys else "keys: primary, unique and foreign keys hold")
        if keys:
            sys.exit(1)
        if "--counts" in sys.argv:
            tables = ["Instalments", "Date", "Payment Method", "Instalment Status", "State"]
            counts = {t: one(con, f"SELECT count(*) FROM ({model_sql(t)})") for t in tables}
            NUMBERS.write_text(json.dumps(counts, indent=2), encoding="utf-8")
            print(counts)
        else:
            flat_new(con)
            base = json.loads(BASELINE.read_text(encoding="utf-8"))
            diff = compare(base, headline(con)) + check_views(con, base)
            print("\n".join(diff) if diff else "identical to powerbi/baseline.json")
            sys.exit(1 if diff else 0)
