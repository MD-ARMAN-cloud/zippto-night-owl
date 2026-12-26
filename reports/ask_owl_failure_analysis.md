# Ask Owl 8.1 · Failure analysis

**The original dashboard could silently change a weekly decision into an eight-week decision.** The first correction was to resolve time before routing the question. The second was to check that the proposed calculation still contains each recognized constraint. The published answers, source ledger, experiment estimates and forecasts remain unchanged.

[Challenge report](ask_owl_challenge_evaluation.md) · [Results CSV](ask_owl_challenge_results.csv) · [Original replies](ask_owl_original_failures.json) · [Judgment log](ai_judgment_log.md)

## A profitable week appeared to lose money

> Compare Hyderabad and Bengaluru night profitability during the third week.

The archived Phase 8 package replied “Contribution margin · Bengaluru −₹17,815.72 and Hyderabad −₹2,63,896.17.” Its stored plan showed no weeks. Replacing “third week” with “week 3” kept both cities and selected the correct week. This was a deterministic parser failure. The earlier AI-assisted implementation and its evaluation missed the gap between alternative phrasings. No live model produced the incorrect figures.

Week 3 covers **12–18 October 2026 inclusive, IST**. The following reconciliation reads the Phase 3 store-night ledger independently of the question parser.

| City | Original answer, W1–W8 | W3 orders | W3 variable contribution | Scheduled costs | Correct W3 contribution |
|---|---:|---:|---:|---:|---:|
| Bengaluru | −₹17,815.72 | 1,316 | ₹65,246.7628 | ₹64,400 | **+₹846.76** |
| Hyderabad | −₹2,63,896.17 | 656 | ₹31,306.0198 | ₹64,400 | **−₹33,093.98** |

```sql
SELECT city, SUM(actual_orders) AS orders,
       SUM(variable_contribution) AS variable_contribution,
       SUM(fixed_cost_inr) AS scheduled_cost,
       SUM(variable_contribution) - SUM(fixed_cost_inr) AS cm
FROM fact_store_night_economics
WHERE launch_week_number = 3
  AND city IN ('Bengaluru', 'Hyderabad')
GROUP BY city
ORDER BY city;
```

The error could direct a cost reduction at Bengaluru on the basis of a loss it did not incur that week. The corrected selection reverses its sign. The Hyderabad comparison also overstates the loss for a single week. A positive weekly result alone does not justify expanding the schedule.

| Other prompt | Original | Correct | Verification |
|---|---:|---:|---|
| Night orders in the first week | 29,343 | 3,946 | W1, 28 September–4 October |
| Night orders in the last two weeks | 29,343 | 7,105 | W7 plus W8, 3,567 + 3,538 |

[Corrected desktop answer](figures/dashboard/desktop/ask_owl_third_week.png) · [Corrected mobile answer](figures/dashboard/mobile/ask_owl_third_week.png)

## Interpretation contract

The old pattern expected a week marker followed by a digit or number word. A missing match left an empty filter, which the dashboard interprets as all weeks. Some multi-week requests also confused a combined total with a grouped comparison.

- **Weeks.** Monday–Sunday launch weeks are numbered W1 through W8. “Previous”, “final” and “last” count back from the last observed Sunday, 22 November. “First” and “opening” start on 28 September. Week endpoints are inclusive. “Weeks 3 and 4” uses the union of those two weeks. “W3 versus W4” produces two comparison rows. A range such as “W3–W5” includes the intermediate week. A comparison of two blocks recomputes each measure over the whole block.
- **Dates.** ISO or English month dates use the observed 2026 calendar. Start and end dates are inclusive. Complete Monday–Sunday blocks map to launch weeks. Shorter or misaligned intervals use bound date filters on the daily sales projection. Customer frequency requires complete weeks because anonymous visit patterns lack dates.
- **Hours.** Whole IST hours are local placement hours. The default interval is start-inclusive and end-exclusive. From 04:00 to before 06:00 contains 04 and 05. An explicitly inclusive final hour adds that hour. Midnight means 00:00, noon means 12:00. Midnight as the end of an evening interval is the day boundary. Split ranges that cross that boundary. Bare ambiguous clock ranges, partial hours and unresolved temporal expressions require clarification or a supported alternative.
- **Filters.** The engine resolves named cities and aliases, known stores, assignment groups, exclusions and comparison grain. A city exclusion calculates the complement of the specified city set. The answer shows included and excluded cities. Intersecting incompatible periods and hours, unavailable customer attributes and operations requiring a missing denominator stop before numerical dispatch. Single measures and one breakdown at a time are the supported pattern.
- **Context.** A follow-up can replace a time window and retain a previous city comparison. A comparison with no measure and no relevant prior question requires clarification. Suggested questions start fresh. The displayed scope is part of the answer.

## Answers to the six business prompts

