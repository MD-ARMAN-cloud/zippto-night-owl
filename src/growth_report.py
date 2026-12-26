"""Render the Phase 7 reports, offline Plotly exhibits and documentation."""
from pathlib import Path
import sys
import numpy as np
import pandas as pd
import plotly.graph_objects as go

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from src import demand_forecast as fc
from dashboard.growth import demand_chart,cohort_chart
from dashboard.formatting import money,num
from dashboard.config import NAVY,TEAL,INDIGO,RED
R=ROOT/'reports'
FIG=R/'figures'/'growth'


def read(name):
    return pd.read_csv(R/(name+'.csv'))


def table(header,rows):
    lines=[header.split('|'),['---']*len(header.split('|')),*rows]
    return '\n'.join('| '+' | '.join(map(str,r))+' |' for r in lines)


def ci(r,d=3):
    return f'[{r.ci_low:.{d}f}, {r.ci_high:.{d}f}]'


def band(r,l=95):
    return f"{num(r['lo'+str(l)])}–{num(r['hi'+str(l)])}"


def figure(fig,key,title,subtitle,ylabel):
    FIG.mkdir(exist_ok=True,parents=True)
    fig.update_layout(template='plotly_white',height=525,margin=dict(t=107,b=72,l=78,r=37),
        title=dict(text=f'<b>{title}</b><br><sup>{subtitle}</sup>',x=.055,y=.94,font_size=23),
        font=dict(family='Arial',color=NAVY,size=14),legend=dict(orientation='h',y=-.16),
        yaxis_title=ylabel,hovermode='x unified',paper_bgcolor='white',plot_bgcolor='white')
    fig.update_yaxes(gridcolor='#e5ebf5',zerolinecolor='#919eb3')
    fig.write_html(FIG/(key+'.html'),include_plotlyjs='directory',div_id='chart_'+key,
                   config={'displaylogo':False,'responsive':True})
    return f'[{title} · interactive](figures/growth/{key}.html)'


