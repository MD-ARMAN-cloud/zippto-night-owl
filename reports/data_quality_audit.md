# Zippto Night Owl | Data quality audit

**Scope**  340,249 source rows, six CSVs and three reference files. This is a read-only audit of release v1.1. No business KPIs or cleaned datasets were produced.

## Findings that affect interpretation

- **Repeated IDs.** 3,702 IDs recur. Surplus copies account for 3,702 of 340,249 (1.0880%) raw rows. 1,133 are identical across all columns. Exact-row matching alone misses 2,569. After IST and city normalization, 2,155 groups agree including the source label and 3,702 agree when source is retained only as provenance. 0 groups remain unresolved.
- **Clock interpretation.** Reading all clocks as local would switch day/night for 17,710 of 340,249 (5.2050%) rows and the launch side for 201 of 340,249 (0.0591%). Among distinct non-test placements, at least one copy changes the service window for 16,295 of 325,642 (5.0040%) and the launch side for 188 of 325,642 (0.0577%).
- **Names.** 102,359 of 340,249 (30.0836%) rows differ from the canonical spelling. Unmapped rows total 0. Use store IDs for location and the validated crosswalk in section 06 for labels.
- **Test activity.** 917 of 340,249 (0.2695%) rows carry the test flag. Of 171 placements with discount above GMV, 171 are tests. Non-test placements with this problem total 0. The observed QA customer is C_TEST_QA.
- **Refund checks.** 79 of 10,005 (0.7896%) linked originals appear over-refunded if every copy is summed. With one verified copy per refund ID, 0 exceed gross GMV. **Confirm the refund basis** for 275 of 10,005 (2.7486%) refund IDs above GMV less discount. The cost sheet does not specify who funds promos or the refund cap.
- **Posting lag.** 10,005 of 10,005 (100.0000%) refund IDs post six hours after placement. This changes the day/night label on 4,303 and launch side on 33. Keep 36 postings beyond the order window linked.
- **Experiment.** Treatment fee exceptions on eligible delivered nights total 0 of 15,754 (0.0000%). Control exceptions against the observed INR 25 schedule total 0 of 13,589 (0.0000%). No outcome comparison was made.
- **Operations.** 0 of 896 (0.0000%) enabled store-nights have no non-test delivery. Hours with no placements across the entire release start at 04:00 and 05:00 IST. Confirm service hours before treating a gap as lost records.

**Other failed validity checks**  None detected.

## How to interpret the checks

- A raw row is one CSV record, including copies, cancellations, tests and refund postings. A placement is DELIVERED or CANCELLED. A non-test placement excludes both tests and refunds. IDs in distinct-event checks require a consistent normalized payload. No raw row was removed.
- Percentages use the denominator shown, rounded to six decimals in the CSV. Checks overlap. A zero count with no exposure is not a passed check. Examples are actual IDs. A # number identifies a one-based CSV data record, excluding the header.
- **Duplicate** marks a confirmed repeat. **Alias** and **Format** describe representations. **Risk** measures what an incorrect procedure would change. **Expected** covers supported business behavior or flagged QA activity. **Review** needs a policy or schedule. **Error** indicates a failed validity rule. **Profile** describes the source.
- Dates follow the dataset README and questions.md. The 112-day placement window runs 3 August through 22 November 2026 inclusive. Launch is 28 September 2026 at 00:00 IST. Night is [00:00, 04:00) IST. An app clock has no offset and is interpreted as IST. A Z clock is UTC. IST is Asia/Kolkata (UTC+05:30). Matching instants on cross-source pairs support this interpretation. The naive comparison ignores Z. Any/all show the effect of choosing different copies.
- CSV input is text to preserve evidence. The column table gives audited logical types. Money is decimal INR. Whitespace-only values count as missing. Date-only signup and assignment fields support calendar-day checks, without within-day sequencing.

## Keys and relationships

| Table | Candidate key and join rules |
|---|---|
| orders | Literal order_id identifies an event after replay checks. Keep prefixes. Only for a REFUNDED row, remove the final -R and join to the original order_id. |
| customers | customer_id identifies a customer and links many orders to one signup. |
| stores | store_id identifies a store and supplies city and night_enabled. |
| riders | rider_id identifies a rider. Check the rider city independently of store city. |
| experiment_assignment | customer_id should have one roster row, group and assigned_at date. Left join the customer roster to avoid dropping users without orders. |
| cost_rider_by_hour | hour should be unique from 0 through 23. Join on the placement hour in IST. |

## 01 Files and keys

Paths are relative to data/raw. File hashes were compared before and after the audit.

