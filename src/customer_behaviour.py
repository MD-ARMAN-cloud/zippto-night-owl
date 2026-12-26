"""Phase 7 customer panel, pre-period adjustment and randomized spillovers."""
from pathlib import Path
import duckdb
import numpy as np
import pandas as pd
import statsmodels.api as sm
from scipy import stats

if __package__:
    from . import experiment_analysis as exp
else:
    import experiment_analysis as exp

ROOT=Path(__file__).resolve().parents[1]
DATA=ROOT/'data'/'processed'
REPORTS=ROOT/'reports'
STUDIES={'Full':('adopter','pre','post'),'Temporal':('early_adopter','prior4','late')}
MEASURES={
    'day_orders':('orders',None,'orders/customer'),
    'conversion':('buyer',None,'pp'),
    'gmv':('gmv',None,'INR/customer'),
    'aov':('gmv','orders','INR/order'),
    'contribution':('cm',None,'INR/customer'),
    'repeat':('repeater','buyer','pp'),
}


def panel():
    with duckdb.connect(str(DATA/'zippto.duckdb'),read_only=True) as db:
        db.execute((ROOT/'sql/customer_behaviour.sql').read_text(encoding='utf8'))
        f=DATA/'fact_customer_behaviour.parquet'
        data=db.execute('SELECT * FROM fact_customer_behaviour ORDER BY customer_id').df()
        if (not data.customer_id.is_unique or data.isna().any().any() or
            len(data)!=db.execute('SELECT count(*) FROM dim_experiment').fetchone()[0]):
            raise ValueError('Incomplete assignment population')
        db.execute("COPY fact_customer_behaviour TO ? (FORMAT PARQUET,COMPRESSION ZSTD)",[str(f)])
    return data


def contrast(data,group,period,study):
    # Reuse Phase 5 tests with cohort membership as the comparison label.
    f=data[[period+'_orders',period+'_gmv',period+'_cm']].copy()
    f.columns=['orders','gmv','cm']
    f['buyer']=f.orders>0
    f['repeater']=f.orders>=2
    f['experiment_group']=np.where(data[group],exp.TREATMENT,exp.CONTROL)
    out=[]
    for name,(num,den,unit) in MEASURES.items():
        r=exp.effect(f,name,(num,den,unit,study+'_'+period,'Night cohort minus comparison cohort'))
        r.update(study=study,window=period)
        out.append(r)
    return out


def design(d):
    x=pd.DataFrame(dict(pre_orders=d.pre_orders,pre_gmv=d.pre_gmv,tenure=d.tenure_days,
        no_history=d.pre_orders.eq(0),log_orders=np.log1p(d.pre_orders),
        log_gmv=np.log1p(d.pre_gmv),log_tenure=np.log1p(d.tenure_days),
        exposure=d.pre_observed_days,waiver=d.experiment_group.eq('free_delivery')))
    city=pd.get_dummies(d.city,prefix='city',dtype=float,drop_first=True)
    x=pd.concat([x,city],axis=1).astype(float)
    x=x.loc[:,x.std()>1e-10]
    return sm.add_constant((x-x.mean())/x.std())


def balance(d,x,t,study):
    # Overlap weighting is a diagnostic/sensitivity check, separate from the OLS estimand.
    fit=sm.GLM(t,x,family=sm.families.Binomial()).fit()
    if not fit.converged:
        raise ValueError('Unstable overlap fit')
    probs=fit.predict()
    weights=np.where(t==1,1-probs,probs)
    checks=pd.concat([d[['pre_orders','pre_gmv','tenure_days','pre_observed_days']],
                     pd.get_dummies(d.city,prefix='city',dtype=float)],axis=1)
    checks['free_delivery']=d.experiment_group.eq('free_delivery')
    checks['no_history']=d.pre_orders.eq(0)
    checks['sparse_orders']=d.pre_orders.lt(2)
    out=[]
    for name in checks:
        vals=checks[name].to_numpy(float)
        groups=[vals[t==i] for i in [0,1]]
        sd=np.sqrt(sum(v.var(ddof=1) for v in groups)/2)
        means=[v.mean() for v in groups]
        weighted=[np.average(vals[t==i],weights=weights[t==i]) for i in [0,1]]
        out.append(dict(study=study,feature=name,comparison=means[0],night=means[1],
                        raw_smd=(means[1]-means[0])/sd if sd else np.nan,
                        overlap_smd=(weighted[1]-weighted[0])/sd if sd else np.nan))
    diag=dict(study=study,propensity_min=probs.min(),propensity_max=probs.max(),
              comparison_ess=weights[t==0].sum()**2/(weights[t==0]**2).sum(),
              night_ess=weights[t==1].sum()**2/(weights[t==1]**2).sum())
    return weights,out,diag


