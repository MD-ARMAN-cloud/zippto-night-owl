"""Phase 3. Build post-launch unit economics and independently verify the results."""
from __future__ import annotations

import csv
import hashlib
import json
import math
from collections import Counter, defaultdict
from datetime import date
from decimal import Decimal as D
from pathlib import Path
from tempfile import TemporaryDirectory

import duckdb
import pyarrow.parquet as pq

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data" / "processed"
RAW = ROOT / "data" / "raw"
REPORTS = ROOT / "reports"
DATABASE = DATA / "zippto.duckdb"
SQL = ROOT / "sql" / "unit_economics.sql"
FACTS = {"fact_order_economics": "order_id", "fact_store_night_economics": "store_id, night_date"}
GRAINS = {
    "overall": (["overall"], []),
    "city": (["city"], ["city"]),
    "hour": (["hour", "city_hour"], ["city", "order_hour"]),
    "week": (["week", "city_week"], ["city", "launch_week_number"]),
    "store": (["store"], ["city", "store_id"]),
    "experiment": (["experiment"], ["experiment_group"]),
}
ADDITIVE = ("delivered_orders", "gmv", "discounts", "refunds", "net_gmv", "discounted_gmv",
            "delivery_fee_revenue", "goods_revenue", "net_revenue", "rider_costs", "packaging_costs",
            "fixed_store_costs", "variable_contribution", "total_contribution_margin")
METRICS = [*ADDITIVE, "unique_customers", "allocated_fixed_costs", "unallocated_fixed_costs",
           "contribution_margin_per_order", "margin_pct_net_revenue", "aov", "fixed_cost_per_order"]


def query(db, sql):
    cur = db.execute(sql)
    names = [col[0] for col in cur.description]
    return [dict(zip(names, values, strict=True)) for values in cur.fetchall()]


def ensure(ok, label):
    if not ok:
        raise ValueError(f"Unit economics validation failed: {label}")


def inputs():
    sheet, = RAW.rglob("cost_sheet.json")
    costs = json.loads(sheet.read_text(encoding="utf-8-sig"), parse_float=D, parse_int=D)
    with sheet.with_name("cost_rider_by_hour.csv").open(encoding="utf-8-sig", newline="") as stream:
        rows = [(int(x["hour"]), D(x["rider_cost_per_order"])) for x in csv.DictReader(stream)]
    ensure(len(rows) == 24 and set(dict(rows)) == set(range(24)), "one rider cost per IST hour")
    return costs, dict(rows)


def build(db, costs, rates):
    db.execute("SET threads=2; SET TimeZone='UTC'")
    db.execute("""CREATE TEMP TABLE ue_cost AS
                  SELECT ?::DECIMAL(12,8) goods_rate, ?::DECIMAL(18,2) packaging_cost,
                         ?::DECIMAL(18,2) fixed_cost""",
               [costs["gross_margin_on_goods"], costs["packaging_cost_per_order"],
                costs["night_store_cost_per_store_per_night_inr"]])
    db.execute("CREATE TEMP TABLE ue_rates(hour INTEGER PRIMARY KEY, rider_cost DECIMAL(18,2))")
    db.executemany("INSERT INTO ue_rates VALUES (?,?)", sorted(rates.items()))
    db.execute(SQL.read_text(encoding="utf-8"))


def parquet_rows(name, columns):
    table = pq.ParquetFile(DATA / (name+".parquet"))
    for batch in table.iter_batches(columns=columns, batch_size=16384):
        yield from zip(*(c.to_pylist() for c in batch.columns), strict=True)


