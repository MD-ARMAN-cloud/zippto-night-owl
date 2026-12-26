"""Phase 7 cross-checks use delivered placements, cost files and independent estimators."""
import json
from pathlib import Path
import sys
from datetime import timedelta

import numpy as np
import pandas as pd
import pytest
from scipy import stats
from streamlit.testing.v1 import AppTest

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from src import demand_forecast as fc
from src import customer_behaviour as cb
from src import forecast_economics as fe


def read(name):
    return pd.read_csv(fc.REPORTS/(name+'.csv'))


@pytest.fixture(scope='module')
def customers():
    return pd.read_parquet(fc.DATA/'fact_customer_behaviour.parquet').set_index('customer_id')


@pytest.fixture(scope='module')
def orders():
    data=pd.read_parquet(fc.DATA/'fact_orders.parquet',columns=['customer_id','order_date','order_hour',
        'gmv','discount','delivery_fee','city','store_id','experiment_group'])
    data['order_date']=pd.to_datetime(data.order_date)
    costs=json.loads(next((ROOT/'data/raw').rglob('cost_sheet.json')).read_text(encoding='utf-8-sig'))
    rates=pd.read_csv(next((ROOT/'data/raw').rglob('cost_rider_by_hour.csv'))).set_index('hour')
    data[['gmv','discount','delivery_fee']]=data[['gmv','discount','delivery_fee']].astype(float)
    data['ex_fee']=(data.gmv-data.discount)*costs['gross_margin_on_goods']-costs['packaging_cost_per_order']-data.order_hour.map(rates.rider_cost_per_order)
    data['cm']=data.ex_fee+data.delivery_fee
    return data


def test_roster_and_zero_customers(customers,orders):
    roster=pd.read_parquet(fc.DATA/'dim_experiment.parquet').set_index('customer_id')
    assert customers.index.is_unique and set(customers.index)==set(roster.index)
    assert (customers.experiment_group==roster.loc[customers.index].experiment_group).all()
    idle=customers.index.difference(orders.customer_id)
    assert len(idle)>0
    assert customers.loc[idle,['pre_orders','night_orders','post_orders','early_nights','late_orders','post_cm']].eq(0).all().all()


@pytest.mark.parametrize('window,start,end',[
    ('pre','2026-08-03','2026-09-27'),('post','2026-09-28','2026-11-22'),
    ('prior4','2026-08-31','2026-09-27'),('late','2026-10-26','2026-11-22')])
def test_customer_panel_from_placements(customers,orders,window,start,end):
    group=orders[orders.order_date.between(start,end)&(orders.order_hour>=4)].groupby('customer_id')
    original=pd.DataFrame({'orders':group.size(),'gmv':group.gmv.sum(),'cm':group.cm.sum()}).reindex(customers.index,fill_value=0)
    for field in original:
        np.testing.assert_allclose(customers[window+'_'+field].astype(float),original[field],atol=1e-8)
    temporal=window in ('prior4','late')
    stop='2026-10-25' if temporal else '2026-11-22'
    buyers=orders.loc[orders.order_date.between('2026-09-28',stop)&(orders.order_hour<4),'customer_id']
    flag=original.index.isin(buyers)
    np.testing.assert_array_equal(customers['early_adopter' if temporal else 'adopter'],flag)
    frame=read('customer_cohorts')
    table=frame[frame.window==window].set_index('metric')
    for col,mask in [('night',flag),('comparison',~flag)]:
        g=original[mask]
        assert table['n_'+col].eq(len(g)).all()
        values=dict(day_orders=g.orders.mean(),gmv=g.gmv.mean(),contribution=g.cm.mean(),
                    conversion=100*(g.orders>0).mean(),aov=g.gmv.sum()/g.orders.sum(),
                    repeat=100*(g.orders>=2).sum()/(g.orders>0).sum())
        for name,value in values.items():
            assert table.loc[name,col]==pytest.approx(value)
    t=stats.ttest_ind(original.loc[flag,'orders'],original.loc[~flag,'orders'],equal_var=False)
    assert t.pvalue==pytest.approx(table.loc['day_orders','p_value'])