def behaviour():
    effects=read('customer_cohorts')
    adjusted=read('customer_adjusted')
    d=pd.read_parquet(fc.DATA/'fact_customer_behaviour.parquet')
    spill=read('customer_spillover').set_index('metric')
    bal=read('customer_balance')
    diag=read('customer_diagnostics')
    full,late=[adjusted[(adjusted.study==s)&(adjusted.metric=='day_orders')].iloc[0] for s in ('Full','Temporal')]
    p=effects.query("window=='post' and metric=='day_orders'").iloc[0]
    early=effects.query("window=='late' and metric=='day_orders'").iloc[0]
    zero=(d.pre_orders+d.post_orders+d.night_orders==0).sum()
    plot=figure(cohort_chart(effects),'daytime','Daytime purchasing by night adoption',
                'Eight weeks before and after launch · same customer groups, including zero orders','Orders per customer')
    lines=['# Do night customers also order more during the day?',
       f'**No clear difference.** Over the eight launch weeks, {num(p.n_night)} night buyers averaged '
       f'{p.night:.3f} day deliveries. The other {num(p.n_comparison)} customers averaged {p.comparison:.3f}. '
       f'The raw gap was {p.difference:+.4f} orders per customer (95% CI {ci(p,4)}). '
       f'After baseline adjustment the gap was {full.estimate:+.4f} (95% CI {ci(full,4)}, Holm p = {full.p_holm:.3f}). '
       'Both modest substitution and modest additional use remain plausible.',
       '## Population and timing',
       f'The assignment roster supplies {num(len(d))} customers including {num(zero)} with no delivered order anywhere. '
       'All outcomes use cleaned delivered placements in IST. Day runs from 04:00 through 23:59. Night buyers placed at '
       'least one night order from 28 September through 22 November 2026. Comparison customers placed none. '
       'Grouping on purchases during the outcome period creates selection risk. Demand intensity, work schedules '
       'and access can affect both behaviors. Assignment to the fee waiver is randomized. Night adoption is voluntary.',
       f'All {num(d.pre_observed_days.eq(56).sum())} customers signed up by 3 August, the start of the eight-week baseline. '
       f'{num(d.pre_orders.eq(0).sum())} had no baseline purchase and {num(d.pre_orders.lt(2).sum())} had fewer than two. '
       'They stay in the primary estimates. A no-purchase indicator and log transforms allow a distinct baseline at zero. '
       'The established-customer check requires at least two baseline orders and full observation.',plot]
    labels={'pre':'3 Aug – 27 Sep · baseline','post':'28 Sep – 22 Nov · after launch',
            'prior4':'31 Aug – 27 Sep · matched four-week baseline','late':'26 Oct – 22 Nov · subsequent daytime behavior'}
    names={'day_orders':'Orders / customer','conversion':'Day conversion (%)','gmv':'GMV / customer (₹)',
           'aov':'AOV (₹)','contribution':'CM / customer (₹)','repeat':'Repeat among day buyers (%)'}
    for window in labels:
        if window=='prior4':
            lines.extend(['## Temporal robustness',
                f'Freeze adoption after 25 October. The {num(early.n_night)} early adopters placed a night order in weeks 1–4. '
                f'The other {num(early.n_comparison)} include {num((d.adopter & ~d.early_adopter).sum())} people who adopted later. '
                'Later orders never define early membership. Compare day outcomes in weeks 5–8 with the final four weeks before launch. '
                'All adjustment features precede launch except assignment at launch. No early post-launch daytime outcomes are controls.',
                f'The later adjusted difference is {late.estimate:+.4f} orders per customer, 95% CI {ci(late,4)}. '
                'Separating the windows improves temporal ordering but leaves unmeasured selection.'])
        subset=effects[effects.window==window]
        lines.extend(['### '+labels[window],
            table('Day measure|Comparison|Night buyers|Difference|95% CI|Raw p|Holm p',[
            [names[r.metric],num(r.comparison,3),num(r.night,3),num(r.difference,3),ci(r),f'{r.p_value:.3g}',f'{r.p_holm:.3g}']
            for r in subset.itertuples()])])
    lines+=['## Estimation and model checks',
        'All differences are adopter minus comparison. Conversion divides buyers by the entire cohort. Repeat divides customers '
        'with two or more day deliveries by day buyers. AOV divides gross day GMV by day orders. Percentage contrasts are in points. '
        'Day contribution follows the Phase 3 goods-margin, discount, fee, rider and packaging formula. Linked refunds remain separate. '
        'Tests are two-sided at 5% with pointwise 95% intervals. Independent units are customers. Welch tests compare means. '
        'Conversion uses a pooled two-proportion test. AOV and repeat use customer-level ratio influence variances. '
        'Holm correction groups the six comparisons within each window.',
        'The primary model is an additive customer regression with an adoption indicator, pre-launch order count, GMV, '
        'tenure at assignment, their log(1+x) transforms, a zero-order indicator, city indicators and fee assignment. '
        'All have equal baseline exposure, so constant exposure drops out. HC3 errors allow unequal variance. The coefficient '
        'estimates a conditional mean difference under common slopes. Holm adjusts the two primary adjusted order contrasts. '
        'Other comparisons are separate sensitivity families by study.',
        table('Study|Measure|Method|N|Estimate|95% CI|p|Holm p',[
            [r.study,r.metric,r.method,num(r.n),num(r.estimate,4),ci(r,4),f'{r.p_value:.3g}',f'{r.p_holm:.3g}']
            for r in adjusted.itertuples()]),
        'The robust Poisson model reports an order-rate ratio with null 1. Other estimates use differences, including a linear '
        'probability sensitivity in percentage points. Change contrasts compare equal-length post-minus-pre differences via Welch. '
        'They do not assume that the cohorts would have followed parallel trends. Day spend and contribution are in rupees.',
        table('Study|Max abs SMD before / weighted|Fitted adoption range|Overlap ESS, others / night|Overlap order gap|OLS R²|Max leverage|Poisson dispersion',[
            [r.study,f"{bal.loc[bal.study==r.study,'raw_smd'].abs().max():.4f} / {bal.loc[bal.study==r.study,'overlap_smd'].abs().max():.4f}",
             f'{r.propensity_min:.3f}–{r.propensity_max:.3f}',f'{r.comparison_ess:,.0f} / {r.night_ess:,.0f}',
             f'{r.overlap_difference:+.4f}',f'{r.r_squared:.3f}',f'{r.max_leverage:.4f}',f'{r.poisson_dispersion:.2f}']
            for r in diag.itertuples()]),
        'Balance uses the difference divided by the root mean of the two sample variances. Constant fields have undefined SMD. '
        'A separate logistic propensity model on the same baseline covariates weights adopters by 1−p and others by p. '
        'This overlap estimate is a descriptive sensitivity with its own target population. Close balance is expected for modeled features. '
        f'The largest fraction of negative predicted order means was {diag.negative_fitted_pct.max():.2f}%. '
        'Poisson dispersion exceeds one, supporting sandwich errors. City and store spillovers can still weaken independence. '
        'Neither good overlap nor robust errors remove hidden confounding.',
        '## Separate randomized comparison',
        table('Fee waiver minus control|Control|Free|Difference|95% CI|p|Holm p',[
            [label,num(spill.loc[key].control,4),num(spill.loc[key].treatment,4),num(spill.loc[key].difference,4),
             ci(spill.loc[key],4),f'{spill.loc[key].p_value:.3g}',f'{spill.loc[key].p_holm:.3g}']
            for key,label in [('day_orders','Day orders per assignment'),('day_vc','Day VC per assignment (₹)'),
                              ('total_vc','All-hours VC per assignment (₹)')]]),
        'The fee-waiver intention-to-treat comparison retains every assignment. Day order and variable contribution tests reconcile '
        'to Phase 5. Daytime effects are inconclusive, and the estimated all-hours contribution declines. Both arms received night access. '
        'This design cannot estimate the effect of launching nights versus keeping stores closed.',
        '## Decision',
        'Avoid budgeting for incremental daytime cross-selling. Test a day offer on a randomized holdout among already identified '
        'night buyers. Track daytime repeat, all-hours margin, displacement across hours and post-offer retention. The data support '
        'neither a reliable engagement premium nor a claim that cannibalization is absent.',
        '[Cohorts](customer_cohorts.csv) · [Model estimates](customer_adjusted.csv) · [Balance](customer_balance.csv) · '
        '[Diagnostics](customer_diagnostics.csv) · [Randomized estimates](customer_spillover.csv) · [Preparation SQL](../sql/customer_behaviour.sql)',
        'Rebuild with `python src/customer_behaviour.py` followed by `python src/growth_report.py` after all Phase 7 inputs exist.']
    return '\n\n'.join(lines)


