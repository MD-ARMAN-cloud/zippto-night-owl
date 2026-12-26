# Zippto Night Owl | Official business questions

## Executive summary

| No. | Original question | Answer |
|---|---|---|
| Q1 | How many **delivered orders** are there after cleaning (all 16 weeks)? | 316,981 |
| Q2 | What is the **net GMV** (GMV minus refunds) by city since launch? Rank the cities. | 1. Bengaluru ₹32,123,771.74 / 2. Mumbai ₹29,164,027.49 / 3. Gurugram ₹17,017,372.66 / 4. Hyderabad ₹16,815,852.52 |
| Q3 | What **share of orders** since launch are night orders (%)? | 16.89% |
| Q4 | What is the **average order value** (GMV) of night orders and of day orders since launch? | Night ₹475.08 / Day ₹575.30 |
| Q5 | What is the **on-time %** (delivered within the promised minutes) for night and for day orders since launch? | Night 80.31% / Day 66.58% |
| Q6 | What is the **contribution margin per order** for night and for day orders since launch (net revenue after discounts, minus rider cost, packaging and night store cost, including store-nights with no orders)? | Night −₹21.52 / Day ₹97.17 |
| Q7 | Which **city** has the most negative contribution margin per night order? | Hyderabad −₹52.14 |
| Q8 | What is the **night repeat rate**: of customers with at least one night order since launch, what % placed 2 or more? | 85.72% |
| Q9 | What is the **refund rate** (refunded GMV as % of GMV) for night and for day orders since launch? | Night 2.72% / Day 1.81% |
| Q10 | How many **duplicate order rows** did you remove? | 3,702 |
| Q11 | How many **raw rows** have timestamps stamped in UTC? | 102,224 |
| Q12 | Experiment: how many **night orders per assigned user** did the free-delivery group and the control group place since launch, and what is the % lift? | free_delivery 0.746706 / control 0.650129 / lift +14.85% |

## Reading the answers

The post-launch window runs from midnight on 28 September through 22 November 2026 IST. Order periods follow the placement clock. Each section contains one standalone DuckDB statement for `data/processed/zippto.duckdb`. No preparatory SQL or session variables are required.

Counts are integers and currency is INR. Percentage values are on a 0–100 scale, with relative lift measured against control. The display rounds only the final answers. SQL output preserves the returned digits. Exact expressions retain the operands of recurring ratios so they can be evaluated without intermediate rounding. See the [CSV with complete queries](answer_table.csv) and [independent checks](answer_validation.md).

## Q1. How many **delivered orders** are there after cleaning (all 16 weeks)?

**316,981**

Count every cleaned delivery once. The delivery fact already excludes duplicates, tests, cancellations and separate refund events. Include all 16 weeks.

**Sources**  `fact_orders`

**SQL result**

| delivered_orders |
|---|
| 316981 |

```sql
-- Q1 | All 16 weeks
SELECT count(*) AS delivered_orders
FROM fact_orders;
```

## Q2. What is the **net GMV** (GMV minus refunds) by city since launch? Rank the cities.

**1. Bengaluru ₹32,123,771.74 / 2. Mumbai ₹29,164,027.49 / 3. Gurugram ₹17,017,372.66 / 4. Hyderabad ₹16,815,852.52**

Sum net_gmv within canonical city and rank the totals from highest to lowest. Use the original order city and placement date. Net GMV subtracts linked refunds, without deducting discounts.

**Sources**  `fact_orders`

**SQL result**

| city_rank | city | original_gmv | refunds | net_gmv |
|---|---|---|---|---|
| 1 | Bengaluru | 32768928.70 | 645156.96 | 32123771.74 |
| 2 | Mumbai | 29750190.00 | 586162.51 | 29164027.49 |
| 3 | Gurugram | 17351666.92 | 334294.26 | 17017372.66 |
| 4 | Hyderabad | 17133019.82 | 317167.30 | 16815852.52 |

```sql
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
```

## Q3. What **share of orders** since launch are night orders (%)?

**16.89%**

Divide night deliveries by all post-launch deliveries and multiply by 100. Night is 00:00 inclusive through 04:00 exclusive in IST. The remaining deliveries are day.

**Sources**  `fact_orders`

| Numerator | Denominator |
|---|---|
| 29343 | 173726 |

**Exact calculation**  (100 × 29343/173726)%

**SQL result**

| night_orders | day_orders | all_orders | night_share_pct |
|---|---|---|---|
| 29343 | 144383 | 173726 | 16.890390615106547 |

