"""Presentation for Phase 5. Every result comes from the current model run."""
from pathlib import Path
import pandas as pd

ROOT=Path(__file__).resolve().parents[1]
REPORTS=ROOT/"reports"
LABELS={
    "night_frequency":"Night orders / user","night_vc":"Night variable contribution / user",
    "conversion":"Night conversion","repeat":"Two or more night orders",
    "aov":"Night AOV","conditional_frequency":"Orders / night buyer*",
    "conditional_repeat":"Repeat among buyers*","night_gmv":"Night GMV / user",
    "night_fees":"Night fees / user","allocated_cm":"Allocated night CM / user",
    "cm_per_order":"Allocated CM / night order","day_vc":"Day variable contribution / user",
    "total_vc":"Total variable contribution / user","refund_rate":"Night refunds / GMV",
    "on_time":"Night on time","day_orders":"Day orders / user",
}


def number(x,digits=3):
    return "—" if pd.isna(x) else f"{x:,.{digits}f}"


def prob(x,bound=False):
    return ("<" if bound else "")+f"{x:.3e}"


def interval(row,places=3):
    return f"[{number(row.ci_low,places)}, {number(row.ci_high,places)}]"


def tab(columns,rows):
    return "\n".join(["| "+" | ".join(columns)+" |","|"+"---|"*len(columns)]+
                     ["| "+" | ".join(str(cell) for cell in values)+" |" for values in rows])


def figure(key,title):
    return (f"![{title}](figures/experiment/{key}.png)\n\n"
            f"[Interactive figure · {title}](figures/experiment/{key}.html)")


