# Zippto Night Owl | M3 answer validation

**All twelve statements matched the independent calculation.** These are internal checks. No external answer key was provided.

The first calculation executes the SQL against the read-only DuckDB database. The second reads Phase 2 Parquet files with PyArrow. Python parses the original clocks, uses a fixed IST offset of +05:30 and rebuilds the time windows. It uses store IDs to recover cities, sums negative refund events by base ID, and recomputes contribution using the two source cost files and the full store-night calendar. The reference path uses neither the economics tables nor SQL-derived answer values.

Two direct CSV passes check the raw record inventory and full-field duplicates. Counts, group names, rank order and monetary totals must match exactly. For repeating ratios Python uses exact fractions. DuckDB division is checked to relative or absolute tolerance 1e-13 before any display formatting. All source rows, ledger IDs and assignments are reconciled.

| Question | Check | Supporting evidence |
|---|---|---|
| Q1 | PASS | 340,249 raw − 3,702 surplus − 900 tests − 8,661 cancellations − 10,005 adjustments = 316,981 deliveries. Pre-launch 143,255, post-launch 173,726. |
| Q2 | PASS | Rank and amounts match independent store-city totals. Combined net GMV ₹95,121,024.41 equals gross GMV less signed adjustments converted to positive refunds. |
| Q3 | PASS | Night 29,343 and day 144,383 sum to 173,726. Shares 16.89039062% and 83.10960938% sum to 100%. |
| Q4 | PASS | Night ₹13,940,154.26 / 29,343 / Day ₹83,063,651.18 / 144,383 |
| Q5 | PASS | Night 23,566 / 29,343, including 2,539 exactly on time / Day 96,136 / 144,383, including 15,823 exactly on time |
| Q6 | PASS | Night −₹631,513.4296 / 29,343 / Day ₹14,030,313.7592 / 144,383. Calendar cost ₹2,060,800.00 across 896 store-nights. All eligible IDs occur exactly once in the ledger. |
| Q7 | PASS | Night CM per delivery, lowest first. Hyderabad −₹52.14 / Gurugram −₹50.65 / Mumbai −₹9.41 / Bengaluru −₹1.77 |
| Q8 | PASS | 7,687 repeat customers plus 1,281 one-time customers equals 8,968 night customers. |
| Q9 | PASS | Night ₹378,998.28 / ₹13,940,154.26 / Day ₹1,503,782.75 / ₹83,063,651.18. Matched every refund to its original order and reconciled city and period totals. |
| Q10 | PASS | 1,133 exact + 2,569 variants = 3,702 surplus. 3,702 IDs repeat. Delivered 3,477, cancelled 102, refunded 123. |
| Q11 | PASS | 102,224 UTC + 238,025 local = 340,249. Every original record number, literal ID and timestamp matched the CSV. |
| Q12 | PASS | free_delivery 15,754 / 21,098 (16,556 zero) and control 13,589 / 20,902 (16,476 zero). All 42,000 assigned users included. Orders sum to 29,343. Relative lift +14.854997818945% from unrounded arm rates. |

## Numerical comparisons

Exact fractions in the Python column are already scaled to percentage points for rates.

