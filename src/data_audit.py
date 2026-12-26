"""Read-only Zippto v1.1 audit. Run with .venv/Scripts/python.exe src/data_audit.py."""
from __future__ import annotations

import csv
import hashlib
import json
import math
import sys
from itertools import groupby
from pathlib import Path

import duckdb


ROOT = Path(__file__).resolve().parents[1]
RAW = ROOT / "data" / "raw"
SQL = ROOT / "sql" / "data_audit.sql"
REPORTS = ROOT / "reports"

# Logical types. Preserve original text, including whitespace, for comparison.
KEYS = dict(orders="order_id", customers="customer_id", stores="store_id",
            riders="rider_id", experiment_assignment="customer_id", cost_rider_by_hour="hour")
TYPES = dict(created_at="UTC or IST timestamp", signup_date="DATE", assigned_at="DATE",
             is_test="BOOLEAN", night_enabled="BOOLEAN", hour="INTEGER", promised_minutes="INTEGER",
             delivered_minutes="DOUBLE", gmv="DECIMAL(18,2)", discount="DECIMAL(18,2)",
             delivery_fee="DECIMAL(18,2)", rider_cost_per_order="DECIMAL(18,2)")
EVENT = "concat(order_id, ' #', raw_row)"
TIME = "concat(order_id, ' #', raw_row, ' ', created_at, ' -> ', ist, ' IST')"
FEE = "concat(order_id, ' ', arm, ' INR ', fee, ' @ ', ist)"
REF = "concat(order_id, ' ', gmv, ' vs ', original_id, ' ', sale_gmv)"
PRICE = "concat(order_id,' GMV ',gmv,' discount ',discount)"
PROD = "placement AND NOT qa"
REFUND = "status='REFUNDED'"
DELIVERY = "status='DELIVERED'"
CANCEL = "status='CANCELLED'"
EFFECT = "Including these records can distort delivery counts and cash flows."
FILTER = "Keep the source intact. Exclude flagged tests before analysis."
DUP_IMPACT = "Replays can double count orders, fees or refunds."
DUP_FIX = "Compare normalized payloads, retain provenance and count one verified event per ID downstream."
TZ_IMPACT = "Using the displayed clock can put orders in the wrong service or launch window."
TZ_FIX = "Parse Z as UTC and convert to Asia/Kolkata before deriving dates, hours or eligibility."
REF_IMPACT = "Using the refund as a purchase can shift the launch cohort or service window."
REF_FIX = "Join via the base ID. Attribute to the original order and retain posting time separately."
CITY_IMPACT = "Literal matching splits cities and can drop facts from joins."
CITY_FIX = "Trim, lowercase and use the validated alias table. Check against the store by ID."
COST_IMPACT = "Coverage gaps or duplicate rates can change future cost allocations."
COST_FIX = "Require a single positive rate per IST hour and validate the cost sheet before use."
EXP_IMPACT = "Incorrect cohort membership or billing can bias the experiment."
EXP_FIX = "Reconcile the user roster, assignment date and fee ledger before measuring treatment."
OPS_IMPACT = "Invalid service records can distort operating coverage or time metrics."
OPS_FIX = "Check original timestamps and operational logs. Quarantine unresolved records downstream."


def snapshot():
    """Hash contents, independently of metadata or the name of the archive folder."""
    result = {}
    for path in sorted(RAW.rglob("*")):
        if path.is_file():
            with path.open("rb") as stream:
                result[path] = hashlib.file_digest(stream, "sha256").hexdigest()
    return result


def load(db, files):
    roots = [p.parent for p in files if p.name == "orders.csv"]
    if len(roots) != 1:
        raise ValueError("Expected one orders.csv beneath data/raw")
    folder = roots[0]
    docs = {name: (folder / name).read_text(encoding="utf-8-sig")
            for name in ("README.md", "questions.md", "cost_sheet.json")}
    costs = json.loads(docs["cost_sheet.json"])
    paths = {p for p in files if p.suffix.lower() == ".csv"}
    if paths != {folder / f"{name}.csv" for name in KEYS}:
        raise ValueError("Unexpected CSV inventory. Check the v1.1 audit schema.")
    for table in KEYS:
        db.execute(f"""
            CREATE TEMP TABLE {table} AS
            SELECT ordinality AS raw_row, * EXCLUDE (ordinality)
            FROM read_csv(?, header=true, all_varchar=true, strict_mode=true)
            WITH ORDINALITY""", [str(folder / f"{table}.csv")])
    db.execute(SQL.read_text(encoding="utf-8"))
    return costs, docs


class Audit:
    def __init__(self, db):
        self.db = db
        self.rows = []
        self.keys = {}

    def query(self, sql):
        return self.db.execute(sql).fetchall()

    def one(self, sql):
        return self.query(sql)[0]

    def add(self, code, label, count, base, unit, kind="Profile", examples="",
            impact="", fix="", detail=""):
        if code in self.keys or count < 0 or count > base:
            raise ValueError((code, count, base))
        row = dict(section=self.section, check_id=code, measure=label, count=count,
                   denominator=base, unit=unit, percent=f"{100*count/base:.6f}" if base else "",
                   classification=kind, examples=examples, business_impact=impact,
                   recommendation=fix, detail=detail)
        self.rows.append(row)
        self.keys[code] = row

    def check(self, code, label, cond, scope="true", *, table="events", unit="rows",
              kind="Error", example=EVENT, impact="", fix="", detail=""):
        # Identifiers/conditions below are fixed audit SQL, never CSV values.
        n, hits = self.one(f"""SELECT count(*), count(*) FILTER (WHERE {cond})
                               FROM {table} WHERE {scope}""")
        examples = ""
        if hits and example:
            samples = self.query(f"""SELECT DISTINCT {example} AS sample FROM {table}
                                     WHERE ({scope}) AND ({cond}) ORDER BY sample LIMIT 2""")
            examples = " / ".join(str(x[0]) for x in samples)
        if not hits and kind != "Profile":
            kind = "Pass" if n else "No exposure"
        self.add(code, label, hits, n, unit, kind, examples,
                 impact if hits else "", fix if hits else "", detail)

    def n(self, code):
        return self.keys[code]["count"]


