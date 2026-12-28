"""Monthly regulating outlet use and annual volumes from the idealized hydropower calculation."""
from calendar import month_abbr
from pathlib import Path
import numpy as np
import pandas as pd
import plotly.graph_objects as go
from hcr_report_power import PROJECTS, SCENARIOS, daily_operations, scenario_map

AF = 86400 / 43560
COMBINED = "Combined outlet use"
COLORS = ["#2ca02c", "#1f77b4", "#d62728"]
LEGEND = ["HCR 1541'", "HCR 1511'", "HCR 1486'"]


def load(sim, inputs, labels):
    series, spillway, audit = {}, {}, {}
    for trial, dates, records in daily_operations(sim, inputs, labels):
        for plant in PROJECTS:
            record = records[plant]
            key = plant, labels[trial]
            residual = record["outflow"] - record["turbine"]
            check = record["excess"] + record["ro_spill"] + record["spillway_spill"]
            if not np.allclose(residual, check, equal_nan=True, atol=1e-8):
                raise ValueError(f"Unbalanced outlet flows for {key}")
            series[key] = pd.Series(residual, index=dates)
            spillway[key] = pd.Series(record["spillway_spill"], index=dates)
            audit[key] = pd.DataFrame({k:v for k,v in record.items() if k != "mw"},
                                      index=dates).assign(non_turbine=residual)
    return (pd.DataFrame(series).sort_index(), pd.DataFrame(spillway).sort_index(),
            pd.concat(audit, names=["Project","Scenario","Date"]))


def aggregate(frame):
    complete = frame.dropna()
    counts = complete.groupby(complete.index.year).size()
    years = [int(y) for y, count in counts.items()
             if count == pd.Timestamp(int(y),12,31).dayofyear]
    if not years:
        raise ValueError("No complete calendar years common to all six outlet series")
    daily = complete[complete.index.year.isin(years)]
    plants = {p:daily[p][list(SCENARIOS.values())] for p in PROJECTS}
    plants[COMBINED] = plants[PROJECTS[0]] + plants[PROJECTS[1]]
    values = pd.concat(plants,axis=1)
    monthly = values.groupby(values.index.to_period("M")).mean()
    annual = values.groupby(values.index.year).sum() * AF
    summary = pd.DataFrame({p:annual[p].mean() for p in plants}).T
    return monthly, annual, summary


def chart(monthly, plant):
    fig = go.Figure()
    for scenario, color, label in zip(SCENARIOS.values(), COLORS, LEGEND):
        groups = monthly[plant,scenario].groupby(monthly.index.month)
        fig.add_box(name=label,marker_color=color,x=list(month_abbr)[1:],
                    q1=groups.quantile(.25).tolist(),median=groups.median().tolist(),
                    q3=groups.quantile(.75).tolist(),lowerfence=groups.min().tolist(),
                    upperfence=groups.max().tolist(),mean=groups.mean().tolist(),
                    boxmean=True,boxpoints=False)
    fig.update_layout(title=dict(text=f"Estimated RO use ({plant})",x=.5),
                      template="plotly_white",height=530,boxmode="group",
                      xaxis_title="Month",yaxis_title="Monthly average release (cfs)",
                      yaxis_rangemode="tozero", margin=dict(r=170),
                      legend=dict(x=1.02,y=1,xanchor="left"))
    return fig


def report(folder):
    ws = folder.parent / (folder/"watershed.txt").read_text(encoding="utf-8-sig").strip()
    labels = scenario_map(folder/"plot_hcr_irrm_plotly.py")
    inputs = folder/"Hydropower_Estimate"
    if not inputs.is_dir():
        inputs = ws/"scripts/ExternalPython/Hydropower_Estimate"
    frame, spillway, audit = load(ws/"rss/HCR_IRRM_2027", inputs, labels)
    monthly, annual, summary = aggregate(frame)
    delta = summary.iloc[:,1:].sub(summary.iloc[:,0],axis=0)
    years = annual.index
    excluded = sorted(set(range(frame.index.min().year,frame.index.max().year+1))-set(years))
    coverage = f"{len(years)} complete calendar years ({years.min()} to {years.max()})"
    if excluded:
        coverage += ". Excluded incomplete years: " + ", ".join(map(str,excluded))
    print(coverage, labels)
    _, _, extra = aggregate(spillway.where(frame.notna()))
    out = folder/"output"
    out.mkdir(exist_ok=True)
    audit.loc[audit.index.get_level_values("Date").year.isin(years)].to_csv(
        out/"HCR_RO_daily_cfs.csv.gz",float_format="%.10g")
    for table, name, index in [(extra,"spillway_increment_AF_per_year","Project"),
                               (monthly,"monthly_cfs","Month"),(annual,"annual_AF","Year"),
                               (summary,"average_AF_per_year","Project"),(delta,"change_AF_per_year","Project")]:
        table = table.copy()
        if isinstance(table.columns,pd.MultiIndex):
            table.columns = [" / ".join(c) for c in table.columns]
        table.to_csv(out/f"HCR_RO_{name}.csv",index_label=index)
    print("Average annual non-turbine release (acre-feet/year)",summary.round(1),sep="\n")
    print("Change from unrestricted (acre-feet/year)",delta.round(1),sep="\n")
    plots = "".join(chart(monthly,p).to_html(full_html=False,include_plotlyjs=(i==0),
                    config={"displaylogo":False,"modeBarButtonsToRemove":["toImage"]})
                    for i,p in enumerate(summary.index))
    export = (folder/"hcr_report_export.js").read_text(encoding="utf-8")
    page = out/"HCR_outlets.html"
    page.write_text(f"""<!doctype html><meta charset="utf-8"><title>HCR | Regulating outlets</title>
<style>body{{font:16px/1.5 system-ui;color:#17364b;max-width:1140px;margin:3% auto;padding:1rem}}
table{{border-collapse:collapse;width:100%;font-variant-numeric:tabular-nums}}
th,td{{text-align:right;padding:10px;border-bottom:1px solid #bed1dd}}th:first-child{{text-align:left}}
thead{{background:#143955;color:white}}tbody tr:last-child{{background:#d9f2ec;font-weight:bold}}
h2{{font-size:19px;margin-top:30px}}button{{padding:5px 12px}}@media print{{button,header{{display:none}}}}</style>
<h1>Estimated RO use under Hills Creek restrictions</h1><p>{coverage}</p>
<p>RO use is estimated as total outflow less spill-adjusted turbine flow. It includes spillway bypass and flow above turbine capacity. Actual gate releases may differ.</p>
<h2>Average annual release (acre-feet/year)</h2>
{summary.to_html(border=0,float_format=lambda x:f'{x:,.0f}')}
<h2>Change from no restriction (acre-feet/year)</h2>
{delta.to_html(border=0,float_format=lambda x:f'{x:+,.0f}')}
<p>Positive values indicate increased use relative to 1,541 ft. Combined use adds both outlet volumes.
Water passing through both dams counts twice. This measure describes outlet use, not net basin flow.</p>
<p>Boxes show the middle 50% of monthly means across years, including days with zero release.
Solid lines show medians, dashed lines show means, and whiskers span the minimum to maximum.</p>
<h2>Spillway rule contribution already included (acre-feet/year)</h2>
{extra.to_html(border=0,float_format=lambda x:f'{x:,.0f}')}
<p>This is the incremental flow diverted from turbines by designated spillway rules.
It excludes any spillway use due to turbine capacity limits.</p>
<header></header>{plots}<script>{export}</script>""",encoding="utf-8")
    print(page)


if __name__ == "__main__":
    report(Path(__file__).resolve().parent)
