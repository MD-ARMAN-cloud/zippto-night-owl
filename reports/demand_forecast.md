# Night delivery outlook · 23 November to 20 December 2026

**Plan for 13,599 night deliveries** across 448 scheduled store-nights if the current fee experiment continues. The model gives an 80% range of 12,929–14,272 orders and a 95% range of 12,559–14,635. At 30.36 orders per store-night, projected contribution is −₹3,59,524.66 (−₹26.44 per delivery). Current economics require 46.62 orders per scheduled night.

Keep paid delivery as the comparison and test the shift schedule before expanding. Even a universal paid policy leaves a network shortfall under the central assumptions. Run a short operational pilot in the two lowest-density cities, protect delivery times and confirm avoidable costs before cutting hours.

[Network night orders through 20 December · interactive](figures/growth/demand.html)

## Demand history

The source is the complete enabled-store calendar joined upstream to cleaned delivered placements between 00:00 and 04:00 IST, end exclusive. It spans 28 September to 22 November, 56 consecutive days across four cities. No pre-launch zeros enter the series. Forecasts concern delivered volume and cannot identify unserved demand.

| Area | Daily mean | Daily SD | CV % | Min | Max | First 4 weeks | Last 4 weeks | Change % |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| Bengaluru | 179.8 | 16.6 | 9.2 | 144 | 230 | 5,226 | 4,844 | −7.31 |
| Gurugram | 93.6 | 7.4 | 7.9 | 77 | 105 | 2,672 | 2,567 | −3.93 |
| Hyderabad | 90.4 | 11.5 | 12.7 | 73 | 122 | 2,610 | 2,451 | −6.09 |
| Mumbai | 160.2 | 14.8 | 9.2 | 123 | 191 | 4,555 | 4,418 | −3.01 |
| Network | 524.0 | 30.6 | 5.8 | 447 | 635 | 15,063 | 14,280 | −5.20 |

| Launch week | Bengaluru | Gurugram | Hyderabad | Mumbai | Network |
| --- | --- | --- | --- | --- | --- |
| 1 | 1,387 | 642 | 697 | 1,220 | 3,946 |
| 2 | 1,302 | 687 | 649 | 1,128 | 3,766 |
| 3 | 1,316 | 686 | 656 | 1,133 | 3,791 |
| 4 | 1,221 | 657 | 608 | 1,074 | 3,560 |
| 5 | 1,230 | 632 | 614 | 1,062 | 3,538 |
| 6 | 1,217 | 654 | 629 | 1,137 | 3,637 |
| 7 | 1,174 | 662 | 623 | 1,108 | 3,567 |
| 8 | 1,223 | 619 | 585 | 1,111 | 3,538 |

| Mean by IST day | Bengaluru | Gurugram | Hyderabad | Mumbai | Network |
| --- | --- | --- | --- | --- | --- |
| Monday | 177.0 | 90.0 | 91.8 | 158.0 | 516.8 |
| Tuesday | 181.5 | 93.4 | 84.2 | 170.9 | 530.0 |
| Wednesday | 183.9 | 94.4 | 102.5 | 157.8 | 538.5 |
| Thursday | 169.8 | 93.8 | 90.4 | 155.6 | 509.5 |
| Friday | 179.8 | 96.6 | 86.9 | 163.0 | 526.2 |
| Saturday | 183.2 | 93.9 | 86.0 | 157.6 | 520.8 |
| Sunday | 183.6 | 92.9 | 90.9 | 158.8 | 526.1 |

The network peaked on Wednesday on average and was quietest on Thursday. There are only eight examples of each weekday. The first week had 3,946 deliveries and the last had 3,538. The fall is concentrated early. The late plateau makes an extrapolated downtrend uncertain. As a stability check, fitting the same model without the first fortnight gives 13,930 deliveries. This diagnostic does not select or replace the model.

Flag any day more than three robust scales from its own weekday median. The scale is the larger of 1.4826 times the median absolute deviation and the square root of the weekday median. Keep every flag. These are review signals, without verified data errors or a confirmed structural break.