| Check | Count | Denominator | % | Result | Evidence |
|---|---:|---:|---:|---|---|
| cost_rider_by_hour.csv | 24 | 24 rows | 100.000000 | Profile | 1797833337810-zippto_night_owl_v1.1 (1)/cost_rider_by_hour.csv / 208 bytes / SHA-256 4f8ba6517b8b0ee5b9c973fd2251528237cc6de68f49ccd79a35f2b010ec9340 / hour has 24 distinct non-null values |
| cost_sheet.json | 4 | 4 JSON fields | 100.000000 | Profile | 1797833337810-zippto_night_owl_v1.1 (1)/cost_sheet.json / 324 bytes / SHA-256 fc6edd8559a59e517c8d1db386a632f9e3e6b2519b9c3c671a541ebe90a920e7 |
| customers.csv | 42,000 | 42,000 rows | 100.000000 | Profile | 1797833337810-zippto_night_owl_v1.1 (1)/customers.csv / 1,172,579 bytes / SHA-256 27f8a912c85715843d158ba13d9fd1bff4f69c5de262e88b216a5da3da02323a / customer_id has 42,000 distinct non-null values |
| experiment_assignment.csv | 42,000 | 42,000 rows | 100.000000 | Profile | 1797833337810-zippto_night_owl_v1.1 (1)/experiment_assignment.csv / 1,260,629 bytes / SHA-256 93f293de82d980d78f0d2a9793a25604db3c3939819ba5575467c3433e50a721 / customer_id has 42,000 distinct non-null values |
| orders.csv | 340,249 | 340,249 rows | 100.000000 | Profile | 1797833337810-zippto_night_owl_v1.1 (1)/orders.csv / 36,922,116 bytes / SHA-256 edc4f4fe34450a0651fdc2e34a60a2aca5d440c7de36e5461391f58b191b643a / order_id has 336,547 distinct non-null values |
| questions.md | 22 | 22 lines | 100.000000 | Profile | 1797833337810-zippto_night_owl_v1.1 (1)/questions.md / 1,811 bytes / SHA-256 182127572eda790da460d73f006decd3d777f2bfa7633bf92853fa56c13bb916 |
| README.md | 11 | 11 lines | 100.000000 | Profile | 1797833337810-zippto_night_owl_v1.1 (1)/README.md / 810 bytes / SHA-256 a26302af0458a483b89f3dcfd8d970adb097de0d5f43f3168236ec2bae2c2107 |
| riders.csv | 240 | 240 rows | 100.000000 | Profile | 1797833337810-zippto_night_owl_v1.1 (1)/riders.csv / 4,094 bytes / SHA-256 08f1467ad0ae74ebe0b993a83b5646badde1343a4dbf73bbf1af531f36f2bfa9 / rider_id has 240 distinct non-null values |
| stores.csv | 28 | 28 rows | 100.000000 | Profile | 1797833337810-zippto_night_owl_v1.1 (1)/stores.csv / 628 bytes / SHA-256 1cb786716e2d85a68eefa7f1b2af90df827f821b33f6dbe6423703759534adfc / store_id has 28 distinct non-null values |
| customers.customer_id null, blank or repeated | 0 | 42,000 rows | 0.000000 | Pass | - |
| customers exact surplus copies | 0 | 42,000 rows | 0.000000 | Pass | - |
| stores.store_id null, blank or repeated | 0 | 28 rows | 0.000000 | Pass | - |
| stores exact surplus copies | 0 | 28 rows | 0.000000 | Pass | - |
| riders.rider_id null, blank or repeated | 0 | 240 rows | 0.000000 | Pass | - |
| riders exact surplus copies | 0 | 240 rows | 0.000000 | Pass | - |
| experiment_assignment.customer_id null, blank or repeated | 0 | 42,000 rows | 0.000000 | Pass | - |
| experiment_assignment exact surplus copies | 0 | 42,000 rows | 0.000000 | Pass | - |
| cost_rider_by_hour.hour null, blank or repeated | 0 | 24 rows | 0.000000 | Pass | - |
| cost_rider_by_hour exact surplus copies | 0 | 24 rows | 0.000000 | Pass | - |

## 02 Column types and missing values

Counts here measure missing fields. An empty promo and a missing duration on an undelivered event can be valid.

| Check | Count | Denominator | % | Result | Evidence |
|---|---:|---:|---:|---|---|
| orders.order_id / VARCHAR | 0 | 340,249 rows | 0.000000 | Pass | - |
| orders.customer_id / VARCHAR | 0 | 340,249 rows | 0.000000 | Pass | - |
| orders.store_id / VARCHAR | 0 | 340,249 rows | 0.000000 | Pass | - |
| orders.rider_id / VARCHAR | 0 | 340,249 rows | 0.000000 | Pass | - |
| orders.city / VARCHAR | 0 | 340,249 rows | 0.000000 | Pass | - |
| orders.created_at / UTC or IST timestamp | 0 | 340,249 rows | 0.000000 | Pass | - |
| orders.source_system / VARCHAR | 0 | 340,249 rows | 0.000000 | Pass | - |
| orders.status / VARCHAR | 0 | 340,249 rows | 0.000000 | Pass | - |
| orders.gmv / DECIMAL(18,2) | 0 | 340,249 rows | 0.000000 | Pass | - |
| orders.discount / DECIMAL(18,2) | 0 | 340,249 rows | 0.000000 | Pass | - |
| orders.delivery_fee / DECIMAL(18,2) | 0 | 340,249 rows | 0.000000 | Pass | - |
| orders.promo_code / VARCHAR | 280,899 | 340,249 rows | 82.556892 | Expected (1) | O0000000 #64191 / O0000002 #8119 |
| orders.promised_minutes / INTEGER | 0 | 340,249 rows | 0.000000 | Pass | - |
| orders.delivered_minutes / DOUBLE | 18,921 | 340,249 rows | 5.560927 | Expected (1) | O0000008-R #152018 / O0000018 #200222 |
| orders.is_test / BOOLEAN | 0 | 340,249 rows | 0.000000 | Pass | - |
| customers.customer_id / VARCHAR | 0 | 42,000 rows | 0.000000 | Pass | - |
| customers.city / VARCHAR | 0 | 42,000 rows | 0.000000 | Pass | - |
| customers.signup_date / DATE | 0 | 42,000 rows | 0.000000 | Pass | - |
| stores.store_id / VARCHAR | 0 | 28 rows | 0.000000 | Pass | - |
| stores.city / VARCHAR | 0 | 28 rows | 0.000000 | Pass | - |
| stores.night_enabled / BOOLEAN | 0 | 28 rows | 0.000000 | Pass | - |
| riders.rider_id / VARCHAR | 0 | 240 rows | 0.000000 | Pass | - |
| riders.city / VARCHAR | 0 | 240 rows | 0.000000 | Pass | - |
| experiment_assignment.customer_id / VARCHAR | 0 | 42,000 rows | 0.000000 | Pass | - |
| experiment_assignment.experiment_group / VARCHAR | 0 | 42,000 rows | 0.000000 | Pass | - |
| experiment_assignment.assigned_at / DATE | 0 | 42,000 rows | 0.000000 | Pass | - |
| cost_rider_by_hour.hour / INTEGER | 0 | 24 rows | 0.000000 | Pass | - |
| cost_rider_by_hour.rider_cost_per_order / DECIMAL(18,2) | 0 | 24 rows | 0.000000 | Pass | - |

**Impact and recommended action**

1. Blank means no promo or no completed delivery. See conditional checks. Preserve nulls. Test requiredness by status or discount.

## 03 Format, integrity and references

| Check | Count | Denominator | % | Result | Evidence |
|---|---:|---:|---:|---|---|
| Unknown or missing status | 0 | 340,249 rows | 0.000000 | Pass | - |
| Invalid test flag | 0 | 340,249 rows | 0.000000 | Pass | - |
| Unexpected ID shape, status suffix or test prefix | 0 | 340,249 rows | 0.000000 | Pass | - |
| Invalid signup date | 0 | 42,000 rows | 0.000000 | Pass | - |
| Invalid store flag | 0 | 28 rows | 0.000000 | Pass | - |
| Malformed or missing money / more than two decimals | 0 | 340,249 rows | 0.000000 | Pass | - |
| Non-numeric or non-finite minutes / non-integer promise | 0 | 340,249 rows | 0.000000 | Pass | - |
| Unmatched store ID, including tests | 0 | 340,249 rows | 0.000000 | Pass | - |
| Unmatched rider ID, including tests | 0 | 340,249 rows | 0.000000 | Pass | - |
| Unmatched customer ID, including tests | 917 | 340,249 rows | 0.269509 | Expected (1) | C_TEST_QA / T0000158 / C_TEST_QA / T0001675 |
| Unresolved customer, store or rider outside tests | 0 | 339,332 rows | 0.000000 | Pass | - |
| Customers without any event | 1,598 | 42,000 customers | 3.804762 | Expected (2) | C000060 / C000092 |

