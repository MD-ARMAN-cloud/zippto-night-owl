"""Interpret IST interval boundaries before normalizing punctuation."""
from dataclasses import dataclass
from datetime import date, timedelta
import re

from dashboard.config import START, END, WEEKS
from .guardrails import Stop, require

CARD = 'zero one two three four five six seven eight nine ten eleven twelve'.split()
ORD = 'zeroth first second third fourth fifth sixth seventh eighth ninth tenth'.split()
N = r'(?:\d{1,2}|' + '|'.join(CARD) + ')'
O = r'(?:\d{1,2}(?:st|nd|rd|th)|' + '|'.join(ORD) + ')'
WK = r'(?:w(?:ee)?ks?|w)\s*#?\s*'
WEEK = rf'(?:{WK}{N}|{O}\s+(?:launch\s+)?weeks?)'
REL = rf'(?:first|last|previous|final|opening|initial|latest|most recent|past)\s+(?:{N}\s+)?(?:launch\s+)?weeks?'
ATOM = rf'(?:{REL}|{WEEK})'
RANGE = r'(?:to|through|thru|until|till|[-–—])'
VERSUS = r'(?:vs\.?|versus|against|compared (?:with|to))'
MONTHS = 'january february march april may june july august september october november december'.split()
MON = '(?:' + '|'.join(MONTHS+[m[:3] for m in MONTHS]+['sept']) + ')'
DAY = r'\d{1,2}(?:st|nd|rd|th)?'
MD = rf'(?:{DAY}\s+{MON}|{MON}\s+{DAY})'
DATE = rf'(?:\d{{4}}-\d{{2}}-\d{{2}}|{MD}(?:,?\s+\d{{4}})?)'
CLOCK = r'(?:midnight|noon|\d{1,2}(?::\d\d)?(?:\s*(?:am|pm))?)'
MSG = 'Which dates, launch weeks or whole IST hours do you mean? Use W1–W8 or a precise time interval.'


@dataclass(frozen=True)
class Timing:
    text: str
    weeks: tuple = ()
    hours: tuple = ()
    dates: tuple = ()
    windows: tuple = ()
    compare_hour: bool = False


def check(ok, message=MSG):
    require(ok,message,'clarify')


def number(token):
    if token in CARD:return CARD.index(token)
    if token in ORD:return ORD.index(token)
    return int(re.match(r'\d+',token)[0])


def week_part(phrase):
    if re.fullmatch(REL,phrase):
        first=phrase.split()[0] in ('first','initial','opening')
        size=re.search(rf'\b{N}\b',phrase)
        check(size or not phrase.endswith('weeks'))
        n=number(size[0]) if size else 1
        check(n in WEEKS)
        return WEEKS[:n] if first else WEEKS[-n:]
    ident=re.search(rf'(?:{O}|{N})',phrase)
    check(ident)
    n=number(ident[0])
    if n not in WEEKS and re.fullmatch(rf'{WK}\d+',phrase):
        raise Stop('unsupported','That launch week lies outside W1–W8. Which observed week should I use?')
    check(n in WEEKS)
    return (n,)


def local_date(token,other=''):
    try:
        if '-' in token:return date.fromisoformat(token)
        month=re.search(rf'\b{MON}\b',token+' '+other)[0][:3]
        month=[m[:3] for m in MONTHS].index(month)+1
        year=re.search(r'\b\d{4}\b',token)
        return date(int(year[0]) if year else START.year,month,int(re.search(r'\d{1,2}',token)[0]))
    except (ValueError,TypeError,IndexError):
        raise Stop('clarify','Please use real calendar dates, for example 2026-10-12 through 2026-10-18.')


def clock(token, implied=''):
    token=token.strip()
    if token in ('noon','midnight'):return 12 if token=='noon' else 0
    m=re.fullmatch(r'(\d+)(?::(\d\d))?\s*(am|pm)?',token)
    check(m and m[2] in (None,'00'),'Only whole hours are available. Which IST hour boundaries should I use?')
    h=int(m[1])
    suffix=m[3] or implied
    if suffix:
        check(1<=h<=12)
        return h%12+12*(suffix=='pm')
    require(0<=h<=23,'Enter an IST hour between 00 and 23.')
    return h


