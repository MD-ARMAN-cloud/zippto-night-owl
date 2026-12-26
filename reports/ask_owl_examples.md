# Ask Owl conversations

These deterministic examples use the validated release. Each section starts a fresh conversation. The source of every analytical answer is shown below.

## Choose a city for review

**You**  
Which city should we prioritise?

**Ask Owl**  
Review Gurugram first for total night loss. Contribution is −₹2,65,379.95 across 5,239 orders.

Ranked by total contribution. Per-order losses can rank differently. Verify avoidable staffing costs before changing schedules.

Observed / Network · Night / 28 Sep – 22 Nov 2026 IST  
Source / Phase 3 · fact_order_economics + fact_store_night_economics · sales, cells and calendar projections

**You**  
Worst city by night CM per order

**Ask Owl**  
Lowest contribution margin per order · Hyderabad −₹52.14.

Whole nights include idle shifts. Hour or assignment slices keep allocated shares only. Refunds reduce net GMV separately.

Observed / Network · Night / 28 Sep – 22 Nov 2026 IST  
Source / Phase 3 · fact_order_economics + fact_store_night_economics · sales, cells and calendar projections

## Refine the geography

**You**  
Show night orders

**Ask Owl**  
Delivered orders · 29,343.

Delivered demand excludes cancellations and test placements. Volume and basket size alone do not establish profitability.

Observed / Network · Night / 28 Sep – 22 Nov 2026 IST  
Source / Phase 3 · fact_order_economics + fact_store_night_economics · sales, cells and calendar projections

**You**  
What about Mumbai?

**Ask Owl**  
Delivered orders · 8,973.

Delivered demand excludes cancellations and test placements. Volume and basket size alone do not establish profitability.

Observed / Mumbai · Night / 28 Sep – 22 Nov 2026 IST  
Source / Phase 3 · fact_order_economics + fact_store_night_economics · sales, cells and calendar projections

## Change one simulation lever

**You**  
What if rider costs fall by 15%?

**Ask Owl**  
Contribution moves from −₹6,31,513.43 to −₹3,76,229.33, a change of ₹2,55,284.10. Modeled deliveries total 29,343.00.

The result remains below break-even. Mechanical sensitivity at constant mix. No price response or capacity change is inferred. Whole nights include idle shifts. Hour or assignment slices keep allocated shares only. Refunds reduce net GMV separately.

Mechanical simulation / Network · Night · rider -15% / 28 Sep – 22 Nov 2026 IST  
Source / Phase 3 · fact_order_economics + fact_store_night_economics · sales, cells and calendar projections · dashboard.metrics.simulate

**You**  
What about 20%?

**Ask Owl**  
Contribution moves from −₹6,31,513.43 to −₹2,91,134.63, a change of ₹3,40,378.80. Modeled deliveries total 29,343.00.

The result remains below break-even. Mechanical sensitivity at constant mix. No price response or capacity change is inferred. Whole nights include idle shifts. Hour or assignment slices keep allocated shares only. Refunds reduce net GMV separately.

Mechanical simulation / Network · Night · rider -20% / 28 Sep – 22 Nov 2026 IST  
Source / Phase 3 · fact_order_economics + fact_store_night_economics · sales, cells and calendar projections · dashboard.metrics.simulate

## Separate a projection from a pricing decision

**You**  
Can we break even next month?

**Ask Owl**  
Existing mix · 13,599.31 night deliveries (95% range 12,559–14,635). Contribution −₹3,59,524.66, or −₹26.44 per order. Variable contribution ₹6,70,875.34 less ₹10,30,400.00 scheduled costs. Break-even needs 16.27 more orders per store-night (53.59% growth). Daily and weekly values are in the evidence table.

Assumes unchanged basket mix, store availability and costs. Late lift is uncertain. Ranges exclude policy and cost uncertainty.

Forecast · existing mix / Network · Night · Existing mix / 23 Nov – 20 Dec 2026 IST  
Source / Phase 7 · forecast_scenarios.csv · Phase 5 late lift and Phase 3 ledger

**You**  
What happens if everyone pays the delivery fee?

**Ask Owl**  
All paid · 13,353.47 night deliveries (95% range 12,332–14,371). Contribution −₹2,00,954.88, or −₹15.05 per order. Variable contribution ₹8,29,445.12 less ₹10,30,400.00 scheduled costs. Existing mix −₹3,59,524.66. Change ₹1,58,569.78. Break-even needs 7.22 more orders per store-night (24.23% growth). Daily and weekly values are in the evidence table.

Assumes unchanged basket mix, store availability and costs. Late lift is uncertain. Ranges exclude policy and cost uncertainty.

Conditional policy scenario / Network · Night · All paid / 23 Nov – 20 Dec 2026 IST  
Source / Phase 7 · forecast_scenarios.csv · Phase 5 late lift and Phase 3 ledger

## Interpret the experiment

**You**  
Did free delivery create lasting customer habits?

**Ask Owl**  
Lasting habits are unproven. Order lift fell from 31.90% to 3.67%. The late 95% interval spans −2.24% to 9.92%.

Both groups could buy at night. There is no observation after withdrawal. Compare early and late estimates cautiously.

Randomized comparison / Network / 28 Sep – 22 Nov 2026 IST  
Source / Phase 5 · weekly_experiment_effects.csv

**You**  
What is the daytime spillover?

**Ask Owl**  
Day orders · control 3.42130, free 3.45393. Difference 0.03263 orders/user (95% CI −0.02598 to 0.09124). Holm p = 0.8255.

The adjusted result is inconclusive. Daytime volume per assigned user. Randomization tests a fee waiver. Both arms had night access.

Randomized fee effect / Network · Both assigned groups / 28 Sep – 22 Nov 2026 IST  
Source / Phase 5 · experiment_results.csv

## Ask for evidence outside the available scope

**You**  
Did night deliveries cause daytime sales?

**Ask Owl**  
Only the randomized fee waiver supports causal comparisons. Ask for a descriptive comparison or the experiment effect.

**You**  
What share of orders were refunded?

**Ask Owl**  
That count or denominator is unavailable here. Refund rate uses refunded GMV over original GMV.
