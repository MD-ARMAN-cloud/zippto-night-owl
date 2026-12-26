"""Integration checks against the supplied release. All rebuilds use pytest's scratch directory."""
import csv
import json
import sys
from datetime import date, datetime, timedelta
from decimal import Decimal
from pathlib import Path

import duckdb
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from src import clean_data as clean


def scalar(db, sql):
    return db.execute(sql).fetchone()[0]


@pytest.fixture(scope="module")
def build(tmp_path_factory):
    root = tmp_path_factory.mktemp("phase2")
    before = clean.snapshot()
    rows, _, paths, recorded = clean.run(root)
    assert recorded == before == clean.snapshot()
    return root, rows, paths, before


@pytest.fixture(scope="module")
def db(build):
    root, _, _, hashes = build
    with duckdb.connect(str(root / clean.PROCESSED / clean.DATABASE), read_only=True) as con:
        clean.register_sources(con, hashes)
        # Exercise the same boundary rules as production, including times absent from orders.csv.
        con.execute(clean.SQL.read_text(encoding="utf-8").split("-- Dimensions")[0])
        yield con


def test_identical_republication(build):
    root, rows, paths, hashes = build
    original = {p: clean.digest(root / p) for p in paths}
    again, _, files, after = clean.run(root)
    assert rows == again and paths == files
    assert hashes == after == clean.snapshot()
    assert original == {p: clean.digest(root / p) for p in paths}
    assert clean.database_matches(root / clean.PROCESSED / clean.DATABASE, root / clean.PROCESSED)


def test_raw_protection():
    with pytest.raises(ValueError, match="data/raw"):
        clean.run(clean.RAW)
    assert {p.name: sha for p, sha in clean.snapshot().items()} == clean.audit_hashes()


def test_conflict_quarantine_and_empty_nights():
    """Negative control using one real cross-source pair and its own real refund.

    Reproduce the unsafe naive-clock comparison in isolation. This makes the
    placements disagree while preserving all source values, leaving no delivery.
    """
    with duckdb.connect() as con:
        clean.register_sources(con, clean.snapshot())
        con.execute("""
            ALTER TABLE raw_orders RENAME TO full_input;
            CREATE TEMP TABLE raw_orders AS
            WITH pair AS (
                SELECT order_id FROM full_input
                WHERE status='DELIVERED' AND NOT is_test::BOOLEAN
                  AND order_id||'-R' IN (SELECT order_id FROM full_input WHERE status='REFUNDED')
                GROUP BY order_id HAVING count(DISTINCT created_at)>1
                ORDER BY order_id LIMIT 1
            )
            SELECT f.* FROM full_input f JOIN pair p
            ON f.order_id=p.order_id OR f.order_id=p.order_id||'-R'
        """)
        rules, transform = clean.SQL.read_text(encoding="utf-8").split("-- Dimensions")
        con.execute(rules)
        con.execute("""
            CREATE OR REPLACE TEMP MACRO to_ist(x) AS replace(left(x,19),'T',' ')::TIMESTAMP
        """)
        con.execute(transform)
        disputed = scalar(con, "SELECT count(*) FROM raw_orders WHERE status='DELIVERED'")
        assert disputed > 1
        assert scalar(con, """
            SELECT count(*) FROM exclusion_log WHERE exclusion_reason='conflicting_duplicate'
            AND representative_raw_row IS NULL
        """) == disputed
        assert scalar(con, "SELECT count(*) FROM fact_orders") == 0
        assert scalar(con, "SELECT count(*) FROM fact_refunds WHERE is_orphan AND refund_amount>0") == 1
        assert scalar(con, "SELECT count(*) FROM fact_store_nights") > 0
        assert scalar(con, """
            SELECT count(*) FROM fact_store_nights WHERE delivered_orders<>0 OR fixed_cost_inr<=0
        """) == 0
        assert con.execute("SELECT * FROM validation WHERE failures<>0").fetchall() == []


def test_unique_deliveries_and_no_multiplication(db):
    assert scalar(db, """
        SELECT count(*) FROM fact_orders WHERE order_id IS NULL OR is_test IS NOT FALSE
           OR status IS DISTINCT FROM 'DELIVERED' OR gmv IS NULL OR gmv<0
    """) == 0
    expected = scalar(db, """
        SELECT count(DISTINCT order_id) FROM raw_orders
        WHERE status='DELIVERED' AND NOT is_test::BOOLEAN
          AND order_id NOT IN (SELECT order_id FROM exclusion_log
                               WHERE exclusion_reason='conflicting_duplicate')
    """)
    assert db.execute("SELECT count(*),count(DISTINCT order_id) FROM fact_orders").fetchone() == (
        expected, expected)


