"""Unit economics regression tests. Only isolated in-memory connections are written."""
import math
import sys
from decimal import Decimal as D, ROUND_CEILING
from pathlib import Path

import duckdb
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from src import unit_economics as ue


def sources(db):
    for name in ("fact_orders","dim_stores","fact_store_nights"):
        db.read_parquet(str(ue.DATA/f"{name}.parquet")).create_view(name)


@pytest.fixture(scope="module")
def db():
    with duckdb.connect() as con:
        sources(con)
        ue.build(con,*ue.inputs())
        yield con


def scalar(db, sql):
    return db.execute(sql).fetchone()[0]


def test_decimal_independent_verification(db):
    ue.validate(db,ue.decimal_verification(*ue.inputs()))


def test_order_grain(db):
    assert scalar(db, """
        SELECT count(*) FROM (
           SELECT order_id FROM fact_orders WHERE is_post_launch
        ) p FULL JOIN fact_order_economics e USING(order_id)
        WHERE p.order_id IS NULL OR e.order_id IS NULL OR e.is_test OR e.status<>'DELIVERED'
    """) == 0
    assert scalar(db,"SELECT count(*)-count(DISTINCT order_id) FROM fact_order_economics")==0


def test_source_pricing_and_fee(db):
    costs, rates = ue.inputs()
    assert dict(db.execute("""
        SELECT DISTINCT order_hour,rider_cost FROM fact_order_economics
    """).fetchall()) == {h:rates[h] for h, in db.execute(
        "SELECT DISTINCT order_hour FROM ue_delivered").fetchall()}
    assert db.execute("""
        SELECT count(*) FROM fact_order_economics e JOIN ue_delivered o USING(order_id)
        WHERE e.rider_cost IS DISTINCT FROM o.rider_cost_per_order
           OR e.order_hour<>hour(o.created_at_ist) OR e.packaging_cost IS DISTINCT FROM ?
           OR e.discounted_gmv IS DISTINCT FROM o.gmv-o.discount
           OR e.goods_revenue IS DISTINCT FROM (o.gmv-o.discount)*?
           OR e.net_revenue IS DISTINCT FROM e.goods_revenue+o.delivery_fee
           OR e.variable_contribution IS DISTINCT FROM e.net_revenue-e.rider_cost-e.packaging_cost
           OR e.contribution_margin IS DISTINCT FROM e.variable_contribution-e.allocated_night_store_cost
    """,[costs["packaging_cost_per_order"],costs["gross_margin_on_goods"]]).fetchone()[0]==0


def test_day_has_no_night_charges(db):
    assert scalar(db,"""
        SELECT count(*) FROM fact_order_economics WHERE NOT is_night
        AND (allocated_night_store_cost IS DISTINCT FROM 0 OR variable_contribution<>contribution_margin)
    """)==0


def test_allocation_and_calendar(db):
    assert scalar(db,"""
        WITH charges AS (
            SELECT store_id,order_date AS night_date,count(*) AS n,
                   sum(allocated_night_store_cost) AS paid,
                   max(allocated_night_store_cost)-min(allocated_night_store_cost) AS spread
            FROM fact_order_economics WHERE is_night GROUP BY ALL
        )
        SELECT count(*) FROM fact_store_nights s FULL JOIN charges c USING(store_id,night_date)
        FULL JOIN fact_store_night_economics t USING(store_id,night_date)
        WHERE s.store_id IS NULL OR t.store_id IS NULL OR coalesce(n,0)<>s.delivered_orders
           OR spread>0.000000000001 OR coalesce(paid,0)+t.unallocated_fixed_cost<>s.fixed_cost_inr
           OR t.reconciliation_difference<>0 OR t.contribution_margin<>t.variable_contribution-s.fixed_cost_inr
    """)==0
    fixed = ue.query(db,"SELECT * FROM ue_fixed")[0]
    assert fixed["scheduled"]==fixed["allocated"]+fixed["unallocated"]
    assert fixed["scheduled"]==scalar(db,"SELECT sum(fixed_cost_inr) FROM fact_store_nights")
    assert fixed["difference"]==0


