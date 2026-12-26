"""Build the Zippto Phase 2 datasets and reports. Run from any directory."""
from __future__ import annotations

import csv
import hashlib
import json
import re
import sys
from pathlib import Path
from tempfile import TemporaryDirectory

import duckdb

ROOT = Path(__file__).resolve().parents[1]
RAW = ROOT / "data" / "raw"
SQL = ROOT / "sql" / "clean_data.sql"
PROCESSED = Path("data/processed")
REPORTS = Path("reports")
DATABASE = "zippto.duckdb"
SOURCES = ("orders", "stores", "riders", "customers", "experiment_assignment", "cost_rider_by_hour")
KEYS = {
    "fact_orders": "order_id",
    "dim_customers": "customer_id",
    "dim_stores": "store_id",
    "dim_riders": "rider_id",
    "dim_experiment": "customer_id",
    "fact_refunds": "refund_id",
    "fact_store_nights": "store_id, night_date",
    "dim_rider_costs": "hour",
    "exclusion_log": "raw_row",
}


def digest(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def snapshot():
    return {p.relative_to(RAW): digest(p) for p in sorted(RAW.rglob("*")) if p.is_file()}


def audit_hashes():
    with (ROOT / REPORTS / "data_quality_summary.csv").open(encoding="utf-8", newline="") as f:
        return {row["measure"]: re.search(r"SHA-256 ([0-9a-f]{64})", row["detail"])[1]
                for row in csv.DictReader(f) if row["check_id"].startswith("file.")}


def register_sources(db, files):
    roots = [p.parent for p in files if p.name == "orders.csv"]
    if len(roots) != 1:
        raise ValueError("Expected exactly one orders.csv in data/raw")
    folder = RAW / roots[0]
    db.execute("SET threads=1; SET TimeZone='UTC'; SET preserve_insertion_order=true")
    for name in SOURCES:
        db.execute(f"""
            CREATE TEMP TABLE raw_{name} AS
            SELECT ordinality AS raw_row, * EXCLUDE (ordinality)
            FROM read_csv(?, header=true, all_varchar=true, strict_mode=true) WITH ORDINALITY
        """, [str(folder / f"{name}.csv")])
    doc = (folder / "cost_sheet.json").read_text(encoding="utf-8-sig")
    db.execute("CREATE TEMP TABLE raw_parameters AS SELECT ?::JSON AS doc", [doc])


def first(db, sql):
    return db.execute(sql).fetchone()[0]


def waterfall(db):
    cursor = db.execute("SELECT * FROM flow_counts")
    counts = dict(zip((col[0] for col in cursor.description), cursor.fetchone(), strict=True))
    rows = []
    current = counts["raw_count"]

    def record(label, action, reason, amount=0, parent=None):
        nonlocal current
        start = current if parent is None else counts[parent]
        affected = amount if action != "partition" else start - amount
        remaining = start - affected
        if remaining < 0 or affected < 0:
            raise ValueError(label)
        rows.append(dict(step=label, action=action, input_count=start, affected_count=affected,
                         remaining_count=remaining, justification=reason))
        if parent is None:
            current = remaining

    record("Original raw rows", "checkpoint", "All orders.csv records, including adjustments.")
    record("Conflicting duplicates quarantined", "exclude", "Retain every member of a disputed ID in the log.",
           counts["quarantined"])
    record("Duplicate rows removed", "exclude", "One representative per agreeing literal ID.",
           counts["duplicates"])
    record("Unique records remaining", "checkpoint", "Separate event IDs, including refund IDs.")
    record("Test records removed", "exclude", "Apply is_test after duplicate resolution.", counts["tests"])
    record("Non-test records remaining", "checkpoint", "Includes cancellations and refunds.")
    record("Cancelled records excluded", "exclude", "Unfulfilled placements stay in the log.",
           counts["cancellations"])
    record("Refund records separated", "separate", "Account for postings in fact_refunds.", counts["refunds"])
    record("Final delivered orders", "checkpoint", "One delivery per order_id in fact_orders.")
    if (current != counts["delivered"] or current != counts["pre_launch"] + counts["post_launch"]
            or counts["post_launch"] != counts["post_day"] + counts["post_night"]):
        raise ValueError("Waterfall does not reconcile with the order table")
    for label, key, parent, rule in (
        ("Pre-launch delivered orders", "pre_launch", "delivered", "Before 28 September 2026 IST."),
        ("Post-launch delivered orders", "post_launch", "delivered", "From 28 September 2026 IST."),
        ("Post-launch night orders", "post_night", "post_launch", "Post-launch from 00:00 to before 04:00 IST."),
        ("Post-launch day orders", "post_day", "post_launch", "Post-launch from 04:00 to before midnight IST."),
    ):
        record(label, "partition", rule, counts[key], parent)
    return rows


def collect_evidence(db):
    stats = dict(db.execute("""
        SELECT 'unassigned', count(*) FROM fact_orders WHERE experiment_group IS NULL
        UNION ALL SELECT 'zero_users', count(*) FROM dim_experiment ANTI JOIN fact_orders USING(customer_id)
        UNION ALL SELECT 'orphans', count(*) FROM fact_refunds WHERE is_orphan
        UNION ALL SELECT 'over', count(*) FROM fact_orders WHERE is_over_refund
        UNION ALL SELECT 'flagged', count(*) FROM fact_orders WHERE refund_exceeds_discounted_gmv
        UNION ALL SELECT 'late', count(*) FROM fact_refunds WHERE refund_created_at_ist::DATE > last_day()
        UNION ALL SELECT 'band', count(*) FROM fact_refunds
            WHERE at_night(refund_created_at_ist) <> at_night(order_created_at_ist)
        UNION ALL SELECT 'zero_nights', count(*) FROM fact_store_nights WHERE delivered_orders=0
        UNION ALL SELECT 'enabled', count(*) FROM dim_stores WHERE night_enabled
        UNION ALL SELECT 'utc', count(*) FROM normalized WHERE ends_with(created_at_raw,'Z')
        UNION ALL SELECT 'ambiguous_aliases', count(*) FROM (
            SELECT city_raw FROM city_mapping GROUP BY city_raw HAVING count(DISTINCT city)>1)
        UNION ALL SELECT 'conflict_ids', count(DISTINCT order_id) FROM exclusion_log
            WHERE exclusion_reason='conflicting_duplicate'
        UNION ALL SELECT 'changed', count(*) FROM normalized WHERE city_raw<>city
    """).fetchall())
    statuses = db.execute("""
        SELECT coalesce(status, 'Total') AS label, count(*),
          count(*) FILTER (WHERE disposition='duplicate_exact'),
          count(*) FILTER (WHERE disposition='duplicate_variant'),
          count(*) FILTER (WHERE disposition='conflicting_duplicate'),
          count(*) FILTER (WHERE disposition='test'),
          count(*) FILTER (WHERE disposition NOT LIKE 'duplicate_%'
                           AND disposition NOT IN ('conflicting_duplicate','test'))
        FROM classified GROUP BY GROUPING SETS ((status), ()) ORDER BY grouping(status), status
    """).fetchall()
    mapping = db.execute("SELECT * FROM city_mapping ORDER BY city, city_raw").fetchall()
    sizes = {name: first(db, f"SELECT count(*) FROM {name}") for name in KEYS}
    rates = db.execute("SELECT * FROM parameters").fetchone()
    return stats, statuses, mapping, sizes, rates


def findings(stats, sizes):
    return [
        f"{stats['utc']:,} UTC clocks converted to IST. Local clocks were kept unchanged.",
        f"{stats['changed']:,} raw city labels standardized from store IDs. "
        f"{stats['ambiguous_aliases']:,} labels map to multiple cities.",
        f"{stats['conflict_ids']:,} conflicting IDs quarantined. No disputed records enter either fact table.",
        f"{sizes['fact_refunds']:,} separate refund events, {stats['orphans']:,} orphans and "
        f"{stats['over']:,} orders with total refunds above gross GMV.",
        f"{stats['flagged']:,} orders have refunds above GMV less discount. Amounts are preserved in full.",
        f"{stats['late']:,} refund postings fall after the last placement date. "
        f"{stats['band']:,} differ from their order on day/night classification.",
        f"{sizes['dim_experiment']:,} assignments retained, including {stats['zero_users']:,} users "
        f"without delivered orders. {stats['unassigned']:,} deliveries lack assignments.",
        f"{stats['enabled']:,} enabled stores and {sizes['fact_store_nights']:,} store-nights. "
        f"{stats['zero_nights']:,} have no deliveries.",
    ]


def report(rows, evidence, hashes, baseline):
    stats, statuses, mapping, sizes, rates = evidence
    lines = [
        "# Zippto Night Owl | Cleaning and standardization",
        "",
        "## Reconciliation",
        "",
        "Each step subtracts affected from input to get remaining. Checkpoints remove nothing. "
        "The last four rows are independent partitions. Each keeps the named subset in Remaining "
        "and shows its complement in Affected. Never subtract one partition from the next.",
        "",
        "| Step | Input | Affected | Remaining | Reason |",
        "|---|---:|---:|---:|---|",
    ]
    for row in rows:
        lines.append("| {step} | {input_count:,} | {affected_count:,} | {remaining_count:,} | {justification} |"
                     .format(**row))
    lines.extend([
        "",
        f"**Source record check**  {sizes['fact_orders']:,} deliveries + {sizes['fact_refunds']:,} "
        f"refunds + {sizes['exclusion_log']:,} logged exclusions = {rows[0]['input_count']:,} source records. "
        "Each raw_row occurs exactly once across these three outputs.",
        "", "## Status reconciliation", "",
        "| Source status | Raw | Exact copies | Variant copies | Quarantined | Tests | Non-test events |",
        "|---|---:|---:|---:|---:|---:|---:|",
    ])
    for status, *numbers in statuses:
        lines.append(f"| {status} | " + " | ".join(f"{v:,}" for v in numbers) + " |")
    lines.extend([
        "",
        "Compare all 15 source fields for exact copies. For each literal ID including the -R suffix, "
        "compare the typed business values after IST conversion and store lookup. Source system is "
        "provenance. Keep the lowest CSV record number among agreeing rows. If any business value "
        "differs, quarantine the entire group in exclusion_log. Exclude tests next, then cancellations.",
        "", "## Checks and interpretation", "",
        *["- " + item for item in findings(stats, sizes)],
        "",
        "The raw clock format determines conversion. A trailing Z denotes UTC. Bare app timestamps "
        "are already IST. Week 1 begins Monday 3 August 2026. Launch starts Monday 28 September at "
        "00:00 IST. Launch week 1 begins then. Earlier orders have a null launch week.",
        "",
        "Join the assignment roster by unique customer_id. Pre-launch membership describes the "
        "eventual cohort and does not imply exposure. Zero-order users here have no delivered order "
        "anywhere in the study. The audit used all raw events for its inactive-customer check.",
        "",
        "Remove the final -R only for linking a refund. Keep the posting date and assign adjustments "
        "to the original placement. Orphans remain flagged and unapplied. Sum positive refund amounts "
        "per original order. Net GMV equals gross GMV less those refunds. Discounts are separate.",
        "",
        f"The cost sheet supplies a goods margin fraction of {rates[0]}, packaging of INR {rates[1]} "
        f"per delivery and INR {rates[2]} per enabled store-night. Join rider cost at placement hour IST. "
        "Use the full 28 September through 22 November calendar, assuming static store eligibility. "
        "Fixed costs stay at store-night grain regardless of volume. No margin or experiment effect "
        "is computed.",
        "", "## Source city spellings", "",
        "Counts cover all raw rows before filtering. Quotes preserve whitespace. Store city is "
        "authoritative. Conflicts compare matched customer and rider cities against that store.",
        "",
        "| Source | Store city | Rows | Customer conflicts | Rider conflicts | Missing customer | Missing rider | Missing store |",
        "|---|---|---:|---:|---:|---:|---:|---:|",
    ])
    for source, city, *counts in mapping:
        lines.append(f"| `{json.dumps(source)}` | {city} | " + " | ".join(f"{v:,}" for v in counts) + " |")
    lines.extend([
        "", "Unmatched customers on test records are allowed. Non-test dimension gaps and "
        "conflicting matched cities block publication.", "",
        "## Questions for the business team", "",
        "- Which party funds discounts, and what refund cap applies to discounted orders? "
        "The flag is for review and does not change the recorded refund.",
        "- Was the 04:00 to 06:00 IST gap identified in the audit scheduled downtime?",
        "- Did store eligibility change during the study? The release supplies a single flag per store.",
        "", "## Reproduce and verify", "",
        f"Use the pinned environment from README.md. This run used Python {sys.version.split()[0]} "
        f"and DuckDB {duckdb.__version__}. Run these commands from the project root.", "",
        "```powershell", ".\\.venv\\Scripts\\python.exe src\\clean_data.py",
        ".\\.venv\\Scripts\\python.exe -m pytest -q", "```", "",
        "The pipeline stages and validates all tables before publishing. Parquet files and generated "
        "reports use deterministic row ordering. DuckDB files can have different binary layouts. "
        "An existing database is retained when its table schemas and rows match the new Parquet data. Open "
        "`data/processed/zippto.duckdb` directly or use the corresponding Parquet files. "
        "See [the data dictionary](data_dictionary.md) for grain, keys and columns. "
        "The [AI judgment log](ai_judgment_log.md) records decisions and corrections separately.",
        "", "| Dataset | Rows |", "|---|---:|",
        *[f"| `{name}` | {size:,} |" for name, size in sizes.items()],
        "", "## Raw file integrity", "",
        "SHA-256 digests agreed before and after execution. The last column compares this run "
        "with the saved Phase 1 audit.", "",
        "| File | SHA-256 | Audit match |", "|---|---|---|",
    ])
    for name, sha in hashes.items():
        match = "Yes" if baseline.get(name.name) == sha else "Changed or new"
        lines.append(f"| `{name.as_posix()}` | `{sha}` | {match} |")
    return "\n".join(lines) + "\n"


GRAIN = {
    "fact_orders": "One non-test delivery. Refund amounts are already included once.",
    "dim_customers": "One customer from the complete customer roster.",
    "dim_stores": "One store. The city and night eligibility come from stores.csv.",
    "dim_riders": "One rider from riders.csv.",
    "dim_experiment": "One assigned customer, regardless of activity. Start here for user denominators.",
    "fact_refunds": "One non-test refund ID. Join original_order_id to fact_orders.order_id. "
                    "Do not subtract this amount again from net_gmv.",
    "fact_store_nights": "One enabled store on each IST night from launch through 22 November 2026. "
                         "Aggregate independently of order volume.",
    "dim_rider_costs": "One rate for each hour of the IST clock.",
    "exclusion_log": "One excluded source row. Separated refund events live in fact_refunds.",
}
COLUMNS = {
    "raw_row": "One-based orders.csv record excluding header. Stable for the same input.",
    "order_id": "Literal event ID with prefixes and any suffix intact.",
    "customer_id": "Customer identifier. The QA account may be absent from the customer roster.",
    "rider_id": "Rider key from riders.csv.",
    "store_id": "Store key from stores.csv.",
    "city_raw": "Unmodified source city including surrounding spaces.",
    "city": "Canonical store city by store_id.",
    "created_at_raw": "Unmodified source creation timestamp of this record.",
    "source_system": "Original event source. Alternative copies are in the exclusion log.",
    "created_at_ist": "Event time in IST after parsing the original clock once.",
    "status": "Original event status. Only DELIVERED appears in fact_orders.",
    "gmv": "Signed source GMV. Positive basket amount on deliveries.",
    "discount": "Recorded basket discount, separate from net_gmv.",
    "delivery_fee": "Recorded fee charged on the order.",
    "promo_code": "Source promo code, null if absent.",
    "promised_minutes": "Source promised duration in whole minutes.",
    "delivered_minutes": "Actual duration in whole minutes, null for incomplete events.",
    "is_test": "Source test flag, always false on delivered facts.",
    "source_row_count": "Number of raw copies of this literal event ID including the first.",
    "order_date": "IST placement date.",
    "order_hour": "IST placement hour from 0 to 23. Joins dim_rider_costs.hour.",
    "weekday": "English weekday name of the IST placement.",
    "week_number": "One-based Monday study week from 3 August 2026.",
    "launch_week_number": "One-based Monday week from 28 September 2026, null before launch.",
    "is_post_launch": "Placement at or after 28 September 2026 at midnight IST.",
    "is_night": "IST placement in the half-open interval [00:00, 04:00).",
    "experiment_group": "Assigned control or free_delivery group, including future assignment for earlier orders.",
    "assigned_at": "Roster assignment date with day precision.",
    "refund_count": "Number of linked distinct refund events, zero if none.",
    "refund_amount": "Sum of positive linked adjustments on this order, zero if none.",
    "net_gmv": "GMV minus refund_amount, without discount adjustment or caps.",
    "is_over_refund": "Total linked refunds exceed gross basket GMV. Null for an orphan.",
    "refund_exceeds_discounted_gmv": "Total refunds exceed GMV less discount. Review only. Null for an orphan.",
    "rider_cost_per_order": "Rider charge from the IST hour mapping.",
    "packaging_cost_per_order": "Packaging per delivery from cost_sheet.json.",
    "gross_margin_on_goods": "Goods margin fraction from the JSON, not a currency amount.",
    "signup_date": "Date of customer registration.",
    "night_enabled": "Source store flag held constant over the release.",
    "refund_id": "Literal original ID of the refund event including -R.",
    "original_order_id": "Refund ID minus one trailing -R. Null for malformed suffix.",
    "refund_created_at_ist": "IST posting time of the refund. May follow the study end.",
    "raw_refund_gmv": "Negative source GMV of this adjustment.",
    "order_created_at_ist": "Linked delivery placement time in IST, null if orphaned.",
    "is_orphan": "No matching delivered order. Keep the event unapplied.",
    "original_gmv": "Gross GMV from the linked order, null if orphaned.",
    "original_discount": "Discount from the linked order, null if orphaned.",
    "night_date": "IST date of the 00:00 to 04:00 service window.",
    "delivered_orders": "Delivered orders at this store on this night, including explicit zero counts.",
    "fixed_cost_inr": "Full JSON store-night cost incurred once per enabled store per date.",
    "hour": "IST hour key from 0 through 23.",
    "representative_raw_row": "First agreeing source record for the ID, self for a retained test or cancellation, null for conflict.",
    "exclusion_reason": "duplicate_exact, duplicate_variant, conflicting_duplicate, test or cancelled in processing order.",
}
OVERRIDES = {
    ("dim_customers","city"): "Customer city from customers.csv.",
    ("dim_riders","city"): "Rider city from riders.csv.",
    ("dim_stores","city"): "Authoritative source city from stores.csv.",
    ("fact_refunds","refund_amount"): "Positive magnitude of this refund only, equal to negative raw_refund_gmv.",
}


def dictionary(db):
    lines = [
        "# Zippto Night Owl | Processed data dictionary", "",
        "All times are local IST (UTC+05:30), stored without an offset after conversion. "
        "Monetary amounts are fixed-point INR. Identifiers remain text. Tables in "
        "`data/processed/zippto.duckdb` and the same-named Parquet files share schemas.",
        "", "To trace a decision, use raw_row in orders.csv. For alternate copies, join by "
        "order_id to exclusion_log, using refund_id for refund events. Inspect conflicting_duplicate "
        "rows together before resolving any disputed ID.", "",
    ]
    for name, key in KEYS.items():
        lines.extend([f"## {name}", "", GRAIN[name], "", f"**Key**  `{key}`", "",
                      "| Column | DuckDB type | Meaning |", "|---|---|---|"])
        for col, dtype, *_ in db.execute(f"DESCRIBE {name}").fetchall():
            meaning = OVERRIDES.get((name, col), COLUMNS[col])
            lines.append(f"| `{col}` | `{dtype}` | {meaning} |")
        lines.append("")
    return "\n".join(lines)


def write_outputs(stage, hashes, baseline):
    data = stage / PROCESSED
    reports = stage / REPORTS
    data.mkdir(parents=True)
    reports.mkdir()
    with duckdb.connect(str(data / DATABASE)) as db:
        register_sources(db, hashes)
        db.execute(SQL.read_text(encoding="utf-8"))
        problems = db.execute("SELECT * FROM validation WHERE failures<>0").fetchall()
        if problems:
            raise ValueError(f"Publication checks failed: {problems}")
        rows = waterfall(db)
        evidence = collect_evidence(db)
        for name, key in KEYS.items():
            db.execute(f"COPY (SELECT * FROM {name} ORDER BY {key}) TO ? "
                       "(FORMAT PARQUET, COMPRESSION ZSTD)", [str(data / f"{name}.parquet")])
        (reports / "data_dictionary.md").write_text(dictionary(db), encoding="utf-8", newline="\n")
    with (reports / "cleaning_waterfall.csv").open("w", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=list(rows[0]), lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)
    (reports / "cleaning_report.md").write_text(
        report(rows, evidence, hashes, baseline), encoding="utf-8", newline="\n")
    return rows, evidence


def database_matches(path, parquet_dir):
    """Compare actual tables, including row multiplicity, instead of DuckDB storage bytes."""
    with duckdb.connect(str(path), read_only=True) as db:
        db.execute("SET threads=1")
        if {row[0] for row in db.execute("SHOW TABLES").fetchall()} != set(KEYS):
            return False
        for name in KEYS:
            source = str(parquet_dir / f"{name}.parquet")
            schema = db.execute(f"SELECT * FROM {name} LIMIT 0").description
            expected = db.execute("SELECT * FROM read_parquet(?) LIMIT 0", [source]).description
            if schema != expected:
                return False
            if first(db, f"SELECT count(*) FROM {name}") != db.execute(
                    "SELECT count(*) FROM read_parquet(?)", [source]).fetchone()[0]:
                return False
            # With equal cardinality, one multiset difference proves equality.
            if db.execute(f"""SELECT * FROM (
                SELECT * FROM {name} EXCEPT ALL SELECT * FROM read_parquet(?)
            ) LIMIT 1""", [source]).fetchone() is not None:
                return False
    return True


def run(output_root=ROOT):
    """Publish only after the build and a second hash pass both succeed."""
    root = Path(output_root).resolve()
    for target in (root, root / PROCESSED, root / REPORTS):
        if target.resolve().is_relative_to(RAW.resolve()):
            raise ValueError("Output may not point into data/raw")
    root.mkdir(parents=True, exist_ok=True)
    hashes = snapshot()
    baseline = audit_hashes()
    with TemporaryDirectory(prefix=".phase2-", dir=root) as tmp:
        stage = Path(tmp)
        try:
            rows, evidence = write_outputs(stage, hashes, baseline)
        finally:
            if hashes != snapshot():
                raise RuntimeError("Raw files changed during the build")
        paths = sorted(p.relative_to(stage) for p in stage.rglob("*") if p.is_file())
        database = root / PROCESSED / DATABASE
        reuse = database.is_file() and database_matches(database, stage / PROCESSED)
        for relative in paths:
            target = root / relative
            if target == database and reuse:
                continue
            if target.is_file() and digest(target) == digest(stage / relative):
                continue
            target.parent.mkdir(parents=True, exist_ok=True)
            (stage / relative).replace(target)
    if hashes != snapshot():
        raise RuntimeError("Raw files changed during publication")
    return rows, evidence, paths, hashes


def main():
    rows, evidence, paths, hashes = run()
    stats, statuses, _, sizes, _ = evidence
    print("ZIPPTO NIGHT OWL | Phase 2 cleaning waterfall")
    print(f"{'Step':<38} {'Input':>10} {'Affected':>10} {'Remaining':>10}")
    for row in rows:
        print("{step:<38} {input_count:>10,} {affected_count:>10,} {remaining_count:>10,}".format(**row))
    print("The last four rows retain the named subset within its parent.")
    print("\nDuplicate copies removed by source status")
    for status, _, exact, variant, *_ in statuses:
        print(f"{status:<12} {exact:>6,} exact    {variant:>6,} non-identical")
    print("\nChecks and findings")
    for message in findings(stats, sizes):
        print("-", message)
    print(f"- All {len(hashes)} raw hashes unchanged. Audit comparison is in cleaning_report.md.")
    print("\nGenerated files")
    for path in paths:
        print(path.as_posix())


if __name__ == "__main__":
    main()
