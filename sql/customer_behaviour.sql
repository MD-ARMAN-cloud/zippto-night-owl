-- Run on the validated read-only database. One row per assignment, in IST.
-- The early cohort definition only uses placements through 25 October.
CREATE TEMP TABLE fact_customer_behaviour AS
WITH pre AS (
    SELECT customer_id, count(*) AS pre_orders, sum(gmv) AS pre_gmv,
           sum((gmv-discount)*gross_margin_on_goods + delivery_fee
               - rider_cost_per_order - packaging_cost_per_order) AS pre_cm,
           count(*) FILTER (WHERE order_date >= DATE '2026-08-31') AS prior4_orders,
           sum(gmv) FILTER (WHERE order_date >= DATE '2026-08-31') AS prior4_gmv,
           sum((gmv-discount)*gross_margin_on_goods + delivery_fee
               - rider_cost_per_order - packaging_cost_per_order)
               FILTER (WHERE order_date >= DATE '2026-08-31') AS prior4_cm
    FROM fact_orders
    WHERE NOT is_night AND order_date >= DATE '2026-08-03' AND order_date < DATE '2026-09-28'
    GROUP BY customer_id
), early AS (
    SELECT customer_id, count(*) FILTER (WHERE is_night) AS early_nights
    FROM fact_order_economics
    WHERE launch_week_number BETWEEN 1 AND 4
    GROUP BY customer_id
), post AS (
    SELECT customer_id,
           count(*) FILTER (WHERE is_night) AS night_orders,
           count(*) FILTER (WHERE NOT is_night) AS post_orders,
           sum(gmv) FILTER (WHERE NOT is_night) AS post_gmv,
           sum(contribution_margin) FILTER (WHERE NOT is_night) AS post_cm,
           count(*) FILTER (WHERE NOT is_night AND launch_week_number BETWEEN 5 AND 8) AS late_orders,
           sum(gmv) FILTER (WHERE NOT is_night AND launch_week_number BETWEEN 5 AND 8) AS late_gmv,
           sum(contribution_margin) FILTER (WHERE NOT is_night AND launch_week_number BETWEEN 5 AND 8) AS late_cm
    FROM fact_order_economics
    GROUP BY customer_id
)
SELECT a.customer_id, a.experiment_group, c.city, c.signup_date, a.assigned_at,
       a.assigned_at-c.signup_date AS tenure_days,
       greatest(0,least(56,a.assigned_at-c.signup_date)) AS pre_observed_days,
       coalesce(p.pre_orders,0) AS pre_orders, coalesce(p.pre_gmv,0) AS pre_gmv,
       coalesce(p.pre_cm,0) AS pre_cm, coalesce(p.prior4_orders,0) AS prior4_orders,
       coalesce(p.prior4_gmv,0) AS prior4_gmv, coalesce(p.prior4_cm,0) AS prior4_cm,
       coalesce(e.early_nights,0) AS early_nights, coalesce(e.early_nights,0)>0 AS early_adopter,
       coalesce(o.night_orders,0) AS night_orders,coalesce(o.night_orders,0)>0 AS adopter,
       coalesce(o.post_orders,0) AS post_orders,coalesce(o.post_gmv,0) AS post_gmv,
       coalesce(o.post_cm,0) AS post_cm,coalesce(o.late_orders,0) AS late_orders,
       coalesce(o.late_gmv,0) AS late_gmv,coalesce(o.late_cm,0) AS late_cm
FROM dim_experiment a
JOIN dim_customers c USING(customer_id)
LEFT JOIN pre p USING(customer_id)
LEFT JOIN early e USING(customer_id)
LEFT JOIN post o USING(customer_id)
ORDER BY a.customer_id;