def forecast():
    hist=read('forecast_history')
    network=hist[hist.city=='Network']
    daily=read('forecast_daily').query("city=='Network'")
    weekly=read('forecast_weekly').query("city=='Network'")
    total=read('forecast_by_city')
    net=total.set_index('city').loc['Network']
    models=read('forecast_model_comparison')
    scores=models.query("city=='Network'")
    hold=scores.query("stage=='holdout'").set_index('model')
    best=hold.loc[net.model]
    cv=read('forecast_coverage').query('horizon==28')
    eco=read('forecast_economics')
    base=eco.query("policy=='Existing mix'").set_index('city')
    e=base.loc['Network']
    policy=eco.query("city=='Network'").set_index('policy')
    stress=read('forecast_sensitivity').query("city=='Network'")
    inputs=read('forecast_inputs')
    effect=read('weekly_experiment_effects').query("window=='pair' and metric=='night_frequency'")
    late=effect.iloc[-1]
    vol=hist.groupby('city').orders.agg(['mean','std','min','max'])
    week=hist.groupby(['week','city']).orders.sum().unstack()
    days=hist.groupby(['weekday','city']).orders.mean().unstack().reindex(
        ['Monday','Tuesday','Wednesday','Thursday','Friday','Saturday','Sunday'])
    weekly_network=week.Network
    excluded=fc.predict(fc.history().iloc[14:],28,net.model).sum()
    plot=figure(demand_chart(network,daily),'demand','Network night orders through 20 December',
        'Delivered nights in IST · shaded 80% and 95% conditional prediction intervals','Orders per day')
    results_fig=go.Figure()
    for city in ['Network','Pooled cities']:
        cut=models[(models.stage=='holdout')&(models.city==city)]
        results_fig.add_bar(x=cut.model,y=cut.wape,name=city,text=[f'{x:.2f}%' for x in cut.wape],
            textposition='outside',marker_color=TEAL if city=='Network' else INDIGO)
    results_fig.update_yaxes(range=[0,models.query("stage=='holdout'").wape.max()*1.12])
    checks=figure(results_fig,'backtest','One 28-day holdout','Network errors can offset across cities · lower is better','WAPE (%)')
    locations=base.drop('Network')
    fig=go.Figure()
    for key,label,color in [('density','Forecast',TEAL),('required_density','Break-even',INDIGO)]:
        fig.add_bar(x=locations.index,y=locations[key],name=label,marker_color=color,
                    text=[f'{v:.1f}' for v in locations[key]],textposition='outside')
    fig.update_yaxes(range=[0,locations.required_density.max()*1.23])
    gaps=figure(fig,'density','Night orders needed to cover scheduled costs',
           'Existing fee mix · all scheduled shifts charged','Orders per store-night')
    lines=['# Night delivery outlook · 23 November to 20 December 2026',
      f'**Plan for {num(net.orders)} night deliveries** across {num(e.enabled_store_nights)} scheduled store-nights '
      f'if the current fee experiment continues. The model gives an 80% range of {band(net,80)} orders and a 95% '
      f'range of {band(net)}. At {e.density:.2f} orders per store-night, projected contribution is {money(e.total_cm)} '
      f'({money(e.cm_per_order)} per delivery). Current economics require {e.required_density:.2f} orders per scheduled night.',
      'Keep paid delivery as the comparison and test the shift schedule before expanding. Even a universal paid policy '
      'leaves a network shortfall under the central assumptions. Run a short operational pilot in the two lowest-density '
      'cities, protect delivery times and confirm avoidable costs before cutting hours.',plot,
      '## Demand history',
      'The source is the complete enabled-store calendar joined upstream to cleaned delivered placements between '
      '00:00 and 04:00 IST, end exclusive. It spans 28 September to 22 November, 56 consecutive days across four cities. '
      'No pre-launch zeros enter the series. Forecasts concern delivered volume and cannot identify unserved demand.',
      table('Area|Daily mean|Daily SD|CV %|Min|Max|First 4 weeks|Last 4 weeks|Change %',[
          [k,num(r['mean'],1),num(r['std'],1),num(100*r['std']/r['mean'],1),num(r['min']),num(r['max']),
           num(week[k].iloc[:4].sum()),num(week[k].iloc[4:].sum()),num(100*(week[k].iloc[4:].sum()/week[k].iloc[:4].sum()-1),2)]
          for k,r in vol.iterrows()]),
      table('Launch week|'+'|'.join(week.columns),[[i,*[num(v) for v in row]] for i,row in week.iterrows()]),
      table('Mean by IST day|'+'|'.join(days.columns),[[k,*[num(v,1) for v in row]] for k,row in days.iterrows()]),
      f'The network peaked on {days.Network.idxmax()} on average and was quietest on {days.Network.idxmin()}. '
      f'There are only eight examples of each weekday. The first week had {num(weekly_network.iloc[0])} deliveries '
      f'and the last had {num(weekly_network.iloc[-1])}. The fall is concentrated early. The late plateau makes an extrapolated '
      f'downtrend uncertain. As a stability check, fitting the same model without the first fortnight gives {num(excluded)} '
      'deliveries. This diagnostic does not select or replace the model.',
      'Flag any day more than three robust scales from its own weekday median. The scale is the larger of '
      '1.4826 times the median absolute deviation and the square root of the weekday median. Keep every flag. '
      'These are review signals, without verified data errors or a confirmed structural break.',
      table('Date|Area|Orders|Robust score',[[x.date,x.city,num(x.orders),num(x.robust_z,2)] for x in hist[hist.outlier].itertuples()]),
      '## Model choice and chronological test',
      'The first 28 days end on 25 October. Only these dates enter selection. Expanding fits begin with 14 days. '
      'Seven-day validation advances one day at a time with training lengths 14–21. A 14-day validation has only one origin. '
      'Windows overlap. No 28-day validation fits inside development. The final 28 days, 26 October–22 November, '
      'are a single holdout scored from the day-28 origin without refitting. Later weekly monitoring origins use '
      'newly observed history to evaluate 7- and 14-day operations. They overlap this holdout and have no vote in model choice.',
      'Each method fits city histories independently and sums points to the network. Seasonal naïve repeats the last seven days. '
      'Weekday mean averages up to three recent examples per weekday. Seasonal smoothing updates separate weekday levels '
      'with weight 0.35 on the latest count. Ridge Poisson uses a log link with an unpenalized intercept, seven weekday '
      'effects and a linear trend in centered weeks. Fixed L2 penalties correspond to log-scale standard deviations of 0.20 '
      'for each weekday and 0.015 per week for trend. No holiday or marketing calendar was supplied.',
      'The development score averages mean fold WAPE plus 0.10 times its population standard deviation, giving equal weight '
      'to the two horizons and to network and pooled city errors. A single fold has no measurable variability and adds no '
      'penalty. Within 2% of the minimum, favour simplicity in the method order above. These are retrospective modeling choices. '
      'The holdout never enters the selection function.',
      table('Model|Development score|Holdout network WAPE %|Pooled city WAPE %',[
          [m,num(hold.loc[m].development_score,3),num(hold.loc[m].wape,3),
           num(models.query("stage=='holdout' and city=='Pooled cities' and model==@m").wape.item(),3)] for m in fc.METHODS]),
      f'**{net.model}** was selected before the 28-day evaluation. It reduced network holdout WAPE by '
      f'{best.improvement_pct:.2f}% relative to seasonal naïve. The signed daily bias was {best.bias:+.2f} orders. '
      'The advantage is modest. Seasonal naïve edged it at seven-day monitoring, and the weekday mean did better at '
      '14 days. Retain these challengers when refreshing the forecast. Local winners also vary. Reusing one specification '
      'across cities avoids fitting separate decisions to a single test window.',checks,
      table('Network test|Days|Method|Folds|MAE|RMSE|WAPE %|Bias/day|Gain vs naïve %',[
          [r.stage,r.horizon,r.model,r.folds,num(r.mae,2),num(r.rmse,2),num(r.wape,3),num(r.bias,2),num(r.improvement_pct,2)] for r in scores.itertuples()]),
      'Errors are forecast minus actual. MAE and RMSE use absolute and squared daily errors. Bias is mean signed error. '
      'WAPE divides summed absolute error by summed observations. Pooled city WAPE takes absolute errors before summing '
      'across cities. Relative gain is 100 × (1 − model WAPE / seasonal naïve WAPE). Monitor weekly with a fresh origin.',
      '## Conditional prediction ranges',
      'Refit on all 56 days. For each forecast origin, subtract each weekday mean within its training history. '
      'Each complete residual week is a joint vector of seven dates and four cities. Gaussian multiplier draws use 75% '
      'of the sample vector covariance plus 25% diagonal Poisson variance at the weekday means. The fixed shrinkage '
      'stabilizes a rank-deficient covariance from very few weeks. Generate independent weekly innovations and one perturbed '
      'training history per path. A finite-difference Jacobian carries estimation uncertainty into all leads together. '
      'This preserves same-week temporal dependence, cross-city shocks and shared parameter uncertainty. It assumes '
      'independent innovations across weeks and a locally linear response to estimation error.',
      f'Use {num(fc.DRAWS)} paths seeded by {fc.SEED} and training length. Round and floor simulated city counts at zero. '
      'Point expectations remain fractional. Sum within each path before taking central percentiles for city, network, '
      'week and entire horizon. Limits therefore need not add. Demand ranges exclude policy uncertainty, shocks to costs, '
      'structural change, holiday effects and model selection. The bands are approximate and can be conservative.',
      table('28-day holdout|Unit|Observations|80% covered|95% covered',[
          [k[0],k[1],len(g),int(g.cover80.sum()),int(g.cover95.sum())] for k,g in cv.groupby(['city','grain'])]),
      'All network days were inside both bands. This suggests possible overcoverage. With one 28-day test, correlated '
      'daily errors and only four training weeks at that origin, the nominal confidence levels cannot be verified. '
      'The weekly and total coverage samples are especially small.',
      table('Week starting|Network orders|80% range|95% range',[
          [r.date,num(r.orders,1),band(r,80),band(r)] for _,r in weekly.iterrows()]),
      table('Area|Four-week orders|80% range|95% range',[
          [r.city,num(r.orders,1),band(r,80),band(r)] for _,r in total.iterrows()]),
      '## Fee assumptions and novelty',
      f'The baseline assumes the existing randomized mix continues. Phase 5 lift fell from {effect.iloc[0].lift_pct:.2f}% '
      f'in weeks 1–2 to {late.lift_pct:.2f}% in weeks 7–8 (95% CI {late.lift_low_pct:.2f}% to {late.lift_high_pct:.2f}%). '
      'Use this late estimate as a conditional response, common across cities. It is uncertain and may disappear. '
      'The underlying trend already reflects historical promotional change. Do not apply another decay multiplier.',
      'Let p be each city’s assigned free share, r the late lift as a fraction, q the proposed free share and M the modeled '
      'mixed volume. Paid-equivalent demand is M / (1 + pr). Scenario volume is M × (1 + qr) / (1 + pr). '
      'The fee per modeled order is the control tariff × (1 − q) / (1 + qr). This uses the order-weighted fee mix '
      'and removes the mixed treatment effect exactly once. Carry the same factors through all demand paths. '
      'Universal rollout could change congestion, selection and basket mix. Scenario ranges condition on a fixed response.',
      table('Network policy|Orders|Fee/order ₹|Variable CM ₹|Fixed ₹|Total CM ₹|CM/order ₹|95% conditional CM ₹',[
          [k,num(r.orders),num(r.fee_per_order,2),num(r.variable_contribution),num(r.fixed_cost),num(r.total_cm),
           num(r.cm_per_order,2),f'{num(r.cm_lo95)} to {num(r.cm_hi95)}'] for k,r in policy.iterrows()]),
      '## Unit economics and schedule',
      f'Hold the current {int(inputs.stores.sum())} enabled stores open on all 28 nights. Each shift costs '
      f'{money(inputs.cost_per_shift.iloc[0])} even at zero orders. The paid fee is {money(inputs.tariff.iloc[0])}. '
      'Within each city carry forward the entire post-launch average goods revenue net of discounts, rider mix and '
      'packaging from Phase 3. Replace the fee component only. No extra refund debit or daytime benefit is included. '
      'Each city’s break-even volume is its scheduled cost divided by projected unit VC. The network threshold holds the '
      'forecast city mix constant. Since fixed expenses are fully charged, it is not a measure of avoidable cost.',gaps,
      table('Policy|Area|Orders|Orders/shift|Required/shift|Gap/shift|Growth %|CM ₹|CM/order ₹|Break-even',[
          [r.policy,r.city,num(r.orders),num(r.density,2),num(r.required_density,2),num(r.gap_per_store_night,2),
           num(r.growth_to_break_even_pct,2),num(r.total_cm),num(r.cm_per_order,2),'Yes' if r.break_even else 'No'] for r in eco.itertuples()]),
      'Bengaluru and Mumbai reach nonnegative point margins in the paid scenario, but their conditional ranges include losses. '
      'Gurugram and Hyderabad remain below break-even. Pilot changes to coverage and track service levels in those markets.',
      '### Sensitivity',
      'The grid changes demand and net variable contribution per order independently, leaving every scheduled shift in place. '
      'It is a stress test. Separate price-response cases use zero lift and the endpoints of the late experiment interval. '
      'These endpoints illustrate assumption risk and do not constitute a policy confidence interval.',
      table('Existing mix · network demand change %|VC/order change ₹|Contribution ₹',[
          [r.demand_change_pct,r.unit_vc_change,num(r.total_cm)] for r in stress.query(
               "assumption=='Late estimate' and policy=='Existing mix'").itertuples()]),
      table('Assumption|Lift %|Policy|Orders|Contribution ₹',[
          [r.assumption,num(r.lift_pct,2),r.policy,num(r.orders),num(r.total_cm)] for r in stress.query(
               "demand_change_pct==0 and unit_vc_change==0").itertuples()]),
      '## Reproduction and exports',
      'Use the project Python environment and the validated Phase 2–5 outputs. Run the following in order.',
      '```bash\npython src/customer_behaviour.py\npython src/demand_forecast.py\npython src/forecast_economics.py\npython src/growth_report.py\npython -m pytest -q\n```',
      ' · '.join(f'[{name.replace("_"," ")}](forecast_{name}.csv)' for name in
           ['history','daily','weekly','by_city','folds','model_comparison','coverage','inputs','scenarios','economics','sensitivity'])]
    return '\n\n'.join(lines)