```sql
-- Q3 | Night share of all post-launch deliveries
SELECT count(*) FILTER (WHERE is_night) AS night_orders,
       count(*) FILTER (WHERE NOT is_night) AS day_orders,
       count(*) AS all_orders,
       100 * night_orders / nullif(all_orders, 0) AS night_share_pct
FROM fact_orders
WHERE is_post_launch;
```

## Q4. What is the **average order value** (GMV) of night orders and of day orders since launch?

**Night ₹475.08 / Day ₹575.30**

Divide the sum of gross GMV by deliveries separately in each period. Use the original basket value before discounts and refunds. Exclude fees.

**Sources**  `fact_orders`

| Numerator | Denominator |
|---|---|
| Night 13940154.26 / Day 83063651.18 | Night 29343 / Day 144383 |

**Exact calculation**  Night 13940154.26/29343 / Day 83063651.18/144383

**SQL result**

| period | original_gmv | orders | aov |
|---|---|---|---|
| Night | 13940154.26 | 29343 | 475.07597246361996 |
| Day | 83063651.18 | 144383 | 575.3007707278558 |

```sql
-- Q4 | Gross basket value per delivery
SELECT if(is_night, 'Night', 'Day') AS period,
       sum(gmv) AS original_gmv, count(*) AS orders,
       sum(gmv) / nullif(count(*), 0) AS aov
FROM fact_orders
WHERE is_post_launch
GROUP BY is_night
ORDER BY is_night DESC;
```

## Q5. What is the **on-time %** (delivered within the promised minutes) for night and for day orders since launch?

**Night 80.31% / Day 66.58%**

Count deliveries within the promise, divide by deliveries in that period and multiply by 100. Equality counts as on time. Both minute fields are complete for delivered orders.

**Sources**  `fact_orders`

| Numerator | Denominator |
|---|---|
| Night 23566 / Day 96136 | Night 29343 / Day 144383 |

**Exact calculation**  Night (100 × 23566/29343)% / Day (100 × 96136/144383)%

**SQL result**

| period | on_time | at_promise | orders | on_time_pct |
|---|---|---|---|---|
| Night | 23566 | 2539 | 29343 | 80.31216985311659 |
| Day | 96136 | 15823 | 144383 | 66.58401612378188 |

```sql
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
```

## Q6. What is the **contribution margin per order** for night and for day orders since launch (net revenue after discounts, minus rider cost, packaging and night store cost, including store-nights with no orders)?

**Night −₹21.52 / Day ₹97.17**

Sum official contribution, including idle store-night expenses, then divide by the count of non-null order IDs. The ledger is already post-launch. Use the cost sheet's discounted goods base plus fees, less rider, packaging and fixed costs. Refunds stay outside official CM.

**Sources**  `economics_ledger`

| Numerator | Denominator |
|---|---|
| Night -631513.429600000000 / Day 14030313.759200000000 | Night 29343 / Day 144383 |

**Exact calculation**  Night -631513.429600000000/29343 / Day 14030313.759200000000/144383

**SQL result**

| period | total_cm | orders | cm_per_order |
|---|---|---|---|
| Night | -631513.429600000000 | 29343 | -21.521774515216578 |
| Day | 14030313.759200000000 | 144383 | 97.17427785265578 |

```sql
-- Q6 | Official post-launch margin, including idle costs but counting only orders
SELECT period, sum(contribution_margin) AS total_cm, count(order_id) AS orders,
       sum(contribution_margin) / nullif(count(order_id), 0) AS cm_per_order
FROM economics_ledger
GROUP BY period
ORDER BY period DESC;
```

## Q7. Which **city** has the most negative contribution margin per night order?

**Hyderabad −₹52.14**

Compute the ratio of total night contribution to night deliveries in each city and take the lowest ratio. Idle expenses enter the numerator. A city with no deliveries has no unit margin. Resolve a tie alphabetically.

**Sources**  `economics_ledger`

| Numerator | Denominator |
|---|---|
| Hyderabad -263896.174400000000 | Hyderabad 5061 |

**Exact calculation**  Hyderabad -263896.174400000000/5061

**SQL result**

| city | total_cm | orders | cm_per_order |
|---|---|---|---|
| Hyderabad | -263896.174400000000 | 5061 | -52.14308919185932 |

