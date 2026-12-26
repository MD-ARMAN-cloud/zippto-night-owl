"""Exercise each submitted SQL statement in a fresh read-only session."""
from datetime import datetime
from decimal import Decimal
from fractions import Fraction
from pathlib import Path
import csv
import json
import sys

import duckdb
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from src import business_questions as bq


@pytest.fixture(scope="module")
def expected():
    return bq.independent()


@pytest.fixture(scope="module")
def export():
    with (bq.REPORTS / "answer_table.csv").open(encoding="utf-8",newline="") as f:
        records = list(csv.DictReader(f))
    assert [int(r["question_number"]) for r in records] == list(bq.QUESTIONS)
    return {int(r["question_number"]):r for r in records}


@pytest.mark.parametrize("q", bq.QUESTIONS, ids=[f"Q{i}" for i in bq.QUESTIONS])
def test_official_query(q, expected, export):
    """Validate all numeric fields, labels and rankings, including the CSV copy of the SQL."""
    row = export[q]
    assert row["original_question"] == bq.questions()[q]
    assert row["sql_query"] == bq.statements()[q]
    assert all(row[k] for k in ("exact_answer","presentation_answer","source_tables",
                                "methodology","assumptions","exact_expression"))
    if q in (3,4,5,6,7,8,9,12):
        assert row["numerator"] and row["denominator"]
    with duckdb.connect(str(bq.DB),read_only=True) as db:
        assert len(db.extract_statements(row["sql_query"])) == 1
        actual = bq.execute(db,row["sql_query"])
    bq.compare(q,actual,expected[0][q])
    assert json.loads(row["sql_results"]) == json.loads(json.dumps(actual,default=bq.plain))
    assert bq.numeric_fields(q,actual) == tuple(row[k] for k in
        ("exact_answer","presentation_answer","numerator","denominator","exact_expression"))
    doc = (bq.REPORTS/"answer_table.md").read_text(encoding="utf-8")
    assert doc.count(row["sql_query"])==1
    assert row["presentation_answer"] in doc


def test_all_reconciliations(expected):
    with duckdb.connect(str(bq.DB),read_only=True) as db:
        answers = {n:bq.execute(db,sql) for n,sql in bq.statements().items()}
        bq.reconcile(db,answers,*expected)
    split = answers[3][0]
    assert split["night_orders"]+split["day_orders"]==split["all_orders"]
    assert split["night_share_pct"]+100*split["day_orders"]/split["all_orders"]==pytest.approx(100)
    assert sum(r["orders"] for r in answers[6])==split["all_orders"]
    assert sum(r["net_gmv"] for r in answers[2])==sum(r["original_gmv"]-r["refunds"] for r in answers[9])
    arm = answers[12][0]
    assert arm["free_orders"]+arm["control_orders"]==split["night_orders"]
    assert arm["free_users"]+arm["control_users"]==expected[1]["assignments"]
    assert arm["free_users"]+arm["control_users"]-arm["free_zero"]-arm["control_zero"]==answers[8][0]["night_customers"]
    assert arm["relative_lift_pct"]==pytest.approx(
        float((Fraction(arm["free_orders"]*arm["control_users"],arm["control_orders"]*arm["free_users"])-1)*100),
        abs=1e-12)


@pytest.mark.parametrize("value, local, band, launched", [
    ("2026-09-27T18:29:59Z","2026-09-27 23:59:59","Day",False),
    ("2026-09-27T18:30:00Z","2026-09-28 00:00:00","Night",True),
    ("2026-09-28 00:00:00","2026-09-28 00:00:00","Night",True),
    ("2026-09-28 03:59:59","2026-09-28 03:59:59","Night",True),
    ("2026-09-27T22:30:00Z","2026-09-28 04:00:00","Day",True),
    ("2026-09-28 04:00:00","2026-09-28 04:00:00","Day",True),
])
def test_ist_boundaries(value,local,band,launched):
    ts = bq.local_time(value)
    assert ts==datetime.fromisoformat(local)
    assert bq.period_for(ts)==band
    assert (ts>=bq.LAUNCH)==launched


