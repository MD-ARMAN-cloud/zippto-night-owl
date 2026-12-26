# Zippto Night Owl dashboard

An eight-page Streamlit app for exploring launch economics, checking the randomized offer, auditing source definitions and planning night demand. It opens to all post-launch orders. The original 16-week release is represented separately on Data quality.

## Ask Owl

Select Ask Owl in the sidebar. Start with a question card, type a business question or enter Q1 through Q12. The latest response shows the applied filters and dates. Expand Evidence and methodology for the calculation and a downloadable CSV. Original competition questions include the reviewed SQL. Use “What about Mumbai?” to refine a previous answer. Suggested questions reset the analysis scope and the global selectors remain paused.

Weeks run Monday through Sunday from 28 September to 22 November 2026. “Third week”, “week three” and “W3” select 12–18 October. “Previous” and “last” count back from 22 November. Use “first four weeks versus last four weeks” after choosing a measure for two aggregate windows. A range alone creates a combined total. Calendar dates include both endpoints. Hour ranges include the first whole IST hour and exclude the ending hour unless explicitly marked inclusive. “Between 4 AM and 6 AM” includes 04 and 05. Partial-week dates support order and financial measures. Buyer frequency uses full weeks.

The default mode works offline. To enable optional AI interpretation, configure `OPENAI_API_KEY` and `OWL_OPENAI_MODEL` as environment variables or top-level Streamlit secrets. Choose a model available to your account that supports the [structured output format](https://developers.openai.com/api/docs/guides/structured-outputs). Restart the server and enable the opt-in toggle. Recognized business terms and coded scope fields can go to OpenAI. The app keeps chat history, financial values, raw questions and computed results local. An independent local plan must agree with the complete structured interpretation. Missing settings, disagreement, limits or provider errors leave deterministic routing available. Avoid placing credentials in code or the ZIP.

The Phase 6.1 overview keeps the network decision above the filtered cards. The simulator defaults to Night only when both periods have orders. Choose Current selection to model the blended scope. The city decision matrix uses each city's night economics and labels its suggested actions separately from measured results. Experiment lab distinguishes all assigned users from the subset who bought at night.

Growth & Forecast compares daytime behaviour for all assigned customers and projects four weeks of delivered night orders. Global filters pause on this page. The local city and policy selectors apply to the forecast and its export. Customer comparisons always cover the network. Model scores use the observed policy mix.

## Local use

Use CPython 3.11 and run from the directory containing `streamlit_app.py`. In the analyst workspace the existing environment is `.venv`. In a new environment install the dependencies first.

```bash
python -m pip install -r requirements.txt
python -m streamlit run streamlit_app.py --server.address 127.0.0.1
```

Open [the local dashboard](http://127.0.0.1:8501). On mobile use the upper-left chevrons to open navigation. Choose the hour band and any combination of cities, weeks, hours, assignments or stores. Empty selectors include all values. Reset filters restores the default. Select Night for the official night economics. The simulator has an independent reset. Wide tables scroll within the table. Exports retain the underlying precision.

## Runtime layout

| Component | Purpose |
|---|---|
| `streamlit_app.py` | Entry point, navigation, filters and session state |
| `.streamlit/config.toml` | Theme, sidebar, headless server and telemetry settings |
| `dashboard/config.py` | Data release, colors, dates and immutable filter definitions |
| `dashboard/data_access.py` | File verification, in-memory DuckDB, cache limits and CSV export |
| `dashboard/metrics.py` | Ratios, complete clock grids, break-even and scenario calculations |
| `dashboard/charts.py` | Plotly figures, hovers and responsive configuration |
| `dashboard/formatting.py`, `dashboard/style.css` | Currency, labels, layout, iconography and responsive styles |
| `dashboard/pages.py` | Descriptive, experimental and audit views and navigation to Growth & Forecast |
| `dashboard/growth.py` | Customer comparisons, projections, policy scenarios, model evaluation and exports |
| `assistant/` | Ask Owl page, interpretation, optional provider, local tools, evidence templates and Plotly charts |
| `dashboard/data/` | Compact Parquet projections, aggregate report extracts and manifest |
| `reports/dashboard_methodology.md` | Metric definitions and population rules |

## Analyst refresh and release

The following commands apply to the full analyst workspace with the Phase 6 dashboard extracts in place. Regenerate after validating the upstream Phase 2–5 deliverables. Stop the application during a refresh, then start a new process to invalidate in-memory tables and cached imports.

```bash
python src/customer_behaviour.py
python src/demand_forecast.py
python src/forecast_economics.py
python src/growth_report.py
python -c "from dashboard.build_data import package; package()"
python -m pytest -q
```

The report generator refreshes the approved aggregates while preserving the prior Parquet projections. To rebuild those projections too, run `python dashboard/build_data.py --package` after the reports are available. The analyst-only customer panel stays outside the ZIP. Optional static figures can be rendered with `python src/render_growth.py` in the Playwright and Chromium environment used for browser checks.

The builder opens the existing DuckDB database read-only and emits four Parquet files. Sales totals contain no buyer identifier. The anonymous frequency projection contains sorted cell numbers and customer multiplicities. It omits dates, payment amounts and identity fields. Cells describe city, store, week, hour and assigned arm. The schedule carries fixed costs including idle nights. The builder also selects aggregate audit fields without the examples column, copies approved analytical tables and hashes the files. The app checks these hashes before opening a cached in-memory warehouse. Each query uses its own cursor. Filter values are bound as parameters. Only aggregate results are downloadable.

Original customer, order and rider identifiers, raw data, secrets, local databases, the analyst ledger and exclusion log are outside the deployment bundle. Rare purchase patterns and small financial cells may still be distinctive. This is data minimization, with no formal privacy guarantee. Confirm release rights before public hosting.

## Streamlit Community Cloud

The local archive `build/zippto-dashboard.zip` contains an allowlist of runtime files and eight direct dependencies pinned from the verified project environment. The application also works directly in the full workspace. For a hosted release use a clean repository containing only the **extracted archive contents**, including the hidden `.streamlit` directory and `.gitattributes`. The latter keeps the verified data files byte-stable across Git checkouts. Preserve the directory layout. Configure `streamlit_app.py` as the main file and Python 3.11. No database server, local DuckDB file, remote storage, tokens or browser runtime are needed. Keep the repository private until release is authorized. No external deployment is performed by the build script.

## Checks

For the Phase 8.1 challenge, run `python -m assistant.challenge --report` in the analyst workspace. The frozen benchmark, archived responses and first holdout stay outside the package. After packaging, run `python -I tests/verify_ask_owl_zip.py` to test isolated imports, official answers, all pages and challenge parity.

In the analyst workspace, run `python -m assistant.evaluation` to refresh the local prompt benchmark. Use `python -m pytest tests/test_ask_owl.py -q` for regression, security, session and offline provider checks. The benchmark and its analyst-only dependencies stay outside the release archive.

In the analyst workspace, `python -m pytest tests/test_dashboard.py -q` checks the bundle against the original ledger and drives Streamlit AppTest. The optional `tests/browser_dashboard.py` runs separately with Playwright and Chromium against the local server on port 8501. It writes desktop and mobile page captures to `reports/figures/dashboard`. The Cloud package does not include these test dependencies, analyst scripts or screenshots.
