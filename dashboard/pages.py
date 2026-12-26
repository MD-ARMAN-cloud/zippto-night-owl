"""Page composition. Population-specific views never accept purchase-based cohorts."""
from html import escape
import numpy as np
import pandas as pd
import streamlit as st

from . import charts as ch
from .growth import growth
from assistant.page import page as ask_owl
from .charts import box
from .config import DATA, GREEN, INDIGO, PAGES, RED, TEAL, WEEKS, Scope
from .data_access import calendar, report
from .formatting import cards, download, grid, heading, lead_cards, money, note, num, pct, tone
from .metrics import metrics, refunds, simulate, night_gap, night_matrix, timeline, total


def common_footer(scope,row):
    with st.expander('Exact metrics and download'):
        detail=row.to_frame().T
        grid(detail.T.rename(columns={detail.index[0]:'Value'}).rename_axis('Metric').reset_index())
        download(detail,'selected_totals')
    with st.expander('How to read these numbers'):
        st.markdown("""Only cleaned post-launch deliveries enter this selection. Night spans **00:00–03:59 IST**.
Weeks start on Monday. Amounts are in rupees. L means lakh and Cr means crore.
AOV uses original GMV. Net GMV subtracts linked refunds. The refund rate divides refunded rupees by original GMV.
On-time includes deliveries at the promised minute. CM means contribution margin.

Repeat rate divides customers with two or more matching deliveries by all buyers in this selection.
Every chart recalculates ratios from totals. An empty selection in a filter means all values.

The official margin uses the economics ledger. Fixed costs follow the original allocation.
An hour or assignment subset retains only its order shares. Idle store-nights enter complete
night schedules only. Day carries no night store costs. Comparing experiment arms here is descriptive.
Use Experiment lab for the assigned-user comparison.""")
        st.caption('Drag to zoom on a plot. Double-click to restore the view. Hover for exact amounts.')


def financial_cards(row):
    cards([('Net GMV',money(row.net_gmv,True),'After refunds','',money(row.net_gmv)),
           ('Total contribution',money(row.cm,True),'After fixed costs',tone(row.cm),money(row.cm)),
           ('Unique customers',num(row.customers),num(row.repeaters)+' repeat buyers'),
           ('Refund rate',pct(row.refund_pct),'Share of gross GMV')])


def network_finding():
    """Return the full-network recommendation independently of the order filters."""
    night=total(Scope(period='Night'))
    results=report('experiment_results').set_index('metric')
    lift=results.at['night_frequency','lift_pct']
    effect=results.at['night_vc','difference']
    loss=night.cm<0
    recommendation=('Pause night expansion until more orders cover the store bill.' if loss
                    else 'Monitor the margin as night volume grows.')
    recommendation+=(' End the blanket fee waiver.' if effect<0 else ' Review the fee experiment.')
    figures=[
        ('Night loss' if loss else 'Night contribution',money(abs(night.cm),True),money(night.cm),'cost' if loss else ''),
        ('Night CM / order',money(night.cm_order),money(night.cm_order),'cost' if loss else ''),
        ('Waiver order lift',('+' if lift>0 else '')+pct(lift),'Orders per assigned user',''),
        ('Waiver effect / assigned user',money(effect),'Effect on night variable contribution','cost' if effect<0 else '')]
    stats=''.join(f'<div title="{hint}"><span>{label}</span><strong class="{cls}">{value}</strong></div>'
                  for label,value,hint,cls in figures)
    return f"""<section class="network" aria-label="Network recommendation">
        <div class="network-tag">Full network · All launch weeks · Independent of filters</div>
        <div class="decision">{recommendation}</div>
        <div class="evidence">{stats}</div>
        <div class="bridge">Night deliveries generated <b>{money(night.vc,True)}</b> after variable costs.
        Scheduled store costs of <b>{money(night.fixed,True)}</b> left <b>{money(night.cm,True)}</b> in contribution.
        The waiver effect measures the change in night variable contribution versus paid delivery.</div></section>"""


