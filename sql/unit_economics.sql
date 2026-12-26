-- Phase 3. Run through src/unit_economics.py, which supplies ue_cost and ue_rates
-- from the raw cost files. All clocks here are placement times in IST.
-- No output rows are created for cancellations, test events or refund postings.
CREATE TEMP MACRO ue_ratio(x,n) AS (x / nullif(n,0));
CREATE TEMP MACRO ue_share(fixed, qty, seq) AS (
    -- Divide integer trillionths of a rupee. Each share differs by at most one
    -- tick and all ticks reconcile, even for recurring decimal fractions.
    CASE WHEN qty > 0 THEN (
      ((fixed * 1000000000000)::HUGEINT // qty
       + CASE WHEN seq <= (fixed * 1000000000000)::HUGEINT % qty THEN 1 ELSE 0 END)
       * 0.000000000001::DECIMAL(13,12)
    )::DECIMAL(26,12) ELSE 0::DECIMAL(26,12) END
);

CREATE TEMP VIEW ue_delivered AS
SELECT * FROM fact_orders WHERE is_post_launch AND status='DELIVERED' AND NOT is_test;

CREATE OR REPLACE TABLE fact_order_economics AS
WITH priced AS (
    SELECT o.*, if(o.is_night,'Night','Day') AS period,
           (o.gmv-o.discount)::DECIMAL(18,2) AS discounted_gmv,
           (discounted_gmv * p.goods_rate)::DECIMAL(26,12) AS goods_revenue,
           (goods_revenue+o.delivery_fee)::DECIMAL(26,12) AS net_revenue,
           r.rider_cost, p.packaging_cost,
           (net_revenue-r.rider_cost-p.packaging_cost)::DECIMAL(26,12) AS variable_contribution,
           n.delivered_orders AS store_night_orders,
           ue_share(n.fixed_cost_inr, n.delivered_orders, row_number() OVER (
               PARTITION BY o.store_id,o.order_date,o.is_night ORDER BY o.order_id
           )) AS allocated_night_store_cost
    FROM ue_delivered o
    JOIN ue_rates r ON r.hour=o.order_hour
    CROSS JOIN ue_cost p
    LEFT JOIN fact_store_nights n ON o.is_night AND n.store_id=o.store_id AND n.night_date=o.order_date
)
SELECT *, (variable_contribution-allocated_night_store_cost)::DECIMAL(26,12) AS contribution_margin
FROM priced ORDER BY order_id;

