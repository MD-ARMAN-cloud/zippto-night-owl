"""Closed query vocabulary, parameter extraction and conversational refinements."""
from dataclasses import dataclass, replace
from functools import lru_cache
import re

from dashboard.config import Scope
from dashboard.data_access import report
from .temporal import Timing, parse_time
from .constraints import extract
from .guardrails import Stop, require, AMBIGUOUS, UNKNOWN


@dataclass(frozen=True)
class Plan:
    intent: str
    metric: str = ''
    scope: Scope = Scope()
    group: str = ''
    ascending: bool = False
    changes: tuple = ()
    policy: str = 'Existing mix'
    follow: bool = False
    windows: tuple = ()
    excluded: tuple = ()


MEASURES = {
    'cm_order':r'(?:margin|contribution|cm|loss|profit|lose|losing|losses) (?:per|on each|a|/|for each) (?:night |day )?(?:order|delivery)|cm/order|unit margin',
    'aov':r'aov|average (?:gross )?(?:basket|order value|ticket)|basket size',
    'on_time_pct':r'on ?time|punctuality|delivery performance|within (?:the )?promise|sla',
    'refund_pct':r'refund (?:rates?|percentages?|share)|refunds? as|refunded percentage',
    'repeat_pct':r'repeat|reorder|returning (?:buyer|customer)s?',
    'net_gmv':r'net (?:gmv|sales)|gmv (?:after|minus|net of) refunds',
    'refunds':r'refunds?|refunded (?:amount|gmv)',
    'vc':r'variable (?:contribution|margin|cm|profit)|vc|contribution before (?:fixed|store)',
    'riders':r'rider[s]? (?:costs?|spend|expense[s]?)|spent on riders|rider payout[s]?',
    'packaging':r'packaging|packing costs?',
    'fixed':r'fixed|store costs?|store bill|scheduled costs?',
    'fees':r'(?:delivery )?fee[s]?(?: income| revenue)?',
    'discounts':r'discounts?',
    'gmv':r'gmv|gross (?:sales|merchandise value)',
    'cm':r'cm|in the red|contribution|margin|profit(?:s|able|ability)?|loss(?:es)?|lose|losing|lost|making money|money lost|bleeding',
    'customers':r'(?:unique|distinct|how many) (?:paying )?(?:customers|buyers)|buyer count',
    'share':r'(?:share|percent|percentage|fraction|proportion) of (?:all |delivered |night )?orders|night (?:order )?share',
    'orders':r'orders?|deliveries|delivered|volume|demand|transactions?|order count|delivery count'
}


def has(pattern, s):
    return bool(re.search(r'\b(?:'+pattern+r')\b', s))


def normalize(text):
    return ' '.join(re.sub(r"[*?,!()_:–—-]", ' ',text.lower().replace('−','-')).strip('. ').split())


@lru_cache(maxsize=1)
def official_text():
    return {normalize(r.original_question):str(r.question_number) for r in report('answer_table').itertuples()}


