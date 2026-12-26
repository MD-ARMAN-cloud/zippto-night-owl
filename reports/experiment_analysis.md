# Zippto Night Owl | Did free delivery pay for itself?

**Retrospective randomized experiment · M4 · 28 September through 22 November 2026 · IST**

## Executive summary

**Do not renew the blanket waiver on these results.** The offer produced an estimated 2,038 extra night deliveries among 21,098 treated customers. Night variable contribution fell by ₹263,248. The estimated daytime gain covered only part of that loss, leaving a combined shortfall of ₹157,497 over eight weeks.

| Question | Finding |
|---|---|
| Did order volume increase? | Yes. +0.0966 night orders per assigned customer, +14.85% relative lift. Holm p = 1.661e-10. |
| Did more customers convert? | Unclear. +0.353 percentage points, 95% CI [-0.431, 1.137]. Both a small decline and a small gain remain plausible. |
| Did incremental profit improve? | No. Night variable contribution changed by ₹-12.48 per user (95% CI [-14.16, -10.80]). Including daytime, the change was ₹-7.47. |
| Was the behavior sustained? | The weekly effect weakened. Weeks 7–8 averaged +0.0030 orders per user above control, CI [-0.0019, 0.0080]. No post-offer follow-up exists. |
| Continue the blanket waiver? | No. Retain a paid comparison and test a narrower offer with an economic hurdle. |

## Design and hypotheses

The assignment unit and analysis unit are the **customer**. The eligible population is the full assignment roster of 42,000 customers. Assignment is dated 28 September 2026. Pre-experiment measurements cover 3 August through 27 September. The experiment covers eight Monday–Sunday weeks. Night includes placements from 00:00 to just before 04:00 IST. Post-launch deliveries retain their placement period even if the linked refund was posted later.

Control has 20,902 users and the observed night tariff of ₹25. Treatment has 21,098 users assigned free night delivery. Intention-to-treat (ITT) includes 1,666 customers with no delivery anywhere in the release. It also retains customers who never order at night. Only completed deliveries generate economic outcomes. Other customer-weeks remain zero.

These are retrospective hypotheses, without formal preregistration. The two primary nulls are zero assignment effects on (1) night deliveries per assigned customer and (2) night variable contribution per assigned customer. All comparisons are free delivery minus control. Positive order effects alone do not offset a loss in contribution.

## Assignment and compliance

The 50:50 sample-ratio check gives χ² = 0.9147, df = 1, p = 3.389e-01. The overall city distribution test gives p = 4.925e-01. The maximum absolute standardized mean difference is 0.0306 (pre_buyer). The 0.1 guideline is diagnostic. Neither a balanced table nor a nonsignificant sample-ratio test proves randomization.

| Baseline feature | Control | Free | SMD | Raw p |
|---|---|---|---|---|
| city_Bengaluru | 0.3406 | 0.3439 | 0.0069 | 4.784e-01 |
| city_Gurugram | 0.1817 | 0.1767 | -0.0129 | 1.852e-01 |
| city_Hyderabad | 0.1785 | 0.1767 | -0.0048 | 6.203e-01 |
| city_Mumbai | 0.2992 | 0.3027 | 0.0077 | 4.311e-01 |
| pre_buyer | 0.8577 | 0.8682 | 0.0306 | 1.726e-03 |
| pre_repeat | 0.6839 | 0.6945 | 0.0230 | 1.824e-02 |
| pre_refunded | 0.0938 | 0.0955 | 0.0058 | 5.547e-01 |
| tenure_days | 256.5688 | 253.6172 | -0.0255 | 8.847e-03 |
| pre_orders | 3.4141 | 3.4076 | -0.0021 | 8.257e-01 |
| pre_gmv | 1,972.9106 | 1,961.7794 | -0.0061 | 5.337e-01 |
| pre_refunds | 34.2908 | 36.1082 | 0.0136 | 1.638e-01 |
| pre_purchase_days | 3.2673 | 3.2532 | -0.0050 | 6.075e-01 |
| pre_discounts | 40.5344 | 40.2372 | -0.0050 | 6.093e-01 |

