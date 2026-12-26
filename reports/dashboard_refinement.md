# Phase 6.1 · Executive dashboard review

**Decision.** Pause expansion while night volume falls short of scheduled store costs. End the blanket waiver. The network earned ₹14.29 lakh after variable costs and incurred ₹20.61 lakh in scheduled costs, leaving a ₹6.32 lakh loss. The fee experiment estimates a 14.85% order lift and a ₹12.48 reduction in night variable contribution per assigned user. Both arms had night access, so it cannot establish the causal effect of launching night service.

## Changes and screenshots

| View | Refinement | Desktop | Mobile |
|---|---|---|---|
| Executive overview | The full-network recommendation and four decision measures precede the selection summary and existing KPI cards. All numbers use the current ledger and experiment extracts. | [View](figures/dashboard/desktop/overview.png) | [View](figures/dashboard/mobile/overview.png) |
| Night vs day | Numeric comparison labels and stronger contrast. The 24-hour detail retains hover values to avoid crowding. | [View](figures/dashboard/desktop/night_day.png) | [View](figures/dashboard/mobile/night_day.png) |
| Profitability | Labelled cost waterfall, night-first scenario, visible scope, five levers, independent reset and observed demand gap. | [View](figures/dashboard/desktop/profitability.png) | [View](figures/dashboard/mobile/profitability.png) |
| City & store explorer | The night matrix includes volume, unit margin, total margin, demand gap and proposed action. On mobile, rows stack into cards. The table is downloadable. | [View](figures/dashboard/desktop/explorer.png) | [View](figures/dashboard/mobile/explorer.png) |
| Experiment lab | The verdict distinguishes the waiver from launching the service. Repeat panels show both denominators, 95% confidence intervals and adjusted p-values. Economic effects have direct labels. | [View](figures/dashboard/desktop/experiment.png) | [View](figures/dashboard/mobile/experiment.png) |
| Data quality | The header covers 3 August through 22 November 2026. The cleaning waterfall shows each signed count. All 12 answers and their SQL are retained. | [View](figures/dashboard/desktop/quality.png) | [View](figures/dashboard/mobile/quality.png) |

## Business checks

- The selected post-launch baseline is 1,73,726 orders with ₹77.13 CM per order. Night contributes −₹21.52 per order and day contributes ₹97.17.
- At observed unit economics, nightly orders per scheduled store must rise from 32.75 to 47.22. The unrounded difference is 14.47 when displayed to two decimals, or 44.18% growth. This is a volume threshold. The five-lever scenario can also vary the unit economics.
- Gurugram has the largest total night loss, ₹2,65,379.95. Hyderabad loses the most per night order, ₹52.14. The proposed actions are operational tests. Contracted costs may remain after a shift closes.
- Repeat rates among all assigned users were 17.63% in control and 18.97% with free delivery. Restricting the denominator to night buyers gives 83.26% and 88.11%. The latter comparison is descriptive because the offer can change who buys.

## Verification

**124 tests passed in 103.75 seconds.** The 117 prior tests and seven new tests cover the six filters, combined and empty selections, resets, single-period stores, network independence, break-even targets by city, loss rankings, experiment populations, SQL preservation and chart labels.

The original Phase 6 package and current code produced identical serialized KPI totals across 72 selections. These included the default, both trading windows, every individual city, store, week, assignment arm and hour, plus three intersecting selections. The comparison used 15-digit JSON precision. All 81 fingerprinted input files remained byte-identical, covering source data, processed tables, dashboard data, SQL, upstream Python modules and analytical outputs.

Playwright Chromium exercised all six views at 1440 × 980 and 390 × 844. The captures extend vertically to include all content. Checks found no page overflow, clipped headings, chart label collisions or uncaught browser errors at either width. The walkthrough exercised navigation, the answer download, hour-band filtering and both resets. Local server health took 2.95 seconds. The first chart appeared after 4.13 seconds on desktop and 4.45 seconds on mobile during the final walkthrough. These observations describe this local environment only.

During verification the scope label reused a slider variable. Separating the names restored the correct break-even message and CSV scope. The underlying calculation was unaffected. Chart values use a dedicated margin for signed amounts. Dense stacked segments hide in-bar labels when space is insufficient. Hover information and exact exports remain available.

## Package and limitations

The [refined ZIP](../build/zippto-dashboard.zip) is 2,184,779 bytes. All six pages rendered from an isolated extraction with verified bundle hashes and no analyst database. The [previous ZIP](../build/phase6/zippto-dashboard.zip) and [earlier screenshots](figures/dashboard/phase6/) remain available. No external deployment was performed. Cloud installation, hosted load performance, other browser engines and physical phones remain unverified. Wide data grids scroll within their own containers. Partial hours or assignment groups cannot identify a complete store-night and therefore have no demand gap.

See the [metric definitions](dashboard_methodology.md), [dashboard instructions](../dashboard/README.md), [new regression tests](../tests/test_dashboard_refinement.py) and [browser checks](../tests/browser_dashboard.py).
