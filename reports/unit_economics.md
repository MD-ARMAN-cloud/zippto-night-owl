# Zippto Night Owl | Unit economics

**M2 · Questions 6 and 7**  ·  28 September through 22 November 2026  ·  IST  ·  INR

## Official result

**Night contribution is −₹21.52 per delivery, versus ₹97.17 by day.** At night, ₹48.71 per order remains after rider and packaging costs. Each order must cover ₹70.23 of scheduled store costs on average. The resulting night contribution is −₹631,513.43.

**Hyderabad** has the lowest night contribution per delivery at −₹52.14. **Gurugram** has the largest absolute loss at ₹265,379.95. Gurugram and Hyderabad account for 83.81% of city losses on 35.10% of night orders.

| Period | Orders | Customers | AOV | Refunds | Net GMV | Total CM | CM/order | CM / revenue % |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| Night | 29,343 | 8,968 | 475.08 | 378,998.28 | 13,561,155.98 | -631,513.43 | -21.52 | -18.93 |
| Day | 144,383 | 36,352 | 575.30 | 1,503,782.75 | 81,559,868.43 | 14,030,313.76 | 97.17 | 69.92 |

The population is cleaned post-launch deliveries. Night is [00:00, 04:00) at placement. AOV is gross GMV per delivery. Net GMV subtracts linked refunds. Customers are counted distinctly within each slice and can occur in more than one slice. CM is contribution after the costs specified in the release. It excludes unspecified overheads and does not measure company net income.

## Financial waterfall

| Line | Night total | Night/order | Day total | Day/order |
|---|---:|---:|---:|---:|
| GMV | 13,940,154.26 | 475.08 | 83,063,651.18 | 575.30 |
| Less discounts | -318,078.94 | -10.84 | -1,693,106.82 | -11.73 |
| Discounted GMV | 13,622,075.32 | 464.24 | 81,370,544.36 | 563.57 |
| Goods revenue | 2,996,856.57 | 102.13 | 17,901,519.76 | 123.99 |
| Plus delivery fee | 339,725.00 | 11.58 | 2,165,745.00 | 15.00 |
| Net revenue | 3,336,581.57 | 113.71 | 20,067,264.76 | 138.99 |
| Less rider costs | -1,701,894.00 | -58.00 | -5,026,270.00 | -34.81 |
| Less packaging costs | -205,401.00 | -7.00 | -1,010,681.00 | -7.00 |
| Variable contribution | 1,429,286.57 | 48.71 | 14,030,313.76 | 97.17 |
| Less fixed night store costs | -2,060,800.00 | -70.23 | 0.00 | 0.00 |
| Contribution margin | -631,513.43 | -21.52 | 14,030,313.76 | 97.17 |

The cost sheet applies 22.00% to GMV less the recorded discount exactly once. The resulting goods revenue plus delivery fees is net revenue. Subtract the IST-hour rider rate and ₹7.00 packaging per delivery for variable contribution. Subtract scheduled night fixed costs for official CM. Refunds stay outside this definition. Subtotal rows replace the preceding running balance. Per-order values use the total divided by the number of deliveries in that slice. CM percentage uses total net revenue.

### Why night differs from day

| INR per order | Night | Day | Night less day |
|---|---:|---:|---:|
| Basket before discounts | 104.5167 | 126.5662 | -22.0495 |
| Discount impact on goods | -2.3848 | -2.5798 | 0.1950 |
| Delivery fees | 11.5777 | 15.0000 | -3.4223 |
| Rider cost | -58.0000 | -34.8121 | -23.1879 |
| Packaging | -7.0000 | -7.0000 | 0.0000 |
| Fixed night cost | -70.2314 | 0.0000 | -70.2314 |
| Contribution margin | -21.5218 | 97.1743 | -118.6961 |

The six signed differences add to −₹118.6961 per delivery. Fixed costs account for ₹70.23 of the gap. Rider costs account for ₹23.19. The remaining gap reflects basket size, discount effects, fees and packaging. This is an accounting decomposition.

## Fixed costs and utilization