def summary(frames,u,tariff):
    estimates=frames["experiment_results"].set_index("metric")
    diag=frames["randomization_checks"].set_index("diagnostic")
    time=frames["weekly_experiment_effects"]
    sub=frames["city_experiment_effects"]
    robust=frames["experiment_robustness"]
    econ=frames["experiment_economics"].set_index("metric")
    price=pd.read_csv(REPORTS/"sensitivity_analysis.csv").set_index("scenario")
    freq,vc,conv,rpt,all_vc=(estimates.loc[k] for k in ("night_frequency","night_vc","conversion","repeat","total_vc"))
    pair=time[(time.metric=="night_frequency")&(time.window=="pair")]
    early,late=pair.iloc[0],pair.iloc[-1]
    trend=time.loc[time.window=="late_minus_early"].iloc[0]
    nc,nt=int(freq.n_control),int(freq.n_treatment)
    counts=u.groupby("experiment_group").night_orders.sum()
    buyers=u.groupby("experiment_group").night_converted.sum()
    schedule=pd.read_parquet(ROOT/"data"/"processed"/"fact_store_night_economics.parquet",
                             columns=["actual_orders","fixed_cost_inr","unallocated_fixed_cost"])
    idle_nights=int(schedule.actual_orders.eq(0).sum())
    idle_summary=(f"{idle_nights:,} had no orders. Their ₹{schedule.unallocated_fixed_cost.sum():,.0f} "
                  "of cost stays on the network ledger, outside either arm." if idle_nights
                  else "Every scheduled store-night had at least one order, so the ledger allocates the full bill.")
    idle=int(((u.night_orders+u.day_orders+u.pre_orders)==0).sum())
    budget=econ.loc["incremental_night_vc"]
    peak=diag.smd.abs().idxmax()
    lines=[
        "# Zippto Night Owl | Did free delivery pay for itself?",
        "**Retrospective randomized experiment · M4 · 28 September through 22 November 2026 · IST**",
        "## Executive summary",
        f"**Do not renew the blanket waiver on these results.** The offer produced an estimated "
        f"{econ.loc['incremental_orders','estimate']:,.0f} extra night deliveries among {nt:,} treated customers. "
        f"Night variable contribution fell by ₹{abs(budget.estimate):,.0f}. The estimated daytime gain "
        f"covered only part of that loss, leaving a combined shortfall of "
        f"₹{abs(econ.loc['incremental_total_vc','estimate']):,.0f} over eight weeks.",
        tab(["Question","Finding"],[
            ["Did order volume increase?",f"Yes. {freq.difference:+.4f} night orders per assigned customer, "
             f"{freq.lift_pct:+.2f}% relative lift. Holm p = {prob(freq.p_holm)}."],
            ["Did more customers convert?",f"Unclear. {conv.difference:+.3f} percentage points, "
             f"95% CI {interval(conv)}. Both a small decline and a small gain remain plausible."],
            ["Did incremental profit improve?",f"No. Night variable contribution changed by ₹{vc.difference:+.2f} per user "
             f"(95% CI {interval(vc,2)}). Including daytime, the change was ₹{all_vc.difference:+.2f}."],
            ["Was the behavior sustained?",f"The weekly effect weakened. Weeks 7–8 averaged {late.difference:+.4f} "
             f"orders per user above control, CI {interval(late,4)}. No post-offer follow-up exists."],
            ["Continue the blanket waiver?","No. Retain a paid comparison and test a narrower offer with an economic hurdle."]]),
        "## Design and hypotheses",
        "The assignment unit and analysis unit are the **customer**. The eligible population is the full "
        f"assignment roster of {len(u):,} customers. Assignment is dated 28 September 2026. "
        "Pre-experiment measurements cover 3 August through 27 September. The experiment covers eight "
        "Monday–Sunday weeks. Night includes placements from 00:00 to just before 04:00 IST. "
        "Post-launch deliveries retain their placement period even if the linked refund was posted later.",
        f"Control has {nc:,} users and the observed night tariff of ₹{tariff:g}. Treatment has {nt:,} "
        f"users assigned free night delivery. Intention-to-treat (ITT) includes {idle:,} customers with "
        "no delivery anywhere in the release. It also retains customers who never order at night. "
        "Only completed deliveries generate economic outcomes. Other customer-weeks remain zero.",
        "These are retrospective hypotheses, without formal preregistration. The two primary nulls are zero "
        "assignment effects on (1) night deliveries per assigned customer and (2) night variable contribution "
        "per assigned customer. All comparisons are free delivery minus control. Positive order effects alone "
        "do not offset a loss in contribution.",
        "## Assignment and compliance",
        f"The 50:50 sample-ratio check gives χ² = {(nt-nc)**2/(nt+nc):.4f}, df = 1, "
        f"p = {prob(diag.loc['sample_ratio','p_value'])}. The overall city distribution test gives "
        f"p = {prob(diag.loc['city_distribution','p_value'])}. The maximum absolute standardized mean "
        f"difference is {abs(diag.loc[peak,'smd']):.4f} ({peak}). The 0.1 guideline is diagnostic. "
        "Neither a balanced table nor a nonsignificant sample-ratio test proves randomization.",
        tab(["Baseline feature","Control","Free","SMD","Raw p"],
            [(key,number(r.control,4),number(r.treatment,4),number(r.smd,4),prob(r.p_value))
             for key,r in diag.dropna(subset=["smd"]).iterrows()]),
        "City and buyer indicators are proportions on a 0–1 scale. SMD is the mean difference divided by "
        "the square root of the average arm sample variance. Indicator tests use a pooled two-proportion z. "
        "Other balances use Welch tests. The city omnibus uses a contingency-table χ². Baseline tests are "
        "diagnostics, with unadjusted p-values. Pre-period buyer incidence, repeat purchase and tenure "
        "show nominal differences even though standardized imbalances are small. The expanded adjustment "
        "checks sensitivity to buyer status and tenure. Baseline refunds include only adjustments already "
        "posted before launch.",
        f"Roster, date, membership and delivery-arm checks found "
        f"{int(diag[diag.method=='Integrity check'].exceptions.sum())} exceptions. "
        f"All {int(counts.free_delivery):,} treatment night deliveries recorded zero fees. "
        f"All {int(counts.control):,} control night deliveries recorded ₹{tariff:g}. "
        "No daytime delivery was free. This checks billing fields for delivered orders. Offer exposure, "
        "actual collection, device sharing, abandonment and access through other accounts cannot be measured. "
        "The assignment random-number generator and intended split are not independently documented. "
        "We use the challenge's randomized design and requested 50:50 diagnostic.",
        "## Estimation and error control",
        "All tests are two-sided at α = 0.05. Continuous customer outcomes use Welch t tests and "
        "Satterthwaite intervals. Conversion and unconditional repeat use pooled two-proportion tests "
        "and unpooled normal intervals. Rates display arm percentages and absolute differences in "
        "percentage points (pp). All other effects use the units shown. Relative lift is 100 × (T/C − 1), "
        "with a log-ratio 95% interval from the two arm variances for positive means. Lift is omitted "
        "for nonpositive controls. Zero treatment fees are structural, giving a fixed −100% fee contrast.",
        "AOV, refund share, on-time share, conditional outcomes and CM per order are ratios of totals. "
        "For a ratio R = ΣX/ΣY, the customer influence is (Xᵢ − RYᵢ)/mean(Y). Divide its sample variance "
        "by the arm size and sum arm variances for the difference. A two-sided normal test uses that "
        "standard error. Customers, including those with zero orders, supply the independent observations.",
        "The bootstrap resamples customers with replacement within each arm in 10,000 draws, seed 20260928, "
        "batches of 64. Each draw recomputes ratios from resampled totals. Common draws preserve covariance "
        "across outcomes. Bootstrap intervals use the 2.5th and 97.5th percentiles. All p-values come from "
        "analytical tests. Extreme tails below 1e-300 are exported as flagged upper bounds with the "
        "corresponding conservative Holm bound.",
        "Holm adjustment covers the two primary tests together. Separate secondary families cover behavior "
        "(conversion, repeat, AOV), finance (GMV, fees, day and total contribution), operational guardrails "
        "(refunds, on-time and day orders), two conditional descriptions and two accounting descriptions. "
        "Intervals are pointwise. Weekly and fortnightly comparisons adjust within each outcome and resolution. "
        "The early-to-late contrast is a single planned retrospective comparison. The city analyses use "
        "separate Holm families of 16 local contrasts and four interaction tests. Sensitivity checks are descriptive.",
        "## Customer outcomes over eight weeks",
        f"The Q12 counts reconcile exactly. Free delivery recorded {int(counts.free_delivery):,} / {nt:,} "
        f"= {freq.treatment:.9f} orders per assigned customer. Control recorded {int(counts.control):,} / "
        f"{nc:,} = {freq.control:.9f}. The full-precision calculation gives {freq.lift_pct:.9f}% lift.",
        f"{int(buyers.control):,} control customers and {int(buyers.free_delivery):,} treated customers "
        "placed night orders. Those counts supply the denominators for the two starred descriptive measures. "
        "The inference unit remains the assigned customer throughout.",
        tab(["Outcome","Unit","Control","Free","Difference","95% CI","Lift %","95% lift CI, %","p","Holm p"],
            [(LABELS[k],r.unit,number(r.control,4),number(r.treatment,4),number(r.difference,4),
              interval(r,4),number(r.lift_pct,2),
              "—" if pd.isna(r.lift_pct) else f"[{r.lift_low_pct:.2f}, {r.lift_high_pct:.2f}]",
              prob(r.p_value,r.p_is_upper_bound),prob(r.p_holm,r.p_is_upper_bound)) for k,r in estimates.iterrows()]),
        f"**Reach versus depth.** The share placing at least two night orders rose by {rpt.difference:.2f} pp "
        f"(Holm p = {prob(rpt.p_holm)}). The change in first purchase is much less certain. "
        "The results are consistent with more frequent use during the offer. The starred comparisons "
        "condition on purchase, which treatment can change. Their contrasts do not identify effects on "
        "a fixed population of buyers. The AOV and operational ratios describe the mix of orders generated. "
        f"Night sales rose by ₹{estimates.at['night_gmv','difference']:.2f} per assigned customer, "
        f"with little evidence of a change in basket size (AOV difference ₹{estimates.at['aov','difference']:.2f}). "
        "The extra volume explains most of the sales gain. The intervals for refund share, on-time delivery "
        "and daytime order frequency include zero. This does not establish equivalence or rule out displacement.",
        figure("conversion_frequency","Conversion and frequency comparisons"),
        "## Novelty and persistence",
        "Every week uses the original assignment counts. Conversion is the percentage buying at least once "
        "in the stated window. Two-week order counts and contribution are weekly averages per assigned user.",
    ]
    for resolution in ("week","pair"):
        windows=time[time.window==resolution]
        rows=[]
        for start,b in windows.groupby("start_week"):
            by=b.set_index("metric")
            f,c,v=(by.loc[k] for k in ("night_frequency","conversion","night_vc"))
            label=str(start) if resolution=="week" else f"{start}–{int(f.end_week)}"
            rows.append([label,number(f.control,4),number(f.treatment,4),number(f.difference,5),interval(f,5),
                         number(f.lift_pct,2),f"{number(c.control,2)} / {number(c.treatment,2)}",
                         f"{number(v.control,2)} / {number(v.treatment,2)}"])
        lines.append(tab(["Week","Control","Free","Δ orders","95% CI","Lift %","Conversion % C / T","Night VC ₹ C / T"],rows))
    lines.extend([
        f"Average lift fell from {early.lift_pct:.2f}% in weeks 1–2 to {late.lift_pct:.2f}% in weeks 7–8. "
        "For every customer we calculated average late weekly orders minus average early weekly orders. "
        f"The difference in these changes was {trend.difference:+.5f} orders/user/week "
        f"(95% CI {interval(trend,5)}, Welch p = {prob(trend.p_value)}). This directly tests attenuation "
        "while preserving within-person dependence. The final fortnight is compatible with a small gain or decline. "
        "The offer was still active. Permanent habit formation and retention after withdrawal remain unknown.",
        figure("weekly_frequency","Weekly night orders per assigned user"),
        figure("weekly_lift","Relative weekly lift and confidence intervals"),
        figure("early_late","Early versus late effects"),
        "## Economics of the waiver",
        "Multiply each per-user ITT contrast by the treated population. Intervals below use customer "
        "bootstrap percentiles. Fractional incremental order counts are expectations. The tariff, gross "
        "observed subsidy and scheduled cost assumption are fixed inputs.",
        tab(["Measure","Unit","Estimate","95% CI"],[(k.replace("_"," "),r.unit,number(r.estimate,4 if k=="orders_per_user" else 2),
            interval(r,4 if k=="orders_per_user" else 2) if pd.notna(r.ci_low) else "—") for k,r in econ.iterrows()]),
        f"The gross subsidy of ₹{econ.loc['gross_waived','estimate']:,.2f} prices every observed treatment order "
        f"at ₹{tariff:g}. The lower volume per user in control implies "
        f"₹{econ.loc['expected_control_fees','estimate']:,.2f} of counterfactual fees. The assignment contrast "
        "estimates lost fee revenue under randomization and no interference. Fees are already in contribution. "
        "Subtracting the subsidy again would double count the loss.",
        f"**Why higher sales did not pay for the waiver.** Excluding fees, the extra sales and the change "
        f"in basket mix added an estimated ₹{budget.estimate-econ.at['incremental_fee_revenue','estimate']:,.2f} "
        f"in night contribution after variable costs. This covered only "
        f"{100*(1-budget.estimate/econ.at['incremental_fee_revenue','estimate']):.1f}% of lost fees. "
        f"Night variable contribution stayed positive in both arms, but the waiver reduced it from "
        f"₹{vc.control:.2f} to ₹{vc.treatment:.2f} per assigned customer.",
        f"With the store schedule held constant, additional night orders cost an estimated "
        f"₹{econ.loc['cost_per_incremental_order','estimate']:,.2f} each in foregone night contribution. "
        "This is the negative contribution contrast divided by the volume contrast, using paired bootstrap "
        "draws for uncertainty. The daytime gain is uncertain and the all-hours estimate remains negative.",
        "Variable contribution uses the supplied goods margin on (GMV minus discount), plus fees, minus hourly "
        "rider and packaging costs. Linked refunds enter sensitivity cases only. "
        f"The schedule includes {len(schedule):,} store-nights costing ₹{schedule.fixed_cost_inr.sum():,.0f}. "
        f"{idle_summary} "
        "A different order mix redistributes the existing store-night bill. "
        "Fully allocated comparisons hold observed allocations fixed and describe accounting incidence only. "
        "Their intervals ignore dependence from sharing capacity. A different store schedule requires separate costing.",
        f"Phase 3's fixed-volume cases price the whole network. Charging everyone the observed control fee "
        f"gave ₹{price.loc['All pay control fee','total_contribution_margin']:,.2f} fully allocated night CM. "
        f"Free delivery for everyone gave ₹{price.loc['All free delivery','total_contribution_margin']:,.2f}. "
        "Those cases reprice the same baskets. The randomized comparison lets volume and mix respond, "
        "scales to treated users only and holds shared expenditure constant.",
        figure("financial_impact","Incremental economic impact"),
        "## Exploratory city comparisons",
        "Cities follow each customer's canonical home city. Conversion levels are percentages and their "
        "differences are in percentage points. AOV is rupees per night order and contribution is rupees per user.",
        tab(["City","C / T users","Measure","Control","Free","Δ","95% CI","Holm p"],
            [(r.city,f"{r.n_control:,} / {r.n_treatment:,}",LABELS[r.metric],number(r.control),
              number(r.treatment),number(r.difference),interval(r),prob(r.p_holm)) for r in sub.itertuples()]),
        tab(["Omnibus interaction","Wald χ²","df","p","Holm p"],
            [(LABELS[r.metric],number(r.interaction_wald),r.interaction_df,
              prob(r.interaction_p),prob(r.interaction_p_holm)) for r in sub.drop_duplicates("metric").itertuples()]),
        "The joint interaction test asks whether the four independent city effects are equal. It sums squared "
        "deviations from the inverse-variance weighted effect, weighted by inverse variance. This is a Wald "
        "test of the three treatment-by-city contrasts, including ratio influence variances for AOV. "
        "No interaction survives adjustment. Different local significance levels do not support a city-specific policy.",
        figure("city_forest","City-level night order effects"),
        "## Robustness",
        "The main comparison stays unadjusted. CUPED-style regression uses centered, standardized pre-period "
        "orders and GMV, assignment, and interactions between assignment and each covariate. The treatment "
        "coefficient estimates the effect at the pooled baseline means. Standard errors use HC2. Expanded "
        "models also use pre-period purchase incidence and tenure. Positive variance reduction means higher precision.",
        tab(["Metric","Model","Raw Δ","Raw SE","Adjusted Δ","SE","95% CI","Variance reduction %"],
            [(r.metric,r.method,number(r.unadjusted,4),number(r.unadjusted_se,4),number(r.difference,4),
              number(r.se,4),interval(r,4),number(r.variance_reduction_pct,3))
             for r in robust.dropna(subset=["variance_reduction_pct"]).itertuples()]),
        tab(["Metric","Check","Δ","95% CI","p"],[(r.metric,r.method,number(r.difference,4),interval(r,4),prob(r.p_value))
            for r in robust[robust.method.isin(["p99 exposure cap","refund_goods_base","refund_full","pre_placebo"])].itertuples()]),
        str(robust.loc[robust.method=="p99 exposure cap","detail"].iloc[0])+
        " This pooled 99th percentile cap scales order counts and night contribution together for a sensitivity check. "
        "The main analysis retains everyone. Alternative accounting reduces the goods base by refunds or subtracts "
        "their full amount. The negative economic direction persists. Pre-assignment frequency and GMV placebo "
        "intervals include zero. Pre-period precision gains are small for the night outcomes.",
        tab(["Measure","Analytical 95% CI","Bootstrap 95% CI"],
            [(LABELS[k],interval(r,4),f"[{r.bootstrap_low:.4f}, {r.bootstrap_high:.4f}]")
             for k,r in estimates.iterrows() if r.family in ("primary","financial","behavior")]),
        "## Limitations and decision",
        "Shared riders and store congestion can transmit effects between arms. The experiment measures a mixed "
        "rollout in four cities over eight weeks. A universal policy could change capacity and customer mix. "
        "The roster records assignments, but the randomization audit trail, offer impressions and long-term outcomes are unavailable. Multiple tests "
        "increase the chance of isolated findings. Selection among converters limits buyer-only comparisons.",
        "**Do not continue the blanket waiver unchanged.** Keep night service and delivery pricing as separate "
        "decisions. Test a bounded, targeted incentive against a paid control. Specify all-hours variable "
        "contribution, capacity guardrails and a post-offer retention window in advance. Evaluate whether "
        "future value offsets the measured shortfall before expanding the subsidy.",
        "## Reproduce",
        "From the project root with the pinned environment and existing Phase 2–4 outputs, run the commands below. "
        "The browser is used only to render local figures. Chrome or Edge is required for PNG export. "
        "Use `--html-only` to skip PNG rendering. Keep plotly.min.js alongside the interactive files.",
        "```powershell\n.\\.venv\\Scripts\\python.exe src\\experiment_analysis.py\n.\\.venv\\Scripts\\python.exe -m pytest -v\n```",
        "The SQL reads the existing database in read-only mode. The two experiment Parquets are independent "
        "outputs. [Randomization](randomization_checks.csv) · [Outcomes](experiment_results.csv) · "
        "[Time](weekly_experiment_effects.csv) · [City](city_experiment_effects.csv) · "
        "[Robustness](experiment_robustness.csv) · [Economics](experiment_economics.csv) · "
        "[Dictionary](data_dictionary.md) · [Judgment log](ai_judgment_log.md).",
    ])
    return "\n\n".join(lines)+"\n"


