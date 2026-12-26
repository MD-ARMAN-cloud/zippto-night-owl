"""Separate Phase 8.1 invariants. No model or network calls."""
from dataclasses import asdict
from pathlib import Path
import json
import sys
from types import SimpleNamespace
from unittest.mock import MagicMock

import pandas as pd
import pytest

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from assistant.engine import ask
from assistant.evidence import scope_label
from assistant import structured
from assistant.challenge import verify
from assistant.temporal import parse_time
from dashboard.config import Scope
from dashboard.metrics import total


@pytest.mark.parametrize('i',range(8))
def test_week_spelling_and_numerical_equivalence(i):
    ordinal='first second third fourth fifth sixth seventh eighth'.split()[i]
    cardinal='one two three four five six seven eight'.split()[i]
    expected=total(Scope(period='Night',wk=(i+1,)))
    for time in [ordinal+' week','week '+cardinal,'W'+str(i+1),'week '+str(i+1)]:
        a=ask('Night orders during the '+time)
        assert a.valid() and a.plan.scope.wk==(i+1,) and a.data.orders.iloc[0]==expected.orders
        assert 'W'+str(i+1) in scope_label(a.plan)


def test_original_failure_and_sign_reversal():
    verify()
    raw=json.loads((ROOT/'reports/ask_owl_original_failures.json').read_text(encoding='utf8'))['cases']
    assert 'wk=()' in raw[0]['plan']
    a=ask(raw[0]['question'])
    t=pd.read_parquet(ROOT/'data/processed/fact_store_night_economics.parquet')
    t=t[t.launch_week_number==3]
    for city in ['Hyderabad','Bengaluru']:
        g=t[t.city==city]
        v=float(g.variable_contribution.sum()-g.fixed_cost_inr.sum())
        assert a.data.set_index('city').loc[city,'cm']==pytest.approx(v)
    assert a.plan.scope.wk==(3,) and a.plan.group=='city'
    assert a.data.set_index('city').loc['Bengaluru','cm']>0
    assert a.text==ask(raw[9]['question']).text
    assert ask(raw[1]['question']).plan.scope.wk==(1,)
    assert ask(raw[2]['question']).plan.scope.wk==(7,8)


@pytest.mark.parametrize('expr,expected',[
    ('first 4 weeks',(1,2,3,4)),('previous two weeks',(7,8)),('final week',(8,)),
    ('week two through week five',(2,3,4,5)),('W4–W6',(4,5,6)),
    ('from October 12 to October 18',(3,)),('2026-09-28 to 2026-10-11',(1,2)),
    ('weeks 3 and 4',(3,4)),('last week',(8,))])
def test_ranges_sum_over_requested_weeks(expr,expected):
    a=ask('Night demand '+expr)
    assert a.valid() and a.plan.scope.wk==expected and not a.plan.group
    assert a.data.iloc[0].orders==sum(total(Scope(period='Night',wk=(i,))).orders for i in expected)


@pytest.mark.parametrize('expr,expected',[
    ('between 4 and 6 am',(4,5)),('04:00 to before 06:00 IST',(4,5)),
    ('midnight to 3 am',(0,1,2)),('from noon to 3 pm',(12,13,14)),
    ('11 pm to midnight',(23,)),('4 am through 6 am inclusive',(4,5,6)),
    ('between four am and six am',(4,5)),('at noon',(12,)),('at midnight',(0,))])
def test_hours(expr,expected):
    a=ask('Orders '+expr)
    assert a.valid() and a.plan.scope.hr==expected
    assert a.data.orders.sum()==total(Scope(hr=expected)).orders
    if expected==(4,5):
        assert a.data.orders.sum()==0 and 'shutdown' in a.note and 'before 06:00' in scope_label(a.plan)


def test_dates_and_comparison_scopes():
    a=ask('Mumbai night orders from 2026-10-02 to 2026-10-05')
    d=pd.read_parquet(ROOT/'data/processed/fact_order_economics.parquet',columns=['order_date','city','is_night'])
    mask=pd.to_datetime(d.order_date).between('2026-10-02','2026-10-05')&d.is_night&(d.city=='Mumbai')
    assert a.data.orders.iloc[0]==mask.sum()
    assert ask('Night repeat rate from 1 Oct to 2 Oct').status=='unsupported'
    b=ask('First four weeks versus last four weeks',ask('Night GMV').plan)
    assert b.valid() and b.plan.group=='window'
    assert b.data.gmv.sum()==pytest.approx(total(Scope(period='Night')).gmv)
    c=ask('Night orders excluding Mumbai')
    assert c.valid() and 'Mumbai' not in c.plan.scope.city and not c.plan.group
    assert c.data.iloc[0].orders==total(Scope(period='Night')).orders-total(Scope(city=('Mumbai',),period='Night')).orders


