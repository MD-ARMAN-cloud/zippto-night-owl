# Zippto Night Owl · Dashboard validation

**Phase 6 / M5** · 25 December 2026 · Python 3.11.4, Streamlit 1.69.0, DuckDB 2.0.1, Plotly 7.3.0 on Windows.

All 117 project tests passed in 103.31 seconds, including 24 dashboard tests. The full suite covers the earlier cleaning, unit economics, official answers and experiment. The local package dependency check returned no conflicts. Validation is internal. No external judging key or hosted Cloud environment was used.

## Default KPI reconciliation

For 28 September through 22 November 2026, filters start at all post-launch deliveries. Figures below are rounded for presentation. Tests compare the actual values before display rounding. The independent reference reads the original economics fact in a read-only connection and recomputes buyer frequencies from customer IDs. The dashboard works from the identifier-free projections instead.

| Metric | All | Night | Day | Reference |
|---|---:|---:|---:|---|
| Delivered orders | 1,73,726 | 29,343 | 1,44,383 | Q3 and ledger |
| GMV | ₹9,70,03,805.44 | ₹1,39,40,154.26 | ₹8,30,63,651.18 | Q4 totals |
| Net GMV | ₹9,51,21,024.41 | ₹1,35,61,155.98 | ₹8,15,59,868.43 | Q2 city sum and ledger |
| AOV | ₹558.37 | ₹475.08 | ₹575.30 | Q4 and ledger |
| Fully allocated CM | ₹1,33,98,800.3296 | −₹6,31,513.4296 | ₹1,40,30,313.7592 | Q6 |
| CM per order | ₹77.13 | −₹21.52 | ₹97.17 | Q6 and ledger |
| Unique buyers | 37,580 | 8,968 | 36,352 | Distinct matching customers |
| Repeat buyers | 31,717 | 7,687 | 29,155 | Matching buyers with at least two deliveries |
| Repeat rate | 84.40% | 85.72% | 80.20% | Q8 for night and independent grouped counts |
| On-time deliveries | 1,19,702 | 23,566 | 96,136 | Q5 |
| On-time rate | 68.90% | 80.31% | 66.58% | Q5 and ledger |
| Refunded share of GMV | 1.94% | 2.72% | 1.81% | Q9 and ledger |

Customers can appear in both periods. Combined buyer counts are distinct across the selection. Q1 covers 3,16,981 deliveries across all 16 weeks. Q3 gives 16.89% night share. Hyderabad ranks lowest for night CM per order at −₹52.14 in Q7. The source audit reconciles Q10's 3,702 surplus rows and Q11's 1,02,224 raw UTC timestamps. Q12 uses 20,902 control and 21,098 free-delivery assignments throughout. The corresponding order frequencies are 0.650129 and 0.746706, a 14.85% lift.

## What was exercised

| Area | Evidence | Result |
|---|---|---|
| Filters | Each city, Night and Day, selected weeks, individual and multiple hours, either arm, store and intersecting selections against the source ledger | Pass |
| Empty scopes | 04:00 and 05:00, Night with a midday hour and a mismatched city/store pair | Pass |
| Weighting | Direct order sums, customer frequencies, ratio-of-totals AOV and on-time calculations | Pass |
| Shared cost | ₹20,60,800 across 896 scheduled nights. Hour shares and assignment shares each sum to allocated cost. Day carries zero. | Pass |
| Idle nights | No idle shifts in this release. Earlier ledger tests exercise the idle-charge rule. Dashboard queries carry cost-only rows when no arm or hour restriction applies. | Current release reconciled |
| Scenario model | Exact baseline for All, Night and a filtered group. Compared all 20 recorded-fee sensitivity cases, including the combined case, with Phase 3. Both fee replacement cases remain separate in the analyst scenarios. | Pass |
| Break-even | 32.75 actual versus 47.22 theoretical orders per store-night across the network, plus all three refund treatments | Pass |
| Experiment | Q12 denominators unchanged in all time windows. AppTest switches into the lab with a single arm, city and week selected and back with the selections intact. | Pass |
| Interaction | All six pages, empty states, cascading store choice, scenario change, filter reset and scenario reset. Exported city/store results parsed back into a matching table. | Pass |
| Package | The 31-entry archive was opened in an isolated temporary folder. All six pages rendered from the extracted package without an analyst database. Manifest hashes verified. | Pass |

## Browser review

Playwright Chromium visited every page at 1440 × 980 and 390 × 844. The checks measured overflow in the main pane and clipping in cards, notes, headings and plot containers. No horizontal page overflow, uncaught browser exception or detected clipping remained. Wide data grids have their own scrolling region. Full-page captures extend the viewport vertically. Desktop checks also exercised the answer CSV download, hour-band selection and scenario reset.

| Page | Desktop | Mobile |
|---|---|---|
| Executive overview | [Desktop](figures/dashboard/desktop/overview.png) | [Mobile](figures/dashboard/mobile/overview.png) |
| Night vs day | [Desktop](figures/dashboard/desktop/night_day.png) | [Mobile](figures/dashboard/mobile/night_day.png) |
| Profitability | [Desktop](figures/dashboard/desktop/profitability.png) | [Mobile](figures/dashboard/mobile/profitability.png) |
| City & store explorer | [Desktop](figures/dashboard/desktop/explorer.png) | [Mobile](figures/dashboard/mobile/explorer.png) |
| Experiment lab | [Desktop](figures/dashboard/desktop/experiment.png) | [Mobile](figures/dashboard/mobile/experiment.png) |
| Data quality | [Desktop](figures/dashboard/desktop/quality.png) | [Mobile](figures/dashboard/mobile/quality.png) |

The first browser pass identified missing inline icons, awkward mobile wrapping and a screenshot taken before the drill-down rendered. SVG artwork now uses CSS backgrounds. The capture waits for drill-down content and rechecks layout height. Mobile captures use the same app with the native sidebar collapsed.

## Performance and deployment

The local server returned HTTP 200 at its health endpoint 2.94 seconds after launch. In the final six-page walkthrough the first Plotly chart appeared 6.58 seconds after desktop navigation and 5.30 seconds after mobile navigation. A separate warm mobile check took 3.54 seconds. A fresh local metrics process took 0.66 seconds to load the bundle and calculate the default totals. Repeated calls averaged about 12 ms over 20 runs. These are single-machine measurements with no concurrency or Cloud performance guarantee.

The 2,222,392-byte data bundle is independent of the ignored local database and private source files. The compressed runtime package is about 2.18 MB. It includes an allowlist of dashboard files and six direct requirements. See [deployment and environment instructions](../dashboard/README.md) and [metric rules](dashboard_methodology.md). Public deployment, installing dependencies on Linux and hosted load testing remain unverified. Static projections exclude direct identifiers. Rare purchase patterns and granular aggregates should still be reviewed before public sharing.

## Reproduce locally

Run in the project environment from the workspace root.

```bash
python dashboard/build_data.py --package
python -m pytest -q --tb=short
python -m streamlit run streamlit_app.py --server.address 127.0.0.1
```

With the server running, use a separate terminal with Playwright and Chromium installed to run `python tests/browser_dashboard.py`.
