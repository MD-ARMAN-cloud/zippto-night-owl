"""Independent checks of the randomized experiment against the released ledgers."""
from datetime import date
import math
from pathlib import Path
import sys

import duckdb
import numpy as np
import pandas as pd
import pytest
from scipy import stats

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from src import experiment_analysis as e

ARMS = ("control", "free_delivery")


def table(name):
    return pd.read_csv(e.REPORTS / (name + ".csv"))


@pytest.fixture(scope="module")
def db():
    with duckdb.connect(str(e.DATA / "zippto.duckdb"), read_only=True) as con:
        yield con


@pytest.fixture(scope="module")
def prepared(db):
    return e.prepare(db)


@pytest.fixture(scope="module")
def users(prepared):
    return prepared[0]


@pytest.fixture(scope="module")
def results():
    frame = table("experiment_results").set_index("metric")
    assert frame.index.is_unique
    return frame


def test_exports_match_fresh_preparation(db, prepared):
    for name in (e.USERS, e.PANEL):
        path = str(e.DATA / (name + ".parquet"))
        for left, right in [(name, "read_parquet(?)"), ("read_parquet(?)", name)]:
            assert db.execute(f"SELECT * FROM {left} EXCEPT ALL SELECT * FROM {right} LIMIT 1",
                              [path]).fetchone() is None


def test_assignment_universe_and_zero_customers(db, users):
    roster = pd.read_csv(next(e.RAW.rglob("experiment_assignment.csv")))
    assert roster.customer_id.is_unique and users.customer_id.is_unique
    assert set(roster.experiment_group) == set(ARMS)
    assert set(users.assigned_at.dt.date) == {date(2026, 9, 28)}
    assert (users.signup_date <= users.assigned_at).all()
    assert users.set_index("customer_id").experiment_group.to_dict() == dict(
        zip(roster.customer_id, roster.experiment_group))
    never = db.execute("""
        SELECT customer_id FROM dim_customers ANTI JOIN fact_orders USING(customer_id)
    """).fetchall()
    idle = users[(users.night_orders + users.day_orders + users.pre_orders) == 0]
    assert set(idle.customer_id) == {r[0] for r in never}
    assert idle.drop(columns=["tenure_days"]).select_dtypes(include=["number","bool"]).eq(0).all().all()
    assert users.night_converted.equals(users.night_orders >= 1)
    assert users.night_repeat.equals(users.night_orders >= 2)


def test_compliance_balance_and_sample_ratio(db, users):
    checks = table("randomization_checks").set_index("diagnostic")
    assert checks.exceptions.dropna().eq(0).all()
    count = users.experiment_group.value_counts()
    chi_sq = (count["free_delivery"] - count["control"]) ** 2 / len(users)
    assert checks.loc["sample_ratio", "p_value"] == pytest.approx(stats.chi2.sf(chi_sq, 1))
    assert db.execute("""
        SELECT count(*) FROM fact_order_economics o JOIN dim_experiment a USING(customer_id)
        WHERE (o.delivery_fee=0) IS DISTINCT FROM (o.is_night AND a.experiment_group='free_delivery')
    """).fetchone()[0] == 0
    for field in ("pre_orders", "tenure_days", "pre_gmv", "pre_buyer", "pre_refunds"):
        c, t = [users.loc[users.experiment_group == arm, field].astype(float) for arm in ARMS]
        expected = (t.mean() - c.mean()) / math.sqrt((c.var() + t.var()) / 2)
        assert checks.loc[field, "smd"] == pytest.approx(expected)


def test_exact_q12(users, results):
    q = e.query12()
    row = results.loc["night_frequency"]
    for arm, prefix, side in zip(ARMS, ["control", "free"], ["control", "treatment"]):
        counts = users.loc[users.experiment_group == arm, "night_orders"]
        assert counts.sum() == q[prefix + "_orders"]
        assert len(counts) == row["n_" + side] == q[prefix + "_users"]
        assert (counts == 0).sum() == q[prefix + "_zero"]
        assert counts.mean() == row[side] == q[arm + "_rate"]
    assert row.lift_pct == q["relative_lift_pct"] == (row.treatment / row.control - 1) * 100


