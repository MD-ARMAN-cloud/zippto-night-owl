"""Independent, precomputed populations for Growth & Forecast."""
import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from .config import INDIGO, TEAL, AMBER, NAVY
from .charts import box, bars
from .data_access import report
from .formatting import cards, download, grid, heading, money, note, num, pct, tone

POLICIES=['Existing mix','All paid','All free']


def demand_chart(history,forecast):
    fig=go.Figure()
    for level,alpha in [(95,.11),(80,.23)]:
        for side in ['hi','lo']:
            upper=side=='hi'
            fig.add_scatter(x=forecast.date,y=forecast[side+str(level)],name=f'{level}% interval',
                mode='lines',line_width=0,showlegend=not upper,hoverinfo='skip',
                fill=None if upper else 'tonexty',fillcolor=f'rgba(83,89,198,{alpha})')
    fig.add_scatter(x=history.date,y=history.orders,mode='lines',name='Delivered',
                    line=dict(color=TEAL,width=2),hovertemplate='%{x|%d %b} · %{y:,.0f} orders<extra></extra>')
    fig.add_scatter(x=forecast.date,y=forecast.orders,name='Expected',mode='lines',line=dict(color=INDIGO,width=2.5),
            customdata=forecast[['lo80','hi80','lo95','hi95']].values,
            hovertemplate=('%{x|%d %b} · %{y:,.1f} orders<br>80% [%{customdata[0]:.0f}, %{customdata[1]:.0f}]'
                           '<br>95% [%{customdata[2]:.0f}, %{customdata[3]:.0f}]<extra></extra>'))
    fig.add_vline(x=forecast.date.iloc[0],line_dash='dot',line_color=NAVY)
    anchor=pd.Timestamp(forecast.date.iloc[0])
    fig.update_xaxes(type='date',tickmode='array',tickformat='%d %b',
                     tickvals=[anchor+pd.Timedelta(days=x) for x in (-42,-21,0,21)])
    fig.update_yaxes(rangemode='tozero')
    return fig


def cohort_chart(cohort):
    frame=cohort[cohort.metric=='day_orders'].set_index('window').loc[['pre','post']]
    fig=go.Figure()
    for key,name,color in [('comparison','No night orders',INDIGO),('night','Night buyers',TEAL)]:
        fig.add_bar(x=['Pre-launch','Post-launch'],y=frame[key],name=name,marker_color=color,
                    text=[num(x,3) for x in frame[key]],textposition='outside',cliponaxis=False,
                    textfont=dict(color=NAVY,size=12),hovertemplate=name+' · %{y:.4f}<extra></extra>')
    fig.update_layout(barmode='group')
    fig.update_yaxes(range=[0,1.2*frame[['comparison','night']].max().max()])
    return fig


def customers():
    cohort=report('customer_cohorts')
    adjusted=report('customer_adjusted').query("metric=='day_orders'").set_index('study')
    spill=report('customer_spillover').set_index('metric').loc['day_orders']
    post=cohort.query("window=='post'").set_index('metric')
    r=post.loc['day_orders']
    st.subheader('Do night buyers order more by day?')
    note('All assigned customers',
         f"Across the network, {num(r.n_night)} night buyers placed {r.night:.3f} day orders each. "
         f"The {num(r.n_comparison)} others placed {r.comparison:.3f}. "
         "Zero-order users stay in both periods. The city and policy controls above have no effect here.")
    box('day_cohorts','Day orders per assigned customer','Same customer groups across two eight-week periods',
        cohort_chart(cohort),255)
    summary=[]
    for name,label,fmt in [('day_orders','Orders / customer',lambda x:num(x,3)),('conversion','Day conversion',pct),
            ('gmv','GMV / customer',money),('aov','Day AOV',money),('contribution','Day CM / customer',money),
            ('repeat','Repeat among day buyers',pct)]:
        m=post.loc[name]
        summary.append({'Day outcome':label,'Night buyers':fmt(m.night),'Others':fmt(m.comparison)})
    st.table(pd.DataFrame(summary).set_index('Day outcome'))
    heading('Adjusted differences in daytime orders','Night buyers minus comparison customers · Pointwise 95% intervals')
    for key,label in [('Full','Any night delivery · weeks 1–8'),('Temporal','Adopted by week 4 · outcomes in weeks 5–8')]:
        a=adjusted.loc[key]
        st.markdown(f'**{label}**  {a.estimate:+.3f} orders per customer '
                    f'[{a.ci_low:+.3f}, {a.ci_high:+.3f}] · Holm p = {a.p_holm:.3f}')
    st.write('Neither comparison establishes extra daytime demand. Treat night use as a signal to test cross-selling '
             'with a holdout. Do not count a daytime gain in the night business case.')
    st.caption(f'Randomized fee waiver · Day orders per assigned user changed by {spill.difference:+.3f} '
               f'(95% CI {spill.ci_low:+.3f} to {spill.ci_high:+.3f}). Some displacement remains possible. '
               'The experiment identifies the fee effect. Both arms had access to night service.')
    with st.expander('Cohort definitions and adjustment'):
        st.write('Night adopters have at least one delivered night order. The time-separated comparison fixes '
                 'adoption in weeks 1–4 and retains later adopters in the comparison. Regression adjusts for '
                 'pre-launch frequency and GMV, tenure, city and assigned arm using robust HC3 errors. '
                 'Customer preference and availability can still confound the result.')
        download(cohort,'cohort_comparisons')
        download(report('customer_adjusted'),'cohort_models','Download adjusted associations')


