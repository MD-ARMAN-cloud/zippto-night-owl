"""Closed-world checks on recognized instructions. No free text becomes a query predicate."""
from dataclasses import dataclass
import re
from dashboard.config import Scope, WEEKS, ARMS, START, END
from dashboard.data_access import options
from .guardrails import Stop, require
from .temporal import Timing

ALIASES={'Bengaluru':'bengaluru|bangalore|blr|bengalore', 'Mumbai':'mumbai|bombay|bom',
         'Gurugram':'gurugram|gurgaon|ggn', 'Hyderabad':'hyderabad|hyd'}
LOCATION='Use Bengaluru, Gurugram, Hyderabad or Mumbai and an existing store code.'
NEGATE='I can exclude named cities from an observed total. Other exclusions or negated changes need a positive, explicit scope.'
CLARIFY='Choose one supported breakdown or comparison at a time.'


def match(words,s):
    return bool(re.search(r'\b(?:'+words+r')\b',s))


def city_list(s):
    return tuple(c for c,aliases in ALIASES.items() if match(aliases,s))


@dataclass(frozen=True)
class Constraints:
    scope: Scope
    both: bool
    timing: Timing
    excluded: tuple
    city_group: bool

    def validate(self,p,text):
        # Reconcile the complete plan with explicit constraints before dispatch.
        sc=p.scope
        for key in ('city','store_id','wk','hr','dt'):
            asked=getattr(self.scope,key)
            require(not asked or getattr(sc,key)==asked,
                    f'This analysis cannot retain the requested {key} filter. Choose a different analysis.')
        if self.scope.arm and sc.arm!=self.scope.arm:
            require(p.intent in ('experiment','habit') or p.metric=='waiver' or
                    (p.intent=='forecast' and (p.policy=='All free' or p.group=='policy')),
                    'That operation cannot keep the assignment filter.')
        if self.scope.period!='All' and self.scope.period!=sc.period:
            require(p.intent in ('cohort','experiment','habit','audit','official') or p.metric=='share',
                    'The requested period is incompatible with this measure.')
        require(not self.both or p.group=='period' or p.intent in ('cohort','audit','experiment'),CLARIFY,'clarify')
        if self.timing.windows:
            expected='wk' if all(len(w)==1 for w in self.timing.windows) else 'window'
            require(p.group==expected and p.windows==self.timing.windows,CLARIFY,'clarify')
        if self.timing.compare_hour:require(p.group=='hr',CLARIFY,'clarify')
        if self.excluded:
            require(p.intent in ('observed','simulate','break_even') and not set(self.excluded)&set(sc.city),NEGATE)
        require(sc.period in ('Day','Night','All') and set(sc.wk)<=set(WEEKS) and set(sc.hr)<=set(range(24))
                and set(sc.arm)<=set(ARMS) and set(sc.city)<=set(ALIASES))
        require(sc.hours and len(sc.hours)==(len(sc.hr) if sc.hr else len(sc.hours)),
                'Use whole hours within the requested day or night period.','clarify')
        if sc.dt:
            require(p.intent=='observed' and p.metric not in ('customers','repeat_pct') and not sc.wk,
                    'Partial weeks support delivery and financial totals only. Buyer frequencies require complete launch weeks.')
            require(all(START.isoformat()<=v<=END.isoformat() for v in sc.dt))
        if sc.store_id:
            known=options().set_index('store_id').city.to_dict()
            require(all(st in known and (not sc.city or known[st] in sc.city) for st in sc.store_id),LOCATION)
        if p.intent=='observed':
            requested=[key for key,yes in [
                ('city',self.city_group),('store_id',len(self.scope.store_id)>1 or match('by store|per store|each store|store level',text)),
                ('wk',match('weekly',text)),('hr',match('hourly|by hour|each hour',text)),
                ('arm',len(self.scope.arm)>1 or match('by group|by arm|by experiment group',text)),
                ('period',self.both)] if yes]
            require(all(p.group==key for key in requested),CLARIFY,'clarify')
        if p.intent=='simulate':
            require(not (self.city_group or self.both or self.timing.windows or match('by store|weekly|hourly|by arm|by group',text)),CLARIFY,'clarify')
            require(len(set(k for k,_ in p.changes))==len(p.changes))
        if p.intent in ('experiment','habit','cohort','forecast','accuracy','decision','break_even'):
            require(not self.city_group or p.metric=='loss_rank',CLARIFY,'clarify')
        if p.intent=='experiment' and self.scope.arm==('control',):
            require(match('lift|effect|comparison|experiment',text),'Ask for an explicit comparison of both assigned groups.')
        return p