City and buyer indicators are proportions on a 0–1 scale. SMD is the mean difference divided by the square root of the average arm sample variance. Indicator tests use a pooled two-proportion z. Other balances use Welch tests. The city omnibus uses a contingency-table χ². Baseline tests are diagnostics, with unadjusted p-values. Pre-period buyer incidence, repeat purchase and tenure show nominal differences even though standardized imbalances are small. The expanded adjustment checks sensitivity to buyer status and tenure. Baseline refunds include only adjustments already posted before launch.

Roster, date, membership and delivery-arm checks found 0 exceptions. All 15,754 treatment night deliveries recorded zero fees. All 13,589 control night deliveries recorded ₹25. No daytime delivery was free. This checks billing fields for delivered orders. Offer exposure, actual collection, device sharing, abandonment and access through other accounts cannot be measured. The assignment random-number generator and intended split are not independently documented. We use the challenge's randomized design and requested 50:50 diagnostic.

## Estimation and error control

All tests are two-sided at α = 0.05. Continuous customer outcomes use Welch t tests and Satterthwaite intervals. Conversion and unconditional repeat use pooled two-proportion tests and unpooled normal intervals. Rates display arm percentages and absolute differences in percentage points (pp). All other effects use the units shown. Relative lift is 100 × (T/C − 1), with a log-ratio 95% interval from the two arm variances for positive means. Lift is omitted for nonpositive controls. Zero treatment fees are structural, giving a fixed −100% fee contrast.

AOV, refund share, on-time share, conditional outcomes and CM per order are ratios of totals. For a ratio R = ΣX/ΣY, the customer influence is (Xᵢ − RYᵢ)/mean(Y). Divide its sample variance by the arm size and sum arm variances for the difference. A two-sided normal test uses that standard error. Customers, including those with zero orders, supply the independent observations.

The bootstrap resamples customers with replacement within each arm in 10,000 draws, seed 20260928, batches of 64. Each draw recomputes ratios from resampled totals. Common draws preserve covariance across outcomes. Bootstrap intervals use the 2.5th and 97.5th percentiles. All p-values come from analytical tests. Extreme tails below 1e-300 are exported as flagged upper bounds with the corresponding conservative Holm bound.

Holm adjustment covers the two primary tests together. Separate secondary families cover behavior (conversion, repeat, AOV), finance (GMV, fees, day and total contribution), operational guardrails (refunds, on-time and day orders), two conditional descriptions and two accounting descriptions. Intervals are pointwise. Weekly and fortnightly comparisons adjust within each outcome and resolution. The early-to-late contrast is a single planned retrospective comparison. The city analyses use separate Holm families of 16 local contrasts and four interaction tests. Sensitivity checks are descriptive.

## Customer outcomes over eight weeks

The Q12 counts reconcile exactly. Free delivery recorded 15,754 / 21,098 = 0.746705849 orders per assigned customer. Control recorded 13,589 / 20,902 = 0.650129174. The full-precision calculation gives 14.854997819% lift.

4,426 control customers and 4,542 treated customers placed night orders. Those counts supply the denominators for the two starred descriptive measures. The inference unit remains the assigned customer throughout.

