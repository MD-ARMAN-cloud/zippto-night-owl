"""Static dispatch to aggregate read operations. No text-to-SQL or dynamic code."""
from types import MappingProxyType
import json

import numpy as np
import pandas as pd

from dashboard.config import PERIOD, RELEASE_PERIOD, FORECAST_PERIOD
from dashboard.data_access import calendar, report
from dashboard.metrics import metrics, total, simulate, night_gap, timeline, RATE
from .evidence import result
from .decisions import decision
from .guardrails import require

LEDGER='Phase 3 · fact_order_economics + fact_store_night_economics · sales, cells and calendar projections'
SCHEDULE='Whole nights include idle shifts. Hour or assignment slices keep allocated shares only. Refunds reduce net GMV separately.'
MEASURES={
 'costs':('Rider, packaging and store costs','Sum rider and packaging expenses plus the fixed cost in scope.','money'),
 'sales':('Net GMV','Subtract linked refunds from original GMV.','money'),
 'orders':('Delivered orders','Count cleaned delivered placements.','0'),
 'gmv':('Original GMV','Sum gross basket values before refunds or discounts.','money'),
 'net_gmv':('Net GMV','Sum original GMV less linked refund postings.','money'),
 'aov':('Average order value','Original GMV divided by delivered orders.','money'),
 'on_time_pct':('On-time rate','Deliveries within promised minutes, including equality, divided by deliveries.','2'),
 'refund_pct':('Refund rate','Refunded rupees divided by original GMV, expressed as a percentage.','2'),
 'repeat_pct':('Buyer repeat rate','Customers with at least two selected deliveries divided by customers with at least one.','2'),
 'customers':('Distinct buyers','Count unique buyers with a selected delivery, weighting anonymous purchase patterns.','0'),
 'discounts':('Discounts','Sum recorded discounts on delivered placements.','money'),
 'fees':('Delivery fee income','Sum collected fees on deliveries.','money'),
 'riders':('Rider costs','Sum rider cost at the placement hour in IST.','money'),
 'packaging':('Packaging costs','Sum packaging charges per delivery.','money'),
 'fixed':('Scheduled store costs','Sum allocated night cost plus eligible unallocated idle charges.','money'),
 'vc':('Variable contribution','Goods margin on discounted GMV plus fees less rider and packaging costs.','money'),
 'refunds':('Refund amount','Sum refunds linked to selected original deliveries.','money'),
 'cm':('Contribution margin','Variable contribution less scheduled fixed store charges.','money'),
 'cm_order':('Contribution margin per order','Sum contribution after scheduled costs divided by deliveries.','money'),
 'share':('Night order share','Night deliveries divided by deliveries across all hours in this scope.','2')}
for key in ['vc','riders','packaging','fees','fixed']:
    MEASURES[key+'_order']=(MEASURES[key][0]+' per order',MEASURES[key][1]+' Divide by deliveries.','money')


def official(p):
    d=report('answer_table')
    r=d[d.question_number==int(p.metric)].iloc[0]
    frame=pd.DataFrame(json.loads(r.sql_results))
    frame['published_answer']=r.presentation_answer
    return result(p,frame,'{published_answer}',f'Phase 4 · answer_table.csv · Q{p.metric} · '+r.source_tables,
                  r.methodology,r.assumptions,period=RELEASE_PERIOD if p.metric in ('1','10','11') else PERIOD,
                  sql=r.sql_query,kind='Randomized comparison' if p.metric=='12' else 'Official answer')