| Date | Area | Orders | Robust score |
| --- | --- | --- | --- |
| 2026-09-30 | Bengaluru | 230 | 4.11 |
| 2026-10-10 | Hyderabad | 120 | 3.16 |
| 2026-09-30 | Network | 635 | 3.85 |

## Model choice and chronological test

The first 28 days end on 25 October. Only these dates enter selection. Expanding fits begin with 14 days. Seven-day validation advances one day at a time with training lengths 14–21. A 14-day validation has only one origin. Windows overlap. No 28-day validation fits inside development. The final 28 days, 26 October–22 November, are a single holdout scored from the day-28 origin without refitting. Later weekly monitoring origins use newly observed history to evaluate 7- and 14-day operations. They overlap this holdout and have no vote in model choice.

Each method fits city histories independently and sums points to the network. Seasonal naïve repeats the last seven days. Weekday mean averages up to three recent examples per weekday. Seasonal smoothing updates separate weekday levels with weight 0.35 on the latest count. Ridge Poisson uses a log link with an unpenalized intercept, seven weekday effects and a linear trend in centered weeks. Fixed L2 penalties correspond to log-scale standard deviations of 0.20 for each weekday and 0.015 per week for trend. No holiday or marketing calendar was supplied.

The development score averages mean fold WAPE plus 0.10 times its population standard deviation, giving equal weight to the two horizons and to network and pooled city errors. A single fold has no measurable variability and adds no penalty. Within 2% of the minimum, favour simplicity in the method order above. These are retrospective modeling choices. The holdout never enters the selection function.

| Model | Development score | Holdout network WAPE % | Pooled city WAPE % |
| --- | --- | --- | --- |
| Seasonal naive | 7.573 | 4.090 | 9.454 |
| Weekday mean | 7.168 | 4.524 | 8.352 |
| Seasonal smoothing | 7.908 | 5.290 | 8.430 |
| Ridge Poisson | 6.232 | 3.778 | 7.895 |

**Ridge Poisson** was selected before the 28-day evaluation. It reduced network holdout WAPE by 7.62% relative to seasonal naïve. The signed daily bias was -6.03 orders. The advantage is modest. Seasonal naïve edged it at seven-day monitoring, and the weekday mean did better at 14 days. Retain these challengers when refreshing the forecast. Local winners also vary. Reusing one specification across cities avoids fitting separate decisions to a single test window.

[One 28-day holdout · interactive](figures/growth/backtest.html)

| Network test | Days | Method | Folds | MAE | RMSE | WAPE % | Bias/day | Gain vs naïve % |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| development | 7 | Ridge Poisson | 8 | 23.73 | 28.92 | 4.516 | 16.94 | 21.29 |
| development | 7 | Seasonal naive | 8 | 30.14 | 34.68 | 5.738 | 15.64 | 0.00 |
| development | 7 | Seasonal smoothing | 8 | 31.44 | 37.26 | 5.984 | 26.57 | −4.30 |
| development | 7 | Weekday mean | 8 | 28.75 | 34.08 | 5.472 | 23.69 | 4.63 |
| development | 14 | Ridge Poisson | 1 | 27.81 | 34.33 | 5.296 | 19.54 | 9.67 |
| development | 14 | Seasonal naive | 1 | 30.79 | 40.86 | 5.863 | 12.93 | 0.00 |
| development | 14 | Seasonal smoothing | 1 | 36.16 | 43.51 | 6.886 | 29.64 | −17.45 |
| development | 14 | Weekday mean | 1 | 32.64 | 39.43 | 6.217 | 25.79 | −6.03 |
| holdout | 28 | Ridge Poisson | 1 | 19.27 | 22.17 | 3.778 | −6.03 | 7.62 |
| holdout | 28 | Seasonal naive | 1 | 20.86 | 25.86 | 4.090 | −1.43 | 0.00 |
| holdout | 28 | Seasonal smoothing | 1 | 26.98 | 33.53 | 5.290 | 25.57 | −29.36 |
| holdout | 28 | Weekday mean | 1 | 23.07 | 27.78 | 4.524 | 19.38 | −10.62 |
| monitoring | 7 | Ridge Poisson | 4 | 18.67 | 22.15 | 3.660 | −5.42 | −0.13 |
| monitoring | 7 | Seasonal naive | 4 | 18.64 | 24.96 | 3.655 | 0.79 | 0.00 |
| monitoring | 7 | Seasonal smoothing | 4 | 21.14 | 27.10 | 4.145 | 15.52 | −13.39 |
| monitoring | 7 | Weekday mean | 4 | 20.18 | 24.43 | 3.957 | 7.65 | −8.24 |
| monitoring | 14 | Ridge Poisson | 3 | 19.19 | 22.11 | 3.752 | −9.03 | 8.81 |
| monitoring | 14 | Seasonal naive | 3 | 21.05 | 27.16 | 4.115 | −0.33 | 0.00 |
| monitoring | 14 | Seasonal smoothing | 3 | 20.99 | 26.88 | 4.103 | 16.38 | 0.28 |
| monitoring | 14 | Weekday mean | 3 | 18.86 | 22.42 | 3.686 | 8.17 | 10.41 |

