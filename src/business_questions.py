"""Regenerate M3 from the existing database. No upstream tables or files are changed."""
from __future__ import annotations

import csv
import json
import math
import re
from collections import Counter, defaultdict
from datetime import datetime, timedelta, timezone
from decimal import Decimal as D
from fractions import Fraction
from pathlib import Path
from tempfile import TemporaryDirectory

import duckdb
import pyarrow.parquet as pq

ROOT = Path(__file__).resolve().parents[1]
RAW = ROOT / "data" / "raw"
DATA = ROOT / "data" / "processed"
REPORTS = ROOT / "reports"
DB = DATA / "zippto.duckdb"
SQL = ROOT / "sql" / "business_questions.sql"
IST = timezone(timedelta(hours=5, minutes=30))
LAUNCH = datetime(2026, 9, 28)
BANDS = ("Night", "Day")
QUESTIONS = tuple(range(1, 13))


def check(condition, label):
    if not condition:
        raise ValueError("Answer validation failed for " + label)


def source(name):
    path, = RAW.rglob(name)
    return path


def questions():
    text = source("questions.md").read_text(encoding="utf-8-sig")
    original = {int(i): q.strip() for i, q in re.findall(r"^(\d+)\.\s+(.+)$", text, re.M)}
    check(tuple(original) == QUESTIONS, "official question inventory")
    return original


def statements():
    sql = SQL.read_text(encoding="utf-8")
    blocks = re.split(r"(?=^-- Q\d+ \|)", sql, flags=re.M)[1:]
    result = {int(re.match(r"-- Q(\d+)", b)[1]): b.strip() for b in blocks}
    check(len(blocks) == len(QUESTIONS) and tuple(result) == QUESTIONS, "SQL inventory")
    return result


def execute(db, statement):
    cur = db.execute(statement)
    keys = [f[0] for f in cur.description]
    return [dict(zip(keys, row, strict=True)) for row in cur.fetchall()]


def rows(name, fields):
    reader = pq.ParquetFile(DATA / f"{name}.parquet")
    for batch in reader.iter_batches(batch_size=16384, columns=fields.split()):
        yield from zip(*(col.to_pylist() for col in batch.columns), strict=True)


def local_time(value):
    parsed = datetime.fromisoformat(value)
    return parsed.astimezone(IST).replace(tzinfo=None) if parsed.tzinfo else parsed


def period_for(ts):
    return "Night" if ts.hour < 4 else "Day"


def ratio(a, b, scale=1):
    return Fraction(a)*scale/Fraction(b) if b else None


def raw_check(lineage, order_ids, refund_ids):
    """Audit literal CSV rows, without exclusion reasons or the DuckDB classifier."""
    path = source("orders.csv")
    copies, by_status = Counter(), Counter()
    delivered, refunds = set(), set()
    utc = tests = cancelled = 0
    with path.open(encoding="utf-8-sig", newline="") as f:
        for i, row in enumerate(csv.DictReader(f), start=1):
            key, stamp = row["order_id"], row["created_at"]
            check(lineage.pop(i, None) == (key, stamp), f"source record {i}")
            utc += stamp.endswith("Z")
            copies[key] += 1
            if copies[key] > 1:
                by_status[row["status"]] += 1
            elif row["is_test"].lower() == "true":
                tests += 1
            elif row["status"] == "CANCELLED":
                cancelled += 1
            elif row["status"] == "DELIVERED":
                delivered.add(key)
            elif row["status"] == "REFUNDED":
                refunds.add(key)
    check(not lineage, "no extra processed record numbers")
    check(delivered == order_ids and refunds == refund_ids, "raw membership by literal ID")
    # Revisit only the repeated IDs for full-field equality. No row hashing.
    repeated = {key for key, n in copies.items() if n > 1}
    seen = set()
    exact = 0
    with path.open(encoding="utf-8-sig", newline="") as f:
        records = csv.reader(f)
        pos = next(records).index("order_id")
        for fields in records:
            if fields[pos] in repeated:
                payload = tuple(fields)
                exact += payload in seen
                seen.add(payload)
    raw = sum(copies.values())
    surplus = raw - len(copies)
    check(raw == surplus+tests+cancelled+len(order_ids)+len(refund_ids), "order conservation")
    q10 = dict(surplus_rows=surplus, exact_copies=exact, variant_copies=surplus-exact,
               repeated_ids=len(repeated), delivered_copies=by_status["DELIVERED"],
               cancelled_copies=by_status["CANCELLED"], refund_copies=by_status["REFUNDED"])
    q11 = dict(utc_rows=utc, raw_rows=raw, source_records=raw)
    return q10, q11, tests, cancelled


