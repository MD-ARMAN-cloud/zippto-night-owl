"""Independent analyst-side Ask Owl challenge. No runtime module reads these labels."""
from datetime import datetime,timezone
from hashlib import sha256
from pathlib import Path
import argparse
import csv
import json
import logging
import math

import pandas as pd

ROOT=Path(__file__).resolve().parents[1]
TESTS=ROOT/'tests/challenge'
REPORTS=ROOT/'reports'
DATA=ROOT/'data/processed'
FIRST=REPORTS/'ask_owl_first_holdout.json'
SAFE={'clarify','blocked','unsupported'}
OLD=REPORTS/'ask_owl_before.json'


def digest(path):
    return sha256(path.read_bytes()).hexdigest()


def verify():
    manifest=json.loads((TESTS/'freeze.json').read_text())
    for file,h in manifest['files'].items():
        if digest(TESTS/file)!=h:raise ValueError('Frozen benchmark changed')
    if digest(OLD)!='5b9831bae9add70b332bcdf5641624da13ee83299bb15d7cffb90c632e359c74':
        raise ValueError('Changed original replies')
    if FIRST.exists() and digest(FIRST)!='41fa1e814de929c6b27a2e63aba758813cda00ca5e20532c1dccf63e5c0fb18e':
        raise ValueError('Changed first-run responses')


def read_cases(split):
    def read(what):
        with (TESTS/f'{split}_{what}.csv').open(encoding='utf8',newline='') as f:
            return list(csv.DictReader(f))
    for q,label in zip(read('questions'),read('labels'),strict=True):
        assert q['id']==label['id']
        yield dict(split=split,**{**q,**label})


def capture(item):
    from .engine import ask
    from .evidence import scope_label
    from dataclasses import asdict
    prior=ask(item['context']).plan if item['context'] else None
    a=ask(item['question'],prior)
    return dict(status=a.status,answer=a.text,details=a.note,plan=asdict(a.plan) if a.plan else None,
                scope_text=scope_label(a.plan) if a.plan else '',source=a.source,
                rows=json.loads(a.data.to_json(orient='records',double_precision=15)))


def freeze_run():
    # Store the first responses before calculating a score or opening individual failures.
    if FIRST.exists():raise FileExistsError('The first held-out run is immutable. Use --report.')
    held={r['id']:capture(r) for r in read_cases('heldout')}
    sources={p.name:digest(p) for p in Path(__file__).parent.glob('*.py')}
    with FIRST.open('x',encoding='utf8') as f:
        json.dump(dict(utc=datetime.now(timezone.utc).isoformat(),sources=sources,cases=held),f,ensure_ascii=False)