def decimal_verification(costs, rates):
    """Separate implementation without SQL aggregates or per-order allocated costs."""
    rate = costs["gross_margin_on_goods"]
    pack = costs["packaging_cost_per_order"]
    price = costs["night_store_cost_per_store_per_night_inr"]
    totals = defaultdict(Counter)
    calendar = {}
    demand = Counter()
    for store, city, day, orders, fixed in parquet_rows(
            "fact_store_nights", ["store_id", "city", "night_date", "delivered_orders", "fixed_cost_inr"]):
        ensure(fixed == price and (store,day) not in calendar, "calendar key or cost")
        calendar[store,day] = orders
        for key in [(None,"Night"),(city,"Night")]:
            totals[key]["fixed_store_costs"] += price
    columns = ["status","is_test","created_at_ist","city","store_id","gmv","discount","refund_amount","delivery_fee"]
    for status, test, ts, city, store, gmv, discount, refund, fee in parquet_rows("fact_orders", columns):
        if test or status != "DELIVERED" or ts.date() < date(2026,9,28):
            continue
        band = "Night" if ts.hour < 4 else "Day"
        if band == "Night":
            demand[store,ts.date()] += 1
        goods = rate*(gmv-discount)
        for key in [(None,band),(city,band)]:
            t = totals[key]
            t["delivered_orders"] += 1
            t["gmv"] += gmv
            t["discounts"] += discount
            t["refunds"] += refund
            t["net_gmv"] += gmv-refund
            t["discounted_gmv"] += gmv-discount
            t["delivery_fee_revenue"] += fee
            t["goods_revenue"] += goods
            t["net_revenue"] += goods+fee
            t["rider_costs"] += rates[ts.hour]
            t["packaging_costs"] += pack
            t["variable_contribution"] += goods+fee-rates[ts.hour]-pack
    ensure(Counter(calendar) == demand, "store-night demand versus calendar")
    for t in totals.values():
        t["total_contribution_margin"] = t["variable_contribution"]-t["fixed_store_costs"]
    return totals


def validate(db, independent):
    n, ids = db.execute("SELECT count(*), count(DISTINCT order_id) FROM fact_order_economics").fetchone()
    ensure(n == ids == db.execute("SELECT count(*) FROM ue_delivered").fetchone()[0], "order grain")
    ensure(db.execute("""
        SELECT count(*) FROM fact_order_economics o CROSS JOIN ue_cost p
        WHERE o.packaging_cost_per_order<>p.packaging_cost OR o.gross_margin_on_goods<>p.goods_rate
           OR o.rider_cost_per_order<>o.rider_cost OR o.order_hour<>hour(o.created_at_ist)
           OR (o.is_night AND coalesce(o.store_night_orders,0)<=0)
           OR (NOT o.is_night AND allocated_night_store_cost<>0)
    """).fetchone()[0] == 0, "pricing and allocation inputs")
    ensure(db.execute("""
        SELECT count(*) FROM fact_store_night_economics s CROSS JOIN ue_cost p
        WHERE s.fixed_cost_inr<>p.fixed_cost OR s.reconciliation_difference<>0
           OR s.actual_orders<>s.delivered_orders
    """).fetchone()[0] == 0, "individual store-night reconciliation")
    detail = query(db, "SELECT * FROM ue_summary WHERE grain IN ('overall','city')")
    ensure({(r["city"],r["period"]) for r in detail} == set(independent), "independent populations")
    for row in detail:
        ref = independent[row["city"],row["period"]]
        for name in ADDITIVE:
            ensure(row[name] == ref[name], f"Decimal cross-check {row['city']} {row['period']} {name}")
    for period in ("Day","Night"):
        ref = independent[None,period]
        for row in query(db, f"""SELECT grain, {','.join('sum('+col+') AS '+col for col in ADDITIVE)}
                                FROM ue_summary WHERE period='{period}' GROUP BY grain"""):
            for col in ADDITIVE:
                ensure(row[col] == ref[col], f"{period} {row['grain']} {col}")
    bridge = query(db, "SELECT * FROM ue_bridge ORDER BY seq")
    ensure(math.isclose(sum(r["night_less_day"] for r in bridge[:-1]),bridge[-1]["night_less_day"],
                        abs_tol=1e-9), "additive per-order bridge")
    ensure(db.execute("SELECT total_contribution_margin FROM ue_sensitivity WHERE seq=1").fetchone()[0]
           == independent[None,"Night"]["total_contribution_margin"], "sensitivity baseline")