**Impact and recommended action**

1. Inner joins can silently drop source records. Separate tests first. Investigate unresolved production IDs.
2. Incorrect cohort membership or billing can bias the experiment. Keep assigned users even if they placed no orders.

## 04 Duplicate IDs and exact copies

Exact, city only, clock/source only and all three differences partition the pairs. Separate counts of timestamp, city and source changes overlap. Original strings are compared on every other field. The lowest record number is used only for ID-level checks after agreement.

| Check | Count | Denominator | % | Result | Evidence |
|---|---:|---:|---:|---|---|
| Distinct literal event IDs | 336,547 | 340,249 rows | 98.911973 | Profile | Includes test and refund IDs. |
| IDs appearing more than once | 3,702 | 336,547 IDs | 1.099995 | Duplicate (1) | O0000129 #86887 2026-08-03 07:09:24 app [mumbai] vs #162195 2026-08-03T01:39:24Z legacy_pos [Mumbai] / O0000131 #138345 2026-08-07T00:51:08Z legacy_pos [Gurugram] vs #226240 2026-08-07 06:21:08 app [Gurugram] |
| All rows sharing a repeated ID | 7,404 | 340,249 rows | 2.176053 | Duplicate (1) | O0000129 #86887 2026-08-03 07:09:24 app [mumbai] vs #162195 2026-08-03T01:39:24Z legacy_pos [Mumbai] / O0000131 #138345 2026-08-07T00:51:08Z legacy_pos [Gurugram] vs #226240 2026-08-07 06:21:08 app [Gurugram] |
| Surplus rows beyond one per literal ID | 3,702 | 340,249 rows | 1.088027 | Duplicate (1) | O0000129 #86887 2026-08-03 07:09:24 app [mumbai] vs #162195 2026-08-03T01:39:24Z legacy_pos [Mumbai] / O0000131 #138345 2026-08-07T00:51:08Z legacy_pos [Gurugram] vs #226240 2026-08-07 06:21:08 app [Gurugram] |
| Exact surplus copies across all 15 fields | 1,133 | 340,249 rows | 0.332991 | Duplicate (1) | O0000987 #43055 2026-08-05 20:18:58 app [Hyderabad] vs #157415 2026-08-05 20:18:58 app [Hyderabad] / O0001063 #63376 2026-08-03T14:53:50Z legacy_pos [Mumbai] vs #265421 2026-08-03T14:53:50Z legacy_pos [Mumbai] |
| Additional non-identical copies | 2,569 | 340,249 rows | 0.755035 | Duplicate (1) | O0000129 #86887 2026-08-03 07:09:24 app [mumbai] vs #162195 2026-08-03T01:39:24Z legacy_pos [Mumbai] / O0000131 #138345 2026-08-07T00:51:08Z legacy_pos [Gurugram] vs #226240 2026-08-07 06:21:08 app [Gurugram] |
| All rows in exact-copy groups | 2,266 | 340,249 rows | 0.665983 | Duplicate (1) | O0000987 / O0001063 |
| Repeated non-test placement IDs | 3,562 | 325,642 placement IDs | 1.093839 | Duplicate (1) | O0000129 / O0000131 |
| IDs appearing exactly twice | 3,702 | 3,702 repeated IDs | 100.000000 | Duplicate (1) | O0000129 #86887 2026-08-03 07:09:24 app [mumbai] vs #162195 2026-08-03T01:39:24Z legacy_pos [Mumbai] / O0000131 #138345 2026-08-07T00:51:08Z legacy_pos [Gurugram] vs #226240 2026-08-07 06:21:08 app [Gurugram] |
| Entirely identical repeated IDs | 1,133 | 3,702 repeated IDs | 30.605078 | Duplicate (1) | O0000987 #43055 2026-08-05 20:18:58 app [Hyderabad] vs #157415 2026-08-05 20:18:58 app [Hyderabad] / O0001063 #63376 2026-08-03T14:53:50Z legacy_pos [Mumbai] vs #265421 2026-08-03T14:53:50Z legacy_pos [Mumbai] |
| Different timestamp text | 1,547 | 3,702 repeated IDs | 41.788223 | Duplicate (1) | O0000129 #86887 2026-08-03 07:09:24 app [mumbai] vs #162195 2026-08-03T01:39:24Z legacy_pos [Mumbai] / O0000131 #138345 2026-08-07T00:51:08Z legacy_pos [Gurugram] vs #226240 2026-08-07 06:21:08 app [Gurugram] |
| Different source systems | 1,547 | 3,702 repeated IDs | 41.788223 | Duplicate (1) | O0000129 #86887 2026-08-03 07:09:24 app [mumbai] vs #162195 2026-08-03T01:39:24Z legacy_pos [Mumbai] / O0000131 #138345 2026-08-07T00:51:08Z legacy_pos [Gurugram] vs #226240 2026-08-07 06:21:08 app [Gurugram] |
| Different literal city names | 1,794 | 3,702 repeated IDs | 48.460292 | Duplicate (1) | O0000129 #86887 2026-08-03 07:09:24 app [mumbai] vs #162195 2026-08-03T01:39:24Z legacy_pos [Mumbai] / O0000438 #152011 2026-08-06 12:10:45 app [gurugram] vs #177832 2026-08-06T06:40:45Z legacy_pos [Gurugram] |
| City only, same timestamp and source | 1,022 | 3,702 repeated IDs | 27.606699 | Duplicate (1) | O0001556 #45972 2026-08-04T12:57:01Z legacy_pos [hyderabad ] vs #260780 2026-08-04T12:57:01Z legacy_pos [Hyderabad] / O0001690 #68204 2026-08-06T12:00:09Z legacy_pos [Bangalore] vs #228118 2026-08-06T12:00:09Z legacy_pos [Bengaluru] |
| Timestamp and source only, same city | 775 | 3,702 repeated IDs | 20.934630 | Duplicate (1) | O0000131 #138345 2026-08-07T00:51:08Z legacy_pos [Gurugram] vs #226240 2026-08-07 06:21:08 app [Gurugram] / O0000206 #49001 2026-08-04 13:51:29 app [Bengaluru] vs #185623 2026-08-04T08:21:29Z legacy_pos [Bengaluru] |
| Timestamp, source and city differ | 772 | 3,702 repeated IDs | 20.853593 | Duplicate (1) | O0000129 #86887 2026-08-03 07:09:24 app [mumbai] vs #162195 2026-08-03T01:39:24Z legacy_pos [Mumbai] / O0000438 #152011 2026-08-06 12:10:45 app [gurugram] vs #177832 2026-08-06T06:40:45Z legacy_pos [Gurugram] |
| Identical after IST and city, retaining source | 2,155 | 3,702 repeated IDs | 58.211777 | Duplicate (1) | O0000987 #43055 2026-08-05 20:18:58 app [Hyderabad] vs #157415 2026-08-05 20:18:58 app [Hyderabad] / O0001063 #63376 2026-08-03T14:53:50Z legacy_pos [Mumbai] vs #265421 2026-08-03T14:53:50Z legacy_pos [Mumbai] |
| Identical business fields, excluding source | 3,702 | 3,702 repeated IDs | 100.000000 | Duplicate (1) | O0000129 #86887 2026-08-03 07:09:24 app [mumbai] vs #162195 2026-08-03T01:39:24Z legacy_pos [Mumbai] / O0000131 #138345 2026-08-07T00:51:08Z legacy_pos [Gurugram] vs #226240 2026-08-07 06:21:08 app [Gurugram] |
| Disagreeing IST instants | 0 | 3,702 repeated IDs | 0.000000 | Pass | - |
| Conflicting statuses | 0 | 3,702 repeated IDs | 0.000000 | Pass | - |
| Unresolved or conflicting business payloads | 0 | 3,702 repeated IDs | 0.000000 | Pass | - |
| DELIVERED surplus copies | 3,477 | 321,328 status rows | 1.082072 | Duplicate (1) | O0000129 #162195 / O0000131 #226240 |
| CANCELLED surplus copies | 102 | 8,793 status rows | 1.160014 | Duplicate (1) | O0003876 #259265 / O0007078 #237751 |
| REFUNDED surplus copies | 123 | 10,128 status rows | 1.214455 | Duplicate (1) | O0013109-R #104519 / O0013754-R #225797 |