def test_panel_complete_and_constant(prepared, users):
    weeks = prepared[1]
    assert not weeks.duplicated(["customer_id", "launch_week_number"]).any()
    assert len(weeks) == len(users) * 8
    assert set(weeks.launch_week_number) == set(range(1, 9))
    assert (weeks.week_start == pd.Timestamp("2026-09-28")
            + pd.to_timedelta(weeks.launch_week_number - 1, unit="W")).all()
    assert weeks.night_converted.equals(weeks.night_orders > 0)
    wide = weeks.pivot(index="customer_id", columns="launch_week_number", values="night_orders")
    np.testing.assert_array_equal(wide.loc[users.customer_id].values, users[e.WEEKS].values)
    weekly = table("weekly_experiment_effects")
    assert len(weekly[weekly.window == "week"]) == 8 * 3
    for arm, side in zip(ARMS, ["control", "treatment"]):
        n = (users.experiment_group == arm).sum()
        assert weekly["n_" + side].eq(n).all()
        arm_panel = weeks[weeks.experiment_group == arm].groupby("launch_week_number")
        assert arm_panel.size().eq(n).all()
        for key, field, scale in [("night_frequency", e.NIGHT, 1), ("night_vc", e.VC, 1),
                                  ("conversion", "night_converted", 100)]:
            selected = weekly[(weekly.window == "week") & (weekly.metric == key)]
            np.testing.assert_allclose(selected.sort_values("start_week")[side],
                                       arm_panel[field].sum() * scale / n)


def test_order_ledger_and_shared_costs(db, users):
    # Compare exact decimals rather than totals rounded for the report.
    assert not db.execute("""
        WITH ledger AS (
            SELECT customer_id, sum(gmv) FILTER (is_night) AS gmv,
                sum(discount) FILTER (is_night) AS discounts,
                sum(delivery_fee) FILTER (is_night) AS fees,
                sum(refund_amount) FILTER (is_night) AS refunds,
                sum(variable_contribution) FILTER (is_night) AS night_vc,
                sum(variable_contribution) FILTER (NOT is_night) AS day_vc,
                sum(contribution_margin) FILTER (is_night) AS allocated,
                sum(allocated_night_store_cost) FILTER (is_night) AS fixed
            FROM fact_order_economics GROUP BY customer_id
        )
        SELECT customer_id FROM fact_experiment_users LEFT JOIN ledger USING(customer_id)
        WHERE night_gmv<>coalesce(gmv,0) OR night_discounts<>coalesce(discounts,0)
           OR night_delivery_fees<>coalesce(fees,0) OR night_refunds<>coalesce(refunds,0)
           OR night_variable_contribution<>coalesce(night_vc,0)
           OR day_variable_contribution<>coalesce(day_vc,0)
           OR night_fully_allocated_contribution<>coalesce(allocated,0)
           OR night_allocated_cost<>coalesce(fixed,0)
           OR total_variable_contribution<>day_variable_contribution+night_variable_contribution
        LIMIT 1
    """).fetchall()


def test_scaled_economics_excludes_fixed_costs(users, prepared):
    econ = table("experiment_economics").set_index("metric").estimate
    c, t = [users[users.experiment_group == a] for a in ARMS]
    def change(field):
        return t[field].sum() - c[field].sum() * len(t) / len(c)
    for name, field in [("orders", e.NIGHT), ("night_gmv", "night_gmv"), ("night_vc", e.VC),
                        ("day_vc", "day_variable_contribution"), ("total_vc", e.TOTAL),
                        ("fee_revenue", "night_delivery_fees")]:
        assert econ["incremental_" + name] == pytest.approx(change(field))
    assert econ.incremental_shared_fixed_cost == 0
    assert econ.allocated_accounting_change == pytest.approx(change(e.VC) - change("night_allocated_cost"))
    assert econ.gross_waived == t.night_orders.sum() * prepared[4]
    assert econ.expected_control_fees == pytest.approx(c.night_delivery_fees.mean() * len(t))
    assert econ.cost_per_incremental_order == pytest.approx(-change(e.VC) / change(e.NIGHT))


def check_welch(row, values, groups):
    c, t = [values[groups == a].astype(float) for a in ARMS]
    v, w = c.var() / len(c), t.var() / len(t)
    se = math.sqrt(v + w)
    df = (v + w)**2 / (v**2 / (len(c)-1) + w**2 / (len(t)-1))
    d = t.mean() - c.mean()
    radius = stats.t.ppf(.975, df) * se
    np.testing.assert_allclose([row.difference, row.se, row.ci_low, row.ci_high],
                               [d, se, d-radius, d+radius])
    np.testing.assert_allclose(row.p_value, 2 * stats.t.sf(abs(d) / se, df), rtol=1e-9)


@pytest.mark.parametrize("metric,col", [("night_frequency", e.NIGHT), ("night_vc", e.VC),
                                        ("total_vc", e.TOTAL)])
