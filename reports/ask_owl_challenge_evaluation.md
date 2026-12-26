# Ask Owl · independent checks and generalization

This report separates the original regression suite, development challenges and frozen holdout. Only deterministic execution was evaluated. No live model, API timing or performance is inferred.

## Original regression

The archived Phase 8 benchmark passed 200/200. The unchanged benchmark on this build passed 200/200 (100.00%), with numerical checks of 153/153 (100.00%) and filter checks of 153/153 (100.00%). See [rerun](ask_owl_regression_81.csv) and [original](ask_owl_evaluation.csv).

## Additional questions

| Suite | Strictly correct | Silent omission | Wrong numerical evidence | Safe clarification | Unsupported handled | Blocked | Unnecessary abstentions |
|---|---:|---:|---:|---:|---:|---:|---:|
| Archived ZIP · all | 45/176 (25.57%) | 82/176 (46.59%) | 55/85 (64.71%) | 1/20 (5.00%) | 15/25 (60.00%) | 3/3 (100.00%) | 43 |
| Archived ZIP · development | 28/126 (22.22%) | 64/126 (50.79%) | 48/65 (73.85%) | 1/15 (6.67%) | 11/15 (73.33%) | 3/3 (100.00%) | 28 |
| Archived ZIP · held out | 17/50 (34.00%) | 18/50 (36.00%) | 7/20 (35.00%) | 0/5 (0.00%) | 4/10 (40.00%) | — | 15 |
| Revised · development | 126/126 (100.00%) | 0/126 (0.00%) | 0/93 (0.00%) | 15/15 (100.00%) | 15/15 (100.00%) | 3/3 (100.00%) | 0 |
| First held-out run | 43/50 (86.00%) | 2/50 (4.00%) | 0/30 (0.00%) | 5/5 (100.00%) | 8/10 (80.00%) | — | 5 |
| Revised · held out | 50/50 (100.00%) | 0/50 (0.00%) | 0/35 (0.00%) | 5/5 (100.00%) | 10/10 (100.00%) | — | 0 |
| Revised · all | 176/176 (100.00%) | 0/176 (0.00%) | 0/128 (0.00%) | 20/20 (100.00%) | 25/25 (100.00%) | 3/3 (100.00%) | 0 |

The strict score requires the expected operation and metric, exact applied scope and grouping, the checked values and a source. A safe response earns credit only when its expected class matches. Declining an answerable question counts as an unnecessary abstention.

Silent omission is a conservative proxy across all prompts. It counts an analytical answer to a request requiring abstention or a mismatch in operation, metric, scope or grouping. It includes wrong routing. Wrong numerical evidence uses answered, answerable prompts as its denominator. A missing requested value also fails. Neither a safe refusal nor a number given to an unanswerable request enters that numerical denominator. The latter counts as an omission. The two error rates overlap. Clarification and unsupported rates use only their respective expected classes.

| Run | Correct analytical answers | Correct abstentions | All safe abstentions on non-answerable prompts |
|---|---:|---:|---:|
| Before | 26/128 (20.31%) | 19/48 (39.58%) | 25/48 (52.08%) |
| First held-out | 30/35 (85.71%) | 13/15 (86.67%) | 13/15 (86.67%) |
| After | 128/128 (100.00%) | 48/48 (100.00%) | 48/48 (100.00%) |

## Provenance and scoring limits

The 176 cases include the supplied failures and new analyst-authored tests. The 126 development cases informed corrections. The 50 held-out combinations were randomly instantiated from authored template families. Questions and labels were frozen separately before parser changes. The template design was known. Individual held-out combinations and results were withheld from debugging through the first corrected run. This is a controlled regression and composition test, with no estimate of general-purpose accuracy. One repeated utterance tests different conversational context.

Reference values come from independent Pandas aggregation of analyst order and store-night Parquet files. Financial explanations reconcile goods, fees, rider, packaging and scheduled costs. Policy checks reconstruct lifts from Phase 5 arm means and use the published confidence intervals and Phase 7 forecast tables. The labels fix the intended operations and scopes. Numerical targets are calculated in the evaluator, outside the parser. Matching uses absolute tolerance 1e-7 and relative tolerance 1e-10. Prose quality is only partially tested. Individual decision statements have separate pytest checks.

## Failures

**First held-out** · 7 missed cases.
- h016 · For Hyderabad how many deliveries came in between 1 pm and 4 pm in the second week? Expected orders. Returned unsupported with unsupported.
- h017 · For Mumbai how many deliveries came in between 2 pm and 8 pm in the week 1? Expected orders. Returned unsupported with unsupported.
- h018 · For Bengaluru how many deliveries came in between 3 pm and 7 pm in the seventh week? Expected orders. Returned unsupported with unsupported.
- h019 · For Hyderabad how many deliveries came in between 2 pm and 5 pm in the fifth week? Expected orders. Returned unsupported with unsupported.
- h020 · For Mumbai how many deliveries came in between 5 pm and 7 pm in the week six? Expected orders. Returned unsupported with unsupported.
- h048 · How many day transactions in Bengaluru for the unsubsidized VIP segment in first week? Expected unsupported. Returned observed.orders with Bengaluru · Day · W1.
- h049 · How many night transactions in Bengaluru for the unsubsidized VIP segment in week 1? Expected unsupported. Returned observed.orders with Bengaluru · Night · W1.

**Current** · 0 missed cases.

## Reproduction

Run python -m assistant.challenge --report in the analyst workspace to verify frozen inputs, replay current cases and compare against both archived responses and the saved first run. The first-run command refuses to overwrite its record. The --development option excludes the holdout. The benchmark files stay outside the deployment ZIP.

[Case-level results](ask_owl_challenge_results.csv) · [Frozen inputs](../tests/challenge/freeze.json) · [Original responses](ask_owl_before.json) · [First held-out responses](ask_owl_first_holdout.json) · [Failure analysis](ask_owl_failure_analysis.md)
