"""Reconcile the deployment projections independently against the full analyst database."""
from io import BytesIO
import json
from pathlib import Path
import sys

import duckdb
import numpy as np
import pandas as pd
import pytest
from streamlit.testing.v1 import AppTest

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from dashboard.config import DATA, PAGES, Scope
from dashboard.data_access import calendar, csv_bytes, options, report
from dashboard.metrics import metrics, refunds, simulate, thresholds, timeline, total
from dashboard.formatting import money, num


@pytest.fixture(scope='module')
def source():
    with duckdb.connect(str(ROOT/'data/processed/zippto.duckdb'),read_only=True) as db:
        yield db.execute('SELECT * FROM fact_order_economics').df()


def official(i):
    frame=pd.read_csv(ROOT/'reports/answer_table.csv')
    return json.loads(frame.loc[frame.question_number==i,'sql_results'].item())


def test_default_against_answers():
    both=total()
    shares=official(3)[0]
    assert both.orders==shares['all_orders']
    assert both.net_gmv==pytest.approx(sum(float(x['net_gmv']) for x in official(2)),abs=1e-6)
    city=metrics(Scope(),('city',)).set_index('city')
    for x in official(2):
        assert city.at[x['city'],'net_gmv']==pytest.approx(float(x['net_gmv']),abs=1e-6)
    by=metrics(Scope(),('period',)).set_index('period')
    for i,metric,key in [(4,'aov','aov'),(5,'on_time_pct','on_time_pct'),(6,'cm_order','cm_per_order'),
                         (6,'cm','total_cm'),(9,'refund_pct','refund_pct')]:
        for x in official(i):
            assert by.at[x['period'],metric]==pytest.approx(float(x[key]),abs=1e-7)
    assert by.at['Night','share']==pytest.approx(shares['night_share_pct'])
    assert by.at['Night','repeat_pct']==pytest.approx(official(8)[0]['repeat_pct'])
    assert metrics(Scope(period='Night'),('city',)).sort_values('cm_order').iloc[0].city==official(7)[0]['city']
    assert report('cleaning_waterfall').query("action=='checkpoint'").iloc[-1].remaining_count==official(1)[0]['delivered_orders']
    assert report('audit').set_index('check_id').at['extra','count']==official(10)[0]['surplus_rows']
    assert report('audit').set_index('check_id').at['time.UTC.legacy_pos','count']==official(11)[0]['utc_rows']


@pytest.mark.parametrize('scope',[Scope(),*[Scope(city=(c,)) for c in ('Mumbai','Bengaluru','Gurugram','Hyderabad')],
    Scope(period='Night'),Scope(period='Day'),Scope(hr=(0,)),Scope(hr=(3,6,22)),Scope(wk=(1,)),
    Scope(wk=(2,5,8)),Scope(arm=('control',)),Scope(arm=('free_delivery',)),Scope(store_id=('SBEN00',)),
    Scope(city=('Bengaluru',),wk=(2,6),arm=('control',),store_id=('SBEN00','SBEN01'),hr=(6,15,18)),
    Scope(period='Night',city=('Gurugram','Mumbai'),wk=(3,4),hr=(0,2),arm=('free_delivery',))])
def test_filtered_independent_totals(source,scope):
    data=source
    for col,values in [('store_id',scope.store_id),('city',scope.city),('order_hour',scope.hr),
                       ('launch_week_number',scope.wk),('experiment_group',scope.arm)]:
        if values:
            data=data[data[col].isin(values)]
    if scope.period!='All':
        data=data[data.period==scope.period]
    r=total(scope)
    assert r.orders==len(data)>0
    counts=data.customer_id.value_counts()
    assert r.customers==len(counts)
    assert r.repeaters==(counts>=2).sum()
    expected=[data.gmv.sum(),data.net_gmv.sum(),data.gmv.mean(),100*(counts>=2).mean(),
              100*(data.delivered_minutes<=data.promised_minutes).mean(),
              100*data.refund_amount.sum()/data.gmv.sum(),data.variable_contribution.sum(),
              data.allocated_night_store_cost.sum(),data.contribution_margin.sum(),data.contribution_margin.mean()]
    np.testing.assert_allclose(r[['gmv','net_gmv','aov','repeat_pct','on_time_pct','refund_pct','vc','fixed','cm','cm_order']],
                               expected,rtol=1e-12,atol=1e-8)


def test_zero_hours_and_empty_scopes():
    hour=timeline(Scope(),('hr',))
    assert len(hour)==24
    assert hour[hour.hr.isin([4,5])].orders.sum()==0
    assert hour[hour.hr.isin([4,5])].cm_order.isna().all()
    assert len(timeline(Scope(),('hr','wk')))==24*8
    for scope in (Scope(hr=(4,5)),Scope(period='Night',hr=(12,)),Scope(city=('Mumbai',),store_id=('SBEN00',))):
        r=total(scope)
        assert r.orders==r.customers==0
        assert r[['aov','cm_order','refund_pct','on_time_pct','repeat_pct']].isna().all()
        assert np.isnan(simulate(r)['per_order'])


