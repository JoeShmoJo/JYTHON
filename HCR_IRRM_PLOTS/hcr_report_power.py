"""Annual and monthly idealized hydropower from the POR trial archives."""
from calendar import month_abbr
import csv
import ast
import re
import json

import numpy as np
import pandas as pd


SPILL_CONFIG = "NEW_NTOM_BIOP_HCR_IRRM_1486.csv"
PLANTS = {"Hills Creek": "HCR", "Lookout Point": "LOP", "Dexter": "DEX"}
TRIALS = ("baseline", "alt1", "alt2", "alt3")
MW_PER_CFS_FT = 1000 * 9.80665 * 0.028316846592 * 0.3048 / 1e6


def read_rules(path):
    fields = {"reservoir", "outlet", "start", "end", "operator", "elev_criteria", "daily_factor"}
    with path.open(encoding="utf-8-sig", newline="") as file:
        reader = csv.reader(file)
        for row in reader:
            header = [value.strip().casefold().replace(" ", "_") for value in row]
            if fields.issubset(header):
                break
        else:
            raise ValueError(f"No spill-rule header in {path}")

        rules = {alias: [] for alias in PLANTS.values()}
        for row in reader:
            values = dict(zip(header, (value.strip() for value in row)))
            alias = values.get("reservoir", "").upper()
            if alias not in rules:
                continue
            start, end = (pd.Timestamp(values[field]) for field in ("start", "end"))
            factor = values["daily_factor"]
            share = float(factor.rstrip("%")) / (100 if factor.endswith("%") else 1)
            operation = values["operator"]
            threshold = float(values["elev_criteria"])
            if (pd.isna(start) or pd.isna(end) or not np.isfinite(threshold) or
                    values["outlet"].upper() not in {"RO", "SPWY"} or
                    operation not in {"<", ">"} or not 0 <= share <= 1):
                raise ValueError(f"Invalid spill rule for {alias}: {row}")
            rules[alias].append((values["outlet"].upper(), start.month * 100 + start.day, end.month * 100 + end.day,
                                 operation, threshold, share))
    if any(not entries for entries in rules.values()):
        raise ValueError(f"Expected HCR, LOP, and DEX spill rules in {path}")
    return rules


def daily_operations(sim, inputs, trials):
    outlets = pd.read_csv(inputs / "ReleaseCapacity.csv", header=None,
                          names=["plant", "outlet", "elev", "cfs"])
    penstocks = outlets.loc[outlets["outlet"].eq("Power Plant")]
    capacity = pd.read_csv(inputs / "PowerhouseCapacity.csv", header=None,
                           names=["plant", "elev", "mw"])
    efficiency = pd.read_csv(inputs / "PowerhouseEfficiency.csv", header=None,
                             index_col=0)[1] / 100
    tailwater = {}
    with (inputs / "TailwaterElev.csv").open(encoding="utf-8-sig", newline="") as file:
        reader = csv.reader(file)
        next(reader)
        for row in reader:
            if row:
                name, value = row if len(row) == 2 else row[0].rsplit(",", 1)
                tailwater[name.strip().casefold()] = float(value)
    rules = read_rules(inputs / SPILL_CONFIG)

    ratings = {}
    for name in PLANTS:
        for table, column in ((penstocks, "cfs"), (capacity, "mw")):
            points = table.loc[table["plant"].eq(name), ["elev", column]].sort_values("elev")
            if len(points) < 2 or points["elev"].duplicated().any():
                raise ValueError(f"Missing or duplicate {column} curve for {name}")
            ratings[name, column] = (points["elev"], points[column])

    def operations(name, dates, frame):
        elevation = frame[f"{name}__Elev"].to_numpy()
        outflow = frame[f"{name}__Flow-OUT"].to_numpy()
        month_day = dates.month * 100 + dates.day
        spill = np.zeros(len(dates))
        matched = np.zeros(len(dates), dtype=bool)
        spillway = np.zeros(len(dates))
        for outlet, start, end, operation, threshold, share in rules[PLANTS[name]]:
            season = ((month_day >= start) & (month_day <= end) if start <= end
                      else (month_day >= start) | (month_day <= end))
            active = season & (elevation < threshold if operation == "<" else elevation > threshold)
            if np.any(matched & active):
                raise ValueError(f"Overlapping spill rules for {name}")
            matched |= active
            spill[active] = share
            if outlet == "SPWY":
                spillway[active] = share
        turbine_flow = np.minimum(outflow, np.interp(elevation, *ratings[name, "cfs"], left=0))
        head = np.maximum(elevation - tailwater[name.casefold()], 0)
        operating_mw = MW_PER_CFS_FT * efficiency.loc[name] * turbine_flow * head
        limit = np.interp(elevation, *ratings[name, "mw"], left=0)
        # The MW ceiling limits power, not the hydraulic rating of the turbine.
        return dict(elevation=elevation, mw=np.minimum(operating_mw, limit) * (1 - spill),
                    outflow=outflow, turbine=turbine_flow * (1 - spill),
                    excess=outflow - turbine_flow, ro_spill=turbine_flow * (spill - spillway),
                    spillway_spill=turbine_flow * spillway)

    columns = [f"{name}__{field}" for name in ("Hills Creek", "Lookout Point")
               for field in ("Elev", "Flow-OUT")]
    for trial in trials:
        number = TRIALS.index(trial)
        file = sim / ("ALL_D.csv.gz" if number == 0 else f"ALL_D_trial{number}.csv.gz")
        frame = pd.read_csv(file, usecols=["Timestamp", *columns])
        stamps = pd.DatetimeIndex(pd.to_datetime(frame.pop("Timestamp"), errors="raise"))
        if stamps.hasnans or stamps.has_duplicates or not stamps.equals(stamps.normalize()):
            raise ValueError(f"Expected unique daily midnight timestamps in {file}")
        dates = stamps - pd.Timedelta(days=1)
        frame = frame.apply(pd.to_numeric, errors="coerce")
        frame = frame.where(np.isfinite(frame) & frame.ge(0) & frame.lt(1e30))
        frame["Dexter__Elev"] = 693.0
        frame["Dexter__Flow-OUT"] = frame["Lookout Point__Flow-OUT"]
        yield trial, dates, {name: operations(name, dates, frame) for name in PLANTS}