def test_every_row_accounted_for_with_original_provenance(db):
    assert scalar(db, """
        WITH outputs AS (
            SELECT raw_row,order_id,created_at_raw,source_system,city_raw,created_at_ist FROM fact_orders
            UNION ALL
            SELECT raw_row,refund_id,created_at_raw,source_system,city_raw,refund_created_at_ist
            FROM fact_refunds
            UNION ALL
            SELECT raw_row,order_id,created_at_raw,source_system,city_raw,created_at_ist FROM exclusion_log
        )
        SELECT count(*) FROM raw_orders r FULL JOIN outputs o USING(raw_row)
        WHERE r.raw_row IS NULL OR o.raw_row IS NULL
           OR (r.order_id,r.created_at,r.source_system,r.city) IS DISTINCT FROM
              (o.order_id,o.created_at_raw,o.source_system,o.city_raw)
           OR o.created_at_ist IS DISTINCT FROM
              CASE WHEN ends_with(r.created_at,'Z') THEN
                replace(left(r.created_at,19),'T',' ')::TIMESTAMP + INTERVAL 330 MINUTES
              ELSE r.created_at::TIMESTAMP END
    """) == 0
    accounted = sum(scalar(db, f"SELECT count(*) FROM {table}")
                    for table in ("fact_orders", "fact_refunds", "exclusion_log"))
    assert accounted == scalar(db, "SELECT count(*) FROM raw_orders")


def test_exact_and_variant_reconciliation(db):
    # Independent baseline from all literal fields. The released data has no conflicting groups.
    total, ids, literal = db.execute("""
        SELECT count(*), count(DISTINCT order_id), count(DISTINCT r)
        FROM (SELECT * EXCLUDE(raw_row) FROM raw_orders) r
    """).fetchone()
    reasons = dict(db.execute("SELECT exclusion_reason,count(*) FROM exclusion_log GROUP BY 1").fetchall())
    assert reasons.get("duplicate_exact", 0) == total - literal
    assert reasons.get("duplicate_variant", 0) == literal - ids
    assert reasons.get("test", 0) == scalar(db, "SELECT count(DISTINCT order_id) FROM raw_orders WHERE is_test::BOOLEAN")
    assert reasons.get("cancelled", 0) == scalar(db, """
        SELECT count(DISTINCT order_id) FROM raw_orders WHERE NOT is_test::BOOLEAN AND status='CANCELLED'
    """)
    assert scalar(db, """
        SELECT count(*) FROM exclusion_log e
        JOIN (SELECT order_id,min(raw_row) AS selected FROM raw_orders GROUP BY order_id) r USING(order_id)
        WHERE e.exclusion_reason LIKE 'duplicate_%'
          AND (representative_raw_row<>selected OR raw_row<=selected)
    """) == 0


@pytest.mark.parametrize("clock, local, night, post, week, launch_week", [
    ("2026-08-03 00:00:00", "2026-08-03 00:00:00", True, False, 1, None),
    ("2026-09-27 23:59:59", "2026-09-27 23:59:59", False, False, 8, None),
    ("2026-09-27T18:29:59Z", "2026-09-27 23:59:59", False, False, 8, None),
    ("2026-09-27T18:30:00Z", "2026-09-28 00:00:00", True, True, 9, 1),
    ("2026-09-28 00:00:00", "2026-09-28 00:00:00", True, True, 9, 1),
    ("2026-09-27T22:29:59Z", "2026-09-28 03:59:59", True, True, 9, 1),
    ("2026-09-28 03:59:59", "2026-09-28 03:59:59", True, True, 9, 1),
    ("2026-09-27T22:30:00Z", "2026-09-28 04:00:00", False, True, 9, 1),
    ("2026-09-28 04:00:00", "2026-09-28 04:00:00", False, True, 9, 1),
    ("2026-10-05 00:00:00", "2026-10-05 00:00:00", True, True, 10, 2),
    ("2026-11-22 23:59:59", "2026-11-22 23:59:59", False, True, 16, 8),
])
def test_time_boundaries(db, clock, local, night, post, week, launch_week):
    row = db.execute("""
        SELECT ts,at_night(ts),after_launch(ts),study_week(ts),launch_week(ts)
        FROM (SELECT to_ist(?) AS ts)
    """, [clock]).fetchone()
    assert row == (datetime.fromisoformat(local), night, post, week, launch_week)


