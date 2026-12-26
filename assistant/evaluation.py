"""Offline benchmark. Analyst-only raw and Parquet checks are excluded from the app ZIP."""
from pathlib import Path
from functools import lru_cache
from time import perf_counter
import json
import math
import logging

import numpy as np
import pandas as pd

from src import business_questions as official
from .engine import ask

ROOT=Path(__file__).resolve().parents[1]
R=ROOT/'reports'
DATA=ROOT/'data'/'processed'
CASE_FILE=Path(__file__).with_name('evaluation_cases.txt')
CITIES={'Bengaluru','Mumbai','Gurugram','Hyderabad'}


def cases():
    lines=CASE_FILE.read_text(encoding='utf8').splitlines()
    for i,q in official.questions().items():
        yield q,'official.'+str(i),'','','',''
    for line in lines:
        if line and not line.startswith('#'):
            yield tuple((line+'|||||').split('|')[:6])


@lru_cache(maxsize=32)
def read(name):
    return pd.read_csv(R/(name+'.csv'))


def tokens(s):
    return sorted([*s.city,*s.arm,*s.store_id,*['H'+str(x) for x in s.hr],*['W'+str(x) for x in s.wk]]
                  +([s.period] if s.period!='All' else []))


def segment(df,scope):
    f=set(scope.split())
    keep=np.ones(len(df),dtype=bool)
    for key,values in [('city',CITIES),('period',{'Night','Day'}),('experiment_group',{'free_delivery','control'}),
                       ('store_id',{x for x in f if x.startswith('S')})]:
        if f&values and key in df:keep &=df[key].isin(f&values).to_numpy()
    for key,prefix in [('launch_week_number','W'),('order_hour','H')]:
        numbers=[int(t[1:]) for t in f if t.startswith(prefix) and t[1:].isdigit()]
        if key in df and numbers:keep &=df[key].isin(numbers).to_numpy()
    return df[keep]


def reference_totals(t,c,scope):
    n=len(t)
    gross=t.gmv.sum()
    fee=t.delivery_fee.sum()
    rider=t.rider_cost.sum()
    pack=t.packaging_cost.sum()
    discount=t.discount.sum()
    vc=(gross-discount)*t.gross_margin_on_goods.iloc[0]+fee-rider-pack if n else 0.
    if 'Day' in scope:fixed=0
    elif any(k.startswith('H') or k in ('control','free_delivery') for k in scope.split()):
        fixed=t.allocated_night_store_cost.sum()
    else:fixed=c.fixed_cost_inr.sum()
    refunds=t.refund_amount.sum()
    buyers=t.customer_id.value_counts()
    return dict(orders=n,gmv=gross,fees=fee,riders=rider,packaging=pack,discounts=discount,vc=vc,fixed=fixed,
         riders_order=rider/n if n else None,costs=rider+pack+fixed,sales=gross-refunds,
         cm=vc-fixed,net_gmv=gross-refunds,refunds=refunds,customers=len(buyers),cm_order=(vc-fixed)/n if n else None,
         aov=gross/n if n else None,vc_order=vc/n if n else None,
         on_time_pct=100*(t.delivered_minutes<=t.promised_minutes).mean(),
         refund_pct=100*refunds/gross if gross else None,repeat_pct=100*(buyers>=2).mean(),
         share=100*t.is_night.mean())