Errors are forecast minus actual. MAE and RMSE use absolute and squared daily errors. Bias is mean signed error. WAPE divides summed absolute error by summed observations. Pooled city WAPE takes absolute errors before summing across cities. Relative gain is 100 × (1 − model WAPE / seasonal naïve WAPE). Monitor weekly with a fresh origin.

## Conditional prediction ranges

Refit on all 56 days. For each forecast origin, subtract each weekday mean within its training history. Each complete residual week is a joint vector of seven dates and four cities. Gaussian multiplier draws use 75% of the sample vector covariance plus 25% diagonal Poisson variance at the weekday means. The fixed shrinkage stabilizes a rank-deficient covariance from very few weeks. Generate independent weekly innovations and one perturbed training history per path. A finite-difference Jacobian carries estimation uncertainty into all leads together. This preserves same-week temporal dependence, cross-city shocks and shared parameter uncertainty. It assumes independent innovations across weeks and a locally linear response to estimation error.

Use 10,000 paths seeded by 20261123 and training length. Round and floor simulated city counts at zero. Point expectations remain fractional. Sum within each path before taking central percentiles for city, network, week and entire horizon. Limits therefore need not add. Demand ranges exclude policy uncertainty, shocks to costs, structural change, holiday effects and model selection. The bands are approximate and can be conservative.

| 28-day holdout | Unit | Observations | 80% covered | 95% covered |
| --- | --- | --- | --- | --- |
| Bengaluru | daily | 28 | 27 | 28 |
| Bengaluru | total | 1 | 1 | 1 |
| Bengaluru | weekly | 4 | 4 | 4 |
| Gurugram | daily | 28 | 19 | 24 |
| Gurugram | total | 1 | 0 | 1 |
| Gurugram | weekly | 4 | 2 | 4 |
| Hyderabad | daily | 28 | 28 | 28 |
| Hyderabad | total | 1 | 1 | 1 |
| Hyderabad | weekly | 4 | 4 | 4 |
| Mumbai | daily | 28 | 19 | 25 |
| Mumbai | total | 1 | 1 | 1 |
| Mumbai | weekly | 4 | 4 | 4 |
| Network | daily | 28 | 28 | 28 |
| Network | total | 1 | 1 | 1 |
| Network | weekly | 4 | 4 | 4 |

All network days were inside both bands. This suggests possible overcoverage. With one 28-day test, correlated daily errors and only four training weeks at that origin, the nominal confidence levels cannot be verified. The weekly and total coverage samples are especially small.

| Week starting | Network orders | 80% range | 95% range |
| --- | --- | --- | --- |
| 2026-11-23 | 3,463.9 | 3,256–3,674 | 3,148–3,789 |
| 2026-11-30 | 3,420.8 | 3,202–3,642 | 3,086–3,750 |
| 2026-12-07 | 3,378.3 | 3,146–3,610 | 3,024–3,737 |
| 2026-12-14 | 3,336.3 | 3,089–3,584 | 2,962–3,705 |