| Question | Slice | Measure | DuckDB | Independent Python |
|---|---|---|---:|---:|
| Q1 | All | delivered_orders | 316981 | 316981 |
| Q2 | Bengaluru | city_rank | 1 | 1 |
| Q2 | Bengaluru | original_gmv | 32768928.70 | 32768928.70 |
| Q2 | Bengaluru | refunds | 645156.96 | 645156.96 |
| Q2 | Bengaluru | net_gmv | 32123771.74 | 32123771.74 |
| Q2 | Mumbai | city_rank | 2 | 2 |
| Q2 | Mumbai | original_gmv | 29750190.00 | 29750190.00 |
| Q2 | Mumbai | refunds | 586162.51 | 586162.51 |
| Q2 | Mumbai | net_gmv | 29164027.49 | 29164027.49 |
| Q2 | Gurugram | city_rank | 3 | 3 |
| Q2 | Gurugram | original_gmv | 17351666.92 | 17351666.92 |
| Q2 | Gurugram | refunds | 334294.26 | 334294.26 |
| Q2 | Gurugram | net_gmv | 17017372.66 | 17017372.66 |
| Q2 | Hyderabad | city_rank | 4 | 4 |
| Q2 | Hyderabad | original_gmv | 17133019.82 | 17133019.82 |
| Q2 | Hyderabad | refunds | 317167.30 | 317167.30 |
| Q2 | Hyderabad | net_gmv | 16815852.52 | 16815852.52 |
| Q3 | All | night_orders | 29343 | 29343 |
| Q3 | All | day_orders | 144383 | 144383 |
| Q3 | All | all_orders | 173726 | 173726 |
| Q3 | All | night_share_pct | 16.890390615106547 | 1467150/86863 |
| Q4 | Night | original_gmv | 13940154.26 | 13940154.26 |
| Q4 | Night | orders | 29343 | 29343 |
| Q4 | Night | aov | 475.07597246361996 | 697007713/1467150 |
| Q4 | Day | original_gmv | 83063651.18 | 83063651.18 |
| Q4 | Day | orders | 144383 | 144383 |
| Q4 | Day | aov | 575.3007707278558 | 4153182559/7219150 |
| Q5 | Night | on_time | 23566 | 23566 |
| Q5 | Night | at_promise | 2539 | 2539 |
| Q5 | Night | orders | 29343 | 29343 |
| Q5 | Night | on_time_pct | 80.31216985311659 | 2356600/29343 |
| Q5 | Day | on_time | 96136 | 96136 |
| Q5 | Day | at_promise | 15823 | 15823 |
| Q5 | Day | orders | 144383 | 144383 |
| Q5 | Day | on_time_pct | 66.58401612378188 | 9613600/144383 |
| Q6 | Night | total_cm | -631513.429600000000 | -631513.4296 |
| Q6 | Night | orders | 29343 | 29343 |
| Q6 | Night | cm_per_order | -21.521774515216578 | -789391787/36678750 |
| Q6 | Day | total_cm | 14030313.759200000000 | 14030313.7592 |
| Q6 | Day | orders | 144383 | 144383 |
| Q6 | Day | cm_per_order | 97.17427785265578 | 17537892199/180478750 |
| Q7 | Hyderabad | total_cm | -263896.174400000000 | -263896.1744 |
| Q7 | Hyderabad | orders | 5061 | 5061 |
| Q7 | Hyderabad | cm_per_order | -52.14308919185932 | -164935109/3163125 |
| Q8 | All | repeat_customers | 7687 | 7687 |
| Q8 | All | night_customers | 8968 | 8968 |
| Q8 | All | repeat_pct | 85.71587867975022 | 192175/2242 |
| Q9 | Night | refunds | 378998.28 | 378998.28 |
| Q9 | Night | original_gmv | 13940154.26 | 13940154.26 |
| Q9 | Night | refund_pct | 2.718752410706824 | 1894991400/697007713 |
| Q9 | Day | refunds | 1503782.75 | 1503782.75 |
| Q9 | Day | original_gmv | 83063651.18 | 83063651.18 |
| Q9 | Day | refund_pct | 1.8103980846462953 | 7518913750/4153182559 |
| Q10 | All | surplus_rows | 3702 | 3702 |
| Q10 | All | exact_copies | 1133 | 1133 |
| Q10 | All | variant_copies | 2569 | 2569 |
| Q10 | All | repeated_ids | 3702 | 3702 |
| Q10 | All | delivered_copies | 3477 | 3477 |
| Q10 | All | cancelled_copies | 102 | 102 |
| Q10 | All | refund_copies | 123 | 123 |
| Q11 | All | utc_rows | 102224 | 102224 |
| Q11 | All | raw_rows | 340249 | 340249 |
| Q11 | All | source_records | 340249 | 340249 |
| Q12 | All | free_orders | 15754 | 15754 |
| Q12 | All | free_users | 21098 | 21098 |
| Q12 | All | free_zero | 16556 | 16556 |
| Q12 | All | control_orders | 13589 | 13589 |
| Q12 | All | control_users | 20902 | 20902 |
| Q12 | All | control_zero | 16476 | 16476 |
| Q12 | All | free_delivery_rate | 0.74670584889563 | 7877/10549 |
| Q12 | All | control_rate | 0.6501291742416994 | 13589/20902 |
| Q12 | All | relative_lift_pct | 14.854997818945147 | 304209900/20478623 |

## Boundary checks and reproduction

Tests cover the inclusive launch instant, midnight and 03:59:59 IST, the exclusive 04:00 cutoff, exactly promised deliveries, one versus two night purchases, missing demand, refund weighting and assignments with no night orders. Q12 is descriptive. No significance test is included.

```powershell
.\.venv\Scripts\python.exe src\business_questions.py
.\.venv\Scripts\python.exe -m pytest -v
```

The source for each standalone statement is [business_questions.sql](../sql/business_questions.sql).