def overview(scope,row):
    weekly=timeline(scope,('wk',))
    lead_cards(row,weekly)
    by_period=metrics(scope,('period',))
    by_city=metrics(scope,('city',),False).sort_values('cm_order',ascending=False)
    trend=metrics(scope,('wk','period'),False)
    if row.orders:
        if len(by_period)==2 and by_period.orders.min()>0:
            night,day=(by_period.set_index('period').loc[p] for p in ['Night','Day'])
            desc=(f'Night accounts for {pct(night.share)} of orders and contributes '
                  f'<b>{money(night.cm_order)}</b> per delivery. Day contributes <b>{money(day.cm_order)}</b>.')
        else:
            desc=(f'After variable costs, {money(row.vc,True)} remains to cover '
                  f'{money(row.fixed,True)} in allocated fixed costs.')
        note('In this selection',desc,'amber' if row.cm<0 else 'teal')
    left,right=st.columns(2)
    with left:
        box('volume','When customers order','Delivered orders by launch week',
            ch.series(trend,'orders',weekly.wk,fmt=num))
    with right:
        box('trend','What each week contributes','Fully allocated margin · ₹ lakh',
            ch.series(trend,'cm',weekly.wk,'line',100000))
    financial_cards(row)
    left,right=st.columns(2)
    with left:
        box('per','What one delivery earns','Contribution per order · ₹',
            ch.bars(by_period.period,by_period.cm_order),195)
    with right:
        box('ranking','Where each order earns the most','Cities ranked by contribution per order · ₹',
            ch.bars(by_city.city,by_city.cm_order),195)
    components(row)
    with st.expander('Weekly totals and customer metrics'):
        grid(weekly,'weekly_metrics')


def components(row):
    box('composition','How revenue covers operating costs','Revenue and expense components · ₹ lakh',
        ch.bars(['Goods margin','Delivery fees','Riders','Packaging','Store costs'],
                [row.goods,row.fees,-row.riders,-row.packaging,-row.fixed],scale=100000),216)


def comparison(scope,row):
    band=metrics(scope,('period',)).set_index('period')
    note('Night window','00:00 to before 04:00 IST. Each column uses its own buyers. '
         'Order share uses all deliveries in the current selection.')
    items=[('Delivered orders','orders',num),('Order share','share',pct),('AOV','aov',money),
           ('On time','on_time_pct',pct),('Refunds / GMV','refund_pct',pct),('Unique buyers','customers',num),
           ('Repeat buyers','repeaters',num),('Repeat rate','repeat_pct',pct),
           ('Variable contribution','vc',money),('Fully allocated CM','cm',money),('CM per order','cm_order',money)]
    table={'Measure':[item[0] for item in items]}
    for p in ['Night','Day']:
        included=any((h<4)==(p=='Night') for h in scope.hours)
        table[p]=[fn(band.at[p,k]) if p in band.index else ('0' if included and k in ('orders','repeaters','customers')
                                                        else '—') for _,k,fn in items]
    with st.container(border=True,key='box_compare'):
        heading('Two trading windows, one cost ledger','A dash indicates an excluded window or an unavailable ratio.')
        st.table(pd.DataFrame(table).set_index('Measure'))
        download(band.reset_index(),'window_comparison')
    hr=timeline(scope,('hr',))
    grid_week=timeline(scope,('hr','wk'))
    box('hours','Demand through the day','Orders by IST placement hour · Teal marks the night window.',
        ch.hourly(hr,'orders'))
    if any(h in scope.hours for h in (4,5)):
        st.caption('04:00 and 05:00 are day hours. Both have zero observed deliveries in the release.')
    box('hourprofit','Which hours cover costs?','Contribution per order · ₹. Empty hours have no margin per order.',
        ch.hourly(hr,'cm_order'))
    left,right=st.columns(2)
    with left:
        box('pattern','When demand is concentrated','Orders by IST hour and launch week · darker means more orders',
            ch.heat(grid_week,'hr','wk','orders',num,False),max(240,len(hr)*21+50))
    with right:
        for k,title,key in [('on_time_pct','Deliveries within promise','ontime'),('repeat_pct','Buyers who return','repeat')]:
            box(key,title,'Share within each window · %',
                ch.bars(band.index,band[k],pct,colors=[ch.BANDS[p] for p in band.index]).update_xaxes(range=[0,100]),195)
    with st.expander('Hourly totals'):
        grid(hr,'hourly_metrics')
        download(grid_week,'hour_week','Download hour × week CSV')