def results(db):
    tables = {}
    for label, (grains, dims) in GRAINS.items():
        names = ",".join(f"'{g}'" for g in grains)
        order = ",".join(["grain DESC", *dims, "period DESC"])
        # Keep city-hour and city-week distinct from the pooled series.
        extra = ""
        join = ""
        if label in ("city","store"):
            extra = """, r.worst_unit_rank,r.loss_rank,r.loss_share_pct,r.order_share_pct,
                          r.exposure_share_pct,r.enabled_nights,r.profitable_nights,
                          r.neutral_nights,r.loss_nights,r.idle_nights"""
            join = """LEFT JOIN ue_rank r ON s.grain=r.grain AND s.city=r.city AND s.period='Night'
                      AND s.store_id IS NOT DISTINCT FROM r.store_id"""
        cols = ",".join("s."+c for c in ["grain", *dims, "period", *METRICS])
        tables["profitability_by_"+label if label!="overall" else "profitability_overall"] = query(
            db, f"SELECT * FROM (SELECT {cols}{extra} FROM ue_summary s {join} WHERE s.grain IN ({names})) "
                f"ORDER BY {order}")
    for name, sql in {
        "break_even_analysis": "SELECT * FROM ue_break_even ORDER BY city<>'All', city",
        "sensitivity_analysis": "SELECT * FROM ue_sensitivity ORDER BY seq",
        "financial_waterfall": "SELECT * FROM ue_waterfall ORDER BY period DESC,seq",
        "refund_sensitivity": "SELECT * FROM ue_accounting ORDER BY period DESC,treatment DESC",
        "fixed_cost_reconciliation": "SELECT * FROM ue_fixed",
        "margin_decomposition": "SELECT * FROM ue_bridge ORDER BY seq",
    }.items():
        tables[name] = query(db, sql)
    return tables


def write_csv(path, rows):
    with path.open("w",encoding="utf-8",newline="") as stream:
        w = csv.DictWriter(stream, fieldnames=list(rows[0]), lineterminator="\n")
        w.writeheader()
        for row in rows:
            w.writerow({key:format(value,"f") if isinstance(value,D) else value for key,value in row.items()})


def fmt(x, places=2):
    if x is None:
        return "—"
    if isinstance(x,bool):
        return "Yes" if x else "No"
    if isinstance(x,int):
        return f"{x:,}"
    if isinstance(x,(float,D)):
        return f"{x:,.{places}f}"
    return str(x)


def table(headings, rows, numeric_from=1, places=2):
    lines = ["| " + " | ".join(headings) + " |",
             "|" + "|".join("---" if i<numeric_from else "---:" for i in range(len(headings))) + "|"]
    for row in rows:
        lines.append("| " + " | ".join(fmt(v,places) for v in row) + " |")
    return "\n".join(lines)


