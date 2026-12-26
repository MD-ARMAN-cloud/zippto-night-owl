"""Conditional night policies and accounting on the Phase 3 ledger."""
import duckdb
import numpy as np
import pandas as pd

if __package__:
    from . import demand_forecast as fc
else:
    import demand_forecast as fc

POLICIES=('Existing mix','All paid','All free')


def assumptions():
    with duckdb.connect(str(fc.DATA/'zippto.duckdb'),read_only=True) as db:
        params=db.execute("""
          WITH roster AS (
            SELECT city,avg((experiment_group='free_delivery')::int) AS assigned_free
            FROM dim_experiment JOIN dim_customers USING(customer_id) GROUP BY city
          ), schedule AS (
            SELECT city, count(DISTINCT store_id) AS stores,
                   min(fixed_cost_inr) AS cost_per_shift,
                   count(*) AS shifts,count(DISTINCT fixed_cost_inr) AS rates
            FROM fact_store_night_economics GROUP BY city
          ), margin AS (
            SELECT city,avg(gmv) AS basket,avg(discount) AS discount,
              avg(goods_revenue) AS goods,avg(rider_cost) AS rider,avg(packaging_cost) AS packaging,
              avg(variable_contribution-delivery_fee) AS ex_fee,
              min(delivery_fee) FILTER (experiment_group='control') AS tariff,
              count(DISTINCT delivery_fee) FILTER (experiment_group='control') AS tariffs
            FROM fact_order_economics WHERE is_night GROUP BY city
          )
          SELECT * FROM roster JOIN schedule USING(city) JOIN margin USING(city) ORDER BY city
        """).df()
    if not ((params.rates==1)&(params.tariffs==1)&(params.shifts==params.stores*56)).all():
        raise ValueError('Revisit calendar or fee assumptions')
    np.testing.assert_allclose(params.ex_fee,params.goods-params.rider-params.packaging)
    time=pd.read_csv(fc.REPORTS/'weekly_experiment_effects.csv')
    late=time.query("metric=='night_frequency' and window=='pair' and start_week==7").iloc[0]
    return params.set_index('city'),late


def policy_factors(params,lift,policy):
    """Undo the mix once. Apply the target take-up and pricing once."""
    p=params.assigned_free.to_numpy()
    if policy not in POLICIES:
        raise KeyError(policy)
    share=p if policy==POLICIES[0] else np.full_like(p,float(policy==POLICIES[2]))
    multiplier=(1+share*lift)/(1+p*lift)
    fees=params.tariff.to_numpy()*(1-share)/(1+share*lift)
    return multiplier,fees


def finance(n,vc,fixed,shifts):
    unit=vc/n if n else np.nan
    target=fixed/unit if unit>0 else np.nan
    gap=max(target-n,0)
    return dict(orders=n,enabled_store_nights=int(shifts),density=n/shifts,variable_contribution=vc,
        unit_vc=unit,fixed_cost=fixed,total_cm=vc-fixed,cm_per_order=(vc-fixed)/n if n else np.nan,
        break_even_orders=target,required_density=target/shifts,additional_orders=gap,
        gap_per_store_night=gap/shifts,growth_to_break_even_pct=100*gap/n if n else np.nan,
        cm_shortfall=max(fixed-vc,0),break_even=vc>=fixed)


def project(params,point,paths,lift,policy):
    factor,fee=policy_factors(params,lift,policy)
    units=params.ex_fee.to_numpy()+fee
    cities=[*params.index,fc.NETWORK]
    def grouped(arr):
        return np.concatenate((arr,arr.sum(axis=-1,keepdims=True)),axis=-1)
    rows=[]
    for grain,width in [('daily',1),('weekly',7),('total',fc.HORIZON)]:
        count=(point*factor).reshape(-1,width,len(params)).sum(axis=1)
        draws=(paths*factor).reshape(len(paths),-1,width,len(params)).sum(axis=2)
        orders=grouped(count)
        vc=grouped(count*units)
        shifts=grouped(params.stores.to_numpy()*width)
        costs=grouped((params.stores*params.cost_per_shift).to_numpy()*width)
        fees=grouped(count*fee)
        bands=np.quantile(grouped(draws),[.025,.1,.9,.975],axis=0)
        money=np.quantile(grouped(draws*units)-costs,[.025,.1,.9,.975],axis=0)
        for i in range(len(count)):
            date=fc.START+pd.Timedelta(days=i*width)
            for j,name in enumerate(cities):
                rows.append(dict(policy=policy,city=name,grain=grain,date=date,
                   end_date=date+pd.Timedelta(days=width-1),week=0 if grain=='total' else i*width//7+1,
                   lift_pct=lift*100,fee_revenue=fees[i,j],fee_per_order=fees[i,j]/orders[i,j],
                   **finance(orders[i,j],vc[i,j],costs[j],shifts[j]),
                   **dict(zip(fc.BANDS,bands[:,i,j])),
                   **{'cm_'+k:v for k,v in zip(fc.BANDS,money[:,i,j])}))
    return rows


def sensitivity(params,point,late):
    rows=[]
    for assumption,lift in [('Late estimate',late.lift_pct),('No lift',0.),
                 ('Late lower',late.lift_low_pct),('Late upper',late.lift_high_pct)]:
        for policy in POLICIES:
            factor,fee=policy_factors(params,lift/100,policy)
            base=point.sum(axis=0)*factor
            unit=params.ex_fee.to_numpy()+fee
            costs=(params.stores*params.cost_per_shift).to_numpy()*fc.HORIZON
            shifts=params.stores.to_numpy()*fc.HORIZON
            changes=[(g,u) for g in (-20,0,20) for u in (-10,0,10)] if assumption=='Late estimate' else [(0,0)]
            for growth,unit_change in changes:
                n=base*(1+growth/100)
                v=n*(unit+unit_change)
                for j,name in enumerate([*params.index,fc.NETWORK]):
                    values=[x[j] if name!=fc.NETWORK else x.sum() for x in [n,v,costs,shifts]]
                    rows.append(dict(assumption=assumption,lift_pct=lift,policy=policy,city=name,
                             demand_change_pct=growth,unit_vc_change=unit_change,**finance(*values)))
    return pd.DataFrame(rows)


def run():
    params,late=assumptions()
    y=fc.history()
    selected=pd.read_csv(fc.REPORTS/'forecast_by_city.csv')
    model,=selected.model.unique()
    params=params.loc[y.columns]
    point,paths=fc.intervals(y,fc.HORIZON,model)
    rows=[]
    for policy in POLICIES:
        rows.extend(project(params,point,paths,late.lift_pct/100,policy))
    output=pd.DataFrame(rows)
    base=output.query("policy=='Existing mix' and grain=='total'")
    np.testing.assert_allclose(base[['orders',*fc.BANDS]],selected[['orders',*fc.BANDS]])
    output.to_csv(fc.REPORTS/'forecast_scenarios.csv',index=False,lineterminator='\n')
    output[output.grain=='total'].to_csv(fc.REPORTS/'forecast_economics.csv',index=False,lineterminator='\n')
    params.to_csv(fc.REPORTS/'forecast_inputs.csv',lineterminator='\n')
    sensitivity(params,point,late).to_csv(fc.REPORTS/'forecast_sensitivity.csv',index=False,lineterminator='\n')
    print(output[output.grain=='total'][['policy','city','orders','density','variable_contribution',
        'fixed_cost','total_cm','cm_per_order','growth_to_break_even_pct','cm_lo95','cm_hi95']].round(2).to_string(index=False))


if __name__=='__main__':
    run()
