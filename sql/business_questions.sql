-- Run any one statement against data/processed/zippto.duckdb.
-- fact_orders contains one cleaned delivery per ID, including orders with linked refunds.
-- economics_ledger contains post-launch deliveries and any idle store-night expenses.

-- Q1 | All 16 weeks
SELECT count(*) AS delivered_orders
FROM fact_orders;

-- Q2 | City net GMV, highest first
WITH totals AS (
    SELECT city, sum(gmv) AS original_gmv, sum(refund_amount) AS refunds,
           sum(net_gmv) AS net_gmv
    FROM fact_orders
    WHERE is_post_launch
    GROUP BY city
)
SELECT rank() OVER (ORDER BY net_gmv DESC) AS city_rank, city, original_gmv, refunds, net_gmv
FROM totals
ORDER BY city_rank, city;

-- Q3 | Night share of all post-launch deliveries
SELECT count(*) FILTER (WHERE is_night) AS night_orders,
       count(*) FILTER (WHERE NOT is_night) AS day_orders,
       count(*) AS all_orders,
       100 * night_orders / nullif(all_orders, 0) AS night_share_pct
FROM fact_orders
WHERE is_post_launch;

-- Q4 | Gross basket value per delivery
SELECT if(is_night, 'Night', 'Day') AS period,
       sum(gmv) AS original_gmv, count(*) AS orders,
       sum(gmv) / nullif(count(*), 0) AS aov
FROM fact_orders
WHERE is_post_launch
GROUP BY is_night
ORDER BY is_night DESC;

-- Q5 | At the promised minute is on time
SELECT if(is_night, 'Night', 'Day') AS period,
       count(*) FILTER (WHERE delivered_minutes <= promised_minutes) AS on_time,
       count(*) FILTER (WHERE delivered_minutes = promised_minutes) AS at_promise,
       count(*) AS orders,
       100 * on_time / nullif(orders, 0) AS on_time_pct
FROM fact_orders
WHERE is_post_launch
GROUP BY is_night
ORDER BY is_night DESC;

-- Q6 | Official post-launch margin, including idle costs but counting only orders
SELECT period, sum(contribution_margin) AS total_cm, count(order_id) AS orders,
       sum(contribution_margin) / nullif(count(order_id), 0) AS cm_per_order
FROM economics_ledger
GROUP BY period
ORDER BY period DESC;

-- Q7 | Lowest night margin per order, weighted across all stores
SELECT city, sum(contribution_margin) AS total_cm, count(order_id) AS orders,
       sum(contribution_margin) / nullif(count(order_id), 0) AS cm_per_order
FROM economics_ledger
WHERE period = 'Night'
GROUP BY city
HAVING count(order_id) > 0
ORDER BY cm_per_order ASC, city
LIMIT 1;

-- Q8 | Repeat customers among customers who ordered at night
WITH cohort AS (
    SELECT customer_id, count(*) AS night_orders
    FROM fact_orders
    WHERE is_post_launch AND is_night
    GROUP BY customer_id
)
SELECT count(*) FILTER (WHERE night_orders >= 2) AS repeat_customers,
       count(*) AS night_customers,
       100 * repeat_customers / nullif(night_customers, 0) AS repeat_pct
FROM cohort;

-- Q9 | Refunded rupees as a percentage of original gross rupees
SELECT if(is_night, 'Night', 'Day') AS period,
       sum(refund_amount) AS refunds, sum(gmv) AS original_gmv,
       100 * sum(refund_amount) / nullif(sum(gmv), 0) AS refund_pct
FROM fact_orders
WHERE is_post_launch
GROUP BY is_night
ORDER BY is_night DESC;

-- Q10 | Every surplus copy removed before test and status filters
SELECT count(*) AS surplus_rows,
       count(*) FILTER (WHERE exclusion_reason = 'duplicate_exact') AS exact_copies,
       count(*) FILTER (WHERE exclusion_reason = 'duplicate_variant') AS variant_copies,
       count(DISTINCT order_id) AS repeated_ids,
       count(*) FILTER (WHERE status = 'DELIVERED') AS delivered_copies,
       count(*) FILTER (WHERE status = 'CANCELLED') AS cancelled_copies,
       count(*) FILTER (WHERE status = 'REFUNDED') AS refund_copies
FROM exclusion_log
WHERE exclusion_reason IN ('duplicate_exact', 'duplicate_variant');

-- Q11 | Reassemble original timestamps once per source row, before any filtering
WITH original_rows AS (
    SELECT raw_row, created_at_raw FROM fact_orders
    UNION ALL
    SELECT raw_row, created_at_raw FROM fact_refunds
    UNION ALL
    SELECT raw_row, created_at_raw FROM exclusion_log
)
SELECT count(*) FILTER (WHERE ends_with(created_at_raw, 'Z')) AS utc_rows,
       count(*) AS raw_rows, count(DISTINCT raw_row) AS source_records
FROM original_rows;

-- Q12 | Orders per assigned user, including users with no eligible orders
WITH night_by_user AS (
    SELECT customer_id, count(*) AS n
    FROM fact_orders
    WHERE is_post_launch AND is_night
    GROUP BY customer_id
), arms AS (
    SELECT a.experiment_group, count(*) AS users,
           count(*) FILTER (WHERE coalesce(b.n, 0) = 0) AS zero_users,
           sum(coalesce(b.n, 0)) AS orders
    FROM dim_experiment a
    LEFT JOIN night_by_user b ON b.customer_id = a.customer_id
    GROUP BY a.experiment_group
), counts AS (
    SELECT max(orders) FILTER (WHERE experiment_group = 'free_delivery') AS free_orders,
           max(users) FILTER (WHERE experiment_group = 'free_delivery') AS free_users,
           max(zero_users) FILTER (WHERE experiment_group = 'free_delivery') AS free_zero,
           max(orders) FILTER (WHERE experiment_group = 'control') AS control_orders,
           max(users) FILTER (WHERE experiment_group = 'control') AS control_users,
           max(zero_users) FILTER (WHERE experiment_group = 'control') AS control_zero
    FROM arms
)
SELECT *, free_orders / nullif(free_users, 0) AS free_delivery_rate,
       control_orders / nullif(control_users, 0) AS control_rate,
       (free_delivery_rate / nullif(control_rate, 0) - 1) * 100 AS relative_lift_pct
FROM counts;
