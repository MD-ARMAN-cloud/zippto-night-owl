# Zippto Night Owl | AI judgment log

## Phase 2 · 25 December 2026

These entries record the assistant's implementation decisions and their checks. No business owner approvals are implied. The figures describe the v1.1 build.

| Suggestion | Evidence and verification | Decision |
|---|---|---|
| Interpret bare app clocks as IST and convert only Z timestamps. | The audit found identical instants across the repeated source pairs after conversion. An independent test uses the explicit 330-minute offset and checks the launch and night boundaries. | Retain both source text and IST time. Use the placement time for order classification. |
| Use the store dimension for the city and preserve the original spelling. | Compared all observed spellings with matched customer and rider cities. Unmatched customer records were tests. | Use store_id as the lookup key. Show the raw mapping and conflicts in the report. |
| Compare typed business fields before choosing a representative. | Compared the exact and variant counts with all 15 literal source fields and verified first-row selection. No actual ID group conflicted. | Keep the first agreeing source record, preserve other copies in the log, and quarantine an entire disputed ID. |
| Keep QA removal after duplicate resolution. | The audit saw 917 flagged rows. Counting distinct flagged IDs gives 900. The status reconciliation accounts for the repeated copies. | Use the source flag. Do not infer tests from small baskets or strip the ID prefix. |
| Preserve refunds above the discounted basket value. | Joined literal refund IDs to their base orders, checked signs and reconciled the linked amounts. No linked total exceeded gross GMV. The 275 above discounted GMV have no documented cap. | Retain the full positive adjustment, keep the original negative GMV and flag the discrepancy. Request policy confirmation before interpreting it. |
| Start the assignment table with the entire roster. | Compared assignment keys and groups to the source. A set difference against raw non-test delivered IDs identified 1,666 assigned users without a delivery. | Preserve these users. The audit's count of users without any raw event uses a different definition. |
| Keep fixed costs independent of deliveries. | Compared the generated calendar with all enabled store IDs crossed with every launch-to-end date. A separate test also exercised a calendar with no deliveries. | Store full cost once per store and night. Assume static store flags pending confirmation. |

## Implementation issues found and corrected

1. **Physical database reproducibility.** The first implementation replaced the database on every run. Two builds of the same release produced identical Parquet files but different DuckDB file hashes. The pipeline now compares table names, column types, counts and full row multisets against newly built Parquet files. It keeps an equivalent database in place. The repeated-build test checks file hashes after a second publication.
2. **Empty-set refund reconciliation.** An isolated test selected a real cross-source pair and its refund and deliberately disabled UTC conversion in the test connection. The pair was quarantined and the refund became an orphan. With no deliveries left, the order-side SQL sum returned null and failed comparison with zero. Both empty sums now resolve to zero. The targeted test passed after the correction. This was a test scenario, not a conflict found in the release.

## Remaining uncertainty

The supplied files do not establish refund caps, promo funding, whether the early morning service gap was scheduled, or historical store-eligibility changes. The pipeline leaves these questions open. It does not estimate margins or experiment effects.

<!-- economics-judgment:begin -->
## Phase 3 · Unit economics

| Decision | Verification and implications |
|---|---|
| Apply the rate to discounted GMV once and report refunds separately. | Read the JSON revenue definition. Recalculated the official totals with Decimal directly from Parquet, then tested two alternative treatments. |
| Attribute occupied costs by store and local date. | Summed allocations for each scheduled night. 0 idle dates at store grain occurred in the release. The ledger retains any such expense without a customer or order. |
| Rank city unit economics and absolute losses separately. | Compared weighted totals across reporting grains and checked overall distinct customers. Gross loss shares exclude profitable entities from the loss denominator. |
| Use a combined operational scenario. | Selected +20% demand, −10% rider and −10% fixed costs from the requested ranges. This is a sensitivity case with no assumed probability. |
| Keep price and experiment comparisons descriptive. | Fee replacement uses the sole observed night control fee. No experiment effect or customer response is inferred. |

**Correction during implementation.** In the first draft, DuckDB chose DECIMAL(38,2) for mixed-scale values in the presentation waterfall. This truncated the precision of its subtotals relative to order-level calculations. I inspected the inferred types, explicitly aligned those values to DECIMAL(38,12), and compared unrounded waterfall and decomposition results with the totals. The underlying order amounts were unchanged.
<!-- economics-judgment:end -->

<!-- business-questions:begin -->
## Phase 4 · Official answer checks

- Reassembled the original clocks from the delivery, refund and exclusion tables. Compared every raw record number, ID and timestamp with orders.csv. Counted surplus copies separately from distinct repeated IDs and full-field copies.
- Used the official contribution ledger, including cost-only entries. Recomputed margins independently with Decimal from the original rates and scheduled costs. Ranked cities on contribution per night delivery.
- Pre-aggregated eligible orders before joining the complete assignment roster. Checked both user denominators, zero-order counts and relative lift using exact fractions.
- No upstream calculation needed correction. The [validation report](answer_validation.md) records the comparisons. The lift is descriptive only.
<!-- business-questions:end -->

