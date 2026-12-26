-- Python registers the six CSVs as raw_* text tables with a one-based raw_row
-- and passes the unchanged JSON document as raw_parameters.doc.
-- Local timestamps are offset-free wall times throughout the output.
CREATE TEMP MACRO launch_day() AS DATE '2026-09-28';
CREATE TEMP MACRO first_day() AS DATE '2026-08-03';
CREATE TEMP MACRO last_day() AS DATE '2026-11-22';
CREATE TEMP MACRO to_ist(x) AS
    CASE WHEN ends_with(x, 'Z')
         THEN timezone('Asia/Kolkata', timezone('UTC', strptime(x, '%Y-%m-%dT%H:%M:%SZ')))
         ELSE strptime(x, '%Y-%m-%d %H:%M:%S') END;
CREATE TEMP MACRO at_night(ts) AS hour(ts) BETWEEN 0 AND 3;
CREATE TEMP MACRO after_launch(ts) AS ts >= launch_day();
CREATE TEMP MACRO study_week(ts) AS (1 + (ts::DATE - first_day()) // 7)::INTEGER;
CREATE TEMP MACRO launch_week(ts) AS
    CASE WHEN after_launch(ts) THEN (1 + (ts::DATE - launch_day()) // 7)::INTEGER END;
CREATE TEMP MACRO money(x) AS
    CASE WHEN regexp_full_match(trim(x), '-?[0-9]+([.][0-9]{1,2})?')
         THEN x::DECIMAL(18,2) ELSE error('Invalid money or excess precision') END;
CREATE TEMP MACRO minutes(x) AS
    CASE WHEN x IS NULL THEN NULL
         WHEN regexp_full_match(x, '[0-9]+([.]0+)?') THEN x::INTEGER
         ELSE error('Expected whole minutes') END;

-- Dimensions
-- Fail early on ambiguous keys, including duplicate assignments or cost hours.
CREATE TABLE dim_customers (
    customer_id VARCHAR PRIMARY KEY, city VARCHAR NOT NULL, signup_date DATE NOT NULL
);
INSERT INTO dim_customers
SELECT customer_id, city, signup_date::DATE FROM raw_customers ORDER BY customer_id;

CREATE TABLE dim_stores (
    store_id VARCHAR PRIMARY KEY, city VARCHAR NOT NULL, night_enabled BOOLEAN NOT NULL
);
INSERT INTO dim_stores
SELECT store_id, city, night_enabled::BOOLEAN FROM raw_stores ORDER BY store_id;

CREATE TABLE dim_riders (rider_id VARCHAR PRIMARY KEY, city VARCHAR NOT NULL);
INSERT INTO dim_riders SELECT rider_id, city FROM raw_riders ORDER BY rider_id;

CREATE TABLE dim_experiment (
    customer_id VARCHAR PRIMARY KEY,
    experiment_group VARCHAR NOT NULL CHECK (experiment_group IN ('control','free_delivery')),
    assigned_at DATE NOT NULL
);
INSERT INTO dim_experiment
SELECT customer_id, experiment_group, assigned_at::DATE
FROM raw_experiment_assignment ORDER BY customer_id;

CREATE TABLE dim_rider_costs (
    hour INTEGER PRIMARY KEY CHECK (hour BETWEEN 0 AND 23),
    rider_cost_per_order DECIMAL(18,2) NOT NULL CHECK (rider_cost_per_order > 0)
);
INSERT INTO dim_rider_costs
SELECT hour::INTEGER, money(rider_cost_per_order) FROM raw_cost_rider_by_hour ORDER BY 1;

CREATE TEMP TABLE parameters AS
WITH values_from_json AS (
    SELECT json_extract_string(doc, '$.gross_margin_on_goods') AS rate,
           json_extract_string(doc, '$.packaging_cost_per_order') AS packaging,
           json_extract_string(doc, '$.night_store_cost_per_store_per_night_inr') AS fixed_cost
    FROM raw_parameters
)
SELECT CASE WHEN regexp_full_match(rate,'[0-9]+([.][0-9]{1,8})?')
            THEN rate::DECIMAL(12,8) ELSE error('Invalid margin precision') END AS gross_margin_on_goods,
       money(packaging) AS packaging_cost_per_order, money(fixed_cost) AS fixed_cost_inr
FROM values_from_json;

-- Preserve the original strings to distinguish exact replays from different
-- source representations. Stores alone supply the canonical city.
CREATE TEMP TABLE normalized AS
WITH typed AS (
    SELECT o.raw_row, o.order_id, o.customer_id, o.store_id, o.rider_id,
           o.city AS city_raw, o.created_at AS created_at_raw, o.source_system,
           to_ist(o.created_at) AS created_at_ist, o.status, money(o.gmv) AS gmv,
           money(o.discount) AS discount, money(o.delivery_fee) AS delivery_fee,
           o.promo_code, minutes(o.promised_minutes) AS promised_minutes,
           minutes(o.delivered_minutes) AS delivered_minutes, o.is_test::BOOLEAN AS is_test
    FROM raw_orders o
)
SELECT t.*, s.city, c.city AS customer_city, r.city AS rider_city
FROM typed t LEFT JOIN dim_stores s USING (store_id)
LEFT JOIN dim_customers c USING (customer_id)
LEFT JOIN dim_riders r USING (rider_id);

CREATE TEMP TABLE city_mapping AS
SELECT city_raw, city, count(*) AS frequency,
       count(*) FILTER (WHERE customer_city <> city) AS customer_conflicts,
       count(*) FILTER (WHERE rider_city <> city) AS rider_conflicts,
       count(*) FILTER (WHERE customer_city IS NULL) AS unmatched_customers,
       count(*) FILTER (WHERE rider_city IS NULL) AS unmatched_riders,
       count(*) FILTER (WHERE city IS NULL) AS unmatched_stores
FROM normalized GROUP BY city_raw, city;

-- Only repeated IDs require wide comparisons. Equality uses actual tuples,
-- not fingerprints. Every original field except provenance, time and spelling
-- must agree. Keep the first data record only if the entire ID group agrees.
CREATE TEMP TABLE id_counts AS
SELECT order_id, min(raw_row) AS first_row, count(*) AS source_row_count
FROM normalized GROUP BY order_id;

CREATE TEMP TABLE duplicates AS
WITH repeated AS (
    SELECT n.* FROM normalized n JOIN id_counts i USING (order_id)
    WHERE i.source_row_count > 1
), conflicts AS (
    SELECT order_id, count(DISTINCT (
        customer_id, store_id, rider_id, city, created_at_ist, status, gmv, discount,
        delivery_fee, promo_code, promised_minutes, delivered_minutes, is_test
    )) > 1 OR bool_or(city IS NULL OR created_at_ist IS NULL) AS has_conflict
    FROM repeated GROUP BY order_id
), literal AS (
    SELECT o.raw_row, o.order_id, row_number() OVER (
        PARTITION BY o.order_id, o.customer_id, o.store_id, o.rider_id, o.city,
                     o.created_at, o.source_system, o.status, o.gmv, o.discount,
                     o.delivery_fee, o.promo_code, o.promised_minutes, o.delivered_minutes,
                     o.is_test ORDER BY o.raw_row
    ) AS copy_number
    FROM raw_orders o SEMI JOIN repeated USING (order_id)
)
SELECT l.raw_row, l.copy_number, c.has_conflict FROM literal l JOIN conflicts c USING (order_id);

CREATE TEMP TABLE classified AS
SELECT n.*, i.source_row_count,
       CASE WHEN NOT coalesce(d.has_conflict,false) THEN i.first_row END AS representative_raw_row,
       CASE WHEN d.has_conflict THEN 'conflicting_duplicate'
            WHEN d.copy_number > 1 THEN 'duplicate_exact'
            WHEN n.raw_row <> i.first_row THEN 'duplicate_variant'
            WHEN n.is_test THEN 'test'
            WHEN n.status='CANCELLED' THEN 'cancelled'
            WHEN n.status='REFUNDED' THEN 'refund'
            WHEN n.status='DELIVERED' THEN 'delivered'
            ELSE error('Unknown order status') END AS disposition
FROM normalized n JOIN id_counts i USING (order_id)
LEFT JOIN duplicates d USING (raw_row);

-- One record per excluded input. All members of a conflicting ID are kept
-- here without a representative. Their raw row numbers point to orders.csv.
CREATE TABLE exclusion_log AS
SELECT * EXCLUDE (customer_city, rider_city, disposition), disposition AS exclusion_reason
FROM classified WHERE disposition NOT IN ('delivered','refund') ORDER BY raw_row;

CREATE TEMP VIEW delivered AS
SELECT * FROM classified WHERE disposition='delivered';

-- Literal -R event IDs survive the first deduplication pass. Retain postings
-- outside the study dates. An orphan is visible but cannot reduce a sale.
CREATE TEMP TABLE linked AS
WITH postings AS (
    SELECT *, CASE WHEN ends_with(order_id,'-R') THEN left(order_id,length(order_id)-2) END AS base_id
    FROM classified WHERE disposition='refund'
)
SELECT r.raw_row, r.order_id AS refund_id, r.base_id AS original_order_id,
       r.customer_id, r.store_id, r.rider_id, r.city_raw, r.city, r.created_at_raw,
       r.source_system, r.created_at_ist AS refund_created_at_ist, r.source_row_count,
       r.gmv AS raw_refund_gmv, -r.gmv AS refund_amount,
       o.created_at_ist AS order_created_at_ist, o.order_id IS NULL AS is_orphan,
       o.gmv AS original_gmv, o.discount AS original_discount,
       (r.customer_id, r.store_id, r.rider_id) IS DISTINCT FROM
       (o.customer_id, o.store_id, o.rider_id) AS dimension_mismatch
FROM postings r LEFT JOIN delivered o ON r.base_id=o.order_id;

CREATE TEMP TABLE refund_totals AS
SELECT original_order_id, sum(refund_amount)::DECIMAL(18,2) AS refund_amount,
       count(*) AS refund_count
FROM linked WHERE NOT is_orphan GROUP BY original_order_id;

CREATE TABLE fact_refunds AS
SELECT l.* EXCLUDE (dimension_mismatch),
       t.refund_amount > l.original_gmv AS is_over_refund,
       t.refund_amount > l.original_gmv - l.original_discount AS refund_exceeds_discounted_gmv
FROM linked l LEFT JOIN refund_totals t USING (original_order_id)
ORDER BY refund_id;

CREATE TABLE fact_orders AS
WITH enriched AS (
    SELECT o.* EXCLUDE (customer_city, rider_city, representative_raw_row, disposition),
           o.created_at_ist::DATE AS order_date, hour(o.created_at_ist)::INTEGER AS order_hour,
           dayname(o.created_at_ist) AS weekday, study_week(o.created_at_ist) AS week_number,
           launch_week(o.created_at_ist) AS launch_week_number,
           after_launch(o.created_at_ist) AS is_post_launch, at_night(o.created_at_ist) AS is_night,
           a.experiment_group, a.assigned_at,
           coalesce(t.refund_count,0) AS refund_count,
           coalesce(t.refund_amount,0::DECIMAL(18,2)) AS refund_amount,
           h.rider_cost_per_order, p.packaging_cost_per_order, p.gross_margin_on_goods
    FROM delivered o
    LEFT JOIN dim_experiment a ON o.customer_id=a.customer_id
    LEFT JOIN refund_totals t ON o.order_id=t.original_order_id
    LEFT JOIN dim_rider_costs h ON hour(o.created_at_ist)=h.hour
    CROSS JOIN parameters p
)
SELECT *, (gmv-refund_amount)::DECIMAL(18,2) AS net_gmv,
       refund_amount>gmv AS is_over_refund,
       refund_amount>gmv-discount AS refund_exceeds_discounted_gmv
FROM enriched ORDER BY order_id;

-- Generate exposure independently from demand. Never infer the date window
-- from refund postings, or spread fixed costs across the order rows here.
CREATE TABLE fact_store_nights AS
WITH counts AS (
    SELECT store_id, order_date, count(*) AS delivered_orders
    FROM fact_orders WHERE is_post_launch AND is_night GROUP BY store_id, order_date
)
SELECT s.store_id, s.city, d.dt::DATE AS night_date,
       coalesce(c.delivered_orders,0) AS delivered_orders, p.fixed_cost_inr
FROM dim_stores s
CROSS JOIN generate_series(launch_day(),last_day(),INTERVAL 1 DAY) d(dt)
CROSS JOIN parameters p
LEFT JOIN counts c ON c.store_id=s.store_id AND c.order_date=d.dt::DATE
WHERE s.night_enabled ORDER BY s.store_id, night_date;

-- Publication checks. A conflicting duplicate is deliberately quarantined.
-- Invalid inputs outside the explicit handling rules fail the build.
CREATE TEMP VIEW validation AS
SELECT 'invalid source key, timestamp, status or test flag' AS issue, count(*) AS failures
FROM normalized WHERE nullif(trim(order_id),'') IS NULL OR created_at_ist IS NULL
   OR status IS NULL OR status NOT IN ('DELIVERED','REFUNDED','CANCELLED') OR is_test IS NULL
UNION ALL SELECT 'count after dimension joins',
    abs((SELECT count(*) FROM classified)-(SELECT count(*) FROM raw_orders))
UNION ALL SELECT 'non-test customer, rider or store not resolved', count(*)
    FROM classified WHERE NOT is_test AND disposition <> 'conflicting_duplicate'
    AND (city IS NULL OR customer_city IS NULL OR rider_city IS NULL)
UNION ALL SELECT 'customer or rider city conflicts', count(*)
    FROM classified WHERE disposition <> 'conflicting_duplicate'
    AND (customer_city<>city OR rider_city<>city)
UNION ALL SELECT 'customer / assignment roster or signup', count(*)
    FROM dim_customers c FULL JOIN dim_experiment a USING(customer_id)
    WHERE c.customer_id IS NULL OR a.customer_id IS NULL OR assigned_at<signup_date
UNION ALL SELECT 'hour coverage', abs(count(*)-24) FROM dim_rider_costs
UNION ALL SELECT 'invalid parameters', count(*) FROM parameters
    WHERE gross_margin_on_goods NOT BETWEEN 0 AND 1 OR packaging_cost_per_order<0 OR fixed_cost_inr<0
UNION ALL SELECT 'refund amount or linked dimensions', count(*) FROM linked
    WHERE refund_amount<=0 OR (NOT is_orphan AND dimension_mismatch)
UNION ALL SELECT 'delivered key count', abs((SELECT count(*) FROM delivered)-count(DISTINCT order_id))
    + count(*)-count(DISTINCT order_id) FROM fact_orders
UNION ALL SELECT 'invalid order or missing enrichment', count(*) FROM fact_orders o
    JOIN dim_stores s USING (store_id) JOIN dim_customers c USING (customer_id)
    WHERE o.gmv<0 OR o.status<>'DELIVERED' OR o.is_test OR o.experiment_group IS NULL
       OR o.rider_cost_per_order IS NULL OR o.order_date<c.signup_date
       OR o.order_date NOT BETWEEN first_day() AND last_day()
       OR (o.is_night AND (NOT s.night_enabled OR NOT o.is_post_launch))
       OR o.net_gmv<>o.gmv-o.refund_amount
UNION ALL SELECT 'unreconciled refund amount',
    ((SELECT coalesce(sum(refund_amount),0) FROM fact_orders) IS DISTINCT FROM
     (SELECT coalesce(sum(refund_amount),0) FROM fact_refunds WHERE NOT is_orphan))::INTEGER
UNION ALL SELECT 'raw rows must be accounted for exactly once', count(*) FROM (
    SELECT raw_row FROM raw_orders FULL JOIN (
        SELECT raw_row FROM fact_orders UNION ALL SELECT raw_row FROM fact_refunds
        UNION ALL SELECT raw_row FROM exclusion_log
    ) out_rows USING (raw_row)
    GROUP BY raw_row HAVING count(raw_orders.raw_row)<>1 OR count(out_rows.raw_row)<>1
)
UNION ALL SELECT 'calendar coverage', abs(count(*) -
    (SELECT count(*) FROM dim_stores WHERE night_enabled)*(last_day()-launch_day()+1))
    FROM fact_store_nights
UNION ALL SELECT 'calendar demand',
    abs(coalesce(sum(delivered_orders),0)-(SELECT count(*) FROM fact_orders WHERE is_post_launch AND is_night))
    FROM fact_store_nights;

CREATE TEMP VIEW flow_counts AS
SELECT count(*) AS raw_count,
       count(*) FILTER (WHERE disposition='conflicting_duplicate') AS quarantined,
       count(*) FILTER (WHERE disposition IN ('duplicate_exact','duplicate_variant')) AS duplicates,
       count(*) FILTER (WHERE disposition='test') AS tests,
       count(*) FILTER (WHERE disposition='cancelled') AS cancellations,
       (SELECT count(*) FROM fact_refunds) AS refunds,
       (SELECT count(*) FROM fact_orders) AS delivered,
       (SELECT count(*) FROM fact_orders WHERE NOT is_post_launch) AS pre_launch,
       (SELECT count(*) FROM fact_orders WHERE is_post_launch) AS post_launch,
       (SELECT count(*) FROM fact_orders WHERE is_post_launch AND is_night) AS post_night,
       (SELECT count(*) FROM fact_orders WHERE is_post_launch AND NOT is_night) AS post_day
FROM classified;