def narrative(data, costs):
    """Render the report and reuse its tables for the console."""
    overall = {r["period"]:r for r in data["profitability_overall"]}
    night, day = overall["Night"],overall["Day"]
    cm = "total_contribution_margin"
    unit = "contribution_margin_per_order"
    n = "delivered_orders"
    cities = sorted((r for r in data["profitability_by_city"] if r["period"]=="Night"),
                    key=lambda r:r["worst_unit_rank"])
    stores = sorted((r for r in data["profitability_by_store"] if r["enabled_nights"]),
                    key=lambda r:r[unit] if r[unit] is not None else -math.inf)
    worst, nearest = cities[0],min(cities,key=lambda r:abs(r[unit]))
    losses = sorted(cities,key=lambda r:r["loss_rank"])
    concentrated = sorted(stores,key=lambda r:r["loss_rank"])[:3]
    fixed = data["fixed_cost_reconciliation"][0]
    be = data["break_even_analysis"]
    total = be[0]
    scenarios = data["sensitivity_analysis"]
    fee_case = next(r for r in scenarios if r["fee_rule"]=="control")
    alternatives = data["refund_sensitivity"]
    rate = costs["gross_margin_on_goods"]
    totals = {k:sum(c[k] for c in cities) for k in ("profitable_nights","loss_nights","neutral_nights")}
    w = data["financial_waterfall"]
    wf = {r["period"]:[s for s in w if s["period"]==r["period"]] for r in w}
    console = {}
    console["Night versus day financial waterfall (INR)"] = table(
        ["Line","Night total","Night/order","Day total","Day/order"],
        [(a["label"],a["amount"],a["per_order"],b["amount"],b["per_order"])
         for a,b in zip(wf["Night"],wf["Day"],strict=True)])
    console["Fixed cost reconciliation (INR)"] = table(
        ["Scheduled nights","Idle","Scheduled","Allocated","Unallocated","Difference"],
        [[fixed[k] for k in ("store_nights","idle_nights","scheduled","allocated","unallocated","difference")]])
    console["Night profitability by city"] = table(
        ["City","Orders","Variable/order","Fixed/order","CM/order","Unit rank","CM total","Loss rank",
         "Loss %","Positive nights","Negative nights"],
        [(c["city"],c[n],c["variable_contribution"]/c[n] if c[n] else None,c["fixed_cost_per_order"],
          c[unit],c["worst_unit_rank"],c[cm],c["loss_rank"],c["loss_share_pct"],
          c["profitable_nights"],c["loss_nights"]) for c in cities])
    console["Top and bottom enabled stores by night CM/order"] = table(
        ["Position","Store","City","Orders","CM/order","Total CM","Loss %","Order %","Positive nights"],
        [(position,r["store_id"],r["city"],r[n],r[unit],r[cm],r["loss_share_pct"],r["order_share_pct"],
          r["profitable_nights"]) for position,group in [("Top",stores[::-1][:3]),("Bottom",stores[:3])]
         for r in group],3)
    console["Break-even volume"] = table(
        ["City","Nights","Actual/night","Variable/order","Target/night","Whole/night","Extra total","Uplift %"],
        [(r["city"],r["enabled_store_nights"],r["actual_orders_per_store_night"],
          r["variable_contribution_per_order"],r["break_even_orders_per_store_night"],
          r["whole_orders_per_store_night"],r["additional_orders_required"],r["required_demand_increase_pct"])
         for r in be])
    console["Break-even alternatives (INR)"] = table(
        ["City","Actual fee","Target fee","Rider cut/order","Cut %","Max fixed/night","Actual AOV","Target AOV"],
        [(r["city"],r["actual_fee"],r["break_even_delivery_fee"],r["required_rider_cost_reduction_per_order"],
          r["required_rider_cost_reduction_pct"],r["max_affordable_fixed_cost"],r["actual_aov"],r["break_even_aov"])
         for r in be])
    console["Night sensitivity (INR)"] = table(
        ["Scenario","Modeled orders","Total CM","CM/order","Change","Profitable"],
        [(r["scenario"],r["modeled_orders"],r[cm],r[unit],r["change_from_baseline"],r["profitable"])
         for r in scenarios])
    console["Refund treatments (INR)"] = table(
        ["Period","Basis","Refunds","Total CM","CM/order"],
        [(r["period"],r["treatment"],r["refunds"],r[cm],r[unit]) for r in alternatives],2)
    bridge = data["margin_decomposition"]
    by_city = {c["city"]:c for c in be}
    loss_pair = losses[:2]
    near = by_city[nearest["city"]]
    same = all((r[cm]>0)==(overall[r["period"]][cm]>0) for r in alternatives)
    benefits = [r["scenario"] for r in scenarios if r["profitable"]]
    parts = [
        "# Zippto Night Owl | Unit economics",
        "**M2 · Questions 6 and 7**  ·  28 September through 22 November 2026  ·  IST  ·  INR",
        "## Official result",
        f"**Night contribution is ₹{fmt(night[unit])} per delivery, versus ₹{fmt(day[unit])} by day.** "
        f"At night, ₹{fmt(night['variable_contribution']/night[n])} per order remains after rider and "
        f"packaging costs. Each order must cover ₹{fmt(night['fixed_cost_per_order'])} of scheduled "
        f"store costs on average. The resulting night contribution is ₹{fmt(night[cm])}.",
        f"**{worst['city']}** has the lowest night contribution per delivery at ₹{fmt(worst[unit])}. "
        f"**{losses[0]['city']}** has the largest absolute loss at ₹{fmt(-losses[0][cm])}. "
        f"{loss_pair[0]['city']} and {loss_pair[1]['city']} account for "
        f"{fmt(sum(r['loss_share_pct'] for r in loss_pair))}% of city losses on "
        f"{fmt(sum(r['order_share_pct'] for r in loss_pair))}% of night orders.",
        table(["Period","Orders","Customers","AOV","Refunds","Net GMV","Total CM","CM/order","CM / revenue %"],
              [(r["period"],r[n],r["unique_customers"],r["aov"],r["refunds"],r["net_gmv"],r[cm],
                r[unit],r["margin_pct_net_revenue"]) for r in (night,day)]),
        "The population is cleaned post-launch deliveries. Night is [00:00, 04:00) at placement. "
        "AOV is gross GMV per delivery. Net GMV subtracts linked refunds. Customers are counted distinctly "
        "within each slice and can occur in more than one slice. CM is contribution after the costs specified "
        "in the release. It excludes unspecified overheads and does not measure company net income.",
        "## Financial waterfall",
        list(console.values())[0],
        f"The cost sheet applies {fmt(rate*100)}% to GMV less the recorded discount exactly once. "
        "The resulting goods revenue plus delivery fees is net revenue. Subtract the IST-hour rider "
        f"rate and ₹{fmt(costs['packaging_cost_per_order'])} packaging per delivery for variable contribution. "
        "Subtract scheduled night fixed costs for official CM. Refunds stay outside this definition. "
        "Subtotal rows replace the preceding running balance. Per-order values use the total divided "
        "by the number of deliveries in that slice. CM percentage uses total net revenue.",
        "### Why night differs from day",
        table(["INR per order","Night","Day","Night less day"],
              [(r["driver"],r["night"],r["day_value"],r["night_less_day"]) for r in bridge],places=4),
        f"The six signed differences add to ₹{fmt(bridge[-1]['night_less_day'],4)} per delivery. "
        f"Fixed costs account for ₹{fmt(abs(bridge[5]['night_less_day']))} of the gap. Rider costs "
        f"account for ₹{fmt(abs(bridge[3]['night_less_day']))}. The remaining gap reflects basket "
        "size, discount effects, fees and packaging. This is an accounting decomposition.",
        "## Fixed costs and utilization",
        list(console.values())[1],
        f"The calendar charges ₹{fmt(costs['night_store_cost_per_store_per_night_inr'])} once for each "
        "enabled store and night. Each occupied night shares its cost among that store's deliveries. "
        "The division uses integer trillionths of a rupee. Residual ticks go to the earliest sorted "
        "order IDs. Shares differ by at most one tick, and the calendar reconciles exactly. Day orders "
        "receive zero fixed cost. Any idle cost stays on its date, city and store as a separate expense "
        "with null hour and an Unassigned group. It never creates a customer or order.",
        f"Across store-nights, {totals['profitable_nights']:,} made a positive contribution, "
        f"{totals['loss_nights']:,} were negative and {totals['neutral_nights']:,} broke even. "
        "See `fact_store_night_economics` for each date and store.",
        "## City and store interpretation",
        list(console.values())[2],
        "Rank 1 identifies the lowest CM per order or the largest absolute loss, respectively. "
        "Loss share is the positive magnitude of a city's negative total divided by the sum of "
        "those magnitudes. Store shares use the same rule at store grain, excluding positive stores "
        "from the loss denominator.",
        f"{nearest['city']} is closest to zero per delivery. Its gap is {fmt(near['required_demand_increase_pct'])}% "
        "more volume at unchanged economics. "
        + " ".join(f"{r['city']} would need {fmt(r['required_demand_increase_pct'])}% more."
                   for r in sorted(be[1:],key=lambda r:r["required_demand_increase_pct"] or 0)
                   if r["city"]!=nearest["city"]) + " "
        + f"{sum(c['variable_contribution']>0 for c in cities)} of {len(cities)} cities have positive "
          "variable contribution. Where that contribution is positive but below the fixed bill, "
          "insufficient volume to absorb the store schedule explains the loss.",
        list(console.values())[3],
        "Largest total store losses, with shares of gross store losses and night orders respectively, "
        "come from " + ", ".join(f"{r['store_id']} (₹{fmt(-r[cm])}, {fmt(r['loss_share_pct'])}% vs "
                                 f"{fmt(r['order_share_pct'])}%)" for r in concentrated) + ". "
        "These are priorities for investigating utilization. A decision on service continuation "
        "requires further evidence about incremental demand.",
        "## Night break-even",
        list(console.values())[4],
        list(console.values())[5],
        "Treat each alternative independently. Let N be orders, K scheduled store-nights, V total "
        "variable contribution, F the scheduled bill, v = V/N, r the goods rate and m = (V − F)/N. "
        "Actual utilization is N/K. At constant mix, break-even orders are F/v overall or F/(K × v) "
        "per store-night. Theoretical uplift is max(0, F/v − N)/N. Whole targets round upward. "
        "The portfolio's extra orders use max(0, ceil(F/v) − N). "
        "No finite demand threshold is reported for nonpositive v with positive fixed cost.",
        f"The pooled target is {fmt(total['theoretical_total_orders'])} deliveries, rounded up to "
        f"{fmt(total['whole_total_orders'])}. Applying the whole per-night target uniformly requires "
        f"{fmt(total['uniform_plan_extra_orders'])} extra orders, a stricter plan. This assumes no "
        "capacity constraints or change in customer, city and hour mix. It is a threshold, not a forecast.",
        "At current demand the required average collected fee is current fee minus m. "
        "Required rider savings are max(0, −m) per order, divided by current average rider cost for the percentage. "
        "Maximum affordable fixed cost per night is V/K. Break-even AOV is current AOV minus m/r "
        "at constant absolute discount per delivery. Thresholds do not establish feasibility.",
        "## Mechanical night scenarios",
        list(console.values())[6],
        "Positive modeled CM occurs in " + (", ".join(benefits) or "none of the scenarios") + ". "
        f"Replacing each fee with the observed control night fee of ₹{fmt(fee_case['control_fee'])} "
        f"gives ₹{fmt(fee_case[unit])} per order at unchanged volume.",
        "Demand multipliers scale variable contribution and allow fractional expected orders. "
        "Each rider or fixed-cost reduction changes that cost alone. A fee increase adds the stated "
        "amount to every recorded fee. AOV increases scale gross GMV at constant discount rupees. "
        "The combined case uses 20% more demand, 10% lower rider costs per delivery and 10% lower fixed costs. "
        "Unchanged volume in price scenarios isolates the arithmetic. Actual price changes could affect "
        "conversion, retention, basket size and mix. These cases do not estimate behavioral responses.",
        "## Refund accounting sensitivity",
        list(console.values())[7],
        "The first alternative uses r × (GMV − discounts − refunds) + fees as revenue. The second "
        "subtracts the entire linked refund from official CM. Both keep costs unchanged and use "
        "the original placement date, even for later postings. "
        + ("Both alternatives preserve the official profit or loss sign in both periods." if same else
           "At least one alternative changes the official sign."),
        "## Descriptive experiment groups",
        table(["Recorded group","Period","Orders","Customers","Fees","Total CM","CM/order"],
              [(r["experiment_group"],r["period"],r[n],r["unique_customers"],r["delivery_fee_revenue"],
                r[cm],r[unit]) for r in data["profitability_by_experiment"]],2),
        "These summaries cover observed deliveries and purchasing customers only. Conversion and "
        "order frequency can differ between groups. These numbers cannot identify a causal effect. "
        "A later analysis should start from the complete assignment roster.",
        "## Reproduction and checks",
        "Run `.\\.venv\\Scripts\\python.exe src\\unit_economics.py` after Phase 2, then "
        "`.\\.venv\\Scripts\\python.exe -m pytest -q`. Rebuilding Phase 2 recreates its database and "
        "dictionary, so rerun this phase afterward. SQL uses fixed-point amounts and unrounded ratios. "
        "Display figures round only at presentation. CSV totals retain decimal precision. "
        "Python independently reads both Phase 2 Parquets and the original cost files. Decimal totals "
        "agreed exactly with DuckDB for every additive measure by city and overall, for both periods.",
        "The CSV grain column separates overall from city series. Weekly files include All, Night "
        "and Day rows. Select a single grain and period before summing. Hours 0–23 use IST. "
        "Empty hours show zero orders and blank per-order metrics. The store file includes all "
        "stores in both periods. Missing night exposure means the store was not enabled.",
        "### Reusable official queries",
        "The ledger includes any idle costs. Use count(order_id) to exclude expense-only records.",
        "```sql\n-- Q6\nSELECT period, sum(contribution_margin) / nullif(count(order_id),0) AS cm_per_order\n"
        "FROM economics_ledger GROUP BY period ORDER BY period;\n\n-- Q7\n"
        "SELECT city, sum(contribution_margin) / nullif(count(order_id),0) AS cm_per_order\n"
        "FROM economics_ledger WHERE period='Night' GROUP BY city\n"
        "ORDER BY cm_per_order ASC NULLS LAST, city LIMIT 1;\n```",
        "See [SQL](../sql/unit_economics.sql), [data dictionary](data_dictionary.md) "
        "and [judgment log](ai_judgment_log.md).",
    ]
    return "\n\n".join(parts).replace("₹-", "−₹")+"\n", console


