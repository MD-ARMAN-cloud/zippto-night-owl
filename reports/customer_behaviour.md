# Do night customers also order more during the day?

**No clear difference.** Over the eight launch weeks, 8,968 night buyers averaged 3.439 day deliveries. The other 33,032 customers averaged 3.437. The raw gap was +0.0018 orders per customer (95% CI [-0.0694, 0.0731]). After baseline adjustment the gap was -0.0339 (95% CI [-0.0891, 0.0214], Holm p = 0.459). Both modest substitution and modest additional use remain plausible.

## Population and timing

The assignment roster supplies 42,000 customers including 1,666 with no delivered order anywhere. All outcomes use cleaned delivered placements in IST. Day runs from 04:00 through 23:59. Night buyers placed at least one night order from 28 September through 22 November 2026. Comparison customers placed none. Grouping on purchases during the outcome period creates selection risk. Demand intensity, work schedules and access can affect both behaviors. Assignment to the fee waiver is randomized. Night adoption is voluntary.

All 42,000 customers signed up by 3 August, the start of the eight-week baseline. 5,756 had no baseline purchase and 13,053 had fewer than two. They stay in the primary estimates. A no-purchase indicator and log transforms allow a distinct baseline at zero. The established-customer check requires at least two baseline orders and full observation.

[Daytime purchasing by night adoption · interactive](figures/growth/daytime.html)

### 3 Aug – 27 Sep · baseline

| Day measure | Comparison | Night buyers | Difference | 95% CI | Raw p | Holm p |
| --- | --- | --- | --- | --- | --- | --- |
| Orders / customer | 3.399 | 3.454 | 0.055 | [-0.016, 0.126] | 0.13 | 0.651 |
| Day conversion (%) | 86.186 | 86.697 | 0.511 | [-0.284, 1.306] | 0.212 | 0.657 |
| GMV / customer (₹) | 1,960.868 | 1,991.079 | 30.210 | [-12.349, 72.770] | 0.164 | 0.657 |
| AOV (₹) | 576.874 | 576.465 | −0.409 | [-3.895, 3.077] | 0.818 | 0.818 |
| CM / customer (₹) | 331.472 | 336.187 | 4.715 | [-2.664, 12.094] | 0.21 | 0.657 |
| Repeat among day buyers (%) | 79.662 | 80.617 | 0.955 | [-0.040, 1.951] | 0.06 | 0.36 |

### 28 Sep – 22 Nov · after launch

| Day measure | Comparison | Night buyers | Difference | 95% CI | Raw p | Holm p |
| --- | --- | --- | --- | --- | --- | --- |
| Orders / customer | 3.437 | 3.439 | 0.002 | [-0.069, 0.073] | 0.96 | 1 |
| Day conversion (%) | 86.619 | 86.307 | −0.312 | [-1.113, 0.489] | 0.442 | 1 |
| GMV / customer (₹) | 1,978.021 | 1,976.545 | −1.477 | [-44.078, 41.125] | 0.946 | 1 |
| AOV (₹) | 575.457 | 574.724 | −0.733 | [-4.168, 2.702] | 0.676 | 1 |
| CM / customer (₹) | 334.102 | 333.882 | −0.220 | [-7.606, 7.166] | 0.953 | 1 |
| Repeat among day buyers (%) | 80.145 | 80.413 | 0.269 | [-0.729, 1.266] | 0.598 | 1 |

## Temporal robustness

Freeze adoption after 25 October. The 7,496 early adopters placed a night order in weeks 1–4. The other 34,504 include 1,472 people who adopted later. Later orders never define early membership. Compare day outcomes in weeks 5–8 with the final four weeks before launch. All adjustment features precede launch except assignment at launch. No early post-launch daytime outcomes are controls.

The later adjusted difference is +0.0066 orders per customer, 95% CI [-0.0310, 0.0441]. Separating the windows improves temporal ordering but leaves unmeasured selection.

### 31 Aug – 27 Sep · matched four-week baseline