-- Start from scheduled exposure. Aggregate orders once per store-date before
-- joining. The calendar also defines the origin of the launch week for idle nights.
CREATE OR REPLACE TABLE fact_store_night_economics AS
WITH activity AS (
    SELECT store_id,order_date,count(*) AS actual_orders,
           sum(variable_contribution) AS variable_contribution,
           sum(allocated_night_store_cost) AS allocated_fixed_cost
    FROM fact_order_economics WHERE is_night GROUP BY store_id,order_date
)
SELECT s.*, (1+(night_date-min(night_date) OVER ())//7)::INTEGER AS launch_week_number,
       coalesce(a.actual_orders,0) AS actual_orders,
       coalesce(a.variable_contribution,0)::DECIMAL(26,12) AS variable_contribution,
       coalesce(a.allocated_fixed_cost,0)::DECIMAL(26,12) AS allocated_fixed_cost,
       if(coalesce(a.actual_orders,0)=0,s.fixed_cost_inr,0) AS unallocated_fixed_cost,
       (s.fixed_cost_inr-coalesce(a.allocated_fixed_cost,0)-unallocated_fixed_cost)
           ::DECIMAL(26,12) AS reconciliation_difference,
       (coalesce(a.variable_contribution,0)-s.fixed_cost_inr)::DECIMAL(26,12) AS contribution_margin
FROM fact_store_nights s LEFT JOIN activity a ON s.store_id=a.store_id AND s.night_date=a.order_date
ORDER BY s.store_id,s.night_date;

CREATE TEMP TABLE ue_fixed AS
SELECT sum(fixed_cost_inr) AS scheduled, sum(allocated_fixed_cost) AS allocated,
       sum(unallocated_fixed_cost) AS unallocated, sum(reconciliation_difference) AS difference,
       count(*) AS store_nights, countif(actual_orders=0) AS idle_nights
FROM fact_store_night_economics;

-- A cost-only row has no order, customer or treatment. No occupied night is
-- appended here. If idle nights occur, a null hour and an Unassigned arm
-- keep costs visible without inventing the timing or group of a sale.
CREATE OR REPLACE VIEW economics_ledger AS
SELECT order_id, customer_id, period, city, order_hour, launch_week_number, store_id, experiment_group,
       gmv, discount, refund_amount, net_gmv, discounted_gmv, delivery_fee, goods_revenue, net_revenue,
       rider_cost, packaging_cost, variable_contribution, allocated_night_store_cost,
       0::DECIMAL(18,2) AS idle_cost, contribution_margin
FROM fact_order_economics
UNION ALL BY NAME
SELECT 'Night' AS period, city, store_id, launch_week_number, 'Unassigned' AS experiment_group,
       unallocated_fixed_cost AS idle_cost, -unallocated_fixed_cost AS contribution_margin
FROM fact_store_night_economics WHERE actual_orders=0;

-- Seed absent clock hours in each city. Exclude the empty dimension seeds
-- from store, assignment and week aggregates. Count customers at each grain.
CREATE TEMP TABLE ue_summary AS
WITH padded AS (
    SELECT * FROM economics_ledger
    UNION ALL BY NAME
    SELECT city, hr::INTEGER AS order_hour, if(hr<4,'Night','Day') AS period
    FROM (SELECT DISTINCT city FROM dim_stores) c CROSS JOIN range(24) h(hr)
    UNION ALL BY NAME
    SELECT city, store_id, band AS period FROM dim_stores CROSS JOIN (VALUES ('Day'),('Night')) t(band)
), totals AS (
    SELECT CASE WHEN grouping(store_id)=0 THEN 'store'
                WHEN grouping(experiment_group)=0 THEN 'experiment'
                WHEN grouping(order_hour)=0 THEN if(grouping(city)=1,'hour','city_hour')
                WHEN grouping(launch_week_number)=0 THEN if(grouping(city)=1,'week','city_week')
                WHEN grouping(city)=0 THEN 'city' ELSE 'overall' END AS grain,
           city, store_id, experiment_group, order_hour, launch_week_number,
           coalesce(period,'All') AS time_band, count(order_id) AS delivered_orders,
           count(DISTINCT customer_id) AS unique_customers,
           coalesce(sum(gmv),0) AS gmv, coalesce(sum(discount),0) AS discounts,
           coalesce(sum(refund_amount),0) AS refunds, coalesce(sum(net_gmv),0) AS net_gmv,
           coalesce(sum(discounted_gmv),0) AS discounted_gmv,
           coalesce(sum(delivery_fee),0) AS delivery_fee_revenue,
           coalesce(sum(goods_revenue),0) AS goods_revenue, coalesce(sum(net_revenue),0) AS net_revenue,
           coalesce(sum(rider_cost),0) AS rider_costs, coalesce(sum(packaging_cost),0) AS packaging_costs,
           coalesce(sum(allocated_night_store_cost),0) AS allocated_fixed_costs,
           coalesce(sum(idle_cost),0) AS unallocated_fixed_costs,
           coalesce(sum(allocated_night_store_cost),0)+coalesce(sum(idle_cost),0) AS fixed_store_costs,
           coalesce(sum(variable_contribution),0) AS variable_contribution,
           coalesce(sum(contribution_margin),0) AS total_contribution_margin
    FROM padded
    GROUP BY GROUPING SETS (
        (period),(city,period),(order_hour,period),(city,order_hour,period),
        (launch_week_number),(city,launch_week_number),
        (launch_week_number,period),(city,launch_week_number,period),
        (city,store_id,period),(experiment_group,period)
    )
    HAVING (grouping(order_hour)=1 OR order_hour IS NOT NULL OR sum(idle_cost)>0)
       AND (grouping(launch_week_number)=1 OR launch_week_number IS NOT NULL)
       AND (grouping(store_id)=1 OR store_id IS NOT NULL)
       AND (grouping(experiment_group)=1 OR experiment_group IS NOT NULL)
)
SELECT * EXCLUDE(time_band), time_band AS period,
       ue_ratio(total_contribution_margin,delivered_orders) AS contribution_margin_per_order,
       ue_ratio(total_contribution_margin,net_revenue)*100 AS margin_pct_net_revenue,
       ue_ratio(gmv,delivered_orders) AS aov,
       ue_ratio(fixed_store_costs,delivered_orders) AS fixed_cost_per_order
FROM totals;

-- Keep enough common fractional digits for mixed-scale VALUES expressions.
CREATE TEMP MACRO ue_amount(x) AS x::DECIMAL(38,12);
CREATE TEMP VIEW ue_waterfall AS
SELECT period, seq, label, amount, ue_ratio(amount,delivered_orders) AS per_order
FROM ue_summary CROSS JOIN LATERAL (VALUES
    (1,'GMV',ue_amount(gmv)), (2,'Less discounts',-ue_amount(discounts)),
    (3,'Discounted GMV',ue_amount(discounted_gmv)),
    (4,'Goods revenue',goods_revenue), (5,'Plus delivery fee',ue_amount(delivery_fee_revenue)),
    (6,'Net revenue',net_revenue), (7,'Less rider costs',-ue_amount(rider_costs)),
    (8,'Less packaging costs',-ue_amount(packaging_costs)), (9,'Variable contribution',variable_contribution),
    (10,'Less fixed night store costs',-fixed_store_costs), (11,'Contribution margin',total_contribution_margin)
) w(seq,label,amount) WHERE grain='overall';

-- Aggregate revenue adjustments use the original order's linked refunds.
CREATE TEMP TABLE ue_accounting AS
SELECT period, treatment, refunds, amount AS total_contribution_margin,
       ue_ratio(amount,delivered_orders) AS contribution_margin_per_order
FROM ue_summary CROSS JOIN ue_cost CROSS JOIN LATERAL (VALUES
    ('Official',total_contribution_margin),
    ('Refunds reduce goods base',total_contribution_margin-refunds::DECIMAL(18,2)*goods_rate),
    ('Deduct full refund',total_contribution_margin-refunds)
) v(treatment,amount) WHERE grain='overall';

CREATE TEMP VIEW ue_bridge AS
WITH effects AS (
    SELECT period, seq, driver, ue_ratio(amount,delivered_orders) AS value_per_order
    FROM ue_summary CROSS JOIN ue_cost CROSS JOIN LATERAL (VALUES
        (1,'Basket before discounts',ue_amount(gmv::DECIMAL(18,2)*goods_rate)),
        (2,'Discount impact on goods',-ue_amount(discounts::DECIMAL(18,2)*goods_rate)),
        (3,'Delivery fees',ue_amount(delivery_fee_revenue)),
        (4,'Rider cost',-ue_amount(rider_costs)),
        (5,'Packaging',-ue_amount(packaging_costs)),
        (6,'Fixed night cost',-fixed_store_costs),
        (7,'Contribution margin',total_contribution_margin)
    ) m(seq,driver,amount) WHERE grain='overall'
)
SELECT seq,driver,max(value_per_order) FILTER (period='Night') AS night,
       max(value_per_order) FILTER (period='Day') AS day_value,
       night-day_value AS night_less_day FROM effects GROUP BY seq,driver;

CREATE TEMP TABLE ue_nights AS
SELECT city,store_id,count(*) AS enabled_nights, countif(actual_orders=0) AS idle_nights,
       countif(contribution_margin>0) AS profitable_nights,
       countif(contribution_margin=0) AS neutral_nights,
       countif(contribution_margin<0) AS loss_nights,
       sum(fixed_cost_inr) AS scheduled_cost
FROM fact_store_night_economics GROUP BY GROUPING SETS ((), (city), (city,store_id));

CREATE TEMP TABLE ue_rank AS
WITH amounts AS (
    SELECT s.grain,s.city,s.store_id,s.delivered_orders,s.contribution_margin_per_order,
           s.total_contribution_margin, s.variable_contribution,s.fixed_store_costs,
           n.* EXCLUDE(city,store_id), greatest(-s.total_contribution_margin,0) AS loss
    FROM ue_summary s JOIN ue_nights n ON s.city=n.city AND s.store_id IS NOT DISTINCT FROM n.store_id
    WHERE s.period='Night' AND s.grain IN ('city','store')
)
SELECT *, rank() OVER (PARTITION BY grain ORDER BY contribution_margin_per_order) AS worst_unit_rank,
       rank() OVER (PARTITION BY grain ORDER BY loss DESC) AS loss_rank,
       100*ue_ratio(loss,sum(loss) OVER (PARTITION BY grain)) AS loss_share_pct,
       100*ue_ratio(delivered_orders,sum(delivered_orders) OVER (PARTITION BY grain)) AS order_share_pct,
       100*ue_ratio(enabled_nights,sum(enabled_nights) OVER (PARTITION BY grain)) AS exposure_share_pct
FROM amounts;

-- One lever at a time. Demand thresholds assume the observed order mix and
-- stable variable contribution. No finite volume solution when V <= 0 and F > 0.
CREATE TEMP MACRO ue_required(n,v,f) AS
    CASE WHEN f=0 AND v>=0 THEN 0.0 WHEN n>0 AND v>0 THEN (f*n)/v END;
CREATE TEMP TABLE ue_break_even AS
WITH inputs AS (
    SELECT coalesce(s.city,'All') AS city, s.delivered_orders AS n, cal.enabled_nights AS k,
           cal.scheduled_cost AS f, s.variable_contribution AS v,
           s.total_contribution_margin AS cm, s.delivery_fee_revenue AS fees,
           s.rider_costs AS riders,s.gmv,s.discounts, p.goods_rate AS rate
    FROM ue_summary s JOIN ue_nights cal ON s.city IS NOT DISTINCT FROM cal.city AND cal.store_id IS NULL
    CROSS JOIN ue_cost p
    WHERE s.grain IN ('overall','city') AND s.period='Night'
), thresholds AS (
    SELECT *, ue_required(n,v,f) AS target, ue_ratio(n,k) AS volume,
           ue_ratio(greatest(-cm,0),n) AS gap
    FROM inputs
)
SELECT city,n AS delivered_orders,k AS enabled_store_nights,volume AS actual_orders_per_store_night,
       ue_ratio(v,n) AS variable_contribution_per_order,
       ue_ratio(target,k) AS break_even_orders_per_store_night,
       ceil(ue_ratio(target,k))::BIGINT AS whole_orders_per_store_night,
       target AS theoretical_total_orders,ceil(target)::BIGINT AS whole_total_orders,
       CASE WHEN target IS NOT NULL THEN greatest(target-n,0) END AS theoretical_additional_orders,
       CASE WHEN target IS NOT NULL THEN greatest(ceil(target)::BIGINT-n,0) END AS additional_orders_required,
       CASE WHEN target IS NOT NULL THEN greatest(ue_ratio(target-n,k),0) END AS extra_per_store_night,
       CASE WHEN target IS NOT NULL THEN greatest(ceil(ue_ratio(target,k))::BIGINT*k-n,0) END AS uniform_plan_extra_orders,
       CASE WHEN target IS NOT NULL AND n>0 THEN 100*greatest((target-n)/n,0) END AS required_demand_increase_pct,
       ue_ratio(fees,n) AS actual_fee, ue_ratio(fees-cm,n) AS break_even_delivery_fee,
       gap AS required_rider_cost_reduction_per_order,
       100*ue_ratio(greatest(-cm,0),riders) AS required_rider_cost_reduction_pct,
       ue_ratio(f,k) AS actual_fixed_cost_per_store_night,
       ue_ratio(v,k) AS max_affordable_fixed_cost, ue_ratio(gmv,n) AS actual_aov,
       ue_ratio(gmv,n)-ue_ratio(ue_ratio(cm,n),rate) AS break_even_aov,
       cm AS total_contribution_margin
FROM thresholds;

-- The changes below are user-requested stress tests, not replacement costs.
-- Combined case uses three requested levers. An increase in AOV holds INR
-- discount per order fixed. Each fee substitution is purely mechanical.
CREATE TEMP TABLE ue_sensitivity AS
WITH scenarios(seq,scenario,demand_pct,rider_cut_pct,fixed_cut_pct,fee_add,aov_pct,fee_rule) AS (
    VALUES
    (1,'Baseline',0,0,0,0,0,'recorded'),
    (2,'Demand +10%',10,0,0,0,0,'recorded'), (3,'Demand +20%',20,0,0,0,0,'recorded'),
    (4,'Demand +30%',30,0,0,0,0,'recorded'), (5,'Demand +50%',50,0,0,0,0,'recorded'),
    (6,'Demand -10%',-10,0,0,0,0,'recorded'), (7,'Demand -20%',-20,0,0,0,0,'recorded'),
    (8,'Rider cost -5%',0,5,0,0,0,'recorded'), (9,'Rider cost -10%',0,10,0,0,0,'recorded'),
    (10,'Rider cost -15%',0,15,0,0,0,'recorded'),
    (11,'Store cost -10%',0,0,10,0,0,'recorded'), (12,'Store cost -20%',0,0,20,0,0,'recorded'),
    (13,'Store cost -30%',0,0,30,0,0,'recorded'),
    (14,'Fee +INR 5',0,0,0,5,0,'recorded'), (15,'Fee +INR 10',0,0,0,10,0,'recorded'),
    (16,'Fee +INR 15',0,0,0,15,0,'recorded'),
    (17,'AOV +5%',0,0,0,0,5,'recorded'), (18,'AOV +10%',0,0,0,0,10,'recorded'),
    (19,'AOV +15%',0,0,0,0,15,'recorded'),
    (20,'All pay control fee',0,0,0,0,0,'control'),
    (21,'All free delivery',0,0,0,0,0,'free'),
    (22,'Combined',20,10,10,0,0,'recorded')
), base AS (
    SELECT s.*, p.goods_rate,
        (SELECT CASE WHEN count(DISTINCT delivery_fee)=1 THEN min(delivery_fee)
                     ELSE error('Expected one observed control night fee') END
         FROM fact_order_economics WHERE is_night AND experiment_group='control') AS control_fee
    FROM ue_summary s CROSS JOIN ue_cost p WHERE grain='overall' AND period='Night'
), modeled AS (
    SELECT sc.*, (1.00+demand_pct*0.01)::DECIMAL(5,2) AS factor,
           delivered_orders*factor AS modeled_orders, control_fee,
           total_contribution_margin AS baseline,
           (variable_contribution
              + gmv::DECIMAL(18,2)*goods_rate*(0.01*aov_pct)::DECIMAL(5,2)
              + rider_costs::DECIMAL(18,2)*(0.01*rider_cut_pct)::DECIMAL(5,2)
              + CASE fee_rule WHEN 'control' THEN control_fee*delivered_orders-delivery_fee_revenue
                              WHEN 'free' THEN -delivery_fee_revenue ELSE fee_add*delivered_orders END
           )::DECIMAL(26,12) AS revised_variable,
           fixed_store_costs::DECIMAL(18,2)*(1.00-0.01*fixed_cut_pct)::DECIMAL(5,2) AS revised_fixed
    FROM base CROSS JOIN scenarios sc
)
SELECT * EXCLUDE(factor,baseline,revised_variable,revised_fixed),
       revised_variable*factor-revised_fixed AS total_contribution_margin,
       ue_ratio(total_contribution_margin,modeled_orders) AS contribution_margin_per_order,
       total_contribution_margin-baseline AS change_from_baseline,
       total_contribution_margin>0 AS profitable
FROM modeled ORDER BY seq;