def adjustments(text):
    require(not has('cost per order|unit cost|order costs?|expense per order|net gmv|earnings|loss per order|cm per order',text.lower()),
            'Specify demand, AOV, rider or fixed cost, or a rupee fee change.')
    text=re.sub(r'\bper cent\b|\bpercent\b','%',text.lower())
    keys={'rider':r'rider(?:s| costs?| expense[s]?)?', 'fixed':r'fixed(?: store)?(?: costs?)?|store costs?',
          'demand':r'demand|volume|orders?', 'aov':r'aov|average order value|basket size',
          'fee':r'(?:delivery )?fees?'}
    result={}
    for part in re.split(r'\s+(?:and|while|plus|but|with)\s+|,|&',text):
        matches=[k for k,p in keys.items() if has(p,part)]
        if len(matches)>1 and 'demand' in matches: matches.remove('demand')
        nums=re.findall(r'(\d+(?:\.\d+)?)\s*%',part)
        if 'fee' in matches:
            require('%' not in part,'Use a rupee change per delivery for the fee.')
            nums=re.findall(r'(?:₹|rs\.?|inr)\s*(\d+(?:\.\d+)?)|(\d+(?:\.\d+)?)\s*rupees',part)
            nums=[a or b for a,b in nums]
        down=has(r'fall[s]?|fell|decreas(?:e|es|ed|ing)|reduc(?:e|es|ed|tion|ing)|cut[s]?|down|drop[s]?|lower(?:ed)?|cheaper|decline[s]?|shrink[s]?|less|save',part) or bool(re.search(r'[-−]\s*\d',part))
        up=has(r'ris(?:e|es|ing)|increas(?:e|es|ed|ing)|grow[s]?|growth|higher|up|more|boost|raise[s]?|gain[s]?|jump[s]?',part) or bool(re.search(r'\+\s*\d',part))
        require(len(matches)==len(nums)==1 and up!=down and not has('to|double|triples?',part),
                'Specify one direction and amount per change, e.g. demand rises by 10% and rider costs fall by 5%.', 'clarify')
        key=matches[0]
        value=float(nums[0])*(-1 if down else 1)*(-1 if key in ('fixed','rider') else 1)
        require(key not in result and abs(value)<=100 and not (key=='demand' and value<=-100),
                'Use one change per lever within 100% or ₹100, with positive remaining demand.')
        result[key]=value
    return tuple(sorted(result.items()))


def interpret(text, previous=None, hint=''):
    s=normalize(text)
    if s in official_text():
        return Plan('official',official_text()[s])
    q=re.fullmatch(r'(?:(?:show|answer|give me|what is|explain) )?(?:official )?(?:q|question) *#?(\d+)(?: please)?',s)
    if q:
        require(1<=int(q[1])<=12,'The official submission covers Q1 through Q12.')
        return Plan('official',str(int(q[1])))
    require(not has(r'weather|stock|churn|retention rate|clv|ltv|ebitda|cac|salary|inventory|distance|rating[s]?|nps|median|percentile|top customer|favourite|favorite|transactions per rider|cancel(?:led|lation) rate|average (?:delivery|time|minutes)|delivery time|gross profit|net profit|profit margin %|order refund rate|how many (?:orders were refunded|refunds)|fraud|tax|marketing|ad spend|competitor|lifetime|recommend a product|products?|skus?|unserved|basket composition|basket items|income tax|202[0-57-9]|203\d|quarterly|annual|monthly trend|next month after|day of week',s))
    timing=parse_time(text)
    s=normalize(timing.text)
    constraints=extract(s,timing)
    plan=route(s,text,previous,hint,constraints)
    if constraints.excluded:
        plan=replace(plan,excluded=constraints.excluded)
    elif plan.follow and previous and previous.excluded and previous.scope.city==plan.scope.city:
        plan=replace(plan,excluded=previous.excluded)
    return constraints.validate(plan,s)