def adjustments(d,study):
    key,pre,post=STUDIES[study]
    t=d[key].to_numpy(float)
    baseline=design(d)
    weights,checks,diag=balance(d,baseline,t,study)
    x=baseline.assign(adopter=t)
    if np.linalg.matrix_rank(x)!=x.shape[1]:
        raise ValueError('Singular design')
    out=[]
    outcome=d[post+'_orders'].astype(float)
    diag['overlap_difference']=np.average(outcome[t==1],weights=weights[t==1])-np.average(
        outcome[t==0],weights=weights[t==0])
    diag['condition_number']=np.linalg.cond(x)
    diag['max_leverage']=((x.to_numpy()@np.linalg.inv(x.T@x))*x.to_numpy()).sum(axis=1).max()

    def add(metric,y,method='OLS HC3',mask=None):
        use=d.index if mask is None else d.index[mask]
        mat=x.loc[use]
        mat=mat.loc[:,(mat.std()>1e-10)|(mat.columns=='const')]
        if method=='Poisson HC0':
            fit=sm.GLM(y.loc[use],mat,family=sm.families.Poisson()).fit(cov_type='HC0')
            if not fit.converged:
                raise ValueError('Poisson fit did not converge')
            diag['poisson_dispersion']=fit.pearson_chi2/fit.df_resid
        else:
            fit=sm.OLS(y.loc[use],mat).fit(cov_type='HC3',use_t=False)
            if metric=='day_orders' and mask is None:
                diag['r_squared']=fit.rsquared
                diag['negative_fitted_pct']=100*(fit.fittedvalues<0).mean()
        est,se=fit.params['adopter'],fit.bse['adopter']
        lo,hi=fit.conf_int().loc['adopter']
        if method=='Poisson HC0':
            est,lo,hi=np.exp([est,lo,hi])
        out.append(dict(study=study,metric=metric,method=method,n=len(use),estimate=est,
                        se_model_scale=se,ci_low=lo,ci_high=hi,p_value=exp.pvalue(fit.pvalues['adopter']),
                        family='primary' if metric=='day_orders' else study+'_sensitivity'))
    add('day_orders',outcome)
    add('day_gmv',d[post+'_gmv'])
    add('day_contribution',d[post+'_cm'])
    add('day_conversion_pp',100.0*(outcome>0))
    add('order_rate_ratio',outcome,'Poisson HC0')
    add('established_orders',outcome,mask=d.pre_orders.ge(2)&d.pre_observed_days.eq(56))
    # Equal-length changes are descriptive and use only a pre-launch baseline.
    delta=outcome-d[pre+'_orders']
    a,b=delta[t==1],delta[t==0]
    test=stats.ttest_ind(a,b,equal_var=False)
    low,high=test.confidence_interval()
    out.append(dict(study=study,metric='change_contrast',method='Welch on changes',n=len(d),
        estimate=a.mean()-b.mean(),se_model_scale=np.sqrt(a.var()/len(a)+b.var()/len(b)),
        ci_low=low,ci_high=high,p_value=exp.pvalue(test.pvalue),family=study+'_sensitivity'))
    return out,checks,diag


def run():
    d=panel()
    rows,adj,balances,checks=[],[],[],[]
    for study,(group,pre,post) in STUDIES.items():
        for period in (pre,post):
            rows.extend(contrast(d,group,period,study))
        effects,balance_rows,info=adjustments(d,study)
        adj.extend(effects)
        balances.extend(balance_rows)
        checks.append(info)
    effects=pd.DataFrame(exp.holm(rows)).rename(columns={'control':'comparison','treatment':'night',
        'n_control':'n_comparison','n_treatment':'n_night'})
    effects.columns=[c.replace('control_','comparison_').replace('treatment_','night_') for c in effects]
    adjusted=pd.DataFrame(exp.holm(adj))
    spill=pd.read_csv(REPORTS/'experiment_results.csv').set_index('metric').loc[['day_orders','day_vc','total_vc']]
    for key,field in [('day_orders','post_orders'),('day_vc','post_cm')]:
        groups=[d.loc[d.experiment_group==arm,field].astype(float) for arm in exp.ARMS]
        test=stats.ttest_ind(groups[1],groups[0],equal_var=False)
        ref=spill.loc[key]
        np.testing.assert_allclose([groups[0].mean(),groups[1].mean(),test.pvalue,*test.confidence_interval()],
                                   [ref.control,ref.treatment,ref.p_value,ref.ci_low,ref.ci_high],rtol=1e-10)
    for name,table in [('customer_cohorts',effects),('customer_adjusted',adjusted),
                       ('customer_balance',pd.DataFrame(balances)),('customer_diagnostics',pd.DataFrame(checks)),
                       ('customer_spillover',spill.reset_index())]:
        table.to_csv(REPORTS/(name+'.csv'),index=False,lineterminator='\n')
    print('Assigned',len(d),'no deliveries',((d.night_orders+d.pre_orders+d.post_orders)==0).sum())
    print(effects.loc[effects.window.isin(['post','late'])|effects.metric.eq('day_orders'),
        ['window','metric','n_comparison','n_night','comparison','night','difference','ci_low','ci_high','p_value']].to_string(index=False))
    print(adjusted[['study','metric','estimate','ci_low','ci_high','p_holm']].to_string(index=False))
    print(pd.DataFrame(checks).to_string(index=False))
    print('Daytime ITT reconciled to Phase 5.')


if __name__=='__main__':
    run()
