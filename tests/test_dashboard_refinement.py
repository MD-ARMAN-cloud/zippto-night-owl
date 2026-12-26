"""Phase 6.1 presentation, population and scenario regression tests."""
from pathlib import Path
import re
import sys

import duckdb
import numpy as np
import pandas as pd
import pytest
from streamlit.testing.v1 import AppTest

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from dashboard import charts
from dashboard.config import PAGES, Scope, RELEASE_START, START, END, RELEASE_PERIOD
from dashboard.data_access import calendar, report
from dashboard.formatting import money, num, pct
from dashboard.metrics import night_gap, night_matrix, total


def launch(i=0):
    a=AppTest.from_file(str(ROOT/'streamlit_app.py'),default_timeout=40).run()
    if i:
        a.radio(key='nav').set_value(PAGES[i]).run()
    assert not a.exception
    return a


def html(a):
    assert not a.exception
    return '\n'.join(e.proto.body for e in a.get('html'))


def test_network_before_cards_and_six_filter_intersection():
    a=launch()
    def banner():
        body=html(a)
        assert body.index('Full network')<body.index('Selected KPIs')<body.index('class="cards c6"')
        return re.search('<section class="network".*?</section>',body,re.S)[0]
    initial=banner()
    night=total(Scope(period='Night'))
    effects=report('experiment_results').set_index('metric')
    for value in [money(night.vc,True),money(night.fixed,True),money(night.cm,True),
                  money(night.cm_order),money(effects.at['night_vc','difference']),
                  pct(effects.at['night_frequency','lift_pct'])]:
        assert value in initial
    with duckdb.connect(str(ROOT/'data/processed/zippto.duckdb'),read_only=True) as db:
        city,store,w,h,arm,n=db.execute("""SELECT city,store_id,launch_week_number,order_hour,
               experiment_group,count(*) AS n FROM fact_order_economics
               WHERE period='Day' GROUP BY ALL ORDER BY n DESC,store_id,3,4,5 LIMIT 1""").fetchone()
    for key,v in [('city',city),('store_id',store),('wk',w),('hr',h),('arm',arm)]:
        a.multiselect(key=key).select(v)
    a.radio(key='band').set_value('Day').run()
    assert banner()==initial
    assert num(n)+' delivered' in html(a)
    a.radio(key='band').set_value('Night').run()
    assert a.info and '0 delivered' in html(a) and banner()==initial
    a.button(key='reset').click().run()
    assert all(not control.value for control in a.multiselect)
    assert num(total().orders)+' delivered' in html(a) and banner()==initial


def test_simulation_defaults_and_both_resets():
    a=launch(2)
    assert a.radio(key='basis').value=='Night only'
    baseline=total(Scope(period='Night'))
    assert money(baseline.cm) in html(a)
    assert 'Below break-even' in html(a)
    assert len(a.slider)==5
    a.radio(key='basis').set_value('Current selection').run()
    assert 'Day and night' in html(a) and money(total().cm) in html(a)
    for slider in a.slider:
        slider.set_value(5)
    a.run()
    assert all(x.value==5 for x in a.slider)
    a.button(key='reset_scenario').click().run()
    assert all(x.value==0 for x in a.slider)
    assert a.radio(key='basis').value=='Night only'
    a.radio(key='band').set_value('Day').run()
    assert 'Day only' in html(a) and 'Night only' not in html(a)
    a.button(key='reset').click().run()
    assert a.radio(key='basis').value=='Night only'
    a.multiselect(key='store_id').select(
        next(s for s in a.multiselect(key='store_id').options if s not in set(calendar(Scope()).store_id))).run()
    assert 'Day only' in html(a) and not a.exception