DICTIONARY="""
## Phase 7 · Customer behaviour and four-week planning

All dates are placement dates in IST. Monetary values are INR. The two new Parquet files live in data/processed. The original DuckDB tables remain read-only.

### fact_customer_behaviour.parquet

One row per original assignment, keyed by customer_id. experiment_group, city, signup_date and assigned_at come from the customer and assignment dimensions. tenure_days is calendar tenure at assignment. pre_observed_days is capped at the 56-day baseline. Missing activity is zero.

| Fields | Meaning |
|---|---|
| night_orders, adopter | Number of night deliveries and any night delivery in launch weeks 1–8 |
| early_nights, early_adopter | Count and adoption flag frozen after launch week 4 |
| pre_orders, pre_gmv, pre_cm | Day deliveries, gross sales and daytime contribution from 3 August to 27 September |
| prior4_orders, prior4_gmv, prior4_cm | Matching four-week pre-launch baseline from 31 August |
| post_orders, post_gmv, post_cm | Day outcomes in launch weeks 1–8 |
| late_orders, late_gmv, late_cm | Day outcomes in launch weeks 5–8 |

customer_cohorts.csv compares the two membership definitions. Full uses pre and post. Temporal uses prior4 and late. Night minus comparison is the reported contrast. For rates the arm levels are percentages and differences use percentage points. Day repeat conditions on a day purchase. customer_adjusted.csv includes HC3 coefficients, a Poisson rate ratio with log-scale SE, established-customer checks and change contrasts. customer_balance.csv reports standardized mean differences. customer_diagnostics.csv includes effective sample sizes, overlap and model checks. customer_spillover.csv carries the original Phase 5 results.

### night_demand_daily.parquet and forecast exports

The historical key is date and city. Network is the sum of city rows. Do not add Network to its components. Launch week is numbered 1–8. weekday_mean and robust_z are full-history descriptive fields excluded from forecast training. forecast_history.csv mirrors the panel.

forecast_daily.csv, forecast_weekly.csv and forecast_by_city.csv contain existing-mix expectations and central prediction ranges. date and end_date are inclusive. Forecast weeks start on 23 November 2026. Whole-horizon rows use week 0. lo80, hi80, lo95 and hi95 are path percentiles. Intervals are aggregated within paths before computing limits. Decimal expected orders are intentional.

forecast_folds.csv identifies each expanding training boundary and evaluation period. forecast_model_comparison.csv contains MAE, RMSE, WAPE, signed bias, relative improvement and fold count by stage, horizon, model and geography. Pooled cities scores city-day errors without netting. forecast_coverage.csv records selected-model errors, bounds and coverage indicators for each origin and aggregation.

forecast_inputs.csv contains observed non-fee unit economics, assigned shares and schedule inputs. forecast_scenarios.csv uses policy, city, grain and date. forecast_economics.csv contains the total rows. Density and required_density are expected and break-even orders per enabled store-night. growth_to_break_even_pct is the nonnegative percentage increase required at constant unit contribution. cm_lo and cm_hi fields use the corresponding order paths with fixed fees and costs under each scenario. forecast_sensitivity.csv varies demand, rupees of VC per order and assumed late fee lift. Policy results are conditional.
"""