@pytest.mark.parametrize('study',['Full','Temporal'])
def test_adjusted_customer_effects_and_no_leakage(customers,study):
    d=customers.reset_index()
    group,_,period=cb.STUDIES[study]
    allowed=d[['pre_orders','pre_gmv','tenure_days','pre_observed_days','city','experiment_group']].copy()
    allowed['pre_gmv']=allowed.pre_gmv.astype(float)
    x=cb.design(allowed).assign(adopter=d[group].astype(float)).to_numpy()
    y=d[period+'_orders'].values
    beta=np.linalg.lstsq(x,y,rcond=None)[0]
    bread=np.linalg.inv(x.T@x)
    influence=(x@bread)[:,-1]*(y-x@beta)/(1-((x@bread)*x).sum(1))
    se=np.linalg.norm(influence)
    r=read('customer_adjusted').query("study==@study and metric=='day_orders'").iloc[0]
    assert (r.estimate,r.se_model_scale)==pytest.approx((beta[-1],se))
    assert r.p_value==pytest.approx(2*stats.norm.sf(abs(beta[-1]/se)))
    bal=read('customer_balance').query("study==@study")
    assert bal.loc[bal.feature!='sparse_orders','overlap_smd'].abs().max()<1e-6


def test_day_spillover(customers):
    r=read('experiment_results').set_index('metric')
    for name,field in [('day_orders','post_orders'),('day_vc','post_cm')]:
        c,t=[customers.loc[customers.experiment_group==arm,field].astype(float) for arm in ['control','free_delivery']]
        assert t.mean()-c.mean()==pytest.approx(r.loc[name,'difference'])
        assert stats.ttest_ind(t,c,equal_var=False).pvalue==pytest.approx(r.loc[name,'p_value'])


def test_demand_calendar(orders):
    y=fc.history()
    assert y.index.tolist()==list(pd.date_range('2026-09-28','2026-11-22'))
    base=orders[(orders.order_hour<4)&(orders.order_date>='2026-09-28')]
    counts=base.groupby(['order_date','city']).size().unstack(fill_value=0)
    np.testing.assert_array_equal(y,counts.loc[y.index,y.columns])
    assert len(read('forecast_history'))==len(y)*(len(y.columns)+1)


def test_development_isolated_and_holdout_scored_once():
    y=fc.history()
    selected,dev,_=fc.choose(y.iloc[:28])
    with pytest.raises(ValueError):
        fc.choose(y)
    assert dev.test_end.max()<y.index[28]
    folds=read('forecast_folds')
    assert (folds.train_end<folds.test_start).all()
    assert (pd.to_datetime(folds.test_start)-pd.to_datetime(folds.train_end)).dt.days.eq(1).all()
    assert ((pd.to_datetime(folds.test_end)-pd.to_datetime(folds.test_start)).dt.days+1==folds.horizon).all()
    comp=read('forecast_model_comparison')
    assert set(comp[comp.selected].model)=={selected}
    assert set(comp.horizon)=={7,14,28}
    hold=comp.query("stage=='holdout' and city=='Network'").set_index('model')
    assert hold.folds.eq(1).all() and hold.horizon.eq(28).all()
    actual=y.iloc[28:].to_numpy().sum(axis=1)
    for method in fc.METHODS:
        point=fc.predict(y.iloc[:28],28,method).sum(axis=1)
        error=point-actual
        assert list(hold.loc[method,['mae','rmse','wape','bias']].astype(float))==pytest.approx([
            abs(error).mean(),np.sqrt((error**2).mean()),100*abs(error).sum()/actual.sum(),error.mean()])
    np.testing.assert_array_equal(fc.predict(y.iloc[:28],28,fc.METHODS[0]),np.tile(y.iloc[21:28].values,(4,1)))


def test_reproducible_joint_paths():
    y=fc.history()
    model=read('forecast_daily').model.iloc[0]
    a=fc.intervals(y,28,model,draws=100)[1]
    b=fc.intervals(y,28,model,draws=100)[1]
    np.testing.assert_array_equal(a,b)
    assert a.shape==(100,28,len(y.columns)) and a.min()>=0
    cov=read('forecast_coverage')
    for level in (80,95):
        assert (cov['cover'+str(level)]==cov.actual.between(cov['lo'+str(level)],cov['hi'+str(level)])).all()
    true=read('forecast_history').set_index(['city','date']).orders
    for record in cov.query("grain=='daily'").itertuples():
        assert record.actual==true[record.city,record.date]


