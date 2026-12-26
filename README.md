# Zippto Night Owl

**Are late-night orders making or losing money?**  
India AI Open · Data Analyst (Gen AI) · Dataset v1.1 · Four Indian cities · 3 August–22 November 2026

[One-page CFO memo](CFO_MEMO.pdf) · [Final report](FINAL_REPORT.pdf) · [Answers with SQL](reports/answer_table.csv) · [Dashboard ZIP](submission/zippto-dashboard.zip) · [AI judgment](AI_JUDGMENT.md) · [Submission checklist](SUBMISSION_CHECKLIST.md)

**Continue selectively at the ₹25 fee. Pause expansion.** Over eight weeks, 29,343 night deliveries lost **₹6.32 lakh in contribution**, or **₹21.52 per order**. Keep paid service under review in Bengaluru and Mumbai. Test shorter paid schedules in Gurugram and Hyderabad. Confirm which staffing costs can actually be avoided before reducing hours.

## Live Dashboard & Project Resources

- [Interactive Streamlit Dashboard](https://zippto-night-owl-dmfau8ujfkitfdvbl7guoi.streamlit.app/)
- [GitHub Repository](https://github.com/MD-ARMAN-cloud/zippto-night-owl)
- [Final Analytical Report](FINAL_REPORT.pdf)
- [CFO Decision Memo](CFO_MEMO.pdf)
- [All 12 Answers with SQL](reports/answer_table.csv)

## What drives the recommendation

| Question | Evidence | Decision |
|---|---|---|
| Why do nights lose money? | Each order contributes ₹48.71 before the schedule charge of ₹70.23 per order. The historical network averaged 32.75 orders per store-night against 47.22 required. | Test shift changes alongside demand. Matching the historical threshold on volume alone requires 44.18% growth. |
| Where is the problem largest? | Gurugram had the greatest total loss at ₹2,65,379.95. Hyderabad lost the most per night order at ₹52.14. Together they accounted for 83.81% of losses. | Review the absolute cost exposure in Gurugram and the service window in Hyderabad. |
| Did free delivery pay for itself? | Across 42,000 assigned users, night orders per user rose 14.85% while night variable contribution fell ₹12.48 per user. The estimated lift faded from 31.90% in weeks 1–2 to 3.67% in weeks 7–8. | End the trial offer. Both groups had night access, so this experiment identifies the effect of waiving the fee. |
| Will near-term demand cover the schedule? | For 23 November–20 December, the existing fee mix projects 13,599 deliveries and a ₹3.60 lakh contribution loss. Projected orders per shift are 30.36 against 46.62 required. | Treat the 53.59% growth requirement as conditional on forecast economics. Only one four-week holdout was available. |

[Unit economics](reports/unit_economics.md) · [Fee experiment and confidence intervals](reports/experiment_analysis.md) · [Customer behaviour](reports/customer_behaviour.md) · [Forecast and backtest](reports/demand_forecast.md)

## Explore the dashboard

The **Executive overview** separates the network recommendation from the filtered metrics. Open **Profitability** to test scenarios or **Data quality** to review the twelve official answers with their SQL.

[![Executive overview with the network recommendation and filtered performance](reports/figures/dashboard/desktop/overview.png)](reports/figures/dashboard/desktop/overview.png)

**Ask Owl** shows the dates, cities and evidence used in a reply. This example matters because the original interpretation of “third week” changed the sign of Bengaluru's contribution.

[![Corrected week 3 comparison of Bengaluru and Hyderabad](reports/figures/dashboard/desktop/ask_owl_third_week.png)](reports/figures/dashboard/desktop/ask_owl_third_week.png)

[City & store explorer](reports/figures/dashboard/desktop/explorer.png) · [Experiment lab](reports/figures/dashboard/desktop/experiment.png) · [Growth & Forecast](reports/figures/dashboard/desktop/growth.png) · [Mobile view](reports/figures/dashboard/mobile/overview.png) · [Dashboard guide](dashboard/README.md)

## Run locally

Use 64-bit CPython 3.11. The reference environment used 3.11.4 on Windows. Run the commands from the repository root or the extracted [runtime archive](submission/zippto-dashboard.zip), in the directory containing `streamlit_app.py`. Skip virtual environment creation if it already exists.

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m streamlit run streamlit_app.py --server.address 127.0.0.1
```

Open [the local app](http://127.0.0.1:8501). The four Parquet projections and approved report extracts in [dashboard/data](dashboard/data/) support all eight pages without the raw release or a database server.

Ask Owl runs locally by default. The optional model check requires `OPENAI_API_KEY` and `OWL_OPENAI_MODEL` in environment variables or local Streamlit secrets, plus explicit opt-in. Keep credentials out of the repository. The reported evaluation covers deterministic mode only. See [Ask Owl methodology](reports/ask_owl_methodology.md) and [held-out results](reports/ask_owl_challenge_evaluation.md).

## How the data is counted

1. Normalize placement time to IST, map cities by store and compare records within order ID. Resolve surplus copies before removing flagged tests. Keep cancellations and refund postings separate from delivered orders.
2. Reconcile 3,40,249 raw events to 3,16,981 deliveries, 10,005 refund postings and 13,263 exclusions. The post-launch window begins 28 September. Night starts at midnight and ends just before 04:00 IST.
3. Use original GMV for average order value. Deduct linked refunds for net GMV. Divide refunded rupees by original GMV for the refund rate. For official contribution, take 22% of GMV after discounts, add recorded fees, subtract rider and packaging costs and charge ₹2,300 per scheduled store-night, even if idle. The supplied contribution formula excludes refunds. [Alternative refund treatments](reports/refund_sensitivity.csv) are shown separately.
4. Keep all assigned customers in the randomized comparison, including zero-order users. Treat comparisons between night buyers and other customers as observational. Evaluate forecasts in chronological order and report policy assumptions separately.

[Audit](reports/data_quality_audit.md) · [Cleaning reconciliation](reports/cleaning_report.md) · [Data dictionary](reports/data_dictionary.md) · [Readable answers](reports/answer_table.md) · [Independent validation](reports/answer_validation.md)

## Technology and repository

Python, DuckDB, pandas and NumPy handle the ledgers. SciPy and statsmodels support inference and demand modelling. Streamlit and Plotly serve the dashboard. pytest covers regression checks. The optional language interface uses Pydantic and the OpenAI SDK. [Pinned dependencies](requirements.txt) cover the analyst workspace.

| Location | Purpose |
|---|---|
| `data/raw/` and `data/processed/` | Local organizer release, analyst Parquet files and `zippto.duckdb`. Excluded from version control. |
| [sql](sql/) and [src](src/) | DuckDB statements, validation, unit economics, experiments and forecasting |
| [reports](reports/) and [figures](reports/figures/) | Verified tables, methods, charts, evaluations and screenshots |
| [streamlit_app.py](streamlit_app.py) and [dashboard](dashboard/) | Dashboard entry point, release extracts and simulator |
| [assistant](assistant/) and [tests](tests/) | Ask Owl, analytics tests, frozen challenges and browser checks |
| [submission](submission/) | Copy of the validated runtime ZIP. The PDFs and submission documents are at repository root. |

## Reproduce the analysis

Reviewers can inspect the saved results without rerunning any models. To execute one official answer, open `data/processed/zippto.duckdb` in DuckDB and run the corresponding labelled statement in [business_questions.sql](sql/business_questions.sql). Each [answer table row](reports/answer_table.csv) also contains the complete query.

For a full rebuild, use a separate analyst checkout with the included dashboard extracts. Place one unmodified v1.1 release under `data/raw/`. It contains `orders.csv`, `customers.csv`, `stores.csv`, `riders.csv`, `experiment_assignment.csv`, `cost_rider_by_hour.csv`, `cost_sheet.json`, `README.md` and `questions.md`. The original files are excluded from this repository. Stop Streamlit before refreshing extracts.

The following PowerShell commands regenerate analytical outputs. The experiment resampling and forecasting stages can take time. The HTML option skips browser rendering of experiment figures.

```powershell
.\.venv\Scripts\Activate.ps1
python src/data_audit.py
python src/clean_data.py
python src/unit_economics.py
python src/business_questions.py
python src/experiment_analysis.py --html-only
python src/customer_behaviour.py
python src/demand_forecast.py
python src/forecast_economics.py
python src/growth_report.py
python dashboard/build_data.py --package
```

The builder writes `build/zippto-dashboard.zip`. The submitted ZIP and PDFs are snapshots of the validated release. Rebuilding analytics does not update those snapshots.

## Test and verify

Use the activated analyst environment from the repository root. The full suite requires the organizer release and processed tables. The challenge command verifies the frozen inputs and compares the current parser with the archived replies and first holdout.

```powershell
python -m pytest -q
python -m assistant.challenge --report
```

For the packaged app check, run `python -I tests/verify_ask_owl_zip.py` after packaging. To check the submitted copy in a fresh checkout, first create `build/` and copy [the archive](submission/zippto-dashboard.zip) there with the same filename. Optional desktop and mobile checks use `python tests/browser_dashboard.py` against the running local app with Playwright and Chromium installed. The browser check refreshes screenshots.

The [Phase 8.1 validation record](reports/ask_owl_failure_analysis.md) records 250 passing tests and eight pages checked on desktop and mobile. Ask Owl scored **43/50 on first exposure** to the frozen combinations. All 176 expanded cases passed after correction. See [AI judgment](AI_JUDGMENT.md) for how to interpret these results.

## Competition evidence

| Requirement | Evidence |
|---|---|
| M1 · Data quality and cleaning¹ | [Audit](reports/data_quality_audit.md) and [cleaning report](reports/cleaning_report.md) |
| M2 · Unit economics | [Cost bridge and profitability](reports/unit_economics.md) |
| M3 · Twelve business questions | [Answers with executable SQL](reports/answer_table.csv) |
| M4 · Randomized experiment | [Estimates, intervals and multiple testing](reports/experiment_analysis.md) |
| M5 · Interactive dashboard | [Eight-page runtime package](submission/zippto-dashboard.zip) and [guide](dashboard/README.md) |
| M6 · Executive decision¹ | [CFO memo](CFO_MEMO.pdf) and [analytical report](FINAL_REPORT.pdf) |
| M7 · AI judgment | [Failure, correction and evaluation limits](AI_JUDGMENT.md) |
| Bonus work | [Customer behaviour](reports/customer_behaviour.md), [forecasting](reports/demand_forecast.md), [Ask Owl](reports/ask_owl_challenge_evaluation.md) and [simulator](reports/figures/dashboard/desktop/profitability.png) |

The [submission checklist](SUBMISSION_CHECKLIST.md) maps each feature to its evidence and lists outstanding release steps. Confirm data-sharing rights before publishing any extracts, audit examples or screenshots.
