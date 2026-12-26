"""Calendar-complete demand and chronological evaluation. Only post-launch nights."""
from pathlib import Path

import duckdb
import numpy as np
import pandas as pd

ROOT=Path(__file__).resolve().parents[1]
DATA=ROOT/'data'/'processed'
REPORTS=ROOT/'reports'
LAUNCH=pd.Timestamp('2026-09-28')
START=pd.Timestamp('2026-11-23')
HORIZON=28
METHODS=('Seasonal naive','Weekday mean','Seasonal smoothing','Ridge Poisson')
SEED=20261123
DRAWS=10000
NETWORK='Network'
BANDS=['lo95','lo80','hi80','hi95']


def history():
    """Build from calendar, including enabled store-nights with no completed orders."""
    with duckdb.connect(str(DATA/'zippto.duckdb'),read_only=True) as db:
        frame=db.execute("""
        WITH days AS (SELECT d::date AS dt FROM generate_series(?,? - interval 1 day,
                  interval 1 day) t(d)),
        cities AS (SELECT DISTINCT city FROM dim_stores WHERE night_enabled),
        active AS (SELECT city,night_date dt,sum(actual_orders) AS orders,
                   count(*) AS store_nights FROM fact_store_night_economics GROUP BY ALL)
        SELECT dt,city,coalesce(orders,0)::INTEGER AS orders,
               coalesce(store_nights,0) AS store_nights
        FROM days CROSS JOIN cities LEFT JOIN active USING(dt,city)
        ORDER BY dt,city""",[LAUNCH,START]).df()
        count=db.execute('SELECT count(*) FROM fact_order_economics WHERE is_night').fetchone()[0]
    y=frame.pivot(index='dt',columns='city',values='orders')
    if len(y)!=56 or y.isna().any().any() or y.to_numpy().sum()!=count:
        raise ValueError('Incomplete delivery calendar')
    return y


def poisson(train,h):
    """Independent city Poisson log means. Weak weekday and conservative slope priors."""
    n,k=train.shape
    t=np.arange(n+h)
    design=np.column_stack([np.ones(n+h),np.eye(7)[t%7],(t-(n-1)/2)/7])
    x=design[:n]
    penalty=np.diag([0.0]+[1/.20**2]*7+[1/.015**2])
    beta=np.zeros((9,k))
    beta[0]=np.log(np.maximum(train.mean(axis=0),.01))
    for _ in range(50):
        mu=np.exp(np.clip(x@beta,-20,20))
        score=x.T@(train-mu)-penalty@beta
        info=np.einsum('ni,nk,nj->kij',x,mu,x)+penalty
        step=np.linalg.solve(info,score.T[:,:,None])[:,:,0].T
        beta+=step
        if np.max(np.abs(step))<1e-9:
            break
    else:
        raise RuntimeError('Poisson fit did not converge')
    return np.exp(design[n:]@beta)


def predict(train,h,method):
    arr=np.asarray(train,dtype=float)
    if len(arr)<14 or np.any(arr<0) or not np.isfinite(arr).all():
        raise ValueError('At least two complete weeks of valid demand required')
    if method==METHODS[3]:
        return poisson(arr,h)
    if method not in METHODS:
        raise KeyError(method)
    values=[]
    for lead in range(7):
        weekday=arr[(len(arr)+lead)%7::7]
        if method==METHODS[0]:
            value=weekday[-1]
        elif method==METHODS[1]:
            value=weekday[-3:].mean(axis=0)
        else:
            value=weekday[0]
            for observed in weekday[1:]:
                value=.65*value+.35*observed
        values.append(value)
    return np.array(values)[np.arange(h)%7]


def score(actual,point):
    error=point-actual
    return dict(n_obs=actual.size,mae=np.abs(error).mean(),rmse=np.sqrt(np.mean(error**2)),
                wape=100*np.abs(error).sum()/actual.sum(),bias=error.mean(),
                bias_pct=100*error.sum()/actual.sum(),actual=actual.sum(),predicted=point.sum())