def inventory(a, files, docs, costs):
    a.section = "01 Files and keys"
    for p, digest in files.items():
        detail = f"{p.relative_to(RAW).as_posix()} / {p.stat().st_size:,} bytes / SHA-256 {digest}"
        if p.suffix.lower() == ".csv":
            name, key = p.stem, KEYS[p.stem]
            n, distinct = a.one(f"SELECT count(*), count(DISTINCT {key}) FROM {name}")
            unit = "rows"
            detail += f" / {key} has {distinct:,} distinct non-null values"
        elif p.name in docs:
            n = len(costs) if p.suffix == ".json" else len(docs[p.name].splitlines())
            unit = "JSON fields" if p.suffix == ".json" else "lines"
        else:
            n, unit = p.stat().st_size, "bytes"
        a.add("file." + p.name, p.name, n, n, unit, detail=detail)
    for table, key in KEYS.items():
        if table == "orders":
            continue
        a.check("pk." + table, f"{table}.{key} null, blank or repeated",
                "k IS NULL OR trim(k)='' OR copies>1",
                table=f"(SELECT {key} k,count(*) OVER(PARTITION BY {key}) copies FROM {table})",
                example="coalesce(k,'NULL')", impact="A join can lose or multiply records.",
                fix="Resolve the dimension key before joining.")
        a.check("exact." + table, f"{table} exact surplus copies", "seq>1",
                table=f"""(SELECT {key}, row_number() OVER (PARTITION BY x) seq
                           FROM (SELECT * EXCLUDE(raw_row) FROM {table}) x)""",
                example=key, impact=DUP_IMPACT, fix=DUP_FIX)

    a.section = "02 Column types and missing values"
    for table, key in KEYS.items():
        for (col, *_) in a.query(f"DESCRIBE {table}"):
            if col == "raw_row":
                continue
            optional = col in ("promo_code", "delivered_minutes")
            a.check(f"missing.{table}.{col}", f"{table}.{col} / {TYPES.get(col,'VARCHAR')}",
                    f"{col} IS NULL OR trim({col})=''", table=table,
                    example=f"concat({key},' #',raw_row)", kind="Expected" if optional else "Error",
                    impact="Blank means no promo or no completed delivery. See conditional checks."
                    if optional else "Missing required fields can break filters and joins.",
                    fix="Preserve nulls. Test requiredness by status or discount." if optional
                    else "Recover required values from the source before use.")
    a.section = "03 Format, integrity and references"
    def valid(code, label, cond, table, example):
        a.check(code, label, cond, table=table, example=example,
                impact="An unparseable or unknown value can silently disappear from filters.",
                fix="Verify the domain with the source owner before using these rows.")
    valid("status.invalid", "Unknown or missing status",
          "status IS NULL OR status NOT IN ('DELIVERED','CANCELLED','REFUNDED')", "events", EVENT)
    valid("qa.invalid", "Invalid test flag", "lower(is_test) NOT IN ('true','false') OR is_test IS NULL",
          "orders", EVENT)
    valid("id.shape", "Unexpected ID shape, status suffix or test prefix",
          """NOT regexp_full_match(order_id,'[OT][0-9]{7}(-R)?') OR
             ends_with(order_id,'-R') <> (status='REFUNDED') OR starts_with(order_id,'T')<>qa""",
          "events", EVENT)
    valid("signup.invalid", "Invalid signup date", "try_strptime(signup_date,'%Y-%m-%d') IS NULL",
          "customers", "customer_id")
    valid("enabled.invalid", "Invalid store flag",
          "night_enabled IS NULL OR lower(night_enabled) NOT IN ('true','false')", "stores", "store_id")
    valid("money.invalid", "Malformed or missing money / more than two decimals",
          "gmv IS NULL OR discount IS NULL OR fee IS NULL", "events", EVENT)
    valid("minutes.invalid", "Non-numeric or non-finite minutes / non-integer promise",
          """NOT coalesce(regexp_full_match(promised_minutes,'[0-9]+'),false)
             OR (delivered_minutes IS NOT NULL AND NOT coalesce(isfinite(try_cast(delivered_minutes AS DOUBLE)),false))""",
          "orders", EVENT)
    for dim in ("store", "rider", "customer"):
        a.check("fk." + dim, f"Unmatched {dim} ID, including tests", dim+"_city IS NULL",
                kind="Expected" if dim == "customer" and a.one(
                    "SELECT count(*) FROM events WHERE customer_city IS NULL AND qa IS NOT TRUE")[0] == 0
                else "Error", example=f"concat({dim}_id,' / ',order_id)",
                impact="Inner joins can silently drop source records.",
                fix="Separate tests first. Investigate unresolved production IDs.")
    a.check("fk.live", "Unresolved customer, store or rider outside tests",
            "customer_city IS NULL OR store_city IS NULL OR rider_city IS NULL", "NOT qa",
            impact="Missing dimensions block attribution.", fix="Reconcile keys before joining.")
    a.check("fk.unused", "Customers without any event", "NOT EXISTS (SELECT 1 FROM events e WHERE e.customer_id=c.customer_id)",
            table="customers c", unit="customers",
            kind="Expected", example="customer_id", impact=EXP_IMPACT,
            fix="Keep assigned users even if they placed no orders.")