def route(s,text,previous,hint,constraints):
    sc,both=constraints.scope,constraints.both
    timing=constraints.timing
    require(not has('christmas|holiday|festival|weather|stock price|staffing|headcount|rider earnings|rider salary|distance|minutes late|profit percentage|margin percentage|margin rate|customer acquisition|product mix|coupon|promo code|payment method|cash orders|cost per mile|last 30 days|last 7 days|new customers|new buyers|next 30 days|growth rate|forecast next week|next two weeks|next three weeks|tomorrow night',s))
    if has('caused?|causal|causality|impact of|effect of',s) and not has('experiment|waiver|free delivery|delivery fee|treatment|waiving|assigned',s):
        raise Stop('unsupported','Only the randomized fee waiver supports causal comparisons. Ask for a descriptive comparison or the experiment effect.')
    require(not has('launch (?:effect|impact)|(?:effect|impact) of (?:the )?(?:night launch|launching|night delivery)|launching (?:night|nights)|did (?:the )?launch|night service cause|night deliveries cause|night delivery cause|launch cause|cause daytime|cause day|caused by night',s),
            'Both groups had access to night delivery. The fee experiment cannot identify the effect of launching nights.')
    require(not has('store nights? with (?:no|zero)|zero orders|empty shifts|idle nights|no orders',s)
            or (not sc.arm and not sc.wk and not sc.hr and not sc.city and not sc.store_id))
    if has('zero orders|empty shifts|idle nights|no orders',s) and has('stores?|shifts?|nights?',s):
        return Plan('audit','idle')
    require(not has('refund(?:ed)? orders|orders (?:got|were|are) refunded|refund count|rate of refunded orders|percentage of refunded orders|per rider|per km|missing payments|hours worked|retention|orders per user|orders per customer',s),
            'That count or denominator is unavailable here. Refund rate uses refunded GMV over original GMV.')
    require(not has('daily|by date|each day|by day',s) or has('forecast[s]?|next four weeks|next month|projections?',s),
            'Daily values are available for forecasts. Use launch weeks to break down historical performance.')
    require(not has('today|last week|month to date|year to date|this year|this month|last quarter|(?:january|february|march|april|may|june|july|august|september|october|november|december)',s),
            'Ask for a launch week, IST hour or the four-week outlook. Arbitrary calendar slices are unsupported.')
    bound=bool(sc.city or sc.wk or sc.hr or sc.store_id or sc.dt)
    metric=next((k for k,p in MEASURES.items() if has(p,s)), '')
    if has('variable contribution|variable margin|variable cm',s):metric='vc'
    if has('loses|lost|losing|losses|lose',s) and has('per (?:night |day )?order',s):metric='cm_order'
    if has('cost breakdown|breakdown of costs|operating costs|all costs',s) or (
            has('riders?|packaging',s) and has('fixed|packaging',s) and has('riders?|fixed',s)):
        metric='costs'
    if has('gmv and net gmv|net gmv and gmv|gross and net gmv',s):metric='sales'
    if has('gmv and (?:aov|orders)|aov and (?:gmv|orders)|orders and (?:aov|gmv)|orders and margin|orders and (?:total )?cm|revenue and profit',s):
        raise Stop('clarify','Which measure should I lead with? Ask for one measure at a time to keep the denominator clear.')
    if 'by experiment group' in s:s=s.replace('by experiment group','by group')
    if has('paid orders|free orders|paid deliveries|free deliveries',s) and not has('all paid|all free',s):
        raise Stop('clarify','Do you mean orders in the control or free-delivery assignment group, or a future fee policy?')
    if has('significant|statistical significance',s) and not metric and not has('lift|conversion|order frequency|spillover',s):
        raise Stop('clarify','Which experimental outcome should I test? Try night order lift or variable contribution.')
    follow=bool(previous and (re.match(r'^(and |also |what about |how about |now |same |instead |then |just |only |there\b|for |in |by |at |compare (?:it|that)|switch |make (?:it|that) )',s)
                or has('same scope|instead|there|that city|those orders|those customers',s)
                or (not metric and (timing.windows or ('timefilter' in s and len(s.split())<=8)))
                or (not metric and (bound or sc.period!='All' or sc.arm) and len(s.split())<=3)))
    prev=previous if follow else None
    if prev and prev.intent=='official':
        mapping={'2':('net_gmv','All'),'4':('aov','All'),'5':('on_time_pct','All'),
                 '6':('cm_order','All'),'7':('cm_order','Night'),'8':('repeat_pct','Night'),'9':('refund_pct','All')}
        require(prev.metric in mapping,'Official answers have a fixed scope. Ask a new question with a measure and filters.', 'clarify')
        key,band=mapping[prev.metric]
        prev=Plan('observed',key,Scope(period=band),group='period' if previous.metric in '4569' else '')
    if prev:
        old=prev.scope
        sc=Scope(sc.city or (() if sc.store_id or has('all cities|network|nationwide',s) else old.city),
                 sc.period if sc.period!='All' or both or has('all hours|both periods',s) else old.period,
                 sc.hr or (() if sc.period!='All' or both or 'all hours' in s else old.hr),
                 sc.wk or (() if sc.dt or 'all weeks' in s else old.wk),
                 sc.arm or (() if 'both groups' in s else old.arm),
                 sc.store_id or (() if sc.city or 'all stores' in s else old.store_id),
                 sc.dt or (() if sc.wk or 'all weeks' in s else old.dt))
        bound=bool(sc.city or sc.wk or sc.hr or sc.store_id or sc.dt)
        require(sc.hours, 'The selected hour falls outside the previous period. Specify a new period.', 'clarify')
        if prev.intent=='simulate' and re.fullmatch(r'(?:and |how about |what about |instead |make it )?(\d+(?:\.\d+)?)\s*(?:%|percent)(?: instead)?',s):
            require(len(prev.changes)==1 and prev.changes[0][0]!='fee' and prev.changes[0][1]!=0,
                    'Which lever and direction should change?', 'clarify')
            k,v=prev.changes[0]
            new=float(re.search(r'\d+(?:\.\d+)?',s)[0])*(1 if v>0 else -1)
            require(abs(new)<=100 and not (k=='demand' and new<=-100))
            return replace(prev,changes=((k,new),),follow=True)
    if has('16 weeks|sixteen weeks|full release|full dataset|all time|after cleaning|cleaned delivered',s):
        require(not bound and not sc.arm and sc.period=='All' and metric=='orders')
        return Plan('official','1')
    if has('utc|duplicate[s]?|cleaning|audit|data quality|deduplication|deduplicate|test orders|test records|cancelled|timezone|time zone|city spelling[s]?|orphan refund[s]?|raw rows|cleaned|pre launch orders',s):
        if not bound and not sc.arm and has('timezone|time zone|utc',s) and has('changed|misclassified|misclassification',s):
            return Plan('audit','time.all.band')
        require(not bound and sc.period=='All' and not sc.arm,'Cleaning counts cover the full release.')
        if 'utc' in s and not has('convert|conversion|misclassified|why',s): return Plan('official','11')
        if 'duplicate' in s and not has('exact|distinct|ids|how did|why|differ|identical|variant',s): return Plan('official','10')
        if 'duplicate' in s and has('differ|variant',s):return Plan('audit','variant')
        if 'duplicate' in s and has('ids|distinct',s):return Plan('audit','repeated')
        for key,words in [('exact','exact|identical'),('repeated','duplicate|distinct'),('time.all.band','timezone|time zone|utc'),
                          ('alias.total','city spelling[s]?'),('refund.orphan','orphan')]:
            if has(words,s):return Plan('audit',key)
        key=next((k for k in ['test','cancelled','pre','raw','refund'] if k in s),'clean')
        return Plan('audit',key)
    require(not has('pre launch|before launch|prior to launch',s) or has('buyers|adopters|cohort[s]?',s))
    decision=business_decision(s,sc,both)
    if decision:return decision
    gap=has('break even|breakeven|additional orders|cover (?:the )?(?:fixed|store) costs',s)
    paid=has('all paid|everyone pays|everybody pays|all pay|paid (?:delivery )?for (?:all|everyone)|universal paid|every(?:one|body) paid|charge everyone|everyone to pay|everyone had to pay|no waiver|everyone has paid delivery|all users pay|all customers pay',s)
    free=has('all free|everyone gets free|free (?:delivery )?for (?:all|everyone)|universal free|free for everybody|waive (?:the )?fee for everyone',s)
    future=has(r'forecast[s]?|predict(?:ion|ed)?|projected|projection[s]?|next month|next four weeks|next 4 weeks|outlook|policy|policies|scenarios|expected|future|holdout|backtest|wape|rmse|mae|next 28 days|fee mix',s) or paid or free
    sim=has('what if|simulate|simulation|what happens if|suppose|if we',s) or (bool(re.search(r'\d+ *(?:%|percent)',s)) and has('demand|rider|fixed|aov|volume|increase|fall|drop',s))
    if sim and not (paid or free):
        require(not has('packaging|discounts?|refunds?|fuel|salary|marketing|tax|commission|basket mix|elasticity',s),
                'Only demand, rider cost, fixed cost, AOV and fee changes are supported.')
        require(not future and not both and not has('packaging|discounts?|refunds?',s),
                'The simulator supports observed demand, AOV, rider costs, fixed costs and fee changes. Model policy scenarios separately.')
        change=adjustments(text)
        if prev and prev.intent=='simulate' and has('also|and|plus',s):
            change=tuple(sorted(dict(prev.changes+change).items()))
        if sc.period=='All' and not sc.hr and not has('all hours|both periods',s):sc=sc._replace(period='Night')
        return Plan('simulate','simulated',sc,changes=change,follow=follow)
    if future or (prev and prev.intent in ('forecast','accuracy')):
        require(not has('cities|by city|by store|per store|by hour|hourly|weekly accuracy|next quarter|year|months',s),
                'Choose one forecast city or the whole network over four weeks.')
        require(not (sc.hr or sc.wk or sc.store_id or both or sc.period=='Day' or len(sc.city)>1)
                and not has('next week|next day|next 2|next 3|next 5|next 6|next year|next 8|90 days',s),
                'Forecasts cover four full weeks of nights for the network or one city. Use the weekly table for individual forecast weeks.')
        require(not (paid and free) and not re.search(r'\d+ *(?:%|percent)',s),'Ask for a single fee policy or compare policies without custom changes.', 'clarify')
        require(not sc.arm or paid or free or has('policy|policies|scenarios',s),'Choose the existing fee mix, all paid or all free.', 'clarify')
        fs=Scope(city=sc.city,period='Night')
        if has('reliable|reliability|accuracy|accurate|validation|model[s]?|error|backtest|holdout|wape|mae|rmse|bias',s) or (prev and prev.intent=='accuracy' and not future):
            require(not paid and not free,'Backtesting covers the historical fee mix only.')
            return Plan('accuracy','wape',fs,follow=follow)
        policy='All paid' if paid else 'All free' if free else (prev.policy if prev and 'mix' not in s else 'Existing mix')
        key='gap_per_store_night' if gap else {'vc':'variable_contribution','cm':'total_cm','cm_order':'cm_per_order',
             'fixed':'fixed_cost','orders':'orders','fees':'fee_revenue'}.get(metric)
        if paid or free or has('policy|policies|scenarios',s):
            key='total_cm' if not key or key=='fee_revenue' else key
        require(key or not metric,'Available projections cover night orders, contribution, fees, scheduled costs and break-even.')
        return Plan('forecast',key or (prev.metric if prev and prev.intent=='forecast' else 'orders'),fs,
                    'policy' if has('policies|scenarios|compare policy',s) else '',policy=policy,follow=follow)
    if has('habit[s]?|novelty|lasting|fade[d]?|wear off|persistence|decay|sustained',s):
        require(not bound,'The early versus late comparison uses the full experiment.')
        return Plan('habit','lift_pct')
    if has('experiment|fee waiver|free delivery|significant|confidence interval',s) and has('weekly|by city|by store|hourly|by week',s):
        raise Stop('unsupported','Choose a single published launch week or city for the experiment.')
    if has('confidence interval|p value|significant',s) and not has('effect|experiment|treatment|lift|free delivery|waiver|spillover|significant difference|assigned',s) and not (prev and prev.intent=='experiment'):
        raise Stop('clarify','Which experimental contrast needs an interval? Try fee-waiver lift or daytime spillover.')
    if has('spillover|spill over|experiment|randomized|relative lift|lift|confidence interval|significant|p value|treatment effect|fee waiver|causal|caused|cause|impact of free delivery|effect of free delivery|did free delivery|does free delivery|waiving|assigned user[s]?|assigned customer[s]?',s) or (prev and prev.intent=='experiment'):
        require(not has('launching nights|launching night|night launch|night service|launch cause|night access',s),
                'Both groups had night access. Only the fee waiver was randomized, so the launch effect is unidentified.')
        require(not sc.store_id and not sc.hr and len(sc.city)<=1 and len(sc.wk)<=1 and not (sc.wk and sc.city),
                'Experiment estimates support the full study, one city or one launch week.')
        day=sc.period=='Day' or has('spillover|spill over',s)
        key={'repeat_pct':'conditional_repeat' if has('buyer[s]?|conditional',s) else 'repeat',
             'vc':'total_vc' if has('all hours|total|overall',s) else ('day_vc' if day else 'night_vc'),
             'aov':'aov','cm':'allocated_cm','cm_order':'cm_per_order','gmv':'night_gmv',
             'on_time_pct':'on_time','refund_pct':'refund_rate','fees':'night_fees'}.get(metric)
        if 'conversion' in s:key='conversion'
        elif has('lift|spillover|spill over',s) and key=='night_fees':key=None
        if metric=='fees' and 'waiver' in s and 'revenue' not in s:key=None
        require(metric not in ('riders','packaging','fixed','discounts','net_gmv','refunds','costs','sales') and
                (not day or key in (None,'day_vc')),'That experimental contrast is unavailable.')
        return Plan('experiment',key or ('day_orders' if day else prev.metric if prev and prev.intent=='experiment' and not metric else 'night_frequency'),Scope(city=sc.city,wk=sc.wk),follow=follow)
    if (both and has('people|users?|customers?|buyers?|also|buy more|order more',s)) or has('night adopters?|cohort[s]?|cross selling|cannibali[sz]ation|adjusted association|early adopters?|customer behavio[u]?r',s):
        require(not bound and not sc.arm,'Customer cohorts use the complete assignment roster.')
        require(metric in ('','repeat_pct','orders','cm','vc','gmv','aov','customers'),'That measure was not published for these cohorts.')
        window='late' if has('early|subsequent|later|temporal',s) else 'pre' if has('before launch|pre launch',s) else 'post'
        return Plan('cohort',{'repeat_pct':'repeat','cm':'contribution','vc':'contribution','gmv':'gmv','aov':'aov'}.get(metric,
                    'conversion' if 'conversion' in s else 'day_orders'),group=window)
    if gap:
        require(sc.whole_nights and not both, 'Break-even needs complete night schedules. Remove hour, day and assignment filters.')
        require(not has('by city|by store|each city|each store|weekly',s),'Choose one market, store or launch week at a time for break-even.')
        return Plan('break_even','additional_orders',sc._replace(period='Night'),follow=follow)
    if prev and not metric and prev.intent in ('simulate','break_even'):
        require(prev.intent!='break_even' or sc.whole_nights)
        return replace(prev,scope=sc,follow=True)
    if has('prioritise|prioritize|focus on|fix first',s):
        require('cit' in s and sc.whole_nights and not both,'Prioritisation ranks cities by total night loss. Ask for a city comparison.')
        return Plan('priority','cm',sc._replace(period='Night'),'city',True)
    if has('share|fraction|proportion|percentage of|percent of',s) and sc.period=='Night' and metric in ('orders','share'):
        metric='share'
    if metric=='share':
        require(sc.period=='Night' and not sc.hr,'Specify night share of all delivered orders.', 'clarify')
        sc=sc._replace(period='All')
    if has('average|mean',s) and metric in ('orders','gmv','riders','fixed','cm','packaging','vc','fees') and not has('per (?:day |night )?(?:order|delivery)',s):
        raise Stop('clarify','Which average do you need? Try AOV or contribution margin per order.')
    require(not has('per store night|per user|per customer|per week per|per store per|per hour per',s),
            'That denominator is unavailable. Ask for a breakdown by store, week or hour.')
    group=''
    windows=timing.windows
    if not windows and prev and prev.windows and not timing.weeks and not timing.dates and prev.scope.wk==sc.wk:
        windows=prev.windows
    if windows:group='wk' if all(len(w)==1 for w in windows) else 'window'
    elif both: group='period'
    elif constraints.city_group or (prev and prev.group=='city' and not constraints.scope.city and len(sc.city)>1) or (not constraints.excluded and has('cities|by city|which city|city wise|city comparison|each city|per city|across city|rank city|city ranking|city has|city lost|top city|worst city|best city|city by|city level|city with',s)): group='city'
    elif len(sc.store_id)>1 or has('stores|by store|which store|per store|each store|store comparison|store wise|store level|worst store|best store|top store|store by|store with',s): group='store_id'
    elif has('weekly|by week|each week|over time|week by week|which week|trend[s]?',s) and 'hour' not in s: group='wk'
    elif timing.compare_hour or has('hourly|by hour|each hour|which hour|peak hour|busiest hour|hour by hour',s):group='hr'
    elif len(sc.arm)>1 or has('by arm|by group|by experiment group',s):group='arm'
    elif prev and prev.intent in ('observed','priority') and prev.group and prev.group!='window':
        if (prev.group=='period' and sc.period=='All') or (prev.group!='period' and not getattr(sc,prev.group)):
            group=prev.group
    if not metric and prev and prev.intent in ('observed','priority'):metric=prev.metric
    if not metric and sc.hr and has('what happened|activity|business|anything|shut down|shutdown|open|closed',s):
        metric='orders'
    if not metric and has('busiest|peak|most popular',s): metric='orders'
    if not metric and hint in MEASURES:metric=hint
    if has('compare|vs|versus',s) and not group:require(False,'Which cities, periods or groups should I compare?', 'clarify')
    require(metric,AMBIGUOUS,'clarify')
    per=has('per (?:day |night )?(?:order|delivery)',s)
    require(not per or metric in ('aov','cm_order','vc','riders','packaging','fixed','fees'),
            'That per-order measure is unavailable.')
    if per and metric in ('vc','riders','packaging','fixed','fees'):metric+='_order'
    ascending=has('worst|least|lowest|biggest loss|largest loss|most negative|smallest|lost the most|loses (?:the )?most|highest loss|losing the most',s)
    return Plan('observed',metric,sc,group,ascending or bool(prev and prev.ascending),follow=follow,windows=windows)


