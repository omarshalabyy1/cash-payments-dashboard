-- Semantic layer: the tables Power BI reads, built from the Gold layer, the Silver layer and the calendar setting, never
-- from the fact itself. The report model is a star: its queries join dim_orders into the fact and dim_region into State.
--   semantic.fact_instalment        one row per instalment of a payment (the fact)
--   semantic.dim_orders             one row per order (the header: its customer's state and whether its payment came late)
--   semantic.dim_date               one row per calendar day (role-played as cash date and as order date)
--   semantic.dim_payment_method     one row per way of paying
--   semantic.dim_instalment_status  one row per status an instalment can have
--   semantic.dim_state, dim_region  State > Region, one row per state and per region
-- Every key is a whole number, except the date, which is its own key. The business codes (order id, payment type,
-- state code) stay in the dimensions so the fact can be loaded from Gold; Power BI reads only the keys and the names.
-- The one empty foreign key is fact_instalment.cash_date: a payment that was never confirmed has no cash date, and a
-- date column cannot hold an "Unknown" day (see powerbi/02-model.md).

drop schema if exists semantic cascade;
create schema semantic;

-- Every day of the fixed range calendar.start to calendar.end (config/client.yaml), passed in by load.py,
-- so each day, month and year adds up.
create table semantic.dim_date as
select
    d::date                     as date,
    extract(year from d)::int   as year,
    to_char(d, 'YYYY-MM')       as year_month,
    to_char(d, 'Dy')            as weekday,
    extract(isodow from d)::int as weekday_no   -- 1 = Monday; sorts the weekday column
from generate_series(
    current_setting('client.date_start')::date,
    current_setting('client.date_end')::date,
    interval '1 day'
) as t(d);

-- The payment methods, the states and their regions come from the client's two mapping files.
-- The method key follows the order the report shows them in, so it also sorts the name.
create table semantic.dim_payment_method as
select (row_number() over (order by sort_order))::int as payment_method_key,
       payment_type,
       payment_method
from silver.payment_methods;

create table semantic.dim_instalment_status as
select * from (values (1, 'Received'), (2, 'Due'), (3, 'Never paid')) as s(status_key, status);

create table semantic.dim_region as
select (row_number() over (order by region))::int as region_key, region
from (select distinct region from silver.regions) r;

create table semantic.dim_state as
select (row_number() over (order by s.customer_state))::int as state_key,
       s.customer_state as state_code,
       s.state,
       r.region_key
from silver.regions s
join semantic.dim_region r on r.region = s.region;

-- The order header. The state is the customer's state on that order: the source holds one customer record per order, and
-- 39 people appear under two states, so the state cannot sit on a customer table. confirmed_late is the Gold rule,
-- read back from gold.instalment (all instalments of an order carry the same flag); an order with no payment is not late.
create table semantic.dim_orders as
select (row_number() over (order by o.order_id))::int as order_key,
       o.order_id,
       s.state_key,
       coalesce(l.confirmed_late, false)              as confirmed_late
from silver.orders o
join silver.customers c on c.customer_id = o.customer_id
join semantic.dim_state s on s.state_code = c.customer_state
left join (select order_id, bool_or(is_late) as confirmed_late from gold.instalment group by order_id) l on l.order_id = o.order_id;

create table semantic.fact_instalment as
select g.payment_id,
       g.instalment_no,
       g.instalments,
       o.order_key,
       m.payment_method_key,
       s.status_key,
       g.order_date,
       g.cash_date,
       g.amount
from gold.instalment g
join semantic.dim_orders o            on o.order_id = g.order_id
join semantic.dim_payment_method m    on m.payment_type = g.payment_type
join semantic.dim_instalment_status s on s.status = g.status;

-- Keys: the fact and the order header are built with inner joins, so a code missing from a mapping file would drop its rows
-- quietly here; load.py's closing check then stops the run (payment count and total must equal the source). The keys below
-- stop a day outside the calendar and any duplicate.
alter table semantic.dim_date               add primary key (date);
alter table semantic.dim_payment_method     add primary key (payment_method_key), add unique (payment_type);
alter table semantic.dim_instalment_status  add primary key (status_key);
alter table semantic.dim_region             add primary key (region_key);
alter table semantic.dim_state              add primary key (state_key), add unique (state_code), add foreign key (region_key) references semantic.dim_region;
alter table semantic.dim_orders             add primary key (order_key), add unique (order_id), add foreign key (state_key) references semantic.dim_state;
alter table semantic.fact_instalment
    add primary key (payment_id, instalment_no),
    add foreign key (order_key)          references semantic.dim_orders,
    add foreign key (payment_method_key) references semantic.dim_payment_method,
    add foreign key (status_key)         references semantic.dim_instalment_status,
    add foreign key (order_date)         references semantic.dim_date,
    add foreign key (cash_date)          references semantic.dim_date;