def report_charts(sim, inputs, labels, colors, legend_ranks, stage):
    """Compute each trial once, sharing daily flows across all report sections."""
    from hcr_outlets import outlet_section
    from hcr_spillway import spillway_section
    mapping = scenario_map(stage / "plot_hcr_irrm_plotly.py")
    runs = {t: (dates, records) for t, dates, records in daily_operations(sim, inputs, TRIALS)}
    power = {t: (dates, {p: records[p]["mw"] for p in PLANTS})
             for t, (dates, records) in runs.items()}
    out = stage / "tables"
    out.mkdir(exist_ok=True)
    units = {"elevation":"ft", "mw":"MW", "outflow":"cfs", "turbine":"cfs",
             "excess":"cfs", "ro_spill":"cfs", "spillway_spill":"cfs"}
    for trial, (dates, plants) in runs.items():
        frame = pd.DataFrame({f"{plant} {field} ({units[field]})": values
                              for plant, record in plants.items() for field, values in record.items()},
                             index=dates)
        frame.insert(0, "Scenario", labels[trial])
        frame.to_csv(out / f"Daily_{trial}.csv", index_label="Interval ending date")
    energy = energy_section(((t, *power[t]) for t in mapping), mapping, out)
    energy += ("<h2>Monthly generation</h2>"
               "<p>The monthly Lookout Point plot includes Dexter. The annual tables exclude Dexter.</p>"
               '<header id="power-trials"></header>' + "".join(power_charts(power, labels, colors, legend_ranks)))
    outlets = outlet_section(((t, *runs[t]) for t in mapping), mapping, out)
    spillway = spillway_section(runs, mapping, inputs, out)
    (stage / "sections.json").write_text(json.dumps([energy, outlets, spillway]), encoding="utf-8")


def power_charts(runs, labels, colors, legend_ranks):
    import plotly.graph_objects as go
    monthly = {"Hills Creek": {}, "Lookout Point + Dexter": {}}
    for trial, (dates, power) in runs.items():
        for name, values in (("Hills Creek", power["Hills Creek"]),
                             ("Lookout Point + Dexter", power["Lookout Point"] + power["Dexter"])):
            groups = pd.Series(values, index=dates).groupby(dates.to_period("M"))
            counts = groups.count()
            monthly[name][trial] = groups.mean().loc[counts == counts.index.days_in_month]

    plots = []
    months = list(month_abbr)[1:]
    for name, by_trial in monthly.items():
        common = pd.concat(by_trial, axis=1, join="inner").dropna().sort_index()
        if common.empty:
            raise ValueError(f"No shared complete months for {name}")
        print(f"{name} power: {len(common)} shared complete months")
        figure = go.Figure()
        for trial in sorted(TRIALS, key=legend_ranks.__getitem__):
            groups = common[trial].groupby(common.index.month)
            stats = groups.agg(["min", "median", "max", "mean"])
            figure.add_box(
                x=[months[month - 1] for month in stats.index],
                q1=groups.quantile(.25).tolist(), median=stats["median"].tolist(),
                q3=groups.quantile(.75).tolist(), lowerfence=stats["min"].tolist(),
                upperfence=stats["max"].tolist(), mean=stats["mean"].tolist(),
                name=labels[trial], meta=trial, marker_color=colors[trial],
                boxmean=True, boxpoints=False,
            )
        figure.update_layout(
            template="plotly_white", boxmode="group", height=530,
            title=dict(text=f"Idealized Power Generation Estimate ({name})", x=.5),
            xaxis=dict(title="Month", categoryorder="array", categoryarray=months),
            yaxis_title="Monthly average generation (MW)",
            legend=dict(itemclick=False, itemdoubleclick=False),
        )
        plots.append(figure.to_html(full_html=False, include_plotlyjs=(len(plots) == 0),
                                    config={"displaylogo": False}))
    return plots