| Day measure | Comparison | Night buyers | Difference | 95% CI | Raw p | Holm p |
| --- | --- | --- | --- | --- | --- | --- |
| Orders / customer | 1.699 | 1.731 | 0.031 | [-0.014, 0.077] | 0.171 | 1 |
| Day conversion (%) | 70.516 | 71.105 | 0.588 | [-0.545, 1.721] | 0.311 | 1 |
| GMV / customer (₹) | 981.479 | 1,000.912 | 19.433 | [-8.108, 46.973] | 0.167 | 1 |
| AOV (₹) | 577.624 | 578.342 | 0.718 | [-4.596, 6.033] | 0.791 | 1 |
| CM / customer (₹) | 165.955 | 169.179 | 3.224 | [-1.603, 8.051] | 0.191 | 1 |
| Repeat among day buyers (%) | 61.859 | 62.308 | 0.448 | [-0.989, 1.885] | 0.541 | 1 |

### 26 Oct – 22 Nov · subsequent daytime behavior

| Day measure | Comparison | Night buyers | Difference | 95% CI | Raw p | Holm p |
| --- | --- | --- | --- | --- | --- | --- |
| Orders / customer | 1.709 | 1.735 | 0.027 | [-0.018, 0.071] | 0.239 | 1 |
| Day conversion (%) | 71.050 | 71.398 | 0.348 | [-0.781, 1.478] | 0.546 | 1 |
| GMV / customer (₹) | 984.042 | 992.422 | 8.380 | [-18.526, 35.287] | 0.542 | 1 |
| AOV (₹) | 575.959 | 571.938 | −4.021 | [-9.192, 1.149] | 0.127 | 0.764 |
| CM / customer (₹) | 166.283 | 167.291 | 1.009 | [-3.703, 5.720] | 0.675 | 1 |
| Repeat among day buyers (%) | 61.995 | 62.668 | 0.673 | [-0.758, 2.105] | 0.356 | 1 |

## Estimation and model checks

All differences are adopter minus comparison. Conversion divides buyers by the entire cohort. Repeat divides customers with two or more day deliveries by day buyers. AOV divides gross day GMV by day orders. Percentage contrasts are in points. Day contribution follows the Phase 3 goods-margin, discount, fee, rider and packaging formula. Linked refunds remain separate. Tests are two-sided at 5% with pointwise 95% intervals. Independent units are customers. Welch tests compare means. Conversion uses a pooled two-proportion test. AOV and repeat use customer-level ratio influence variances. Holm correction groups the six comparisons within each window.

The primary model is an additive customer regression with an adoption indicator, pre-launch order count, GMV, tenure at assignment, their log(1+x) transforms, a zero-order indicator, city indicators and fee assignment. All have equal baseline exposure, so constant exposure drops out. HC3 errors allow unequal variance. The coefficient estimates a conditional mean difference under common slopes. Holm adjusts the two primary adjusted order contrasts. Other comparisons are separate sensitivity families by study.

| Study | Measure | Method | N | Estimate | 95% CI | p | Holm p |
| --- | --- | --- | --- | --- | --- | --- | --- |
| Full | day_orders | OLS HC3 | 42,000 | −0.0339 | [-0.0891, 0.0214] | 0.23 | 0.459 |
| Full | day_gmv | OLS HC3 | 42,000 | −21.8800 | [-55.7953, 12.0354] | 0.206 | 0.824 |
| Full | day_contribution | OLS HC3 | 42,000 | −3.6598 | [-9.6271, 2.3074] | 0.229 | 0.824 |
| Full | day_conversion_pp | OLS HC3 | 42,000 | −0.5922 | [-1.3377, 0.1533] | 0.119 | 0.597 |
| Full | order_rate_ratio | Poisson HC0 | 42,000 | 0.9901 | [0.9743, 1.0061] | 0.223 | 0.824 |
| Full | established_orders | OLS HC3 | 28,947 | −0.0256 | [-0.0993, 0.0480] | 0.495 | 0.824 |
| Full | change_contrast | Welch on changes | 42,000 | −0.0530 | [-0.1141, 0.0081] | 0.0889 | 0.533 |
| Temporal | day_orders | OLS HC3 | 42,000 | 0.0066 | [-0.0310, 0.0441] | 0.732 | 0.732 |
| Temporal | day_gmv | OLS HC3 | 42,000 | −3.1143 | [-26.3338, 20.1052] | 0.793 | 1 |
| Temporal | day_contribution | OLS HC3 | 42,000 | −0.9265 | [-5.0421, 3.1892] | 0.659 | 1 |
| Temporal | day_conversion_pp | OLS HC3 | 42,000 | −0.0210 | [-1.0693, 1.0273] | 0.969 | 1 |
| Temporal | order_rate_ratio | Poisson HC0 | 42,000 | 1.0036 | [0.9821, 1.0256] | 0.745 | 1 |
| Temporal | established_orders | OLS HC3 | 28,947 | 0.0073 | [-0.0424, 0.0570] | 0.774 | 1 |
| Temporal | change_contrast | Welch on changes | 42,000 | −0.0048 | [-0.0514, 0.0418] | 0.839 | 1 |