def test_welch_reference(users, results, metric, col):
    check_welch(results.loc[metric], users[col], users.experiment_group)


def test_paired_time_contrast(users):
    rows = table("weekly_experiment_effects")
    row, = rows[rows.window == "late_minus_early"].itertuples()
    paired = (users.week_7 + users.week_8 - users.week_1 - users.week_2) / 2
    check_welch(row, paired, users.experiment_group)
    pair = rows[(rows.window == "pair") & (rows.metric == "night_frequency")].set_index("start_week")
    assert row.difference == pytest.approx(pair.at[7,"difference"] - pair.at[1,"difference"])


@pytest.mark.parametrize("metric,threshold", [("conversion", 1), ("repeat", 2)])
def test_two_proportions_and_percentage_points(users, results, metric, threshold):
    contingency = pd.crosstab(users.experiment_group, users.night_orders >= threshold).loc[list(ARMS)]
    c, t = contingency[True] / contingency.sum(axis=1)
    row = results.loc[metric]
    assert row.unit == "pp"
    np.testing.assert_allclose([row.control, row.treatment, row.difference, row.lift_pct],
                               [c*100, t*100, (t-c)*100, (t/c-1)*100])
    assert row.p_value == pytest.approx(stats.chi2_contingency(contingency, correction=False).pvalue)


@pytest.mark.parametrize("metric,x,y,scale", [
    ("aov", "night_gmv", "night_orders", 1),
    ("refund_rate", "night_refunds", "night_gmv", 100),
    ("on_time", "night_on_time", "night_orders", 100),
    ("cm_per_order", "night_fully_allocated_contribution", "night_orders", 1),
    ("conditional_repeat", "night_repeat", "night_converted", 100),
    ("conditional_frequency", "night_orders", "night_converted", 1)])
def test_ratio_of_totals_clustered_by_customer(users, results, metric, x, y, scale):
    row = results.loc[metric]
    var = 0
    for arm, side in zip(ARMS, ["control","treatment"]):
        group = users[users.experiment_group == arm]
        a, b = group[x].astype(float), group[y].astype(float)
        ratio = a.sum() / b.sum()
        assert row[side] == pytest.approx(scale * ratio)
        var += len(a) * ((a - b*ratio)**2).sum() / ((len(a)-1) * b.sum()**2)
    assert row.se == pytest.approx(scale * math.sqrt(var))
    np.testing.assert_allclose(row.p_value, stats.chi2.sf((row.difference / row.se)**2, 1), rtol=1e-9)


def test_city_omnibus_as_joint_contrasts(users):
    city = table("city_experiment_effects")
    assert set(city.city) == set(users.city)
    for metric, group in city.groupby("metric"):
        assert len(group) == users.city.nunique() and group.city.is_unique
        for row in group.itertuples():
            counts = users[users.city == row.city].experiment_group.value_counts()
            assert [row.n_control, row.n_treatment] == counts.loc[list(ARMS)].tolist()
        contrasts = np.eye(len(group))[:-1]
        contrasts[:, -1] = -1
        differences = contrasts @ group.difference.values
        cov = contrasts @ np.diag(group.se.values**2) @ contrasts.T
        wald = differences @ np.linalg.solve(cov, differences)
        np.testing.assert_allclose(group.interaction_wald, wald)
        np.testing.assert_allclose(group.interaction_p, stats.chi2.sf(wald, len(group)-1))


def test_p_values_intervals_and_holm(results):
    assert set(results[results.family == "primary"].index) == {"night_frequency", "night_vc"}
    assert results.loc[results.control <= 0, ["lift_pct","lift_low_pct","lift_high_pct"]].isna().all().all()
    for name in ["experiment_results", "weekly_experiment_effects", "experiment_robustness",
                 "city_experiment_effects", "randomization_checks", "experiment_economics"]:
        frame = table(name)
        for col in ["p_value", "p_holm", "interaction_p", "interaction_p_holm"]:
            if col in frame:
                assert frame[col].dropna().between(0, 1, inclusive="right").all()
        for left, mid, right in [("ci_low","difference","ci_high"), ("lift_low_pct","lift_pct","lift_high_pct"),
                                 ("ci_low","estimate","ci_high"), ("bootstrap_low","difference","bootstrap_high")]:
            if {left, mid, right} <= set(frame):
                active = frame.dropna(subset=[left, right], how="all")
                assert active[mid].between(active[left], active[right]).all()
        if "p_holm" in frame:
            for _, family in frame.groupby("family"):
                ordered = family.sort_values("p_value")
                holm = np.maximum.accumulate(ordered.p_value.values * np.arange(len(ordered), 0, -1))
                np.testing.assert_allclose(ordered.p_holm, np.minimum(1, holm), rtol=1e-10)


