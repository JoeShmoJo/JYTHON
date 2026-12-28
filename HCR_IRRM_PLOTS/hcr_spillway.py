"""Lookout Point daily pool elevations, using report interval-ending dates."""
import numpy as np
import pandas as pd
import plotly.graph_objects as go
from hcr_outlets import COLORS, LEGEND

TARGET = 891
CUTOFF = 212  # March 15 to October 13, exclusive of October 13


def evaluate(elevations, crest):
    rows = []
    for year in range(elevations.index.year.min(), elevations.index.year.max()+1):
        season = elevations.reindex(pd.date_range(f"{year}-03-15", f"{year}-10-31"))
        early = season.iloc[:CUTOFF]
        valid = season.notna().all().all()
        timed = early.notna().all().all()
        for label in season:
            q = season[label]
            hits = early.index[early[label] >= TARGET]
            first = hits[0] if timed and len(hits) else None
            days = (first - season.index[0]).days if first is not None else None
            above = int((q > crest).sum()) if valid else None
            target = int((q >= TARGET).sum()) if valid else None
            rows.append(dict(year=year, scenario=label, crest_ft=crest,
                             available_days=q.count(), season_days=len(q),
                             days_above_crest=above, pct_above_crest=100*above/len(q) if valid else None,
                             days_at_least_891=target, pct_at_least_891=100*target/len(q) if valid else None,
                             first_date=first, days_to_891=days,
                             status="Incomplete" if not timed else "Reached" if first is not None else "Not reached",
                             plot_day=days if first is not None else CUTOFF if timed else None))
    return pd.DataFrame(rows)


def plot(data, labels, field, title, inline):
    timing = field == "plot_day"
    fig = go.Figure()
    for i, label in enumerate(labels):
        rows = data[data.scenario == label].dropna(subset=[field])
        if timing:
            notes = [f"{r.first_date:%b %d} · day {int(r.plot_day)}" if r.status == "Reached"
                     else "Not reached before Oct 13" for r in rows.itertuples()]
        else:
            days = "days_above_crest" if field == "pct_above_crest" else "days_at_least_891"
            notes = [f"{int(d)} of 231 days · {v:.1f}%" for d,v in zip(rows[days],rows[field])]
        fig.add_scatter(x=(rows.year + (i-1)*.23).tolist(), y=rows[field].tolist(),
                        mode="markers",name=LEGEND[i],marker=dict(color=COLORS[i],size=7,
                        symbol=["circle","diamond","triangle-up"][i]),
                        text=[f"{y} · {s}" for y,s in zip(rows.year,notes)],
                        hovertemplate="%{text}<extra>%{fullData.name}</extra>")
    fig.update_layout(template="plotly_white",height=490,title=dict(text=title,x=.5),
                      xaxis=dict(title="Calendar year",tickformat="d",dtick=max(1,len(data)//36)),
                      legend=dict(orientation="h",y=-.18),margin=dict(b=95))
    if timing:
        fig.update_yaxes(title="Days after March 15",range=[-6,244],
                         tickvals=[0,30,60,90,120,150,180,212])
        fig.add_hline(y=CUTOFF,line_dash="dash",line_color="#51445b",layer="below",
                      annotation_text="Day 212 · 891 ft not reached before October 13",
                      annotation_position="top left")
    else:
        fig.update_yaxes(title="% Time",range=[-2,102])
    return fig.to_html(full_html=False,include_plotlyjs=inline,config={"displaylogo":False,
                       "modeBarButtonsToRemove":["toImage"]})


def spillway_section(runs, mapping, inputs, out):
    ratings = pd.read_csv(inputs/"ReleaseCapacity.csv", header=None,
                          names=["plant","outlet","elevation","flow"])
    levels = ratings.loc[(ratings.plant=="Lookout Point") & (ratings.outlet=="Spillway")
                         & (ratings.flow==0),"elevation"]
    if levels.empty:
        raise ValueError("Lookout Point spillway curve has no zero-flow elevation")
    crest = float(levels.max())
    elevations = pd.DataFrame({label:pd.Series(runs[t][1]["Lookout Point"]["elevation"],
                                              index=runs[t][0]) for t,label in mapping.items()})
    elevations = elevations.where(np.isfinite(elevations) & (elevations > 0))
    data = evaluate(elevations,crest)
    data.to_csv(out/"LOP_spillway_annual.csv",index=False)
    summary = []
    for i,label in enumerate(mapping.values()):
        d = data[data.scenario==label]
        summary.append({"Hills Creek": LEGEND[i], "Seasons":d.pct_above_crest.count(),
                        f"Days > {crest:g} ft (mean)":d.days_above_crest.mean(),
                        f"% Time > {crest:g} ft":d.pct_above_crest.mean(),
                        "Days ≥ 891 ft (mean)":d.days_at_least_891.mean(),
                        "% Time ≥ 891 ft":d.pct_at_least_891.mean(),
                        "Years evaluated":d.plot_day.count(),
                        "Years below 891 ft throughout":int((d.status=="Not reached").sum())})
    table = pd.DataFrame(summary)
    table.to_csv(out/"LOP_spillway_summary.csv", index=False)
    labels = list(mapping.values())
    return f"""<!doctype html><meta charset="utf-8"><title>Lookout Point spillway</title>
<style>body{{font:16px/1.5 system-ui;color:#17364b;max-width:1300px;margin:2% auto;padding:1rem}}
table{{border-collapse:collapse;width:100%;font-variant-numeric:tabular-nums}}
th,td{{text-align:right;padding:10px;border-bottom:1px solid #bed1dd}}th:first-child{{text-align:left}}
thead{{background:#143955;color:white}}button{{padding:5px 12px}}</style>
<h1>Lookout Point spillway and pool elevation</h1>
<p>March 15 through October 31 covers 231 days. The spillway rating starts at {crest:g} ft.
The 891 ft target is evaluated separately. Pool elevation alone does not indicate actual spill.</p>
<p>First reach uses March 15 through October 12. Day 0 includes pools already at or above 891 ft.
The dashed line marks years without a qualifying day. Each comparison uses complete windows
shared by the three scenarios. Missing windows are omitted.</p>
{table.to_html(index=False,border=0,float_format=lambda n:f"{n:.1f}",na_rep="—")}
<header></header>
{plot(data, labels, "pct_above_crest", f"Lookout Point above {crest:g} ft · March 15–October 31", True)}
{plot(data, labels, "plot_day", "Lookout Point · First reach of 891 ft", False)}
{plot(data, labels, "pct_at_least_891", "Lookout Point at or above 891 ft · March 15–October 31", False)}"""