def observed(p):
    sc,group,key=p.scope,p.group,p.metric
    require(key in MEASURES and group in ('','city','wk','hr','period','store_id','arm','window'))
    label,method,style=MEASURES[key]
    dims=(group,) if group else ()
    buyers=key in ('repeat_pct','customers')
    if group=='window':
        require(key!='share','Window comparisons of night share are unavailable.')
        chunks=[]
        for window in p.windows:
            span=f'W{window[0]}–W{window[-1]}' if len(window)>1 else f'W{window[0]}'
            chunks.append(metrics(sc._replace(wk=window),(),buyers).assign(window=span))
        d=pd.concat(chunks,ignore_index=True)
    elif group in ('wk','hr') and not buyers:
        d=timeline(sc,dims)
    else:
        d=metrics(sc,dims,buyers)
    require(len(d)>0 and (d.orders.sum()>0 or key=='orders' or (key in ('cm','fixed') and d.fixed.sum()>0)),
            'No delivered orders match those filters. Try another hour or remove a filter.')
    if key=='share':
        require(group!='period','Use night share of all orders.')
        n=metrics(sc._replace(period='Night'),dims,False)
        if group:
            d=d.merge(n[[group,'orders']].rename(columns={'orders':'night_orders'}),on=group,how='left',validate='1:1')
            d['night_orders']=d.night_orders.fillna(0)
        else:d['night_orders']=n.orders.iloc[0]
        d['share']=100*d.night_orders/d.orders.replace(0,np.nan)
    if key.endswith('_order') and key!='cm_order':
        d[key]=d[key[:-6]]/d.orders.replace(0,np.nan)
    if key=='costs':d[key]=d.riders+d.packaging+d.fixed
    if key=='sales':d[key]=d.net_gmv
    # Do not release a financial breakdown that amounts to a single placement.
    sparse=(d.orders.between(1,4)) if key!='orders' else pd.Series(False,index=d.index)
    if buyers:sparse |= d.customers.between(1,4)
    require(not sparse.any(),'This selection includes a very small group. Widen the filters for financial or customer measures.')
    require(d[key].notna().any(),'A rate cannot be calculated without a denominator.')
    if group=='hr':d['hr']=d.hr.map(lambda h:f'{int(h):02}:00')
    if group=='wk':d['wk']=d.wk.map(lambda w:f'W{int(w)}')
    d=d.sort_values(key,ascending=p.ascending,kind='stable').reset_index(drop=True)
    token='{'+key+':'+style+'}'+('%' if style=='2' else '')
    method+=' Groups are ranked on unrounded values.' if group else ''
    note=SCHEDULE
    chart=()
    if group:
        template=('Lowest ' if p.ascending else 'Highest ')+label.lower()+' · {'+group+'} '+token+'.'
        if len(d)==2 and d[key].notna().all():
            template=label+' · {'+group+'} '+token+' and {1.'+group+'} '+token.replace('{','{1.')+'.'
        chart=(group,key,label)
    else:
        template=label+' · '+token+'.'
    if p.intent=='priority':
        template='Review {city} first for total night loss. Contribution is {cm:money} across {orders:0} orders.'
        note='Ranked by total contribution. Per-order losses can rank differently. Verify avoidable staffing costs before changing schedules.'
    elif key=='costs' and not group:
        template='Rider costs {riders:money}, packaging {packaging:money} and store costs {fixed:money} total {costs:money}.'
    elif key=='sales' and not group:
        template='Original GMV {gmv:money} less refunds of {refunds:money} leaves net GMV of {net_gmv:money}.'
    elif key in ('cm','cm_order') and not group:
        template+=' Variable contribution was {vc:money} against {fixed:money} in store costs.'
        if d.vc.iloc[0]>0 and d.cm.iloc[0]<0:note='Sales cover variable costs but fall short of scheduled costs. '+note
        elif d.cm.iloc[0]>0:note='The selected scope is contribution-positive. '+note
        chart=('bridge',)
    elif key in ('orders','gmv','aov','net_gmv','share'):
        note='Delivered demand excludes cancellations and test placements. Volume and basket size alone do not establish profitability.'
    elif key=='repeat_pct':note='The denominator is buyers within each selection. Experiment repeat among all assignments uses a different population.'
    elif key=='refund_pct':note='This measures value returned. The share of orders refunded is a different measure.'
    elif key=='on_time_pct':note='The denominator includes every delivery in scope. A delivery exactly at the promise qualifies.'
    if group=='hr' or sc.hr or sc.arm:note+=' Partial allocations omit unassigned idle costs.'
    if key=='orders':
        if d.orders.sum()==0:
            note='No delivered orders were observed. This alone does not establish an operational shutdown or absence of demand.'
        d=d[[*dims,'orders']]
    else:
        if key!='share':d=d.drop(columns='share')
        cols=list(dict.fromkeys([*dims,key,'orders',*d.columns]))
        d=d[cols]
    return result(p,d,template,LEDGER+(' · anonymous patterns' if buyers else ''),method,note,chart)