| Outcome | Unit | Control | Free | Difference | 95% CI | Lift % | 95% lift CI, % | p | Holm p |
|---|---|---|---|---|---|---|---|---|---|
| Night orders / user | orders/user | 0.6501 | 0.7467 | 0.0966 | [0.0670, 0.1262] | 14.85 | [10.09, 19.83] | 1.661e-10 | 1.661e-10 |
| Night variable contribution / user | INR/user | 40.2984 | 27.8211 | -12.4774 | [-14.1554, -10.7993] | -30.96 | [-34.28, -27.48] | 5.503e-48 | 1.101e-47 |
| Night conversion | pp | 21.1750 | 21.5281 | 0.3531 | [-0.4307, 1.1369] | 1.67 | [-2.00, 5.47] | 3.773e-01 | 7.546e-01 |
| Two or more night orders | pp | 17.6299 | 18.9686 | 1.3387 | [0.5993, 2.0782] | 7.59 | [3.33, 12.04] | 3.889e-04 | 1.167e-03 |
| Night AOV | INR/order | 474.5427 | 475.5359 | 0.9932 | [-4.2065, 6.1929] | 0.21 | [-0.88, 1.31] | 7.081e-01 | 7.546e-01 |
| Orders / night buyer* | orders/buyer | 3.0703 | 3.4685 | 0.3982 | [0.3292, 0.4673] | 12.97 | [10.60, 15.39] | 1.359e-29 | 2.717e-29 |
| Repeat among buyers* | pp | 83.2580 | 88.1110 | 4.8529 | [3.4052, 6.3007] | 5.83 | [4.05, 7.64] | 5.030e-11 | 5.030e-11 |
| Night GMV / user | INR/user | 308.5141 | 355.0855 | 46.5714 | [32.0306, 61.1122] | 15.10 | [10.16, 20.25] | 3.473e-10 | 1.042e-09 |
| Night fees / user | INR/user | 16.2532 | 0.0000 | -16.2532 | [-16.7474, -15.7591] | -100.00 | [-100.00, -100.00] | <1.000e-300 | <4.000e-300 |
| Allocated night CM / user | INR/user | -5.4058 | -24.5768 | -19.1711 | [-20.5000, -17.8421] | — | — | 4.881e-174 | 4.881e-174 |
| Allocated CM / night order | INR/order | -8.3149 | -32.9137 | -24.5987 | [-26.1694, -23.0281] | — | — | 6.342e-207 | 1.268e-206 |
| Day variable contribution / user | INR/user | 331.5372 | 336.5496 | 5.0124 | [-1.0687, 11.0934] | 1.51 | [-0.32, 3.38] | 1.062e-01 | 1.062e-01 |
| Total variable contribution / user | INR/user | 371.8357 | 364.3706 | -7.4650 | [-13.7721, -1.1580] | -2.01 | [-3.67, -0.31] | 2.035e-02 | 4.071e-02 |
| Night refunds / GMV | pp | 2.7349 | 2.7048 | -0.0301 | [-0.3841, 0.3240] | -1.10 | [-13.16, 12.64] | 8.678e-01 | 1.000e+00 |
| Night on time | pp | 80.2561 | 80.3605 | 0.1045 | [-0.8094, 1.0183] | 0.13 | [-1.00, 1.28] | 8.227e-01 | 1.000e+00 |
| Day orders / user | orders/user | 3.4213 | 3.4539 | 0.0326 | [-0.0260, 0.0912] | 0.95 | [-0.75, 2.69] | 2.752e-01 | 8.255e-01 |

**Reach versus depth.** The share placing at least two night orders rose by 1.34 pp (Holm p = 1.167e-03). The change in first purchase is much less certain. The results are consistent with more frequent use during the offer. The starred comparisons condition on purchase, which treatment can change. Their contrasts do not identify effects on a fixed population of buyers. The AOV and operational ratios describe the mix of orders generated. Night sales rose by ₹46.57 per assigned customer, with little evidence of a change in basket size (AOV difference ₹0.99). The extra volume explains most of the sales gain. The intervals for refund share, on-time delivery and daytime order frequency include zero. This does not establish equivalence or rule out displacement.

![Conversion and frequency comparisons](figures/experiment/conversion_frequency.png)

[Interactive figure · Conversion and frequency comparisons](figures/experiment/conversion_frequency.html)

## Novelty and persistence

Every week uses the original assignment counts. Conversion is the percentage buying at least once in the stated window. Two-week order counts and contribution are weekly averages per assigned user.