def append_section(name, marker, section):
    """Replace only the generated Phase 3 block, preserving previous and subsequent notes."""
    start, end = f"<!-- {marker}:begin -->", f"<!-- {marker}:end -->"
    original = (REPORTS / name).read_text(encoding="utf-8")
    prefix, found, remaining = original.partition(start)
    tail = ""
    if found:
        _, closed, tail = remaining.partition(end)
        ensure(closed, "documentation block missing terminator")
    return prefix.rstrip()+"\n\n"+start+"\n"+section.strip()+"\n"+end+(tail or "\n")


def dictionary(db):
    descriptions = {
        "period": "Night from 00:00 to before 04:00 IST, otherwise Day.",
        "discounted_gmv": "Gross GMV minus discount once, before refunds.",
        "goods_revenue": "Goods rate times discounted_gmv.",
        "net_revenue": "Goods revenue plus delivery_fee.",
        "rider_cost": "Rate in cost_rider_by_hour.csv for the IST order_hour.",
        "packaging_cost": "Per-delivery packaging amount in cost_sheet.json.",
        "store_night_orders": "Calendar delivery count at this store on this night. Null during day.",
        "allocated_night_store_cost": "Equal share of the occupied store-night bill to 12 decimal places. Zero for day.",
        "variable_contribution": "Net revenue less rider and packaging costs, summed by store-night in the calendar.",
        "contribution_margin": "Variable contribution less allocated fixed cost per order or the full bill per calendar row.",
        "launch_week_number": "One-based week from the first scheduled night.",
        "actual_orders": "Delivered night orders from fact_order_economics for this store-date, including zero.",
        "allocated_fixed_cost": "Sum of order-level fixed cost shares for this store-date.",
        "unallocated_fixed_cost": "Full scheduled cost if there are no deliveries, zero otherwise.",
        "reconciliation_difference": "Scheduled minus allocated minus unallocated. Must equal zero.",
    }
    lines = ["## Phase 3 · Unit economics", "",
             "All currency fields use INR. No refund enters official CM. "
             "The same tables are available as Parquet. Existing Phase 2 definitions apply to inherited columns.", ""]
    for name, parent in zip(FACTS, ("fact_orders","fact_store_nights"), strict=True):
        inherited = {x[0] for x in db.execute("DESCRIBE "+parent).fetchall()}
        grain = ("One post-launch delivery." if name=="fact_order_economics" else
                 "One scheduled store-night, including nights without demand.")
        lines.extend([f"### {name}", "", f"{grain} Key `{FACTS[name]}`. Inherits all columns from `{parent}`.",
                      "", "| Additional column | Type | Definition |", "|---|---|---|"])
        for col, typ, *_ in db.execute(f"DESCRIBE {name}").fetchall():
            if col not in inherited:
                lines.append(f"| `{col}` | `{typ}` | {descriptions[col]} |")
        lines.append("")
    lines.extend(["### economics_ledger", "",
                  "Persistent DuckDB view of order measures plus any idle store-night expenses. "
                  "`idle_cost` is zero on orders and the full fixed cost on an idle expense row. "
                  "Expense-only rows have a null order_id, customer_id and hour, group Unassigned "
                  "and negative contribution_margin. Use count(order_id) for orders. Do not add the "
                  "calendar cost to a margin that already includes it. See [unit economics](unit_economics.md)."])
    return append_section("data_dictionary.md","economics-dictionary","\n".join(lines))


