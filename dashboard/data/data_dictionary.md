# Zippto Night Owl | Processed data dictionary

All times are local IST (UTC+05:30), stored without an offset after conversion. Monetary amounts are fixed-point INR. Identifiers remain text. Tables in `data/processed/zippto.duckdb` and the same-named Parquet files share schemas.

To trace a decision, use raw_row in orders.csv. For alternate copies, join by order_id to exclusion_log, using refund_id for refund events. Inspect conflicting_duplicate rows together before resolving any disputed ID.

## fact_orders

One non-test delivery. Refund amounts are already included once.

**Key**  `order_id`

| Column | DuckDB type | Meaning |
|---|---|---|
| `raw_row` | `BIGINT` | One-based orders.csv record excluding header. Stable for the same input. |
| `order_id` | `VARCHAR` | Literal event ID with prefixes and any suffix intact. |
| `customer_id` | `VARCHAR` | Customer identifier. The QA account may be absent from the customer roster. |
| `store_id` | `VARCHAR` | Store key from stores.csv. |
| `rider_id` | `VARCHAR` | Rider key from riders.csv. |
| `city_raw` | `VARCHAR` | Unmodified source city including surrounding spaces. |
| `created_at_raw` | `VARCHAR` | Unmodified source creation timestamp of this record. |
| `source_system` | `VARCHAR` | Original event source. Alternative copies are in the exclusion log. |
| `created_at_ist` | `TIMESTAMP` | Event time in IST after parsing the original clock once. |
| `status` | `VARCHAR` | Original event status. Only DELIVERED appears in fact_orders. |
| `gmv` | `DECIMAL(18,2)` | Signed source GMV. Positive basket amount on deliveries. |
| `discount` | `DECIMAL(18,2)` | Recorded basket discount, separate from net_gmv. |
| `delivery_fee` | `DECIMAL(18,2)` | Recorded fee charged on the order. |
| `promo_code` | `VARCHAR` | Source promo code, null if absent. |
| `promised_minutes` | `INTEGER` | Source promised duration in whole minutes. |
| `delivered_minutes` | `INTEGER` | Actual duration in whole minutes, null for incomplete events. |
| `is_test` | `BOOLEAN` | Source test flag, always false on delivered facts. |
| `city` | `VARCHAR` | Canonical store city by store_id. |
| `source_row_count` | `BIGINT` | Number of raw copies of this literal event ID including the first. |
| `order_date` | `DATE` | IST placement date. |
| `order_hour` | `INTEGER` | IST placement hour from 0 to 23. Joins dim_rider_costs.hour. |
| `weekday` | `VARCHAR` | English weekday name of the IST placement. |
| `week_number` | `INTEGER` | One-based Monday study week from 3 August 2026. |
| `launch_week_number` | `INTEGER` | One-based Monday week from 28 September 2026, null before launch. |
| `is_post_launch` | `BOOLEAN` | Placement at or after 28 September 2026 at midnight IST. |
| `is_night` | `BOOLEAN` | IST placement in the half-open interval [00:00, 04:00). |
| `experiment_group` | `VARCHAR` | Assigned control or free_delivery group, including future assignment for earlier orders. |
| `assigned_at` | `DATE` | Roster assignment date with day precision. |
| `refund_count` | `BIGINT` | Number of linked distinct refund events, zero if none. |
| `refund_amount` | `DECIMAL(18,2)` | Sum of positive linked adjustments on this order, zero if none. |
| `rider_cost_per_order` | `DECIMAL(18,2)` | Rider charge from the IST hour mapping. |
| `packaging_cost_per_order` | `DECIMAL(18,2)` | Packaging per delivery from cost_sheet.json. |
| `gross_margin_on_goods` | `DECIMAL(12,8)` | Goods margin fraction from the JSON, not a currency amount. |
| `net_gmv` | `DECIMAL(18,2)` | GMV minus refund_amount, without discount adjustment or caps. |
| `is_over_refund` | `BOOLEAN` | Total linked refunds exceed gross basket GMV. Null for an orphan. |
| `refund_exceeds_discounted_gmv` | `BOOLEAN` | Total refunds exceed GMV less discount. Review only. Null for an orphan. |

