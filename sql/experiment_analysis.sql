-- Phase 5 preparation. Session-local objects only, no upstream rewrites.
-- The driver registers source_assignment directly from experiment_assignment.csv.
CREATE TEMP VIEW experiment_dates AS
SELECT DATE '2026-08-03' AS start_pre, DATE '2026-09-28' AS launch,
       DATE '2026-11-23' AS end_exclusive;

CREATE TEMP TABLE assignment_checks AS
WITH copies AS (
    SELECT customer_id, count(*) AS n, count(DISTINCT experiment_group) AS arms,
           count(DISTINCT assigned_at) AS dates
    FROM source_assignment GROUP BY 1
)
SELECT 'surplus_assignment_rows' AS diagnostic, sum(n-1)::BIGINT AS failures FROM copies
UNION ALL SELECT 'conflicting_assignments',count(*) FROM copies WHERE arms<>1 OR dates<>1
UNION ALL SELECT 'invalid_assignments',count(*) FROM source_assignment
    WHERE experiment_group IS NULL OR experiment_group NOT IN ('control','free_delivery') OR customer_id IS NULL
UNION ALL SELECT 'assignment_date_not_launch',count(*) FROM source_assignment CROSS JOIN experiment_dates
    WHERE try_cast(assigned_at AS DATE) IS DISTINCT FROM launch
UNION ALL SELECT 'customer_without_assignment',count(*) FROM dim_customers ANTI JOIN dim_experiment USING(customer_id)
UNION ALL SELECT 'missing_customer_or_signup_after_assignment',count(*)
    FROM dim_experiment e LEFT JOIN dim_customers c USING(customer_id)
    WHERE c.customer_id IS NULL OR c.signup_date IS NULL OR c.signup_date>e.assigned_at
UNION ALL SELECT 'raw_roster_disagreement',count(*) FROM source_assignment a FULL JOIN dim_experiment b USING(customer_id)
    WHERE a.customer_id IS NULL OR b.customer_id IS NULL OR a.experiment_group<>b.experiment_group
       OR try_cast(a.assigned_at AS DATE) IS DISTINCT FROM b.assigned_at
UNION ALL SELECT 'delivery_missing_or_inconsistent_arm',count(*) FROM fact_orders o
    LEFT JOIN dim_experiment a USING(customer_id) WHERE a.customer_id IS NULL
       OR o.experiment_group IS DISTINCT FROM a.experiment_group OR o.assigned_at IS DISTINCT FROM a.assigned_at
UNION ALL SELECT 'invalid_exposure_window',count(*) FROM fact_order_economics o CROSS JOIN experiment_dates
    WHERE o.order_date IS NULL OR o.order_date<launch OR o.order_date>=end_exclusive OR o.order_date<o.assigned_at
       OR o.launch_week_number IS DISTINCT FROM 1+(o.order_date-launch)//7;

CREATE TEMP TABLE experiment_fees AS
SELECT experiment_group, is_night, count(*) AS orders,
       min(delivery_fee) AS min_fee, max(delivery_fee) AS max_fee,
       countif(delivery_fee=0)::BIGINT AS waived, countif(delivery_fee IS NULL)::BIGINT AS missing
FROM fact_order_economics GROUP BY ALL;

-- Use assignment as the spine. Calendar weeks are independent of observed demand.
CREATE TEMP TABLE assigned AS
SELECT a.customer_id, a.experiment_group, c.city, a.assigned_at, c.signup_date,
       (a.assigned_at-c.signup_date)::INTEGER AS tenure_days
FROM dim_experiment a LEFT JOIN dim_customers c USING(customer_id);

