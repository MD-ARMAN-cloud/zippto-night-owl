# Ask Owl · methodology and verification

**Version note.** This report records the original Phase 8 release. For current interpretation, optional AI payloads, limits and test results see the [Phase 8.1 corrections](ask_owl_failure_analysis.md) and [challenge evaluation](ask_owl_challenge_evaluation.md). The original 200-case report remains unchanged.

Ask Owl answers questions about the Zippto release using the dashboard’s validated aggregates. It works offline and starts in deterministic mode. The optional model can propose a business metric. Local tools select the evidence, calculate the answer and compose the wording. The mode label on each answer shows which path ran.

[Evaluation](ask_owl_evaluation.md) · [Question-level results](ask_owl_evaluation.csv) · [Examples](ask_owl_examples.md) · [Desktop](figures/dashboard/desktop/ask_owl.png) · [Mobile](figures/dashboard/mobile/ask_owl.png)

## From a question to evidence

1. **Screen the input.** The engine accepts one line up to 360 characters. Unicode normalization precedes checks for restricted information, code, credential requests and instruction overrides. The session transcript replaces blocked input with a generic label.
2. **Identify the request.** The parser recognizes the published questions and Q1–Q12, aliases, business phrases, store codes, IST hours, launch weeks, assignment arms and periods. A frozen plan records one analytical operation, metric, comparison, scope, ranking direction, scenario and adjustment values. Invalid combinations return a clarification or limitation.
3. **Resolve follow-ups.** Phrases such as “What about Mumbai?” refine the last successful plan. A new city replaces an earlier store filter. A new period clears incompatible hours. A follow-up percentage can change a single simulation lever while keeping its direction. An unrelated full question or a suggestion starts fresh. Check the displayed context before acting on an answer.
4. **Dispatch approved operations.** The registry maps known intents to local functions. The runtime verifies the bundled projections, initializes its in-memory analytical tables and uses existing aggregate queries with bound filters. All assistant operations read these projections. There is no query or code interpreter for model or user text. The original SQL displayed for official answers is a published artifact.
5. **Bind evidence.** Templates reference columns and row positions in the selected result table. Missing denominators produce an explanation. Presentation rounding happens after calculation. The engine renders the answer again from the table and checks the exact string, source and method. This protects numerical binding. The plan itself can still misinterpret a question.
6. **Present results.** The latest answer appears first, with earlier turns in an expander. Answers include scope, dates, result type, business context, method, an aggregate table and CSV download. Comparisons and financial bridges use responsive Plotly charts. Rates keep the underlying totals where available.

## Definitions and limits

| Question family | Source and interpretation |
|---|---|
| Official questions | Phase 4 answer table, exact result rows, assumptions and reviewed SQL. Fixed scope. Ask a new filtered question for a custom cut. |
| Operations | Delivered placements after launch, 28 September–22 November 2026 IST. Night is midnight to before 04:00. Day covers the remaining hours. Cash figures are INR. AOV uses original GMV. Net GMV subtracts linked refunds. Refund rate divides refunded value by original GMV. The on-time test includes equality. |
| Buyers | Anonymous purchase frequencies count distinct buyers and customers with two or more deliveries in the specified slice. Descriptive repeat conditions on buyers. Experimental repeat uses all assigned users unless the question explicitly requests conditional repeat. |
| Economics | Phase 3 variable contribution equals goods margin on discounted GMV plus fees less rider and packaging costs. Contribution subtracts scheduled night costs. The full schedule includes idle shifts. Assignment or hour slices retain order-level allocations only. Refunds remain separate from official CM. |
| Ranking | Group totals and ratios are calculated before ranking. The city priority suggestion ranks total night contribution ascending. Loss per order ranks a separate metric. Confirm avoidable expenses before changing a store schedule. |
| Mechanical scenarios | The existing simulator uses night by default, or a specified observed slice. Rider and store savings reduce their cost bases. Demand multiplies the revised variable contribution. AOV changes the gross basket at the existing goods margin rate. A fee change is an incremental rupee amount per order. The input limit is 100 percentage points or ₹100 per lever, with strictly positive remaining demand. No price elasticity is inferred. |
| Break-even | Divide scheduled costs by variable contribution per delivery at constant mix. Subtract actual orders and round the additional total up once. Per-shift and percentage gaps use unrounded values. Full night schedules are required. |
| Randomized evidence | Phase 5 compares fee waiver and control under common access to night delivery. Differences are free minus control. Lift uses the control mean. Intervals are pointwise 95% intervals. Holm corrections follow the original families. Published city and week effects are available only for the contrasts studied. Buyer-only comparisons can reflect selection. |
| Customer behaviour | Phase 7 cohorts retain all assigned customers. The adjusted daytime order contrast uses HC3 errors and baseline controls. Early adoption is frozen at week four. Neither comparison proves incremental cross-selling. |
| Forecast and fee policy | “Next month” means 23 November–20 December 2026. The default continues the fee mix. Universal pricing removes the existing mix once and applies the uncertain weeks 7–8 response. Demand paths hold capacity, cost and mix assumptions fixed. Compare only the existing mix in the historical holdout. One four-week test cannot establish calibration. |
| Cleaning | Full-release audit totals and cleaning waterfall. The assistant has no access to raw example rows. Surplus copies, exact duplicates and duplicated IDs are separate counts. UTC timestamps precede filtering. |