## dim_customers

One customer from the complete customer roster.

**Key**  `customer_id`

| Column | DuckDB type | Meaning |
|---|---|---|
| `customer_id` | `VARCHAR` | Customer identifier. The QA account may be absent from the customer roster. |
| `city` | `VARCHAR` | Customer city from customers.csv. |
| `signup_date` | `DATE` | Date of customer registration. |

## dim_stores

One store. The city and night eligibility come from stores.csv.

**Key**  `store_id`

| Column | DuckDB type | Meaning |
|---|---|---|
| `store_id` | `VARCHAR` | Store key from stores.csv. |
| `city` | `VARCHAR` | Authoritative source city from stores.csv. |
| `night_enabled` | `BOOLEAN` | Source store flag held constant over the release. |

## dim_riders

One rider from riders.csv.

**Key**  `rider_id`

| Column | DuckDB type | Meaning |
|---|---|---|
| `rider_id` | `VARCHAR` | Rider key from riders.csv. |
| `city` | `VARCHAR` | Rider city from riders.csv. |

## dim_experiment

One assigned customer, regardless of activity. Start here for user denominators.

**Key**  `customer_id`

| Column | DuckDB type | Meaning |
|---|---|---|
| `customer_id` | `VARCHAR` | Customer identifier. The QA account may be absent from the customer roster. |
| `experiment_group` | `VARCHAR` | Assigned control or free_delivery group, including future assignment for earlier orders. |
| `assigned_at` | `DATE` | Roster assignment date with day precision. |

## fact_refunds

One non-test refund ID. Join original_order_id to fact_orders.order_id. Do not subtract this amount again from net_gmv.

**Key**  `refund_id`

| Column | DuckDB type | Meaning |
|---|---|---|
| `raw_row` | `BIGINT` | One-based orders.csv record excluding header. Stable for the same input. |
| `refund_id` | `VARCHAR` | Literal original ID of the refund event including -R. |
| `original_order_id` | `VARCHAR` | Refund ID minus one trailing -R. Null for malformed suffix. |
| `customer_id` | `VARCHAR` | Customer identifier. The QA account may be absent from the customer roster. |
| `store_id` | `VARCHAR` | Store key from stores.csv. |
| `rider_id` | `VARCHAR` | Rider key from riders.csv. |
| `city_raw` | `VARCHAR` | Unmodified source city including surrounding spaces. |
| `city` | `VARCHAR` | Canonical store city by store_id. |
| `created_at_raw` | `VARCHAR` | Unmodified source creation timestamp of this record. |
| `source_system` | `VARCHAR` | Original event source. Alternative copies are in the exclusion log. |
| `refund_created_at_ist` | `TIMESTAMP` | IST posting time of the refund. May follow the study end. |
| `source_row_count` | `BIGINT` | Number of raw copies of this literal event ID including the first. |
| `raw_refund_gmv` | `DECIMAL(18,2)` | Negative source GMV of this adjustment. |
| `refund_amount` | `DECIMAL(18,2)` | Positive magnitude of this refund only, equal to negative raw_refund_gmv. |
| `order_created_at_ist` | `TIMESTAMP` | Linked delivery placement time in IST, null if orphaned. |
| `is_orphan` | `BOOLEAN` | No matching delivered order. Keep the event unapplied. |
| `original_gmv` | `DECIMAL(18,2)` | Gross GMV from the linked order, null if orphaned. |
| `original_discount` | `DECIMAL(18,2)` | Discount from the linked order, null if orphaned. |
| `is_over_refund` | `BOOLEAN` | Total linked refunds exceed gross basket GMV. Null for an orphan. |
| `refund_exceeds_discounted_gmv` | `BOOLEAN` | Total refunds exceed GMV less discount. Review only. Null for an orphan. |

## fact_store_nights

One enabled store on each IST night from launch through 22 November 2026. Aggregate independently of order volume.

**Key**  `store_id, night_date`