def duplicates(a):
    a.section = "04 Duplicate IDs and exact copies"
    a.db.execute("""
        CREATE TEMP TABLE repeats AS
        SELECT p.*, z.pair FROM id_profile p JOIN (
            SELECT e.order_id, string_agg(concat('#', e.raw_row, ' ', e.created_at, ' ',
                   e.source_system, ' [', e.city, ']'), ' vs ' ORDER BY e.raw_row) AS pair
            FROM events e SEMI JOIN (SELECT * FROM id_profile WHERE copies>1) d USING(order_id)
            GROUP BY e.order_id
        ) z USING (order_id)""")
    n, ids, extra, exact, participating = a.one("""
        SELECT sum(copies), count(*), sum(copies-1), sum(copies-raw_versions),
               sum(if(copies>1,copies,0)) FROM id_profile""")
    pair = "concat(order_id, ' ', pair)"
    def sample(condition):
        return " / ".join(x for (x,) in a.query(
            f"SELECT {pair} FROM repeats WHERE {condition} ORDER BY order_id LIMIT 2"))
    a.add("ids", "Distinct literal event IDs", ids, n, "rows", detail="Includes test and refund IDs.")
    a.add("repeated", "IDs appearing more than once", a.one("SELECT count(*) FROM repeats")[0],
          ids, "IDs", "Duplicate", sample("true"), DUP_IMPACT, DUP_FIX)
    for code, label, value, cond in [
        ("involved", "All rows sharing a repeated ID", participating, "true"),
        ("extra", "Surplus rows beyond one per literal ID", extra, "true"),
        ("exact", "Exact surplus copies across all 15 fields", exact, "raw_versions<copies"),
        ("variant", "Additional non-identical copies", extra-exact, "raw_versions>1")]:
        a.add(code, label, value, n, "rows", "Duplicate", sample(cond), DUP_IMPACT, DUP_FIX)
    a.check("dup.exact_rows", "All rows in exact-copy groups", "multiplicity>1",
            table="""(SELECT order_id, count(*) OVER (PARTITION BY x) multiplicity
                      FROM (SELECT * EXCLUDE(raw_row) FROM orders) x)""",
            kind="Duplicate", example="order_id", impact=DUP_IMPACT, fix=DUP_FIX)
    a.check("dup.placements", "Repeated non-test placement IDs", "copies>1", PROD,
            table="one_event", unit="placement IDs", kind="Duplicate", example="order_id",
            impact=DUP_IMPACT, fix=DUP_FIX)
    for code, label, cond in [
        ("pairs", "IDs appearing exactly twice", "copies=2"),
        ("verbatim", "Entirely identical repeated IDs", "raw_versions=1"),
        ("timestamp", "Different timestamp text", "stamps>1"),
        ("source", "Different source systems", "sources>1"),
        ("city", "Different literal city names", "spellings>1"),
        ("city_only", "City only, same timestamp and source", "spellings>1 AND stamps=1 AND sources=1"),
        ("clock_only", "Timestamp and source only, same city", "stamps>1 AND sources>1 AND spellings=1"),
        ("both", "Timestamp, source and city differ", "stamps>1 AND sources>1 AND spellings>1"),
        ("retained", "Identical after IST and city, retaining source", "with_source_versions=1"),
        ("normalized", "Identical business fields, excluding source", "business_versions=1 AND NOT unresolved"),
        ("instants", "Disagreeing IST instants", "instants>1"),
        ("status", "Conflicting statuses", "statuses>1"),
        ("conflict", "Unresolved or conflicting business payloads", "business_versions>1 OR unresolved")]:
        a.check("dup."+code, label, cond, table="repeats", unit="repeated IDs",
                kind="Error" if code in ("instants","status","conflict") else "Duplicate",
                example=pair, impact=DUP_IMPACT, fix=DUP_FIX)
    for status in ("DELIVERED", "CANCELLED", "REFUNDED"):
        a.check("dup."+status, status+" surplus copies",
                "e.raw_row<>p.first_row", f"e.status='{status}'",
                table="events e JOIN id_profile p USING(order_id)", example=EVENT,
                unit="status rows", kind="Duplicate", impact=DUP_IMPACT, fix=DUP_FIX)


def times(a):
    a.section = "05 Timestamps and window sensitivity"
    n = a.one("SELECT count(*) FROM events")[0]
    for zone, source, count, lo, hi, local_min, local_max in a.query("""
        SELECT zone, source_system, count(*), min(created_at), max(created_at), min(ist), max(ist)
        FROM events GROUP BY ALL ORDER BY 1,2"""):
        pattern = {"UTC":"YYYY-MM-DDTHH:MM:SSZ","IST":"YYYY-MM-DD HH:MM:SS"}.get(zone,"unknown")
        a.add(f"time.{zone}.{source}", f"{zone} / {source} / {pattern}", count, n, "raw rows",
              "Format", f"{lo} to {hi}", TZ_IMPACT, TZ_FIX, f"IST range {local_min} to {local_max}")
    a.check("parse", "Unparsed timestamp", "ist IS NULL", example=TIME, impact=TZ_IMPACT, fix=TZ_FIX)
    a.check("clock_source", "Unexpected source and timestamp pairing",
            """NOT coalesce((source_system='app' AND zone='IST') OR
                            (source_system='legacy_pos' AND zone='UTC'),false)""",
            example=TIME, impact=TZ_IMPACT, fix=TZ_FIX)
    for name, label, scope in [
        ("all", "All events", "true"), ("placements","All placements including tests","placement"),
        ("prod","Non-test placements",PROD), ("deliv","Non-test delivered rows",DELIVERY+" AND NOT qa"),
        ("refund","Refund postings",REFUND)]:
        lo, hi = a.one(f"SELECT min(ist),max(ist) FROM events WHERE {scope}")
        for suffix, desc, cond in [
            ("band","night/day changes","shifted_band"),
            ("launch","launch side changes","shifted_launch")]:
            a.check(f"time.{name}.{suffix}", f"{label} / {desc}", cond, scope,
                    kind="Risk", example=TIME, unit="raw rows", impact=TZ_IMPACT, fix=TZ_FIX,
                    detail=f"IST range {lo} to {hi}" if suffix=="band" else "")
    for code, label, cond in [
        ("false_night","Naive night becomes IST day","naive_night AND NOT night"),
        ("missed_night","Naive day becomes IST night","NOT naive_night AND night"),
        ("date","Calendar date changes","wall::DATE <> ist::DATE"),
        ("forward","Pre-launch becomes post-launch","NOT naive_post AND post"),
        ("reverse","Post-launch becomes pre-launch","naive_post AND NOT post"),
        ("overlap","Both launch and day/night change","shifted_launch AND shifted_band")]:
        a.check("time."+code, label, cond, kind="Risk", example=TIME,
                impact=TZ_IMPACT, fix=TZ_FIX)
    for field, title in (("band","day/night"),("launch","launch side")):
        for quantifier in ("any", "all"):
            a.check(f"unique.{field}.{quantifier}", f"Non-test placements / {quantifier} copies shift {title}",
                    quantifier+"_"+field, PROD, table="one_event", unit="placement IDs",
                    kind="Risk", example="order_id", impact=TZ_IMPACT, fix=TZ_FIX)


