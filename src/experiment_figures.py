"""Create local, interactive Plotly charts and high-resolution browser renders."""
from pathlib import Path
import shutil
import subprocess
from tempfile import TemporaryDirectory

import plotly.graph_objects as go
from plotly.offline import get_plotlyjs
from PIL import Image

NAVY, TEAL, ORANGE, MUTED, GRID = "#142942", "#00746E", "#B74C10", "#4C6176", "#DCE5EC"
W, H = 1120, 656
NAMES = ("weekly_frequency","weekly_lift","financial_impact","city_forest","conversion_frequency","early_late")


def error(data,field="difference",lo="ci_low",hi="ci_high"):
    return dict(type="data",symmetric=False,array=data[hi]-data[field],arrayminus=data[field]-data[lo],
                thickness=2,width=6,color=NAVY)


def chart_tables(frames):
    overall = frames["experiment_results"].set_index("metric")
    weekly = frames["weekly_experiment_effects"]
    freq = weekly[weekly.metric=="night_frequency"]
    weeks = freq[freq.window=="week"]
    pairs = freq[freq.window=="pair"]
    cities = frames["city_experiment_effects"]
    first = overall.iloc[0]
    size = f"Control n = {first.n_control:,}   ·   Free delivery n = {first.n_treatment:,}"
    charts = []

    def save(fig,title,subtitle,xlabel,ylabel,horizontal=False,left=88):
        fig.update_layout(autosize=True,paper_bgcolor="white",plot_bgcolor="white",
            font=dict(family="Segoe UI, Arial, sans-serif",size=15,color=NAVY),
            margin=dict(t=18,r=50,b=70,l=left),hoverlabel=dict(font_size=15),
            legend=dict(orientation="h",x=0.01,y=1.10,xanchor="left"),
            showlegend=len(fig.data)>1)
        common=dict(showline=False,automargin=True,zerolinecolor=MUTED,zerolinewidth=1.8,
                    gridcolor=GRID,tickfont=dict(size=15),title_standoff=14)
        fig.update_xaxes(title_text=xlabel,showgrid=horizontal,zeroline=horizontal,**common)
        fig.update_yaxes(title_text=ylabel,showgrid=not horizontal,zeroline=not horizontal,**common)
        if horizontal:
            fig.update_xaxes(rangemode="tozero")
        else:
            fig.update_yaxes(rangemode="tozero")
        charts.append((fig,title,subtitle,size))

    fig=go.Figure()
    for key,label,color,marker in (("control","Control",TEAL,"circle"),("treatment","Free delivery",ORANGE,"diamond")):
        fig.add_trace(go.Scatter(x=weeks.start_week,y=weeks[key],name=label,mode="lines+markers",
                      line=dict(color=color,width=3.6),marker=dict(symbol=marker,size=11),
                      hovertemplate="Week %{x} · %{y:.4f} orders<extra>%{fullData.name}</extra>"))
    fig.update_xaxes(dtick=1)
    save(fig,"Night orders per assigned customer","The denominator stays fixed across all eight weeks, including zero-order customers.",
         "Week since launch","Orders per assigned user")

    fig=go.Figure(go.Scatter(x=weeks.start_week,y=weeks.lift_pct,mode="lines+markers",
            marker=dict(color=TEAL,size=12),line=dict(color=TEAL,width=3),
            error_y=error(weeks,"lift_pct","lift_low_pct","lift_high_pct"),
            hovertemplate="Week %{x} · %{y:+.2f}%<extra></extra>"))
    fig.update_xaxes(dtick=1)
    fig.update_yaxes(ticksuffix="%")
    save(fig,"Relative lift in weekly night orders","Percent change versus control. Bars show pointwise 95% log-ratio intervals.",
         "Week since launch","Lift versus control")

    econ=frames["experiment_economics"].set_index("metric").loc[
        ["incremental_fee_revenue","incremental_night_vc","incremental_day_vc","incremental_total_vc"]].iloc[::-1]
    fig=go.Figure(go.Bar(y=["Net, all hours","Daytime contribution","Night contribution","Night fee revenue"],
        x=econ.estimate/1000,orientation="h",width=.52,
        marker_color=[TEAL if n>0 else ORANGE for n in econ.estimate],
        error_x=error(econ[["estimate","ci_low","ci_high"]]/1000,"estimate"),
        hovertemplate="%{y} · INR %{x:+,.1f}k<extra></extra>"))
    save(fig,"Incremental impact for the treated population",
         "Variable contribution includes fees. Do not add the fee row again. Bars show 95% bootstrap intervals.",
         "Change in INR thousands","",True,205)

    loc=cities[cities.metric=="night_frequency"].sort_values("difference")
    labels=[f"{r.city}   (n={r.n_control+r.n_treatment:,})" for r in loc.itertuples()]
    fig=go.Figure(go.Scatter(y=labels,x=loc.difference,mode="markers",
            error_x=error(loc),marker=dict(size=15,color=TEAL,symbol="diamond"),
            hovertemplate="%{y}<br>+%{x:.4f} orders per user<extra></extra>"))
    save(fig,"Night order effect by city","Exploratory differences with pointwise 95% intervals. The joint interaction tests differences across cities.",
         "Extra night orders per assigned user over eight weeks","",True,238)

    compare=overall.loc[["conditional_frequency","night_frequency","conversion"]]
    fig=go.Figure(go.Scatter(y=["Orders per night buyer*","Orders per assigned user","Night conversion"],
        x=compare.lift_pct,mode="markers",error_x=error(compare,"lift_pct","lift_low_pct","lift_high_pct"),
        marker=dict(size=15,color=[ORANGE,TEAL,TEAL],symbol=["diamond","circle","circle"]),
        hovertemplate="%{y} · %{x:+.2f}%<extra></extra>"))
    fig.update_xaxes(ticksuffix="%")
    save(fig,"Reach and order frequency","Relative lift with 95% intervals. *The buyer-only comparison is descriptive because purchase follows assignment.",
         "Relative lift versus control","",True,224)

    fig=go.Figure(go.Bar(x=[f"Weeks {r.start_week}–{r.end_week}" for r in pairs.itertuples()],
        y=pairs.difference,width=.54,marker_color=[TEAL,TEAL,TEAL,ORANGE],
        error_y=error(pairs),hovertemplate="%{x} · %{y:+.4f} orders/user/week<extra></extra>"))
    change=weekly[weekly.window=="late_minus_early"].iloc[0]
    save(fig,"Average weekly order effect by fortnight",
         f"Late minus early = {change.difference:+.4f} orders per user per week (95% CI {change.ci_low:+.4f} to {change.ci_high:+.4f}).",
         "Two-week window","Extra night orders per user per week")
    return charts