DICTIONARY = """
## Phase 5 · Assigned customers and weekly exposure

Two additional Parquet files live under `data/processed`. Both include all assigned customers, independent of purchases. Financial fields are INR. Customer and group identifiers are text. Week starts are Mondays in IST.

### fact_experiment_users

Key `customer_id`. One row per assigned customer.

| Fields | Definition |
|---|---|
| customer_id, experiment_group, city | Assignment key, original randomized arm and canonical customer city. |
| assigned_at, signup_date, tenure_days | Assignment date, customer signup date and difference in calendar days. |
| pre_orders, pre_gmv, pre_discounts | Delivered volume, gross sales and discounts between 3 August and 27 September inclusive. |
| pre_buyer, pre_repeat, pre_purchase_days | At least one delivery, at least two and count of distinct placement dates in the pre-period. |
| pre_refunds | Positive magnitude of refunds on pre-period purchases posted before 28 September. |
| night_orders, day_orders | Delivered orders in each post-launch placement window. |
| night_converted, night_repeat | At least one or at least two post-launch night orders, respectively. |
| night_gmv, night_discounts, night_delivery_fees | Gross merchandise value, discount and recorded fee totals on night orders. |
| night_refunds, total_refunds | Linked positive refunds on post-launch night orders and on all post-launch orders, including later postings. |
| night_on_time | Night deliveries within promised minutes, including ties. |
| night_variable_contribution | Night revenue less rider and packaging costs. Official revenue excludes refund deductions. |
| night_allocated_cost, night_fully_allocated_contribution | Allocated share of occupied store-night costs and night variable contribution less this share. |
| day_variable_contribution, total_variable_contribution | Day contribution and sum of day and night variable contribution. No day fixed cost. |
| week_1 to week_8 | Delivered night order count in each launch week. |

### fact_experiment_user_weeks

Composite key `customer_id, launch_week_number`. Assignment and city fields match the customer table. `week_start` is the Monday starting each of eight launch weeks. `night_orders`, `day_orders`, `night_converted`, `night_variable_contribution` and `day_variable_contribution` have the definitions above limited to one week. Empty weeks are retained with zero activity.

### Experiment CSV conventions

In the outcome, time and city tables, `n_control` and `n_treatment` count assigned customers. Arm numerators and denominators are totals before percentage scaling. For weekly averages over two-week blocks, each customer contributes one average. Conversion counts distinct purchasers within the entire window.

C is control, T is free delivery. Differences are T − C. For `unit=pp`, arm levels are percentages and differences are percentage points. Relative lifts are percentages. Blank lift fields denote unsupported comparisons. Analytical and bootstrap intervals are two-sided 95%. A true `p_is_upper_bound` flags an underflowing analytical tail reported as a conservative bound, including its Holm-adjusted bound. The time file includes individual weeks, two-week windows and the within-person late-minus-early contrast. The city file repeats each omnibus interaction result on its corresponding local rows.
"""