| Week | Control | Free | Δ orders | 95% CI | Lift % | Conversion % C / T | Night VC ₹ C / T |
|---|---|---|---|---|---|---|---|
| 1 | 0.0794 | 0.1084 | 0.02903 | [0.02224, 0.03582] | 36.57 | 6.61 / 8.57 | 4.74 / 3.97 |
| 2 | 0.0789 | 0.1003 | 0.02145 | [0.01491, 0.02799] | 27.19 | 6.75 / 8.14 | 5.01 / 3.84 |
| 3 | 0.0851 | 0.0954 | 0.01025 | [0.00365, 0.01685] | 12.05 | 7.09 / 7.67 | 5.26 / 3.51 |
| 4 | 0.0790 | 0.0904 | 0.01140 | [0.00511, 0.01769] | 14.42 | 6.75 / 7.48 | 4.87 / 3.37 |
| 5 | 0.0801 | 0.0883 | 0.00817 | [0.00185, 0.01448] | 10.19 | 6.78 / 7.31 | 4.96 / 3.31 |
| 6 | 0.0815 | 0.0917 | 0.01019 | [0.00381, 0.01657] | 12.51 | 6.89 / 7.54 | 5.10 / 3.47 |
| 7 | 0.0819 | 0.0880 | 0.00611 | [-0.00031, 0.01253] | 7.47 | 6.77 / 7.19 | 5.05 / 3.22 |
| 8 | 0.0843 | 0.0842 | -0.00002 | [-0.00632, 0.00627] | -0.03 | 7.17 / 6.92 | 5.31 / 3.14 |

| Week | Control | Free | Δ orders | 95% CI | Lift % | Conversion % C / T | Night VC ₹ C / T |
|---|---|---|---|---|---|---|---|
| 1–2 | 0.0791 | 0.1044 | 0.02524 | [0.01996, 0.03052] | 31.90 | 11.30 / 13.61 | 4.88 / 3.90 |
| 3–4 | 0.0821 | 0.0929 | 0.01083 | [0.00577, 0.01588] | 13.19 | 11.69 / 12.62 | 5.06 / 3.44 |
| 5–6 | 0.0808 | 0.0900 | 0.00918 | [0.00421, 0.01415] | 11.36 | 11.53 / 12.40 | 5.03 / 3.39 |
| 7–8 | 0.0831 | 0.0861 | 0.00304 | [-0.00191, 0.00800] | 3.67 | 11.74 / 11.92 | 5.18 / 3.18 |

Average lift fell from 31.90% in weeks 1–2 to 3.67% in weeks 7–8. For every customer we calculated average late weekly orders minus average early weekly orders. The difference in these changes was -0.02219 orders/user/week (95% CI [-0.02789, -0.01650], Welch p = 2.348e-14). This directly tests attenuation while preserving within-person dependence. The final fortnight is compatible with a small gain or decline. The offer was still active. Permanent habit formation and retention after withdrawal remain unknown.

![Weekly night orders per assigned user](figures/experiment/weekly_frequency.png)

[Interactive figure · Weekly night orders per assigned user](figures/experiment/weekly_frequency.html)

![Relative weekly lift and confidence intervals](figures/experiment/weekly_lift.png)

[Interactive figure · Relative weekly lift and confidence intervals](figures/experiment/weekly_lift.html)

![Early versus late effects](figures/experiment/early_late.png)

[Interactive figure · Early versus late effects](figures/experiment/early_late.html)

## Economics of the waiver

Multiply each per-user ITT contrast by the treated population. Intervals below use customer bootstrap percentiles. Fractional incremental order counts are expectations. The tariff, gross observed subsidy and scheduled cost assumption are fixed inputs.