LEVERS={'demand':('Demand growth (%)',-50,150,5),'rider':('Rider cost reduction (%)',0,60,5),
        'fixed':('Store fixed cost reduction (%)',0,100,5),'fee':('Fee adjustment (₹ / order)',-25,50,1),
        'aov':('AOV change (%)',-30,60,5)}


def reset_scenario():
    for k in LEVERS:
        st.session_state['scenario_'+k]=0
    st.session_state['basis']='Night only'


def simulator(scope,row):
    with st.container(border=True,key='box_simulator'):
        heading('What would change the result?','Mechanical scenario · Costs and mix per order stay constant unless adjusted. No automatic demand response.')
        observed=metrics(scope,('period',),False)
        periods=set(observed.loc[observed.orders.gt(0),'period'])
        label='No deliveries'
        if len(periods)==2:
            basis=st.radio('Scenario scope',['Night only','Current selection'],horizontal=True,key='basis')
            if basis=='Night only':
                row=total(scope._replace(period='Night'))
                label='Night only'
            else:
                label='Day and night'
        elif periods:
            label=next(iter(periods))+' only'
        st.markdown(f"**Simulating {label.lower()}** · {num(row.orders)} baseline deliveries · Active filters retained")
        left,right=st.columns(2)
        settings={}
        for i,(k,(lever_label,minimum,maximum,step)) in enumerate(LEVERS.items()):
            with (left if i%2==0 else right):
                settings[k]=st.slider(lever_label,minimum,maximum,value=0,step=step,key='scenario_'+k)
        with right:
            st.button('Reset scenario',key='reset_scenario',on_click=reset_scenario,icon=':material/restart_alt:')
        if not row.orders:
            st.info('This scope has no order mix to simulate.')
            return
        result=simulate(row,**settings)
        cards([(title,money(result[k],k!='per_order'),detail,tone(result[k]),money(result[k]))
               for title,k,detail in [('Baseline CM','baseline','Official ledger'),('Simulated CM','simulated','After adjustments'),
                                       ('Simulated CM / order','per_order','Per modeled order'),('Change','change','Against baseline')]])
        status='Break-even reached' if result['break_even'] else 'Below break-even'
        extra=' A fee below zero represents a customer credit.' if settings['fee']<0 else ''
        note(status,f"<b>{label}</b> · {num(result['modeled_orders'],1)} modeled orders. AOV changes gross sales at a fixed discount "
             "per order. Demand scales revised variable contribution once. Store costs change separately."+extra,
             'teal' if result['break_even'] else 'amber')
        download(pd.DataFrame([{'scope':label,**settings,**result}]),'scenario','Download scenario')