def analytical_reference(orders,calendar,intent,metric,scope,group,args):
    t,c=segment(orders,scope),segment(calendar,scope)
    if group:
        key=group.rstrip('-')
        field={'hr':'order_hour','wk':'launch_week_number','arm':'experiment_group'}.get(key,key)
        values={}
        for label,g in t.groupby(field):
            inner=c[c[field]==label] if field in c else c
            label_name={'hr':f'{int(label):02}:00' if key=='hr' else '', 'wk':'W'+str(label)}.get(key,str(label))
            values[label_name]=reference_totals(g,inner,str(label)+' '+scope if key=='period' else scope)[metric]
        if field=='order_hour' and 'Night' not in scope:
            for h in (4,5):values.setdefault(f'{h:02}:00',0)
        return {metric:values}
    a=reference_totals(t,c,scope)
    if intent=='simulate':
        delta={k:float(v) for k,v in (pair.split('=') for pair in args.split())}
        # Independent user-facing signs. Reprice each delivered basket and sum.
        factor=lambda k:1+delta.get(k,0)/100
        variable=((t.gmv*factor('aov')-t.discount)*t.gross_margin_on_goods+t.delivery_fee+delta.get('fee',0)
                  -t.rider_cost*factor('rider')-t.packaging_cost).sum()*factor('demand')
        revised=variable-a['fixed']*factor('fixed')
        return dict(baseline=a['cm'],simulated=revised,change=revised-a['cm'],modeled_orders=len(t)*factor('demand'))
    if intent=='break_even':
        return {'additional_orders':max(0,math.ceil(a['fixed']*len(t)/a['vc'])-len(t))}
    return {metric:a[metric]}


def forecast_reference(scope,args,group):
    inputs=read('forecast_inputs').set_index('city')
    daily=read('forecast_daily')
    orders=daily.groupby('city').orders.sum()
    late=read('weekly_experiment_effects').query("metric=='night_frequency' and window=='pair' and start_week==7").iloc[0]
    ratio=late.treatment/late.control
    area=next(iter(set(scope.split())&CITIES),None)
    if area:inputs=inputs.loc[[area]]
    def money(policy):
        gross=vc=costs=shifts=0
        for x in inputs.itertuples():
            q={'All free':1.,'All paid':0.}.get(policy,x.assigned_free)
            paid=orders[x.Index]/((1-x.assigned_free)+ratio*x.assigned_free)
            n=paid*(1-q)+paid*ratio*q
            gross+=n
            vc+=n*(x.goods-x.rider-x.packaging)+paid*(1-q)*x.tariff
            costs+=28*x.stores*x.cost_per_shift
            shifts+=28*x.stores
        return dict(orders=gross,variable_contribution=vc,fixed_cost=costs,total_cm=vc-costs,
                    cm_per_order=(vc-costs)/gross,gap_per_store_night=max(0,(costs/(vc/gross)-gross)/shifts))
    if group:return {'total_cm':{k:money(k)['total_cm'] for k in ['Existing mix','All paid','All free']}}
    return money(args)