| Area | Four-week orders | 80% range | 95% range |
| --- | --- | --- | --- |
| Bengaluru | 4,513.7 | 4,193–4,832 | 4,023–4,999 |
| Gurugram | 2,521.3 | 2,398–2,645 | 2,329–2,711 |
| Hyderabad | 2,298.3 | 2,143–2,453 | 2,056–2,536 |
| Mumbai | 4,266.0 | 4,033–4,502 | 3,910–4,621 |
| Network | 13,599.3 | 12,929–14,272 | 12,559–14,635 |

## Fee assumptions and novelty

The baseline assumes the existing randomized mix continues. Phase 5 lift fell from 31.90% in weeks 1–2 to 3.67% in weeks 7–8 (95% CI -2.24% to 9.92%). Use this late estimate as a conditional response, common across cities. It is uncertain and may disappear. The underlying trend already reflects historical promotional change. Do not apply another decay multiplier.

Let p be each city’s assigned free share, r the late lift as a fraction, q the proposed free share and M the modeled mixed volume. Paid-equivalent demand is M / (1 + pr). Scenario volume is M × (1 + qr) / (1 + pr). The fee per modeled order is the control tariff × (1 − q) / (1 + qr). This uses the order-weighted fee mix and removes the mixed treatment effect exactly once. Carry the same factors through all demand paths. Universal rollout could change congestion, selection and basket mix. Scenario ranges condition on a fixed response.

| Network policy | Orders | Fee/order ₹ | Variable CM ₹ | Fixed ₹ | Total CM ₹ | CM/order ₹ | 95% conditional CM ₹ |
| --- | --- | --- | --- | --- | --- | --- | --- |
| Existing mix | 13,599 | 12.22 | 6,70,875 | 10,30,400 | −3,59,525 | −26.44 | −4,10,971 to −3,08,198 |
| All paid | 13,353 | 25.00 | 8,29,445 | 10,30,400 | −2,00,955 | −15.05 | −2,64,538 to −1,37,536 |
| All free | 13,843 | 0.00 | 5,13,773 | 10,30,400 | −5,16,627 | −37.32 | −5,56,107 to −4,77,309 |

## Unit economics and schedule

Hold the current 16 enabled stores open on all 28 nights. Each shift costs ₹2,300.00 even at zero orders. The paid fee is ₹25.00. Within each city carry forward the entire post-launch average goods revenue net of discounts, rider mix and packaging from Phase 3. Replace the fee component only. No extra refund debit or daytime benefit is included. Each city’s break-even volume is its scheduled cost divided by projected unit VC. The network threshold holds the forecast city mix constant. Since fixed expenses are fully charged, it is not a measure of avoidable cost.

[Night orders needed to cover scheduled costs · interactive](figures/growth/density.html)