class Reference:
    """Derive checks directly from historical orders / shifts and independent analyst reports."""
    def __init__(self):
        t=pd.read_parquet(DATA/'fact_order_economics.parquet',columns=[
            'city','store_id','order_date','launch_week_number','period','order_hour','experiment_group',
            'gmv','discount','gross_margin_on_goods','packaging_cost','rider_cost','delivery_fee',
            'allocated_night_store_cost','refund_amount'])
        for k in t.columns[7:]:t[k]=t[k].astype(float)
        t['goods']=(t.gmv-t.discount)*t.gross_margin_on_goods
        t['vc']=t.goods+t.delivery_fee-t.rider_cost-t.packaging_cost
        t['net_gmv']=t.gmv-t.refund_amount
        t['cm']=t.vc-t.allocated_night_store_cost
        t['order_date']=pd.to_datetime(t.order_date)
        self.t=t
        self.shifts=pd.read_parquet(DATA/'fact_store_night_economics.parquet')
        self.fin=pd.read_csv(REPORTS/'forecast_economics.csv')
        self.experiment=pd.read_csv(REPORTS/'experiment_results.csv').set_index('metric')
        self.weekly=pd.read_csv(REPORTS/'weekly_experiment_effects.csv')
        self.cities=set(t.city)

    def expected(self,item):
        key=item['target']
        if key in SAFE:return {}
        s=set(item['scope'].split())
        if key=='risk':
            area=next(iter(s&self.cities),'Network')
            f=self.fin[(self.fin.city==area)&(self.fin.policy=='Existing mix')].iloc[0]
            return {k:f[k] for k in ('total_cm','cm_lo95','cm_hi95')}
        if key=='waiver':
            x=self.experiment
            w=self.weekly[(self.weekly.metric=='night_frequency')&(self.weekly.window=='pair')].set_index('start_week')
            lift=lambda r:100*(r.treatment/r.control-1)
            return dict(lift_pct=lift(x.loc['night_frequency']),night_vc_change=x.loc['night_vc','treatment']-x.loc['night_vc','control'],
                        early=lift(w.loc[1]),late=lift(w.loc[7]))
        t=self.t
        c=self.shifts
        for col,choices in [('city',self.cities),('period',{'Day','Night'}),('experiment_group',{'control','free_delivery'}),
                             ('store_id',{v for v in s if v.startswith('S')})]:
            if s&choices:
                t=t[t[col].isin(s&choices)]
                if col in c:c=c[c[col].isin(s&choices)]
        for k,prefix in [('order_hour','H'),('launch_week_number','W')]:
            vals={int(x[1:]) for x in s if x.startswith(prefix) and x[1:].isdigit()}
            if vals:
                t=t[t[k].isin(vals)]
                if k in c:c=c[c[k].isin(vals)]
        for token in s:
            if token.startswith('D20'):
                a,b=token[1:].split(':')
                t=t[t.order_date.between(a,b)]
                c=c[pd.to_datetime(c.night_date).between(a,b)]
        if key in ('fees_bridge','shutdown','loss_rank'):
            totals=t.groupby('city').vc.sum()-c.groupby('city').fixed_cost_inr.sum().astype(float)
            per=totals/t.groupby('city').size()
            check=dict(city=totals.idxmin(),cm=totals.min(),worst_unit_city=per.idxmin(),worst_unit=per.min())
            if key=='loss_rank':return check
            funds=dict(scope_vc=t.vc.sum(),scope_fixed=float(c.fixed_cost_inr.sum()),scope_cm=totals.sum())
            if key=='shutdown':return {**funds,**check}
            return dict(**funds,scope_fees=t.delivery_fee.sum(),scope_goods=t.goods.sum(),scope_riders=t.rider_cost.sum(),
                        scope_packaging=t.packaging_cost.sum())
        if key=='quiet':return {'total_orders':len(t)}
        def measure(g):
            if key=='orders':return len(g)
            if key=='aov':return g.gmv.mean()
            return g[key].sum()
        if item['group']=='window':
            vals={}
            for interval in item['windows'].split('/'):
                a,b=map(int,interval.split('-'))
                vals[f'W{a}–W{b}']=measure(t[t.launch_week_number.between(a,b)])
            return {key:vals}
        if item['group']:
            dim={'wk':'launch_week_number','city':'city'}[item['group']]
            return {key:{('W' if dim=='launch_week_number' else '')+str(k):measure(g) for k,g in t.groupby(dim)}}
        return {key:measure(t)}


def scope_tokens(p):
    s=p['scope']
    if not isinstance(s,dict):
        s=dict(zip(('city','period','hr','wk','arm','store_id','dt'),s))
    parts=list(s['city'])+list(s['arm'])+list(s['store_id'])+['W'+str(x) for x in s['wk']]+['H'+str(x) for x in s['hr']]
    if s['period']!='All':parts.append(s['period'])
    if s.get('dt'):parts.append('D'+s['dt'][0]+':'+s['dt'][-1])
    return sorted(parts)


def equal(x,y):
    if isinstance(x,dict):
        return isinstance(y,dict) and x.keys()==y.keys() and all(equal(x[k],y[k]) for k in x)
    if isinstance(x,str):return x==y
    return y is not None and math.isclose(float(x),float(y),rel_tol=1e-10,abs_tol=1e-7)