LOG="""
## Phase 7 · Customer behaviour and forecasting

- Defined buyer groups on the complete assignment spine. Retained customers with no activity and compared early adopters with everyone who had not adopted by the cutoff, including later adopters. Recomputed Phase 5 daytime contrasts independently. An imprecise association cannot establish an incremental engagement benefit.
- Reserved the last four weeks for a genuine horizon test. Model choice uses the first 28 dates only. Short validation windows overlap, and there is only one eligible 14-day development origin. Recorded the stronger short-horizon challengers and potential overcoverage instead of claiming general superiority.
- Used the late-period randomized effect to remove the existing fee mixture once before modeling alternative policies. A zero-lift case and the late confidence endpoints expose response uncertainty. No schedule savings or daytime cross-sell revenue were assumed.
- The first phone walkthrough detected a date tick touching the zero label. Explicit forecast-relative ticks corrected it. A navigation test also switched pages before committing the test filter state. Rerunning after a filter selection verified persistence. Desktop and mobile checks then passed, including the new page and download.
"""


def update(file,content):
    start,end='<!-- phase7:begin -->','<!-- phase7:end -->'
    path=R/file
    old=path.read_text(encoding='utf8')
    prefix,sep,rest=old.partition(start)
    if sep and end not in rest:
        raise ValueError('Unclosed phase marker')
    suffix=rest.partition(end)[2] if sep else '\n'
    path.write_text(prefix.rstrip()+'\n\n'+start+'\n'+content.strip()+'\n'+end+suffix,encoding='utf8',newline='\n')


if __name__=='__main__':
    for name,make in [('customer_behaviour',behaviour),('demand_forecast',forecast)]:
        (R/(name+'.md')).write_text(make()+'\n',encoding='utf8',newline='\n')
        print('Generated',name)
    update('data_dictionary.md',DICTIONARY)
    update('ai_judgment_log.md',LOG)
    from dashboard.build_data import refresh_reports
    refresh_reports()