| Decision | Verified answer and limitation |
|---|---|
| Shut nights immediately? | The observed network earned ₹14,29,286.57 before ₹20,60,800 of scheduled charges. Closing forfeits positive variable contribution. Savings depend on avoidable staffing and contract expenses. Test targeted schedules and check displacement before closing. |
| Largest loss and worst per order? | Gurugram lost ₹2,65,379.95 in total. Hyderabad had the lowest contribution per night delivery at −₹52.14. Total budget exposure and per-order economics answer different decisions. |
| Why lose money with fees? | ₹29,96,856.57 of goods margin plus ₹3,39,725 in fees less ₹17,01,894 rider and ₹2,05,401 packaging costs leaves ₹14,29,286.57. Scheduled costs bring contribution to −₹6,31,513.43. |
| Make free delivery permanent? | The randomized offer lifted orders per assignment by 14.85% and reduced night variable contribution by ₹12.48 per assignment. Early lift of 31.90% weakened to 3.67%, with a late 95% interval of −2.24% to +9.92%. Retain a paid comparison and test targeted waivers. Both arms had night access. |
| Will we lose money next month? | Under the existing fee mix, projected night contribution for 23 November–20 December is −₹3,59,524.66. The conditional 95% prediction interval runs from −₹4,10,971.37 to −₹3,08,197.97. Eight weeks of history and one four-week holdout limit calibration. The range assumes unchanged policy, basket mix, costs and availability. It gives no validated probability of loss. |
| What happened between 4 and 6 AM? | No delivered placements are observed in the two hourly bins. Store availability, unsuccessful requests and operating schedules would be needed to establish why. |

The original classifier sometimes picked a nearby KPI. For example, it reported fee revenue across all hours when asked to explain night losses, and it returned the order count in the free-delivery arm when asked whether to extend the offer. The corrected decision routes return the relevant components and limitations.

## Optional OpenAI path

The opt-in integration can now cross-check a complete local plan. It sends up to 40 approved business words plus coded entity slots for the selected area, stores, time, assignments, policy, follow-up state and lever directions. Monetary adjustments stay local. Codes are deterministic and may reveal aspects of analytical scope. They are not a formal privacy guarantee. No raw question, user identifiers, transcript, table or computed result is included.

The strict schema prohibits extra fields and constrains intent, metric, grouping, ranking direction, cities, exclusions, stores, weeks, windows, dates, hours, period, fee policy, assignments and adjustment references. A model proposal must exactly match the locally checked plan. A missing metric can still use the smaller vocabulary-only classifier, followed by local re-parsing and validation. The provider cannot generate an executable query or a displayed number. Timeout, disagreement, malformed output or unavailable credentials leave the deterministic path in control.

The settings remain `OPENAI_API_KEY` and `OWL_OPENAI_MODEL`, with a per-session toggle. Requests have a six-second SDK timeout and no retries. The complete schema caps output at 600 tokens, the metric-only classifier at 200. Rate limits remain six requests per session and 30 per process per minute. The model checks were exercised through stubs. No live requests were made.

## Evaluation and remaining limits

The original 200-case suite still passes. The archived ZIP scored **45/176** under the new strict challenge criteria. The first corrected run on the 50 frozen combinations scored **43/50**. Five valid time questions triggered a location guard for “came in between”. Two unsupported VIP-segment questions returned all matching city orders. Those answers dropped a customer constraint and therefore count as silent omissions even though those prompts have no valid numeric target.

The subsequent revision handles time introducers separately and rejects unsupported customer attributes. All 176 cases now pass on replay. These cases include 128 answerable requests and 48 prompts requiring clarification, an unsupported-operation response or a safety refusal. The corrected replay uses known prompts. The frozen combinations came from known templates. Neither score establishes accuracy on unrestricted questions.

The language rules cannot guarantee detection of every novel qualifier. Ask one decision at a time, check the applied filters, and split requests that require multiple breakdowns or cross-midnight logic. The application has no independent evidence about whether fixed charges are avoidable, why no orders were observed at a particular time, or the probability of an unobserved future policy shift.

## Verification and evidence

- [Frozen input hashes](../tests/challenge/freeze.json), [archived outputs](ask_owl_before.json) and [first holdout outputs](ask_owl_first_holdout.json) preserve the comparison. The evaluation runner checks hashes and refuses to replace the first-run file.
- [Regression tests](../tests/test_ask_owl_constraints.py) exercise the original sign reversal, all eight ordinals, calendars, range boundaries, exclusions, unsupported operations and malformed model plans. **250 tests passed**, including the previous 191.
- All eight pages passed local Chromium at 1440 × 980 and 390 × 844. Both captured the corrected third-week comparison and passed follow-up, evidence download, clearing, overflow and chart-label checks.
- The extracted archive passed 52 entry checks, 23 manifest hashes, eight installed dependency pins, eight pages, all twelve official answers with SQL and parity for 176 challenge replies. A variable collision in the initial standalone verifier interfered with temporary directory cleanup after the checks. Renaming the follow-up variable fixed the verifier and the entire isolated run exited successfully.
- SHA-256 comparison preserved all nine raw files, 16 processed files, six SQL files, twelve analyst scripts, 24 dashboard data files and eight pre-existing pytest modules. The official answer table, original question benchmark, Phase 3 simulator, Phase 5 results and Phase 7 forecasts remain unchanged. No release was published externally.

The archived ZIP has SHA-256 `ee536fa6639850110044274a641b9f14a746506975ab25c4e6585859867428ad`. The corrected local ZIP has SHA-256 `eba214ca413802f9f37b82e4c3ed9d608359e458e5b768136344149c025d6b3d`.