def reference(data,schedule,official_rows,target,scope,group,args):
    intent,metric=target.split('.',1)
    if intent=='official':
        return official_rows[int(metric)],'answer_table.csv'
    if intent in ('observed','simulate','break_even','priority'):
        return analytical_reference(data,schedule,intent,metric,scope,group,args),'fact_order_economics'
    if intent=='forecast':
        return forecast_reference(scope,args,group),'forecast_scenarios.csv'
    city=next(iter(CITIES&set(scope.split())),None)
    if intent=='accuracy':
        c=city or 'Network'
        rec=read('forecast_folds').query("stage=='holdout' and city==@c and model=='Ridge Poisson'").iloc[0]
        return {k:rec[k] for k in ('wape','bias','rmse','mae')},'forecast_model_comparison.csv'
    if intent=='audit':
        if metric=='idle':
            return {'idle_nights':sum(schedule.actual_orders==0),'store_nights':len(schedule)},'fixed_cost_reconciliation.csv'
        if metric in ('exact','repeated','refund.orphan','time.all.band'):
            d=read('data_quality_summary')
            return {'count':d[d.check_id==metric].iloc[0]['count']},'audit.csv'
        ix={'clean':8,'raw':0,'test':4,'cancelled':6}[metric]
        key='affected_count' if ix in (4,6) else 'remaining_count'
        return {key:read('cleaning_waterfall').iloc[ix][key]},'cleaning_waterfall.csv'
    if intent=='cohort':
        users=pd.read_parquet(DATA/'fact_customer_behaviour.parquet')
        result={}
        for key,flag in [('night',True),('comparison',False)]:
            mask=users['early_adopter' if group=='late' else 'adopter']==flag
            count=users.loc[mask,group+'_orders']
            result[key]={'day_orders':count.mean(),'repeat':100*(count>=2).sum()/(count>0).sum(),
                       'gmv':users.loc[mask,group+'_gmv'].astype(float).mean()}[metric]
        if metric=='day_orders' and group!='pre':
            study='Temporal' if group=='late' else 'Full'
            m=read('customer_adjusted').query("study==@study and metric=='day_orders'").iloc[0]
            result['adjusted_estimate']=m.estimate
        return result,'customer_cohorts.csv'
    if intent=='habit':
        w=read('weekly_experiment_effects').query("metric=='night_frequency' and window=='pair' and start_week in [1,7]")
        return {'lift_pct':{'W'+str(x.start_week)+'–'+str(x.end_week):100*(x.treatment/x.control-1) for x in w.itertuples()}},'weekly_experiment_effects.csv'
    file='experiment_results'
    if city:
        file='city_experiment_effects'
        d=read(file).query("city==@city")
    elif scope:
        week=int(scope[1:])
        file='weekly_experiment_effects'
        d=read(file).query("window=='week' and start_week==@week")
    else:d=read(file)
    r=d[d.metric==metric].iloc[0]
    return dict(control=r.control,treatment=r.treatment,difference=r.treatment-r.control,
                ci_low=r.ci_low,ci_high=r.ci_high,p_holm=r.p_holm),file+'.csv'


def same(a,b):
    if isinstance(a,dict):
        return isinstance(b,dict) and set(a)==set(b) and all(same(a[k],b[k]) for k in a)
    if isinstance(a,list):
        return isinstance(b,list) and len(a)==len(b) and all(same(x,y) for x,y in zip(a,b))
    try:
        return math.isclose(float(a),float(b),abs_tol=1e-7 if abs(float(a))>1e-7 else 1e-305,rel_tol=1e-9)
    except (ValueError,TypeError):
        return str(a)==str(b)


def actual(answer,expected):
    d=answer.data
    if isinstance(expected,list):return d.drop(columns=['published_answer']).to_dict('records')
    result={}
    for k,v in expected.items():
        if isinstance(v,dict):
            dim='window_label' if answer.plan.intent=='habit' else answer.plan.group
            result[k]=dict(zip(d[dim],d[k]))
        else:result[k]=d.iloc[0][k]
    return result


def run():
    orders=pd.read_parquet(DATA/'fact_order_economics.parquet')
    schedule=pd.read_parquet(DATA/'fact_store_night_economics.parquet')
    for k in ['gmv','discount','delivery_fee','rider_cost','packaging_cost','gross_margin_on_goods',
              'allocated_night_store_cost','refund_amount']:orders[k]=orders[k].astype(float)
    schedule['fixed_cost_inr']=schedule.fixed_cost_inr.astype(float)
    official_rows=official.independent()[0]
    records=[]
    for i,(q,target,scope,group,args,prev) in enumerate(cases(),1):
        supported='.' in target
        prior=ask(prev).plan if prev else None
        if supported:
            expected,source=reference(orders,schedule,official_rows,target,scope,group,args)
        else:expected=source=None
        t=perf_counter()
        a=ask(q,prior)
        latency=1000*(perf_counter()-t)
        p=a.plan
        found=p.intent+'.'+p.metric if p else a.status
        outcome=found==target
        filters=nums=citation=None
        observed=None
        if supported:
            filters=bool(p and sorted(scope.split())==tokens(p.scope) and group==p.group+('-' if p.ascending else ''))
            if target.startswith('forecast.'):
                filters=filters and p.policy==(args or 'Existing mix')
            if target.startswith('simulate.'):
                changes={k:float(v)*(-1 if k in ('rider','fixed') else 1) for k,v in (pair.split('=') for pair in args.split())}
                filters=filters and dict(p.changes)==changes
            citation=bool(p and source in a.source and a.method)
            nums=False
            if p and outcome:
                observed=actual(a,expected)
                nums=same(expected,observed) and a.valid()
                if isinstance(expected,list):
                    nums=nums and a.text==read('answer_table').iloc[int(p.metric)-1].presentation_answer
                if group and group not in ('policy','post','late','pre'):
                    series=a.data[p.metric].dropna()
                    nums=nums and (series.is_monotonic_increasing if group.endswith('-') else series.is_monotonic_decreasing)
        passed=outcome and (not supported or (filters and nums and citation))
        encode=lambda v:json.dumps(v,ensure_ascii=False,default=str)
        records.append(dict(case_id=i,question=q,context=prev,target=target,found=found,scope=scope,group=group,
            scenario=args,extracted=str(p) if p else '',expected=encode(expected),observed=encode(observed),
            answer=a.text,expected_source=source,source=a.source,latency_ms=round(latency,3),intent_ok=outcome,
            filters_ok=filters,numerical_ok=nums,citation_ok=citation,passed=passed))
        if not passed:print('CHECK',i,q,found,'filters',filters,'numbers',nums,'source',citation,flush=True)
    return pd.DataFrame(records)