def test_no_invented_shutdown_or_policy_certainty():
    q=json.loads((ROOT/'reports/ask_owl_original_failures.json').read_text(encoding='utf8'))['cases']
    close,loss,fees,waiver,risk,hour=[ask(item['question']) for item in q[3:9]]
    assert all(a.valid() for a in (close,loss,fees,waiver,risk,hour))
    assert 'avoidable' in close.note and 'variable' in close.text and 'causal' in close.note
    assert loss.data.iloc[0].city!=loss.data.iloc[0].worst_unit_city
    m=fees.data.iloc[0]
    assert m.scope_cm==pytest.approx(m.scope_goods+m.scope_fees-m.scope_riders-m.scope_packaging-m.scope_fixed)
    assert waiver.data.night_vc_change.iloc[0]<0 and waiver.data.late.iloc[0]<waiver.data.early.iloc[0]
    assert 'no validated probability' in risk.text and 'holdout' in risk.note
    assert hour.data.orders.sum()==0 and 'cannot confirm' in hour.text


@pytest.mark.parametrize('q',[
    'Night orders over the last few weeks','Orders after lunch','Night orders near midnight',
    'Forecast orders during week 3','Compare Mumbai and Chennai night orders',
    'Night orders excluding delivery fees','Orders for store ABC999','Orders from 4 to 6',
    'Orders excluding arm A','Orders from 06:45 to 10:00','Show orders during week 2, 4, and 6',
    'Orders before week three','Orders for the promotional group','Total orders in the last three days',
    'What if cost per order drops by 10%?','Night orders from W5 to W2','Orders by city by store',
    'What if demand grows by 20% but rider costs do not change?',
    'Orders in Mumbai but not Mumbai','Weekly night orders by hour','Orders in the first ten weeks'])
def test_never_drop_invalid_scope(q):
    a=ask(q)
    assert a.status in ('clarify','unsupported') and a.data.empty,q


def test_model_plan_cannot_change_the_scope(monkeypatch):
    import openai
    msg='Compare Bengaluru versus Hyderabad night contribution in the third week'
    local=ask(msg)
    provider=('offline','test-model',[])
    sdk=MagicMock()
    monkeypatch.setattr(openai,'OpenAI',sdk)
    parse=sdk.return_value.__enter__.return_value.responses.parse
    monkeypatch.setattr(structured,'reserve',lambda session: True)
    proposed=structured.reference(local.plan)
    parse.return_value=SimpleNamespace(output_parsed=proposed)
    a=ask(msg,provider=provider)
    assert a.mode.startswith('AI-assisted') and a.text==local.text
    body=parse.call_args.kwargs
    assert body['store'] is False and 'Hyderabad' not in body['input']
    assert body['text_format'].model_json_schema()['additionalProperties'] is False
    for patch in [{'weeks':[]},{'weeks':[99]},{'intent':'forecast'},{'metric':'orders'},{'period':'Day'},
                  {'assignments':['control']},{'comparison':''},{'cities':[]},{'query':'select'}]:
        parse.return_value=SimpleNamespace(output_parsed=proposed.model_dump()|patch)
        b=ask(msg,provider=provider)
        assert b.mode.startswith('Deterministic') and b.text==local.text and b.plan==local.plan


def test_time_introducers_are_not_places():
    a=ask('How many deliveries came in between 1 pm and 4 pm in Hyderabad in the second week?')
    assert a.valid() and a.plan.scope==Scope(city=('Hyderabad',),hr=(13,14,15),wk=(2,))
    assert a.data.orders.iloc[0]==total(a.plan.scope).orders


@pytest.mark.parametrize('where',[
    'subsidized VIP segment','loyalty tier','customers older than 30','baseline group',
    'unknown membership','VIP segment','orders with no delivery fee'])
def test_unsupported_dimensions_fail_closed(where):
    a=ask(f'Orders in Bengaluru for the {where} in week 1')
    assert a.status in ('unsupported','clarify') and a.data.empty