```sql
-- Q7 | Lowest night margin per order, weighted across all stores
SELECT city, sum(contribution_margin) AS total_cm, count(order_id) AS orders,
       sum(contribution_margin) / nullif(count(order_id), 0) AS cm_per_order
FROM economics_ledger
WHERE period = 'Night'
GROUP BY city
HAVING count(order_id) > 0
ORDER BY cm_per_order ASC, city
LIMIT 1;
```

## Q8. What is the **night repeat rate**: of customers with at least one night order since launch, what % placed 2 or more?

**85.72%**

Count night deliveries by customer. Divide customers with at least two by customers with at least one and multiply by 100. Only post-launch night deliveries count. A day purchase cannot qualify a customer or make them repeat.

**Sources**  `fact_orders`

| Numerator | Denominator |
|---|---|
| 7687 | 8968 |

**Exact calculation**  (100 × 7687/8968)%

**SQL result**

| repeat_customers | night_customers | repeat_pct |
|---|---|---|
| 7687 | 8968 | 85.71587867975022 |

```sql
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
```

## Q9. What is the **refund rate** (refunded GMV as % of GMV) for night and for day orders since launch?

**Night 2.72% / Day 1.81%**

Divide the sum of positive linked refunds by original GMV within each placement period and multiply by 100. Attribute every adjustment to its purchase, including later postings. This is a rupee-weighted rate.

**Sources**  `fact_orders`

| Numerator | Denominator |
|---|---|
| Night 378998.28 / Day 1503782.75 | Night 13940154.26 / Day 83063651.18 |

**Exact calculation**  Night (100 × 378998.28/13940154.26)% / Day (100 × 1503782.75/83063651.18)%

**SQL result**

| period | refunds | original_gmv | refund_pct |
|---|---|---|---|
| Night | 378998.28 | 13940154.26 | 2.718752410706824 |
| Day | 1503782.75 | 83063651.18 | 1.8103980846462953 |

```sql
-- Q9 | Refunded rupees as a percentage of original gross rupees
SELECT if(is_night, 'Night', 'Day') AS period,
       sum(refund_amount) AS refunds, sum(gmv) AS original_gmv,
       100 * sum(refund_amount) / nullif(sum(gmv), 0) AS refund_pct
FROM fact_orders
WHERE is_post_launch
GROUP BY is_night
ORDER BY is_night DESC;
```

## Q10. How many **duplicate order rows** did you remove?

**3,702**

Count all rows classified as exact or variant duplicate copies. Show repeated IDs and status counts separately. The cleaning pass compared normalized fields before removing surplus copies. Literal refund IDs remain separate. Include copies of tests and cancellations.

**Sources**  `exclusion_log`

**SQL result**

| surplus_rows | exact_copies | variant_copies | repeated_ids | delivered_copies | cancelled_copies | refund_copies |
|---|---|---|---|---|---|---|
| 3702 | 1133 | 2569 | 3702 | 3477 | 102 | 123 |

```sql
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
```

## Q11. How many **raw rows** have timestamps stamped in UTC?

**102,224**

Read every original timestamp once with UNION ALL across the three disjoint outputs. Count the Z suffix. Raw UTC is encoded with a trailing Z. UNION ALL preserves copies, and the record numbers verify that every raw row appears once.

**Sources**  `fact_orders`, `fact_refunds`, `exclusion_log`

**SQL result**

| utc_rows | raw_rows | source_records |
|---|---|---|
| 102224 | 340249 | 340249 |

```sql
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
```

## Q12. Experiment: how many **night orders per assigned user** did the free-delivery group and the control group place since launch, and what is the % lift?

**free_delivery 0.746706 / control 0.650129 / lift +14.85%**

Count eligible night deliveries by user before the left join. Divide arm orders by all assigned users in that arm. Compute 100 times the free-to-control rate ratio less 100. Use every assignment, including zero-order users. This is descriptive lift only. A zero control rate would make relative lift undefined.

**Sources**  `dim_experiment`, `fact_orders`

| Numerator | Denominator |
|---|---|
| free_delivery 15754 / control 13589 / lift cross-product difference 42589386 | free_delivery 21098 / control 20902 / lift control cross-product 286700722 |

**Exact calculation**  free_delivery 15754/21098 / control 13589/20902 / lift (100 × 42589386/286700722)%

**SQL result**

| free_orders | free_users | free_zero | control_orders | control_users | control_zero | free_delivery_rate | control_rate | relative_lift_pct |
|---|---|---|---|---|---|---|---|---|
| 15754 | 21098 | 16556 | 13589 | 20902 | 16476 | 0.74670584889563 | 0.6501291742416994 | 14.854997818945147 |

```sql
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
```
