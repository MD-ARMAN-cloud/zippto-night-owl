# Zippto Night Owl | Submission checklist

India AI Open · Data Analyst (Gen AI) · Dataset v1.1  
**Local evidence prepared. Public URLs and competition submission remain pending.**

Start with the [CFO memo](CFO_MEMO.pdf) and [final report](FINAL_REPORT.pdf). The [answer CSV](reports/answer_table.csv) contains the original wording and an executable DuckDB query in every row. Page numbers below refer to the final report.

## Mandatory evidence

| ID | Evidence to review | Implementation and checks | Dashboard page or report |
|---|---|---|---|
| M1¹ · Audit, cleaning and reproducibility | [Audit](reports/data_quality_audit.md), [summary CSV](reports/data_quality_summary.csv), [cleaning report](reports/cleaning_report.md), [waterfall](reports/cleaning_waterfall.csv), [dictionary](reports/data_dictionary.md) | [Audit script](src/data_audit.py), [audit SQL](sql/data_audit.sql), [cleaner](src/clean_data.py), [cleaning SQL](sql/clean_data.sql), [tests](tests/test_clean_data.py), [setup](README.md), [dependencies](requirements.txt) | **Data quality** · pp. 2–3 |
| M2 · Contribution and unit economics | [Method and results](reports/unit_economics.md), [cost bridge](reports/financial_waterfall.csv), [fixed-cost reconciliation](reports/fixed_cost_reconciliation.csv), [cities](reports/profitability_by_city.csv), [hours](reports/profitability_by_hour.csv) | [Ledger SQL](sql/unit_economics.sql), [economics](src/unit_economics.py), [tests](tests/test_unit_economics.py) | **Night vs day**, **Profitability**, **City & store explorer** · pp. 5–7 |
| M3 · Twelve official questions | [CSV with SQL](reports/answer_table.csv), [readable answers](reports/answer_table.md), [independent validation](reports/answer_validation.md) | [Q1–Q12 SQL](sql/business_questions.sql), [generator](src/business_questions.py), [tests](tests/test_business_questions.py) | **Data quality** → The 12 official questions · p. 4 |
| M4 · Randomized fee experiment | [Analysis](reports/experiment_analysis.md), [assignment checks](reports/randomization_checks.csv), [effects and intervals](reports/experiment_results.csv), [financial effects](reports/experiment_economics.csv), [novelty](reports/weekly_experiment_effects.csv) | [Customer-level SQL](sql/experiment_analysis.sql), [inference](src/experiment_analysis.py), [tests](tests/test_experiment_analysis.py) | **Experiment lab** · pp. 8–9 |
| M5 · Interactive dashboard | [Validated ZIP](submission/zippto-dashboard.zip), [local instructions](dashboard/README.md), [methodology](reports/dashboard_methodology.md), [screenshots](reports/figures/dashboard/) | [Entry point](streamlit_app.py), [manifest](dashboard/data/manifest.json), [dashboard tests](tests/test_dashboard.py), [browser checks](tests/browser_dashboard.py), [package verifier](tests/verify_ask_owl_zip.py) | All eight pages, starting at **Executive overview**. Hosted URL pending. |
| M6¹ · Executive decision | [CFO memo](CFO_MEMO.pdf) · one A4 page. [Analytical report](FINAL_REPORT.pdf) · 15 A4 pages. | [Historical break-even](reports/break_even_analysis.csv), [scenarios](reports/sensitivity_analysis.csv), [forecast economics](reports/forecast_economics.csv) | **Executive overview** and **City & store explorer** · pp. 1, 6–7, 12, 14–15 |
| M7 · AI judgment | [Judgment statement](AI_JUDGMENT.md), [original log](reports/ai_judgment_log.md), [failure analysis](reports/ask_owl_failure_analysis.md), [original responses](reports/ask_owl_original_failures.json) | [Frozen split](tests/challenge/freeze.json), [first holdout](reports/ask_owl_first_holdout.json), [challenge results](reports/ask_owl_challenge_results.csv), [regression tests](tests/test_ask_owl_constraints.py) | **Ask Owl** · [corrected comparison](reports/figures/dashboard/desktop/ask_owl_third_week.png) · p. 13 |