def scenario(p):
    row=total(p.scope)
    require(row.orders>=5,'Use a scope with at least five deliveries for simulations.')
    if p.intent=='break_even':
        require(p.scope.whole_nights and p.scope.period=='Night')
        slots=len(calendar(p.scope))
        require(slots and row.vc>0,'Positive variable contribution and a known shift count are needed.')
        gap=night_gap(row,slots)
        d=pd.DataFrame([dict(**gap,orders=row.orders,store_nights=slots,fixed=row.fixed,vc=row.vc,
                    additional_orders=int(np.ceil(gap['extra']*slots)))])
        return result(p,d,'Break-even needs {additional_orders:0} more deliveries, or {extra:2} per store-night '
                      '({growth:2}% growth). Current density is {actual:2} versus {required:2} required.',
                      LEDGER,'Divide scheduled cost by variable contribution per delivery. Round the additional total up once.',
                      'Assumes unchanged mix, fees, unit costs and capacity. Every scheduled shift is charged.',
                      ('pair','actual','required','Deliveries per store-night'),'Mechanical threshold')
    require(p.changes and all(k in ('rider','fixed','fee','demand','aov') and abs(v)<=100 for k,v in p.changes))
    changes=dict(p.changes)
    out=simulate(row,**changes)
    d=pd.DataFrame([dict(**out,orders=row.orders,original_fixed=row.fixed,vc=row.vc,gmv=row.gmv,
                         riders=row.riders,goods_rate=RATE,**{'change_'+k:v for k,v in p.changes})])
    return result(p,d,'Contribution moves from {baseline:money} to {simulated:money}, a change of {change:money}. '
                  'Modeled deliveries total {modeled_orders:2}.',LEDGER+' · dashboard.metrics.simulate',
                  'Apply the goods margin rate to the AOV change. Add rider savings and the per-order fee change. '
                  'Scale variable contribution with demand, then subtract revised fixed costs. Positive rider and fixed input fields denote savings.',
                  ('This clears break-even. ' if out['break_even'] else 'The result remains below break-even. ')+
                  'Mechanical sensitivity at constant mix. No price response or capacity change is inferred. '+SCHEDULE,
                  ('pair','baseline','simulated','Contribution · ₹'),'Mechanical simulation')


def experiment(p):
    if p.intent=='habit':
        d=report('weekly_experiment_effects')
        d=d[(d.metric=='night_frequency')&(d.window=='pair')&d.start_week.isin([1,7])].sort_values('start_week').copy()
        d['window_label']=d.start_week.map(lambda x:f'W{x}–{x+1}')
        return result(p,d,'Lasting habits are unproven. Order lift fell from {lift_pct:2}% to {1.lift_pct:2}%. '
                      'The late 95% interval spans {1.lift_low_pct:2}% to {1.lift_high_pct:2}%.',
                      'Phase 5 · weekly_experiment_effects.csv','Compare weeks 1–2 and 7–8 using night orders per assigned user and relative lift.',
                      'Both groups could buy at night. There is no observation after withdrawal. Compare early and late estimates cautiously.',
                      ('window_label','lift_pct','Relative lift · %'),'Randomized comparison')
    file='city_experiment_effects' if p.scope.city else 'weekly_experiment_effects' if p.scope.wk else 'experiment_results'
    d=report(file)
    if p.scope.city:d=d[d.city==p.scope.city[0]]
    if p.scope.wk:d=d[(d.window=='week')&(d.start_week==p.scope.wk[0])]
    d=d[d.metric==p.metric]
    require(len(d)==1,'The experiment did not publish that contrast for this scope.')
    r=d.iloc[0]
    template=(p.metric.replace('_',' ').capitalize()+' · control {control:5}, free {treatment:5}. '
              'Difference {difference:5} {unit} (95% CI {ci_low:5} to {ci_high:5}). Holm p = {p_holm:p}.')
    if p.metric=='night_frequency': template+=' Relative lift {lift_pct:2}% (95% CI {lift_low_pct:2}% to {lift_high_pct:2}%).'
    note='The adjusted test detects a difference. ' if r.reject_holm else 'The adjusted result is inconclusive. '
    note+=r.interpretation+' Randomization tests a fee waiver. Both arms had night access.'
    conditional=p.metric.startswith('conditional') or p.metric in ('allocated_cm','cm_per_order','aov','on_time','refund_rate')
    if conditional: note+=' Buyer selection or cost allocation can change. Interpret this descriptively.'
    return result(p,d,template,'Phase 5 · '+file+'.csv',
                  str(r.test)+'. Free minus control. Relative lift divides the difference by control. Intervals are pointwise. Holm controls within the test family.',
                  note,('pair','control','treatment',r.unit),'Descriptive arm comparison' if conditional else 'Randomized fee effect')


