"""Lookout Point daily pool elevations, using report interval-ending dates."""
import numpy as np
import pandas as pd
import plotly.graph_objects as go
from hcr_outlets import COLORS, LEGEND

CUTOFF = 220  # March 11 to October 17, exclusive of October 17


def evaluate(elevations, crest):
    rows = []
    for year in range(elevations.index.year.min(), elevations.index.year.max()+1):
        season = elevations.reindex(pd.date_range(f"{year}-03-11", f"{year}-10-17"))
        early = season.iloc[:CUTOFF]
        valid = season.notna().all().all()
        timed = early.notna().all().all()
        for label in season:
            q = season[label]
            hits = early.index[early[label] >= crest]
            first = hits[0] if timed and len(hits) else None
            days = (first - season.index[0]).days if first is not None else None
            above = int((q > crest).sum()) if valid else None
            target = int((q >= crest).sum()) if valid else None
            rows.append(dict(year=year, scenario=label, crest_ft=crest,
                             available_days=q.count(), season_days=len(q),
                             days_above_crest=above, pct_above_crest=100*above/len(q) if valid else None,
                             days_at_least_crest=target, pct_at_least_crest=100*target/len(q) if valid else None,
                             first_date=first, days_to_crest=days,
                             status="Incomplete" if not timed else "Reached" if first is not None else "Not reached",
                             plot_day=days if first is not None else CUTOFF if timed else None))
    return pd.DataFrame(rows)


def duration(frame, crest, timing=False, *, days_above=False):
    fig = go.Figure()
    for i, label in enumerate(frame):
        values = frame[label].dropna()
        if values.empty:
            continue
        # Keep every rank so a tie spans only its own observations.
        levels = np.sort(values.to_numpy())
        x = (100 * np.arange(len(levels) + 1) / len(levels)).tolist()
        y = [levels[0]] + levels.tolist()
        notes = [("Not reached before Oct 17" if v == CUTOFF else f"Day {v:g}")
                 if timing else f"{v:g} days" if days_above else f"{v:.2f} ft" for v in y]
        fig.add_scatter(x=x, y=y, mode="lines", name=LEGEND[i],
                        line=dict(color=COLORS[i], width=2, shape="linear", simplify=False),
                        text=notes, hovertemplate="%{x:.2f}% · %{text}<extra>%{fullData.name}</extra>")
    if not fig.data:
        fig.add_annotation(text="No complete seasons across all scenarios", showarrow=False,
                           xref="paper", yref="paper", x=.5, y=.5)
    title = (f"Lookout Point · First reach of {crest:g} ft" if timing else
             "Lookout Point · March 11–October 17")
    if days_above:
        title = f"Lookout Point · Days above {crest:g} ft · March 11–October 17"
    fig.update_layout(template="plotly_white", height=490, title=dict(text=title, x=.5),
                      xaxis=dict(title="% Years" if timing or days_above else "% Time", range=[0,100], dtick=10))
    if days_above:
        fig.update_yaxes(title="Days above spillway crest", range=[-3,225],
                         tickvals=[0,30,60,90,120,150,180,210,221])
        return fig
    if timing:
        fig.update_yaxes(title="Days after March 11", range=[-6,244],
                         tickvals=[0,30,60,90,120,150,180,CUTOFF])
    else:
        low = min(crest, frame.min().min())
        high = max(crest, frame.max().max())
        pad = max(1, (high-low)*.1)
        fig.update_yaxes(title="Lookout Point elevation (ft)", range=[low-pad,high+pad])
    fig.add_hline(y=CUTOFF if timing else crest, line_dash="dash", line_color="black",
                  annotation_text=("Day 220 · Crest not reached before October 17" if timing
                                   else f"Spillway crest · {crest:g} ft"),
                  annotation_position="top left", annotation_bgcolor="rgba(255,255,255,.85)")
    return fig


def plot(frame, crest, timing=False, *, days_above=False):
    return duration(frame, crest, timing, days_above=days_above).to_html(
        full_html=False, include_plotlyjs=not (timing or days_above),
        config={"displaylogo":False, "modeBarButtonsToRemove":["toImage"]})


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
                        f"Days ≥ {crest:g} ft (mean)":d.days_at_least_crest.mean(),
                        f"% Time ≥ {crest:g} ft":d.pct_at_least_crest.mean(),
                        "Years evaluated":d.plot_day.count(),
                        "Years missing crest before Oct 17":int((d.status=="Not reached").sum())})
    table = pd.DataFrame(summary)
    table.to_csv(out/"LOP_spillway_summary.csv", index=False)
    years = data.loc[data.days_above_crest.notna(), "year"].unique()
    dates = elevations.index
    md = dates.month * 100 + dates.day
    daily = elevations.loc[dates.year.isin(years) & (md >= 311) & (md <= 1017)]
    counts = data.pivot(index="year", columns="scenario", values="days_above_crest")[elevations.columns]
    annual = data.pivot(index="year", columns="scenario", values="plot_day")[elevations.columns]
    return f"""<!doctype html><meta charset="utf-8"><title>Lookout Point spillway</title>
<style>body{{font:16px/1.5 system-ui;color:#17364b;max-width:1300px;margin:2% auto;padding:1rem}}
table{{border-collapse:collapse;width:100%;font-variant-numeric:tabular-nums}}
th,td{{text-align:right;padding:10px;border-bottom:1px solid #bed1dd}}th:first-child{{text-align:left}}
thead{{background:#143955;color:white}}button{{padding:5px 12px}}</style>
<h1>Lookout Point spillway and pool elevation</h1>
<p>March 11 through October 17 covers 221 days. The spillway rating starts at {crest:g} ft.
Annual counts include only days strictly above the crest. All curves rank values from lowest to highest. Pool elevation alone does not indicate actual spill.</p>
<p>First reach uses March 11 through October 16. Day 0 includes pools already at or above the crest.
The dashed line marks years without a qualifying day. Each comparison uses complete windows
shared by the three scenarios. Missing windows are omitted.</p>
{table.to_html(index=False,border=0,float_format=lambda n:f"{n:.1f}",na_rep="—")}
<header></header>
{plot(daily, crest)}
{plot(annual, crest, timing=True)}
{plot(counts, crest, days_above=True)}"""