def html_figures(frames, folder):
    folder.mkdir(parents=True,exist_ok=True)
    (folder/"plotly.min.js").write_text(get_plotlyjs(),encoding="utf-8")
    for i,(name,(fig,title,sub,size)) in enumerate(zip(NAMES,chart_tables(frames),strict=True),1):
        plot=fig.to_html(full_html=False,include_plotlyjs=False,div_id="estimate",
             config={"responsive":True,"displaylogo":False,"displayModeBar":False})
        html=f"""<!doctype html><html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1"><title>{title}</title>
<script src="plotly.min.js"></script><style>
*{{box-sizing:border-box}}body{{margin:0;background:white;font:16px 'Segoe UI',Arial,sans-serif;color:{NAVY}}}
main{{max-width:1500px;min-width:760px;margin:auto;padding:26px 32px 12px;border-top:6px solid {TEAL}}}
header{{display:flex;justify-content:space-between;align-items:center;color:{MUTED};font-weight:500}}
b{{font-size:13px;letter-spacing:2px;color:{TEAL}}} h1{{font-size:32px;line-height:1.2;margin:15px 0 5px}}
p{{margin:0;color:{MUTED};font-size:16px;line-height:1.55}}section{{height:460px;margin-top:12px}}
section>div{{height:100%}}footer{{font-size:13px;color:{MUTED};border-top:1px solid {GRID};padding-top:8px}}
</style></head><body><main><header><b>ZIPPTO &nbsp; / &nbsp; NIGHT OWL &nbsp; · &nbsp; {i:02d}</b>
<span>{size}</span></header><h1>{title}</h1><p>{sub}</p><section>{plot}</section>
<footer>28 September – 22 November 2026 &nbsp; · &nbsp; 00:00–04:00 IST &nbsp; · &nbsp; Free delivery compared with control</footer>
</main></body></html>"""
        (folder/f"{name}.html").write_text(html,encoding="utf-8",newline="\n")


def render(folder):
    """Headless local rendering. A private transient profile keeps user browsing state separate."""
    options = [shutil.which(x) for x in ("google-chrome","chromium","chrome","msedge")]
    options.extend([r"C:\Program Files\Google\Chrome\Application\chrome.exe",
                    r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe",
                    "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome"])
    browser=next((p for p in options if p and Path(p).is_file()),None)
    if not browser:
        raise RuntimeError("Chrome or Edge is required for PNG export. Use --html-only for HTML.")
    with TemporaryDirectory(dir=folder.parent,prefix=".render-") as profile:
        for name in NAMES:
            png=(folder/f"{name}.png").resolve()
            result=subprocess.run([browser,"--headless=new","--disable-gpu","--disable-extensions",
                "--disable-background-networking","--no-first-run","--no-default-browser-check",
                "--user-data-dir="+str(Path(profile).resolve()),"--hide-scrollbars",
                f"--window-size={W},{H}","--force-device-scale-factor=2","--virtual-time-budget=2500",
                "--screenshot="+str(png),(folder/f"{name}.html").resolve().as_uri()],
                capture_output=True,timeout=65,creationflags=getattr(subprocess,"CREATE_NO_WINDOW",0))
            if result.returncode or not png.is_file():
                raise RuntimeError(result.stderr[-500:].decode("utf-8",errors="replace"))
            with Image.open(png) as image:
                if image.width<2*W or image.height<2*H:
                    raise ValueError("Unexpected chart dimensions")


if __name__=="__main__":
    render(Path(__file__).resolve().parents[1]/"reports"/"figures"/"experiment")