def cohort(p):
    d=report('customer_cohorts')
    d=d[(d.metric==p.metric)&(d.window==p.group)].copy()
    template='Day '+p.metric.replace('day_','').replace('_',' ')+' · night buyers {night:4} vs others {comparison:4} {unit}. '
    source='Phase 7 · customer_cohorts.csv'
    if p.metric=='day_orders' and p.group!='pre':
        models=report('customer_adjusted')
        r=models[(models.metric=='day_orders')&(models.study==('Temporal' if p.group=='late' else 'Full'))].iloc[0]
        for key in ['estimate','ci_low','ci_high','p_holm']:d['adjusted_'+key]=r[key]
        template+='Adjusted gap {adjusted_estimate:4} (95% CI {adjusted_ci_low:4} to {adjusted_ci_high:4}, Holm p = {adjusted_p_holm:p}).'
        source+=' + customer_adjusted.csv'
    else:template+='Gap {difference:4} (95% CI {ci_low:4} to {ci_high:4}).'
    return result(p,d,template,source,
                  'Include all assignments. Repeat conditions on day buyers. Adjusted daytime orders use HC3, baseline activity, tenure, city and experiment group.',
                  ('Adoption is fixed in weeks 1–4. ' if p.group=='late' else '')+
                  'Customers self-select into night buying. This cannot establish incremental daytime sales or rule out displacement.',
                  ('pair','comparison','night','Day '+p.metric.replace('day_','')),'Association',
                  {'late':'26 Oct – 22 Nov 2026','pre':'03 Aug – 27 Sep 2026','post':PERIOD}[p.group])