def judgment(data):
    fixed = data["fixed_cost_reconciliation"][0]
    return append_section("ai_judgment_log.md","economics-judgment",f"""
## Phase 3 · Unit economics

| Decision | Verification and implications |
|---|---|
| Apply the rate to discounted GMV once and report refunds separately. | Read the JSON revenue definition. Recalculated the official totals with Decimal directly from Parquet, then tested two alternative treatments. |
| Attribute occupied costs by store and local date. | Summed allocations for each scheduled night. {fixed['idle_nights']} idle dates at store grain occurred in the release. The ledger retains any such expense without a customer or order. |
| Rank city unit economics and absolute losses separately. | Compared weighted totals across reporting grains and checked overall distinct customers. Gross loss shares exclude profitable entities from the loss denominator. |
| Use a combined operational scenario. | Selected +20% demand, −10% rider and −10% fixed costs from the requested ranges. This is a sensitivity case with no assumed probability. |
| Keep price and experiment comparisons descriptive. | Fee replacement uses the sole observed night control fee. No experiment effect or customer response is inferred. |

**Correction during implementation.** In the first draft, DuckDB chose DECIMAL(38,2) for mixed-scale values in the presentation waterfall. This truncated the precision of its subtotals relative to order-level calculations. I inspected the inferred types, explicitly aligned those values to DECIMAL(38,12), and compared unrounded waterfall and decomposition results with the totals. The underlying order amounts were unchanged.
""")