**Impact and recommended action**

1. Replays can double count orders, fees or refunds. Compare normalized payloads, retain provenance and count one verified event per ID downstream.

## 05 Timestamps and window sensitivity

All ranges marked IST are converted. UTC and IST rows are counted before replay or status checks.

| Check | Count | Denominator | % | Result | Evidence |
|---|---:|---:|---:|---|---|
| IST / app / YYYY-MM-DD HH:MM:SS | 238,025 | 340,249 raw rows | 69.956120 | Format (1) | 2026-08-03 06:00:31 to 2026-11-23 04:33:26<br>IST range 2026-08-03 06:00:31 to 2026-11-23 04:33:26 |
| UTC / legacy_pos / YYYY-MM-DDTHH:MM:SSZ | 102,224 | 340,249 raw rows | 30.043880 | Format (1) | 2026-08-03T00:30:34Z to 2026-11-22T23:33:47Z<br>IST range 2026-08-03 06:00:34 to 2026-11-23 05:03:47 |
| Unparsed timestamp | 0 | 340,249 rows | 0.000000 | Pass | - |
| Unexpected source and timestamp pairing | 0 | 340,249 rows | 0.000000 | Pass | - |
| All events / night/day changes | 17,710 | 340,249 raw rows | 5.205012 | Risk (1) | O0000008-R #152018 2026-08-08T20:20:14Z -> 2026-08-09 01:50:14 IST / O0000056 #339785 2026-08-03T03:28:38Z -> 2026-08-03 08:58:38 IST<br>IST range 2026-08-03 06:00:31 to 2026-11-23 05:03:47 |
| All events / launch side changes | 201 | 340,249 raw rows | 0.059074 | Risk (1) | O0128686-R #108996 2026-09-27T20:04:53Z -> 2026-09-28 01:34:53 IST / O0129043-R #277491 2026-09-27T18:53:40Z -> 2026-09-28 00:23:40 IST |
| All placements including tests / night/day changes | 16,388 | 330,121 raw rows | 4.964240 | Risk (1) | O0000056 #339785 2026-08-03T03:28:38Z -> 2026-08-03 08:58:38 IST / O0000063 #135463 2026-08-05T01:58:45Z -> 2026-08-05 07:28:45 IST<br>IST range 2026-08-03 06:00:31 to 2026-11-22 23:59:33 |
| All placements including tests / launch side changes | 189 | 330,121 raw rows | 0.057252 | Risk (1) | O0165448 #249614 2026-09-27T20:35:57Z -> 2026-09-28 02:05:57 IST / O0165462 #2684 2026-09-27T21:24:16Z -> 2026-09-28 02:54:16 IST |
| Non-test placements / night/day changes | 16,346 | 329,204 raw rows | 4.965310 | Risk (1) | O0000056 #339785 2026-08-03T03:28:38Z -> 2026-08-03 08:58:38 IST / O0000063 #135463 2026-08-05T01:58:45Z -> 2026-08-05 07:28:45 IST<br>IST range 2026-08-03 06:00:31 to 2026-11-22 23:59:33 |
| Non-test placements / launch side changes | 188 | 329,204 raw rows | 0.057107 | Risk (1) | O0165448 #249614 2026-09-27T20:35:57Z -> 2026-09-28 02:05:57 IST / O0165462 #2684 2026-09-27T21:24:16Z -> 2026-09-28 02:54:16 IST |
| Non-test delivered rows / night/day changes | 15,779 | 320,442 raw rows | 4.924136 | Risk (1) | O0000056 #339785 2026-08-03T03:28:38Z -> 2026-08-03 08:58:38 IST / O0000063 #135463 2026-08-05T01:58:45Z -> 2026-08-05 07:28:45 IST<br>IST range 2026-08-03 06:00:31 to 2026-11-22 23:59:33 |
| Non-test delivered rows / launch side changes | 172 | 320,442 raw rows | 0.053676 | Risk (1) | O0165448 #249614 2026-09-27T20:35:57Z -> 2026-09-28 02:05:57 IST / O0165462 #2684 2026-09-27T21:24:16Z -> 2026-09-28 02:54:16 IST |
| Refund postings / night/day changes | 1,322 | 10,128 raw rows | 13.052923 | Risk (1) | O0000008-R #152018 2026-08-08T20:20:14Z -> 2026-08-09 01:50:14 IST / O0000077-R #336214 2026-08-08T18:57:17Z -> 2026-08-09 00:27:17 IST<br>IST range 2026-08-03 13:11:41 to 2026-11-23 05:03:47 |
| Refund postings / launch side changes | 12 | 10,128 raw rows | 0.118483 | Risk (1) | O0128686-R #108996 2026-09-27T20:04:53Z -> 2026-09-28 01:34:53 IST / O0129043-R #277491 2026-09-27T18:53:40Z -> 2026-09-28 00:23:40 IST |
| Naive night becomes IST day | 7,504 | 340,249 rows | 2.205444 | Risk (1) | O0000056 #339785 2026-08-03T03:28:38Z -> 2026-08-03 08:58:38 IST / O0000063 #135463 2026-08-05T01:58:45Z -> 2026-08-05 07:28:45 IST |
| Naive day becomes IST night | 10,206 | 340,249 rows | 2.999568 | Risk (1) | O0000008-R #152018 2026-08-08T20:20:14Z -> 2026-08-09 01:50:14 IST / O0000077-R #336214 2026-08-08T18:57:17Z -> 2026-08-09 00:27:17 IST |
| Calendar date changes | 10,423 | 340,249 rows | 3.063345 | Risk (1) | O0000008-R #152018 2026-08-08T20:20:14Z -> 2026-08-09 01:50:14 IST / O0000077-R #336214 2026-08-08T18:57:17Z -> 2026-08-09 00:27:17 IST |
| Pre-launch becomes post-launch | 201 | 340,249 rows | 0.059074 | Risk (1) | O0128686-R #108996 2026-09-27T20:04:53Z -> 2026-09-28 01:34:53 IST / O0129043-R #277491 2026-09-27T18:53:40Z -> 2026-09-28 00:23:40 IST |
| Post-launch becomes pre-launch | 0 | 340,249 rows | 0.000000 | Pass | - |
| Both launch and day/night change | 200 | 340,249 rows | 0.058780 | Risk (1) | O0128686-R #108996 2026-09-27T20:04:53Z -> 2026-09-28 01:34:53 IST / O0129043-R #277491 2026-09-27T18:53:40Z -> 2026-09-28 00:23:40 IST |
| Non-test placements / any copies shift day/night | 16,295 | 325,642 placement IDs | 5.003961 | Risk (1) | O0000056 / O0000063 |
| Non-test placements / all copies shift day/night | 16,043 | 325,642 placement IDs | 4.926576 | Risk (1) | O0000056 / O0000063 |
| Non-test placements / any copies shift launch side | 188 | 325,642 placement IDs | 0.057732 | Risk (1) | O0165448 / O0165462 |
| Non-test placements / all copies shift launch side | 187 | 325,642 placement IDs | 0.057425 | Risk (1) | O0165448 / O0165462 |