## Bonus work and additional features

The Phase 7 brief identifies customer behaviour and forecasting as bonus analyses. Additional capabilities are listed for review without assuming separate scoring credits.

| Feature | Exact evidence | Where to inspect |
|---|---|---|
| Daytime buying by night customers | [Customer report](reports/customer_behaviour.md), [cohorts](reports/customer_cohorts.csv), [adjusted comparison](reports/customer_adjusted.csv), [randomized spillover](reports/customer_spillover.csv), [SQL](sql/customer_behaviour.sql), [analysis](src/customer_behaviour.py) | **Growth & Forecast** · p. 10 |
| Four-week demand forecast and uncertainty | [Forecast report](reports/demand_forecast.md), [model comparison](reports/forecast_model_comparison.csv), [weekly intervals](reports/forecast_weekly.csv), [city estimates](reports/forecast_by_city.csv), [coverage](reports/forecast_coverage.csv), [forecast code](src/demand_forecast.py), [tests](tests/test_growth.py) | **Growth & Forecast** · pp. 11–12 |
| Fee policies and required orders per shift | [Policy scenarios](reports/forecast_scenarios.csv), [economics](reports/forecast_economics.csv), [sensitivity](reports/forecast_sensitivity.csv), [calculation](src/forecast_economics.py) | **Growth & Forecast** · pp. 12, 14 |
| Five-control simulator and city decisions | [Simulator](dashboard/metrics.py), [views](dashboard/pages.py), [refinements](reports/dashboard_refinement.md), [tests](tests/test_dashboard_refinement.py) | **Profitability** and **City & store explorer** · pp. 6–7, 14 |
| Ask Owl, grounded answers and optional AI interpretation | [Page](assistant/page.py), [local calculations](assistant/tools.py), [provider adapter](assistant/llm_provider.py), [examples](reports/ask_owl_examples.md), [evaluation](reports/ask_owl_challenge_evaluation.md), [tests](tests/test_ask_owl.py) | **Ask Owl** · p. 13. First holdout 43/50. Live LLM untested. |
| Mobile layouts, filters and evidence exports | [Desktop screenshots](reports/figures/dashboard/desktop/), [mobile screenshots](reports/figures/dashboard/mobile/), [latest validation](reports/ask_owl_failure_analysis.md) | All eight pages. Use **Reset filters** on filtered pages. |

## File and release checks

- [x] Memo and report rendered locally. Confirmed one and fifteen pages respectively. Reviewed text, tables, charts, currency symbols and page boundaries.
- [x] Key figures reconciled with saved ledgers, answer rows, experiment estimates and forecast summaries. The proposed pilot thresholds are management criteria.
- [x] Local runtime ZIP copied without rebuilding. Its SHA-256 matches the [Phase 8.1 record](reports/ask_owl_failure_analysis.md) at `eba214ca413802f9f37b82e4c3ed9d608359e458e5b768136344149c025d6b3d`.
- [x] Prior validation recorded 250 passing tests plus local browser and isolated package checks. Phase 9 used saved outputs and document checks.
- [ ] Verify accepted file types and required URL fields in the competition portal.
- [ ] Confirm release rights for derived data, screenshots and examples. Audit reports can contain original identifiers. Keep raw files, analyst tables, local databases, credentials and secrets private. Use the reviewed runtime package for any authorized app release.
- [ ] **Public repository URL pending.** Supply an approved link and verify reviewer access.
- [ ] **Hosted dashboard URL pending.** If hosting is required, verify the released app and all eight pages with reviewer permissions. The local loopback address is for development only.
- [ ] Upload the required documents and answer table, supply any other items explicitly requested by the portal and retain the submission confirmation.