<!-- phase5:begin -->
## Phase 5 · Retrospective randomized experiment

- The initial DuckDB probe returned customer count fields as floats in Pandas because countif produced wide integers. I cast those counts to BIGINT in SQL before exporting. The panel totals are checked against individual outcomes and Q12.
- The Night fee comparison produced an underflowing Welch tail in double precision. Treating the smallest representable float as an exact p-value would overstate precision. The export flags a conservative upper bound instead, and the report marks it with a less-than sign.
<!-- phase5:end -->

<!-- phase7:begin -->
## Phase 7 · Customer behaviour and forecasting

- Defined buyer groups on the complete assignment spine. Retained customers with no activity and compared early adopters with everyone who had not adopted by the cutoff, including later adopters. Recomputed Phase 5 daytime contrasts independently. An imprecise association cannot establish an incremental engagement benefit.
- Reserved the last four weeks for a genuine horizon test. Model choice uses the first 28 dates only. Short validation windows overlap, and there is only one eligible 14-day development origin. Recorded the stronger short-horizon challengers and potential overcoverage instead of claiming general superiority.
- Used the late-period randomized effect to remove the existing fee mixture once before modeling alternative policies. A zero-lift case and the late confidence endpoints expose response uncertainty. No schedule savings or daytime cross-sell revenue were assumed.
- The first phone walkthrough detected a date tick touching the zero label. Explicit forecast-relative ticks corrected it. A navigation test also switched pages before committing the test filter state. Rerunning after a filter selection verified persistence. Desktop and mobile checks then passed, including the new page and download.
<!-- phase7:end -->

## Phase 8 · Ask Owl

- The initial parser treated plural refund rates as rupee amounts, read 02:00 IST as two selected hours and interpreted grouping by experiment arm as an experimental effect. Updated percentage aliases, clock parsing and grouping precedence. Verified against the order ledger and assigned-user comparisons.
- A starter card asking for contribution per order failed because the parser recognized only the longer margin phrase. Added the alias and tested every category. A separate test showed “worst city by night CM per order” returning the entire network. Added city-ranking aliases and rechecked the distinction between Gurugram’s total loss and Hyderabad’s loss per order.
- Additional prompts revealed that a question about idle store-nights could return delivery count and that launch causality could be mistaken for fee randomization. Routed idle shifts to the schedule reconciliation and declined causal claims about night access. Verified both with regression cases.
- Constrained AI to structured metric recognition on an allowlist of business words. No live API credentials were configured. A stubbed timeout, malformed selections and separate Streamlit sessions were exercised locally. These checks do not measure live model accuracy or latency.
- The benchmark grew from 179 to 200 cases after these checks. It informed fixes and is a regression suite. In the browser, checked all eight pages at desktop and mobile widths, refined a night contribution question to Mumbai, downloaded the evidence and cleared the conversation.

## Phase 8.1 · Independent Ask Owl failures

**Question.** “Compare Hyderabad and Bengaluru night profitability during the third week.”

**Original output.** “Contribution margin · Bengaluru −₹17,815.72 and Hyderabad −₹2,63,896.17.” The archived package produced the same answer as the independent review. The recorded scope had no week filter. Asking for “week 3” selected the intended week.

**Verification.** For 12–18 October 2026 IST, the scheduled store-night ledger shows Bengaluru at +₹846.76 and Hyderabad at −₹33,093.98. The incorrect scope reversed the sign for Bengaluru and overstated the weekly loss in Hyderabad. An operator could wrongly target a contribution-positive city for cuts.

**Root cause and accountability.** The deterministic parser looked for a week prefix followed by a number. It lost an ordinal placed before “week” and treated the missing match as unrestricted time. The earlier AI-assisted development and evaluation process failed to test equivalent word orders or to check for unconsumed time constraints. The archived reply came from local code. No live language model generated those amounts.

**Correction and regression.** Extract calendar, week and clock boundaries before general normalization. Compare explicit requirements with the proposed scope before dispatch. Reject unresolved ranges. The test in `tests/test_ask_owl_constraints.py` checks every ordinal against the corresponding numeric week, verifies the two city margins against scheduled shifts, and checks the original sign reversal. The other independent failures are preserved in [original replies](ask_owl_original_failures.json).

**Evaluation lessons.** The initial development scorer used bare week numbers for reference keys while displayed keys used W1-style labels. Aligning those keys removed false failures. A real follow-up bug had combined two previously compared cities when only the week changed. The corrected plan retains the city comparison. On the first frozen holdout, five valid “came in between” questions triggered the location guard and two unavailable VIP-segment requests returned unrestricted segment counts. Those seven misses remain recorded in the [first-run artifact](ask_owl_first_holdout.json). I separated time introducers from places and added customer-attribute guards. Subsequent replay is a regression check. It cannot establish accuracy on new language.

**Limits.** The current grammar covers defined weeks, calendar dates, city complements and whole hours. Ambiguous clocks, partial-week buyer repeat, arbitrary segments and combinations of several breakdowns require clarification or remain unsupported. New phrasing can still be misinterpreted. A typed optional plan check was exercised with local stubs only. No live provider performance was measured.