| Column | DuckDB type | Meaning |
|---|---|---|
| `store_id` | `VARCHAR` | Store key from stores.csv. |
| `city` | `VARCHAR` | Canonical store city by store_id. |
| `night_date` | `DATE` | IST date of the 00:00 to 04:00 service window. |
| `delivered_orders` | `BIGINT` | Delivered orders at this store on this night, including explicit zero counts. |
| `fixed_cost_inr` | `DECIMAL(18,2)` | Full JSON store-night cost incurred once per enabled store per date. |

## dim_rider_costs

One rate for each hour of the IST clock.

**Key**  `hour`

| Column | DuckDB type | Meaning |
|---|---|---|
| `hour` | `INTEGER` | IST hour key from 0 through 23. |
| `rider_cost_per_order` | `DECIMAL(18,2)` | Rider charge from the IST hour mapping. |

## exclusion_log

One excluded source row. Separated refund events live in fact_refunds.

**Key**  `raw_row`

| Column | DuckDB type | Meaning |
|---|---|---|
| `raw_row` | `BIGINT` | One-based orders.csv record excluding header. Stable for the same input. |
| `order_id` | `VARCHAR` | Literal event ID with prefixes and any suffix intact. |
| `customer_id` | `VARCHAR` | Customer identifier. The QA account may be absent from the customer roster. |
| `store_id` | `VARCHAR` | Store key from stores.csv. |
| `rider_id` | `VARCHAR` | Rider key from riders.csv. |
| `city_raw` | `VARCHAR` | Unmodified source city including surrounding spaces. |
| `created_at_raw` | `VARCHAR` | Unmodified source creation timestamp of this record. |
| `source_system` | `VARCHAR` | Original event source. Alternative copies are in the exclusion log. |
| `created_at_ist` | `TIMESTAMP` | Event time in IST after parsing the original clock once. |
| `status` | `VARCHAR` | Original event status. Only DELIVERED appears in fact_orders. |
| `gmv` | `DECIMAL(18,2)` | Signed source GMV. Positive basket amount on deliveries. |
| `discount` | `DECIMAL(18,2)` | Recorded basket discount, separate from net_gmv. |
| `delivery_fee` | `DECIMAL(18,2)` | Recorded fee charged on the order. |
| `promo_code` | `VARCHAR` | Source promo code, null if absent. |
| `promised_minutes` | `INTEGER` | Source promised duration in whole minutes. |
| `delivered_minutes` | `INTEGER` | Actual duration in whole minutes, null for incomplete events. |
| `is_test` | `BOOLEAN` | Source test flag, always false on delivered facts. |
| `city` | `VARCHAR` | Canonical store city by store_id. |
| `source_row_count` | `BIGINT` | Number of raw copies of this literal event ID including the first. |
| `representative_raw_row` | `BIGINT` | First agreeing source record for the ID, self for a retained test or cancellation, null for conflict. |
| `exclusion_reason` | `VARCHAR` | duplicate_exact, duplicate_variant, conflicting_duplicate, test or cancelled in processing order. |

<!-- economics-dictionary:begin -->
## Phase 3 · Unit economics

All currency fields use INR. No refund enters official CM. The same tables are available as Parquet. Existing Phase 2 definitions apply to inherited columns.

### fact_order_economics

One post-launch delivery. Key `order_id`. Inherits all columns from `fact_orders`.

| Additional column | Type | Definition |
|---|---|---|
| `period` | `VARCHAR` | Night from 00:00 to before 04:00 IST, otherwise Day. |
| `discounted_gmv` | `DECIMAL(18,2)` | Gross GMV minus discount once, before refunds. |
| `goods_revenue` | `DECIMAL(26,12)` | Goods rate times discounted_gmv. |
| `net_revenue` | `DECIMAL(26,12)` | Goods revenue plus delivery_fee. |
| `rider_cost` | `DECIMAL(18,2)` | Rate in cost_rider_by_hour.csv for the IST order_hour. |
| `packaging_cost` | `DECIMAL(18,2)` | Per-delivery packaging amount in cost_sheet.json. |
| `variable_contribution` | `DECIMAL(26,12)` | Net revenue less rider and packaging costs, summed by store-night in the calendar. |
| `store_night_orders` | `BIGINT` | Calendar delivery count at this store on this night. Null during day. |
| `allocated_night_store_cost` | `DECIMAL(26,12)` | Equal share of the occupied store-night bill to 12 decimal places. Zero for day. |
| `contribution_margin` | `DECIMAL(26,12)` | Variable contribution less allocated fixed cost per order or the full bill per calendar row. |