def test_idle_calendar_charge_without_order():
    # Withhold a single real store-night's demand in a local fixture only.
    with duckdb.connect() as con:
        for name in ("fact_orders","dim_stores","fact_store_nights"):
            con.read_parquet(str(ue.DATA/f"{name}.parquet")).create_view("base_"+name)
        con.execute("""
            CREATE TEMP TABLE idle AS SELECT * FROM base_fact_store_nights
                ORDER BY store_id,night_date LIMIT 1;
            CREATE TEMP VIEW dim_stores AS SELECT * FROM base_dim_stores;
            CREATE TEMP VIEW fact_orders AS SELECT o.* FROM base_fact_orders o
              ANTI JOIN idle i ON i.store_id=o.store_id AND i.night_date=o.order_date AND o.is_night;
            CREATE TEMP VIEW fact_store_nights AS SELECT b.* REPLACE (
              IF(i.store_id IS NOT NULL,0,b.delivered_orders) AS delivered_orders)
              FROM base_fact_store_nights b LEFT JOIN idle i USING(store_id,night_date);
        """)
        ue.build(con,*ue.inputs())
        bill = scalar(con,"SELECT fixed_cost_inr FROM idle")
        assert con.execute("""
            SELECT actual_orders,allocated_fixed_cost,unallocated_fixed_cost,contribution_margin
            FROM fact_store_night_economics JOIN idle USING(store_id,night_date)
        """).fetchone() == (0,0,bill,-bill)
        assert scalar(con,"SELECT difference FROM ue_fixed")==0
        expected = scalar(con,"SELECT sum(variable_contribution)-sum(fixed_cost_inr) FROM fact_store_night_economics")
        for grain in ("overall","city","hour","store","week","experiment"):
            assert con.execute("""
                SELECT sum(total_contribution_margin) FROM ue_summary WHERE grain=? AND period='Night'
            """,[grain]).fetchone()[0]==expected
        assert scalar(con,"SELECT count(order_id) FROM economics_ledger WHERE idle_cost>0")==0


@pytest.mark.parametrize("grain",["city","hour","city_hour","week","city_week","store","experiment"])
def test_weighted_rollups(db,grain):
    for band in ("Night","Day"):
        measures = ",".join("sum("+col+")" for col in ue.ADDITIVE)
        sql = f"SELECT {measures} FROM ue_summary WHERE grain=? AND period=?"
        assert db.execute(sql,[grain,band]).fetchone()==db.execute(sql,["overall",band]).fetchone()
    if "week" in grain:
        for field in ue.ADDITIVE:
            assert db.execute(f"""
                SELECT sum({field}) FILTER (period='All') = sum({field}) FILTER (period<>'All')
                FROM ue_summary WHERE grain=?
            """,[grain]).fetchone()[0]
    for r in ue.query(db,f"SELECT * FROM ue_summary WHERE grain='{grain}'"):
        if r["delivered_orders"]:
            assert r["contribution_margin_per_order"]==pytest.approx(
                float(r["total_contribution_margin"]/r["delivered_orders"]),abs=1e-9)
            assert r["fixed_cost_per_order"]==pytest.approx(float(r["fixed_store_costs"]/r["delivered_orders"]))
        else:
            assert all(r[k] is None for k in ("contribution_margin_per_order","aov","fixed_cost_per_order"))


def test_hour_grid_and_customers(db):
    assert scalar(db,"""
        SELECT count(*) FROM (
          SELECT city FROM ue_summary WHERE grain IN ('hour','city_hour') AND order_hour IS NOT NULL
          GROUP BY city HAVING count(DISTINCT order_hour)<>24 OR min(order_hour)<>0 OR max(order_hour)<>23
        )
    """)==0
    assert scalar(db,"SELECT count(*) FROM ue_summary WHERE grain='city_hour' AND order_hour IS NOT NULL")==(
        24*scalar(db,"SELECT count(DISTINCT city) FROM dim_stores"))
    assert scalar(db,"""
        SELECT count(*) FROM ue_summary s WHERE grain='overall' AND unique_customers<>
           (SELECT count(DISTINCT customer_id) FROM fact_order_economics o WHERE o.period=s.period)
    """)==0


