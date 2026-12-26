# Zippto Night Owl | Cleaning and standardization

## Reconciliation

Each step subtracts affected from input to get remaining. Checkpoints remove nothing. The last four rows are independent partitions. Each keeps the named subset in Remaining and shows its complement in Affected. Never subtract one partition from the next.

| Step | Input | Affected | Remaining | Reason |
|---|---:|---:|---:|---|
| Original raw rows | 340,249 | 0 | 340,249 | All orders.csv records, including adjustments. |
| Conflicting duplicates quarantined | 340,249 | 0 | 340,249 | Retain every member of a disputed ID in the log. |
| Duplicate rows removed | 340,249 | 3,702 | 336,547 | One representative per agreeing literal ID. |
| Unique records remaining | 336,547 | 0 | 336,547 | Separate event IDs, including refund IDs. |
| Test records removed | 336,547 | 900 | 335,647 | Apply is_test after duplicate resolution. |
| Non-test records remaining | 335,647 | 0 | 335,647 | Includes cancellations and refunds. |
| Cancelled records excluded | 335,647 | 8,661 | 326,986 | Unfulfilled placements stay in the log. |
| Refund records separated | 326,986 | 10,005 | 316,981 | Account for postings in fact_refunds. |
| Final delivered orders | 316,981 | 0 | 316,981 | One delivery per order_id in fact_orders. |
| Pre-launch delivered orders | 316,981 | 173,726 | 143,255 | Before 28 September 2026 IST. |
| Post-launch delivered orders | 316,981 | 143,255 | 173,726 | From 28 September 2026 IST. |
| Post-launch night orders | 173,726 | 144,383 | 29,343 | Post-launch from 00:00 to before 04:00 IST. |
| Post-launch day orders | 173,726 | 29,343 | 144,383 | Post-launch from 04:00 to before midnight IST. |

**Source record check**  316,981 deliveries + 10,005 refunds + 13,263 logged exclusions = 340,249 source records. Each raw_row occurs exactly once across these three outputs.

## Status reconciliation

| Source status | Raw | Exact copies | Variant copies | Quarantined | Tests | Non-test events |
|---|---:|---:|---:|---:|---:|---:|
| CANCELLED | 8,793 | 38 | 64 | 0 | 30 | 8,661 |
| DELIVERED | 321,328 | 1,053 | 2,424 | 0 | 870 | 316,981 |
| REFUNDED | 10,128 | 42 | 81 | 0 | 0 | 10,005 |
| Total | 340,249 | 1,133 | 2,569 | 0 | 900 | 335,647 |

Compare all 15 source fields for exact copies. For each literal ID including the -R suffix, compare the typed business values after IST conversion and store lookup. Source system is provenance. Keep the lowest CSV record number among agreeing rows. If any business value differs, quarantine the entire group in exclusion_log. Exclude tests next, then cancellations.

## Checks and interpretation

- 102,224 UTC clocks converted to IST. Local clocks were kept unchanged.
- 102,359 raw city labels standardized from store IDs. 0 labels map to multiple cities.
- 0 conflicting IDs quarantined. No disputed records enter either fact table.
- 10,005 separate refund events, 0 orphans and 0 orders with total refunds above gross GMV.
- 275 orders have refunds above GMV less discount. Amounts are preserved in full.
- 36 refund postings fall after the last placement date. 4,303 differ from their order on day/night classification.
- 42,000 assignments retained, including 1,666 users without delivered orders. 0 deliveries lack assignments.
- 16 enabled stores and 896 store-nights. 0 have no deliveries.

The raw clock format determines conversion. A trailing Z denotes UTC. Bare app timestamps are already IST. Week 1 begins Monday 3 August 2026. Launch starts Monday 28 September at 00:00 IST. Launch week 1 begins then. Earlier orders have a null launch week.

Join the assignment roster by unique customer_id. Pre-launch membership describes the eventual cohort and does not imply exposure. Zero-order users here have no delivered order anywhere in the study. The audit used all raw events for its inactive-customer check.

Remove the final -R only for linking a refund. Keep the posting date and assign adjustments to the original placement. Orphans remain flagged and unapplied. Sum positive refund amounts per original order. Net GMV equals gross GMV less those refunds. Discounts are separate.

The cost sheet supplies a goods margin fraction of 0.22000000, packaging of INR 7.00 per delivery and INR 2300.00 per enabled store-night. Join rider cost at placement hour IST. Use the full 28 September through 22 November calendar, assuming static store eligibility. Fixed costs stay at store-night grain regardless of volume. No margin or experiment effect is computed.

## Source city spellings

Counts cover all raw rows before filtering. Quotes preserve whitespace. Store city is authoritative. Conflicts compare matched customer and rider cities against that store.

