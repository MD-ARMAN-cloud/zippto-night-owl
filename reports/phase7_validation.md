# Phase 7 validation

The full project suite passed with **138 tests** in 58.09 seconds on the local Windows environment. This includes 124 existing tests and 14 Phase 7 cases. Run `python -m pytest -q` from the project root using the project environment.

## Analytical checks

| Check | Evidence |
|---|---|
| Population | Matched every customer ID to the 42,000 assignments. All 1,666 customers with no delivered orders across the release have zero activity. |
| Time and cohort definitions | Recomputed customer outcomes from delivered placements for the two eight-week and two four-week windows. Early membership closes on 25 October. Later adoption cannot change group membership. |
| Estimates | Checked all six day metrics for each cohort and window. Independently solved least squares and HC3 standard errors, checked Welch tests and reconciled daytime order and contribution contrasts with Phase 5. |
| Input history | Matched the complete 56-day city calendar against delivered placements. Reconciled 29,343 night deliveries with the night ledger. |
| Chronology | Verified that every test follows the training end, and that the selection procedure rejects a 56-day input. Recalculated the four methods’ network errors on 26 October through 22 November from day-28 fits. |
| Forecast totals | Verified 28 dates, four weeks and one total per area and policy for 23 November through 20 December. Tested city sums, nonnegative order paths, deterministic simulations and ordered demand and margin limits. |
| Coverage | Checked coverage flags against observed daily deliveries and interval endpoints. Both nominal bands covered 28 of 28 network days. At city level the 80% band covered just 19 of 28 days in each of Gurugram and Mumbai. One held-out month cannot validate calibration. |
| Economics | Independently rebuilt fee-exclusive unit contribution from order fields, cost sheet and hourly rider rates. Checked policy weights, fees, schedule, variable contribution, margin and break-even. A zero-order shift retained its entire fixed cost. |
| Previous work | Compared saved SHA-256 hashes for nine raw files, 14 prior processed files, five SQL files and six prior pytest modules. All matched. Both updated documentation files retain their previous text. The answer CSV with questions 1–12 matches the archived Phase 6.1 and current dashboard copies byte for byte. |

The [automated checks](../tests/test_growth.py) and [model details](demand_forecast.md) describe the data sources, test boundaries and reproducible commands. See [customer behaviour](customer_behaviour.md) for the limits of the observational and randomized comparisons.

## Dashboard and package

- Local Chromium checks passed on all seven pages at 1440 × 980 and 390 × 844. The browser test checked overflow, chart labels, downloads, navigation, an hour-band change and resets. These are viewport checks, with no physical phone or hosted browser testing.
- The app test verified a paused hour and assignment filter, local city, scenario and evaluation controls, and restoration of the prior filters. The refreshed local app also switched through all three policies.
- The [isolated ZIP](../build/zippto-dashboard.zip) passed archive integrity checks for 39 entries. After extraction to a temporary folder, all 23 manifest hashes matched and Streamlit AppTest opened all seven views from the extracted code with no local analyst database. The test used the installed project environment. No hosting or external release took place.
- The 12 earlier screenshots remain in [the Phase 6.1 archive](figures/dashboard/phase61/). See the updated Growth & Forecast [desktop](figures/dashboard/desktop/growth.png) and [mobile](figures/dashboard/mobile/growth.png) captures.

## Figures

[Daytime behaviour](figures/growth/daytime.png) · [Demand forecast](figures/growth/demand.png) · [Model comparison](figures/growth/backtest.png) · [City break-even](figures/growth/density.png)

The analytical reports link to the interactive versions. Keep the shared local Plotly script alongside the HTML files when copying them.