def cities(a):
    a.section = "06 City crosswalk and dimension agreement"
    n = a.one("SELECT count(*) FROM events")[0]
    for i, (city, canonical, k, stores, customers, riders, missing, example_id) in enumerate(a.query("""
        SELECT city, canonical, count(*), count(*) FILTER(WHERE store_city=canonical),
               count(*) FILTER(WHERE customer_city=canonical), count(*) FILTER(WHERE rider_city=canonical),
               count(*) FILTER(WHERE customer_city IS NULL), min(order_id)
        FROM events GROUP BY ALL ORDER BY canonical,city"""), 1):
        label = f"{json.dumps(city, ensure_ascii=False)} -> {canonical}"
        a.add(f"alias.{i}", label, k, n, "raw rows", "Alias" if city!=canonical else "Profile",
              example_id,
              CITY_IMPACT if city!=canonical else "", CITY_FIX if city!=canonical else "",
              f"Matching rows by ID: store {stores:,}, customer {customers:,}, rider {riders:,}. "
              f"Unmatched customer {missing:,}.")
    a.check("alias.total", "City differs from canonical label", "city<>canonical", kind="Alias",
            example="concat(order_id,' [',city,'] -> ',canonical)", impact=CITY_IMPACT, fix=CITY_FIX)
    a.check("alias.spaces", "City has surrounding whitespace", "city<>trim(city)", kind="Alias",
            example="concat(order_id,' [',city,']')", impact=CITY_IMPACT, fix=CITY_FIX)
    a.check("alias.unknown", "Unmapped city", "canonical IS NULL", impact=CITY_IMPACT, fix=CITY_FIX)
    for name in ("stores","customers","riders"):
        col = name[:-1]+"_city"
        for city, count, total in a.query(f"""
            SELECT city,count(*),sum(count(*)) OVER () FROM {name} GROUP BY city ORDER BY city"""):
            a.add(f"dim.{name}.{city}", f"{name} / {city}", count, total, name)
        a.check(f"alias.{name}", f"Canonical mismatch against matched {name}",
                f"canonical IS DISTINCT FROM {col}", col+" IS NOT NULL", unit="matched rows",
                impact=CITY_IMPACT, fix=CITY_FIX)


def statuses(a):
    a.section = "07 Status and test flags"
    for status in ("DELIVERED","CANCELLED","REFUNDED"):
        cond = f"status='{status}'"
        a.check("raw."+status, status+" rows", cond, kind="Profile")
        a.check("test."+status, "Test rows / "+status, "qa", cond, kind="Expected",
                unit="status rows", impact=EFFECT, fix=FILTER)
        a.check("test_ids."+status, "Test IDs / "+status, cond, "qa",
                table="one_event", unit="test IDs", kind="Expected", example="order_id",
                impact=EFFECT, fix=FILTER)
    a.check("tests", "Flagged tests", "qa", kind="Expected", impact=EFFECT, fix=FILTER)
    a.check("qa.account", "Flag differs from observed QA customer rule",
            "qa IS DISTINCT FROM (customer_id='C_TEST_QA')", kind="Review",
            impact=EFFECT, fix="Check QA account ownership before inferring flags.")
    a.check("qa.pair", "Test ID matches a production ID after T to O substitution",
            """EXISTS (SELECT 1 FROM one_event p WHERE p.order_id='O'||substr(t.order_id,2)
                        AND NOT p.qa AND t.ist=p.ist AND p.store_id=t.store_id AND p.rider_id=t.rider_id)""",
            "qa", table="one_event t", unit="test IDs", kind="Expected", example="order_id",
            impact="Dropping ID prefixes merges tests with real orders.", fix="Preserve complete string IDs.")

    a.section = "08 Refund integrity"
    a.check("refund.suffix", "Refunds with a valid -R base", "original_id IS NOT NULL",
            REFUND, kind="Profile", example="concat(order_id,' -> ',original_id)")
    a.check("refund.raw_orphan", "Raw refund has no original placement",
            "NOT EXISTS (SELECT 1 FROM events p WHERE p.placement AND p.order_id=r.original_id)",
            REFUND, table="events r", impact=REF_IMPACT, fix=REF_FIX)
    a.check("refund.repeat", "Refund IDs repeated in source", "copies>1", table="refund_links",
            example=REF, kind="Duplicate", unit="refund IDs", impact=DUP_IMPACT, fix=DUP_FIX)
    a.check("refund.raw_gross", "Individual raw refund exceeds original GMV",
            "abs(r.gmv)>p.gmv", "r.status='REFUNDED'",
            table="events r JOIN one_event p ON r.original_id=p.order_id",
            unit="linked raw refunds", example="r.order_id",
            impact="Refund may exceed the sale.", fix="Check the original receipt and adjustment ledger.")
    for code, label, cond in [
        ("orphan","No unambiguous original","matched IS NULL"),
        ("status","Original not delivered or is a test","original_status<>'DELIVERED' OR sale_qa"),
        ("keys","Customer, store, city or rider mismatch",
         """customer_id IS DISTINCT FROM sale_customer OR store_id IS DISTINCT FROM sale_store
            OR canonical IS DISTINCT FROM sale_canonical OR rider_id IS DISTINCT FROM sale_rider"""),
        ("nonnegative","Non-negative refund amount","gmv>=0"),
        ("late_order","Refund at or before placement","ist<=placed_at"),
        ("exceeds","Individual refund exceeds gross GMV","abs(gmv)>sale_gmv"),
        ("full","Full refund equals GMV","abs(gmv)=sale_gmv"),
        ("partial","Partial refund below GMV","abs(gmv)<sale_gmv"),
        ("net","Refund exceeds GMV less discount","abs(gmv)>sale_gmv-sale_discount"),
        ("lag","Refund posts exactly six hours later","ist-placed_at=INTERVAL 6 HOURS"),
        ("band","Posting and placement differ on night/day","night<>sale_night"),
        ("launch","Posting and placement differ on launch side","post<>sale_post"),
        ("spill","Posted after the 16-week placement window","ist>=end_exclusive")]:
        temporal = code in ("lag","late_order","band","launch","spill")
        kind = ("Expected" if code in ("lag","band","launch","spill","full","partial")
                else "Review" if code=="net" else "Error")
        a.check("refund."+code, label, cond, table="refund_links", unit="refund IDs",
                example="concat(order_id,' ',placed_at,' -> ',ist)" if temporal else
                        "concat("+REF+",' discount ',sale_discount)", kind=kind,
                impact=REF_IMPACT if temporal else "Using the wrong refund basis can misstate returns.",
                fix=REF_FIX if temporal else "Reconcile gross vs paid amount and promo funding with finance. "
                "Do not cap or discard valid adjustments.")
    for code, label, cond, kind in [
        ("multiple","More than one distinct refund ID per base","refund_ids>1","Review"),
        ("gross","Summed distinct refunds exceed GMV","refund_amount>sale_gmv","Error"),
        ("naive","Raw refund sum exceeds GMV before replay check","raw_amount>sale_gmv","Risk")]:
        a.check("refund."+code, label, cond, table="refund_totals", unit="linked originals",
                kind=kind, example="""concat(original_id,' GMV ',sale_gmv,' raw ',raw_amount,
                                        ' verified ',refund_amount)""",
                impact="Repeated refunds can create apparent over-refunds.", fix=DUP_FIX)


