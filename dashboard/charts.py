"""Accessible Plotly primitives. All axes and hover units are explicit."""
import pandas as pd
import plotly.graph_objects as go
import streamlit as st
from .config import AMBER, GREEN, GREY, INDIGO, NAVY, RED, TEAL
from .formatting import money,num,pct,heading

BANDS={'Day':INDIGO,'Night':TEAL}
GRID='#e8edf4'


def box(key,title,desc,fig,height=265):
    with st.container(border=True,key='box_'+key):
        heading(title,desc)
        if not fig.data:
            st.caption('No observations for this comparison.')
            return
        fig.update_layout(template='none',height=height,margin=dict(l=4,r=fig.layout.margin.r or 9,t=9,b=4),
             paper_bgcolor='white',plot_bgcolor='white',font=dict(family='Arial',size=13,color=GREY),
             hoverlabel=dict(bgcolor=NAVY,font_color='white'),dragmode='zoom',
             legend=dict(orientation='h',y=-.14,yanchor='top',x=0,font_size=13),
             bargap=.32)
        fig.update_xaxes(automargin=True,showgrid=False,zeroline=False,tickfont_size=12,nticks=5 if fig.layout.margin.r==96 else None)
        fig.update_yaxes(automargin=True,gridcolor=GRID,zerolinecolor='#98aabe',tickfont_size=12)
        st.plotly_chart(fig,theme=None,key='figure_'+key,width='stretch',alt=title,
            config={'displaylogo':False,'responsive':True,'scrollZoom':False,
                    'modeBarButtonsToRemove':['lasso2d','select2d','autoScale2d']})


def series(frame,field,labels,kind='bar',scale=1,fmt=money):
    fig=go.Figure()
    for p,c in BANDS.items():
        group=frame[frame.period==p].set_index('wk').reindex(labels)
        if not group[field].notna().any():
            continue
        vals=group[field].fillna(0)
        common=dict(name=p,x=[f'W{k}' for k in labels],y=vals/scale,
                    customdata=[fmt(v) for v in vals],hovertemplate=p+' · %{x}<br>%{customdata}<extra></extra>')
        if kind=='bar':
            fig.add_bar(**common,marker_color=c,marker_cornerradius=3,
                        text=[f'{v/1000:.1f}k' if v>=10000 else fmt(v) if v else '' for v in vals],textposition='inside',
                        textangle=0,insidetextanchor='middle',insidetextfont=dict(color='white',size=12))
        else:
            fig.add_scatter(**common,mode='lines+markers',line=dict(color=c,width=3),
                            marker=dict(size=8,line=dict(color='white',width=1)))
    fig.update_layout(barmode='stack',hovermode='x unified',showlegend=True,
                      uniformtext=dict(minsize=12,mode='hide'))
    return fig


def value_column(fig,keys,values,fmt):
    """Keep signed labels aligned across bars even when a component is tiny."""
    fig.update_layout(margin_r=96)
    fig.update_yaxes(type='category',autorange='reversed',showgrid=False,tickmode='array',
                     tickvals=keys,ticktext=keys)
    for key,v in zip(keys,values):
        label=money(v,True) if fmt is money else fmt(v)
        fig.add_annotation(x=1,xref='paper',xanchor='right',xshift=91,y=key,yref='y',
                           text=f'<b>{label}</b>',font=dict(size=13,color=NAVY),showarrow=False)
    return fig


def bars(names,values,fmt=money,horizontal=True,colors=None,scale=1):
    fig=go.Figure()
    if len(names):
        v=list(values)
        cfg=dict(marker_color=colors if colors is not None else [GREEN if x>=0 else RED for x in v],
                 marker_cornerradius=4,customdata=[fmt(x) for x in v])
        keys=list(names)
        if horizontal:
            fig.add_bar(y=keys,x=[x/scale for x in v],orientation='h',**cfg,
                        hovertemplate='%{y}<br>%{customdata}<extra></extra>')
            value_column(fig,keys,v,fmt)
            fig.update_xaxes(zerolinecolor=GREY)
        else:
            fig.add_bar(x=keys,y=[x/scale for x in v],**cfg,hovertemplate='%{x}<br>%{customdata}<extra></extra>')
            fig.update_xaxes(type='category')
    return fig