def windows(stage):
    if stage=='development':
        # Only the first 28 dates are available for model choice.
        return [(cut,h) for h in (7,14) for cut in range(14,28-h+1)]
    if stage=='holdout':
        return [(28,28)]
    if stage=='monitoring':
        return [(cut,h) for h in (7,14) for cut in range(28,56-h+1,7)]
    raise KeyError(stage)


def evaluate(y,stage):
    rows=[]
    for cut,h in windows(stage):
        train=y.iloc[:cut]
        actual=y.iloc[cut:cut+h]
        if len(actual)!=h or train.index.max()>=actual.index.min():
            raise ValueError('Invalid origin')
        for method in METHODS:
            pred=predict(train,h,method)
            a=actual.to_numpy()
            pairs={city:(a[:,j],pred[:,j]) for j,city in enumerate(y.columns)}
            pairs[NETWORK]=(a.sum(1),pred.sum(1))
            pairs['Pooled cities']=(a.ravel(),pred.ravel())
            for name,(obs,fitted) in pairs.items():
                rows.append(dict(stage=stage,train_end=train.index[-1],test_start=actual.index[0],
                     test_end=actual.index[-1],train_days=cut,horizon=h,city=name,model=method,
                     **score(obs,fitted)))
    return pd.DataFrame(rows)


def choose(development):
    if len(development)!=28:
        raise ValueError('Selection is restricted to days 1–28')
    dev=evaluate(development,'development')
    # Equal weight for horizons and for aggregate vs disaggregated accuracy.
    subset=dev[dev.city.isin([NETWORK,'Pooled cities'])]
    grouped=subset.groupby(['model','horizon','city']).wape
    risk=grouped.mean()+.10*grouped.std(ddof=0)
    criteria=risk.groupby(level=0).mean()
    chosen=next(k for k in METHODS if criteria[k]<=criteria.min()*1.02)
    return chosen,dev,criteria


def compare(folds,chosen,criteria):
    keys=['stage','horizon','city']
    rows=[]
    for key,g in folds.groupby(keys+['model']):
        actual=g.actual.sum()
        rows.append(dict(zip(keys+['model'],key),folds=len(g),mae=g.mae.mean(),
                    rmse=np.sqrt(np.mean(g.rmse**2)),bias=g.bias.mean(),
                    bias_pct=100*(g.predicted.sum()-actual)/actual,
                    wape=100*(g.mae*g.n_obs).sum()/actual,
                    mean_fold_wape=g.wape.mean(),sd_fold_wape=g.wape.std(ddof=0),
                    development_score=criteria[key[3]],selected=key[3]==chosen))
    df=pd.DataFrame(rows)
    baseline=df[df.model==METHODS[0]][keys+['wape']].rename(columns={'wape':'naive_wape'})
    df=df.merge(baseline,on=keys,validate='many_to_one')
    df['improvement_pct']=100*(1-df.wape/df.naive_wape)
    return df


