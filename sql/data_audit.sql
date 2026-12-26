-- Run via src/data_audit.py in a new in-memory DuckDB connection. The six
-- CSV tables are text plus raw_row (one-based data record, excluding header).
-- The window is defined by the release, not the last refund posting.
CREATE TEMP TABLE rules AS
SELECT DATE '2026-08-03' AS first_day, DATE '2026-09-28' AS launch,
       DATE '2026-08-03' + 16 * 7 AS end_exclusive;

CREATE TEMP MACRO money(x) AS
    CASE WHEN regexp_full_match(trim(x), '-?[0-9]+([.][0-9]{1,2})?')
         THEN try_cast(x AS DECIMAL(18,2)) END;
CREATE TEMP MACRO city_key(x) AS
    CASE lower(trim(x))
        WHEN 'bengaluru' THEN 'Bengaluru' WHEN 'bangalore' THEN 'Bengaluru'
        WHEN 'blr' THEN 'Bengaluru' WHEN 'mumbai' THEN 'Mumbai'
        WHEN 'bombay' THEN 'Mumbai' WHEN 'gurugram' THEN 'Gurugram'
        WHEN 'gurgaon' THEN 'Gurugram' WHEN 'hyderabad' THEN 'Hyderabad'
        WHEN 'hyd' THEN 'Hyderabad' END;

-- Aggregate first to avoid multiplying facts when checking dimensions.
CREATE TEMP TABLE assignments AS
SELECT customer_id, count(*) AS copies, count(DISTINCT experiment_group) AS arms,
       count(DISTINCT assigned_at) AS dates,
       CASE WHEN arms = 1 THEN min(experiment_group) END AS arm,
       CASE WHEN dates = 1 THEN try_cast(min(assigned_at) AS DATE) END AS assigned
FROM experiment_assignment GROUP BY customer_id;

CREATE TEMP TABLE hour_cost AS
WITH costs AS (
    SELECT try_cast(hour AS INTEGER) AS hr, money(rider_cost_per_order) AS cost
    FROM cost_rider_by_hour
)
SELECT h.hr, count(c.hr) AS matches, min(c.cost) AS cost,
       matches = 1 AND coalesce(min(c.cost) > 0, false) AS usable
FROM range(24) h(hr) LEFT JOIN costs c USING (hr) GROUP BY h.hr;

-- Parse by literal format. Never let a CSV reader reinterpret bare app times
-- in the computer's local timezone. Preserve the clock for a naive comparison.
CREATE TEMP TABLE parsed AS
WITH base AS (
    SELECT o.* EXCLUDE (gmv, discount, delivery_fee, delivered_minutes, promised_minutes, is_test),
           money(gmv) AS gmv, money(discount) AS discount, money(delivery_fee) AS fee,
           try_cast(delivered_minutes AS DOUBLE) AS duration,
           try_cast(promised_minutes AS DOUBLE) AS promise,
           try_cast(is_test AS BOOLEAN) AS qa, city_key(city) AS canonical,
           CASE WHEN regexp_full_match(created_at, '[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}Z') THEN 'UTC'
                WHEN regexp_full_match(created_at, '[0-9]{4}-[0-9]{2}-[0-9]{2} [0-9]{2}:[0-9]{2}:[0-9]{2}') THEN 'IST'
                ELSE 'unknown' END AS zone,
           try_strptime(created_at, ['%Y-%m-%dT%H:%M:%SZ','%Y-%m-%d %H:%M:%S']) AS wall
    FROM orders o
), localised AS (
    SELECT *, CASE zone WHEN 'UTC' THEN timezone('Asia/Kolkata', timezone('UTC', wall))
                         WHEN 'IST' THEN wall END AS ist
    FROM base
)
SELECT *, hour(ist) < 4 AS night, ist >= launch AS post,
       hour(wall) < 4 AS naive_night, wall >= launch AS naive_post,
       status IN ('DELIVERED','CANCELLED') AS placement,
       CASE WHEN status = 'REFUNDED' AND ends_with(order_id, '-R')
            THEN left(order_id, length(order_id) - 2) END AS original_id
FROM localised CROSS JOIN rules;

CREATE TEMP TABLE events AS
WITH c AS (
    SELECT customer_id, min(city) AS city, min(try_cast(signup_date AS DATE)) AS signup
    FROM customers GROUP BY customer_id HAVING count(*) = 1
), s AS (
    SELECT store_id, min(city) AS city, bool_or(try_cast(night_enabled AS BOOLEAN)) AS enabled
    FROM stores GROUP BY store_id HAVING count(*) = 1
), r AS (
    SELECT rider_id, min(city) AS city FROM riders GROUP BY rider_id HAVING count(*) = 1
)
SELECT p.*, s.city AS store_city, c.city AS customer_city, r.city AS rider_city,
       s.enabled, c.signup, a.arm, a.assigned, a.copies AS assignment_rows,
       coalesce(h.usable, false) AS rider_cost_ok,
       night IS DISTINCT FROM naive_night AS shifted_band,
       post IS DISTINCT FROM naive_post AS shifted_launch
