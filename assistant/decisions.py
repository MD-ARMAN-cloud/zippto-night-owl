"""Multi-measure business answers composed only from the approved evidence."""
import pandas as pd
from dashboard.config import FORECAST_PERIOD
from dashboard.data_access import report
from dashboard.metrics import total, metrics
from .guardrails import require
from .evidence import result


def decision(p):
    if p.metric=='risk':
        area=next(iter(p.scope.city),'Network')
        d=report('forecast_scenarios')
        d=d[(d.city==area)&(d.grain=='total')&(d.policy=='Existing mix')].copy()
        h=report('forecast_model_comparison')
        h=h[(h.city==area)&(h.stage=='holdout')&h.selected].iloc[0]
        d['folds']=h.folds
        d['wape']=h.wape
        conclusion=('The entire conditional range is below break-even.' if d.iloc[0].cm_hi95<0
                    else 'The conditional range includes a possible gain.' if d.iloc[0].cm_lo95<=0
                    else 'The entire conditional range is above break-even.')
        return result(p,d,'Expected night contribution is {total_cm:money}. The conditional 95% prediction interval is '
                      '{cm_lo95:money} to {cm_hi95:money}. '+conclusion+' There is no validated probability of loss.',
                      'Phase 7 · forecast_scenarios.csv + forecast_model_comparison.csv',
                      'Subtract scheduled costs from each joint city demand path at the projected contribution per delivery. '
                      'Take the 2.5th and 97.5th percentiles after summing over the forecast window.',
                      'Only eight observed weeks and one four-week holdout limit calibration. This assumes the existing fee mix, '
                      'unchanged baskets, costs and staffing. A new fee policy or a shift in demand could change the result.',
                      ('pair','cm_lo95','cm_hi95','Conditional lower and upper bounds · ₹'),
                      'Conditional forecast · existing mix',FORECAST_PERIOD)
    if p.metric=='waiver':
        x=report('experiment_results').set_index('metric')
        w=report('weekly_experiment_effects')
        w=w[(w.metric=='night_frequency')&(w.window=='pair')].set_index('start_week')
        r=x.loc['night_vc']
        d=pd.DataFrame([dict(lift_pct=x.loc['night_frequency','lift_pct'],night_vc_change=r.difference,
            ci_low=r.ci_low,ci_high=r.ci_high,p_holm=r.p_holm,early=w.loc[1,'lift_pct'],late=w.loc[7,'lift_pct'],
            late_low=w.loc[7,'lift_low_pct'],late_high=w.loc[7,'lift_high_pct'],total_vc_change=x.loc['total_vc','difference'])])
        return result(p,d,'Keep a paid comparison and test targeted waivers before making free delivery permanent. '
                      'Night orders per assigned customer rose {lift_pct:2}%, but night variable contribution changed by '
                      '{night_vc_change:money} per assignment (95% CI {ci_low:money} to {ci_high:money}). '
                      'Lift weakened from {early:2}% in weeks 1–2 to {late:2}% in weeks 7–8. '
                      'The late 95% interval runs from {late_low:2}% to {late_high:2}%.',
                      'Phase 5 · experiment_results.csv + weekly_experiment_effects.csv',
                      'Randomized fee waiver minus control, including zero-order users. Relative lift is the difference divided by control. '
                      'The contribution interval is pointwise. The evidence table includes the Holm-adjusted p-value.',
                      'The promotion attracted volume at a contribution cost. The late estimate is uncertain and there is no post-withdrawal follow-up. '
                      'Both arms had night access, so this comparison measures the waiver only.',
                      ('pair','early','late','Night order lift · %'),'Randomized fee effect')
    if p.metric=='quiet':
        d=metrics(p.scope,('hr',),False).set_index('hr').reindex(p.scope.hr,fill_value=0).reset_index()
        d=d[['hr','orders']].copy()
        d['total_orders']=int(d.orders.sum())
        d['hr']=d.hr.map(lambda x:f'{x:02}:00')
        return result(p,d,'The selected IST hours recorded {total_orders:0} delivered orders. '
                      'Order data alone cannot confirm a shutdown or establish whether stores were available.',
                      'Phase 3 · fact_order_economics · sales and cells projections',
                      'Count cleaned delivered placements by local hour. Include the start and exclude the end unless explicitly inclusive.',
                      'Check operating rosters, app availability and rejected orders before attributing a cause.',
                      ('hr','orders','Delivered orders'))
    network=total(p.scope)
    require(network.orders>0,'No deliveries support this financial explanation.')
    d=metrics(p.scope,('city',),False).sort_values('cm').copy()
    unit=d.sort_values('cm_order').iloc[0]
    d['worst_unit_city']=unit.city
    d['worst_unit']=unit.cm_order
    for k in ('vc','fixed','cm','goods','fees','riders','packaging'):
        d['scope_'+k]=network[k]
    if p.metric=='loss_rank':
        same=d.iloc[0].city==unit.city
        template=('{city} has the lowest total night contribution at {cm:money}. '
                  +('It also ranks lowest per order. ' if same else 'The per-order ranking differs. ')+
                  '{worst_unit_city} has the lowest night contribution per order at {worst_unit:money}.')
        note='Total exposure guides where to review the budget. Per-order contribution measures the loss intensity at the observed volume.'
    elif p.metric=='fees_bridge':
        template=('Night fees of {scope_fees:money} plus {scope_goods:money} of goods margin after discounts '
                  'less {scope_riders:money} of rider costs and {scope_packaging:money} of packaging '
                  'leave {scope_vc:money} in variable contribution. Scheduled costs of {scope_fixed:money} '
                  'bring night contribution to {scope_cm:money}.')
        note=('Fees help cover deliveries, but the remaining contribution falls short of the schedule.' if network.cm<0 else
              'The selected scope covers scheduled cost. The loss premise does not hold here.')
    else:
        template=('Review the schedule before deciding on an immediate shutdown. Night deliveries generate '
                  '{scope_vc:money} in variable contribution. Scheduled costs of {scope_fixed:money} '
                  'leave {scope_cm:money}. {city} ranks lowest in total at {cm:money}, '
                  'while {worst_unit_city} ranks lowest per order at {worst_unit:money}.')
        note=('Closing forfeits positive variable contribution. Only avoidable costs would be saved. Verify staffing commitments '
              'and test shorter shifts by city. Daytime substitution and the causal effect of night access remain uncertain.')
    return result(p,d,template,'Phase 3 · fact_order_economics + fact_store_night_economics',
                  'Each city includes the complete scheduled night cost. Scope totals are repeated for reference. '
                  'Divide city contribution by delivered orders to compare loss intensity. No automatic closure savings are assumed.',
                  note,('city','cm','Night contribution · ₹'),'Observed · decision support')