| Scheduled nights | Idle | Scheduled | Allocated | Unallocated | Difference |
|---|---:|---:|---:|---:|---:|
| 896 | 0 | 2,060,800.00 | 2,060,800.00 | 0.00 | 0.00 |

The calendar charges ₹2,300.00 once for each enabled store and night. Each occupied night shares its cost among that store's deliveries. The division uses integer trillionths of a rupee. Residual ticks go to the earliest sorted order IDs. Shares differ by at most one tick, and the calendar reconciles exactly. Day orders receive zero fixed cost. Any idle cost stays on its date, city and store as a separate expense with null hour and an Unassigned group. It never creates a customer or order.

Across store-nights, 141 made a positive contribution, 755 were negative and 0 broke even. See `fact_store_night_economics` for each date and store.

## City and store interpretation

| City | Orders | Variable/order | Fixed/order | CM/order | Unit rank | CM total | Loss rank | Loss % | Positive nights | Negative nights |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| Hyderabad | 5,061 | 49.65 | 101.80 | -52.14 | 1 | -263,896.17 | 2 | 41.79 | 1 | 223 |
| Gurugram | 5,239 | 47.68 | 98.34 | -50.65 | 2 | -265,379.95 | 1 | 42.02 | 0 | 224 |
| Mumbai | 8,973 | 48.01 | 57.42 | -9.41 | 3 | -84,421.58 | 3 | 13.37 | 42 | 182 |
| Bengaluru | 10,070 | 49.39 | 51.16 | -1.77 | 4 | -17,815.72 | 4 | 2.82 | 98 | 126 |

Rank 1 identifies the lowest CM per order or the largest absolute loss, respectively. Loss share is the positive magnitude of a city's negative total divided by the sum of those magnitudes. Store shares use the same rule at store grain, excluding positive stores from the loss denominator.

Bengaluru is closest to zero per delivery. Its gap is 3.58% more volume at unchanged economics. Mumbai would need 19.60% more. Hyderabad would need 105.01% more. Gurugram would need 106.23% more. 4 of 4 cities have positive variable contribution. Where that contribution is positive but below the fixed bill, insufficient volume to absorb the store schedule explains the loss.

| Position | Store | City | Orders | CM/order | Total CM | Loss % | Order % | Positive nights |
|---|---|---|---:|---:|---:|---:|---:|---:|
| Top | SBEN01 | Bengaluru | 2,588 | 0.25 | 636.62 | 0.00 | 8.82 | 29 |
| Top | SBEN03 | Bengaluru | 2,471 | -2.28 | -5,644.12 | 0.89 | 8.42 | 25 |
| Top | SBEN00 | Bengaluru | 2,517 | -2.36 | -5,952.62 | 0.94 | 8.58 | 23 |
| Bottom | SHYD02 | Hyderabad | 1,240 | -54.05 | -67,020.58 | 10.60 | 4.23 | 1 |
| Bottom | SHYD00 | Hyderabad | 1,260 | -53.82 | -67,813.49 | 10.73 | 4.29 | 0 |
| Bottom | SGUR00 | Gurugram | 1,269 | -53.13 | -67,416.63 | 10.66 | 4.32 | 0 |

Largest total store losses, with shares of gross store losses and night orders respectively, come from SHYD00 (₹67,813.49, 10.73% vs 4.29%), SGUR01 (₹67,436.82, 10.67% vs 4.57%), SGUR00 (₹67,416.63, 10.66% vs 4.32%). These are priorities for investigating utilization. A decision on service continuation requires further evidence about incremental demand.

## Night break-even

| City | Nights | Actual/night | Variable/order | Target/night | Whole/night | Extra total | Uplift % |
|---|---:|---:|---:|---:|---:|---:|---:|
| All | 896 | 32.75 | 48.71 | 47.22 | 48 | 12,965 | 44.18 |
| Bengaluru | 224 | 44.96 | 49.39 | 46.57 | 47 | 361 | 3.58 |
| Gurugram | 224 | 23.39 | 47.68 | 48.23 | 49 | 5,566 | 106.23 |
| Hyderabad | 224 | 22.59 | 49.65 | 46.32 | 47 | 5,315 | 105.01 |
| Mumbai | 224 | 40.06 | 48.01 | 47.91 | 48 | 1,759 | 19.60 |