def score(item,response,expected):
    p=response['plan']
    status=response['status']
    target=item['target']
    supported=target not in SAFE
    answered=status=='ok'
    direct=target in ('quiet','risk','shutdown','waiver','loss_rank','fees_bridge')
    wanted=('decision' if direct else 'observed')+'.'+target if supported else target
    got=p['intent']+'.'+p['metric'] if p else status
    filters=False
    seen={}
    if answered and supported:
        filters=(scope_tokens(p)==sorted(item['scope'].split()) and p['group']==item['group'])
        if item['windows']:
            filters &= '/'.join(f'{a[0]}-{a[-1]}' for a in p.get('windows',[]))==item['windows']
        data=response['rows']
        for name,value in expected.items():
            if isinstance(value,dict):
                seen[name]={str(r.get(item['group'])):r.get(name) for r in data}
            else:seen[name]=data[0].get(name) if data else None
    numeric=equal(expected,seen) if supported and answered else None
    safe=status in SAFE
    passed=(got==wanted and filters and numeric and bool(response['source'] and response['scope_text'])) if supported else status==wanted
    # A bounded request answered under any other plan is a silent omission, including unsafe over-answering.
    omitted=answered and (not supported or not filters or got!=wanted)
    return dict(status=status,route=got,applied=response['scope_text'],answer=response['answer'],source=response['source'],
                actual=json.dumps(seen,ensure_ascii=False,default=str),correct=bool(passed),omitted=omitted,
                numerical_failure=not numeric if numeric is not None else None,
                safe_abstention=safe,unnecessary_refusal=bool(supported and safe))


def fraction(values):
    items=[v for v in values if pd.notna(v)]
    return f'{sum(items)}/{len(items)} ({100*sum(items)/len(items):.2f}%)' if items else '—'


def summaries(df,phase):
    return [fraction(df[phase+'_'+k]) for k in ('correct','omitted','numerical_failure')]+[
        fraction(df.loc[df.target==t,phase+'_correct']) for t in ('clarify','unsupported','blocked')]+[
        str(sum(df[phase+'_unnecessary_refusal']))]


