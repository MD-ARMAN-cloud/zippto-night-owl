"""Retrospective Phase 5 ITT analysis. Execute with the project's Python environment."""
from __future__ import annotations

import csv
import json
import math
import os
from pathlib import Path
from tempfile import TemporaryDirectory

import duckdb
import numpy as np
import pandas as pd
from scipy import stats
import statsmodels.api as sm
from statsmodels.stats.multitest import multipletests
from statsmodels.stats.proportion import proportions_ztest

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data" / "processed"
RAW = ROOT / "data" / "raw"
REPORTS = ROOT / "reports"
SQL = ROOT / "sql" / "experiment_analysis.sql"
USERS, PANEL = "fact_experiment_users", "fact_experiment_user_weeks"
CONTROL, TREATMENT = "control", "free_delivery"
ARMS = (CONTROL,TREATMENT)
NIGHT = "night_orders"
VC = "night_variable_contribution"
TOTAL = "total_variable_contribution"
COVARIATES = ("pre_orders","pre_gmv")
SEED, REPS = 20260928, 10_000
ALPHA = 0.05
Z = stats.norm.ppf(1-ALPHA/2)
WEEKS = [f"week_{i}" for i in range(1,9)]

# numerator, denominator (None for an arm mean), display unit, test family, interpretation
METRICS = {
    "night_frequency": (NIGHT,None,"orders/user","primary","Delivered night orders per assigned user."),
    "night_vc": (VC,None,"INR/user","primary","Incremental night economics with the schedule unchanged."),
    "conversion": ("night_converted",None,"pp","behavior","Reach among everyone assigned."),
    "repeat": ("night_repeat",None,"pp","behavior","At least two night orders among all assigned."),
    "aov": ("night_gmv",NIGHT,"INR/order","behavior","Average gross basket across the orders generated."),
    "conditional_frequency": (NIGHT,"night_converted","orders/buyer","descriptive","Orders per buyer. Buyer selection can change."),
    "conditional_repeat": ("night_repeat","night_converted","pp","descriptive","Repeat among selected night buyers."),
    "night_gmv": ("night_gmv",None,"INR/user","financial","Gross night sales per assigned user."),
    "night_fees": ("night_delivery_fees",None,"INR/user","financial","Recorded night fee revenue per assigned user."),
    "allocated_cm": ("night_fully_allocated_contribution",None,"INR/user","accounting","Includes a share of common costs."),
    "cm_per_order": ("night_fully_allocated_contribution",NIGHT,"INR/order","accounting","Night accounting margin per realized order."),
    "day_vc": ("day_variable_contribution",None,"INR/user","financial","Daytime contribution per assigned user."),
    "total_vc": (TOTAL,None,"INR/user","financial","Day plus night contribution with unchanged capacity."),
    "refund_rate": ("night_refunds","night_gmv","pp","guardrail","Refunded rupees per 100 rupees of gross night sales."),
    "on_time": ("night_on_time",NIGHT,"pp","guardrail","Night deliveries within the promise, including equality."),
    "day_orders": ("day_orders",None,"orders/user","guardrail","Daytime volume per assigned user."),
}
CITY_METRICS = ("night_frequency","conversion","aov","night_vc")


def require(ok, label):
    if not ok:
        raise ValueError("Phase 5 validation failed: "+label)


def query12():
    with (REPORTS/"answer_table.csv").open(encoding="utf-8", newline="") as f:
        row, = [r for r in csv.DictReader(f) if r["question_number"]=="12"]
    return json.loads(row["sql_results"])[0]


