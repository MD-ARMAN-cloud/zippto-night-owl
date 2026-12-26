"""Schema and local cross-check for an opt-in second interpretation of a bounded request."""
from typing import Literal, Annotated
from pydantic import BaseModel, ConfigDict, Field
import json
import re

from .llm_provider import WORDS,reserve
from .constraints import ALIASES
from dashboard.config import START

Week=Literal[1,2,3,4,5,6,7,8]
Hour=Annotated[int,Field(ge=0,le=23)]
DayIndex=Annotated[int,Field(ge=1,le=56)]
Area=Literal['C1','C2','C3','C4']


class Strict(BaseModel):
    model_config=ConfigDict(extra='forbid',strict=True)


class Adjustment(Strict):
    lever: Literal['rider','demand','fee','fixed','aov']
    sign: Literal['up','down','flat']
    parameter: Literal['A1','A2','A3','A4','A5']


class Interpretation(Strict):
    intent: Literal['observed','priority','decision','simulate','break_even','forecast','accuracy','experiment','habit','cohort','unknown']
    metric: Literal['orders','cm','cm_order','gmv','net_gmv','aov','fees','fixed','riders','packaging','vc','vc_order',
        'riders_order','fees_order','fixed_order','packaging_order','refunds','discounts','share','customers',
        'on_time_pct','refund_pct','repeat_pct','costs','sales','risk','waiver','quiet','shutdown','fees_bridge','loss_rank',
        'simulated','additional_orders','total_cm','variable_contribution','fixed_cost','cm_per_order','fee_revenue',
        'gap_per_store_night','wape','night_frequency','day_orders','night_vc','day_vc','total_vc','conversion','repeat',
        'conditional_repeat','night_fees','night_gmv','allocated_cm','refund_rate','on_time','contribution','lift_pct','unknown']
    comparison: Literal['','city','store_id','wk','hr','arm','period','policy','window','pre','post','late']
    ascending: bool
    cities: list[Area]
    excluded: list[Area]
    stores: list[Annotated[int,Field(ge=1,le=28)]]
    weeks: list[Week]
    windows: list[list[Week]]
    hours: list[Hour]
    dates: list[DayIndex]
    period: Literal['Night','Day','All']
    assignments: list[Literal['free_delivery','control']]
    policy: Literal['Existing mix','All paid','All free']
    adjustments: list[Adjustment]
    follow: bool


def slots(plan):
    from datetime import date
    from dashboard.data_access import options
    idx=lambda v:'C'+str(tuple(ALIASES).index(v)+1)
    sc=plan.scope
    changes=[]
    for i,(k,x) in enumerate(plan.changes,1):
        val=-x if k in ('rider','fixed') else x
        changes.append(dict(lever=k,sign='up' if val>0 else 'down' if val<0 else 'flat',parameter='A'+str(i)))
    return dict(cities=list(map(idx,sc.city)),excluded=list(map(idx,plan.excluded)),
            stores=[sorted(set(options().store_id)).index(st)+1 for st in sc.store_id],
            weeks=list(sc.wk),windows=[list(w) for w in plan.windows],hours=list(sc.hr),
            dates=[(date.fromisoformat(v)-START).days+1 for v in sc.dt],period=sc.period,
            assignments=list(sc.arm),policy=plan.policy,adjustments=changes,follow=plan.follow)


def reference(plan):
    return Interpretation(intent=plan.intent,metric=plan.metric,comparison=plan.group,
                          ascending=plan.ascending,**slots(plan))


def confirm(question,plan,key,model,session):
    """Only accept an exact match. Scope and amounts always come from the local plan."""
    if not key or not model or plan.intent in ('official','audit'):return False,''
    allowed=WORDS|set('which highest lowest worst bleeding total delivery overnight costs rider packaging sales fixed estimates '
             'why shutdown shut down stop loss profitability forecast future uncertainty risk confident permanent waiver treatment '
             'experiment confidence lift what if rises fall falls simulation additional break even trend versus against exclude '
             'except group fee fees policy scenario conversion amount contribution average negative basket night'.split())
    terms=[t for t in re.findall('[a-z]+',question.lower()) if t in allowed][:40]
    if not terms:return False,''
    if not reserve(session):return False,'rate limit'
    try:
        from openai import OpenAI
        expected=reference(plan)
        # Entity slots use local codes, day ordinals and lever references. No values or transcript.
        payload=json.dumps({'terms':terms,'recognized':slots(plan)},separators=(',',':'))
        with OpenAI(api_key=key,base_url='https://api.openai.com/v1',timeout=6,max_retries=0) as client:
            response=client.responses.parse(model=model,store=False,max_output_tokens=600,
                instructions='Interpret these business terms and the validated entity slots as a complete analytics request. '
                'Preserve all slots. Determine intent, metric, comparison and rank direction. Empty comparison means a total. '
                'Choose unknown if ambiguous. Never add filters, values or operations.',
                input=payload,text_format=Interpretation)
        proposed=Interpretation.model_validate(response.output_parsed,strict=True)
        if proposed==expected:return True,''
        return False,'scope or metric disagreement'
    except Exception:
        return False,'service unavailable'