SCENARIOS = {"1541": "No restriction", "1511": "1,511 ft", "1486": "1,486 ft"}
PROJECTS = ["Hills Creek", "Lookout Point"]


def scenario_map(source):
    """Read the plot legend without executing the plotting scripts."""
    tree = ast.parse(source.read_text(encoding="utf-8-sig"))
    found = {}
    for node in ast.walk(tree):
        if not isinstance(node, ast.Dict):
            continue
        for key, value in zip(node.keys, node.values):
            trial = getattr(key, "value", None)
            if trial not in TRIALS[:3]:
                continue
            label = str(getattr(value, "value", "")).replace(",", "")
            match = re.fullmatch(r"(?:HCR|Hills Creek)?\s*(1541|1511|1486)(?:\.0)?\s*(?:ft|')?", label, re.I)
            if match:
                found.setdefault(match[1], set()).add(trial)
    if any(len(found.get(k, [])) != 1 for k in SCENARIOS) or len(set.union(*found.values())) != 3:
        raise ValueError(f"Could not confirm HCR trial labels in {source}. Found {found}")
    return {next(iter(found[k])): title for k, title in SCENARIOS.items()}


def annual_rollup(daily, labels):
    columns = {}
    for trial, dates, power in daily:
        for plant in PROJECTS:
            columns[plant, labels[trial]] = pd.Series(power[plant], index=dates)
    frame = pd.DataFrame(columns).sort_index()
    frame = frame.where(np.isfinite(frame) & (frame >= 0))
    grouped = frame.groupby(frame.index.year)
    required = pd.Series([pd.Timestamp(int(y), 12, 31).dayofyear for y in grouped.size().index],
                         index=grouped.size().index)
    valid = grouped.count().eq(required, axis=0).all(axis=1)
    annual = grouped.sum().loc[valid] * 24 / 1000
    if annual.empty:
        raise ValueError("No complete calendar years shared by both plants and all scenarios")
    annual.index.name = "Year"
    tables = {p: annual[p] for p in PROJECTS}
    tables["Combined"] = tables[PROJECTS[0]] + tables[PROJECTS[1]]
    detail = pd.concat(tables, axis=1)
    summary = pd.DataFrame({p: table.mean() for p, table in tables.items()}).T
    return summary[list(SCENARIOS.values())], detail, required.index[~valid].tolist()


def energy_section(daily, labels, out):
    summary, detail, excluded = annual_rollup(daily, labels)
    delta = summary.iloc[:, 1:].sub(summary.iloc[:, 0], axis=0)
    years = detail.index
    coverage = f"{len(years)} complete calendar years, {years.min()} to {years.max()}"
    gaps = [str(y) for y in excluded if years.min() < y < years.max()]
    if gaps:
        coverage += " excluding " + ", ".join(gaps)
    print(coverage, "Excluded years", excluded)
    print("Average annual generation (GWh/year)")
    print(summary.to_string(float_format=lambda x: f"{x:,.2f}"))
    print("Change from no restriction (GWh/year)")
    print(delta.to_string(float_format=lambda x: f"{x:+,.2f}"))
    summary.to_csv(out / "HCR_average_GWh_per_year.csv", index_label="Project")
    detail.columns = [" / ".join(c) for c in detail.columns]
    detail.to_csv(out / "HCR_annual_GWh.csv")
    return f"""<!doctype html><meta charset="utf-8"><title>Hills Creek | Hydropower</title>
<style>body{{font:16px/1.5 system-ui;color:#17364b;max-width:1300px;margin:2% auto;padding:1rem}}
table{{border-collapse:collapse;width:100%;font-variant-numeric:tabular-nums}}
th,td{{text-align:right;padding:10px;border-bottom:1px solid #bed1dd}}th:first-child{{text-align:left}}
thead{{background:#143955;color:white}}tbody tr:last-child{{background:#d9f2ec;font-weight:bold}}
p{{color:#435d6e}}h2{{font-size:19px;margin-top:32px}}h1{{line-height:1.2}}</style>
<h1>Hills Creek pool restrictions and hydropower</h1><p>{coverage} · Idealized ResSim estimates</p>
<h2>Average annual generation (GWh/year)</h2>
{summary.to_html(border=0,float_format=lambda x:f'{x:,.2f}')}
<h2>Change from no restriction (GWh/year)</h2>
{delta.to_html(border=0,float_format=lambda x:f'{x:+,.2f}')}
<p>Restrictions apply to Hills Creek. The 1,541 ft scenario represents no additional restriction.
Combined generation includes Hills Creek and Lookout Point only. Dexter is excluded.</p>
<p>Daily estimates use simulated pool elevation and outflow, fixed tailwater and efficiency,
turbine and generator capacity limits, and modeled spill adjustments. Annual energy sums daily
MW × 24 hours. These estimates do not account for actual outages or market dispatch.
Totals use unrounded values.</p>"""
