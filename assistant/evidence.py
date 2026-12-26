"""Only local templates and values read from validated result cells can enter an answer."""
from dataclasses import dataclass, field
import re

import pandas as pd

from dashboard.config import PERIOD, START
from datetime import timedelta
from dashboard.formatting import num, money
from .guardrails import require
from .intents import Plan


@dataclass
class Answer:
    status: str
    text: str
    plan: Plan | None = None
    data: pd.DataFrame = field(default_factory=pd.DataFrame)
    source: str = ''
    method: str = ''
    kind: str = ''
    period: str = PERIOD
    note: str = ''
    chart: tuple = ()
    sql: str = ''
    mode: str = 'Deterministic'
    template: str = ''

    def valid(self):
        return (bool(self.source and self.method and self.template and self.kind) and not self.data.empty
                and self.text==render(self.template,self.data))


def scope_label(p):
    s=p.scope
    parts=[', '.join(s.city) or 'Network',*s.store_id]
    if p.intent in ('observed','priority','simulate','break_even','forecast','accuracy','decision') and p.metric!='waiver':
        if s.period!='All' or not s.hr:parts.append('All hours' if s.period=='All' else s.period)
    if p.metric=='waiver':parts.append('Both assigned groups')
    if p.excluded:parts.append('Excluding '+', '.join(p.excluded))
    if p.windows:parts.append(' vs '.join('W'+str(w[0])+('–W'+str(w[-1]) if len(w)>1 else '') for w in p.windows))
    if s.dt:parts.append(s.dt[0]+' through '+s.dt[-1])
    if p.intent=='forecast':parts.append('Compare policies' if p.group else p.policy)
    if p.intent=='experiment':parts.append('Both assigned groups')
    if p.intent=='cohort':parts.append('All assignments')
    if p.intent=='official':parts.append('Official Q'+p.metric)
    if p.intent=='simulate':
        for name,val in p.changes:
            sign=-1 if name in ('rider','fixed') else 1
            parts.append(f'{name.upper() if name=="aov" else name} {sign*val:+g}'+(' ₹/order' if name=='fee' else '%'))
    clocks=[f'{h:02}:00' for h in s.hr]
    if s.hr and len(s.hr)==s.hr[-1]-s.hr[0]+1:
        clocks=[f'{s.hr[0]:02}:00 to before {s.hr[-1]+1:02}:00 IST']
    return ' · '.join(parts+([] if p.windows else ['W'+str(w) for w in s.wk])+clocks+list(s.arm))


def render(template, frame):
    def bind(match):
        index,col,style=match.groups()
        value=frame.iloc[int(index or 0)][col]
        require(pd.notna(value),'This selection has no valid denominator.')
        if style=='money':return money(float(value))
        if style=='p':return f'{float(value):.4g}'
        if style:return num(float(value),int(style))
        return str(value)
    return re.sub(r'\{(?:(\d+)\.)?(\w+)(?::(\w+))?\}', bind, template)


def result(plan, data, template, source, method, note, chart=(), kind='Observed', period=PERIOD, sql=''):
    if plan.scope.dt:period=plan.scope.dt[0]+' – '+plan.scope.dt[-1]
    if plan.scope.wk:
        period=' / '.join(f'{START+timedelta(weeks=w-1):%d %b}–{START+timedelta(weeks=w-1,days=6):%d %b}' for w in plan.scope.wk)+f' {START.year}'
    df=data.reset_index(drop=True)
    require(not df.empty,'No aggregate observations are available for this selection.')
    require(not set(df)&{'customer_id','order_id','rider_id','raw_row','cell','pattern','visits','email'})
    answer=Answer('ok',render(template,df),plan,df,source,method,kind,period,note,chart,sql,template=template)
    if not answer.valid():
        raise ValueError('Evidence mismatch')
    return answer