def profit(scope,row):
    financial_cards(row)
    names=['Goods margin','Fees','Riders','Packaging','Stores','CM']
    values=[row.goods,row.fees,-row.riders,-row.packaging,-row.fixed,row.cm]
    box('bridge','From goods margin to contribution','₹ lakh · Fixed store charges enter once.',
        ch.waterfall(names,values,scale=100000),285)
    simulator(scope,row)
    st.subheader('Night break-even at observed costs')
    if scope.whole_nights:
        nights=calendar(scope)
        base=total(scope._replace(period='Night'))
        if len(nights):
            gap=night_gap(base,len(nights))
            cards([('Actual orders',num(gap['actual'],2),'Per store-night'),
                   ('Required orders',num(gap['required'],2),'Per store-night'),
                   ('Additional orders',num(gap['extra'],2),'Per store-night'),
                   ('Demand growth',pct(gap['growth']),'Required for break-even')])
            st.caption(f"Night baseline · {num(len(nights))} scheduled store-nights under the active filters. "
                       "Demand alone changes at the observed contribution per delivery. The sliders above affect only the "
                       "simulation. A dash means the current mix offers no finite volume target.")
        else:
            st.info('No night-enabled shifts were scheduled for these stores.')
    else:
        st.info('Choose All or Night and clear hour and assignment filters to evaluate a full store-night.')
    city=metrics(scope,('city',),False).sort_values('cm',ascending=False)
    a,b=st.columns(2)
    with a:
        box('citycm','Which cities cover costs?','Fully allocated contribution · ₹ lakh',
            ch.bars(city.city,city.cm,scale=1e5),220)
    with b:
        box('costmix','Where the operating budget goes','Cost components · ₹ lakh',
            ch.bars(['Riders','Packaging','Fixed stores'],[row.riders,row.packaging,row.fixed],
                    colors=[TEAL,TEAL,INDIGO],scale=1e5),220)
    heading('How refund accounting affects margin','Sensitivity only. The official ledger keeps linked refunds separate.')
    grid(refunds(row),'refund_cases')


def pick(label,choices,key):
    if st.session_state.get(key) not in choices:
        st.session_state.pop(key,None)
    return st.selectbox(label,choices,key=key)


def city_strategy(scope):
    matrix=night_matrix(scope)
    heading('Where should night operations change?', 'Night orders within your selection · Proposed actions for review')
    if matrix.empty:
        st.info('No matching night activity. Include night hours and a night-enabled store to compare cities.')
        return
    def losses(field):
        values=matrix[field].dropna()
        return set(matrix.loc[matrix[field].eq(values.min()),'city']) if len(values) and values.min()<0 else set()
    largest,worst=losses('cm'),losses('cm_order')
    if len(matrix)>1 and largest and worst:
        note('Loss comparison',
             f"Greatest total night loss · <b>{escape(', '.join(sorted(largest)))}</b> "
             f"({money(matrix.cm.min())}). Greatest loss per order · <b>{escape(', '.join(sorted(worst)))}</b> "
             f"({money(matrix.cm_order.min())}).",'amber')
    def action(r):
        if not scope.whole_nights:
            return 'Review the complete night before changing schedules.'
        if not r.orders:
            return 'Check staffing and local demand on idle nights.'
        if r.cm>=0:
            return 'Maintain service and monitor delivery times.'
        if pd.isna(r.growth):
            return 'Improve unit economics before adding volume.'
        if r.growth>=100:
            return ('Review staffing on the largest loss-making shifts.' if r.city in largest
                    else 'Test pooled coverage on low-volume shifts.')
        if r.growth==matrix.growth.min():
            return 'Test filling spare capacity at the current fee.'
        return 'Pilot order batching and track on-time delivery.'
    matrix['proposed_action']=[action(r) for r in matrix.itertuples()]
    labels=['City','Night orders','CM / order','Total CM','Demand gap','Proposed action']
    lines=[]
    for r in matrix.itertuples():
        values=[escape(r.city),num(r.orders),money(r.cm_order),money(r.cm),pct(r.growth),escape(r.proposed_action)]
        styles=['', '',tone(r.cm_order),tone(r.cm),'','']
        cells=''.join(f'<td data-label="{label}" class="{style}">{v}</td>'
                      for label,style,v in zip(labels,styles,values))
        lines.append('<tr>'+cells+'</tr>')
    header=''.join(f'<th scope="col">{name}</th>' for name in labels)
    st.html(f'<table class="strategy"><thead><tr>{header}</tr></thead><tbody>{"".join(lines)}</tbody></table>')
    desc=('Demand gap is the additional volume needed for break-even at current unit contribution. '
          'If demand would have to double, review coverage before relying on growth.'
          if scope.whole_nights else 'Hour or arm filters hide the full schedule. Demand gaps are unavailable.')
    st.caption(desc+' Verify which costs are avoidable before changing hours. Closing a shift may leave contracted costs in place.')
    download(matrix,'city_night_strategy','Download night decision matrix')