def parse_time(raw):
    s=raw.lower().replace('’',"'")
    s=re.sub(r'\b([ap])\.m\.?',r'\1m',s)
    s=re.sub(r'\s+',' ',s)
    s=re.sub(r'\b('+N+r')(?= (?:am|pm)\b)',lambda m:str(number(m[0])),s)
    s=re.sub(r'\b(between|from) ('+N+r') (and|to|until) (?=\d+ (?:am|pm))',lambda m:f'{m[1]} {number(m[2])} {m[3]} ',s)
    s=re.sub(r'\b(first|opening) (and|vs|versus|through) (last|final) weeks?\b',r'\1 week \2 \3 week',s)
    s=re.sub(rf'\b((?:first|initial) {N}) (and|{VERSUS}) ((?:the )?(?:last|final) {N} weeks?)\b',
             r'\1 weeks \2 \3',s)
    s=re.sub(rf'\b(?:between|from) ({WEEK}) (?:through|to|until|till) (?:the )?({WEEK})\b',r'\1 through \2',s)
    check(not re.search(r'\b(?:week|wk)\s*\d+\s*(?:or|except|excluding|but)\b',s))
    check(not re.search(r'\b(?:last|final|first|previous|past|next|prior|coming|recent|this)(?: \w+)? (?:days?|months?|nights?|years?)\b',
                        re.sub(r'\b(?:next month|next 28 days|last month|next year|last year|last 30 days|last 7 days|next 30 days)\b','',s)))
    check(not re.search(r'\b(?:beginning|middle|start|end) of (?:this |the )?(?:year|month|week)|\b(?:winter|summer|yesterday night|lunch time|at breakfast|dinner time|at dusk)\b',s))
    check(not re.search(r'\b(?:around|approximately|roughly|about half|sometime|near|early in|late in|before or after)\b.*\b(?:weeks?|hours?|midnight|noon|am|pm|w\d+)\b',s))
    check(not re.search(r'\b(?:after lunch|after dinner|early morning|late evening|overnight shift|sunrise|dawn|dusk|lately|recently|past few days)\b',s))
    check(not re.search(r'\b(?:before|after|prior to|since|until|starting|earlier than|later than)\s+(?:the )?(?:'+ATOM+r'|'+DATE+r'|midnight|noon|\d+\s*(?:am|pm|:))',s)
          or bool(re.search(r'\b(?:to before|between|from)\b',s)))
    require(not re.search(r'\b(?:except|excluding|exclude|without|not)\s+(?:the )?(?:'+ATOM+r'|'+DATE+r'|midnight|noon|\d+)',s),
          'Excluding intervals is unsupported. Please specify the included weeks or hours.')
    weeks=hours=days=windows=()
    compare_hour=False
    date_match=re.search(rf'\b({DATE})\s*(?:{RANGE}|and)\s*({DATE}|{DAY})\b',s)
    if not date_match:
        date_match=re.search(rf'\b({DAY})\s*{RANGE}\s*({MD}(?:,?\s+\d{{4}})?)\b',s)
    single=date_match or re.search(rf'\b({DATE})\b',s)
    if single:
        a=local_date(single[1],single[2] if date_match else '')
        b=local_date(single[2],single[1]) if date_match else a
        check(START<=a<=b<=END,'Use ordered dates within 28 September–22 November 2026.')
        if (a-START).days%7==0 and (b-a).days%7==6:
            weeks=tuple(range(1+(a-START).days//7,2+(b-START).days//7))
        else:days=tuple((a+timedelta(days=i)).isoformat() for i in range((b-a).days+1))
        s=s[:single.start()]+' timefilter '+s[single.end():]
    check(not re.search(rf'\b(?:{MON}|{DATE}|\d+/\d+|20\d\d)\b',s))
    s=re.sub(r'\b(?:next (?:four|4) weeks|(?:four|4)[ -]week (?:forecast|outlook|projection))\b','next month',s)
    s=re.sub(r'\b(?:16|sixteen) weeks\b','full release',s)
    s=re.sub(r'\ball (?:8 |eight )?weeks\b','allweeks',s)
    s=re.sub(r'\bweek (?:by|to) week\b','weekly',s)
    s=re.sub(r'\b(?:by|per|each|which|every) week\b','weekly',s)
    s=re.sub(r'\b(?:launch|post-launch|post launch) (?=(?:w\d|week\s+\w+))','',s)
    s=re.sub(r'\b('+O+r')\s+(?:and|vs|versus|to|through)\s+('+O+r')\s+weeks?\b',
             lambda m:m[0].replace(m[1],m[1]+' week',1),s)
    wpat=rf'\b({ATOM})(?:\s*({RANGE}|{VERSUS}|and)\s*(?:the\s+)?({ATOM}|{N}))?\b'
    matches=list(re.finditer(wpat,s))
    if len(matches)==2 and re.fullmatch(VERSUS,s[matches[0].end():matches[1].start()].strip()):
        check(not days and not weeks)
        windows=tuple(parse_time(m[0]).weeks for m in matches)
        check(not set(windows[0])&set(windows[1]))
        weeks=tuple(sorted(windows[0]+windows[1]))
        s=s[:matches[0].start()]+' timefilter '+s[matches[-1].end():]
        matches=[]
    if matches:
        check(not days and not weeks and len(matches)==1)
        m=matches[0]
        left=week_part(m[1])
        weeks=left
        if m[3]:
            right=week_part(m[3])
            if re.fullmatch(RANGE,m[2]):
                check(len(left)==len(right)==1 and left[0]<=right[0])
                weeks=tuple(range(left[0],right[0]+1))
            else:
                check(not set(left)&set(right))
                weeks=tuple(sorted(left+right))
                if m[2]!='and' or (re.search(r'\bcompare\b',s) and not re.search(r'\b(?:cities|stores|vs|versus)\b',s)):
                    windows=(left,right)
        s=s[:m.start()]+' timefilter '+s[m.end():]
    check(not re.search(r'\b(?:weeks?|wks?|w\d+|fortnight|midweek|weeklong|first half|second half|last half|timeframe|days ago|last few days|all day long)\b',s))
    s=s.replace('allweeks','all weeks')

    # A single meridiem can be shared by both endpoints. Bare 4 to 6 has no AM/PM.
    span=re.search(rf'\b({CLOCK})\s*(?:ist\s*)?(to(?: before)?|until|through|and|[-–—]|{VERSUS})\s*({CLOCK})\b(?:\s+ist)?(?:\s+(inclusive))?',s)
    if span and re.search(r'(?:\d| )\s*(?:am|pm)\b|:|noon|midnight|ist|between|hours?',span[0]+' '+s[max(0,span.start()-10):span.start()]):
        a,join,b,inclusive=span.groups()
        a,b=a.strip(),b.strip()
        check(join!='and' or 'between' in s,'Use between for an interval, or versus for two specific hours.')
        suffix=re.search(r'(am|pm)$',b)
        if a.isdigit() and b.isdigit():
            check('hour' in s or int(a)>12 or int(b)>12 or 'ist' in s or (a.startswith('0') and b.startswith('0')))
        if b.isdigit() and re.search(r'(am|pm)$',a):check(False)
        lo=clock(a,suffix[1] if suffix and a.isdigit() else '')
        hi=clock(b)
        compare_hour=bool(re.fullmatch(VERSUS,join))
        if compare_hour:
            check(lo!=hi)
            hours=tuple(sorted((lo,hi)))
        else:
            hi=24 if hi==0 and lo>0 else hi
            check(hi<=24 and lo<hi and not (inclusive and hi==24),'Use a same-day interval with a later end time. Split cross-midnight requests.')
            hours=tuple(range(lo,hi+bool(inclusive)))
        s=s[:span.start()]+' timefilter '+s[span.end():]
    else:
        points=list(re.finditer(r'\b(?:midnight|noon|\d{1,2}(?::\d\d)?\s*(?:am|pm)|\d{1,2}:\d\d|(?:hour|hr|at) \d{1,2}(?!:|\s*(?:am|pm))|\d{1,2} ist)\b',s))
        if points:
            check(len(points)==1)
            m=points[0]
            val=re.sub(r'^(?:hour|hr|at) | ist$','',m[0])
            if re.search(r':(?!00)',val):
                raise Stop('unsupported','Only complete IST hours are available. Which whole hour should I use?')
            hours=(clock(val),)
            s=s[:m.start()]+' timefilter '+s[m.end():]
    check(not re.search(r'\b(?:am|pm|noon|midnight|hrs?|hours?)\b(?!\s*(?:vc|contribution))|\d+:\d+',re.sub(
        r'\b(?:by hour|each hour|which hour|per hour|hour by hour|peak hour|busiest hour|all hours|both hours|hourly|non-night hours)\b','',s)))
    check(not re.search(r'\b(?:between|from)\s+\d+\s*(?:and|to|-)\s*\d+|\btimefilter\s*(?:or|and|to|through|until|-)\s*(?:\d+|'+N+r')\b',s))
    if (weeks or hours or days) and re.search(r'\b(?:or maybe|or possibly|but not|up to)\b',s):check(False)
    check(not re.search(r'\btimefilter\s*[,/]\s*(?:\d+|'+N+r')\b|\b(?:after|before|since|until|by|starting|earlier than|later than) (?:the )?timefilter\b',s))
    # Keep a marker for a question consisting only of a follow-up window.
    s=re.sub(r'\s+',' ',s.replace('timefilter ist','timefilter')).strip()
    return Timing(s,weeks,hours,days,windows,compare_hour)