@pytest.mark.parametrize("name", ["experiment_results","weekly_experiment_effects","city_experiment_effects"])
def test_published_denominators_and_scales(name):
    frame = table(name)
    scale = np.where(frame.unit == "pp", 100, 1)
    for side in ("control","treatment"):
        denominator = frame[side + "_denominator"]
        assert denominator.gt(0).all()
        np.testing.assert_allclose(frame[side], scale * frame[side + "_numerator"] / denominator)
    np.testing.assert_allclose(frame.difference, frame.treatment - frame.control, atol=1e-12)


def test_seeded_customer_bootstrap_matches_direct_draws(users):
    assert e.REPS >= 10_000
    sample = users.groupby("experiment_group").head(600)
    n_draws = 83
    streams = np.random.SeedSequence(e.SEED).spawn(2)
    draws = e.bootstrap(sample, repetitions=n_draws)
    for arm, stream in zip(ARMS, streams):
        block = sample[sample.experiment_group == arm][[e.NIGHT, "night_gmv"]].to_numpy(float)
        indices = np.random.default_rng(stream).integers(len(block), size=(n_draws,len(block)), dtype=np.int32)
        orders, gross = block[indices].sum(axis=1).T
        np.testing.assert_allclose(draws[arm]["aov"], gross / orders)
        np.testing.assert_allclose(draws[arm]["night_frequency"], orders / len(block))
        alternative = e.resample_means(block, np.random.default_rng(stream), n_draws, batch=7)
        np.testing.assert_allclose(alternative, block[indices].mean(axis=1))


def test_adjustment_has_only_baseline_information(users, db):
    assert not db.execute("""
        WITH pre AS (
            SELECT customer_id, count(*) AS n, sum(gmv) AS gross
            FROM fact_orders WHERE order_date BETWEEN DATE '2026-08-03' AND DATE '2026-09-27'
            GROUP BY customer_id
        )
        SELECT customer_id FROM fact_experiment_users LEFT JOIN pre USING(customer_id)
        WHERE pre_orders<>coalesce(n,0) OR pre_gmv<>coalesce(gross,0)
           OR pre_buyer<>(coalesce(n,0)>0) OR tenure_days<>(assigned_at-signup_date)
        LIMIT 1
    """).fetchall()
    for expanded in (False, True):
        allowed = ["pre_orders", "pre_gmv"] + (["tenure_days","pre_buyer"] if expanded else [])
        design = e.adjustment_design(users, expanded)
        assert set(design.columns) == {"const", "treatment", *allowed, *("arm_x_"+k for k in allowed)}
        pd.testing.assert_frame_equal(design, e.adjustment_design(users[["experiment_group", *allowed]], expanded))


def test_adjusted_arm_effects_against_separate_regressions(users):
    frame = table("experiment_robustness")
    rows = frame[frame.method == "CUPED"].set_index("metric")
    baseline = users[["pre_orders","pre_gmv"]]
    design = np.column_stack((np.ones(len(users)), baseline - baseline.mean()))
    for name, col in [("night_frequency", e.NIGHT), ("night_vc", e.VC), ("total_vc", e.TOTAL)]:
        intercepts = []
        for arm in ARMS:
            mask = users.experiment_group == arm
            coef = np.linalg.lstsq(design[mask], users.loc[mask, col].to_numpy(float), rcond=None)[0]
            intercepts.append(coef[0])
        row = rows.loc[name]
        assert row.difference == pytest.approx(intercepts[1] - intercepts[0])
        assert row.variance_reduction_pct == pytest.approx(100 * (1 - (row.se / row.unadjusted_se)**2))


def test_fresh_analysis_matches_published_estimates(prepared):
    # The draw count changes bootstrap limits only. All point estimates and
    # analytical inference must reproduce even in a fast, reduced-draw run.
    frames = e.analyze(*prepared, repetitions=80)
    for name, data in frames.items():
        published = table(name)
        assert published.columns.tolist() == data.columns.tolist()
        assert len(data) == len(published)
        for label in ("metric", "diagnostic", "city", "window", "method"):
            if label in data:
                assert data[label].tolist() == published[label].tolist()
        for key in ("control", "treatment", "difference", "estimate", "se", "p_value",
                    "p_holm", "interaction_p_holm", "smd", "exceptions"):
            if key in data:
                np.testing.assert_allclose(data[key], published[key], equal_nan=True, rtol=1e-9, atol=0)