def test_order_classification(db):
    assert scalar(db, """
        SELECT count(*) FROM fact_orders
        WHERE order_date IS DISTINCT FROM created_at_ist::DATE
           OR order_hour IS DISTINCT FROM hour(created_at_ist)
           OR weekday IS DISTINCT FROM strftime(order_date,'%A')
           OR week_number IS DISTINCT FROM (1+date_diff('week', DATE '2026-08-03',order_date))
           OR is_night IS DISTINCT FROM (created_at_ist::TIME < TIME '04:00:00')
           OR is_post_launch IS DISTINCT FROM (order_date>=DATE '2026-09-28')
           OR launch_week_number IS DISTINCT FROM (CASE WHEN is_post_launch THEN week_number-8 END)
    """) == 0


def test_city_and_dimension_integrity(db):
    for source, table in (("customers","dim_customers"), ("riders","dim_riders"), ("stores","dim_stores"),
                          ("experiment_assignment","dim_experiment"), ("cost_rider_by_hour","dim_rider_costs")):
        assert scalar(db, f"SELECT count(*) FROM {table}") == scalar(db, f"SELECT count(*) FROM raw_{source}")
    assert scalar(db, """
        SELECT count(*) FROM fact_orders o
        LEFT JOIN raw_stores s USING(store_id)
        LEFT JOIN raw_customers c USING(customer_id)
        LEFT JOIN raw_riders r USING(rider_id)
        LEFT JOIN raw_experiment_assignment a USING(customer_id)
        WHERE o.city IS NULL OR s.city IS DISTINCT FROM o.city OR r.city IS DISTINCT FROM o.city
           OR c.city IS DISTINCT FROM o.city OR o.order_date<c.signup_date::DATE
           OR (o.is_night AND (NOT o.is_post_launch OR NOT s.night_enabled::BOOLEAN))
           OR o.experiment_group IS NULL OR o.experiment_group IS DISTINCT FROM a.experiment_group
           OR o.assigned_at IS DISTINCT FROM a.assigned_at::DATE
    """) == 0


def test_assignments_include_zero_order_users(db):
    assert scalar(db, """
        SELECT count(*) FROM raw_experiment_assignment a FULL JOIN dim_experiment e USING(customer_id)
        WHERE a.customer_id IS NULL OR e.customer_id IS NULL OR a.experiment_group<>e.experiment_group
           OR a.assigned_at::DATE<>e.assigned_at
    """) == 0
    inactive = set(db.execute("""
        SELECT customer_id FROM raw_experiment_assignment EXCEPT
        SELECT customer_id FROM raw_orders WHERE status='DELIVERED' AND NOT is_test::BOOLEAN
    """).fetchall())
    assert inactive == set(db.execute("""
        SELECT customer_id FROM dim_experiment ANTI JOIN fact_orders USING(customer_id)
    """).fetchall())


def test_refund_linkage_and_amounts(db):
    assert scalar(db, """
        SELECT count(*) FROM fact_refunds r
        LEFT JOIN fact_orders o ON r.original_order_id=o.order_id
        JOIN raw_orders s ON s.raw_row=r.raw_row
        WHERE o.order_id IS NULL OR is_orphan OR refund_id<>o.order_id||'-R'
           OR s.status<>'REFUNDED' OR s.is_test::BOOLEAN OR r.refund_amount IS NULL OR r.refund_amount<=0
           OR r.refund_amount<>-s.gmv::DECIMAL(18,2) OR r.original_gmv<>o.gmv
           OR r.original_discount<>o.discount OR r.order_created_at_ist<>o.created_at_ist
           OR r.is_over_refund IS DISTINCT FROM o.is_over_refund
           OR r.refund_exceeds_discounted_gmv IS DISTINCT FROM o.refund_exceeds_discounted_gmv
    """) == 0
    assert scalar(db, "SELECT count(*) FROM fact_refunds") == scalar(db, """
        SELECT count(DISTINCT order_id) FROM raw_orders WHERE status='REFUNDED' AND NOT is_test::BOOLEAN
    """)


