"""Opt-in SDK interpretation. No user text, tables or model-written claims cross the boundary."""
from collections import deque
from threading import Lock
from time import monotonic
from typing import Literal
import re

# An abstention, timeout or uncorroborated suggestion always leaves local routing intact.
HINTS={'orders':{'volume','orders','deliveries','throughput','purchases'},
       'aov':{'basket','ticket','aov','spend'},
       'cm':{'profit','profitability','profitable','contribution','margin','loss','cm','losing','making'},
       'on_time_pct':{'punctual','punctuality','sla','timely','prompt'},
       'repeat_pct':{'returning','repeat','return','loyalty','reorder'},
       'gmv':{'gmv','gross'},'net_gmv':{'net'},'refund_pct':{'refund','refunds'}}
WORDS=set.union(*HINTS.values())|set('per order value how many by city store hourly weekly day night rate average total more less often rate late compare were are delivery service time before after buyer buyers customers original amount sales money did we share of on'.split())
_recent=deque()
_lock=Lock()


def reserve(session, now=None):
    now=monotonic() if now is None else now
    with _lock:
        while _recent and now-_recent[0]>=60:_recent.popleft()
        session[:]=[t for t in session if now-t<60]
        if len(session)>=6 or len(_recent)>=30:return False
        session.append(now)
        _recent.append(now)
        return True


def interpret_terms(query,key,model,session):
    terms=[t for t in re.findall(r'[a-z]+',query.lower()) if t in WORDS][:32]
    candidates={k for k,v in HINTS.items() if v.intersection(terms)}
    if not candidates or not key or not model:return '', ''
    if not reserve(session):return '', 'rate limit'
    try:
        from openai import OpenAI
        from pydantic import BaseModel, ConfigDict

        class Choice(BaseModel):
            model_config=ConfigDict(extra='forbid')
            metric: Literal['orders','cm','aov','gmv','net_gmv','on_time_pct','repeat_pct','refund_pct','unknown']

        with OpenAI(api_key=key,base_url='https://api.openai.com/v1',timeout=6,max_retries=0) as client:
            response=client.responses.parse(model=model,store=False,max_output_tokens=200,
                    instructions='Classify these allowlisted business terms. Choose unknown if the metric is unclear. '
                    'CM is contribution after costs, AOV is average order value. Never infer a filter.',
                    input=' '.join(terms),text_format=Choice)
        proposed=response.output_parsed.metric
        if proposed in candidates:return proposed,''
        return '', 'no confirmed match'
    except Exception:
        return '', 'service unavailable'