def test_network_and_city_break_even_matches_phase_three():
    reference=pd.read_csv(ROOT/'reports/break_even_analysis.csv').set_index('city')
    night=Scope(period='Night')
    matrix=night_matrix(night).set_index('city')
    assert set(matrix.index)==set(reference.index)-{'All'}
    for city,r in reference.iterrows():
        if city=='All':
            vals=night_gap(total(night),len(calendar(night)))
        else:
            vals=matrix.loc[city]
            assert vals.orders==r.delivered_orders
            assert vals.cm==pytest.approx(r.total_contribution_margin)
            assert vals.cm_order==pytest.approx(r.total_contribution_margin/r.delivered_orders)
        for k,old in [('actual','actual_orders_per_store_night'),('required','break_even_orders_per_store_night'),
                      ('extra','extra_per_store_night'),('growth','required_demand_increase_pct')]:
            assert vals[k]==pytest.approx(r[old])
    selected=Scope(city=(matrix.index[0],),wk=(1,3))
    partial=night_matrix(selected).iloc[0]
    assert partial.store_nights==len(calendar(selected))
    assert partial.orders==total(selected._replace(period='Night')).orders
    assert night_matrix(Scope(period='Day')).empty
    assert night_matrix(Scope(hr=(4,5))).empty
    for spec in [Scope(hr=(0,)),Scope(arm=('control',))]:
        df=night_matrix(spec)
        assert df.growth.isna().all() and df.extra.isna().all()
        assert df.cm.sum()==pytest.approx(total(spec._replace(period='Night')).cm)
    no_vc=total(night).copy()
    no_vc['vc']=0
    assert np.isnan(night_gap(no_vc,1)['growth'])


def test_matrix_distinguishes_loss_rankings():
    a=launch(3)
    data=night_matrix(Scope())
    body=html(a)
    name=data.loc[data.cm.idxmin(),'city']
    unit=data.loc[data.cm_order.idxmin(),'city']
    assert 'Greatest total night loss · <b>'+name+'</b>' in body
    assert 'Greatest loss per order · <b>'+unit+'</b>' in body
    assert 'Proposed action' in body
    for v in data.growth:
        assert pct(v) in body
    a.multiselect(key='hr').select(4).run()
    assert 'class="strategy"' not in html(a)


def test_repeat_populations_preserve_inference():
    a=launch(4)
    body=html(a)
    assert 'All assigned users' in body and 'Night buyers only' in body
    assert any('cannot establish the causal effect of launching nights' in m.value for m in a.markdown)
    text=' '.join(m.value for m in a.markdown)
    notes=' '.join(m.value for m in a.caption)
    for key in ['repeat','conditional_repeat']:
        r=report('experiment_results').set_index('metric').loc[key]
        for arm in ['control','treatment']:
            assert num(r[arm+'_numerator'])+' / '+num(r[arm+'_denominator']) in text
            assert pct(r[arm]) in text
        assert f'{r.p_holm:.3e}' in notes
        assert f'[{r.ci_low:.2f}, {r.ci_high:.2f}]' in notes


def test_release_calendar_and_all_official_queries():
    with duckdb.connect(str(ROOT/'data/processed/zippto.duckdb'),read_only=True) as db:
        assert db.execute("""SELECT min(order_date),min(order_date) FILTER (is_post_launch),
                              max(order_date) FROM fact_orders""").fetchone()==(RELEASE_START,START,END)
    a=launch(5)
    assert RELEASE_PERIOD in html(a)
    official=pd.read_csv(ROOT/'reports/answer_table.csv')
    assert len(official)==12
    assert [c.value.strip() for c in a.code]==[v.strip() for v in official.sql_query]
    for answer in official.presentation_answer:
        assert any(answer in m.value for m in a.markdown)


def test_visible_plot_values_match_underlying_amounts():
    flow=report('cleaning_waterfall')
    removals=flow.loc[flow.action.isin(['exclude','separate']) & flow.affected_count.gt(0),'affected_count']
    counts=[flow.input_count.iloc[0],*(-removals),flow.loc[flow.action=='checkpoint','remaining_count'].iloc[-1]]
    fig=charts.waterfall(list('abcdef'),counts,num)
    assert [a.text for a in fig.layout.annotations]==['<b>'+num(x)+'</b>' for x in counts]
    assert list(fig.data[0].x)==counts and sum(counts[:-1])==counts[-1]
    night=total(Scope(period='Night'))
    vals=[night.goods,night.fees,-night.riders,-night.packaging,-night.fixed,night.cm]
    for fig in (charts.waterfall(list('abcdef'),vals,scale=1e5),
                charts.bars(list('abcdef'),vals,scale=1e5)):
        assert [a.text for a in fig.layout.annotations]==['<b>'+money(x,True)+'</b>' for x in vals]
        assert list(fig.data[0].customdata)==[money(x) for x in vals]
        np.testing.assert_allclose(fig.data[0].x,np.array(vals)/1e5)