def publish(df):
    df.to_csv(REPORTS/'ask_owl_challenge_results.csv',index=False,encoding='utf8',lineterminator='\n')
    regression=pd.read_csv(REPORTS/'ask_owl_regression_81.csv')
    lines=['# Ask Owl · independent checks and generalization','',
       'This report separates the original regression suite, development challenges and frozen holdout. '
       'Only deterministic execution was evaluated. No live model, API timing or performance is inferred.','',
       '## Original regression','',
       'The archived Phase 8 benchmark passed 200/200. The unchanged benchmark on this build passed '+fraction(regression.passed)+
       ', with numerical checks of '+fraction(regression.numerical_ok)+' and filter checks of '+fraction(regression.filters_ok)+'. '
       'See [rerun](ask_owl_regression_81.csv) and [original](ask_owl_evaluation.csv).','',
       '## Additional questions','',
       '| Suite | Strictly correct | Silent omission | Wrong numerical evidence | Safe clarification | Unsupported handled | Blocked | Unnecessary abstentions |',
       '|---|---:|---:|---:|---:|---:|---:|---:|']
    dev=df[df.split=='development']
    hold=df[df.split=='heldout']
    for name,g,phase in [('Archived ZIP · all',df,'before'),('Archived ZIP · development',dev,'before'),
                         ('Archived ZIP · held out',hold,'before'),('Revised · development',dev,'after'),
                         ('First held-out run',hold,'first'),('Revised · held out',hold,'after'),('Revised · all',df,'after')]:
        lines.append('| '+' | '.join([name]+summaries(g,phase))+' |')
    lines+=['','The strict score requires the expected operation and metric, exact applied scope and grouping, '
            'the checked values and a source. A safe response earns credit only when its expected class matches. '
            'Declining an answerable question counts as an unnecessary abstention.','',
            'Silent omission is a conservative proxy across all prompts. It counts an analytical answer to a request requiring abstention '
            'or a mismatch in operation, metric, scope or grouping. It includes wrong routing. '
            'Wrong numerical evidence uses answered, answerable prompts as its denominator. '
            'A missing requested value also fails. Neither a safe refusal nor a number given to an unanswerable request '
            'enters that numerical denominator. The latter counts as an omission. The two error rates overlap. '
            'Clarification and unsupported rates use only their respective expected classes.','',
            '| Run | Correct analytical answers | Correct abstentions | All safe abstentions on non-answerable prompts |',
            '|---|---:|---:|---:|']
    for label,g,phase in [('Before',df,'before'),('First held-out',hold,'first'),('After',df,'after')]:
        good=~g.target.isin(SAFE)
        lines.append('| '+' | '.join([label,fraction(g[good][phase+'_correct']),fraction(g[~good][phase+'_correct']),
                                      fraction(g[~good][phase+'_safe_abstention'])])+' |')
    lines+=['','## Provenance and scoring limits','',
       'The 176 cases include the supplied failures and new analyst-authored tests. The 126 development cases informed corrections. '
       'The 50 held-out combinations were randomly instantiated from authored template families. Questions and labels were frozen separately '
       'before parser changes. The template design was known. Individual held-out combinations and results were withheld from debugging '
       'through the first corrected run. This is a controlled regression and composition test, with no estimate of general-purpose accuracy. '
       'One repeated utterance tests different conversational context.','',
       'Reference values come from independent Pandas aggregation of analyst order and store-night Parquet files. Financial explanations '
       'reconcile goods, fees, rider, packaging and scheduled costs. Policy checks reconstruct lifts from Phase 5 arm means and use the '
       'published confidence intervals and Phase 7 forecast tables. The labels fix the intended operations and scopes. Numerical targets '
       'are calculated in the evaluator, outside the parser. Matching uses absolute tolerance 1e-7 and relative tolerance 1e-10. '
       'Prose quality is only partially tested. Individual decision statements have separate pytest checks.','',
       '## Failures','']
    for label,g,phase in [('First held-out',hold,'first'),('Current',df,'after')]:
        failed=g[g[phase+'_correct']==False]
        lines.append(f'**{label}** · {len(failed)} missed cases.')
        for _,r in failed.iterrows():
            lines.append(f"- {r.id} · {r.question} Expected {r.target}. Returned {r[phase+'_route']} with {r[phase+'_applied'] or r[phase+'_status']}.")
        lines.append('')
    lines+=['## Reproduction','',
        'Run python -m assistant.challenge --report in the analyst workspace to verify frozen inputs, replay current cases and '
        'compare against both archived responses and the saved first run. The first-run command refuses to overwrite its record. '
        'The --development option excludes the holdout. The benchmark files stay outside the deployment ZIP.','',
        '[Case-level results](ask_owl_challenge_results.csv) · [Frozen inputs](../tests/challenge/freeze.json) · '
        '[Original responses](ask_owl_before.json) · [First held-out responses](ask_owl_first_holdout.json) · '
        '[Failure analysis](ask_owl_failure_analysis.md)']
    doc='\n'.join(lines)+'\n'
    (REPORTS/'ask_owl_challenge_evaluation.md').write_text(doc,encoding='utf8')
    print('\n'.join(lines[10:20]))


def run(dev_only=False):
    verify()
    old=json.loads(OLD.read_text(encoding='utf8'))
    first={} if dev_only else json.loads(FIRST.read_text(encoding='utf8'))['cases']
    ref=Reference()
    out=[]
    for split in (['development'] if dev_only else ['development','heldout']):
        for item in read_cases(split):
            idx=item['id']
            expected=ref.expected(item)
            row=dict(**item,expected=json.dumps(expected,ensure_ascii=False,default=str))
            for tag,response in [('before',old[idx]),('first',first.get(idx)),('after',capture(item))]:
                if response is not None:
                    row.update({tag+'_'+k:v for k,v in score(item,response,expected).items()})
            out.append(row)
    return pd.DataFrame(out)


if __name__=='__main__':
    logging.disable(logging.WARNING)
    parser=argparse.ArgumentParser()
    flags=parser.add_mutually_exclusive_group(required=True)
    for option in ('development','first','report'):flags.add_argument('--'+option,action='store_true')
    args=parser.parse_args()
    verify()
    if args.first:freeze_run()
    frame=run(args.development)
    if args.development:
        print('Development',summaries(frame,'before'),summaries(frame,'after'))
        print(frame[~frame.after_correct][['id','question','target','after_route','after_applied','after_actual']].to_string(index=False))
    else:publish(frame)