| Measure | Unit | Estimate | 95% CI |
|---|---|---|---|
| control tariff | INR/order | 25.00 | — |
| orders per user | orders/user | 0.0966 | [0.0672, 0.1261] |
| incremental orders | orders | 2,037.57 | [1,418.43, 2,660.50] |
| incremental night gmv | INR | 982,563.40 | [681,452.59, 1,283,441.99] |
| gross waived | INR | 393,850.00 | — |
| expected control fees | INR | 342,910.63 | [332,538.65, 353,559.56] |
| incremental fee revenue | INR | -342,910.63 | [-353,559.56, -332,538.65] |
| incremental night vc | INR | -263,247.90 | [-297,882.29, -228,515.74] |
| incremental day vc | INR | 105,750.70 | [-21,917.99, 234,429.17] |
| incremental total vc | INR | -157,497.20 | [-290,761.90, -23,812.10] |
| allocated accounting change | INR | -404,470.93 | [-432,464.92, -376,975.41] |
| incremental shared fixed cost | INR | 0.00 | — |
| cost per incremental order | INR/incremental order | 129.20 | [87.31, 207.49] |
| all hours cost per incremental order | INR/incremental order | 77.30 | [10.77, 169.38] |

The gross subsidy of ₹393,850.00 prices every observed treatment order at ₹25. The lower volume per user in control implies ₹342,910.63 of counterfactual fees. The assignment contrast estimates lost fee revenue under randomization and no interference. Fees are already in contribution. Subtracting the subsidy again would double count the loss.

**Why higher sales did not pay for the waiver.** Excluding fees, the extra sales and the change in basket mix added an estimated ₹79,662.73 in night contribution after variable costs. This covered only 23.2% of lost fees. Night variable contribution stayed positive in both arms, but the waiver reduced it from ₹40.30 to ₹27.82 per assigned customer.

With the store schedule held constant, additional night orders cost an estimated ₹129.20 each in foregone night contribution. This is the negative contribution contrast divided by the volume contrast, using paired bootstrap draws for uncertainty. The daytime gain is uncertain and the all-hours estimate remains negative.

Variable contribution uses the supplied goods margin on (GMV minus discount), plus fees, minus hourly rider and packaging costs. Linked refunds enter sensitivity cases only. The schedule includes 896 store-nights costing ₹2,060,800. Every scheduled store-night had at least one order, so the ledger allocates the full bill. A different order mix redistributes the existing store-night bill. Fully allocated comparisons hold observed allocations fixed and describe accounting incidence only. Their intervals ignore dependence from sharing capacity. A different store schedule requires separate costing.

Phase 3's fixed-volume cases price the whole network. Charging everyone the observed control fee gave ₹-237,663.43 fully allocated night CM. Free delivery for everyone gave ₹-971,238.43. Those cases reprice the same baskets. The randomized comparison lets volume and mix respond, scales to treated users only and holds shared expenditure constant.

![Incremental economic impact](figures/experiment/financial_impact.png)

[Interactive figure · Incremental economic impact](figures/experiment/financial_impact.html)

## Exploratory city comparisons

Cities follow each customer's canonical home city. Conversion levels are percentages and their differences are in percentage points. AOV is rupees per night order and contribution is rupees per user.