## Optional AI and privacy

Set both `OPENAI_API_KEY` and `OWL_OPENAI_MODEL` in the server environment or top-level Streamlit secrets. Restart the server and enable the Ask Owl toggle only when authorized. Use an account-approved model with [structured output support](https://developers.openai.com/api/docs/guides/structured-outputs). The [official Python SDK](https://github.com/openai/openai-python) is pinned in the release. No model is selected by default.

- Eligible descriptive questions can use the SDK’s Responses parser with a strict metric enumeration. Local routing corroborates suggestions against recognized terms and rejects conflicts. The model has no tools, SQL, financial operands, response prose or chart access.
- The outbound input is at most 32 terms from a fixed business vocabulary. The provider receives no transcript, identifiers, location or store filters, monetary amounts, dataset rows or analytical results. The code requests `store=False`. This setting alone makes no guarantee about provider retention.
- The SDK uses a six-second request timeout, zero retries and a 200-output-token ceiling. Limits are six calls per session and 30 per server process over a rolling minute. Multiple replicas would require a shared quota for an organization-wide cap. Session clearing does not reset these counters.
- The last ten questions and results are held in Streamlit session state. Shared caches hold approved data and calculations only. The assistant writes no chat logs. Do not enter private information. The application does not provide authentication, formal anonymization or protection against every inference from overlapping aggregate queries. Small financial and buyer slices are suppressed. Counts remain available.
- Filters and interpretation are intentionally bounded. Arbitrary calendar ranges, unmodeled costs, multiple unsupported groupings and unrestricted natural-language analysis are outside the contract. A recognized phrase can still be ambiguous. Inspect the displayed scope and table, and use separate questions for independent metrics.

## Reproduction

From the analyst workspace with the pinned project environment and validated Phase 1–7 inputs, run the following commands.

```bash
python -m assistant.evaluation
python -m pytest -q --tb=short
python -c "from dashboard.build_data import package; package()"
python -I tests/verify_ask_owl_zip.py
```

Run `python -m streamlit run streamlit_app.py --server.address 127.0.0.1` for local use. The separate browser environment with Playwright and Chromium runs `python tests/browser_dashboard.py` against port 8501.

The [prompt definitions](../assistant/evaluation_cases.txt) supply independent intent, filter and scenario labels. The evaluator adds the twelve original questions. It uses the Phase 4 independent reconstruction, direct Pandas aggregation of order and schedule Parquet files, a separate basket-level repricing calculation, the customer panel and analyst reports. It reconstructs policy volumes from city daily forecasts and late experimental arm rates. Statistical contrasts and intervals are checked against the published Phase 5 and 7 references. They are not refitted during chat. Numerical scoring compares the requested values at full precision with floating-point tolerances. These checks do not independently validate every word of a recommendation.

## Release checks

- All 191 pytest cases passed, including all 138 prior cases and 53 new ones. The new tests include the complete benchmark, independent simulation reconciliation, an altered-answer check, malformed provider choices, timeout handling, quota limits, blocked input and two isolated app sessions.
- Chromium checked all eight pages at 1440 × 980 and 390 × 844. Both viewports passed navigation, Ask Owl follow-up, CSV download, clearing, overflow and chart-label checks. These are browser viewport simulations on Windows.
- The locally extracted ZIP passed 48 file checks, 23 manifest hashes, eight installed dependency pins, eight pages and all twelve official answers with SQL. The test used isolated Python imports and the installed environment. No live cloud installation or external deployment was attempted.
- The Phase 7 archive and screenshots were preserved. Saved hashes matched all nine raw files, 16 processed files, six SQL files, twelve original analyst scripts, 24 dashboard data files and seven original pytest modules. Prior answer CSV bytes matched the packaged copy.
- A credential-pattern scan found no matches in checked workspace text files or ZIP entries. The package excludes secret files, the analyst database, raw inputs, customer panels and evaluation sources. There was no Git metadata in this workspace, so historical commits could not be checked. No live model accuracy, price or latency was measured.