| Policy | Area | Orders | Orders/shift | Required/shift | Gap/shift | Growth % | CM ₹ | CM/order ₹ | Break-even |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| Existing mix | Bengaluru | 4,514 | 40.30 | 46.18 | 5.88 | 14.59 | −32,798 | −7.27 | No |
| Existing mix | Gurugram | 2,521 | 22.51 | 47.23 | 24.72 | 109.82 | −1,34,828 | −53.48 | No |
| Existing mix | Hyderabad | 2,298 | 20.52 | 45.95 | 25.43 | 123.94 | −1,42,567 | −62.03 | No |
| Existing mix | Mumbai | 4,266 | 38.09 | 47.11 | 9.02 | 23.69 | −49,331 | −11.56 | No |
| Existing mix | Network | 13,599 | 30.36 | 46.62 | 16.27 | 53.59 | −3,59,525 | −26.44 | No |
| All paid | Bengaluru | 4,432 | 39.57 | 36.71 | 0.00 | 0.00 | 20,036 | 4.52 | Yes |
| All paid | Gurugram | 2,476 | 22.11 | 37.52 | 15.41 | 69.69 | −1,05,790 | −42.72 | No |
| All paid | Hyderabad | 2,257 | 20.15 | 36.64 | 16.49 | 81.83 | −1,15,932 | −51.37 | No |
| All paid | Mumbai | 4,188 | 37.40 | 37.29 | 0.00 | 0.00 | 730 | 0.17 | Yes |
| All paid | Network | 13,353 | 29.81 | 37.03 | 7.22 | 24.23 | −2,00,955 | −15.05 | No |
| All free | Bengaluru | 4,594 | 41.02 | 61.09 | 20.07 | 48.94 | −84,642 | −18.42 | No |
| All free | Gurugram | 2,567 | 22.92 | 63.35 | 40.43 | 176.41 | −1,64,404 | −64.04 | No |
| All free | Hyderabad | 2,340 | 20.89 | 60.89 | 40.01 | 191.51 | −1,69,231 | −72.33 | No |
| All free | Mumbai | 4,342 | 38.77 | 62.71 | 23.94 | 61.76 | −98,350 | −22.65 | No |
| All free | Network | 13,843 | 30.90 | 61.97 | 31.07 | 100.56 | −5,16,627 | −37.32 | No |

Bengaluru and Mumbai reach nonnegative point margins in the paid scenario, but their conditional ranges include losses. Gurugram and Hyderabad remain below break-even. Pilot changes to coverage and track service levels in those markets.

### Sensitivity

The grid changes demand and net variable contribution per order independently, leaving every scheduled shift in place. It is a stress test. Separate price-response cases use zero lift and the endpoints of the late experiment interval. These endpoints illustrate assumption risk and do not constitute a policy confidence interval.

| Existing mix · network demand change % | VC/order change ₹ | Contribution ₹ |
| --- | --- | --- |
| -20 | -10 | −6,02,494 |
| -20 | 0 | −4,93,700 |
| -20 | 10 | −3,84,905 |
| 0 | -10 | −4,95,518 |
| 0 | 0 | −3,59,525 |
| 0 | 10 | −2,23,532 |
| 20 | -10 | −3,88,541 |
| 20 | 0 | −2,25,350 |
| 20 | 10 | −62,158 |

| Assumption | Lift % | Policy | Orders | Contribution ₹ |
| --- | --- | --- | --- | --- |
| Late estimate | 3.67 | Existing mix | 13,599 | −3,59,525 |
| Late estimate | 3.67 | All paid | 13,353 | −2,00,955 |
| Late estimate | 3.67 | All free | 13,843 | −5,16,627 |
| No lift | 0.00 | Existing mix | 13,599 | −3,56,466 |
| No lift | 0.00 | All paid | 13,599 | −1,85,684 |
| No lift | 0.00 | All free | 13,599 | −5,25,667 |
| Late lower | −2.24 | Existing mix | 13,599 | −3,54,545 |
| Late lower | −2.24 | All paid | 13,754 | −1,76,090 |
| Late lower | −2.24 | All free | 13,446 | −5,31,346 |
| Late upper | 9.92 | Existing mix | 13,599 | −3,64,498 |
| Late upper | 9.92 | All paid | 12,954 | −2,25,786 |
| Late upper | 9.92 | All free | 14,239 | −5,01,928 |

## Reproduction and exports

Use the project Python environment and the validated Phase 2–5 outputs. Run the following in order.

```bash
python src/customer_behaviour.py
python src/demand_forecast.py
python src/forecast_economics.py
python src/growth_report.py
python -m pytest -q
```

[history](forecast_history.csv) · [daily](forecast_daily.csv) · [weekly](forecast_weekly.csv) · [by city](forecast_by_city.csv) · [folds](forecast_folds.csv) · [model comparison](forecast_model_comparison.csv) · [coverage](forecast_coverage.csv) · [inputs](forecast_inputs.csv) · [scenarios](forecast_scenarios.csv) · [economics](forecast_economics.csv) · [sensitivity](forecast_sensitivity.csv)
