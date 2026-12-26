"""Presentation utilities. Only labels from configuration or allowlisted data enter HTML."""
from html import escape
from urllib.parse import quote
import pandas as pd
import streamlit as st
from .config import GREEN, RED, TEAL, INDIGO, PERIOD, RELEASE_PERIOD, FORECAST_PERIOD, PAGES, ARMS
from .data_access import csv_bytes

PATHS={
 'grid':'M3 3h7v7H3z M14 3h7v7h-7z M3 14h7v7H3z M14 14h7v7h-7z',
 'moon':'M20 15A9 9 0 0 1 9 3a9 9 0 1 0 11 12Z M17 3v6m-3-3h6',
 'bars':'M3 20h18M6 16v-5m6 5V4m6 12V8',
 'store':'M3 10l2-6h14l2 6a3 3 0 0 1-6 0 3 3 0 0 1-6 0 3 3 0 0 1-6 0 M5 13v7h14v-7M10 20v-5h4v5',
 'lab':'M9 3h6m-5 0v6L4 19q-1 2 2 2h12q3 0 2-2L14 9V3M8 14h8',
 'shield':'M12 2l8 3v6q0 7-8 11-8-4-8-11V5zM9 12l2 2 4-5',
 'forecast':'M3 3v18h18M6 15l5-6 3 3 7-8m-6 0h6v6',
 'chat':'M5 3h14a2 2 0 0 1 2 2v10a2 2 0 0 1-2 2H9l-6 4V5a2 2 0 0 1 2-2M7 8h10M7 12h6',
 'calendar':'M4 5h16v16H4zM8 3v4m8-4v4M4 10h16M8 14h1m3 0h1m3 0h1M8 17h1m3 0h1',
 'bag':'M4 8h16l1 13H3z M8 10V7a4 4 0 0 1 8 0v3',
 'rupee':'M6 4h13M6 9h13M8 4c9 0 9 10 0 10H6l8 7',
 'cart':'M2 4h3l3 12h11l3-8H6M9 20h.1M18 20h.1',
 'trend':'M3 18l6-7 4 3 8-9m-6 0h6v6',
 'repeat':'M4 11V9a4 4 0 0 1 4-4h12l-3-3m3 3-3 3M20 13v2a4 4 0 0 1-4 4H4l3 3m-3-3 3-3',
 'clock':'M21 12a9 9 0 1 1-18 0 9 9 0 1 1 18 0 M12 7v5l4 2',
 'focus':'M4 9V4h5m6 0h5v5M4 15v5h5m6 0h5v-5M9 12h6',
}
LOGO="""<svg viewBox="0 0 52 52" width="47" height="47" aria-hidden="true">
<path fill="#49dac9" d="M3 6l14 6q9-4 18 0L49 6l-3 16q0 20-20 26Q6 42 6 22z"/>
<path fill="#101f39" d="M8 15q9-4 18 5 9-9 18-5v10a10 10 0 0 1-18 6 10 10 0 0 1-18-6z"/>
<g fill="white"><circle cx="17" cy="24" r="6"/><circle cx="35" cy="24" r="6"/></g>
<g fill="#101f39"><circle cx="18" cy="24" r="3"/><circle cx="34" cy="24" r="3"/></g>
<path d="M22 33h8l-4 6Z" fill="#ffbb58"/></svg>"""


def icon(key, color='currentColor', size=17):
    return (f'<svg xmlns="http://www.w3.org/2000/svg" width="{size}" height="{size}" viewBox="0 0 24 24" '
            f'fill="none" stroke="{color}" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round">'
            f'<path d="{PATHS[key]}"/></svg>')


def artwork(svg,cls):
    return f'<span class="{cls}" aria-hidden="true" style="background-image:url(data:image/svg+xml,{quote(svg,safe="")})"></span>'


def brand():
    rules=''
    for n,key in enumerate(list(PATHS)[:len(PAGES)],1):
        url=quote(icon(key,'#b8d1e9',18))
        rules+=f'.st-key-nav [role="radiogroup"]>div:nth-child({n}) label:before{{background-image:url("data:image/svg+xml,{url}")}}'
    logo=artwork(LOGO.replace('<svg ','<svg xmlns="http://www.w3.org/2000/svg" '),'owl')
    st.html(f'<style>{rules}</style><div class="brand">{logo}<div>Zippto Night Owl'
            '<small>BUSINESS INTELLIGENCE</small></div></div>')


def num(x,digits=0):
    if pd.isna(x):
        return '—'
    text=f'{abs(x):.{digits}f}'
    whole,_,tail=text.partition('.')
    lead=whole[:-3]
    pairs=[]
    while lead:
        pairs.insert(0,lead[-2:])
        lead=lead[:-2]
    return ('−' if x<0 else '')+','.join(pairs+[whole[-3:]])+('.'+tail if tail else '')


def money(x,compact=False):
    if pd.isna(x):
        return '—'
    sign='−' if x<0 else ''
    for threshold,label in ((1e7,' Cr'),(1e5,' L')):
        if compact and abs(x)>=threshold:
            return sign+'₹'+num(abs(x)/threshold,2)+label
    return sign+'₹'+num(abs(x),2)


def pct(x):
    return '—' if pd.isna(x) else num(x,2)+'%'


def tone(value):
    return 'loss' if value<0 else 'gain' if value>0 else ''