def prepare(db, export=None):
    source, = RAW.rglob("experiment_assignment.csv")
    db.execute("SET threads=2; SET TimeZone='UTC'")
    db.execute("""CREATE TEMP TABLE source_assignment AS
                  SELECT * FROM read_csv(?,header=true,all_varchar=true)""",[str(source)])
    db.execute(SQL.read_text(encoding="utf-8"))
    checks = dict(db.execute("SELECT diagnostic,failures FROM assignment_checks").fetchall())
    require(not any(checks.values()), str(checks))
    fees = db.execute("SELECT * FROM experiment_fees ORDER BY experiment_group,is_night").df()
    controls = fees.loc[(fees.experiment_group==CONTROL)&fees.is_night].iloc[0]
    require(controls.min_fee==controls.max_fee and controls.min_fee>0,"observed night control fee")
    u = db.execute(f"SELECT * FROM {USERS} ORDER BY customer_id").df()
    w = db.execute(f"SELECT * FROM {PANEL} ORDER BY customer_id,launch_week_number").df()
    require(u.customer_id.is_unique and len(u)==db.execute("SELECT count(*) FROM dim_experiment").fetchone()[0],
            "unique full assignment population")
    require(len(w)==8*len(u) and np.array_equal(w.customer_id,np.repeat(u.customer_id.values,8))
            and np.array_equal(w.launch_week_number,np.tile(np.arange(1,9),len(u))),"full panel")
    require(not u.isna().any().any() and not w.isna().any().any(),"unexpected null")
    require(np.array_equal(u[WEEKS].values,w.night_orders.values.reshape(-1,8)),"weekly counts")
    for col in [NIGHT,"day_orders",VC,"day_variable_contribution"]:
        require(np.allclose(w[col].values.reshape(-1,8).sum(axis=1),u[col],rtol=0,atol=1e-8),col)
    require(db.execute(f"""SELECT
        (SELECT sum({VC}) FROM {USERS})=(SELECT sum(variable_contribution) FROM fact_order_economics WHERE is_night)
        AND (SELECT sum({TOTAL}) FROM {USERS})=(SELECT sum(variable_contribution) FROM fact_order_economics)
        AND (SELECT sum(night_fully_allocated_contribution) FROM {USERS})=
            (SELECT sum(contribution_margin) FROM fact_order_economics WHERE is_night)
        AND (SELECT sum(night_refunds) FROM {USERS})=(SELECT sum(refund_amount) FROM fact_order_economics WHERE is_night)
        AND (SELECT sum(night_gmv) FROM {USERS})=(SELECT sum(gmv) FROM fact_order_economics WHERE is_night)
        AND (SELECT sum(night_delivery_fees) FROM {USERS})=(SELECT sum(delivery_fee) FROM fact_order_economics WHERE is_night)
    """).fetchone()[0],"order-level amounts and adjustments")
    q = query12()
    for arm,key in zip(ARMS,("control","free")):
        v = u.loc[u.experiment_group==arm,NIGHT]
        require((v.sum(),len(v),(v==0).sum())==(q[key+"_orders"],q[key+"_users"],q[key+"_zero"]),
                "Q12 "+arm)
    if export is not None:
        for name, keys in ((USERS,"customer_id"),(PANEL,"customer_id,launch_week_number")):
            db.execute(f"COPY (SELECT * FROM {name} ORDER BY {keys}) TO ? (FORMAT PARQUET, COMPRESSION ZSTD)",
                       [str(export/(name+".parquet"))])
    return u,w,checks,fees,float(controls.min_fee)


def pvalue(p):
    # Report tiny tails as conservative bounds and flag them in exports.
    return max(float(p),1e-300)


def holm(rows):
    for family in sorted({r["family"] for r in rows}):
        members = [r for r in rows if r["family"]==family]
        adjusted = multipletests([r["p_value"] for r in members],alpha=ALPHA,method="holm")[1]
        for row,p in zip(members,adjusted):
            row.update(p_holm=pvalue(p),reject_holm=bool(p<=ALPHA))
    return rows


def arm_stat(a, numerator, denominator):
    """Estimate and variance of a mean or a ratio using independent customer clusters."""
    x = a[numerator].to_numpy(dtype=float)
    if denominator is None:
        return x.mean(), x.var(ddof=1)/len(x)
    d = a[denominator].to_numpy(dtype=float)
    require(d.sum()>0,"undefined arm ratio")
    theta = x.sum()/d.sum()
    influence = (x-theta*d)/d.mean()
    return theta,influence.var(ddof=1)/len(x)