def independent():
    """Second calculation using original clocks, signed adjustments and scheduled costs."""
    costs = json.loads(source("cost_sheet.json").read_text(encoding="utf-8-sig"), parse_float=D)
    with source("cost_rider_by_hour.csv").open(encoding="utf-8-sig", newline="") as f:
        rates = {int(r["hour"]): D(r["rider_cost_per_order"]) for r in csv.DictReader(f)}
    stores = dict(rows("dim_stores", "store_id city"))
    assignment = {}
    for user, group in rows("dim_experiment", "customer_id experiment_group"):
        check(user not in assignment and group in ("free_delivery","control"), "unique assigned user")
        assignment[user] = group
    refunds = Counter()
    refund_ids = set()
    lineage = {}
    for line, key, stamp, amount in rows("fact_refunds", "raw_row refund_id created_at_raw raw_refund_gmv"):
        check(key.endswith("-R") and amount < 0 and key not in refund_ids, "unique negative refund")
        refund_ids.add(key)
        refunds[key.removesuffix("-R")] -= amount
        lineage[line] = (key, stamp)
    for line, key, stamp in rows("exclusion_log", "raw_row order_id created_at_raw"):
        check(line not in lineage, "exclusion disjoint from refunds")
        lineage[line] = (key, stamp)

    by_band = {band:Counter() for band in BANDS}
    by_city = defaultdict(Counter)
    customers = Counter()
    demand = Counter()
    orders = set()
    weeks = set()
    before_refunds = D(0)
    for (line, key, stamp, store, user, amount, discount, fee, minutes, promise, linked) in rows(
        "fact_orders", "raw_row order_id created_at_raw store_id customer_id gmv discount delivery_fee "
                       "delivered_minutes promised_minutes refund_amount"
    ):
        check(key not in orders and line not in lineage, "unique delivery and source row")
        check(linked == refunds[key], "linked amounts by ID")
        lineage[line] = (key, stamp)
        orders.add(key)
        ts = local_time(stamp)
        weeks.add((ts.date()-datetime(2026,8,3).date()).days//7+1)
        if ts < LAUNCH:
            before_refunds += linked
            continue
        band = period_for(ts)
        stats = by_band[band]
        city = by_city[stores[store]]
        stats["n"] += 1
        stats["gmv"] += amount
        stats["refunds"] += refunds[key]
        stats["equal"] += minutes == promise
        stats["on_time"] += minutes <= promise
        city["gross"] += amount
        city["refunds"] += refunds[key]
        variable = ((amount-discount)*costs["gross_margin_on_goods"] + fee
                    - rates[ts.hour] - costs["packaging_cost_per_order"])
        stats["cm"] += variable
        if band == "Night":
            check(user in assignment, "night customer assignment")
            customers[user] += 1
            city["night"] += 1
            city["cm"] += variable
            demand[store,ts.date()] += 1
    check(weeks == set(range(1,17)), "16 study weeks")
    check(refunds.keys() <= orders, "no unmatched refund")
    check(sum(refunds.values()) == before_refunds + sum(by_band[b]["refunds"] for b in BANDS),
          "refund coverage")
    calendar = set()
    scheduled = D(0)
    for store, date, count, fixed in rows("fact_store_nights", "store_id night_date delivered_orders fixed_cost_inr"):
        check((store,date) not in calendar and demand[store,date] == count, "calendar demand")
        check(fixed == costs["night_store_cost_per_store_per_night_inr"], "scheduled unit cost")
        calendar.add((store,date))
        by_city[stores[store]]["cm"] -= fixed
        by_band["Night"]["cm"] -= fixed
        scheduled += fixed
    enabled = {key for key, flag in rows("dim_stores", "store_id night_enabled") if flag}
    dates = (datetime(2026,11,22)-LAUNCH).days+1
    check(calendar == {(s, LAUNCH.date()+timedelta(days=i)) for s in enabled for i in range(dates)}
          and demand.keys() <= calendar, "full schedule")
    q10, q11, tests, cancelled = raw_check(lineage, orders, refund_ids)
    night, day = (by_band[k]["n"] for k in BANDS)
    post = night+day
    result = {1:[dict(delivered_orders=len(orders))], 2:[],
              3:[dict(night_orders=night, day_orders=day, all_orders=post,
                      night_share_pct=ratio(night,post,100))], 4:[], 5:[], 6:[], 9:[], 10:[q10], 11:[q11]}
    net = {c:t["gross"]-t["refunds"] for c,t in by_city.items()}
    for c in sorted(net,key=lambda c:(-net[c], c)):
        t = by_city[c]
        result[2].append(dict(city_rank=1+sum(v>net[c] for v in net.values()), city=c,
                              original_gmv=t["gross"], refunds=t["refunds"], net_gmv=net[c]))
    check(sum(net.values()) == sum(t["gmv"]-t["refunds"] for t in by_band.values()), "net city totals")
    for band, t in by_band.items():
        n, g, r = t["n"], t["gmv"], t["refunds"]
        result[4].append(dict(period=band,original_gmv=g,orders=n,aov=ratio(g,n)))
        result[5].append(dict(period=band,on_time=t["on_time"],at_promise=t["equal"],orders=n,
                              on_time_pct=ratio(t["on_time"],n,100)))
        result[6].append(dict(period=band,total_cm=t["cm"],orders=n,cm_per_order=ratio(t["cm"],n)))
        result[9].append(dict(period=band,refunds=r,original_gmv=g,refund_pct=ratio(r,g,100)))
    unit = {c:ratio(t["cm"],t["night"]) for c,t in by_city.items() if t["night"]}
    worst = min(unit,key=lambda c:(unit[c],c))
    result[7] = [dict(city=worst,total_cm=by_city[worst]["cm"],orders=by_city[worst]["night"],
                      cm_per_order=unit[worst])]
    repeat = sum(v>1 for v in customers.values())
    result[8] = [dict(repeat_customers=repeat,night_customers=len(customers),
                      repeat_pct=ratio(repeat,len(customers),100))]
    users, volumes, inactive = Counter(), Counter(), Counter()
    for user, group in assignment.items():
        users[group] += 1
        volumes[group] += customers[user]
        inactive[group] += customers[user] == 0
    f, c = "free_delivery","control"
    check(sum(volumes.values())==night and sum(users.values())-sum(inactive.values())==len(customers),
          "assignment and customer reconciliation")
    fr, cr = (ratio(volumes[g],users[g]) for g in (f,c))
    result[12] = [dict(free_orders=volumes[f],free_users=users[f],free_zero=inactive[f],
                       control_orders=volumes[c],control_users=users[c],control_zero=inactive[c],
                       free_delivery_rate=fr,control_rate=cr,relative_lift_pct=(fr/cr-1)*100 if cr else None)]
    support = dict(tests=tests,cancelled=cancelled,refunds=len(refund_ids),post=post,
                   schedule=len(calendar),fixed=scheduled,net=sum(net.values()),
                   city_units=unit,pre=len(orders)-post,assignments=len(assignment))
    return result,support


def compare(q, sql_result, reference):
    check(len(sql_result)==len(reference), f"Q{q} result length")
    for actual, expected in zip(sql_result,reference,strict=True):
        check(actual.keys()==expected.keys(), f"Q{q} returned columns")
        for name, target in expected.items():
            value = actual[name]
            if isinstance(target,Fraction):
                match = value is not None and math.isclose(value,float(target),rel_tol=1e-13,abs_tol=1e-13)
            else:
                match = value == target
            check(match, f"Q{q} {name} SQL {value} vs Python {target}")


def reconcile(db, answers, reference, support):
    for q in QUESTIONS:
        compare(q,answers[q],reference[q])
    # The ledger includes expenses with no order. Never let those enlarge the denominator.
    coverage = db.execute("""
        WITH ledger AS (
            SELECT order_id, count(*) AS copies FROM economics_ledger
            WHERE order_id IS NOT NULL GROUP BY order_id
        ), population AS (
            SELECT order_id FROM fact_orders WHERE is_post_launch
        )
        SELECT count(*) FROM population p FULL JOIN ledger l USING(order_id)
        WHERE p.order_id IS NULL OR l.order_id IS NULL OR l.copies<>1
    """).fetchone()[0]
    check(coverage==0,"exact post-launch order membership in ledger")
    fixed, residual = db.execute("""
        SELECT sum(allocated_night_store_cost)+sum(idle_cost),
               sum(variable_contribution)-sum(contribution_margin)
        FROM economics_ledger
    """).fetchone()
    check(fixed==residual==support["fixed"],"full fixed-cost reconciliation")
    check(db.execute("""
        SELECT count(*)=count(DISTINCT customer_id) FROM dim_experiment
    """).fetchone()[0], "one row per assigned customer")
    check(db.execute("""
        SELECT count(*)=count(DISTINCT order_id) FROM fact_orders
    """).fetchone()[0], "one row per delivered order")
    check(db.execute("""
        SELECT count(*) FROM (
            SELECT customer_id FROM fact_orders WHERE is_post_launch AND is_night
        ) n LEFT JOIN dim_experiment a USING (customer_id)
        WHERE a.experiment_group IS NULL
    """).fetchone()[0]==0,"every night customer assigned")
    check(sum(x["net_gmv"] for x in answers[2])==support["net"],"all-city net GMV")
    check(sum(x["refunds"] for x in answers[2])==sum(x["refunds"] for x in answers[9]),
          "refund totals by city and period")
    check(answers[11][0]["raw_rows"]==answers[11][0]["source_records"],"source record uniqueness")


METHOD = {
    1: ("fact_orders", "Count every cleaned delivery once.",
        "The delivery fact already excludes duplicates, tests, cancellations and separate refund events. Include all 16 weeks."),
    2: ("fact_orders", "Sum net_gmv within canonical city and rank the totals from highest to lowest.",
        "Use the original order city and placement date. Net GMV subtracts linked refunds, without deducting discounts."),
    3: ("fact_orders", "Divide night deliveries by all post-launch deliveries and multiply by 100.",
        "Night is 00:00 inclusive through 04:00 exclusive in IST. The remaining deliveries are day."),
    4: ("fact_orders", "Divide the sum of gross GMV by deliveries separately in each period.",
        "Use the original basket value before discounts and refunds. Exclude fees."),
    5: ("fact_orders", "Count deliveries within the promise, divide by deliveries in that period and multiply by 100.",
        "Equality counts as on time. Both minute fields are complete for delivered orders."),
    6: ("economics_ledger", "Sum official contribution, including idle store-night expenses, then divide by the count of non-null order IDs.",
        "The ledger is already post-launch. Use the cost sheet's discounted goods base plus fees, less rider, packaging and fixed costs. Refunds stay outside official CM."),
    7: ("economics_ledger", "Compute the ratio of total night contribution to night deliveries in each city and take the lowest ratio.",
        "Idle expenses enter the numerator. A city with no deliveries has no unit margin. Resolve a tie alphabetically."),
    8: ("fact_orders", "Count night deliveries by customer. Divide customers with at least two by customers with at least one and multiply by 100.",
        "Only post-launch night deliveries count. A day purchase cannot qualify a customer or make them repeat."),
    9: ("fact_orders", "Divide the sum of positive linked refunds by original GMV within each placement period and multiply by 100.",
        "Attribute every adjustment to its purchase, including later postings. This is a rupee-weighted rate."),
    10: ("exclusion_log", "Count all rows classified as exact or variant duplicate copies. Show repeated IDs and status counts separately.",
         "The cleaning pass compared normalized fields before removing surplus copies. Literal refund IDs remain separate. Include copies of tests and cancellations."),
    11: ("fact_orders, fact_refunds, exclusion_log", "Read every original timestamp once with UNION ALL across the three disjoint outputs. Count the Z suffix.",
         "Raw UTC is encoded with a trailing Z. UNION ALL preserves copies, and the record numbers verify that every raw row appears once."),
    12: ("dim_experiment, fact_orders", "Count eligible night deliveries by user before the left join. Divide arm orders by all assigned users in that arm. Compute 100 times the free-to-control rate ratio less 100.",
         "Use every assignment, including zero-order users. This is descriptive lift only. A zero control rate would make relative lift undefined."),
}


def plain(x):
    if isinstance(x,D):
        return format(x,"f")
    return str(x)


def display_number(x, places=2):
    return f"{x:,.{places}f}"


def currency(x):
    return ("−" if x<0 else "") + "₹" + display_number(abs(x))


def numeric_fields(q, results):
    """Return SQL values, display strings and the integer or decimal operands for exact division."""
    first = results[0]
    if q in (1,10,11):
        key = {1:"delivered_orders",10:"surplus_rows",11:"utc_rows"}[q]
        value = first[key]
        return plain(value), f"{value:,}", "", "", plain(value)
    if q==2:
        amounts = [f"{r['city_rank']}. {r['city']} {plain(r['net_gmv'])}" for r in results]
        display = [f"{r['city_rank']}. {r['city']} {currency(r['net_gmv'])}" for r in results]
        return " / ".join(amounts)," / ".join(display),"",""," / ".join(amounts)
    if q==12:
        f, c = first["free_delivery_rate"], first["control_rate"]
        lift = first["relative_lift_pct"]
        nf, df = first["free_orders"], first["free_users"]
        nc, dc = first["control_orders"], first["control_users"]
        # Cross-products retain the exact lift even when both rates repeat.
        delta, base = nf*dc-nc*df, nc*df
        return (f"free_delivery {f} / control {c} / lift {lift}%",
                f"free_delivery {f:.6f} / control {c:.6f} / lift {lift:+.2f}%",
                f"free_delivery {nf} / control {nc} / lift cross-product difference {delta}",
                f"free_delivery {df} / control {dc} / lift control cross-product {base}",
                f"free_delivery {nf}/{df} / control {nc}/{dc} / lift (100 × {delta}/{base})%")
    key, num, den, pct = {
        3: ("night_share_pct","night_orders","all_orders",True),
        4: ("aov","original_gmv","orders",False),
        5: ("on_time_pct","on_time","orders",True),
        6: ("cm_per_order","total_cm","orders",False),
        7: ("cm_per_order","total_cm","orders",False),
        8: ("repeat_pct","repeat_customers","night_customers",True),
        9: ("refund_pct","refunds","original_gmv",True),
    }[q]
    parts = []
    for row in results:
        label = row.get("period", row.get("city",""))
        prefix = label+" " if label else ""
        a,b = plain(row[num]),plain(row[den])
        value = row[key]
        parts.append((prefix+plain(value)+("%" if pct else ""),
                      prefix+(display_number(value)+"%" if pct else currency(value)),
                      prefix+a,prefix+b,
                      prefix+(f"(100 × {a}/{b})%" if pct else f"{a}/{b}")))
    return tuple(" / ".join(column) for column in zip(*parts))


def answer_rows(original, sql, results):
    records = []
    for q in QUESTIONS:
        exact, display, num, den, expression = numeric_fields(q,results[q])
        tables, method, assumptions = METHOD[q]
        records.append(dict(question_number=q, original_question=original[q],exact_answer=exact,
                            presentation_answer=display, exact_expression=expression,
                            numerator=num,denominator=den,source_tables=tables,methodology=method,
                            assumptions=assumptions,sql_query=sql[q],
                            sql_results=json.dumps(results[q],default=plain,ensure_ascii=False)))
    return records


def grid(records):
    fields = list(records[0])
    lines = ["| "+" | ".join(fields)+" |", "|"+ "---|"*len(fields)]
    lines.extend("| "+" | ".join(plain(r[k]) for k in fields)+" |" for r in records)
    return "\n".join(lines)


def answer_markdown(records, results):
    lines = [
        "# Zippto Night Owl | Official business questions",
        "", "## Executive summary", "",
        "| No. | Original question | Answer |","|---|---|---|",
    ]
    for r in records:
        lines.append(f"| Q{r['question_number']} | {r['original_question']} | {r['presentation_answer']} |")
    lines += [
        "", "## Reading the answers", "",
        "The post-launch window runs from midnight on 28 September through 22 November 2026 IST. "
        "Order periods follow the placement clock. Each section contains one standalone DuckDB statement "
        "for `data/processed/zippto.duckdb`. No preparatory SQL or session variables are required.",
        "", "Counts are integers and currency is INR. Percentage values are on a 0–100 scale, with "
        "relative lift measured against control. The display rounds only the final answers. "
        "SQL output preserves the returned digits. Exact expressions retain the operands of recurring "
        "ratios so they can be evaluated without intermediate rounding. "
        "See the [CSV with complete queries](answer_table.csv) and [independent checks](answer_validation.md).",
    ]
    for r in records:
        q = r["question_number"]
        lines += ["", f"## Q{q}. {r['original_question']}", "", "**"+r["presentation_answer"]+"**", "",
                  r["methodology"]+" "+r["assumptions"], "",
                  "**Sources**  " + ", ".join("`"+t+"`" for t in r["source_tables"].split(", ")), ""]
        if r["denominator"]:
            lines += ["| Numerator | Denominator |","|---|---|",
                      f"| {r['numerator']} | {r['denominator']} |", "",
                      "**Exact calculation**  "+r["exact_expression"], ""]
        lines += ["**SQL result**", "", grid(results[q]), "", "```sql",r["sql_query"],"```"]
    return "\n".join(lines)+"\n"


def validation_notes(results, support):
    def first(q):
        return results[q][0]
    def per(q, phrase):
        return " / ".join(phrase.format(**row) for row in results[q])
    q1,q3,q8,q10,q11,q12 = (first(i) for i in (1,3,8,10,11,12))
    users = q12["free_users"]+q12["control_users"]
    return {
        1: (f"{q11['raw_rows']:,} raw − {q10['surplus_rows']:,} surplus − {support['tests']:,} tests "
            f"− {support['cancelled']:,} cancellations − {support['refunds']:,} adjustments = "
            f"{q1['delivered_orders']:,} deliveries. Pre-launch {support['pre']:,}, post-launch {support['post']:,}."),
        2: (f"Rank and amounts match independent store-city totals. Combined net GMV ₹{support['net']:,.2f} "
            "equals gross GMV less signed adjustments converted to positive refunds."),
        3: (f"Night {q3['night_orders']:,} and day {q3['day_orders']:,} sum to {q3['all_orders']:,}. "
            f"Shares {q3['night_share_pct']:.8f}% and {100*q3['day_orders']/q3['all_orders']:.8f}% sum to 100%."),
        4: per(4,"{period} ₹{original_gmv:,.2f} / {orders:,}"),
        5: per(5,"{period} {on_time:,} / {orders:,}, including {at_promise:,} exactly on time"),
        6: (per(6,"{period} ₹{total_cm:,.4f} / {orders:,}").replace("₹-","−₹") +
            f". Calendar cost ₹{support['fixed']:,.2f} across {support['schedule']:,} store-nights. "
            "All eligible IDs occur exactly once in the ledger."),
        7: "Night CM per delivery, lowest first. " + " / ".join(
            f"{city} {currency(float(value))}" for city,value in
            sorted(support["city_units"].items(),key=lambda item:item[1])),
        8: (f"{q8['repeat_customers']:,} repeat customers plus "
            f"{q8['night_customers']-q8['repeat_customers']:,} one-time customers "
            f"equals {q8['night_customers']:,} night customers."),
        9: per(9,"{period} ₹{refunds:,.2f} / ₹{original_gmv:,.2f}")+
           ". Matched every refund to its original order and reconciled city and period totals.",
        10: (f"{q10['exact_copies']:,} exact + {q10['variant_copies']:,} variants = {q10['surplus_rows']:,} surplus. "
             f"{q10['repeated_ids']:,} IDs repeat. Delivered {q10['delivered_copies']:,}, "
             f"cancelled {q10['cancelled_copies']:,}, refunded {q10['refund_copies']:,}."),
        11: (f"{q11['utc_rows']:,} UTC + {q11['raw_rows']-q11['utc_rows']:,} local = {q11['raw_rows']:,}. "
             "Every original record number, literal ID and timestamp matched the CSV."),
        12: (f"free_delivery {q12['free_orders']:,} / {q12['free_users']:,} "
             f"({q12['free_zero']:,} zero) and control {q12['control_orders']:,} / {q12['control_users']:,} "
             f"({q12['control_zero']:,} zero). All {users:,} assigned users included. "
             f"Orders sum to {q12['free_orders']+q12['control_orders']:,}. "
             f"Relative lift {q12['relative_lift_pct']:+.12f}% from unrounded arm rates."),
    }


def validation_markdown(results, reference, notes):
    lines = [
        "# Zippto Night Owl | M3 answer validation", "",
        "**All twelve statements matched the independent calculation.** These are internal checks. "
        "No external answer key was provided.", "",
        "The first calculation executes the SQL against the read-only DuckDB database. "
        "The second reads Phase 2 Parquet files with PyArrow. Python parses the original clocks, "
        "uses a fixed IST offset of +05:30 and rebuilds the time windows. It uses store IDs to "
        "recover cities, sums negative refund events by base ID, and recomputes contribution using "
        "the two source cost files and the full store-night calendar. The reference path uses neither "
        "the economics tables nor SQL-derived answer values.", "",
        "Two direct CSV passes check the raw record inventory and full-field duplicates. "
        "Counts, group names, rank order and monetary totals must match exactly. For repeating ratios "
        "Python uses exact fractions. DuckDB division is checked to relative or absolute tolerance "
        "1e-13 before any display formatting. All source rows, ledger IDs and assignments are reconciled.", "",
        "| Question | Check | Supporting evidence |","|---|---|---|",
    ]
    lines += [f"| Q{q} | PASS | {notes[q]} |" for q in QUESTIONS]
    lines += ["", "## Numerical comparisons", "",
              "Exact fractions in the Python column are already scaled to percentage points for rates.",
              "", "| Question | Slice | Measure | DuckDB | Independent Python |",
              "|---|---|---|---:|---:|"]
    for q in QUESTIONS:
        for actual, independent_row in zip(results[q],reference[q],strict=True):
            label = actual.get("period",actual.get("city","All"))
            for field, expected in independent_row.items():
                if not isinstance(expected,str):
                    lines.append(f"| Q{q} | {label} | {field} | {plain(actual[field])} | {expected} |")
    lines += [
        "", "## Boundary checks and reproduction", "",
        "Tests cover the inclusive launch instant, midnight and 03:59:59 IST, the exclusive 04:00 cutoff, "
        "exactly promised deliveries, one versus two night purchases, missing demand, refund weighting "
        "and assignments with no night orders. Q12 is descriptive. No significance test is included.",
        "", "```powershell", ".\\.venv\\Scripts\\python.exe src\\business_questions.py",
        ".\\.venv\\Scripts\\python.exe -m pytest -v", "```","",
        "The source for each standalone statement is [business_questions.sql](../sql/business_questions.sql).",
    ]
    return "\n".join(lines)+"\n"


def update_log():
    path = REPORTS / "ai_judgment_log.md"
    marker = "<!-- business-questions:begin -->"
    original = path.read_text(encoding="utf-8")
    if marker in original:
        return original
    return original.rstrip()+"\n\n"+marker+"""
## Phase 4 · Official answer checks

- Reassembled the original clocks from the delivery, refund and exclusion tables. Compared every raw record number, ID and timestamp with orders.csv. Counted surplus copies separately from distinct repeated IDs and full-field copies.
- Used the official contribution ledger, including cost-only entries. Recomputed margins independently with Decimal from the original rates and scheduled costs. Ranked cities on contribution per night delivery.
- Pre-aggregated eligible orders before joining the complete assignment roster. Checked both user denominators, zero-order counts and relative lift using exact fractions.
- No upstream calculation needed correction. The [validation report](answer_validation.md) records the comparisons. The lift is descriptive only.
<!-- business-questions:end -->
"""


def main():
    original, sql = questions(), statements()
    with duckdb.connect(str(DB),read_only=True) as db:
        results = {q:execute(db,statement) for q,statement in sql.items()}
        reference,support = independent()
        reconcile(db,results,reference,support)
    records = answer_rows(original,sql,results)
    notes = validation_notes(results,support)
    with TemporaryDirectory(prefix=".m3-",dir=REPORTS) as tmp:
        stage = Path(tmp)
        with (stage/"answer_table.csv").open("w",encoding="utf-8",newline="") as stream:
            writer = csv.DictWriter(stream,fieldnames=list(records[0]),lineterminator="\n")
            writer.writeheader()
            writer.writerows(records)
        for name, text in (("answer_table.md",answer_markdown(records,results)),
                           ("answer_validation.md",validation_markdown(results,reference,notes)),
                           ("ai_judgment_log.md",update_log())):
            (stage/name).write_text(text,encoding="utf-8",newline="\n")
        for path in sorted(stage.iterdir()):
            target = REPORTS/path.name
            if not target.exists() or target.read_bytes()!=path.read_bytes():
                path.replace(target)
    print("ZIPPTO NIGHT OWL | M3 | Official questions and independent checks")
    for r in records:
        q = r["question_number"]
        print(f"\nQ{q}. {r['original_question'].replace('**','')}")
        print(r["presentation_answer"].replace("₹","INR ").replace("−","-"))
        print("PASS | "+notes[q].replace("₹","INR ").replace("−","-"))
    print("\n12/12 SQL answers independently verified. See reports/answer_table.md, "
          "reports/answer_table.csv and reports/answer_validation.md.")


if __name__=="__main__":
    main()