| City | Actual fee | Target fee | Rider cut/order | Cut % | Max fixed/night | Actual AOV | Target AOV |
|---|---:|---:|---:|---:|---:|---:|---:|
| All | 11.58 | 33.10 | 21.52 | 37.11 | 1,595.19 | 475.08 | 572.90 |
| Bengaluru | 11.75 | 13.51 | 1.77 | 3.05 | 2,220.47 | 477.32 | 485.36 |
| Gurugram | 11.38 | 62.04 | 50.65 | 87.34 | 1,115.27 | 471.39 | 701.64 |
| Hyderabad | 11.89 | 64.03 | 52.14 | 89.90 | 1,121.89 | 478.21 | 715.23 |
| Mumbai | 11.33 | 20.74 | 9.41 | 16.22 | 1,923.12 | 472.94 | 515.70 |

Treat each alternative independently. Let N be orders, K scheduled store-nights, V total variable contribution, F the scheduled bill, v = V/N, r the goods rate and m = (V − F)/N. Actual utilization is N/K. At constant mix, break-even orders are F/v overall or F/(K × v) per store-night. Theoretical uplift is max(0, F/v − N)/N. Whole targets round upward. The portfolio's extra orders use max(0, ceil(F/v) − N). No finite demand threshold is reported for nonpositive v with positive fixed cost.

The pooled target is 42,307.86 deliveries, rounded up to 42,308. Applying the whole per-night target uniformly requires 13,665 extra orders, a stricter plan. This assumes no capacity constraints or change in customer, city and hour mix. It is a threshold, not a forecast.

At current demand the required average collected fee is current fee minus m. Required rider savings are max(0, −m) per order, divided by current average rider cost for the percentage. Maximum affordable fixed cost per night is V/K. Break-even AOV is current AOV minus m/r at constant absolute discount per delivery. Thresholds do not establish feasibility.

## Mechanical night scenarios

| Scenario | Modeled orders | Total CM | CM/order | Change | Profitable |
|---|---:|---:|---:|---:|---:|
| Baseline | 29,343.00 | -631,513.43 | -21.52 | 0.00 | No |
| Demand +10% | 32,277.30 | -488,584.77 | -15.14 | 142,928.66 | No |
| Demand +20% | 35,211.60 | -345,656.12 | -9.82 | 285,857.31 | No |
| Demand +30% | 38,145.90 | -202,727.46 | -5.31 | 428,785.97 | No |
| Demand +50% | 44,014.50 | 83,129.86 | 1.89 | 714,643.29 | Yes |
| Demand -10% | 26,408.70 | -774,442.09 | -29.33 | -142,928.66 | No |
| Demand -20% | 23,474.40 | -917,370.74 | -39.08 | -285,857.31 | No |
| Rider cost -5% | 29,343.00 | -546,418.73 | -18.62 | 85,094.70 | No |
| Rider cost -10% | 29,343.00 | -461,324.03 | -15.72 | 170,189.40 | No |
| Rider cost -15% | 29,343.00 | -376,229.33 | -12.82 | 255,284.10 | No |
| Store cost -10% | 29,343.00 | -425,433.43 | -14.50 | 206,080.00 | No |
| Store cost -20% | 29,343.00 | -219,353.43 | -7.48 | 412,160.00 | No |
| Store cost -30% | 29,343.00 | -13,273.43 | -0.45 | 618,240.00 | No |
| Fee +INR 5 | 29,343.00 | -484,798.43 | -16.52 | 146,715.00 | No |
| Fee +INR 10 | 29,343.00 | -338,083.43 | -11.52 | 293,430.00 | No |
| Fee +INR 15 | 29,343.00 | -191,368.43 | -6.52 | 440,145.00 | No |
| AOV +5% | 29,343.00 | -478,171.73 | -16.30 | 153,341.70 | No |
| AOV +10% | 29,343.00 | -324,830.04 | -11.07 | 306,683.39 | No |
| AOV +15% | 29,343.00 | -171,488.34 | -5.84 | 460,025.09 | No |
| All pay control fee | 29,343.00 | -237,663.43 | -8.10 | 393,850.00 | No |
| All free delivery | 29,343.00 | -971,238.43 | -33.10 | -339,725.00 | No |
| Combined | 35,211.60 | 64,651.16 | 1.84 | 696,164.59 | Yes |