def explorer(scope,row):
    city_strategy(scope)
    city=metrics(scope,('city',)).sort_values('cm_order',ascending=False)
    stores=metrics(scope,('city','store_id'),False).sort_values('cm_order',ascending=False)
    heading('City ranking','Ranked by contribution per delivery in the selected scope. Values in rupees.')
    grid(city[['city','orders','net_gmv','aov','cm','cm_order','on_time_pct','repeat_pct']],'cities')
    trading=stores[stores.orders>0]
    if len(trading):
        top,low=trading.iloc[0],trading.iloc[-1]
        cards([('Highest CM / order',top.store_id,top.city+' · '+money(top.cm_order)),
               ('Lowest CM / order',low.store_id,low.city+' · '+money(low.cm_order))])
    # Loss is measured at store grain so profitable stores cannot erase another store's loss.
    night_detail=scope.period=='All' and any(h<4 for h in scope.hours)
    losses=metrics(scope._replace(period='Night'),('city','store_id'),False) if night_detail else stores
    lost=losses.assign(loss=(-losses.cm).clip(lower=0)).groupby('city').loss.sum().sort_values(ascending=False)
    if lost.sum():
        box('loss','Where night losses accumulate' if night_detail else 'Where store losses accumulate',
            ('Night orders only · ' if night_detail else '')+'Share of gross losses among negative-CM stores · %',
            ch.bars(lost.index,100*lost/lost.sum(),pct,colors=RED),185)
    elif losses.orders.sum():
        note('Loss contribution','No store has a negative night contribution.' if night_detail
             else 'No store has a negative total contribution in this selection.')
    with st.expander('Loss contribution by city'):
        grid(lost.rename('loss_inr').reset_index().assign(share_pct=100*lost.values/(lost.sum() or np.nan)),
             'loss_shares')
    matrix=metrics(scope,('store_id','wk'),False)
    if len(matrix):
        matrix=matrix.set_index(['store_id','wk']).reindex(
            pd.MultiIndex.from_product([sorted(stores.store_id),scope.wk or WEEKS],names=['store_id','wk'])).reset_index()
    box('heatstores','Which stores consistently earn a margin?',
        'Contribution per order · ₹. Red indicates losses, teal indicates gains. Blank cells have no orders.',
        ch.heat(matrix,'store_id','wk','cm_order'),max(235,22*len(stores)+50))
    st.subheader('Night operations')
    if scope.whole_nights:
        shifts=calendar(scope)
        if len(shifts):
            cards([('Profitable nights',num((shifts.cm>0).sum()),'Positive CM'),
                   ('Loss-making nights',num((shifts.cm<0).sum()),'Negative CM'),
                   ('Break-even nights',num((shifts.cm==0).sum()),'Zero CM'),
                   ('Empty nights',num((shifts.orders==0).sum()),'No deliveries')])
            grouped=shifts.groupby(['city','store_id'],as_index=False).agg(
                orders=('orders','sum'),nights=('dt','size'),cm=('cm','sum'))
            grouped['density']=grouped.orders/grouped.nights
            grouped['cm_order']=grouped.cm/grouped.orders.replace(0,np.nan)
            box('density','Does night demand cover the store bill?',
                'Horizontal axis · orders per scheduled night. Vertical axis · contribution per night order in ₹.',
                ch.scatter(grouped.dropna()),300)
            download(shifts,'night_schedule','Download scheduled store-nights')
        else:
            st.info('No scheduled store-nights in this selection.')
    else:
        st.info('Store-night results require the full night window and both assignment groups.')
    st.subheader('Inspect a trading day')
    if row.orders:
        left,mid,right=st.columns(3)
        with left:
            focus=pick('Drill-down city',sorted(trading.city.unique()),'drill_city')
        with mid:
            store=pick('Store identifier',sorted(trading.loc[trading.city==focus,'store_id']),'drill_store')
        detail=metrics(scope._replace(city=(focus,),store_id=(store,)),('dt','hr'),False)
        detail['dt']=detail.dt.dt.strftime('%Y-%m-%d')
        with right:
            date=pick('Trading date',sorted(detail.dt.unique()),'drill_date')
        selected=detail[(detail.dt==date)&detail.hr.notna()].copy()
        selected['hr']=selected.hr.astype(int)
        box('drill',f'{focus} · {store}',date+' · delivered orders by observed IST hour',
            ch.hourly(selected,'orders'),220)
        grid(selected[['dt','hr','orders','gmv','net_gmv','aov','cm','cm_order','on_time_pct']],'store_day')
    with st.expander('Store totals and weekly performance'):
        grid(stores,'stores')
        download(matrix,'store_week','Download store-week totals')