**Impact and recommended action**

1. Using the displayed clock can put orders in the wrong service or launch window. Parse Z as UTC and convert to Asia/Kolkata before deriving dates, hours or eligibility.

## 06 City crosswalk and dimension agreement

Quoted names retain trailing spaces. Trim and lowercase before alias lookup. Use the store city to validate the mapping. A missing customer match is distinct from a conflicting city.

| Check | Count | Denominator | % | Result | Evidence |
|---|---:|---:|---:|---|---|
| "BLR" -> Bengaluru | 11,501 | 340,249 raw rows | 3.380172 | Alias (1) | O0000039<br>Matching rows by ID: store 11,501, customer 11,473, rider 11,501. Unmatched customer 28. |
| "Bangalore" -> Bengaluru | 11,578 | 340,249 raw rows | 3.402802 | Alias (1) | O0000012<br>Matching rows by ID: store 11,578, customer 11,547, rider 11,578. Unmatched customer 31. |
| "Bengaluru" -> Bengaluru | 80,300 | 340,249 raw rows | 23.600363 | Profile | O0000011<br>Matching rows by ID: store 80,300, customer 80,069, rider 80,300. Unmatched customer 231. |
| "bengaluru " -> Bengaluru | 11,624 | 340,249 raw rows | 3.416322 | Alias (1) | O0000038<br>Matching rows by ID: store 11,624, customer 11,592, rider 11,624. Unmatched customer 32. |
| "Gurgaon" -> Gurugram | 9,228 | 340,249 raw rows | 2.712131 | Alias (1) | O0000031<br>Matching rows by ID: store 9,228, customer 9,194, rider 9,228. Unmatched customer 34. |
| "Gurugram" -> Gurugram | 42,640 | 340,249 raw rows | 12.531999 | Profile | O0000022<br>Matching rows by ID: store 42,640, customer 42,520, rider 42,640. Unmatched customer 120. |
| "gurugram" -> Gurugram | 9,088 | 340,249 raw rows | 2.670985 | Alias (1) | O0000019<br>Matching rows by ID: store 9,088, customer 9,060, rider 9,088. Unmatched customer 28. |
| "Hyd" -> Hyderabad | 9,035 | 340,249 raw rows | 2.655408 | Alias (1) | O0000002<br>Matching rows by ID: store 9,035, customer 9,007, rider 9,035. Unmatched customer 28. |
| "Hyderabad" -> Hyderabad | 42,111 | 340,249 raw rows | 12.376524 | Profile | O0000004<br>Matching rows by ID: store 42,111, customer 42,024, rider 42,111. Unmatched customer 87. |
| "hyderabad " -> Hyderabad | 9,041 | 340,249 raw rows | 2.657172 | Alias (1) | O0000003<br>Matching rows by ID: store 9,041, customer 9,023, rider 9,041. Unmatched customer 18. |
| "Bombay" -> Mumbai | 15,687 | 340,249 raw rows | 4.610447 | Alias (1) | O0000036<br>Matching rows by ID: store 15,687, customer 15,645, rider 15,687. Unmatched customer 42. |
| "Mumbai" -> Mumbai | 72,839 | 340,249 raw rows | 21.407557 | Profile | O0000000<br>Matching rows by ID: store 72,839, customer 72,635, rider 72,839. Unmatched customer 204. |
| "mumbai" -> Mumbai | 15,577 | 340,249 raw rows | 4.578118 | Alias (1) | O0000001<br>Matching rows by ID: store 15,577, customer 15,543, rider 15,577. Unmatched customer 34. |
| City differs from canonical label | 102,359 | 340,249 rows | 30.083556 | Alias (1) | O0000001 [mumbai] -> Mumbai / O0000002 [Hyd] -> Hyderabad |
| City has surrounding whitespace | 20,665 | 340,249 rows | 6.073493 | Alias (1) | O0000003 [hyderabad ] / O0000008-R [hyderabad ] |
| Unmapped city | 0 | 340,249 rows | 0.000000 | Pass | - |
| stores / Bengaluru | 7 | 28 stores | 25.000000 | Profile | - |
| stores / Gurugram | 7 | 28 stores | 25.000000 | Profile | - |
| stores / Hyderabad | 7 | 28 stores | 25.000000 | Profile | - |
| stores / Mumbai | 7 | 28 stores | 25.000000 | Profile | - |
| Canonical mismatch against matched stores | 0 | 340,249 matched rows | 0.000000 | Pass | - |
| customers / Bengaluru | 14,374 | 42,000 customers | 34.223810 | Profile | - |
| customers / Gurugram | 7,527 | 42,000 customers | 17.921429 | Profile | - |
| customers / Hyderabad | 7,458 | 42,000 customers | 17.757143 | Profile | - |
| customers / Mumbai | 12,641 | 42,000 customers | 30.097619 | Profile | - |
| Canonical mismatch against matched customers | 0 | 339,332 matched rows | 0.000000 | Pass | - |
| riders / Bengaluru | 60 | 240 riders | 25.000000 | Profile | - |
| riders / Gurugram | 60 | 240 riders | 25.000000 | Profile | - |
| riders / Hyderabad | 60 | 240 riders | 25.000000 | Profile | - |
| riders / Mumbai | 60 | 240 riders | 25.000000 | Profile | - |
| Canonical mismatch against matched riders | 0 | 340,249 matched rows | 0.000000 | Pass | - |