| Source | Store city | Rows | Customer conflicts | Rider conflicts | Missing customer | Missing rider | Missing store |
|---|---|---:|---:|---:|---:|---:|---:|
| `"BLR"` | Bengaluru | 11,501 | 0 | 0 | 28 | 0 | 0 |
| `"Bangalore"` | Bengaluru | 11,578 | 0 | 0 | 31 | 0 | 0 |
| `"Bengaluru"` | Bengaluru | 80,300 | 0 | 0 | 231 | 0 | 0 |
| `"bengaluru "` | Bengaluru | 11,624 | 0 | 0 | 32 | 0 | 0 |
| `"Gurgaon"` | Gurugram | 9,228 | 0 | 0 | 34 | 0 | 0 |
| `"Gurugram"` | Gurugram | 42,640 | 0 | 0 | 120 | 0 | 0 |
| `"gurugram"` | Gurugram | 9,088 | 0 | 0 | 28 | 0 | 0 |
| `"Hyd"` | Hyderabad | 9,035 | 0 | 0 | 28 | 0 | 0 |
| `"Hyderabad"` | Hyderabad | 42,111 | 0 | 0 | 87 | 0 | 0 |
| `"hyderabad "` | Hyderabad | 9,041 | 0 | 0 | 18 | 0 | 0 |
| `"Bombay"` | Mumbai | 15,687 | 0 | 0 | 42 | 0 | 0 |
| `"Mumbai"` | Mumbai | 72,839 | 0 | 0 | 204 | 0 | 0 |
| `"mumbai"` | Mumbai | 15,577 | 0 | 0 | 34 | 0 | 0 |

Unmatched customers on test records are allowed. Non-test dimension gaps and conflicting matched cities block publication.

## Questions for the business team

- Which party funds discounts, and what refund cap applies to discounted orders? The flag is for review and does not change the recorded refund.
- Was the 04:00 to 06:00 IST gap identified in the audit scheduled downtime?
- Did store eligibility change during the study? The release supplies a single flag per store.

## Reproduce and verify

Use the pinned environment from README.md. This run used Python 3.11.4 and DuckDB 2.0.1. Run these commands from the project root.

```powershell
.\.venv\Scripts\python.exe src\clean_data.py
.\.venv\Scripts\python.exe -m pytest -q
```

The pipeline stages and validates all tables before publishing. Parquet files and generated reports use deterministic row ordering. DuckDB files can have different binary layouts. An existing database is retained when its table schemas and rows match the new Parquet data. Open `data/processed/zippto.duckdb` directly or use the corresponding Parquet files. See [the data dictionary](data_dictionary.md) for grain, keys and columns. The [AI judgment log](ai_judgment_log.md) records decisions and corrections separately.

| Dataset | Rows |
|---|---:|
| `fact_orders` | 316,981 |
| `dim_customers` | 42,000 |
| `dim_stores` | 28 |
| `dim_riders` | 240 |
| `dim_experiment` | 42,000 |
| `fact_refunds` | 10,005 |
| `fact_store_nights` | 896 |
| `dim_rider_costs` | 24 |
| `exclusion_log` | 13,263 |

## Raw file integrity

SHA-256 digests agreed before and after execution. The last column compares this run with the saved Phase 1 audit.

| File | SHA-256 | Audit match |
|---|---|---|
| `1797833337810-zippto_night_owl_v1.1 (1)/cost_rider_by_hour.csv` | `4f8ba6517b8b0ee5b9c973fd2251528237cc6de68f49ccd79a35f2b010ec9340` | Yes |
| `1797833337810-zippto_night_owl_v1.1 (1)/cost_sheet.json` | `fc6edd8559a59e517c8d1db386a632f9e3e6b2519b9c3c671a541ebe90a920e7` | Yes |
| `1797833337810-zippto_night_owl_v1.1 (1)/customers.csv` | `27f8a912c85715843d158ba13d9fd1bff4f69c5de262e88b216a5da3da02323a` | Yes |
| `1797833337810-zippto_night_owl_v1.1 (1)/experiment_assignment.csv` | `93f293de82d980d78f0d2a9793a25604db3c3939819ba5575467c3433e50a721` | Yes |
| `1797833337810-zippto_night_owl_v1.1 (1)/orders.csv` | `edc4f4fe34450a0651fdc2e34a60a2aca5d440c7de36e5461391f58b191b643a` | Yes |
| `1797833337810-zippto_night_owl_v1.1 (1)/questions.md` | `182127572eda790da460d73f006decd3d777f2bfa7633bf92853fa56c13bb916` | Yes |
| `1797833337810-zippto_night_owl_v1.1 (1)/README.md` | `a26302af0458a483b89f3dcfd8d970adb097de0d5f43f3168236ec2bae2c2107` | Yes |
| `1797833337810-zippto_night_owl_v1.1 (1)/riders.csv` | `08f1467ad0ae74ebe0b993a83b5646badde1343a4dbf73bbf1af531f36f2bfa9` | Yes |
| `1797833337810-zippto_night_owl_v1.1 (1)/stores.csv` | `1cb786716e2d85a68eefa7f1b2af90df827f821b33f6dbe6423703759534adfc` | Yes |
