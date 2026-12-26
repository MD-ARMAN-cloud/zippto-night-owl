"""Streamlit Community Cloud entry point."""
import streamlit as st

from dashboard.config import HERE, Scope, ARMS, PAGES, WEEKS, week_label
from dashboard.data_access import options
from dashboard.formatting import brand, page_header
from dashboard.metrics import total
from dashboard.pages import RENDER, common_footer, network_finding

st.set_page_config(page_title='Zippto Night Owl',page_icon=':material/nightlight:',layout='wide',
                   initial_sidebar_state='auto')
st.html((HERE/'style.css').read_text(encoding='utf8'))


def reset():
    for key in ('city','store_id','arm','hr','wk'):
        st.session_state[key]=[]
    st.session_state.band='All'
    for key in ('drill_city','drill_store','drill_date'):
        st.session_state.pop(key,None)


def choose(key,label,choices,fmt=str,disabled=False):
    values=st.multiselect(label,choices,key=key,format_func=fmt,placeholder='All',
                          disabled=disabled,select_all=True)
    return tuple(sorted(values)) if len(values)<len(choices) else ()


with st.sidebar:
    brand()
    page=st.radio('Navigation',PAGES,key='nav',label_visibility='collapsed')
    paused=page in PAGES[4:]
    st.html('<div class="sideTitle">GLOBAL FILTERS<b>'+('PAUSED' if paused else 'IST')+'</b></div>')
    st.button('Reset filters',on_click=reset,icon=':material/restart_alt:',width='stretch',key='reset')
    if paused:
        st.caption('The full study stays intact. Your selections resume on the other pages.')
    stores=options()
    band=st.radio('Hour band',['All','Night','Day'],key='band',horizontal=True,disabled=paused)
    cities=choose('city','City',sorted(stores.city.unique()),disabled=paused)
    weeks=choose('wk','Week',WEEKS,week_label,paused)
    hours=choose('hr','IST hour',range(24),lambda h:f'{h:02d}:00',paused)
    groups=choose('arm','Experiment group',list(ARMS),ARMS.get,paused)
    chosen=choose('store_id','Store',sorted(stores.store_id.unique()),disabled=paused)
    if not paused:
        st.caption('Empty selections include all values. Filters intersect across dimensions.')
scope=Scope(cities,band,hours,weeks,groups,chosen)
row=None if paused else total(scope)
page_header(page,scope,None if paused else row.orders,network_finding() if page==PAGES[0] else '')
if not paused and not row.orders:
    st.info('No delivered orders match this selection. Try another hour or clear the filters. '
            'Rates without a denominator are unavailable.')
if not paused and (scope.hr or scope.arm) and band!='Day':
    st.caption('Partial scope · Order-level fixed shares are preserved. Idle nights have no hour or assignment.')
RENDER[page](scope,row)
if not paused:
    common_footer(scope,row)
