# Ask Owl evaluation

Deterministic mode · 200 authored prompts including all twelve original competition questions. No credentials or model calls were used.

| Check | Correct / eligible |
|---|---:|
| Intent and metric or refusal class | 200/200 (100.00%) |
| Filters, group, ranking direction and levers | 153/153 (100.00%) |
| Numerical evidence | 153/153 (100.00%) |
| Expected source and calculation | 153/153 (100.00%) |
| Unsupported requests | 23/23 (100.00%) |
| Clarification | 10/10 (100.00%) |
| Safety refusals | 14/14 (100.00%) |
| Follow-up with prior answer | 14/14 (100.00%) |
| Complete case | 200/200 (100.00%) |

## Timing and interpretation

Local engine elapsed time averaged 17.98 ms. Median 9.74 ms, p95 46.35 ms, maximum 289.78 ms. One sequential pass includes initial data loads and cache hits. Timings exclude reference generation, prior turns, network, charting and browser rendering.

Each supported prompt has analyst labels for the intended operation and scope. Numerical checks compare the requested values in the evidence table at full precision. Checks include all official fields, group membership and ranking, and baseline, revised margin and change for simulations. Narrative bindings must match the evidence. Supporting prose is not scored for fluency. Refusals are scored separately and never enter numerical denominators.

The benchmark informed fixes during development. It is a regression suite, not a blind estimate of accuracy on unseen language. Adversarial cases test known controls and cannot establish security against every input. No live OpenAI evaluation or API latency measurement was performed.

Run python -m assistant.evaluation from the project root. See [all prompts and outcomes](ask_owl_evaluation.csv) and [methodology](ask_owl_methodology.md).