def snapshot():
    return {p:hashlib.sha256(p.read_bytes()).hexdigest() for p in RAW.rglob("*") if p.is_file()}


def run():
    ensure(DATABASE.is_file(),"run Phase 2 before unit economics")
    raw_before = snapshot()
    costs, rates = inputs()
    with TemporaryDirectory(dir=ROOT,prefix=".economics-") as tmp:
        stage = Path(tmp)
        with duckdb.connect(str(DATABASE)) as db:
            db.execute("BEGIN TRANSACTION")
            try:
                build(db,costs,rates)
                independent = decimal_verification(costs,rates)
                validate(db,independent)
                data = results(db)
                report, console = narrative(data,costs)
                for name, key in FACTS.items():
                    db.execute(f"COPY (SELECT * FROM {name} ORDER BY {key}) TO ? "
                               "(FORMAT PARQUET, COMPRESSION ZSTD)", [str(stage / f"{name}.parquet")])
                for name, rows in data.items():
                    write_csv(stage / f"{name}.csv",rows)
                for name, text in (("unit_economics.md",report),("data_dictionary.md",dictionary(db)),
                                   ("ai_judgment_log.md",judgment(data))):
                    (stage / name).write_text(text,encoding="utf-8",newline="\n")
                ensure(snapshot()==raw_before,"raw file hashes")
                db.execute("COMMIT")
            except BaseException:
                db.execute("ROLLBACK")
                raise
        files = [DATABASE]
        for source in sorted(stage.iterdir()):
            target = (DATA if source.suffix==".parquet" else REPORTS) / source.name
            source.replace(target)
            files.append(target)
    ensure(snapshot()==raw_before,"raw files after publication")
    return console,files


if __name__=="__main__":
    console, files = run()
    print("Zippto Night Owl | Post-launch unit economics")
    for heading, body in console.items():
        print("\n"+heading+"\n"+body.replace("—","-"))
    print("\nDecimal verification passed for pooled and city-level results. Raw hashes unchanged.")
    print("\nCreated or updated files")
    for item in [SQL, Path(__file__), ROOT/"tests"/"test_unit_economics.py", *files]:
        if item.is_file():
            print(item.relative_to(ROOT).as_posix())