def heat(frame,index,columns,metric,fmt=money,diverging=True):
    if frame.empty:
        return go.Figure()
    df=frame.pivot(index=index,columns=columns,values=metric)
    x=[f'W{k}' for k in df.columns]
    y=[f'{k:02}:00' if index=='hr' else k for k in df.index]
    colors=[[0,RED],[.5,'#f5f5f8'],[1,TEAL]] if diverging else [[0,'#f1f5fb'],[.45,'#85cec9'],[1,'#08645f']]
    h=go.Heatmap(x=x,y=y,z=df.to_numpy(),xgap=2,ygap=2,colorscale=colors,zmid=0 if diverging else None,
        customdata=[[fmt(v) for v in row] for row in df.to_numpy()],hoverongaps=False,
        hovertemplate='%{y} · %{x}<br>%{customdata}<extra></extra>',showscale=False)
    fig=go.Figure(h)
    fig.update_yaxes(autorange='reversed',type='category',tickmode='linear',dtick=1)
    return fig


def hourly(frame,metric):
    fig=go.Figure()
    for p,c in BANDS.items():
        group=frame[(frame.hr<4)==(p=='Night')]
        if group.empty:
            continue
        vals=group[metric]
        fmt=num if metric=='orders' else money
        fig.add_bar(x=group.hr,y=vals,name=p,marker_color=c,customdata=[fmt(v) for v in vals],
              hovertemplate='%{x:02d}:00 IST<br>%{customdata}<extra></extra>')
    if not frame.empty:
        fig.update_xaxes(dtick=2 if len(frame)>12 else 1,tickformat='02d')
    fig.update_layout(showlegend=True,barmode='relative')
    return fig


def waterfall(labels,amounts,fmt=money,scale=1):
    measures=['absolute']+['relative']*(len(labels)-2)+['total']
    fig=go.Figure(go.Waterfall(y=labels,x=[x/scale for x in amounts],orientation='h',measure=measures,
          connector_line_color='#a5b1c2',decreasing_marker_color=RED,increasing_marker_color=TEAL,
          totals_marker_color=INDIGO,customdata=[fmt(v) for v in amounts],
          hovertemplate='%{y}<br>%{customdata}<extra></extra>'))
    return value_column(fig,labels,amounts,fmt)


def scatter(frame):
    fig=go.Figure()
    for (city,group),c in zip(frame.groupby('city'),[INDIGO,TEAL,AMBER,RED]):
        fig.add_scatter(x=group.density,y=group.cm_order,name=city,mode='markers',marker=dict(size=12,
            color=c,line=dict(width=1,color='white')),text=group.store_id,
            hovertemplate='%{text}<br>%{x:.2f} orders / night<br>₹%{y:.2f} / order<extra>%{fullData.name}</extra>')
    return fig


def experiment_band(rows):
    fig=go.Figure()
    x=[f'W{i}' for i in rows.start_week]
    for name,y in [('Lower',rows.lift_low_pct),('Upper',rows.lift_high_pct)]:
        fig.add_scatter(x=x,y=y,line_width=0,mode='lines',hoverinfo='skip',showlegend=False,
                        fill='tonexty' if name=='Upper' else None,fillcolor='rgba(8,127,121,.15)')
    fig.add_scatter(x=x,y=rows.lift_pct,line=dict(width=3,color=TEAL),marker_size=8,
       customdata=list(zip(rows.lift_low_pct,rows.lift_high_pct)),
       hovertemplate='%{x} · %{y:.2f}%<br>95% CI [%{customdata[0]:.2f}, %{customdata[1]:.2f}]%<extra></extra>')
    fig.update_layout(showlegend=False)
    fig.update_yaxes(ticksuffix='%')
    return fig


def effect_bars(names,frame):
    keys=list(names)
    unit=frame.unit.iloc[0]
    def formatted(x):
        if unit.startswith('INR'):
            return money(x)
        if unit=='pp':
            return f'{x:+.2f} pp'
        return f'{x:+.4f}'
    fig=go.Figure(go.Bar(x=keys,y=frame.difference,marker_color=INDIGO,
        error_y=dict(type='data',symmetric=False,array=frame.ci_high-frame.difference,
                     arrayminus=frame.difference-frame.ci_low,color=NAVY,thickness=1.4),
        customdata=[[k,formatted(r.difference),formatted(r.ci_low),formatted(r.ci_high)]
                    for k,r in zip(keys,frame.itertuples())],
        hovertemplate='%{customdata[0]} · %{customdata[1]}<br>95% CI [%{customdata[2]}, %{customdata[3]}]<extra></extra>'))
    fig.update_xaxes(tickmode='array',tickvals=keys,
                     ticktext=[f'{k}<br><b>{formatted(v)}</b>' for k,v in zip(keys,frame.difference)])
    return fig