**Impact and recommended action**

1. Literal matching splits cities and can drop facts from joins. Trim, lowercase and use the validated alias table. Check against the store by ID.

## 07 Status and test flags

Test counts by status are percentages of each raw status. ID counts use the distinct test population.

| Check | Count | Denominator | % | Result | Evidence |
|---|---:|---:|---:|---|---|
| DELIVERED rows | 321,328 | 340,249 rows | 94.439073 | Profile | O0000000 #64191 / O0000001 #32960 |
| Test rows / DELIVERED | 886 | 321,328 status rows | 0.275731 | Expected (1) | T0000158 #134246 / T0001675 #167629 |
| Test IDs / DELIVERED | 870 | 900 test IDs | 96.666667 | Expected (1) | T0000158 / T0001675 |
| CANCELLED rows | 8,793 | 340,249 rows | 2.584284 | Profile | O0000018 #200222 / O0000116 #227818 |
| Test rows / CANCELLED | 31 | 8,793 status rows | 0.352553 | Expected (1) | T0026844 #62482 / T0054771 #118173 |
| Test IDs / CANCELLED | 30 | 900 test IDs | 3.333333 | Expected (1) | T0026844 / T0054771 |
| REFUNDED rows | 10,128 | 340,249 rows | 2.976644 | Profile | O0000008-R #152018 / O0000020-R #272059 |
| Test rows / REFUNDED | 0 | 10,128 status rows | 0.000000 | Pass | - |
| Test IDs / REFUNDED | 0 | 900 test IDs | 0.000000 | Pass | - |
| Flagged tests | 917 | 340,249 rows | 0.269509 | Expected (1) | T0000158 #134246 / T0001675 #167629 |
| Flag differs from observed QA customer rule | 0 | 340,249 rows | 0.000000 | Pass | - |
| Test ID matches a production ID after T to O substitution | 900 | 900 test IDs | 100.000000 | Expected (2) | T0000158 / T0001675 |

**Impact and recommended action**

1. Including these records can distort delivery counts and cash flows. Keep the source intact. Exclude flagged tests before analysis.
2. Dropping ID prefixes merges tests with real orders. Preserve complete string IDs.

## 08 Refund integrity

Refund amounts are negative. Compare their absolute values to positive original GMV. Check both individual IDs and cumulative adjustments by base ID. The raw sum deliberately includes replays.

| Check | Count | Denominator | % | Result | Evidence |
|---|---:|---:|---:|---|---|
| Refunds with a valid -R base | 10,128 | 10,128 rows | 100.000000 | Profile | O0000008-R -> O0000008 / O0000020-R -> O0000020 |
| Raw refund has no original placement | 0 | 10,128 rows | 0.000000 | Pass | - |
| Refund IDs repeated in source | 123 | 10,005 refund IDs | 1.229385 | Duplicate (1) | O0013109-R -178.48 vs O0013109 324.51 / O0013754-R -267.86 vs O0013754 388.21 |
| Individual raw refund exceeds original GMV | 0 | 10,128 linked raw refunds | 0.000000 | Pass | - |
| No unambiguous original | 0 | 10,005 refund IDs | 0.000000 | Pass | - |
| Original not delivered or is a test | 0 | 10,005 refund IDs | 0.000000 | Pass | - |
| Customer, store, city or rider mismatch | 0 | 10,005 refund IDs | 0.000000 | Pass | - |
| Non-negative refund amount | 0 | 10,005 refund IDs | 0.000000 | Pass | - |
| Refund at or before placement | 0 | 10,005 refund IDs | 0.000000 | Pass | - |
| Individual refund exceeds gross GMV | 0 | 10,005 refund IDs | 0.000000 | Pass | - |
| Full refund equals GMV | 66 | 10,005 refund IDs | 0.659670 | Expected (2) | O0016233-R -445.54 vs O0016233 445.54 discount 66.83 / O0019777-R -269.52 vs O0019777 269.52 discount 0.00 |
| Partial refund below GMV | 9,939 | 10,005 refund IDs | 99.340330 | Expected (2) | O0000008-R -213.43 vs O0000008 270.16 discount 40.52 / O0000020-R -75.99 vs O0000020 379.97 discount 0.00 |
| Refund exceeds GMV less discount | 275 | 10,005 refund IDs | 2.748626 | Review (2) | O0002291-R -628.02 vs O0002291 654.19 discount 75.00 / O0004004-R -720.91 vs O0004004 750.95 discount 75.00 |
| Refund posts exactly six hours later | 10,005 | 10,005 refund IDs | 100.000000 | Expected (3) | O0000008-R 2026-08-08 19:50:14 -> 2026-08-09 01:50:14 / O0000020-R 2026-08-04 21:03:28 -> 2026-08-05 03:03:28 |
| Posting and placement differ on night/day | 4,303 | 10,005 refund IDs | 43.008496 | Expected (3) | O0000008-R 2026-08-08 19:50:14 -> 2026-08-09 01:50:14 / O0000020-R 2026-08-04 21:03:28 -> 2026-08-05 03:03:28 |
| Posting and placement differ on launch side | 33 | 10,005 refund IDs | 0.329835 | Expected (3) | O0128641-R 2026-09-27 22:35:55 -> 2026-09-28 04:35:55 / O0128686-R 2026-09-27 19:34:53 -> 2026-09-28 01:34:53 |
| Posted after the 16-week placement window | 36 | 10,005 refund IDs | 0.359820 | Expected (3) | O0303760-R 2026-11-22 22:24:24 -> 2026-11-23 04:24:24 / O0304417-R 2026-11-22 20:53:11 -> 2026-11-23 02:53:11 |
| More than one distinct refund ID per base | 0 | 10,005 linked originals | 0.000000 | Pass | - |
| Summed distinct refunds exceed GMV | 0 | 10,005 linked originals | 0.000000 | Pass | - |
| Raw refund sum exceeds GMV before replay check | 79 | 10,005 linked originals | 0.789605 | Risk (4) | O0013109 GMV 324.51 raw 356.96 verified 178.48 / O0013754 GMV 388.21 raw 535.72 verified 267.86 |