def growth(scope,row):
    scenarios=report('forecast_scenarios')
    history=report('forecast_history')
    a,b=st.columns(2)
    with a:
        city=st.selectbox('Forecast area',['Network']+sorted(set(history.city)-{'Network'}),key='forecast_city')
    with b:
        policy=st.radio('Future fee policy',POLICIES,horizontal=True,key='forecast_policy')
    selected=scenarios[(scenarios.city==city)&(scenarios.policy==policy)]
    day=selected[selected.grain=='daily']
    weeks=selected[selected.grain=='weekly'].copy()
    total=selected[selected.grain=='total'].iloc[0]
    history=history[history.city==city]
    econ=scenarios[(scenarios.city==city)&(scenarios.grain=='total')].set_index('policy').loc[POLICIES]
    concept='Forecast' if policy==POLICIES[0] else 'Conditional scenario'
    note(f'{concept} · {city}',
         f'{policy} · {num(total.enabled_store_nights)} scheduled store-nights. '
         'The baseline continues the current assignment mix. Alternative prices use the late experiment effect '
         'and are conditional planning cases.','navy')
    cards([('Night orders',num(total.orders),f'95% range {num(total.lo95)}–{num(total.hi95)}'),
           ('Orders / store-night',num(total.density,2),'Observed schedule'),
           ('Contribution',money(total.total_cm,True),'After scheduled costs',tone(total.total_cm),money(total.total_cm)),
           ('CM / order',money(total.cm_per_order),'Night deliveries',tone(total.cm_per_order))])
    box('demand','Night orders and the four-week outlook',
        'Orders per night · 56 observed days · shaded 80% and 95% ranges conditional on policy',
        demand_chart(history,day),320)
    weeks['Week of']=pd.to_datetime(weeks.date).dt.strftime('%d %b')
    for level in ['80','95']:
        weeks[level+'% range']=[f'{num(l)}–{num(h)}' for l,h in zip(weeks['lo'+level],weeks['hi'+level])]
    weeks['CM']=weeks.total_cm.map(lambda x:money(x,True))
    heading('Weekly demand','Ranges come from summed simulation paths. Rounded weekly counts may differ from the total.')
    grid(weeks[['Week of','orders','80% range','95% range','CM']].round({'orders':1}))
    download(selected,'forecast_selection','Download daily, weekly and total results')
    left,right=st.columns(2)
    with left:
        box('forecast_gap','Can demand cover the store bill?','Expected and required deliveries per store-night',
            bars(['Expected','Break-even'],[total.density,total.required_density],lambda x:num(x,2),colors=[TEAL,AMBER]),200)
    with right:
        box('policy_cm','What pricing changes','Four-week contribution after fixed costs · ₹ lakh',
            bars(econ.index,econ.total_cm,scale=100000),200)
    if total.total_cm<0:
        verdict=f'At the current unit economics, volume would need to rise {pct(total.growth_to_break_even_pct)} to break even.'
    elif total.cm_lo95<=0:
        verdict='The point estimate clears break-even, but the conditional interval includes losses.'
    else:
        verdict='The conditional range clears break-even. Confirm capacity and unit costs before expanding.'
    note('Planning implication',f'{verdict} Compare paid delivery with the current mix before committing to more shifts. '
         'Model staff and contract savings separately.','amber' if total.cm_lo95<=0 else 'teal')
    comp=report('forecast_model_comparison')
    model=comp[comp.selected].model.iloc[0]
    scores=comp[comp.city==city]
    heading('How accurate were the forecasts?',f'{model} selected with the first four weeks only. '
            'All comparisons below score the existing mix, independent of the scenario selector.')
    view=st.selectbox('Evaluation window',['28-day holdout','7-day development','14-day development',
                     '7-day monitoring','14-day monitoring'],key='forecast_test')
    h=int(view.split('-')[0])
    table=scores[(scores.horizon==h)&(scores.stage==view.split()[-1])]
    grid(table[['model','folds','mae','rmse','wape','bias','improvement_pct']].round(2).rename(
        columns={'model':'Model','folds':'Folds','mae':'MAE','rmse':'RMSE','wape':'WAPE %',
                 'bias':'Bias','improvement_pct':'Gain vs naïve %'}))
    cov=report('forecast_coverage')
    c=cov[(cov.city==city)&(cov.horizon==28)&(cov.grain=='daily')]
    st.caption(f'Daily holdout coverage · 80% band {int(c.cover80.sum())}/{len(c)} · 95% band '
               f'{int(c.cover95.sum())}/{len(c)}. One four-week holdout cannot establish calibration. '
               'Positive bias means overprediction.')
    with st.expander('Forecast methodology and limitations'):
        st.write('A bottom-up forecast sums city demand. Expanding origins use complete past days only. '
                 'The final 28 days were withheld from selection. Monitoring folds overlap the holdout. '
                 'Weekday effects and a regularized trend may miss holidays, capacity changes or a leveling-off after launch.')
        st.write(f"All-paid and all-free assumptions use the {pct(total.lift_pct)} relative lift from weeks 7–8. "
                 "Remove the observed mixture once before applying the target fee. Intervals use 10,000 joint simulations "
                 "with correlated week shocks. Policy response, mix and cost shifts are outside these bands.")
        st.write(f"Projected variable contribution {money(total.variable_contribution)} less "
                 f"{money(total.fixed_cost)} scheduled costs. Every enabled shift is charged, even if empty.")
        download(comp,'forecast_comparison','Download model comparison')
        download(scenarios,'policy_forecasts','Download all areas and policies')
    customers()