def effect(frame, name, spec=None):
    num,den,unit,family,meaning = spec or METRICS[name]
    arms = [frame.loc[frame.experiment_group==arm] for arm in ARMS]
    n0,n1 = map(len,arms)
    (c,vc),(t,vt) = [arm_stat(a,num,den) for a in arms]
    diff, se = t-c, math.sqrt(vc+vt)
    critical = Z
    if den is not None:
        method = "Customer ratio delta z"
        p = 2*stats.norm.sf(abs(diff/se)) if se else 1.
    elif unit=="pp":
        method = "Two-proportion pooled z"
        p = proportions_ztest([a[num].sum() for a in arms],[n0,n1])[1] if se else 1.
    else:
        method = "Welch t"
        if se:
            test = stats.ttest_ind(arms[1][num].astype(float),arms[0][num].astype(float),equal_var=False)
            p = test.pvalue
            critical = stats.t.ppf(1-ALPHA/2,test.df)
        else:
            p = 1.
    scale = 100 if unit=="pp" else 1
    lift = (t/c-1)*100 if c>0 and t>=0 else None
    low = high = None
    if c>0 and t>0:
        radius = Z*math.sqrt(vc/c**2+vt/t**2)
        low,high = (np.exp(np.log(t/c)+np.array([-radius,radius]))-1)*100
    elif name=="night_fees" and t==0 and c>0:
        low = high = -100.
    return dict(metric=name,family=family,unit=unit,n_control=n0,n_treatment=n1,
                control_numerator=arms[0][num].sum(),treatment_numerator=arms[1][num].sum(),
                control_denominator=arms[0][den].sum() if den else n0,
                treatment_denominator=arms[1][den].sum() if den else n1,
                control=c*scale,treatment=t*scale,difference=diff*scale,se=se*scale,
                ci_low=(diff-critical*se)*scale,ci_high=(diff+critical*se)*scale,
                lift_pct=lift,lift_low_pct=low,lift_high_pct=high,test=method,p_value=pvalue(p),
                p_is_upper_bound=p<1e-300,interpretation=meaning)


def balance(u, checks, fees):
    control,treated = [u[u.experiment_group==a] for a in ARMS]
    nc,nt = len(control),len(treated)
    rows = []

    def add(label,method,control_value=None,treatment_value=None,p=None,smd=None,exceptions=None,detail=""):
        rows.append(dict(diagnostic=label,method=method,n_control=nc,n_treatment=nt,
                         control=control_value,treatment=treatment_value,p_value=p,smd=smd,
                         abs_smd_ge_0_1=abs(smd)>=.1 if smd is not None else None,
                         exceptions=exceptions,detail=detail))
    add("sample_ratio","Chi-square 50:50",nc,nt,pvalue(stats.chisquare([nc,nt]).pvalue))
    for key,value in checks.items():
        add(key,"Integrity check",exceptions=int(value))
    for row in fees.itertuples():
        is_waiver = row.experiment_group==TREATMENT and row.is_night
        problems = row.orders-row.waived if is_waiver else row.waived+row.missing
        add(("night_" if row.is_night else "day_")+row.experiment_group+"_fee","Recorded fee check",
            exceptions=problems,detail=f"{row.orders:,} deliveries, {row.waived:,} zero fees, "
                                      f"range INR {row.min_fee:g} to {row.max_fee:g}")
    add("city_distribution","Chi-square independence",
        p=pvalue(stats.chi2_contingency(pd.crosstab(u.city,u.experiment_group),correction=False).pvalue))
    for city in sorted(u.city.unique()):
        u = u.assign(**{"city_"+city:u.city.eq(city)})
    binary = ["city_"+city for city in sorted(u.city.unique())]+["pre_buyer","pre_repeat","pre_refunded"]
    u = u.assign(pre_refunded=u.pre_refunds.gt(0))
    for key in binary+["tenure_days","pre_orders","pre_gmv","pre_refunds","pre_purchase_days","pre_discounts"]:
        x,y = [u.loc[u.experiment_group==a,key].to_numpy(float) for a in ARMS]
        sd = math.sqrt((x.var(ddof=1)+y.var(ddof=1))/2)
        if key in binary:
            p = proportions_ztest([y.sum(),x.sum()],[nt,nc])[1]
            method = "Two-proportion z"
        else:
            p = stats.ttest_ind(y,x,equal_var=False).pvalue
            method = "Welch t"
        add(key,method,x.mean(),y.mean(),pvalue(p),(y.mean()-x.mean())/sd if sd else None)
    return pd.DataFrame(rows)


def resample_means(values, rng, repetitions=REPS, batch=64):
    """Multinomial customer counts from iid within-arm index draws. Reuse across outcomes."""
    n,k = values.shape
    out = np.empty((repetitions,k))
    for start in range(0,repetitions,batch):
        b = min(repetitions-start,batch)
        idx = rng.integers(n,size=(b,n),dtype=np.int32)
        idx += (np.arange(b,dtype=np.int32)*n)[:,None]
        weights = np.bincount(idx.ravel(),minlength=b*n).reshape(b,n)
        out[start:start+b] = (weights.astype(float) @ values)/n
    return out