def finance(a, costs):
    a.section = "09 Money, promotions and fees"
    for code, label, cond, scope, kind in [
        ("negative","Negative GMV, all events","gmv<0","true","Expected"),
        ("negative_order","Negative placement GMV","gmv<0","placement","Error"),
        ("zero","Zero GMV","gmv=0","true","Review"),
        ("discount_negative","Negative discounts","discount<0","true","Review"),
        ("discount_high","Discount above placement GMV","discount>gmv","placement",
         "Review" if a.one("SELECT count(*) FROM events WHERE placement AND NOT qa AND discount>gmv")[0]
         else "Expected"),
        ("discount_test","Test discount above GMV","discount>gmv","qa AND placement","Expected"),
        ("discount_prod","Non-test discount above GMV","discount>gmv",PROD,"Error"),
        ("refund_extras","Refund with nonzero discount or fee","discount<>0 OR fee<>0",REFUND,"Review"),
        ("promo_missing","Discount without promo","discount>0 AND nullif(trim(promo_code),'') IS NULL",
         "placement","Review"),
        ("promo_zero","Promo without discount","promo_code IS NOT NULL AND discount=0","placement","Review"),
        ("promo_band","Unexpected promo or inconsistent time band",
         "promo_code<>if(night,'NIGHT15','SAVE15')","placement AND promo_code IS NOT NULL","Review"),
        ("fee_negative","Negative fee","fee<0","true","Review"),
        ("fee_range","Fee outside observed values of 0, 15, 25","fee NOT IN (0,15,25)","true","Review"),
        ("fee_band","Fee inconsistent with observed day/night schedule",
         "(night AND fee NOT IN (0,25)) OR (NOT night AND fee<>15)","placement","Review")]:
        a.check("money."+code,label,cond,scope,kind=kind,example=FEE if "fee" in code else PRICE,
                impact=("Refunds are negative adjustments. Treating them as purchases distorts totals."
                        if code=="negative" else "These rows can misstate discounts or customer charges."),
                fix=(REF_FIX if code=="negative" else FILTER if kind=="Expected"
                     else "Reconcile charges with the pricing and promotion ledgers."))
    for fee, count, n, key in a.query("""
        SELECT fee,count(*),sum(count(*)) OVER(),min(order_id) FROM events GROUP BY fee ORDER BY fee"""):
        a.add(f"fees.{fee}", f"Fee INR {fee} including refunds and tests", count,n,"rows", examples=key)

    a.section = "10 Cost coverage"
    for field, expected in (("gross_margin_on_goods",0.22), ("packaging_cost_per_order",7),
                            ("night_store_cost_per_store_per_night_inr",2300)):
        value = costs.get(field)
        valid = type(value) in (int,float) and math.isfinite(value) and value == expected
        a.add("cost."+field, f"{field} missing or differs from v1.1", int(not valid), 1, "fields",
              "Pass" if valid else "Review", f"{field} = {value}",
              "" if valid else COST_IMPACT, "" if valid else COST_FIX,
              f"JSON number / expected {expected}")
    a.add("cost.notes", "cost_sheet.json notes", int(isinstance(costs.get("notes"),str)),1,
          "string fields", detail=costs.get("notes",""))
    a.check("cost.bad", "Invalid hour or missing/nonpositive rider rate",
            """NOT coalesce(regexp_full_match(hour,'[0-9]{1,2}') AND try_cast(hour AS INTEGER)
               BETWEEN 0 AND 23 AND money(rider_cost_per_order)>0,false)""",
            table="cost_rider_by_hour",example="concat(hour,' / ',rider_cost_per_order)",
            impact=COST_IMPACT,fix=COST_FIX)
    a.check("cost.hours", "Missing, repeated or unusable rider hour", "NOT usable",
            table="hour_cost",unit="hours",example="hr",impact=COST_IMPACT,fix=COST_FIX)
    a.check("cost.orders", "Placements missing a valid IST rider mapping", "NOT rider_cost_ok",
            "placement", impact=COST_IMPACT,fix=COST_FIX)
    a.check("cost.store", "Unresolved night store eligibility", "enabled IS NULL",
            "night AND post AND placement",impact=COST_IMPACT,fix=COST_FIX)
    for cost, hrs, k in a.query("""SELECT cost, string_agg(hr::VARCHAR, ', ' ORDER BY hr),count(*)
                               FROM hour_cost WHERE usable GROUP BY cost ORDER BY cost"""):
        a.add(f"rate.{cost}", f"Rider INR {cost} / order",k,24,"IST hours",detail="Hours "+hrs)