def extract(s,time):
    # Resolve modifiers before location cues. "In between" introduces a time interval.
    s=re.sub(r'\bin (?:between|during|over) (?=(?:the )?timefilter\b)','in ',s)
    require(not match('segments?|demographics?|membership|vip|subscribers?|subsidized|unsubsidized|loyalty tier|older than|younger than|age[d]?|income bracket|postcode|zip code|neighbou?rhood|district|gender|payment channel|gst|taxes|device|platform|app version|no (?:delivery )?fees?|zero fees?|with free shipping',s),
            'That customer segment, transaction condition or attribute is unavailable. Choose a supported city, store, week, hour or assignment.')
    names='|'.join(ALIASES.values())
    require(not re.search(rf'\b(?:{names})\s+to\s+(?:{names})\b',s),
            'Origin-to-destination routes are unavailable. Compare two cities using “versus”.')
    if match('group|arm|assignment',s):
        for word in re.findall(r'\b([a-z]+) (?:group|arm|assignment)\b',s):
            require(word in {'by','experiment','control','treatment','treated','free','paid','delivery','waiver','assigned','each','per','the','both','an','for','in','vs','versus','and','or','to'},
                    'Use the control or free-delivery experiment arm.')
    require(not re.search(r'\b(?:unknown|other|new|additional|promotional|unassigned|experimental|different) (?:group|cohort|arm|segment)\b',s),
            'Use the control or free-delivery experiment arm.')
    require(not re.search(r'\b(?:'+('|'.join(ALIASES.values()))+r') (?:and|plus|vs|versus|or) (?!'+('|'.join(ALIASES.values()))+r'|day|night|orders|timefilter|gmv|aov|control|treatment|free|by|store|what|which|how)[a-z]+\b',s),LOCATION)
    store_codes=tuple(sorted({v.upper() for v in re.findall(r'\bs[a-z]{3}\d+\b',s)}))
    require(not re.search(r'\b(?:store|outlet|branch)(?: id| code)? (?:#?\d+|[a-z]{1,8}\d+)\b',s) or store_codes,LOCATION)
    require(not re.search(r'\b(?:store|outlet|branch) (?:id |code )?(?!s(?:ben|mum|hyd|gur)\d\d\b)[a-z]+\d+\b',s),LOCATION)
    require(not match('delhi|tokyo|pune|noida|chennai|kolkata|jaipur|london|nyc|paris|ahmedabad|new york|lucknow|dubai|boston|kochi|chandigarh|goa|ncr|del|calcutta|india outside',s),LOCATION)
    require(not match('pst|est|gmt|cet|local timezone|local time|non night|non daytime|non control|non treatment',s),
            'Specify a supported positive filter and use IST.')
    require(not match('weekends?|weekdays?|mondays?|tuesdays?|wednesdays?|thursdays?|fridays?|saturdays?|sundays?|morning|evening|today|yesterday|tomorrow|last month|last year|next year|next quarter',s),
            'Choose explicit dates in the observed window or an IST hour.')
    require(not re.search(r'\b(?:group|arm|assignment|variant)\s+(?!at|in|of|night|day|orders?|deliveries|for|by|timefilter|place|during|since|and|or|vs|versus|control|treatment|free|paid|on|with|volume|gmv|aov|margin|cm|repeat|lift|conversion|users?|customers?|have|had|did|that|was|compared|average|costs?|under|the|between)[a-z0-9]+\b',s),
            'Use the control or free-delivery experiment arm.')
    require(not match('test arm|third arm|untreated group|placebo|holdout group|unassigned|nonbuyers',s),
            'Only control and free-delivery assignments are available.')
    if match('orders?|deliveries|gmv|margin|demand|profitability|aov|contribution',s):
        require(not re.search(r'\b(?:broken down by|grouped by|split by|by)\s+(?!city|store|hour|arm|net|night|total|gmv|aov|orders|experiment group|group|timefilter|night|day|delivery|customer|rider|week|region|\d)[a-z]+\b',s)
                or match('what if|simulate|suppose|if we|increase|drop|rise|fell|cut|fall|grows|rises|decrease',s),
                'Use a supported breakdown by city, store, period, assignment, week or hour.')
    # Reject residual identifiers and unsupported geography following a location cue.
    for place in re.findall(r'\b(?:in|for|from|at|versus|vs) ([a-z]+)\b',s):
        if not city_list(place):
            require(place in ('a all an average at both buyers by city control customers day daytime delivered deliveries delivery each everyone '
                    'experiment first forecast four free full group hour hours ist last launch midnight month morning net next night nights nighttime '
                    'our paid post pre quarter repeat riders same store stores that the these this those today total treatment users week weeks '
                    'which wk yesterday zippto demand sales orders gmv aov variable costs fees fixed late noon growth packaging profit '
                    'profitability refunds margin cm rider customer campaign any comparison entire scheduled weekends every network timefilter '
                    'others during weekly hourly making keeping charging closing continuing ending more good loss losing overnight').split(),LOCATION)
    negative=r'except(?: for)?|excluding|exclude|outside(?: of)?|other than|apart from|without|but not|not including'
    hits=list(re.finditer(r'\b(?:'+negative+r')\b',s))
    excluded=()
    cities=city_list(s)
    if hits:
        require(len(hits)==1,NEGATE)
        head,tail=s[:hits[0].start()],s[hits[0].end():].strip()
        names='|'.join(ALIASES.values())
        listed=re.match(rf'(?:the city of )?(?:{names})\b(?:\s+(?:and\s+)?(?:{names})\b)*',tail)
        require(listed,NEGATE)
        excluded=city_list(listed[0])
        rest=tail[listed.end():].strip()
        require(not city_list(rest) and not re.match(r'and |or ',rest),NEGATE)
        chosen=city_list(head) or tuple(ALIASES)
        require(set(excluded)<=set(chosen) and set(chosen)-set(excluded),
                'Which cities should remain after the exclusion?', 'clarify')
        cities=tuple(c for c in chosen if c not in excluded)
        require(not store_codes,NEGATE)
    if match(r'not|never|no longer|don.t|doesn.t|didn.t|won.t|can.t|unlike|minus the|neither|avoid|don t',s) and not match(r'why (?:not|shouldn.t) (?:we )?(?:close|shut|end|stop|discontinue)|but not (?:'+'|'.join(ALIASES.values())+')',s):
        raise Stop('unsupported',NEGATE)
    night=match('nights?|overnight|nighttime|nocturnal',s)
    day=match('day|daytime|daylight',s) and not match('28 day|14 day|7 day|per day',s)
    period='All' if day==night else 'Night' if night else 'Day'
    arms=tuple(a for a,p in [('control','control|paid group|paid arm'),('free_delivery','treatment|treated|free delivery|free arm|free group|waiver group')] if match(p,s))
    sc=Scope(cities,period,time.hours,time.weeks,arms,store_codes,time.dates)
    require(sc.hours and (not time.hours or tuple(sc.hours)==time.hours),'Which hours within the selected period do you mean?','clarify')
    city_group=bool((len(cities)>1 and not excluded) or match('by city|across cities|each city|which city|city level|rank cities|compare cities|cities by|cities separately|(?:highest|lowest|most|least|top|best|worst) (?:[a-z]+ ){0,3}city',s))
    return Constraints(sc,day and night,time,excluded,city_group)