def business_decision(s,sc,both):
    """Decision questions need multiple evidence fields, not a best matching KPI."""
    close=has('shut|shutdown|close|closing|end|stop|exit|discontinue|suspend|scrap|abandon',s)
    loss=has('bleeding|loss|losses|losing|lose|loses|lost|negative|in the red|worst|loss making|unprofitable',s)
    profit=loss or has('profit|profitable|profitability|margin|cm|contribution',s)
    waiver=has('waiver|free delivery|waive|free shipping|zero fee',s)
    future=has('forecast|prediction|outlook|next month|projected|next four weeks',s)
    if future and profit and has('uncertain|uncertainty|certain|sure|likely|confident|confidence|probability|risk|chance|odds|interval|range|bounds',s):
        require(not both and sc.period!='Day' and not sc.arm and len(sc.city)<=1 and
                not has('paid|free|universal|policy change',s),'Loss uncertainty is available for the existing night fee mix only.')
        return Plan('decision','risk',Scope(city=sc.city,period='Night'))
    if waiver and has('permanent|permanently|forever|continue|keep|retain|extend|sustain|roll out|long term',s):
        require(not sc.city and sc.period=='All' and not has('control only|only treatment|only free',s),
                'The policy recommendation compares the full randomized population.')
        return Plan('decision','waiver')
    if sc.hr and has('what happened|open|closed|shut down|shutdown|store closing|anything happen',s):
        return Plan('decision','quiet',sc)
    if has('what if|simulate|suppose',s) and not close:return None
    metric=''
    if close and has('night|nights|overnight|nighttime',s):metric='shutdown'
    if loss and has('city|cities',s) and has('per order|per delivery|per night order|per night delivery',s) and has('total|also|both|and which|and is|overall',s):
        metric='loss_rank'
    if loss and has('fees?|charging|charge|collecting',s) and has('why|despite|how|even though|when|still|yet',s):
        metric='fees_bridge'
    if metric:
        require(not future and sc.period!='Day' and not both and not sc.arm and not sc.hr and not sc.store_id
                and not (sc.city and metric!='fees_bridge'),'Use a complete observed night scope for this decision.')
        return Plan('decision',metric,sc._replace(period='Night'),'city' if metric=='loss_rank' else '')