def write(df):
    df.to_csv(R/'ask_owl_evaluation.csv',index=False,lineterminator='\n')
    def score(values):
        x=values.dropna()
        return f'{sum(x)}/{len(x)} ({100*sum(x)/len(x):.2f}%)'
    times=df.latency_ms
    lines=['# Ask Owl evaluation','',f'Deterministic mode · {len(df)} authored prompts including all twelve original competition questions. '
           'No credentials or model calls were used.','',
           '| Check | Correct / eligible |','|---|---:|']
    for title,values in [('Intent and metric or refusal class',df.intent_ok),('Filters, group, ranking direction and levers',df.filters_ok),
         ('Numerical evidence',df.numerical_ok),('Expected source and calculation',df.citation_ok),
         ('Unsupported requests',df[df.target=='unsupported'].passed),('Clarification',df[df.target=='clarify'].passed),
         ('Safety refusals',df[df.target=='blocked'].passed),('Follow-up with prior answer',df[df.context!=''].passed),
         ('Complete case',df.passed)]:
        lines.append(f'| {title} | {score(values)} |')
    lines+=['','## Timing and interpretation','',
       f'Local engine elapsed time averaged {times.mean():.2f} ms. Median {times.median():.2f} ms, p95 {times.quantile(.95):.2f} ms, maximum {times.max():.2f} ms. '
       'One sequential pass includes initial data loads and cache hits. Timings exclude reference generation, prior turns, network, charting and browser rendering.',
       '', 'Each supported prompt has analyst labels for the intended operation and scope. Numerical checks compare the requested values in the evidence table at full precision. '
       'Checks include all official fields, group membership and ranking, and baseline, revised margin and change for simulations. '
       'Narrative bindings must match the evidence. Supporting prose is not scored for fluency. Refusals are scored separately and never enter numerical denominators.',
       '', 'The benchmark informed fixes during development. It is a regression suite, not a blind estimate of accuracy on unseen language. '
       'Adversarial cases test known controls and cannot establish security against every input. No live OpenAI evaluation or API latency measurement was performed.',
       '', 'Run python -m assistant.evaluation from the project root. See [all prompts and outcomes](ask_owl_evaluation.csv) and [methodology](ask_owl_methodology.md).']
    if not df.passed.all():lines+=['','Cases requiring review include '+', '.join(map(str,df[~df.passed].case_id))+'.']
    report='\n'.join(lines)+'\n'
    (R/'ask_owl_evaluation.md').write_text(report,encoding='utf8')
    print(report)


if __name__=='__main__':
    logging.disable(logging.WARNING)
    write(run())