def experiment(scope,row):
    res=report('experiment_results').set_index('metric')
    time=report('weekly_experiment_effects')
    money_table=report('experiment_economics').set_index('metric')
    balance=report('randomization_checks')
    freq=res.loc['night_frequency']
    vc=res.loc['night_vc']
    note('Experiment verdict',
         f"Waiving the fee increased night orders by <b>{pct(freq.lift_pct)}</b>, but night variable contribution "
         f"fell by <b>{money(abs(vc.difference))}</b> per assigned customer. The order lift faded. "
         "End the blanket waiver and retain a paid comparison.",'navy')
    cards([('Control',num(freq.n_control),'Assigned customers'),
           ('Free delivery',num(freq.n_treatment),'Assigned customers'),
           ('Order lift',pct(freq.lift_pct),'Night orders / user'),
           ('Night VC effect',money(vc.difference),'Per assigned user',tone(vc.difference))])
    st.markdown(f"**What the experiment measures** · On launch day customers were assigned either the standard "
                f"{money(money_table.at['control_tariff','estimate'])} night fee or free delivery. Both arms had night service, "
                "so this experiment estimates the fee waiver effect. It cannot establish the causal effect of launching nights.")
    st.caption('Retrospective eight-week analysis · Free delivery minus control. The primary comparison includes '
               'customers who placed no orders.')
    heading('What changed for assigned customers?',
            'Arm rates are percentages. Absolute rate effects are percentage points. Confidence intervals are pointwise.')
    display=[]
    for metric,label,fmt in [('conversion','Night conversion',pct),('night_frequency','Orders / user',lambda x:num(x,4)),
        ('repeat','Repeat · all assigned',pct),('aov','Night AOV',money),('night_vc','Night VC / user',money),
        ('total_vc','All-hours VC / user',money),('allocated_cm','Allocated night CM / user',money)]:
        r=res.loc[metric]
        display.append({'Outcome':label,'Control':fmt(r.control),'Free':fmt(r.treatment),
            'Effect':num(r.difference,4)+(' pp' if r.unit=='pp' else ''),'Lift':pct(r.lift_pct),
            '95% CI':f'[{r.ci_low:.4f}, {r.ci_high:.4f}]','Holm p':f'{r.p_holm:.3e}',
            'Significant': 'Yes' if r.reject_holm else 'No'})
    grid(pd.DataFrame(display))
    download(res.reset_index(),'itt','Download all outcomes and confidence intervals')
    st.caption('Two-sided tests at 5% with Holm adjustment within outcome families. The primary outcomes are orders '
               'and night variable contribution per assigned user. The allocated CM comparison is accounting only. '
               'Shared store costs stay fixed when measuring incremental value.')
    st.subheader('Who counts in the repeat rate?')
    heading('Same repeat buyers, different denominators',
            'Both measures count customers with two or more delivered night orders. The first includes everyone assigned.')
    for col,key,title in zip(st.columns(2),('repeat','conditional_repeat'),
                             ('All assigned users · ITT','Night buyers only · Descriptive')):
        r=res.loc[key]
        with col,st.container(border=True,key='box_'+key):
            heading(title)
            for arm,label in [('control','Control'),('treatment','Free delivery')]:
                st.markdown(f"**{label}** · {num(r[arm+'_numerator'])} / {num(r[arm+'_denominator'])} "
                            f"= **{pct(r[arm])}**")
            st.caption(f"Difference {r.difference:+.2f} pp · 95% CI [{r.ci_low:.2f}, {r.ci_high:.2f}] pp "
                       f"· Holm p = {r.p_holm:.3e}")
    st.caption('ITT means intention to treat. Conditioning on a purchase selects customers after assignment. '
               'The waiver can change who buys, so the buyer-only difference is descriptive.')
    weekly=time[(time.window=='week')&(time.metric=='night_frequency')]
    pairs=time[(time.window=='pair')&(time.metric=='night_frequency')]
    trend=time.loc[time.window=='late_minus_early'].iloc[0]
    a,b=st.columns(2)
    with a:
        box('effects','Does the early lift last?','Night order lift vs control · shaded 95% interval',ch.experiment_band(weekly))
    with b:
        box('pairs','Extra orders per assigned user','Weekly average in each two-week period · 95% intervals',
            ch.effect_bars([f'W{r.start_week}–{r.end_week}' for r in pairs.itertuples()],pairs))
    note('Late versus early',
         f'Weekly lift moved from {pct(pairs.iloc[0].lift_pct)} to {pct(pairs.iloc[-1].lift_pct)}. '
         f'The within-customer comparison estimates a change of {trend.difference:+.4f} orders per week '
         f'(95% CI {trend.ci_low:.4f} to {trend.ci_high:.4f}, p = {trend.p_value:.3e}). '
         'There is no observation period after the offer ends. Lasting habit formation remains unknown.','amber')
    e=money_table.loc[['incremental_night_gmv','incremental_fee_revenue','incremental_night_vc',
                        'incremental_day_vc','incremental_total_vc']]
    box('inc','How much incremental value did the waiver create?',
        'Estimated impact for treated users · ₹ lakh. Fees are included in contribution.',
        ch.bars(['Night GMV','Night fees','Night VC','Day VC','Total VC'],e.estimate,scale=1e5),225)
    groups=report('city_experiment_effects')
    mapping={'Orders per user':'night_frequency','Conversion (pp)':'conversion','AOV (₹)':'aov','Night VC per user (₹)':'night_vc'}
    key=st.selectbox('Explore city treatment effects',list(mapping))
    city=groups[groups.metric==mapping[key]]
    box('cities','Do cities respond differently?',key+' · exploratory contrasts with 95% intervals',
         ch.effect_bars(city.city,city),225)
    st.caption(f"Joint interaction Holm p = {city.iloc[0].interaction_p_holm:.3e}. "
               "This joint test evaluates differences across cities. Individual significance labels cannot establish heterogeneity.")
    grid(city[['city','n_control','n_treatment','control','treatment','difference','ci_low','ci_high','p_holm']])
    with st.expander('CUPED and robustness checks'):
        robust=report('experiment_robustness')
        st.write('Regression adjustment uses pre-launch orders and GMV, with customer-level HC2 standard errors. '
                 'The primary analysis retains the unadjusted estimates.')
        grid(robust.loc[robust.method=='CUPED',['metric','unadjusted','difference','se','ci_low','ci_high','variance_reduction_pct']])
        download(robust,'robustness')
    with st.expander('Randomization and billing diagnostics'):
        st.write('Sample ratio tests 50:50 assignment. Absolute standardized differences above 0.1 merit review. '
                 'Recorded fees check billing compliance on delivered orders. Actual offer exposure is unknown.')
        grid(balance,'randomization')
    with st.expander('Weekly, city and incremental results'):
        grid(money_table.reset_index(),'incremental_impact')
        download(time,'weekly_itt','Download time contrasts')
        download(groups,'city_itt','Download city contrasts')