**Impact and recommended action**

1. Replays can double count orders, fees or refunds. Compare normalized payloads, retain provenance and count one verified event per ID downstream.
2. Using the wrong refund basis can misstate returns. Reconcile gross vs paid amount and promo funding with finance. Do not cap or discard valid adjustments.
3. Using the refund as a purchase can shift the launch cohort or service window. Join via the base ID. Attribute to the original order and retain posting time separately.
4. Repeated refunds can create apparent over-refunds. Compare normalized payloads, retain provenance and count one verified event per ID downstream.

## 09 Money, promotions and fees

Compare discounts to GMV on placements only. Negative refund rows do not have a discountable basket. The fee and promo patterns are empirical screens, not published tariffs.

| Check | Count | Denominator | % | Result | Evidence |
|---|---:|---:|---:|---|---|
| Negative GMV, all events | 10,128 | 340,249 rows | 2.976644 | Expected (1) | O0000008-R GMV -213.43 discount 0.00 / O0000020-R GMV -75.99 discount 0.00 |
| Negative placement GMV | 0 | 330,121 rows | 0.000000 | Pass | - |
| Zero GMV | 0 | 340,249 rows | 0.000000 | Pass | - |
| Negative discounts | 0 | 340,249 rows | 0.000000 | Pass | - |
| Discount above placement GMV | 171 | 330,121 rows | 0.051799 | Expected (2) | T0010936 GMV 1.00 discount 71.23 / T0014378 GMV 1.00 discount 28.30 |
| Test discount above GMV | 171 | 917 rows | 18.647764 | Expected (2) | T0010936 GMV 1.00 discount 71.23 / T0014378 GMV 1.00 discount 28.30 |
| Non-test discount above GMV | 0 | 329,204 rows | 0.000000 | Pass | - |
| Refund with nonzero discount or fee | 0 | 10,128 rows | 0.000000 | Pass | - |
| Discount without promo | 0 | 330,121 rows | 0.000000 | Pass | - |
| Promo without discount | 0 | 330,121 rows | 0.000000 | Pass | - |
| Unexpected promo or inconsistent time band | 0 | 59,350 rows | 0.000000 | Pass | - |
| Negative fee | 0 | 340,249 rows | 0.000000 | Pass | - |
| Fee outside observed values of 0, 15, 25 | 0 | 340,249 rows | 0.000000 | Pass | - |
| Fee inconsistent with observed day/night schedule | 0 | 330,121 rows | 0.000000 | Pass | - |
| Fee INR 0.00 including refunds and tests | 26,806 | 340,249 rows | 7.878348 | Profile | O0000008-R |
| Fee INR 15.00 including refunds and tests | 299,102 | 340,249 rows | 87.906798 | Profile | O0000000 |
| Fee INR 25.00 including refunds and tests | 14,341 | 340,249 rows | 4.214854 | Profile | O0165438 |

**Impact and recommended action**

1. Refunds are negative adjustments. Treating them as purchases distorts totals. Join via the base ID. Attribute to the original order and retain posting time separately.
2. These rows can misstate discounts or customer charges. Keep the source intact. Exclude flagged tests before analysis.

## 10 Cost coverage

The JSON checks compare with the values supplied in v1.1. Rider rates must be unique, positive and usable for each hour.

| Check | Count | Denominator | % | Result | Evidence |
|---|---:|---:|---:|---|---|
| gross_margin_on_goods missing or differs from v1.1 | 0 | 1 fields | 0.000000 | Pass | gross_margin_on_goods = 0.22<br>JSON number / expected 0.22 |
| packaging_cost_per_order missing or differs from v1.1 | 0 | 1 fields | 0.000000 | Pass | packaging_cost_per_order = 7.0<br>JSON number / expected 7 |
| night_store_cost_per_store_per_night_inr missing or differs from v1.1 | 0 | 1 fields | 0.000000 | Pass | night_store_cost_per_store_per_night_inr = 2300.0<br>JSON number / expected 2300 |
| cost_sheet.json notes | 1 | 1 string fields | 100.000000 | Profile | Net revenue = 22% of (GMV - discount) + delivery fee. Night store cost applies to night-enabled stores for every night (00:00-04:00 IST) since launch, spread over that store-night's orders. |
| Invalid hour or missing/nonpositive rider rate | 0 | 24 rows | 0.000000 | Pass | - |
| Missing, repeated or unusable rider hour | 0 | 24 hours | 0.000000 | Pass | - |
| Placements missing a valid IST rider mapping | 0 | 330,121 rows | 0.000000 | Pass | - |
| Unresolved night store eligibility | 0 | 31,019 rows | 0.000000 | Pass | - |
| Rider INR 34.00 / order | 16 | 24 IST hours | 66.666667 | Profile | Hours 6, 7, 8, 9, 10, 11, 12, 13, 14, 15, 16, 17, 18, 19, 20, 21 |
| Rider INR 42.00 / order | 4 | 24 IST hours | 16.666667 | Profile | Hours 4, 5, 22, 23 |
| Rider INR 58.00 / order | 4 | 24 IST hours | 16.666667 | Profile | Hours 0, 1, 2, 3 |

## 11 Experiment integrity and fee exposure

Eligibility uses a non-test placement on or after launch and assignment, during an IST night, at an enabled store, with a unique assignment. Delivered and cancelled fee fields are tested separately. A recorded fee does not prove collection. Zero is expected for treatment. INR 25 for control nights and INR 15 for day are observed patterns. No independent group field or assignment history exists on orders.