def bootstrap(u,repetitions=REPS,seed=SEED):
    fields = sorted({f for pair in METRICS.values() for f in pair[:2] if f is not None})
    draws = {}
    for group,stream in zip(ARMS,np.random.SeedSequence(seed).spawn(2)):
        values = u.loc[u.experiment_group==group,fields].to_numpy(dtype=float)
        boot = resample_means(values,np.random.default_rng(stream),repetitions)
        means = dict(zip(fields,boot.T))
        draws[group] = {name:means[x]/(means[y] if y else 1)*(100 if unit=="pp" else 1)
                        for name,(x,y,unit,*_) in METRICS.items()}
    return draws


def percentile(draw):
    return np.quantile(draw,[ALPHA/2,1-ALPHA/2])


def overall(u,draws):
    out = holm([effect(u,k) for k in METRICS])
    for row in out:
        x,y = [draws[a][row["metric"]] for a in ARMS]
        row["bootstrap_low"],row["bootstrap_high"] = percentile(y-x)
        if row["lift_pct"] is not None and np.all(x>0):
            row["bootstrap_lift_low_pct"],row["bootstrap_lift_high_pct"] = percentile(100*(y/x-1))
    return pd.DataFrame(out)


def over_time(u,w):
    """Block outcomes retain one observation per person, including the paired change."""
    out = []
    pairs = {}
    groups = [(i,i) for i in range(1,9)]+[(i,i+1) for i in range(1,9,2)]
    for start, end in groups:
        size = end-start+1
        kind = "week" if size==1 else "pair"
        frame = w[w.launch_week_number.between(start,end)]
        agg = frame.groupby("customer_id",sort=True).agg(
            experiment_group=("experiment_group","first"),night_orders=(NIGHT,"sum"),
            night_variable_contribution=(VC,"sum")).reindex(u.customer_id)
        agg["night_converted"] = agg[NIGHT]>0
        agg[[NIGHT,VC]] = agg[[NIGHT,VC]]/size
        if size==2:
            pairs[start]=agg[NIGHT]
        for metric in ("night_frequency","conversion","night_vc"):
            row=effect(agg,metric)
            row.update(window=kind,start_week=start,end_week=end,family=kind+"_"+metric)
            row["interpretation"] = ("At least one delivery during window." if metric=="conversion"
                                     else "Average per assigned customer per week.")
            out.append(row)
    paired=u[["customer_id","experiment_group"]].set_index("customer_id")
    paired["change"]=pairs[7]-pairs[1]
    row=effect(paired,"weekly_change",("change",None,"orders/user/week","time_contrast",
                "Weeks 7-8 minus 1-2. Compare customer differences between arms."))
    row.update(window="late_minus_early",start_week=1,end_week=8,
               lift_pct=None,lift_low_pct=None,lift_high_pct=None)
    return pd.DataFrame(holm(out+[row]))


def city_effects(u):
    local = []
    for city,data in u.groupby("city",sort=True):
        for name in CITY_METRICS:
            row = effect(data,name)
            row.update(city=city,family="exploratory_city")
            local.append(row)
    # Omnibus Wald test of equal arm contrasts in disjoint city strata.
    # Equivalent to testing all treatment-by-city coefficients jointly.
    interactions = []
    for name in CITY_METRICS:
        selection = [r for r in local if r["metric"]==name]
        delta = np.array([r["difference"] for r in selection])
        weight = 1/np.square([r["se"] for r in selection])
        statistic = np.sum(weight*(delta-np.average(delta,weights=weight))**2)
        df=len(delta)-1
        interactions.append(dict(metric=name,family="interaction",wald=statistic,df=df,
                                 p_value=pvalue(stats.chi2.sf(statistic,df))))
    tests = {r["metric"]:r for r in holm(interactions)}
    for row in holm(local):
        test=tests[row["metric"]]
        row.update(interaction_wald=test["wald"],interaction_df=test["df"],
                   interaction_p=test["p_value"],interaction_p_holm=test["p_holm"])
    return pd.DataFrame(local)