| City | C / T users | Measure | Control | Free | Δ | 95% CI | Holm p |
|---|---|---|---|---|---|---|---|
| Bengaluru | 7,119 / 7,255 | Night orders / user | 0.665 | 0.736 | 0.071 | [0.021, 0.122] | 5.675e-02 |
| Bengaluru | 7,119 / 7,255 | Night conversion | 21.646 | 21.337 | -0.309 | [-1.652, 1.034] | 1.000e+00 |
| Bengaluru | 7,119 / 7,255 | Night AOV | 473.649 | 480.575 | 6.926 | [-1.758, 15.611] | 9.442e-01 |
| Bengaluru | 7,119 / 7,255 | Night variable contribution / user | 41.090 | 28.238 | -12.853 | [-15.725, -9.980] | 3.206e-17 |
| Gurugram | 3,798 / 3,729 | Night orders / user | 0.628 | 0.765 | 0.137 | [0.067, 0.208] | 1.608e-03 |
| Gurugram | 3,798 / 3,729 | Night conversion | 20.537 | 21.534 | 0.997 | [-0.845, 2.839] | 1.000e+00 |
| Gurugram | 3,798 / 3,729 | Night AOV | 470.521 | 472.118 | 1.598 | [-11.286, 14.481] | 1.000e+00 |
| Gurugram | 3,798 / 3,729 | Night variable contribution / user | 38.355 | 27.929 | -10.426 | [-14.381, -6.470] | 3.175e-06 |
| Hyderabad | 3,731 / 3,727 | Night orders / user | 0.645 | 0.712 | 0.068 | [-0.002, 0.137] | 5.019e-01 |
| Hyderabad | 3,731 / 3,727 | Night conversion | 21.094 | 20.741 | -0.353 | [-2.199, 1.493] | 1.000e+00 |
| Hyderabad | 3,731 / 3,727 | Night AOV | 480.805 | 475.862 | -4.943 | [-17.850, 7.964] | 1.000e+00 |
| Hyderabad | 3,731 / 3,727 | Night variable contribution / user | 40.806 | 26.578 | -14.227 | [-18.236, -10.218] | 5.331e-11 |
| Mumbai | 6,254 / 6,387 | Night orders / user | 0.650 | 0.768 | 0.118 | [0.064, 0.172] | 2.461e-04 |
| Mumbai | 6,254 / 6,387 | Night conversion | 21.075 | 22.201 | 1.127 | [-0.309, 2.562] | 9.442e-01 |
| Mumbai | 6,254 / 6,387 | Night AOV | 474.236 | 471.864 | -2.373 | [-11.567, 6.821] | 1.000e+00 |
| Mumbai | 6,254 / 6,387 | Night variable contribution / user | 40.275 | 28.010 | -12.265 | [-15.312, -9.218] | 4.959e-14 |

| Omnibus interaction | Wald χ² | df | p | Holm p |
|---|---|---|---|---|
| Night orders / user | 3.499 | 3 | 3.209e-01 | 1.000e+00 |
| Night conversion | 3.081 | 3 | 3.793e-01 | 1.000e+00 |
| Night AOV | 3.124 | 3 | 3.729e-01 | 1.000e+00 |
| Night variable contribution / user | 1.850 | 3 | 6.041e-01 | 1.000e+00 |

The joint interaction test asks whether the four independent city effects are equal. It sums squared deviations from the inverse-variance weighted effect, weighted by inverse variance. This is a Wald test of the three treatment-by-city contrasts, including ratio influence variances for AOV. No interaction survives adjustment. Different local significance levels do not support a city-specific policy.

![City-level night order effects](figures/experiment/city_forest.png)

[Interactive figure · City-level night order effects](figures/experiment/city_forest.html)

## Robustness

The main comparison stays unadjusted. CUPED-style regression uses centered, standardized pre-period orders and GMV, assignment, and interactions between assignment and each covariate. The treatment coefficient estimates the effect at the pooled baseline means. Standard errors use HC2. Expanded models also use pre-period purchase incidence and tenure. Positive variance reduction means higher precision.

| Metric | Model | Raw Δ | Raw SE | Adjusted Δ | SE | 95% CI | Variance reduction % |
|---|---|---|---|---|---|---|---|
| night_frequency | CUPED | 0.0966 | 0.0151 | 0.0966 | 0.0151 | [0.0669, 0.1262] | 0.027 |
| night_frequency | expanded | 0.0966 | 0.0151 | 0.0970 | 0.0151 | [0.0674, 0.1266] | -0.136 |
| night_vc | CUPED | -12.4774 | 0.8561 | -12.4760 | 0.8560 | [-14.1538, -10.7983] | 0.036 |
| night_vc | expanded | -12.4774 | 0.8561 | -12.4848 | 0.8566 | [-14.1636, -10.8059] | -0.101 |
| total_vc | CUPED | -7.4650 | 3.2179 | -7.0666 | 2.6386 | [-12.2380, -1.8951] | 32.765 |
| total_vc | expanded | -7.4650 | 3.2179 | -7.1140 | 2.6397 | [-12.2878, -1.9403] | 32.705 |