@pytest.fixture
def edges():
    # Isolated, in-memory edge cases only. No tables in the project are changed.
    with duckdb.connect() as db:
        db.execute("""
            CREATE VIEW fact_orders AS
            SELECT * FROM (VALUES
                ('a',true, true, 10,10, 10.00, 5.00),
                ('a',true, true, 11,10, 90.00, 0.00),
                ('b',true, true,  9,10,100.00, 0.00),
                ('b',true, false,10,10,400.00,20.00),
                ('c',true, false,15,10,  1.00, 0.00),
                ('b',false,true,  9,10, 20.00, 0.00)
            ) t(customer_id,is_post_launch,is_night,delivered_minutes,promised_minutes,gmv,refund_amount);
            CREATE VIEW dim_experiment AS
            SELECT * FROM (VALUES ('a','free_delivery'),('c','free_delivery'),
                                  ('b','control'),('d','control'),('e','control'))
                t(customer_id,experiment_group);
        """)
        yield db


def test_repeat_refund_and_promise_boundaries(edges):
    queries = bq.statements()
    split = bq.execute(edges,queries[3])[0]
    assert (split["night_orders"],split["day_orders"])==(3,2)
    night,day = bq.execute(edges,queries[4])
    assert night["aov"]==pytest.approx(200/3)
    assert day["aov"]==200.5
    on_time = bq.execute(edges,queries[5])[0]
    assert (on_time["at_promise"],on_time["on_time"],on_time["orders"])==(1,2,3)
    assert bq.execute(edges,queries[8])[0]==dict(repeat_customers=1,night_customers=2,repeat_pct=50)
    assert bq.execute(edges,queries[9])[0]["refund_pct"]==pytest.approx(100*5/200)


def test_zero_activity_and_zero_control(edges):
    sql = bq.statements()[12]
    result = bq.execute(edges,sql)[0]
    assert (result["free_users"],result["free_zero"],result["free_orders"])==(2,1,2)
    assert (result["control_users"],result["control_zero"],result["control_orders"])==(3,2,1)
    assert result["relative_lift_pct"]==pytest.approx(200)
    edges.execute("CREATE OR REPLACE VIEW fact_orders AS SELECT 'a' AS customer_id,true AS is_post_launch,true AS is_night")
    empty = bq.execute(edges,sql)[0]
    assert empty["control_users"]==empty["control_zero"]==3
    assert empty["control_rate"]==0 and empty["relative_lift_pct"] is None


def test_idle_cost_and_unit_vs_total_loss():
    with duckdb.connect() as db:
        db.execute("""
            CREATE VIEW economics_ledger AS SELECT * FROM (VALUES
                ('X','Night','1',-6.00),('X','Night','2',-6.00),
                ('Y','Night','3', 1.00),('Y','Night',NULL,-10.00),
                ('X','Day','4',25.00)
            ) t(city,period,order_id,contribution_margin)
        """)
        night,day = bq.execute(db,bq.statements()[6])
        assert (night["total_cm"],night["orders"],night["cm_per_order"])==(Decimal("-21"),3,-7)
        assert day["cm_per_order"]==25
        assert bq.execute(db,bq.statements()[7])[0]["city"]=="Y"


def test_triple_copy_is_two_surplus_rows():
    with duckdb.connect() as db:
        db.execute("""
            CREATE VIEW exclusion_log AS SELECT * FROM (VALUES
                ('one-R','REFUNDED','duplicate_variant'), ('one-R','REFUNDED','duplicate_exact'),
                ('two','CANCELLED','duplicate_exact'), ('two','CANCELLED','cancelled')
            ) t(order_id,status,exclusion_reason)
        """)
        result = bq.execute(db,bq.statements()[10])[0]
        assert result==dict(surplus_rows=3,exact_copies=2,variant_copies=1,repeated_ids=2,
                            delivered_copies=0,cancelled_copies=1,refund_copies=2)


def test_duplicate_timestamps_preserved_in_raw_count():
    with duckdb.connect() as db:
        for i,table in enumerate(("fact_orders","fact_refunds","exclusion_log")):
            db.execute(f"CREATE VIEW {table} AS SELECT {i+1} AS raw_row, '2026-09-28T00:00:00Z' AS created_at_raw")
        assert bq.execute(db,bq.statements()[11])[0]==dict(utc_rows=3,raw_rows=3,source_records=3)