FROM parsed p LEFT JOIN c USING (customer_id) LEFT JOIN s USING (store_id)
LEFT JOIN r USING (rider_id) LEFT JOIN assignments a USING (customer_id)
LEFT JOIN hour_cost h ON h.hr = hour(p.ist);

-- Compare all 15 untyped fields first. For business identity replace only
-- created_at and city, retaining every other original string except provenance.
CREATE TEMP TABLE id_profile AS
WITH exact AS (
    SELECT order_id, count(DISTINCT x) AS raw_versions
    FROM (SELECT * EXCLUDE (raw_row) FROM orders) x GROUP BY order_id
), normal AS (
    SELECT order_id, count(DISTINCT payload) AS business_versions,
           count(DISTINCT (payload, source_system)) AS with_source_versions
    FROM (
        SELECT o.order_id, o.source_system,
               (o.customer_id, o.store_id, o.rider_id, p.canonical, p.ist,
                o.status, o.gmv, o.discount, o.delivery_fee, o.promo_code,
                o.promised_minutes, o.delivered_minutes, o.is_test,
                CASE WHEN p.ist IS NULL THEN o.created_at END,
                CASE WHEN p.canonical IS NULL THEN o.city END) AS payload
        FROM orders o JOIN parsed p USING (raw_row)
    ) x
    GROUP BY order_id
), stats AS (
    SELECT order_id, min(raw_row) AS first_row, count(*) AS copies,
           count(DISTINCT created_at) AS stamps, count(DISTINCT ist) AS instants,
           count(DISTINCT city) AS spellings, count(DISTINCT source_system) AS sources,
           count(DISTINCT status) AS statuses,
           count(DISTINCT coalesce(arm,'?')) AS assignment_arms,
           bool_or(shifted_band) AS any_band, bool_and(shifted_band) AS all_band,
           bool_or(shifted_launch) AS any_launch, bool_and(shifted_launch) AS all_launch,
           bool_or(ist IS NULL OR canonical IS NULL) AS unresolved
    FROM events GROUP BY order_id
)
SELECT * FROM stats JOIN exact USING (order_id) JOIN normal USING (order_id);

-- Keep one representative for checks only where the normalized payload agrees.
CREATE TEMP TABLE one_event AS
SELECT e.*, p.copies, p.any_band, p.all_band, p.any_launch, p.all_launch
FROM events e JOIN id_profile p ON e.raw_row = p.first_row
WHERE p.business_versions = 1 AND NOT p.unresolved AND e.order_id IS NOT NULL;

CREATE TEMP TABLE refund_links AS
SELECT r.*, o.order_id AS matched, o.status AS original_status, o.gmv AS sale_gmv,
       o.discount AS sale_discount, o.qa AS sale_qa, o.ist AS placed_at,
       o.customer_id AS sale_customer, o.rider_id AS sale_rider, o.store_id AS sale_store,
       o.canonical AS sale_canonical, o.night AS sale_night, o.post AS sale_post,
       o.city AS sale_city, o.source_system AS sale_source
FROM one_event r LEFT JOIN one_event o ON r.original_id = o.order_id
WHERE r.status = 'REFUNDED';

CREATE TEMP TABLE refund_totals AS
SELECT original_id, max(sale_gmv) AS sale_gmv, count(*) AS refund_ids,
       sum(abs(gmv)) AS refund_amount, sum(copies) AS raw_copies,
       sum(abs(gmv) * copies) AS raw_amount
FROM refund_links WHERE matched IS NOT NULL GROUP BY original_id;

CREATE TEMP TABLE store_calendar AS
WITH calendar AS (
    SELECT st.store_id, dt::DATE AS service_day
    FROM stores st CROSS JOIN rules,
    LATERAL range(launch, end_exclusive, INTERVAL 1 DAY) t(dt)
    WHERE try_cast(st.night_enabled AS BOOLEAN)
), demand AS (
    SELECT store_id, ist::DATE AS service_day, count(*) AS attempts,
           count(*) FILTER (WHERE status = 'DELIVERED') AS delivered
    FROM one_event WHERE night AND post AND placement AND NOT qa GROUP BY ALL
)
SELECT c.*, coalesce(attempts,0) AS attempts, coalesce(delivered,0) AS delivered
FROM calendar c LEFT JOIN demand USING (store_id, service_day);