def test_dates_nonnegativity_and_reconciliation():
    scenarios=read('forecast_scenarios')
    assert set(scenarios.policy)==set(fe.POLICIES)
    for policy,rows in scenarios.groupby('policy'):
        for grain,source,n in [('daily','forecast_daily',28),('weekly','forecast_weekly',4),('total','forecast_by_city',1)]:
            df=rows[rows.grain==grain]
            assert df.groupby('city').size().eq(n).all() and not df.duplicated(['city','date']).any()
            assert df.date.min()=='2026-11-23' and df.end_date.max()=='2026-12-20'
            if policy==fe.POLICIES[0]:
                original=read(source)
                np.testing.assert_allclose(df[['orders',*fc.BANDS]],original[['orders',*fc.BANDS]])
            for name in ['orders','variable_contribution','fixed_cost','total_cm','enabled_store_nights','fee_revenue']:
                np.testing.assert_allclose(df[df.city=='Network'][name],df[df.city!='Network'].groupby('date')[name].sum())
                by_city=rows[rows.grain=='total'].set_index('city')[name].sort_index()
                np.testing.assert_allclose(by_city,df.groupby('city')[name].sum())
            assert df.lo95.ge(0).all()
            assert (np.diff(df[['lo95','lo80','orders','hi80','hi95']].values,axis=1)>=0).all()
            assert (np.diff(df[['cm_lo95','cm_lo80','total_cm','cm_hi80','cm_hi95']].values,axis=1)>=0).all()


def test_financial_projection_from_primitive_costs(customers,orders):
    costs=json.loads(next((ROOT/'data/raw').rglob('cost_sheet.json')).read_text(encoding='utf-8-sig'))
    stores=pd.read_parquet(fc.DATA/'dim_stores.parquet').query('night_enabled').groupby('city').size()
    eco=read('forecast_economics')
    residual=read('weekly_experiment_effects').query("window=='pair' and start_week==7 and metric=='night_frequency'").iloc[0]
    lift=residual.treatment/residual.control-1
    for city,g in eco.query("city!='Network'").groupby('city'):
        shifts=stores[city]*28
        fixed=shifts*costs['night_store_cost_per_store_per_night_inr']
        subset=orders[(orders.city==city)&(orders.order_hour<4)]
        paid_tariff,=subset[subset.experiment_group=='control'].delivery_fee.unique()
        mix,paid,free=[g.set_index('policy').loc[p] for p in fe.POLICIES]
        p=customers.loc[customers.city==city,'experiment_group'].eq('free_delivery').mean()
        assert free.orders==pytest.approx(paid.orders*(1+lift))
        assert mix.orders==pytest.approx(free.orders*p+paid.orders*(1-p))
        assert mix.fee_revenue==pytest.approx(paid.fee_revenue*(1-p))
        assert paid.fee_per_order==pytest.approx(paid_tariff)
        assert free.fee_revenue==0
        for case in g.itertuples():
            assert case.fixed_cost==fixed and case.enabled_store_nights==shifts
            vc=case.orders*subset.ex_fee.mean()+case.fee_revenue
            assert case.variable_contribution==pytest.approx(vc)
            assert case.total_cm==pytest.approx(vc-fixed)
            assert case.cm_per_order==pytest.approx((vc-fixed)/case.orders)
            assert case.required_density==pytest.approx(fixed*case.orders/vc/shifts)
    assert fe.finance(0,0,100,1)['total_cm']==-100
    assert np.isnan(fe.finance(0,0,100,1)['cm_per_order'])


def test_growth_dashboard_is_independent():
    a=AppTest.from_file(str(ROOT/'streamlit_app.py'),default_timeout=45).run()
    a.multiselect(key='hr').select(4)
    a.multiselect(key='arm').select('control').run()
    assert a.multiselect(key='hr').value==[4] and a.multiselect(key='arm').value==['control']
    a.radio(key='nav').set_value('Growth & Forecast').run()
    assert not a.exception
    assert a.multiselect(key='hr').disabled
    a.selectbox(key='forecast_city').set_value('Mumbai')
    a.radio(key='forecast_policy').set_value('All free')
    a.selectbox(key='forecast_test').set_value('14-day development').run()
    assert not a.exception
    text=' '.join(e.proto.body for e in a.get('html'))
    assert 'Conditional scenario · Mumbai' in text and 'All assigned customers' in text
    assert len(a.get('plotly_chart'))==4
    a.radio(key='nav').set_value('Executive overview').run()
    assert a.multiselect(key='hr').value==[4] and a.multiselect(key='arm').value==['control']
    assert not a.exception
