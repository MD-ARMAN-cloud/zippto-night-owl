"""Derived ratios of selected totals and the Phase 3 sensitivity identities."""
import numpy as np
import pandas as pd
from .config import META, Scope, WEEKS
from .data_access import aggregate, calendar

RATE=float(META['rate'])


def ratio(value,base):
    return value/base if base else np.nan


def metrics(scope=Scope(),dims=(),buyers=True):
    df=aggregate(scope,dims,buyers)
    for key,top,bottom,k in [('aov','gmv','orders',1),('cm_order','cm','orders',1),
                             ('on_time_pct','on_time','orders',100),('refund_pct','refunds','gmv',100),
                             ('repeat_pct','repeaters','customers',100)]:
        if top in df:
            df[key]=k*df[top]/df[bottom].replace(0,np.nan)
    df['share']=100*df.orders/(df.orders.sum() or np.nan)
    return df


def total(scope=Scope()):
    return metrics(scope).iloc[0]


def timeline(scope, dims):
    """Pad only selected clock hours / weeks. No observation implies no ratio."""
    labels={'hr':scope.hours,'wk':scope.wk or WEEKS}
    index=(pd.Index(labels[dims[0]],name=dims[0]) if len(dims)==1 else
           pd.MultiIndex.from_product([labels[k] for k in dims],names=dims))
    df=metrics(scope,dims,buyers=dims==('wk',)).set_index(list(dims)).reindex(index)
    for col in df:
        if col not in ('aov','cm_order','repeat_pct','on_time_pct','refund_pct'):
            df[col]=df[col].fillna(0)
    return df.reset_index()


def simulate(row,demand=0,rider=0,fixed=0,fee=0,aov=0):
    factor=1+demand/100
    new_orders=row.orders*factor
    variable=(row.vc+row.gmv*RATE*aov/100+row.riders*rider/100+row.orders*fee)*factor
    revised_fixed=row.fixed*(1-fixed/100)
    amount=variable-revised_fixed if any((demand,rider,fixed,fee,aov)) else row.cm
    return dict(baseline=row.cm,modeled_orders=new_orders,variable=variable,fixed=revised_fixed,
                simulated=amount,per_order=ratio(amount,new_orders),change=amount-row.cm,
                break_even=amount>=0)


def thresholds(row,slots):
    target=(0 if row.fixed==0 and row.vc>=0 else
            row.fixed*row.orders/row.vc if row.orders and row.vc>0 else np.nan)
    return ratio(row.orders,slots),ratio(target,slots)


def night_gap(row,slots):
    """Phase 3 volume threshold at constant mix, with no rounding of inputs."""
    actual,required=thresholds(row,slots)
    extra=max(required-actual,0)
    return dict(actual=actual,required=required,extra=extra,growth=100*ratio(extra,actual))


def night_matrix(scope):
    """Night trading in the selected geography. Partial slices keep order costs only."""
    if not any(h<4 for h in scope.hours):
        return pd.DataFrame()
    night=scope._replace(period='Night')
    cities=metrics(night,('city',),False)
    if cities.empty:
        return pd.DataFrame()
    slots=calendar(night).groupby('city').size() if night.whole_nights else {}
    result=[]
    for r in cities.itertuples():
        count=slots.get(r.city,0)
        result.append(dict(city=r.city,orders=r.orders,cm_order=r.cm_order,cm=r.cm,
                           store_nights=count if night.whole_nights else np.nan,**night_gap(r,count)))
    return pd.DataFrame(result).sort_values(['growth','city'],ignore_index=True)


def refunds(row):
    return pd.DataFrame([{'Treatment':label,'CM (₹)':row.cm-f*row.refunds,
                          'CM / order (₹)':ratio(row.cm-f*row.refunds,row.orders)}
         for label,f in [('Official',0),('Refunds reduce goods base',RATE),('Deduct full refund',1)]])