| Metric | Check | Δ | 95% CI | p |
|---|---|---|---|---|
| night_frequency | p99 exposure cap | 0.0890 | [0.0605, 0.1175] | 9.431e-10 |
| night_vc | p99 exposure cap | -12.5305 | [-14.1568, -10.9042] | 2.197e-51 |
| night_vc | refund_goods_base | -12.7341 | [-14.3469, -11.1213] | 7.309e-54 |
| night_vc | refund_full | -13.6443 | [-15.3838, -11.9048] | 3.447e-53 |
| total_vc | refund_goods_base | -7.7527 | [-13.9342, -1.5712] | 1.397e-02 |
| total_vc | refund_full | -8.7727 | [-15.0166, -2.5288] | 5.893e-03 |
| pre_orders | pre_placebo | -0.0065 | [-0.0648, 0.0517] | 8.257e-01 |
| pre_gmv | pre_placebo | -11.1312 | [-46.1883, 23.9259] | 5.337e-01 |

Proportional order exposure cap 6, 376 people affected. This pooled 99th percentile cap scales order counts and night contribution together for a sensitivity check. The main analysis retains everyone. Alternative accounting reduces the goods base by refunds or subtracts their full amount. The negative economic direction persists. Pre-assignment frequency and GMV placebo intervals include zero. Pre-period precision gains are small for the night outcomes.

| Measure | Analytical 95% CI | Bootstrap 95% CI |
|---|---|---|
| Night orders / user | [0.0670, 0.1262] | [0.0672, 0.1261] |
| Night variable contribution / user | [-14.1554, -10.7993] | [-14.1190, -10.8312] |
| Night conversion | [-0.4307, 1.1369] | [-0.4248, 1.1470] |
| Two or more night orders | [0.5993, 2.0782] | [0.6018, 2.0730] |
| Night AOV | [-4.2065, 6.1929] | [-4.2561, 6.1678] |
| Night GMV / user | [32.0306, 61.1122] | [32.2994, 60.8324] |
| Night fees / user | [-16.7474, -15.7591] | [-16.7580, -15.7616] |
| Day variable contribution / user | [-1.0687, 11.0934] | [-1.0389, 11.1114] |
| Total variable contribution / user | [-13.7721, -1.1580] | [-13.7815, -1.1286] |

## Limitations and decision

Shared riders and store congestion can transmit effects between arms. The experiment measures a mixed rollout in four cities over eight weeks. A universal policy could change capacity and customer mix. The roster records assignments, but the randomization audit trail, offer impressions and long-term outcomes are unavailable. Multiple tests increase the chance of isolated findings. Selection among converters limits buyer-only comparisons.

**Do not continue the blanket waiver unchanged.** Keep night service and delivery pricing as separate decisions. Test a bounded, targeted incentive against a paid control. Specify all-hours variable contribution, capacity guardrails and a post-offer retention window in advance. Evaluate whether future value offsets the measured shortfall before expanding the subsidy.

## Reproduce

From the project root with the pinned environment and existing Phase 2–4 outputs, run the commands below. The browser is used only to render local figures. Chrome or Edge is required for PNG export. Use `--html-only` to skip PNG rendering. Keep plotly.min.js alongside the interactive files.

```powershell
.\.venv\Scripts\python.exe src\experiment_analysis.py
.\.venv\Scripts\python.exe -m pytest -v
```

The SQL reads the existing database in read-only mode. The two experiment Parquets are independent outputs. [Randomization](randomization_checks.csv) · [Outcomes](experiment_results.csv) · [Time](weekly_experiment_effects.csv) · [City](city_experiment_effects.csv) · [Robustness](experiment_robustness.csv) · [Economics](experiment_economics.csv) · [Dictionary](data_dictionary.md) · [Judgment log](ai_judgment_log.md).
