-- Analytical layer: the totals the README, the notebook and powerbi/06-checks.md quote, as views over the
-- Semantic layer only. No rule here: the status comes from the Gold layer through semantic.dim_instalment_status and the
-- late flag through semantic.dim_orders.

drop schema if exists analytical cascade;
create schema analytical;

-- One row per payment method that has a payment. cash_in is empty for a method with nothing received.
-- A confirmed payment is counted once, on its first instalment. sort_order is the method key, which follows the report's order.
create view analytical.cash_by_method as
select
    m.payment_method,
    m.payment_method_key                                                                 as sort_order,
    sum(f.amount)                                                                        as total_paid,
    sum(f.amount) filter (where s.status = 'Received')                                   as cash_in,
    count(*) filter (where f.instalment_no = 1 and s.status = 'Received')                as payments_confirmed,
    count(*) filter (where f.instalment_no = 1 and s.status = 'Received' and o.confirmed_late) as late_payments,
    sum(f.amount) filter (where o.confirmed_late)                                        as late_amount
from semantic.fact_instalment f
join semantic.dim_payment_method m    on m.payment_method_key = f.payment_method_key
join semantic.dim_instalment_status s on s.status_key = f.status_key
join semantic.dim_orders o            on o.order_key = f.order_key
group by m.payment_method, m.payment_method_key;

-- One row per region with money received.
create view analytical.cash_in_by_region as
select r.region, sum(f.amount) as cash_in
from semantic.fact_instalment f
join semantic.dim_instalment_status s on s.status_key = f.status_key
join semantic.dim_orders o            on o.order_key = f.order_key
join semantic.dim_state st            on st.state_key = o.state_key
join semantic.dim_region r            on r.region_key = st.region_key
where s.status = 'Received'
group by r.region;

-- One row per month of cash date: money received and money still due on instalments.
-- Never paid has no cash date, so it is in no month.
create view analytical.cash_by_month as
select
    d.year_month,
    coalesce(sum(f.amount) filter (where s.status = 'Received'), 0) as received,
    coalesce(sum(f.amount) filter (where s.status = 'Due'), 0)      as still_due
from semantic.fact_instalment f
join semantic.dim_instalment_status s on s.status_key = f.status_key
join semantic.dim_date d              on d.date = f.cash_date
group by d.year_month;