| Check | Count | Denominator | % | Result | Evidence |
|---|---:|---:|---:|---|---|
| control assigned users | 20,902 | 42,000 assigned users | 49.766667 | Profile | Assignment dates 2026-09-28 to 2026-09-28 |
| free_delivery assigned users | 21,098 | 42,000 assigned users | 50.233333 | Profile | Assignment dates 2026-09-28 to 2026-09-28 |
| Users assigned multiple times | 0 | 42,000 assigned users | 0.000000 | Pass | - |
| Users with conflicting groups or dates | 0 | 42,000 assigned users | 0.000000 | Pass | - |
| Invalid or missing group | 0 | 42,000 assignments | 0.000000 | Pass | - |
| Assigned user missing in customer roster | 0 | 42,000 assigned users | 0.000000 | Pass | - |
| Roster customers without assignment | 0 | 42,000 customers | 0.000000 | Pass | - |
| Distinct non-test customer IDs without assignment | 0 | 40,402 ordering users | 0.000000 | Pass | - |
| Invalid date or assignment outside launch date | 0 | 42,000 assignments | 0.000000 | Pass | - |
| Assignment before signup | 0 | 42,000 matched users | 0.000000 | Pass | - |
| Event without assignment, including tests | 917 | 340,249 rows | 0.269509 | Expected (1) | T0000158 / C_TEST_QA / T0001675 / C_TEST_QA |
| Non-test event without a unique valid group | 0 | 339,332 non-test rows | 0.000000 | Pass | - |
| Order ID linked to conflicting groups | 0 | 336,547 IDs | 0.000000 | Pass | - |
| Post-launch night placement before assignment | 0 | 30,596 placement IDs | 0.000000 | Pass | - |
| Post-launch night placement without verifiable eligibility | 0 | 30,596 placement IDs | 0.000000 | Pass | - |
| free_delivery delivered nights / fee differs from INR 0 | 0 | 15,754 eligible IDs | 0.000000 | Pass | - |
| free_delivery cancelled nights / fee differs from INR 0 | 0 | 697 eligible IDs | 0.000000 | Pass | - |
| free_delivery eligible night rows / fee differs from INR 0 | 0 | 16,630 eligible raw rows | 0.000000 | Pass | - |
| control delivered nights / fee differs from INR 25 | 0 | 13,589 eligible IDs | 0.000000 | Pass | - |
| control cancelled nights / fee differs from INR 25 | 0 | 556 eligible IDs | 0.000000 | Pass | - |
| control eligible night rows / fee differs from INR 25 | 0 | 14,305 eligible raw rows | 0.000000 | Pass | - |
| Control nights showing zero fee | 0 | 14,145 control IDs | 0.000000 | Pass | - |
| Day placement outside observed INR 15 rate | 0 | 295,046 day IDs | 0.000000 | Pass | - |
| Zero fee outside assigned treatment nights | 0 | 325,642 placement IDs | 0.000000 | Pass | - |

**Impact and recommended action**

1. Incorrect cohort membership or billing can bias the experiment. Reconcile the user roster, assignment date and fee ledger before measuring treatment.

## 12 Operational validity and calendar

The grid includes every enabled store on all 56 nights from launch through 22 November. The store flag is assumed static. Attempts include non-test cancellations. Refunds never create demand. No arbitrary upper cutoff is imposed on delivery minutes.

| Check | Count | Denominator | % | Result | Evidence |
|---|---:|---:|---:|---|---|
| Missing, non-finite or nonpositive delivered minutes | 0 | 321,328 rows | 0.000000 | Pass | Observed delivered minutes 4 to 27. Late is not invalid. |
| Duration on a cancellation or refund | 0 | 18,921 rows | 0.000000 | Pass | - |
| Invalid promise | 0 | 330,121 rows | 0.000000 | Pass | - |
| Placement before signup | 0 | 329,204 rows | 0.000000 | Pass | - |
| Night placement before launch | 0 | 330,121 rows | 0.000000 | Pass | - |
| Night placement at a disabled store | 0 | 31,019 rows | 0.000000 | Pass | - |
| Placement outside release dates | 0 | 330,121 rows | 0.000000 | Pass | - |
| Refund posted at night before launch | 1,473 | 10,128 rows | 14.543839 | Expected (1) | O0000008-R #152018 2026-08-08T20:20:14Z -> 2026-08-09 01:50:14 IST / O0000020-R #272059 2026-08-05 03:03:28 -> 2026-08-05 03:03:28 IST |
| Refund posted at night for disabled store | 1,267 | 10,128 rows | 12.509874 | Expected (1) | O0000020-R #272059 2026-08-05 03:03:28 -> 2026-08-05 03:03:28 IST / O0000086-R #324725 2026-08-10 03:22:04 -> 2026-08-10 03:22:04 IST |
| Refund posted beyond the placement window | 36 | 10,128 rows | 0.355450 | Expected (1) | O0303760-R #143020 2026-11-22T22:54:24Z -> 2026-11-23 04:24:24 IST / O0304417-R #95513 2026-11-22T21:23:11Z -> 2026-11-23 02:53:11 IST |
| Calendar days with no placements | 0 | 112 dates | 0.000000 | Pass | - |
| Hours never observed on a placement | 2 | 24 IST hours | 8.333333 | Review (2) | 04:00 and 05:00 |
| Night-enabled stores | 16 | 28 stores | 57.142857 | Profile | SBEN00 / SBEN01 |
| Enabled store-nights with zero non-test attempts | 0 | 896 store-nights | 0.000000 | Pass | - |
| Enabled store-nights with zero non-test delivered | 0 | 896 store-nights | 0.000000 | Pass | - |

**Impact and recommended action**

1. Using the refund as a purchase can shift the launch cohort or service window. Join via the base ID. Attribute to the original order and retain posting time separately.
2. An unconfirmed closure can be mistaken for missing data or zero demand. Confirm trading hours against operating schedules before imputing anything.

## Reproduction

Run from the project root with Python 3.11.4, DuckDB 2.0.1 and the pinned requirements.

```powershell
.\.venv\Scripts\python.exe src\data_audit.py
```

The driver reads the release notes, questions and cost JSON, loads six CSVs as text, then executes sql/data_audit.sql on a new in-memory database. The SQL prepares comparisons and the driver runs the checks. Only the two audit reports are written.

Verified 10 reconciliations and unchanged SHA-256 hashes for all input files. The CSV contains the complete check IDs, percentages, examples and recommendations.