def forecast(p):
    city=next(iter(p.scope.city),'Network')
    if p.intent=='accuracy':
        f=report('forecast_model_comparison')
        d=f[(f.city==city)&(f.stage=='holdout')].sort_values('selected',ascending=False).copy()
        c=report('forecast_coverage')
        c=c[(c.city==city)&(c.horizon==28)&(c.grain=='daily')]
        for k in ['cover80','cover95']:d[k]=c[k].sum()
        return result(p,d,'{model} had {wape:2}% WAPE versus {naive_wape:2}% for seasonal naïve. Daily MAE {mae:2}, '
                      'RMSE {rmse:2}, bias {bias:2}. The 80% and 95% bands covered {cover80:0} and {cover95:0} of 28 days.',
                      'Phase 7 · forecast_model_comparison.csv + forecast_coverage.csv',
                      'Selection used only the first four weeks. WAPE divides total absolute error by actual volume. Bias is forecast minus actual.',
                      'Only one independent four-week holdout is available. Coverage is uncertain. Recheck against simple baselines weekly.',
                      ('model','wape','Holdout WAPE · %'),'Historical backtest','26 Oct – 22 Nov 2026')
    f=report('forecast_scenarios')
    f=f[f.city==city]
    d=f[(f.grain=='total')&(f.policy==p.policy)].copy()
    base=f[(f.grain=='total')&(f.policy=='Existing mix')].iloc[0]
    d['baseline_cm']=base.total_cm
    d['cm_change']=d.total_cm-base.total_cm
    template=('{policy} · {orders:2} night deliveries (95% range {lo95:0}–{hi95:0}). '
              'Contribution {total_cm:money}, or {cm_per_order:money} per order. '
              'Variable contribution {variable_contribution:money} less {fixed_cost:money} scheduled costs. ')
    if p.metric=='fee_revenue':template+='Fee income {fee_revenue:money}. '
    if p.policy!='Existing mix':template+='Existing mix {baseline_cm:money}. Change {cm_change:money}. '
    template+=('The point estimate clears break-even.' if d.break_even.iloc[0] else
               'Break-even needs {gap_per_store_night:2} more orders per store-night ({growth_to_break_even_pct:2}% growth).')
    chart=('week','orders','Expected deliveries by week')
    if p.group=='policy':
        d=f[f.grain=='total'].set_index('policy').loc[['Existing mix','All paid','All free']].reset_index()
        d['baseline_cm']=base.total_cm
        d['cm_change']=d.total_cm-base.total_cm
        template='Contribution under the existing mix is {total_cm:money}, all paid {1.total_cm:money} and all free {2.total_cm:money}.'
        chart=('policy','total_cm','Contribution · ₹')
    else:
        d=pd.concat([d,f[(f.grain=='weekly')&(f.policy==p.policy)],f[(f.grain=='daily')&(f.policy==p.policy)]])
        template+=' Daily and weekly values are in the evidence table.'
    return result(p,d,template,'Phase 7 · forecast_scenarios.csv · Phase 5 late lift and Phase 3 ledger',
                  'Sum city projections. Remove the existing fee mix once, then apply the target share with the weeks 7–8 response. '
                  'Preserve all scheduled shifts, even empty ones. Intervals use joint simulated paths.',
                  'Assumes unchanged basket mix, store availability and costs. Late lift is uncertain. Ranges exclude policy and cost uncertainty.',
                  chart,'Conditional policy scenario' if p.policy!='Existing mix' or p.group else 'Forecast · existing mix',FORECAST_PERIOD)


def audit(p):
    if p.metric=='idle':
        return result(p,report('fixed_cost_reconciliation'),
                      '{idle_nights:0} of {store_nights:0} scheduled store-nights had no orders. Idle cost was {unallocated:money}.',
                      'Phase 3 · fixed_cost_reconciliation.csv','Count scheduled store-nights with zero deliveries.',
                      'Schedule costs remain payable even with no sales.')
    mapping={'test':4,'cancelled':6,'refund':7,'pre':9,'raw':0,'clean':8}
    if p.metric in mapping:
        d=report('cleaning_waterfall').iloc[:11].copy()
        d=d.iloc[[mapping[p.metric]]+[i for i in range(len(d)) if i!=mapping[p.metric]]]
        col='affected_count' if p.metric in ('test','cancelled','refund') else 'remaining_count'
        template='{step} · {'+col+':0}. {justification}'
        file='cleaning_waterfall'
    else:
        file='audit'
        d=report(file)
        d=d[d.check_id==p.metric]
        template='{measure} · {count:0} {unit}.'
    return result(p,d,template,'Phase 1–2 · '+file+'.csv',
                  'Normalize city aliases and convert each timestamp to IST. Resolve duplicate IDs before excluding tests. Link refund postings to the original sale.',
                  'Raw rows include duplicates, tests and adjustments. Only delivered placements enter sales.',kind='Data quality',period=RELEASE_PERIOD)


REGISTRY=MappingProxyType({'decision':decision,'official':official,'audit':audit,'observed':observed,'priority':observed,
    'simulate':scenario,'break_even':scenario,'experiment':experiment,'habit':experiment,
    'cohort':cohort,'forecast':forecast,'accuracy':forecast})