def experiment(a):
    a.section = "11 Experiment integrity and fee exposure"
    for name, n, denominator, lo, hi in a.query("""
        SELECT experiment_group,count(DISTINCT customer_id),
               (SELECT count(DISTINCT customer_id) FROM experiment_assignment),
               min(assigned_at),max(assigned_at) FROM experiment_assignment GROUP BY 1 ORDER BY 1"""):
        a.add("arm."+name, name+" assigned users",n,denominator,"assigned users",
              detail=f"Assignment dates {lo} to {hi}")
    def exp(code, label, cond, table, unit, scope="true", example="customer_id", kind="Error"):
        a.check("exp."+code,label,cond,scope,table=table,unit=unit,example=example,kind=kind,
                impact=EXP_IMPACT,fix=EXP_FIX)
    exp("duplicates","Users assigned multiple times","copies>1","assignments","assigned users")
    exp("inconsistent","Users with conflicting groups or dates","arms<>1 OR dates<>1",
        "assignments","assigned users")
    exp("invalid","Invalid or missing group",
        "experiment_group IS NULL OR experiment_group NOT IN ('free_delivery','control')",
        "experiment_assignment","assignments")
    exp("orphan","Assigned user missing in customer roster",
        "NOT EXISTS (SELECT 1 FROM customers c WHERE c.customer_id=a.customer_id)",
        "assignments a","assigned users")
    exp("missing","Roster customers without assignment",
        "NOT EXISTS (SELECT 1 FROM assignments a WHERE c.customer_id=a.customer_id)",
        "customers c","customers")
    exp("missing_ordered","Distinct non-test customer IDs without assignment",
        "NOT EXISTS (SELECT 1 FROM assignments a WHERE u.customer_id=a.customer_id)",
        "(SELECT DISTINCT customer_id FROM events WHERE NOT qa) u","ordering users")
    exp("date","Invalid date or assignment outside launch date",
        "try_strptime(assigned_at,'%Y-%m-%d') IS DISTINCT FROM launch",
        "experiment_assignment CROSS JOIN rules","assignments",kind="Review")
    exp("signup","Assignment before signup","assigned<try_cast(signup_date AS DATE)",
        "assignments JOIN customers USING(customer_id)","matched users")
    exp("raw_missing","Event without assignment, including tests","assignment_rows IS NULL",
        "events","rows",example="concat(order_id,' / ',customer_id)",kind="Expected"
        if not a.one("SELECT count(*) FROM events WHERE assignment_rows IS NULL AND qa IS NOT TRUE")[0]
        else "Error")
    exp("prod_missing","Non-test event without a unique valid group",
        "arm IS NULL OR assignment_rows<>1 OR arm NOT IN ('free_delivery','control')",
        "events","non-test rows","NOT qa",EVENT)
    exp("arm_switch","Order ID linked to conflicting groups","assignment_arms>1",
        "id_profile","IDs",example="order_id")
    exp("early","Post-launch night placement before assignment","ist::DATE<assigned",
        "one_event","placement IDs",PROD+" AND night AND post",EVENT)
    eligible = PROD + " AND post AND night AND ist::DATE>=assigned AND assignment_rows=1 AND enabled"
    exp("unclear","Post-launch night placement without verifiable eligibility",
        "NOT coalesce(("+eligible+") AND arm IN ('free_delivery','control'),false)",
        "one_event","placement IDs",PROD+" AND post AND night",EVENT)
    for arm, fee in (("free_delivery",0), ("control",25)):
        scope = eligible + f" AND arm='{arm}'"
        for short, status in (("delivered",DELIVERY),("cancelled",CANCEL)):
            exp(f"{arm}.{short}", f"{arm} {short} nights / fee differs from INR {fee}",
                f"fee IS DISTINCT FROM {fee}","one_event", "eligible IDs", scope+" AND "+status,
                FEE,"Review" if fee or short=="cancelled" else "Error")
        exp(arm+".raw",f"{arm} eligible night rows / fee differs from INR {fee}",
            f"fee IS DISTINCT FROM {fee}", "events", "eligible raw rows", scope, FEE,
            "Review" if fee else "Error")
    exp("control_free","Control nights showing zero fee","fee=0","one_event","control IDs",
        eligible+" AND arm='control'",FEE,"Review")
    exp("day","Day placement outside observed INR 15 rate","fee IS DISTINCT FROM 15",
        "one_event","day IDs",PROD+" AND NOT night",FEE,"Review")
    exp("leak","Zero fee outside assigned treatment nights",
        "fee=0 AND NOT coalesce(("+eligible+") AND arm='free_delivery',false)",
        "one_event","placement IDs",PROD,FEE,"Review")


def operations(a):
    a.section = "12 Operational validity and calendar"
    low, high = a.one("SELECT min(duration),max(duration) FROM events WHERE "+DELIVERY)
    for code, label, cond, scope in [
        ("duration","Missing, non-finite or nonpositive delivered minutes",
         "duration IS NULL OR NOT isfinite(duration) OR duration<=0",DELIVERY),
        ("unfinished","Duration on a cancellation or refund","duration IS NOT NULL","status<>'DELIVERED'"),
        ("promise","Invalid promise","promise IS NULL OR NOT isfinite(promise) OR promise<=0","placement"),
        ("signup","Placement before signup","ist::DATE<signup","placement AND signup IS NOT NULL"),
        ("before","Night placement before launch","night AND NOT post","placement"),
        ("disabled","Night placement at a disabled store","NOT enabled","night AND placement"),
        ("window","Placement outside release dates","ist<first_day OR ist>=end_exclusive","placement")]:
        a.check("ops."+code,label,cond,scope,example=TIME,impact=OPS_IMPACT,fix=OPS_FIX,
                detail=f"Observed delivered minutes {low:g} to {high:g}. Late is not invalid."
                if code=="duration" else "")
    for code, label, cond in [
        ("before","Refund posted at night before launch","night AND NOT post"),
        ("disabled","Refund posted at night for disabled store","night AND NOT enabled"),
        ("spill","Refund posted beyond the placement window","ist>=end_exclusive")]:
        a.check("ops.refund."+code,label,cond,REFUND,kind="Expected",example=TIME,
                impact=REF_IMPACT,fix=REF_FIX)
    a.check("days","Calendar days with no placements",
            "NOT EXISTS (SELECT 1 FROM events e WHERE e.placement AND e.ist::DATE=dt)",
            table="rules, LATERAL range(first_day, end_exclusive, INTERVAL 1 DAY) t(dt)",
            unit="dates",example="dt",impact=OPS_IMPACT,fix=OPS_FIX)
    gaps = a.query("""SELECT hr FROM range(24) t(hr) WHERE NOT EXISTS (
        SELECT 1 FROM events WHERE placement AND hour(ist)=hr) ORDER BY hr""")
    a.add("hours","Hours never observed on a placement", len(gaps),24,"IST hours",
          "Review" if gaps else "Pass", " and ".join(f"{hour:02}:00" for hour, in gaps),
          "An unconfirmed closure can be mistaken for missing data or zero demand." if gaps else "",
          "Confirm trading hours against operating schedules before imputing anything." if gaps else "")
    a.check("enabled","Night-enabled stores","try_cast(night_enabled AS BOOLEAN)",
            table="stores",unit="stores",kind="Profile",example="store_id")
    for name in ("attempts","delivered"):
        a.check("zero."+name, f"Enabled store-nights with zero non-test {name}",name+"=0",
                table="store_calendar",unit="store-nights",kind="Expected",
                example="concat(store_id,' / ',service_day)",
                impact="An orders-only join would hide fixed-cost exposure.",
                fix="Use the full enabled store calendar, including nights with no deliveries.")


def collect(db, files):
    costs, docs = load(db, files)
    audit = Audit(db)
    inventory(audit, files, docs, costs)
    duplicates(audit)
    times(audit)
    cities(audit)
    statuses(audit)
    finance(audit, costs)
    experiment(audit)
    operations(audit)
    return audit