### fact_store_night_economics

One scheduled store-night, including nights without demand. Key `store_id, night_date`. Inherits all columns from `fact_store_nights`.

| Additional column | Type | Definition |
|---|---|---|
| `launch_week_number` | `INTEGER` | One-based week from the first scheduled night. |
| `actual_orders` | `BIGINT` | Delivered night orders from fact_order_economics for this store-date, including zero. |
| `variable_contribution` | `DECIMAL(26,12)` | Net revenue less rider and packaging costs, summed by store-night in the calendar. |
| `allocated_fixed_cost` | `DECIMAL(26,12)` | Sum of order-level fixed cost shares for this store-date. |
| `unallocated_fixed_cost` | `DECIMAL(18,2)` | Full scheduled cost if there are no deliveries, zero otherwise. |
| `reconciliation_difference` | `DECIMAL(26,12)` | Scheduled minus allocated minus unallocated. Must equal zero. |
| `contribution_margin` | `DECIMAL(26,12)` | Variable contribution less allocated fixed cost per order or the full bill per calendar row. |

### economics_ledger

Persistent DuckDB view of order measures plus any idle store-night expenses. `idle_cost` is zero on orders and the full fixed cost on an idle expense row. Expense-only rows have a null order_id, customer_id and hour, group Unassigned and negative contribution_margin. Use count(order_id) for orders. Do not add the calendar cost to a margin that already includes it. See [unit economics](unit_economics.md).
<!-- economics-dictionary:end -->

<!-- phase5:begin -->
## Phase 5 · Assigned customers and weekly exposure

Two additional Parquet files live under `data/processed`. Both include all assigned customers, independent of purchases. Financial fields are INR. Customer and group identifiers are text. Week starts are Mondays in IST.

### fact_experiment_users

Key `customer_id`. One row per assigned customer.

| Fields | Definition |
|---|---|
| customer_id, experiment_group, city | Assignment key, original randomized arm and canonical customer city. |
| assigned_at, signup_date, tenure_days | Assignment date, customer signup date and difference in calendar days. |
| pre_orders, pre_gmv, pre_discounts | Delivered volume, gross sales and discounts between 3 August and 27 September inclusive. |
| pre_buyer, pre_repeat, pre_purchase_days | At least one delivery, at least two and count of distinct placement dates in the pre-period. |
| pre_refunds | Positive magnitude of refunds on pre-period purchases posted before 28 September. |
| night_orders, day_orders | Delivered orders in each post-launch placement window. |
| night_converted, night_repeat | At least one or at least two post-launch night orders, respectively. |
| night_gmv, night_discounts, night_delivery_fees | Gross merchandise value, discount and recorded fee totals on night orders. |
| night_refunds, total_refunds | Linked positive refunds on post-launch night orders and on all post-launch orders, including later postings. |
| night_on_time | Night deliveries within promised minutes, including ties. |
| night_variable_contribution | Night revenue less rider and packaging costs. Official revenue excludes refund deductions. |
| night_allocated_cost, night_fully_allocated_contribution | Allocated share of occupied store-night costs and night variable contribution less this share. |
| day_variable_contribution, total_variable_contribution | Day contribution and sum of day and night variable contribution. No day fixed cost. |
| week_1 to week_8 | Delivered night order count in each launch week. |

### fact_experiment_user_weeks

Composite key `customer_id, launch_week_number`. Assignment and city fields match the customer table. `week_start` is the Monday starting each of eight launch weeks. `night_orders`, `day_orders`, `night_converted`, `night_variable_contribution` and `day_variable_contribution` have the definitions above limited to one week. Empty weeks are retained with zero activity.