def intervals(y,h,method,draws=DRAWS):
    """Joint parametric bootstrap on week vectors, with finite-history estimation error.

    Resample correlated deviations via Gaussian multiplier weights and a diagonal
    Poisson component. Re-use one perturbed training history across each path.
    Model derivatives are exact for the three linear rules and local for the GLM.
    """
    data=y.to_numpy(float)
    n,k=data.shape
    if n%7 or h%7:
        raise ValueError('Simulate aligned full weeks only')
    history_weeks=n//7
    blocks=data.reshape(history_weeks,7*k)
    resid=blocks-blocks.mean(0)
    rng=np.random.default_rng(np.random.SeedSequence([SEED,n]))
    def noise(weeks):
        z=rng.standard_normal((draws*weeks,history_weeks))
        joint=z@resid*np.sqrt(.75/(history_weeks-1))
        joint+=rng.standard_normal(joint.shape)*np.sqrt(.25*blocks.mean(0))
        return joint.reshape(draws,weeks*7,k)
    point=predict(data,h,method)
    gradients=[]
    for day in range(n):
        delta=np.zeros_like(data)
        delta[day]=1e-3
        gradients.append((predict(data+delta,h,method)-point)/1e-3)
    estimation=np.einsum('dnk,nhk->dhk',noise(history_weeks),np.array(gradients),optimize=True)
    paths=np.maximum(0,np.rint(point+noise(h//7)+estimation))
    return point,paths


def summarize(y,h,method,draws=DRAWS):
    pred,paths=intervals(y,h,method,draws)
    start=y.index[-1]+pd.Timedelta(days=1)
    all_rows={}
    for grain,size in [('daily',1),('weekly',7),('total',h)]:
        p=pred.reshape(h//size,size,-1).sum(1)
        sims=paths.reshape(draws,h//size,size,-1).sum(2)
        p=np.column_stack([p,p.sum(1)])
        sims=np.concatenate([sims,sims.sum(axis=2,keepdims=True)],axis=2)
        bands=np.quantile(sims,[.025,.10,.90,.975],axis=0)
        rows=[]
        for i in range(len(p)):
            day=start+pd.Timedelta(days=i*size)
            for j,city in enumerate([*y.columns,NETWORK]):
                rows.append(dict(date=day,end_date=day+pd.Timedelta(days=size-1),week=0 if grain=='total' else i*size//7+1,
                            city=city,model=method,orders=p[i,j],**dict(zip(BANDS,bands[:,i,j]))))
        all_rows[grain]=pd.DataFrame(rows)
    return all_rows


def coverage(y,method):
    # A single pristine 28-day test plus rolling forecasts for operational diagnostics.
    rows=[]
    for cut,h in windows('holdout')+windows('monitoring'):
        obs=y.iloc[cut:cut+h].copy()
        obs[NETWORK]=obs.sum(axis=1)
        for grain,table in summarize(y.iloc[:cut],h,method).items():
            if grain=='total' and h==7:
                continue
            for r in table.itertuples():
                actual=obs.loc[r.date:r.end_date,r.city].sum()
                rows.append(dict(horizon=h,train_days=cut,train_end=y.index[cut-1],grain=grain,
                     city=r.city,date=r.date,end_date=r.end_date,orders=r.orders,actual=actual,
                     lo80=r.lo80,hi80=r.hi80,lo95=r.lo95,hi95=r.hi95,
                     cover80=r.lo80<=actual<=r.hi80,cover95=r.lo95<=actual<=r.hi95))
    return pd.DataFrame(rows)


def explore(y):
    df=y.copy()
    df[NETWORK]=y.sum(axis=1)
    daily=df.reset_index().melt(id_vars='dt',var_name='city',value_name='orders').rename(columns={'dt':'date'})
    daily['week']=(daily.date-LAUNCH).dt.days//7+1
    daily['weekday']=daily.date.dt.day_name()
    g=daily.groupby(['city','weekday']).orders
    med=g.transform('median')
    mad=g.transform(lambda v:(v-v.median()).abs().median())
    daily['weekday_mean']=g.transform('mean')
    daily['robust_z']=(daily.orders-med)/np.maximum(mad*1.4826,np.sqrt(med))
    daily['outlier']=daily.robust_z.abs()>3
    return daily


def run():
    y=history()
    chosen,dev,criteria=choose(y.iloc[:28])
    print('Development scores',criteria.to_dict(),'locked',chosen,flush=True)
    folds=pd.concat([dev,evaluate(y,'holdout'),evaluate(y,'monitoring')],ignore_index=True)
    comparison=compare(folds,chosen,criteria)
    print(comparison.query("city=='Network'")[['stage','horizon','model','folds','mae','rmse','wape','bias','improvement_pct']].round(3).to_string(index=False))
    tables=summarize(y,HORIZON,chosen)
    hist=explore(y)
    hist.to_parquet(DATA/'night_demand_daily.parquet',index=False)
    cov=coverage(y,chosen)
    for name,df in dict(forecast_model_comparison=comparison,forecast_folds=folds,forecast_coverage=cov,
                        forecast_history=hist,forecast_daily=tables['daily'],forecast_weekly=tables['weekly'],
                        forecast_by_city=tables['total']).items():
        df.to_csv(REPORTS/(name+'.csv'),index=False,lineterminator='\n')
    print(tables['total'].to_string(index=False,float_format=lambda x:f'{x:.2f}'))
    print('Network empirical coverage')
    print(cov.query("city=='Network'").groupby(['horizon','grain'])[['cover80','cover95']].mean())


if __name__=='__main__':
    run()
