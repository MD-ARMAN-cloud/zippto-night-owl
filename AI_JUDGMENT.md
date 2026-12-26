# AI judgment | Zippto Night Owl

**M7 · India AI Open · Data Analyst (Gen AI)**  
[Decision log](reports/ai_judgment_log.md) · [Failure investigation](reports/ask_owl_failure_analysis.md) · [Evaluation by case](reports/ask_owl_challenge_results.csv) · [Final report, p. 13](FINAL_REPORT.pdf)

## Where AI helped

AI helped draft the DuckDB transformations, translate the business questions into executable queries, write boundary tests and connect the Streamlit views to the same evidence. It also helped implement Ask Owl and generate alternative ways of asking a question. This made it practical to test many combinations of dates, cities and measures. The most consequential oversight came from using familiar question patterns to evaluate a parser built around those same patterns.

## A weekly profit appeared to be a loss

> Compare Hyderabad and Bengaluru night profitability during the third week.

The archived assistant returned the full eight-week margins. Its saved plan contained both cities and **no week filter**. Asking for “week 3” selected the correct dates. The query engine had calculated the wrong period correctly. The [original replies](reports/ask_owl_original_failures.json) preserve the failure.

I checked the intended period, **12–18 October 2026 inclusive in IST**, directly against the store-night ledger. Each city had 28 scheduled shifts at ₹2,300. Subtracting those costs once from variable contribution gives the following result.

| City | Incorrect answer covering eight weeks | Week 3 orders | Week 3 variable contribution | Scheduled cost | Correct week 3 margin |
|---|---:|---:|---:|---:|---:|
| Bengaluru | −₹17,815.72 | 1,316 | ₹65,246.7628 | ₹64,400 | **+₹846.76** |
| Hyderabad | −₹2,63,896.17 | 656 | ₹31,306.0198 | ₹64,400 | **−₹33,093.98** |

The sign reversal could have put Bengaluru on a list for cuts in a week when it covered its scheduled costs. One positive week also provides too little evidence to expand. The [ledger query](reports/ask_owl_failure_analysis.md) is independent of question interpretation. The source ledger and official answers required no revision.

### Cause and correction

The deterministic parser expected a number after the word “week”. It missed the ordinal before it and silently fell back to all weeks. The implementation and tests had allowed an explicit time constraint to disappear. No live language model produced these figures.

The revised [time parser](assistant/temporal.py) resolves dates, weeks and hours before general text normalization. The [scope checks](assistant/constraints.py) compare the requested constraints with the proposed calculation before dispatch. Unresolved ranges can trigger clarification or refusal. [Regression tests](tests/test_ask_owl_constraints.py) compare all eight ordinal weeks with their numeric forms and check both margins. A related follow-up fix preserves a two-city comparison when only the week changes.

## What the evaluation establishes

| Evidence | Result | Interpretation |
|---|---:|---|
| [Original question suite](reports/ask_owl_evaluation.csv) | 200/200 | Covered the authored examples yet missed the ordinal failure. |
| [Archived engine on expanded challenges](reports/ask_owl_before.json) | 45/176 | Stricter checks exposed dropped scope, wrong evidence and unnecessary refusals. |
| Revised development split | 126/126 | Used while making corrections. |
| [First frozen holdout run](reports/ask_owl_first_holdout.json) | **43/50 · 86%** | First exposure to these combinations. Seven errors remained. |
| [After inspecting and fixing the seven misses](reports/ask_owl_challenge_evaluation.md) | 176/176 | Regression evidence on known prompts, including 128 numerical requests and 48 other expected outcomes. |

Five valid questions containing “came in between” triggered a location check. Two requests for an unavailable VIP segment silently returned broader totals. The first error blocked an answer. The second could have misled the decision-maker. The fixes distinguish time phrases from place names and reject unsupported customer attributes. The [frozen input hashes](tests/challenge/freeze.json), [held-out questions](tests/challenge/heldout_questions.csv) and [separate labels](tests/challenge/heldout_labels.csv) retain the test boundary.

The holdout used combinations of known templates. After inspecting the seven misses, those examples became regression cases. A perfect replay shows that the known cases still work. It cannot estimate accuracy on unfamiliar language. A stronger next test would collect independent questions from operators, freeze the expected scopes before execution and score silent omissions separately.

## Other decisions checked independently

| Risk | Independent evidence and decision |
|---|---|
| Counting duplicate test records twice | [Cleaning reconciliation](reports/cleaning_report.md) traces 917 flagged source rows to 900 distinct test orders. Resolve duplicates before applying the flag. Compare normalized timestamps using the explicit IST offset. |
| Discarding unusual refunds | [Audit](reports/data_quality_audit.md) and linked-order checks identified 275 refunds above discounted value. None exceeded original GMV. Keep the adjustments and flag the missing cap policy. |
| Dropping scheduled costs or changing denominators | [Independent answer checks](reports/answer_validation.md) compare SQL with Python and Decimal. Use the full store calendar and full assignment roster, including zero-order users. |
| Attributing the effect of launching nights to a fee experiment | [Experiment analysis](reports/experiment_analysis.md) compares assigned users, checks allocation and uses customer-level uncertainty with Holm adjustment. Both arms had night access. Only the fee offer was randomized. |
| Overstating forecast precision | [Forecast validation](reports/demand_forecast.md) separates later dates from training and compares simpler models. Only one four-week holdout was available. Policy scenarios depend on the assumed persistence of the late fee response. |

## Runtime limits

Ask Owl defaults to local, deterministic interpretation and approved aggregate functions. Inspect the displayed dates, filters and downloadable evidence before acting. Ambiguous clocks, partial-week buyer repeat and unsupported customer segments can require clarification. Unfamiliar phrasing can still be misunderstood.

The optional [model adapter](assistant/llm_provider.py) proposes a structured interpretation for comparison with local checks. It cannot submit arbitrary SQL or supply the financial answer. Only offline stubs exercised this path. **No live LLM accuracy, latency, cost or reliability was measured.** All reported Ask Owl scores apply to deterministic execution.
