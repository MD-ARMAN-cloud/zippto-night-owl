"""Responsive evidence charts from the exact answer frame."""
import plotly.graph_objects as go
import pandas as pd
from dashboard.config import TEAL, RED, INDIGO, NAVY
from dashboard.formatting import num, money


def figure(answer):
    chart,d=answer.chart,answer.data
    if not chart:return None
    r=d.iloc[0]
    if chart[0]=='bridge':
        names=['Variable CM','Store costs','Total CM']
        values=[r.vc,-r.fixed,r.cm]
        title='From variable to total contribution · ₹'
    elif chart[0]=='pair':
        _,a,b,title=chart
        labels=dict(actual='Expected',required='Required',comparison='Others',night='Night buyers',treatment='Free')
        names=[labels.get(c,c.title()) for c in (a,b)]
        values=[r[a],r[b]]
    else:
        k,v,title=chart
        d=d.dropna(subset=[v])
        if k=='week':
            d=d[d.grain=='weekly']
        if k in ('wk','hr'):
            d=d.sort_values(k)
        if len(d)>8:
            if k=='hr':
                fig=go.Figure(go.Scatter(x=d.hr,y=d[v],mode='lines+markers',line_color=TEAL))
                fig.update_layout(height=230,margin=dict(l=12,r=12,t=15,b=10),paper_bgcolor='white',plot_bgcolor='white')
                fig.update_xaxes(nticks=5)
                return title,fig
            title+=' · first eight ranked results'
            d=d.head(8)
        names=[('W' if k=='week' else '')+str(x) for x in d[k]]
        values=d[v].tolist()
    def fmt(x):
        if '₹' in title or 'INR' in title or any(w in title.lower() for w in ('margin','gmv','cost','value','contribution','packaging','income')):
            return money(x,True)
        return num(x,4 if 0<abs(x)<1 else 2 if x%1 else 0)+('%' if '%' in title or 'rate' in title.lower() else '')
    labels=[fmt(x) for x in values]
    colors=[RED if x<0 else TEAL if i==0 else INDIGO for i,x in enumerate(values)]
    fig=go.Figure(go.Bar(x=values,y=names,orientation='h',marker_color=colors,customdata=labels,
                         hovertemplate='%{y} · %{customdata}<extra></extra>'))
    # Values live in a separate right column so short bars stay readable on phones.
    for label,text in zip(names,labels):
        fig.add_annotation(xref='paper',x=1,xanchor='left',xshift=7,y=label,text=text,showarrow=False,
                           font=dict(size=12,color=NAVY))
    fig.update_layout(height=45*len(values)+30,paper_bgcolor='white',plot_bgcolor='white',
                      font=dict(size=12,color=NAVY),margin=dict(l=6,r=98,t=10,b=10),bargap=.42)
    fig.update_yaxes(autorange='reversed',automargin=True,type='category')
    fig.update_xaxes(showticklabels=False,showgrid=False,zerolinecolor='#afbfce')
    return title,fig