### Experiment CSV conventions

In the outcome, time and city tables, `n_control` and `n_treatment` count assigned customers. Arm numerators and denominators are totals before percentage scaling. For weekly averages over two-week blocks, each customer contributes one average. Conversion counts distinct purchasers within the entire window.

C is control, T is free delivery. Differences are T − C. For `unit=pp`, arm levels are percentages and differences are percentage points. Relative lifts are percentages. Blank lift fields denote unsupported comparisons. Analytical and bootstrap intervals are two-sided 95%. A true `p_is_upper_bound` flags an underflowing analytical tail reported as a conservative bound, including its Holm-adjusted bound. The time file includes individual weeks, two-week windows and the within-person late-minus-early contrast. The city file repeats each omnibus interaction result on its corresponding local rows.
<!-- phase5:end -->

<!-- phase7:begin -->
## Phase 7 · Customer behaviour and four-week planning

All dates are placement dates in IST. Monetary values are INR. The two new Parquet files live in data/processed. The original DuckDB tables remain read-only.

### fact_customer_behaviour.parquet

One row per original assignment, keyed by customer_id. experiment_group, city, signup_date and assigned_at come from the customer and assignment dimensions. tenure_days is calendar tenure at assignment. pre_observed_days is capped at the 56-day baseline. Missing activity is zero.

| Fields | Meaning |
|---|---|
| night_orders, adopter | Number of night deliveries and any night delivery in launch weeks 1–8 |
| early_nights, early_adopter | Count and adoption flag frozen after launch week 4 |
| pre_orders, pre_gmv, pre_cm | Day deliveries, gross sales and daytime contribution from 3 August to 27 September |
| prior4_orders, prior4_gmv, prior4_cm | Matching four-week pre-launch baseline from 31 August |
| post_orders, post_gmv, post_cm | Day outcomes in launch weeks 1–8 |
| late_orders, late_gmv, late_cm | Day outcomes in launch weeks 5–8 |

customer_cohorts.csv compares the two membership definitions. Full uses pre and post. Temporal uses prior4 and late. Night minus comparison is the reported contrast. For rates the arm levels are percentages and differences use percentage points. Day repeat conditions on a day purchase. customer_adjusted.csv includes HC3 coefficients, a Poisson rate ratio with log-scale SE, established-customer checks and change contrasts. customer_balance.csv reports standardized mean differences. customer_diagnostics.csv includes effective sample sizes, overlap and model checks. customer_spillover.csv carries the original Phase 5 results.

### night_demand_daily.parquet and forecast exports

The historical key is date and city. Network is the sum of city rows. Do not add Network to its components. Launch week is numbered 1–8. weekday_mean and robust_z are full-history descriptive fields excluded from forecast training. forecast_history.csv mirrors the panel.

forecast_daily.csv, forecast_weekly.csv and forecast_by_city.csv contain existing-mix expectations and central prediction ranges. date and end_date are inclusive. Forecast weeks start on 23 November 2026. Whole-horizon rows use week 0. lo80, hi80, lo95 and hi95 are path percentiles. Intervals are aggregated within paths before computing limits. Decimal expected orders are intentional.

forecast_folds.csv identifies each expanding training boundary and evaluation period. forecast_model_comparison.csv contains MAE, RMSE, WAPE, signed bias, relative improvement and fold count by stage, horizon, model and geography. Pooled cities scores city-day errors without netting. forecast_coverage.csv records selected-model errors, bounds and coverage indicators for each origin and aggregation.

forecast_inputs.csv contains observed non-fee unit economics, assigned shares and schedule inputs. forecast_scenarios.csv uses policy, city, grain and date. forecast_economics.csv contains the total rows. Density and required_density are expected and break-even orders per enabled store-night. growth_to_break_even_pct is the nonnegative percentage increase required at constant unit contribution. cm_lo and cm_hi fields use the corresponding order paths with fixed fees and costs under each scenario. forecast_sensitivity.csv varies demand, rupees of VC per order and assumed late fee lift. Policy results are conditional.
<!-- phase7:end -->