def quality(scope,row):
    flow=report('cleaning_waterfall')
    questions=report('answer_table')
    checks=report('audit').set_index('check_id')
    fixed=report('fixed_cost_reconciliation').iloc[0]
    cnt=checks['count']
    raw=flow.input_count.iloc[0]
    delivered=flow.loc[flow.action=='checkpoint','remaining_count'].iloc[-1]
    note('Audit population','All 16 weeks of source records feed the cleaning waterfall. '
         'The economics pages use the eight post-launch weeks.')
    cards([('Raw events',num(raw),'Before any exclusion'),('Delivered orders',num(delivered),'All 16 weeks'),
           ('Duplicate copies',num(cnt['extra']),'Surplus rows'),('UTC timestamps',num(cnt['time.UTC.legacy_pos']),'Before cleaning')])
    effects=flow[flow.action.isin(['exclude','separate']) & flow.affected_count.gt(0)]
    labels={'Duplicate rows removed':'Duplicates','Test records removed':'Tests',
            'Cancelled records excluded':'Cancelled','Refund records separated':'Refunds'}
    box('clean','How the delivered order base was built','Refund postings remain linked to their original deliveries.',
        ch.waterfall(['Raw']+[labels.get(x,x) for x in effects.step]+['Delivered'],
                     [raw]+[-x for x in effects.affected_count]+[delivered],num))
    with st.expander('Cleaning steps and reconciliation'):
        grid(flow,'cleaning')
    heading('Quality checks that change interpretation',
            'Timestamp changes count original raw rows. Test flags are counted before removing surplus copies.')
    groups={'Duplicate analysis':['repeated','extra','exact','variant','dup.conflict'],
            'IST conversion':['time.UTC.legacy_pos','time.all.band','time.all.launch','time.deliv.band'],
            'City standardization':['alias.total','alias.unknown']+[x for x in checks.index if x.startswith('alias.') and x[6:].isdigit()],
            'Test orders':['tests','test.DELIVERED','test.CANCELLED','test.REFUNDED'],
            'Refund validation':['refund.orphan','refund.exceeds','refund.multiple','refund.spill'],
            'Experiment integrity':['exp.duplicates','exp.inconsistent','exp.missing','exp.date','exp.control_free','exp.leak']}
    for title,keys in groups.items():
        with st.expander(title):
            grid(checks.loc[keys,['measure','count','unit','denominator','classification']])
    heading('Scheduled store costs','All enabled store-nights enter the ledger, including those with no orders.')
    cards([('Scheduled',money(fixed.scheduled,True),num(fixed.store_nights)+' shifts','',money(fixed.scheduled)),
           ('Allocated',money(fixed.allocated,True),'Occupied shifts','',money(fixed.allocated)),
           ('Unallocated',money(fixed.unallocated),num(fixed.idle_nights)+' idle shifts'),
           ('Difference',money(fixed.difference),'Reconciliation')])
    with st.expander('Data dictionary'):
        st.markdown((DATA/'data_dictionary.md').read_text(encoding='utf8'))
    with st.expander('Methodology and assumptions'):
        st.markdown((DATA.parent.parent/'reports/dashboard_methodology.md').read_text(encoding='utf8'))
    with st.expander('Official answer validation'):
        st.markdown((DATA/'answer_validation.md').read_text(encoding='utf8').split('## Boundary checks')[0])
    st.subheader('The 12 official questions')
    for rec in questions.itertuples():
        with st.expander(f'Q{rec.question_number} · {rec.original_question}'):
            st.write(rec.presentation_answer)
            st.caption(rec.methodology+' '+rec.assumptions)
            st.code(rec.sql_query,language='sql',wrap_lines=True)
    download(questions,'official_questions','Download answers and SQL')


RENDER=dict(zip(PAGES,[overview,comparison,profit,explorer,experiment,quality,growth,ask_owl],strict=True))