CREATE TEMP TABLE fact_experiment_user_weeks AS
WITH weeks AS (
    SELECT w::INTEGER AS launch_week_number, launch+((w-1)*7)::INTEGER AS week_start
    FROM experiment_dates, LATERAL range(1,1+(end_exclusive-launch)//7) r(w)
), totals AS (
    SELECT customer_id, launch_week_number, countif(is_night)::BIGINT AS night_orders,
           countif(NOT is_night)::BIGINT AS day_orders,
           sum(variable_contribution) FILTER (is_night) AS night_variable_contribution,
           sum(variable_contribution) FILTER (NOT is_night) AS day_variable_contribution
    FROM fact_order_economics GROUP BY customer_id, launch_week_number
)
SELECT a.customer_id, a.experiment_group, a.city, w.launch_week_number, w.week_start,
       coalesce(t.night_orders,0) AS night_orders, coalesce(t.day_orders,0) AS day_orders,
       coalesce(t.night_orders,0)>0 AS night_converted,
       coalesce(t.night_variable_contribution,0)::DECIMAL(26,12) AS night_variable_contribution,
       coalesce(t.day_variable_contribution,0)::DECIMAL(26,12) AS day_variable_contribution
FROM assigned a CROSS JOIN weeks w
LEFT JOIN totals t ON t.customer_id=a.customer_id AND t.launch_week_number=w.launch_week_number
ORDER BY a.customer_id,w.launch_week_number;

CREATE TEMP TABLE fact_experiment_users AS
WITH pre AS (
    SELECT customer_id, count(*) AS pre_orders, sum(gmv) AS pre_gmv,
           count(DISTINCT order_date) AS pre_purchase_days, sum(discount) AS pre_discounts
    FROM fact_orders CROSS JOIN experiment_dates
    WHERE order_date>=start_pre AND order_date<launch GROUP BY customer_id
), adjustments AS (
    -- Restrict pre-period balances to refunds already posted before assignment.
    SELECT customer_id, sum(refund_amount) AS pre_refunds
    FROM fact_refunds CROSS JOIN experiment_dates
    WHERE order_created_at_ist>=start_pre AND refund_created_at_ist<launch AND NOT is_orphan
    GROUP BY customer_id
), post AS (
    SELECT customer_id, countif(is_night)::BIGINT AS night_orders, countif(NOT is_night)::BIGINT AS day_orders,
           sum(gmv) FILTER (is_night) AS night_gmv,
           sum(discount) FILTER (is_night) AS night_discounts,
           sum(delivery_fee) FILTER (is_night) AS night_delivery_fees,
           sum(refund_amount) FILTER (is_night) AS night_refunds,
           sum(refund_amount) AS total_refunds,
           countif(is_night AND delivered_minutes<=promised_minutes)::BIGINT AS night_on_time,
           sum(variable_contribution) FILTER (is_night) AS night_vc,
           sum(allocated_night_store_cost) FILTER (is_night) AS night_allocated_cost,
           sum(contribution_margin) FILTER (is_night) AS night_cm,
           sum(variable_contribution) FILTER (NOT is_night) AS day_vc,
           sum(variable_contribution) AS total_vc
    FROM fact_order_economics GROUP BY customer_id
), weekly AS (
    SELECT customer_id,
           max(night_orders) FILTER (launch_week_number=1) AS week_1,
           max(night_orders) FILTER (launch_week_number=2) AS week_2,
           max(night_orders) FILTER (launch_week_number=3) AS week_3,
           max(night_orders) FILTER (launch_week_number=4) AS week_4,
           max(night_orders) FILTER (launch_week_number=5) AS week_5,
           max(night_orders) FILTER (launch_week_number=6) AS week_6,
           max(night_orders) FILTER (launch_week_number=7) AS week_7,
           max(night_orders) FILTER (launch_week_number=8) AS week_8
    FROM fact_experiment_user_weeks GROUP BY customer_id
)
SELECT a.*, coalesce(p.pre_orders,0) AS pre_orders, coalesce(p.pre_gmv,0)::DECIMAL(18,2) AS pre_gmv,
       coalesce(p.pre_purchase_days,0) AS pre_purchase_days, coalesce(p.pre_orders,0)>0 AS pre_buyer,
       coalesce(p.pre_orders,0)>=2 AS pre_repeat, coalesce(p.pre_discounts,0)::DECIMAL(18,2) AS pre_discounts,
       coalesce(r.pre_refunds,0)::DECIMAL(18,2) AS pre_refunds,
       coalesce(o.night_orders,0) AS night_orders, coalesce(o.day_orders,0) AS day_orders,
       coalesce(o.night_orders,0)>0 AS night_converted, coalesce(o.night_orders,0)>=2 AS night_repeat,
       coalesce(o.night_gmv,0)::DECIMAL(18,2) AS night_gmv,
       coalesce(o.night_discounts,0)::DECIMAL(18,2) AS night_discounts,
       coalesce(o.night_delivery_fees,0)::DECIMAL(18,2) AS night_delivery_fees,
       coalesce(o.night_refunds,0)::DECIMAL(18,2) AS night_refunds,
       coalesce(o.total_refunds,0)::DECIMAL(18,2) AS total_refunds,
       coalesce(o.night_on_time,0) AS night_on_time,
       coalesce(o.night_vc,0)::DECIMAL(26,12) AS night_variable_contribution,
       coalesce(o.night_allocated_cost,0)::DECIMAL(26,12) AS night_allocated_cost,
       coalesce(o.night_cm,0)::DECIMAL(26,12) AS night_fully_allocated_contribution,
       coalesce(o.day_vc,0)::DECIMAL(26,12) AS day_variable_contribution,
       coalesce(o.total_vc,0)::DECIMAL(26,12) AS total_variable_contribution,
       w.* EXCLUDE(customer_id)
FROM assigned a LEFT JOIN pre p USING(customer_id)
LEFT JOIN adjustments r USING(customer_id) LEFT JOIN post o USING(customer_id)
JOIN weekly w USING(customer_id) ORDER BY a.customer_id;
