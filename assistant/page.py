"""Session-local Ask Owl view. Global descriptive selectors remain paused."""
from html import escape
import os

import streamlit as st

from dashboard.data_access import csv_bytes
from dashboard.formatting import LOGO, artwork
from .engine import ask
from .evidence import scope_label
from .guardrails import LIMIT
from .visualizations import figure

STARTERS={
 'Highlights':['Why are night deliveries losing money?', 'Which city should we prioritise?',
             'Did free delivery create lasting customer habits?', 'Can we break even next month?',
             'What if rider costs fall by 15%?', 'How reliable is our forecast?'],
 'Operations':['Show hourly night orders','Compare day and night on-time rates','Rank stores by night GMV',
               'Show weekly night orders','Night refund rate by city','Mumbai night AOV in week 4'],
 'Economics':['Night contribution per order by city','What if demand grows by 30%?',
              'What if fixed costs fall by 20%?', 'What if AOV rises by 10%?',
              'What if demand rises 20% and rider costs fall 5%?', 'How many more orders to break even?'],
 'Customers & experiment':['Do night buyers order more during the day?', 'Show experiment lift',
              'What is the daytime spillover?', 'Night repeat rate','Experiment repeat among assigned users',
              'Experiment effect on night variable contribution'],
 'Forecast':['What are forecast night orders?', 'What happens if everyone pays the delivery fee?',
              'Forecast night demand in Mumbai','Compare fee policies','What if delivery is free for everyone?', 'Show forecast accuracy'],
 'Audit & official answers':['How many duplicates were removed?', 'How many raw rows are UTC?',
              'How many test orders?', 'How many exact duplicates?', 'Show Q6','Show Q12']
}


def configured(name):
    if os.getenv(name):return os.environ[name]
    try:return st.secrets.get(name,'')
    except Exception:return ''


def clear():
    st.session_state.owl_log=[]


def show(idx,question,a):
    st.html(f'<div class="owl-question">{escape(question)}</div>')
    with st.container(border=True,key=f'box_owl_{idx}'):
        if a.status!='ok':
            st.write(a.text)
            st.caption(a.mode)
            return
        st.html(f'<div class="owl-type">{escape(a.kind)}<span>{escape(a.mode)}</span></div>'
                f'<div class="owl-line">{escape(a.text)}</div>')
        st.caption(scope_label(a.plan)+' · '+a.period+' · IST')
        st.write(a.note)
        plot=figure(a)
        if plot:
            title,fig=plot
            st.markdown('**'+title+'**')
            st.plotly_chart(fig,theme=None,key='owl_plot_'+str(idx),width='stretch',
                            config={'displayModeBar':False,'responsive':True},alt=title)
        st.caption('Source · '+a.source)
        with st.expander('Evidence and methodology'):
            st.write(a.method)
            st.dataframe(a.data,hide_index=True,width='stretch')
            if a.sql:st.code(a.sql,language='sql',wrap_lines=True)
            st.download_button('Download evidence',csv_bytes(a.data),file_name='ask_owl_'+a.plan.intent+'.csv',
                               mime='text/csv',key='owl_csv_'+str(idx),on_click='ignore',icon=':material/download:')


def page(scope,row):
    state=st.session_state
    history=state.setdefault('owl_log',[])
    clock=state.setdefault('owl_quota',[])
    key,model=configured('OPENAI_API_KEY'),configured('OWL_OPENAI_MODEL')
    active=False
    if key and model:
        active=st.toggle('Use AI-assisted request interpretation',key='owl_ai',value=False,
                 help='Approved business words and coded scope fields go to OpenAI. No transcript, results or financial amounts are sent.')
    mode='AI-assisted routing enabled' if active else 'Deterministic mode'
    owl=artwork(LOGO.replace('<svg ','<svg xmlns="http://www.w3.org/2000/svg" '),'owl')
    st.html(f'<div class="owl-banner">{owl}<div><strong>What would you like to know?</strong>'
            '<div>Ask about demand, profit or a decision. Every result comes with its evidence.</div></div>'
            f'<span class="owl-mode">{mode}</span></div>')
    with st.container(key='owl_actions'):
        a,b=st.columns([2,1],vertical_alignment='bottom')
        with a:category=st.selectbox('Question ideas',list(STARTERS),key='owl_category')
        with b:st.button('Clear conversation',key='owl_clear',on_click=clear,icon=':material/restart_alt:',width='stretch')
    chosen=None
    with st.container(key='owl_ideas'):
        ideas=STARTERS[category]
        for i in range(0,len(ideas),3):
            for j,col in enumerate(st.columns(3)):
                with col:
                    if st.button(ideas[i+j],key=f'owl_idea_{category}_{i+j}',width='stretch',icon=':material/arrow_outward:'):
                        chosen=ideas[i+j]
    with st.container(key='owl_entry'):
        typed=st.chat_input('Ask about Zippto or refine the last answer…',key='owl_input',max_chars=LIMIT)
    previous=next((a.plan for _,a in reversed(history) if a.plan),None)
    if typed or chosen:
        question=typed or chosen
        with st.spinner('Checking the evidence…'):
            a=ask(question,None if chosen else previous,provider=(key,model,clock) if active else None)
        history.append(('Request withheld' if a.status=='blocked' else question,a))
        del history[:-10]
        previous=a.plan or previous
    if previous:
        st.caption('Follow-up context · '+scope_label(previous)+' · Try “What about Mumbai?” or start a new question.')
    else:
        st.caption('Try “Night orders in Mumbai in week 3” or “Q8”. Night is midnight to before 04:00 IST. Please omit personal details.')
    if history:
        show(len(history)-1,*history[-1])
        if len(history)>1:
            with st.expander('Earlier conversation · '+str(len(history)-1)):
                for i,item in reversed(list(enumerate(history[:-1]))):show(i,*item)
    with st.expander('How Ask Owl works'):
        st.write('The last ten questions stay in this session. Start a follow-up with “and” or “what about” to refine a previous result. '
                 'Suggested questions start fresh. Use Q1 through Q12 for the official answers. Simulations default to night. '
                 'Forecast policies apply to the four weeks immediately after the observation window.')
        st.write('Launch weeks run Monday to Sunday. Last and previous count back from the final observed Sunday. '
                 'Date endpoints are inclusive. Hour ranges include the start and exclude the end unless marked inclusive.')
        st.write('Local tools calculate every value and compose each answer. Optional AI can cross-check a structured plan when enabled. '
                 'A failed service call falls back to local interpretation.')