def verify(a):
    """Check reconciliations independently of the report rendering."""
    n = a.n
    total = n("file.orders.csv")
    direct = a.one("SELECT count(*) FROM (SELECT DISTINCT * EXCLUDE(raw_row) FROM orders)")[0]
    checks = {
        "row coverage": total == a.one("SELECT count(*) FROM events")[0],
        "ID excess": total == n("ids") + n("extra"),
        "exact copies": total - direct == n("exact"),
        "timestamp sources": total == sum(r["count"] for r in a.rows
                                         if r["classification"]=="Format"),
        "city totals": total == sum(r["count"] for r in a.rows
                                    if r["check_id"].removeprefix("alias.").isdigit()),
        "direction totals": n("time.all.band")==n("time.false_night")+n("time.missed_night"),
        "launch totals": n("time.all.launch")==n("time.forward")+n("time.reverse"),
        "tests by status": n("tests")==sum(n("test."+s) for s in ("DELIVERED","CANCELLED","REFUNDED")),
        "calendar": a.keys["zero.attempts"]["denominator"]==n("enabled")*56,
    }
    if not n("dup.conflict") and not n("missing.orders.order_id"):
        checks["refund reconciliation"] = (
            n("raw.REFUNDED")==a.keys["refund.orphan"]["denominator"]+n("dup.REFUNDED"))
    for label, passed in checks.items():
        if not passed:
            raise RuntimeError(f"Audit reconciliation failed: {label}")
    return len(checks)


def overview(a):
    n = a.n
    def result(code):
        item = a.keys[code]
        pct = item["percent"]
        share = f"{float(pct):.4f}%" if pct else "n/a"
        return f"{item['count']:,} of {item['denominator']:,} ({share})"

    errors = [r["measure"] for r in a.rows if r["classification"]=="Error"]
    lines = [
        "# Zippto Night Owl | Data quality audit",
        "",
        f"**Scope**  {n('file.orders.csv'):,} source rows, six CSVs and three reference files. "
        "This is a read-only audit of release v1.1. No business KPIs or cleaned datasets were produced.",
        "",
        "## Findings that affect interpretation",
        "",
        f"- **Repeated IDs.** {n('repeated'):,} IDs recur. Surplus copies account for "
        f"{result('extra')} raw rows. {n('exact'):,} are identical across all columns. "
        f"Exact-row matching alone misses {n('variant'):,}. After IST and city normalization, "
        f"{n('dup.retained'):,} groups agree including the source label and "
        f"{n('dup.normalized'):,} agree when source is retained only as provenance. "
        f"{n('dup.conflict'):,} groups remain unresolved.",
        f"- **Clock interpretation.** Reading all clocks as local would switch day/night for "
        f"{result('time.all.band')} rows and the launch side for {result('time.all.launch')}. "
        f"Among distinct non-test placements, at least one copy changes the service window for "
        f"{result('unique.band.any')} and the launch side for {result('unique.launch.any')}.",
        f"- **Names.** {result('alias.total')} rows differ from the canonical spelling. "
        f"Unmapped rows total {n('alias.unknown'):,}. Use store IDs for location and the validated "
        "crosswalk in section 06 for labels.",
        f"- **Test activity.** {result('tests')} rows carry the test flag. "
        f"Of {n('money.discount_high'):,} placements with discount above GMV, "
        f"{n('money.discount_test'):,} are tests. Non-test placements with this problem total "
        f"{n('money.discount_prod'):,}. The observed QA customer is C_TEST_QA.",
        f"- **Refund checks.** {result('refund.naive')} linked originals appear over-refunded "
        f"if every copy is summed. With one verified copy per refund ID, {n('refund.gross'):,} "
        f"exceed gross GMV. **Confirm the refund basis** for {result('refund.net')} refund IDs "
        "above GMV less discount. The cost sheet does not specify who funds promos or the refund cap.",
        f"- **Posting lag.** {result('refund.lag')} refund IDs post six hours after placement. "
        f"This changes the day/night label on {n('refund.band'):,} and launch side on "
        f"{n('refund.launch'):,}. Keep {n('refund.spill'):,} postings beyond the order window linked.",
        f"- **Experiment.** Treatment fee exceptions on eligible delivered nights total "
        f"{result('exp.free_delivery.delivered')}. Control exceptions against the observed INR 25 "
        f"schedule total {result('exp.control.delivered')}. No outcome comparison was made.",
        f"- **Operations.** {result('zero.delivered')} enabled store-nights have no non-test delivery. "
        + (f"Hours with no placements across the entire release start at {a.keys['hours']['examples']} IST. "
           "Confirm service hours before treating a gap as lost records." if n('hours') else ""),
        "",
        "**Other failed validity checks**  " + (", ".join(errors) if errors else "None detected."),
        "",
        "## How to interpret the checks",
        "",
        "- A raw row is one CSV record, including copies, cancellations, tests and refund postings. "
        "A placement is DELIVERED or CANCELLED. A non-test placement excludes both tests and refunds. "
        "IDs in distinct-event checks require a consistent normalized payload. No raw row was removed.",
        "- Percentages use the denominator shown, rounded to six decimals in the CSV. Checks overlap. "
        "A zero count with no exposure is not a passed check. Examples are actual IDs. "
        "A # number identifies a one-based CSV data record, excluding the header.",
        "- **Duplicate** marks a confirmed repeat. **Alias** and **Format** describe representations. "
        "**Risk** measures what an incorrect procedure would change. **Expected** covers supported "
        "business behavior or flagged QA activity. **Review** needs a policy or schedule. "
        "**Error** indicates a failed validity rule. **Profile** describes the source.",
        "- Dates follow the dataset README and questions.md. The 112-day placement window runs "
        "3 August through 22 November 2026 inclusive. Launch is 28 September 2026 at 00:00 IST. "
        "Night is [00:00, 04:00) IST. An app clock has no offset and is interpreted as IST. "
        "A Z clock is UTC. IST is Asia/Kolkata (UTC+05:30). Matching instants on cross-source pairs support this interpretation. "
        "The naive comparison ignores Z. Any/all show the effect of choosing different copies.",
        "- CSV input is text to preserve evidence. The column table gives audited logical types. "
        "Money is decimal INR. Whitespace-only values count as missing. Date-only signup and "
        "assignment fields support calendar-day checks, without within-day sequencing.",
        "",
        "## Keys and relationships",
        "",
        "| Table | Candidate key and join rules |",
        "|---|---|",
        "| orders | Literal order_id identifies an event after replay checks. Keep prefixes. "
        "Only for a REFUNDED row, remove the final -R and join to the original order_id. |",
        "| customers | customer_id identifies a customer and links many orders to one signup. |",
        "| stores | store_id identifies a store and supplies city and night_enabled. |",
        "| riders | rider_id identifies a rider. Check the rider city independently of store city. |",
        "| experiment_assignment | customer_id should have one roster row, group and assigned_at date. "
        "Left join the customer roster to avoid dropping users without orders. |",
        "| cost_rider_by_hour | hour should be unique from 0 through 23. Join on the placement hour in IST. |",
        "",
    ]
    return lines