def adjustment_design(u,expanded=False):
    cols = list(COVARIATES)+(["pre_buyer","tenure_days"] if expanded else [])
    x = u[cols].astype(float)
    x = (x-x.mean())/x.std()
    t = u.experiment_group.eq(TREATMENT).astype(float).rename("treatment")
    return sm.add_constant(pd.concat([t,x,x.mul(t,axis=0).add_prefix("arm_x_")],axis=1))


def adjusted(u,key,expanded=False):
    model=sm.OLS(u[key].astype(float),adjustment_design(u,expanded)).fit(cov_type="HC2",use_t=False)
    lo,hi = model.conf_int().loc["treatment"]
    return dict(difference=model.params["treatment"],se=model.bse["treatment"],
                ci_low=lo,ci_high=hi,p_value=pvalue(model.pvalues["treatment"]),test="Interacted OLS HC2")


def robustness(u,overall_table,rate):
    indexed=overall_table.set_index("metric")
    out=[]
    def save(metric,method,est,detail="",adjust=False):
        base=indexed.loc[metric] if metric in indexed.index else None
        row = dict(metric=metric,method=method,detail=detail)
        row.update({k:est[k] for k in ("difference","se","ci_low","ci_high","p_value","test")})
        if base is not None:
            row.update(unadjusted=base.difference,unadjusted_se=base.se,
                       unadjusted_low=base.ci_low,unadjusted_high=base.ci_high)
        if adjust:
            row.update(variance_reduction_pct=100*(1-(est["se"]/base.se)**2))
        out.append(row)
    for name,key in (("night_frequency",NIGHT),("night_vc",VC),("total_vc",TOTAL)):
        for extended in (False,True):
            save(name,"expanded" if extended else "CUPED",adjusted(u,key,extended),
                 "Pre orders + GMV"+(" + buyer + tenure" if extended else ""),True)
    cap=float(u[NIGHT].quantile(.99,interpolation="higher"))
    factor=(cap/u[NIGHT].clip(lower=1)).clip(upper=1)
    def variant(name,method,x,info):
        frame=u[["experiment_group"]].assign(value=x)
        est=effect(frame,name,("value",None,"per user","sensitivity",info))
        save(name,method,est,info)
    for name,key in (("night_frequency",NIGHT),("night_vc",VC)):
        variant(name,"p99 exposure cap",u[key]*factor,
                f"Proportional order exposure cap {cap:g}, {(u[NIGHT]>cap).sum()} people affected.")
    for name,key,refund in (("night_vc",VC,"night_refunds"),("total_vc",TOTAL,"total_refunds")):
        for label,weight in (("refund_goods_base",rate),("refund_full",1)):
            variant(name,label,u[key]-weight*u[refund],f"Deduct {weight:g} times linked refunds.")
    for key in COVARIATES:
        variant(key,"pre_placebo",u[key],"Pre-launch contrast, prior to treatment.")
    for name,b in indexed.iterrows():
        save(name,"analytic vs bootstrap",b,"Percentile confidence intervals. P-value is analytical.")
        out[-1].update(bootstrap_low=b.bootstrap_low,bootstrap_high=b.bootstrap_high,
                       same_zero_conclusion=bool((b.ci_low<=0<=b.ci_high)==(b.bootstrap_low<=0<=b.bootstrap_high)))
    return pd.DataFrame(out)