The robust Poisson model reports an order-rate ratio with null 1. Other estimates use differences, including a linear probability sensitivity in percentage points. Change contrasts compare equal-length post-minus-pre differences via Welch. They do not assume that the cohorts would have followed parallel trends. Day spend and contribution are in rupees.

| Study | Max abs SMD before / weighted | Fitted adoption range | Overlap ESS, others / night | Overlap order gap | OLS R² | Max leverage | Poisson dispersion |
| --- | --- | --- | --- | --- | --- | --- | --- |
| Full | 0.0268 / 0.0029 | 0.191–0.228 | 33,002 / 8,967 | -0.0339 | 0.401 | 0.0099 | 1.63 |
| Temporal | 0.0522 / 0.0073 | 0.142–0.207 | 34,392 / 7,495 | +0.0065 | 0.293 | 0.0099 | 1.32 |

Balance uses the difference divided by the root mean of the two sample variances. Constant fields have undefined SMD. A separate logistic propensity model on the same baseline covariates weights adopters by 1−p and others by p. This overlap estimate is a descriptive sensitivity with its own target population. Close balance is expected for modeled features. The largest fraction of negative predicted order means was 0.00%. Poisson dispersion exceeds one, supporting sandwich errors. City and store spillovers can still weaken independence. Neither good overlap nor robust errors remove hidden confounding.

## Separate randomized comparison

| Fee waiver minus control | Control | Free | Difference | 95% CI | p | Holm p |
| --- | --- | --- | --- | --- | --- | --- |
| Day orders per assignment | 3.4213 | 3.4539 | 0.0326 | [-0.0260, 0.0912] | 0.275 | 0.826 |
| Day VC per assignment (₹) | 331.5372 | 336.5496 | 5.0124 | [-1.0687, 11.0934] | 0.106 | 0.106 |
| All-hours VC per assignment (₹) | 371.8357 | 364.3706 | −7.4650 | [-13.7721, -1.1580] | 0.0204 | 0.0407 |

The fee-waiver intention-to-treat comparison retains every assignment. Day order and variable contribution tests reconcile to Phase 5. Daytime effects are inconclusive, and the estimated all-hours contribution declines. Both arms received night access. This design cannot estimate the effect of launching nights versus keeping stores closed.

## Decision

Avoid budgeting for incremental daytime cross-selling. Test a day offer on a randomized holdout among already identified night buyers. Track daytime repeat, all-hours margin, displacement across hours and post-offer retention. The data support neither a reliable engagement premium nor a claim that cannibalization is absent.

[Cohorts](customer_cohorts.csv) · [Model estimates](customer_adjusted.csv) · [Balance](customer_balance.csv) · [Diagnostics](customer_diagnostics.csv) · [Randomized estimates](customer_spillover.csv) · [Preparation SQL](../sql/customer_behaviour.sql)

Rebuild with `python src/customer_behaviour.py` followed by `python src/growth_report.py` after all Phase 7 inputs exist.