NOTES = {
    "01": "Paths are relative to data/raw. File hashes were compared before and after the audit.",
    "02": "Counts here measure missing fields. An empty promo and a missing duration on an undelivered event can be valid.",
    "04": "Exact, city only, clock/source only and all three differences partition the pairs. "
          "Separate counts of timestamp, city and source changes overlap. Original strings are compared "
          "on every other field. The lowest record number is used only for ID-level checks after agreement.",
    "05": "All ranges marked IST are converted. UTC and IST rows are counted before replay or status checks.",
    "06": "Quoted names retain trailing spaces. Trim and lowercase before alias lookup. "
          "Use the store city to validate the mapping. A missing customer match is distinct from a conflicting city.",
    "07": "Test counts by status are percentages of each raw status. ID counts use the distinct test population.",
    "08": "Refund amounts are negative. Compare their absolute values to positive original GMV. "
          "Check both individual IDs and cumulative adjustments by base ID. The raw sum deliberately includes replays.",
    "09": "Compare discounts to GMV on placements only. Negative refund rows do not have a discountable basket. "
          "The fee and promo patterns are empirical screens, not published tariffs.",
    "10": "The JSON checks compare with the values supplied in v1.1. Rider rates must be unique, positive and usable for each hour.",
    "11": "Eligibility uses a non-test placement on or after launch and assignment, during an IST night, "
          "at an enabled store, with a unique assignment. Delivered and cancelled fee fields are tested separately. "
          "A recorded fee does not prove collection. Zero is expected for treatment. INR 25 for control nights "
          "and INR 15 for day are observed patterns. No independent group field or assignment history exists on orders.",
    "12": "The grid includes every enabled store on all 56 nights from launch through 22 November. "
          "The store flag is assumed static. Attempts include non-test cancellations. Refunds never create demand. "
          "No arbitrary upper cutoff is imposed on delivery minutes.",
}


def render(a, checks):
    lines = overview(a)
    terminal = ["ZIPPTO NIGHT OWL | READ-ONLY AUDIT",
                "Count / denominator      Percent   Classification   Measure"]
    for section, group in groupby(a.rows, key=lambda r: r["section"]):
        lines.extend([f"## {section}", ""])
        terminal.append("\n"+section)
        if section[:2] in NOTES:
            lines.extend([NOTES[section[:2]],""])
        lines.extend(["| Check | Count | Denominator | % | Result | Evidence |",
                      "|---|---:|---:|---:|---|---|"])
        actions = {}
        for row in group:
            label = row["measure"]
            pct = row["percent"] or "n/a"
            num, base = row["count"], row["denominator"]
            kind = row["classification"]
            unit = row["unit"]
            terminal.append(f"{num:>9,} / {base:>9,}  {pct:>10}   {kind:<12}  {label} [{unit}]")
            if row["detail"] and not row["check_id"].startswith("file."):
                terminal.append("    " + row["detail"])
            if row["check_id"]=="hours" and num:
                terminal.append("    " + row["examples"] + " IST")
            evidence = []
            for field in ("examples", "detail"):
                item = row[field]
                if item:
                    evidence.append(str(item).replace("|", "\\|").replace("\n"," "))
            if row["business_impact"]:
                pair = (row["business_impact"],row["recommendation"])
                marker = actions.setdefault(pair, len(actions)+1)
                kind += f" ({marker})"
            info = "<br>".join(evidence) or "-"
            lines.append(f"| {label} | {num:,} | {base:,} {unit} | {pct} | {kind} | {info} |")
        lines.append("")
        if actions:
            lines.extend(["**Impact and recommended action**", ""])
            for (impact, action), marker in actions.items():
                lines.append(f"{marker}. {impact} {action}")
            lines.append("")
    env = f"Python {sys.version.split()[0]}, DuckDB {duckdb.__version__}"
    lines.extend(["## Reproduction", "",
                  f"Run from the project root with {env} and the pinned requirements.", "",
                  "```powershell", ".\\.venv\\Scripts\\python.exe src\\data_audit.py", "```", "",
                  "The driver reads the release notes, questions and cost JSON, loads six CSVs as text, "
                  "then executes sql/data_audit.sql on a new in-memory database. The SQL prepares "
                  "comparisons and the driver runs the checks. Only the two audit reports are written.",
                  "",f"Verified {checks} reconciliations and unchanged SHA-256 hashes for all input files. "
                  "The CSV contains the complete check IDs, percentages, examples and recommendations.", ""])
    terminal.append(f"\n{len(a.rows)} summary rows. {checks} reconciliations passed. "
                    "Raw file hashes unchanged. "+env)
    return "\n".join(lines), "\n".join(terminal)


def main():
    files = snapshot()
    with duckdb.connect(":memory:") as db:
        db.execute("SET threads=4; SET TimeZone='UTC'; SET preserve_insertion_order=true")
        audit = collect(db, files)
        checks = verify(audit)
        if files != snapshot():
            raise RuntimeError("The raw file inventory or content changed during this run.")
        markdown, terminal = render(audit, checks)
    csv_path = REPORTS / "data_quality_summary.csv"
    md_path = REPORTS / "data_quality_audit.md"
    REPORTS.mkdir(exist_ok=True)
    for output in (csv_path, md_path):
        if output.resolve().parent != REPORTS.resolve() or output.resolve().is_relative_to(RAW.resolve()):
            raise ValueError(f"Unsafe report path: {output}")
    with csv_path.open("w",encoding="utf-8",newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=list(audit.rows[0]),lineterminator="\n")
        writer.writeheader()
        writer.writerows(audit.rows)
    md_path.write_text(markdown, encoding="utf-8", newline="\n")
    print(terminal)
    print(md_path.relative_to(ROOT), csv_path.relative_to(ROOT), sep="\n")


if __name__ == "__main__":
    main()