def economics(u,est,draws,tariff):
    """Scale arm contrasts to the observed number assigned the waiver."""
    m = est.set_index("metric")
    n=int((u.experiment_group==TREATMENT).sum())
    def delta(k):
        return draws[TREATMENT][k]-draws[CONTROL][k]
    out=[]
    def add(metric,value,unit,sample=None,detail=""):
        low,high=percentile(sample) if sample is not None else (None,None)
        out.append(dict(metric=metric,estimate=value,unit=unit,ci_low=low,ci_high=high,
                        treatment_users=n,detail=detail))
    def impact(metric,key,unit="INR"):
        add(metric,m.loc[key,"difference"]*n,unit,delta(key)*n,"Treatment-control times treated users.")
    add("control_tariff",tariff,"INR/order",detail="Observed control fee.")
    add("orders_per_user",m.loc["night_frequency","difference"],"orders/user",delta("night_frequency"))
    impact("incremental_orders","night_frequency","orders")
    impact("incremental_night_gmv","night_gmv")
    treated = u[u.experiment_group==TREATMENT]
    waived=tariff*treated[NIGHT].sum()-treated.night_delivery_fees.sum()
    add("gross_waived",waived,"INR",detail="Observed treated volume at tariff, less observed treated fees.")
    add("expected_control_fees",n*m.loc["night_fees","control"],"INR",n*draws[CONTROL]["night_fees"],
        "Control revenue per assigned user applied to the treated population.")
    impact("incremental_fee_revenue","night_fees")
    impact("incremental_night_vc","night_vc")
    impact("incremental_day_vc","day_vc")
    impact("incremental_total_vc","total_vc")
    impact("allocated_accounting_change","allocated_cm")
    add("incremental_shared_fixed_cost",0,"INR",detail="Same scheduled store-nights in both counterfactuals.")
    base=m.loc["night_frequency","difference"]
    denominators=delta("night_frequency")
    if base>0 and np.quantile(denominators,.025)>0:
        for label,key in (("cost_per_incremental_order","night_vc"),("all_hours_cost_per_incremental_order","total_vc")):
            add(label,-m.loc[key,"difference"]/base,"INR/incremental order",
                np.divide(-delta(key),denominators,out=np.full_like(denominators,np.nan),where=denominators!=0),
                "Negative incremental variable contribution divided by incremental orders.")
    else:
        add("cost_per_incremental_order",None,"INR/incremental order",detail="Order effect too close to zero.")
    return pd.DataFrame(out)


def analyze(u,w,checks,fees,tariff,repetitions=REPS):
    sheet, = RAW.rglob("cost_sheet.json")
    rate = json.loads(sheet.read_text(encoding="utf-8-sig"))["gross_margin_on_goods"]
    draws=bootstrap(u,repetitions)
    estimates=overall(u,draws)
    require(estimates.iloc[0].lift_pct==query12()["relative_lift_pct"],"Q12 unrounded lift")
    frames = dict(randomization_checks=balance(u,checks,fees),experiment_results=estimates,
                  weekly_experiment_effects=over_time(u,w),city_experiment_effects=city_effects(u),
                  experiment_robustness=robustness(u,estimates,rate),
                  experiment_economics=economics(u,estimates,draws,tariff))
    for key,frame in frames.items():
        if "p_value" in frame and "p_is_upper_bound" not in frame:
            frame["p_is_upper_bound"]=frame.p_value.eq(1e-300)
        for p in ("p_value","p_holm","interaction_p","interaction_p_holm"):
            if p in frame:
                vals = frame[p].dropna()
                require(((vals>0)&(vals<=1)).all(),key+" p-values")
        if "difference" in frame:
            require(((frame.ci_low<=frame.difference)&(frame.difference<=frame.ci_high)).all(),key+" CI")
    return frames


def write_tables(frames,folder):
    for name,frame in frames.items():
        output=frame.copy()
        for col in ("p_value","p_holm","interaction_p","interaction_p_holm"):
            if col in output:
                output[col]=output[col].map(lambda x: "" if pd.isna(x) else f"{x:.12e}")
        output.to_csv(folder/f"{name}.csv",index=False,lineterminator="\n")


def run(html_only=False):
    if __package__:
        from . import experiment_figures as figures, experiment_report as report
    else:
        import experiment_figures as figures, experiment_report as report
    with TemporaryDirectory(dir=ROOT,prefix=".phase5-") as temp:
        stage=Path(temp)
        with duckdb.connect(str(DATA/"zippto.duckdb"),read_only=True) as db:
            u,w,checks,fees,tariff=prepare(db,stage)
        print(f"Prepared {len(u):,} users and {len(w):,} customer-weeks. Starting {REPS:,} resamples.",flush=True)
        frames=analyze(u,w,checks,fees,tariff)
        write_tables(frames,stage)
        images=stage/"figures"/"experiment"
        figures.html_figures(frames,images)
        if not html_only:
            figures.render(images)
        report.write(stage,frames,u,tariff)
        for path in sorted(stage.rglob("*")):
            if path.is_file():
                destination=(DATA if path.suffix==".parquet" else REPORTS)/path.relative_to(stage)
                destination.parent.mkdir(parents=True,exist_ok=True)
                path.replace(destination)
    report.terminal(frames)


if __name__ == "__main__":
    import argparse
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--html-only",action="store_true",help="Generate interactive figures without launching a browser.")
    run(parser.parse_args().html_only)