def test_waterfall_does_not_round_before_presentation(db):
    costs,_=ue.inputs()
    for band in ("Night","Day"):
        rows=db.execute("SELECT seq,amount FROM ue_waterfall WHERE period=? ORDER BY seq",[band]).fetchall()
        w=dict(rows)
        assert w[3]==w[1]+w[2]
        assert w[4]==w[3]*costs["gross_margin_on_goods"]
        assert w[6]==w[4]+w[5]
        assert w[9]==w[6]+w[7]+w[8]
        assert w[11]==w[9]+w[10]
        assert w[11]==db.execute("""
            SELECT sum(contribution_margin) FROM economics_ledger WHERE period=?
        """,[band]).fetchone()[0]
    effects = [r[0] for r in db.execute("SELECT night_less_day FROM ue_bridge ORDER BY seq").fetchall()]
    assert sum(effects[:-1])==pytest.approx(effects[-1],abs=1e-10)


def test_break_even(db):
    costs,_=ue.inputs()
    rate=costs["gross_margin_on_goods"]
    for row in ue.query(db,"SELECT * FROM ue_break_even"):
        city=row["city"]
        n,k=row["delivered_orders"],row["enabled_store_nights"]
        v,fees,gmv,rider=db.execute("""
            SELECT sum(variable_contribution),sum(delivery_fee),sum(gmv),sum(rider_cost)
            FROM fact_order_economics WHERE is_night AND (?='All' OR city=?)
        """,[city,city]).fetchone()
        f=db.execute("SELECT sum(fixed_cost_inr) FROM fact_store_nights WHERE ?='All' OR city=?",
                     [city,city]).fetchone()[0]
        target=f*n/v
        assert row["break_even_orders_per_store_night"]==pytest.approx(float(target/k))
        assert row["whole_orders_per_store_night"]==math.ceil(target/k)
        assert row["additional_orders_required"]==max(0,int(target.to_integral_value(rounding=ROUND_CEILING))-n)
        assert row["break_even_delivery_fee"]==pytest.approx(float((fees+f-v)/n))
        assert row["break_even_aov"]==pytest.approx(float((gmv+(f-v)/rate)/n))
        assert row["required_rider_cost_reduction_pct"]==pytest.approx(float(max(f-v,0)*100/rider))
        assert row["max_affordable_fixed_cost"]==pytest.approx(float(v/k))
    assert db.execute("SELECT ue_required(5,0,3),ue_required(5,-1,3),ue_required(0,0,3)").fetchone()==(None,)*3


def test_all_scenarios_and_refund_alternatives(db):
    base=ue.query(db,"SELECT * FROM ue_summary WHERE grain='overall' AND period='Night'")[0]
    costs,_=ue.inputs()
    rate=costs["gross_margin_on_goods"]
    n=base["delivered_orders"]
    cases=ue.query(db,"SELECT * FROM ue_sensitivity ORDER BY seq")
    assert cases[0]["total_contribution_margin"]==base["total_contribution_margin"]
    assert len(cases)==22 and cases[0]["change_from_baseline"]==0
    for s in cases:
        factor=1+D(s["demand_pct"])/100
        fee=base["delivery_fee_revenue"]+s["fee_add"]*n
        if s["fee_rule"]=="free":
            fee=D(0)
        elif s["fee_rule"]=="control":
            fee=s["control_fee"]*n
        goods=(base["gmv"]*(1+D(s["aov_pct"])/100)-base["discounts"])*rate
        rider=base["rider_costs"]*(1-D(s["rider_cut_pct"])/100)
        fixed=base["fixed_store_costs"]*(1-D(s["fixed_cut_pct"])/100)
        cm=factor*(goods+fee-rider-base["packaging_costs"])-fixed
        assert s["total_contribution_margin"]==cm
        assert s["contribution_margin_per_order"]==pytest.approx(float(cm/(n*factor)))
        assert s["change_from_baseline"]==cm-base["total_contribution_margin"]
        assert s["profitable"]==(cm>0)
    for r in ue.query(db,"SELECT * FROM ue_accounting"):
        actual=db.execute("""
            SELECT total_contribution_margin FROM ue_summary WHERE grain='overall' AND period=?
        """,[r["period"]]).fetchone()[0]
        fraction={"Official":0,"Refunds reduce goods base":rate,"Deduct full refund":1}[r["treatment"]]
        assert r["total_contribution_margin"]==actual-r["refunds"]*fraction