Positive modeled CM occurs in Demand +50%, Combined. Replacing each fee with the observed control night fee of ₹25.00 gives −₹8.10 per order at unchanged volume.

Demand multipliers scale variable contribution and allow fractional expected orders. Each rider or fixed-cost reduction changes that cost alone. A fee increase adds the stated amount to every recorded fee. AOV increases scale gross GMV at constant discount rupees. The combined case uses 20% more demand, 10% lower rider costs per delivery and 10% lower fixed costs. Unchanged volume in price scenarios isolates the arithmetic. Actual price changes could affect conversion, retention, basket size and mix. These cases do not estimate behavioral responses.

## Refund accounting sensitivity

| Period | Basis | Refunds | Total CM | CM/order |
|---|---|---:|---:|---:|
| Night | Refunds reduce goods base | 378,998.28 | -714,893.05 | -24.36 |
| Night | Official | 378,998.28 | -631,513.43 | -21.52 |
| Night | Deduct full refund | 378,998.28 | -1,010,511.71 | -34.44 |
| Day | Refunds reduce goods base | 1,503,782.75 | 13,699,481.55 | 94.88 |
| Day | Official | 1,503,782.75 | 14,030,313.76 | 97.17 |
| Day | Deduct full refund | 1,503,782.75 | 12,526,531.01 | 86.76 |

The first alternative uses r × (GMV − discounts − refunds) + fees as revenue. The second subtracts the entire linked refund from official CM. Both keep costs unchanged and use the original placement date, even for later postings. Both alternatives preserve the official profit or loss sign in both periods.

## Descriptive experiment groups

| Recorded group | Period | Orders | Customers | Fees | Total CM | CM/order |
|---|---|---:|---:|---:|---:|---:|
| control | Night | 13,589 | 4,426 | 339,725.00 | -112,991.48 | -8.31 |
| control | Day | 71,512 | 18,087 | 1,072,680.00 | 6,929,790.88 | 96.90 |
| free_delivery | Night | 15,754 | 4,542 | 0.00 | -518,521.94 | -32.91 |
| free_delivery | Day | 72,871 | 18,265 | 1,093,065.00 | 7,100,522.88 | 97.44 |

These summaries cover observed deliveries and purchasing customers only. Conversion and order frequency can differ between groups. These numbers cannot identify a causal effect. A later analysis should start from the complete assignment roster.

## Reproduction and checks

Run `.\.venv\Scripts\python.exe src\unit_economics.py` after Phase 2, then `.\.venv\Scripts\python.exe -m pytest -q`. Rebuilding Phase 2 recreates its database and dictionary, so rerun this phase afterward. SQL uses fixed-point amounts and unrounded ratios. Display figures round only at presentation. CSV totals retain decimal precision. Python independently reads both Phase 2 Parquets and the original cost files. Decimal totals agreed exactly with DuckDB for every additive measure by city and overall, for both periods.

The CSV grain column separates overall from city series. Weekly files include All, Night and Day rows. Select a single grain and period before summing. Hours 0–23 use IST. Empty hours show zero orders and blank per-order metrics. The store file includes all stores in both periods. Missing night exposure means the store was not enabled.

### Reusable official queries

The ledger includes any idle costs. Use count(order_id) to exclude expense-only records.

```sql
-- Q6
SELECT period, sum(contribution_margin) / nullif(count(order_id),0) AS cm_per_order
FROM economics_ledger GROUP BY period ORDER BY period;

-- Q7
SELECT city, sum(contribution_margin) / nullif(count(order_id),0) AS cm_per_order
FROM economics_ledger WHERE period='Night' GROUP BY city
ORDER BY cm_per_order ASC NULLS LAST, city LIMIT 1;
```

See [SQL](../sql/unit_economics.sql), [data dictionary](data_dictionary.md) and [judgment log](ai_judgment_log.md).