def test_money_reconciles_including_discount_flags(db):
    assert scalar(db, """
        WITH totals AS (
            SELECT original_order_id,sum(refund_amount) AS amount,count(*) AS events
            FROM fact_refunds GROUP BY original_order_id
        )
        SELECT count(*) FROM fact_orders o LEFT JOIN totals t ON o.order_id=t.original_order_id
        JOIN raw_orders r USING(raw_row)
        WHERE o.gmv IS DISTINCT FROM r.gmv::DECIMAL(18,2)
           OR o.discount IS DISTINCT FROM r.discount::DECIMAL(18,2)
           OR o.delivery_fee IS DISTINCT FROM r.delivery_fee::DECIMAL(18,2)
           OR o.refund_amount IS DISTINCT FROM coalesce(amount,0)
           OR o.refund_count IS DISTINCT FROM coalesce(events,0)
           OR o.net_gmv IS DISTINCT FROM o.gmv-coalesce(amount,0)
           OR o.is_over_refund IS DISTINCT FROM (coalesce(amount,0)>o.gmv)
           OR o.refund_exceeds_discounted_gmv IS DISTINCT FROM (coalesce(amount,0)>o.gmv-o.discount)
    """) == 0
    assert scalar(db, """
        SELECT sum(gmv)-sum(net_gmv) FROM fact_orders
    """) == scalar(db, "SELECT sum(refund_amount) FROM fact_refunds")
    for name in ("fact_orders", "fact_refunds", "fact_store_nights", "dim_rider_costs", "exclusion_log"):
        for field, dtype, *_ in db.execute(f"DESCRIBE {name}").fetchall():
            if field in {"gmv", "net_gmv", "discount", "delivery_fee", "rider_cost_per_order",
                         "packaging_cost_per_order", "gross_margin_on_goods", "fixed_cost_inr",
                         "refund_amount", "raw_refund_gmv", "original_gmv", "original_discount"}:
                assert dtype.startswith("DECIMAL("), (name, field, dtype)


def test_cost_rates_and_calendar(db):
    doc = next(clean.RAW.rglob("cost_sheet.json")).read_text(encoding="utf-8-sig")
    costs = json.loads(doc, parse_float=Decimal)
    assert db.execute("SELECT hour FROM dim_rider_costs ORDER BY hour").fetchall() == [(i,) for i in range(24)]
    assert scalar(db, """
        SELECT count(*) FROM fact_orders o LEFT JOIN raw_cost_rider_by_hour h
          ON hour(o.created_at_ist)=h.hour::INTEGER
        WHERE o.rider_cost_per_order IS NULL OR o.rider_cost_per_order IS DISTINCT FROM
              h.rider_cost_per_order::DECIMAL(18,2)
    """) == 0
    assert db.execute("""
        SELECT DISTINCT packaging_cost_per_order, gross_margin_on_goods FROM fact_orders
    """).fetchall() == [(costs["packaging_cost_per_order"], costs["gross_margin_on_goods"])]
    enabled = db.execute("SELECT store_id FROM raw_stores WHERE night_enabled::BOOLEAN").fetchall()
    start, end = date(2026, 9, 28), date(2026, 11, 22)
    grid = {(s, start+timedelta(days=i)) for s, in enabled for i in range((end-start).days+1)}
    nights = db.execute("SELECT store_id, night_date, delivered_orders, fixed_cost_inr FROM fact_store_nights").fetchall()
    assert len(nights) == len(grid)
    assert {(s, d) for s, d, _, _ in nights} == grid
    demand = {(s, d): n for s, d, n in db.execute("""
        SELECT store_id, order_date, count(*) FROM fact_orders
        WHERE is_night AND is_post_launch GROUP BY store_id,order_date
    """).fetchall()}
    for store, day, n, fixed in nights:
        assert n == demand.get((store,day), 0)
        assert fixed == costs["night_store_cost_per_store_per_night_inr"]


def test_waterfall_and_dictionary(db, build):
    root, rows, paths, _ = build
    assert {p.stem for p in paths if p.suffix==".parquet"} == set(clean.KEYS)
    with (root / clean.REPORTS / "cleaning_waterfall.csv").open(encoding="utf-8",newline="") as f:
        saved = list(csv.DictReader(f))
    assert saved == [{k:str(v) for k,v in row.items()} for row in rows]
    for row in rows:
        assert row["input_count"]-row["affected_count"] == row["remaining_count"]
        assert row["justification"]
    delivered, pre, post, night, day = [r["remaining_count"] for r in rows[-5:]]
    assert pre + post == delivered == scalar(db, "SELECT count(*) FROM fact_orders")
    assert night + day == post
    assert night == scalar(db, "SELECT count(*) FROM fact_orders WHERE is_post_launch AND is_night")
    text = (root / clean.REPORTS / "data_dictionary.md").read_text(encoding="utf-8")
    for name in clean.KEYS:
        section = text.split("## "+name+"\n")[1].split("## ")[0]
        for field, dtype, *_ in db.execute(f"DESCRIBE {name}").fetchall():
            assert f"`{field}` | `{dtype}`" in section