def page_header(page, scope, amount,network=''):
    active=[]
    for key,prefix,fmt in [('city','',str),('hr','',lambda h:f'{h:02}:00'),
                           ('wk','',lambda w:f'W{w}'),('arm','',ARMS.get),('store_id','',str)]:
        selected=getattr(scope,key)
        if selected:
            active.append(prefix+', '.join(map(fmt,selected)))
    if scope.period!='All':
        active.insert(0,scope.period)
    summary='  /  '.join(active) or 'All post-launch orders'
    own=page in PAGES[4:]
    if own:
        summary='Full assignment population' if page==PAGES[4] else 'Full release · 16 weeks'
        amount='Global filters paused'
    else:
        amount=num(amount)+' delivered'
    period=RELEASE_PERIOD if page==PAGES[5] else PERIOD
    if page==PAGES[6]:
        summary='Independent forecast controls · Customer analysis stays network-wide'
        period=FORECAST_PERIOD
    if page==PAGES[7]:
        summary='Use city, store, launch week, hour or group in your question'
        period='Scope shown per answer'
    st.html(f"""<div class="mast"><div><div class="mobile-brand">Zippto Night Owl</div><h1>{page}</h1><div class="subtitle">Late-night delivery economics and customer behaviour</div></div>
      <div class="dates">{artwork(icon('calendar',TEAL),'glyph')}{period} · IST</div></div>
      {network}
      <div class="scope"><span class="dot"></span><b>{amount}</b><span class="rule"></span>
      <span>{'Selected KPIs · ' if network else ''}<span>{escape(summary)}</span></span></div>""")


def sparkline(values,color):
    valid=[float(v) for v in values if pd.notna(v)]
    if len(valid)<2:
        return ''
    lo,hi=min(valid),max(valid)
    paths=[]
    start=True
    for i,v in enumerate(values):
        if pd.isna(v):
            start=True
            continue
        y=13 if hi==lo else 23-20*(v-lo)/(hi-lo)
        paths.append(('M' if start else 'L')+f'{2+112*i/(len(values)-1):.1f} {y:.1f}')
        start=False
    svg = (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 116 26" preserveAspectRatio="none">'
            f'<path d="{" ".join(paths)}" fill="none" stroke="{color}" stroke-width="2" '
            'stroke-linejoin="round" vector-effect="non-scaling-stroke"/></svg>')
    return artwork(svg,'spark')


def cards(items):
    parts=[]
    for label,value,foot,*opt in items:
        cls=opt[0] if opt else ''
        hint=escape(str(opt[1] if len(opt)>1 else value),quote=True)
        top=artwork(icon(opt[2],TEAL),'glyph') if len(opt)>2 else ''
        line=opt[3] if len(opt)>3 else ''
        parts.append(f'<div class="kpi" title="{hint}"><div class="kname">{top}{label}</div>'
                     f'<strong class="{cls}">{value}</strong>{line}<div class="kfoot">{foot}</div></div>')
    st.html(f'<div class="cards c{len(parts)}">{"".join(parts)}</div>')


def lead_cards(row,weekly):
    specs=[('Orders','orders','Delivered','bag',num),('GMV','gmv','Before refunds','rupee',lambda v:money(v,True)),
           ('AOV','aov','Per delivery','cart',money),('CM / order','cm_order','Fully allocated','trend',money),
           ('Repeat rate','repeat_pct','Among buyers','repeat',pct),('On time','on_time_pct','Within promise','clock',pct)]
    items=[]
    for i,(label,k,foot,symbol,fn) in enumerate(specs):
        cls=tone(row[k]) if k=='cm_order' else ''
        color={'loss':RED,'gain':GREEN}.get(cls,[TEAL,INDIGO][i%2])
        hint=(money(row[k]) if k=='gmv' else fn(row[k]))+' · Line shows selected weeks'
        items.append((label,fn(row[k]),foot,cls,hint,symbol,sparkline(weekly[k].tolist(),color)))
    cards(items)


def note(title,body,kind='teal'):
    st.html(f'<div class="note {kind}"><b>{title}</b><span>{body}</span></div>')


def heading(title,sub=''):
    st.html(f'<div class="chart-title">{title}</div>'+ (f'<div class="caption">{sub}</div>' if sub else ''))


def download(df,stem,label='Download CSV'):
    st.download_button(label,csv_bytes(df),stem+'.csv','text/csv',key='csv_'+stem,on_click='ignore',
                       icon=':material/download:')


def grid(df,stem=None,height='auto'):
    labels={'dt':'Date','hr':'IST hour','wk':'Week','city':'City','store_id':'Store','orders':'Orders',
            'gmv':'GMV','net_gmv':'Net GMV','aov':'AOV','vc':'Variable CM','cm':'CM','cm_order':'CM / order',
            'on_time_pct':'On time %','refund_pct':'Refund %','repeat_pct':'Repeat %','n_control':'Control n',
            'n_treatment':'Free n','control':'Control','treatment':'Free delivery','difference':'Difference',
            'ci_low':'95% low','ci_high':'95% high','p_holm':'Holm p','loss_inr':'Loss','share_pct':'Share %'}
    shown=df.copy()
    for col in ('gmv','net_gmv','vc','aov','cm','cm_order','loss_inr','CM (₹)','CM / order (₹)'):
        if col in shown:
            shown[col]=shown[col].map(money)
    for col in ('p_value','p_holm','interaction_p_holm'):
        if col in shown:
            shown[col]=shown[col].map(lambda x:'—' if pd.isna(x) else f'{x:.3e}')
    st.dataframe(shown.rename(columns=labels),hide_index=True,width='stretch',height=height)
    if stem:
        download(df,stem)