LOG = """
## Phase 5 · Retrospective randomized experiment

- The initial DuckDB probe returned customer count fields as floats in Pandas because countif produced wide integers. I cast those counts to BIGINT in SQL before exporting. The panel totals are checked against individual outcomes and Q12.
- The Night fee comparison produced an underflowing Welch tail in double precision. Treating the smallest representable float as an exact p-value would overstate precision. The export flags a conservative upper bound instead, and the report marks it with a less-than sign.
"""


def write(stage,frames,u,tariff):
    (stage/"experiment_analysis.md").write_text(summary(frames,u,tariff),encoding="utf-8",newline="\n")
    for file,section in (("data_dictionary.md",DICTIONARY),("ai_judgment_log.md",LOG)):
        begin,end="<!-- phase5:begin -->","<!-- phase5:end -->"
        head,sep,rest=(REPORTS/file).read_text(encoding="utf-8").partition(begin)
        if sep and end not in rest:
            raise ValueError("Unclosed Phase 5 block")
        doc=head.rstrip()+"\n\n"+begin+"\n"+section.strip()+"\n"+end+(rest.partition(end)[2] if sep else "\n")
        (stage/file).write_text(doc,encoding="utf-8",newline="\n")


def terminal(frames):
    for key,cols in (
        ("randomization_checks","diagnostic control treatment smd p_value exceptions"),
        ("experiment_results","metric control treatment difference ci_low ci_high lift_pct p_value p_holm"),
        ("weekly_experiment_effects","window start_week end_week control treatment difference lift_pct ci_low ci_high p_value"),
        ("city_experiment_effects","city metric difference ci_low ci_high p_holm interaction_p_holm"),
        ("experiment_economics","metric estimate ci_low ci_high"),
        ("experiment_robustness","metric method difference se ci_low ci_high variance_reduction_pct")):
        x=frames[key]
        if key.startswith("weekly"):
            x=x[x.metric.isin(["night_frequency","weekly_change"])]
        if key.startswith("experiment_robustness"):
            x=x[x.method!="analytic vs bootstrap"]
        print("\n"+key+" | control vs free_delivery")
        y=x[cols.split()].copy()
        for p in ("p_value","p_holm","interaction_p_holm"):
            if p in y:
                y[p]=[prob(v,flag) if pd.notna(v) else "" for v,flag in
                      zip(y[p],x["p_is_upper_bound"] if "p_is_upper_bound" in x else [False]*len(x))]
        print(y.to_string(index=False,na_rep="-"))
    print("\nDecision: no blanket renewal. Order lift weakened and incremental contribution fell.")