def test_week_weighting_and_fixed_reconciliation():
    night=Scope(period='Night')
    r=total(night)
    weekly=timeline(night,('wk',))
    assert r.aov==pytest.approx(np.average(weekly.aov,weights=weekly.orders))
    assert r.aov!=pytest.approx(weekly.aov.mean(),abs=1e-8)
    assert r.on_time_pct==pytest.approx(100*weekly.on_time.sum()/weekly.orders.sum())
    fixed=report('fixed_cost_reconciliation').iloc[0]
    assert r.fixed==fixed.scheduled==calendar(night).scheduled.sum()
    assert total(Scope(period='Day')).fixed==0
    for dim,parts in [('hr',[(i,) for i in range(4)]),('arm',[('control',),('free_delivery',)])]:
        assert sum(total(night._replace(**{dim:p})).fixed for p in parts)==pytest.approx(fixed.allocated)
        with pytest.raises(ValueError):
            calendar(night._replace(**{dim:parts[0]}))


def test_simulator_matches_every_additive_scenario():
    row=total(Scope(period='Night'))
    cases=pd.read_csv(ROOT/'reports/sensitivity_analysis.csv')
    for case in cases[cases.fee_rule=='recorded'].itertuples():
        value=simulate(row,case.demand_pct,case.rider_cut_pct,case.fixed_cut_pct,case.fee_add,case.aov_pct)
        assert value['simulated']==pytest.approx(case.total_contribution_margin,abs=1e-7)
        assert value['per_order']==pytest.approx(case.contribution_margin_per_order)
        assert value['change']==pytest.approx(case.change_from_baseline,abs=1e-7)
    for scope in (Scope(),Scope(period='Night'),Scope(wk=(2,4),arm=('free_delivery',))):
        base=total(scope)
        assert simulate(base)['simulated']==base.cm
        assert simulate(base)['change']==0
    be=pd.read_csv(ROOT/'reports/break_even_analysis.csv').set_index('city').loc['All']
    assert thresholds(row,len(calendar(Scope())))==pytest.approx((be.actual_orders_per_store_night,be.break_even_orders_per_store_night))
    cases=pd.read_csv(ROOT/'reports/refund_sensitivity.csv').query("period=='Night'").set_index('treatment')
    for k,v in refunds(row).set_index('Treatment')['CM (₹)'].items():
        assert v==pytest.approx(cases.loc[k,'total_contribution_margin'],abs=1e-7)


def test_lab_uses_assigned_users():
    q=official(12)[0]
    experiments=report('experiment_results').set_index('metric')
    freq=experiments.loc['night_frequency']
    assert (freq.control,freq.treatment,freq.lift_pct)==pytest.approx((q['control_rate'],q['free_delivery_rate'],q['relative_lift_pct']))
    for frame in (experiments,report('weekly_experiment_effects')):
        assert frame.n_control.eq(q['control_users']).all()
        assert frame.n_treatment.eq(q['free_users']).all()


def test_deployment_projection_and_download():
    for f in DATA.glob('*.parquet'):
        columns=duckdb.sql(f"SELECT * FROM read_parquet('{f.as_posix()}') LIMIT 0").columns
        assert not {'customer_id','rider_id','order_id','raw_row','created_at_raw'} & set(columns)
    assert 'examples' not in report('audit')
    frame=metrics(Scope(period='Night'),('city','store_id'),False)
    pd.testing.assert_frame_equal(pd.read_csv(BytesIO(csv_bytes(frame))),frame,check_dtype=False)
    with pytest.raises(ValueError):
        csv_bytes(pd.DataFrame(columns=['customer_id']))
    assert money(-1234567.8)=='−₹12,34,567.80'


def app():
    return AppTest.from_file(str(ROOT/'streamlit_app.py'),default_timeout=35).run()


def test_pages_and_persistent_filters():
    a=app()
    assert not a.exception

    a.multiselect(key='city').select('Mumbai')
    a.multiselect(key='wk').select(2)
    a.multiselect(key='arm').select('control')
    a.radio(key='band').set_value('Night').run()
    expected=num(total(Scope(city=('Mumbai',),wk=(2,),arm=('control',),period='Night')).orders)
    for page in (*PAGES,PAGES[0]):
        a.radio(key='nav').set_value(page).run()
        assert not a.exception,page
        assert a.multiselect(key='city').value==['Mumbai']
        assert a.multiselect(key='arm').value==['control']
        assert a.radio(key='band').value=='Night'
        html=' '.join(e.proto.body for e in a.get('html'))
        assert ('Global filters paused' if page in PAGES[4:] else expected+' delivered') in html
        if page==PAGES[4]:
            assert num(official(12)[0]['free_users']) in html
    a.button(key='reset').click().run()
    assert a.radio(key='band').value=='All' and all(not x.value for x in a.multiselect)


def test_empty_render_and_controls():
    a=app()
    a.multiselect(key='hr').select(4).run()
    for page in PAGES[:4]:
        a.radio(key='nav').set_value(page).run()
        assert not a.exception and a.info
    a.button(key='reset').click().run()
    a.radio(key='nav').set_value(PAGES[2]).run()
    a.slider(key='scenario_demand').set_value(20).run()
    assert not a.exception and a.slider(key='scenario_demand').value==20
    a.button(key='reset_scenario').click().run()
    assert all(item.value==0 for item in a.slider)
    a.radio(key='nav').set_value(PAGES[3]).run()
    a.selectbox(key='drill_city').set_value('Mumbai').run()
    assert a.selectbox(key='drill_store').value in options().query("city=='Mumbai'").store_id.to_list()
    assert not a.exception
