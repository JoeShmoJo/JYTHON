"""Monthly idealized hydropower from the POR trial archives."""
from calendar import month_abbr
import csv

import numpy as np
import pandas as pd
import plotly.graph_objects as go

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
            rules[alias].append((start.month * 100 + start.day, end.month * 100 + end.day,
                                 operation, threshold, share))
    if any(not entries for entries in rules.values()):
        raise ValueError(f"Expected HCR, LOP, and DEX spill rules in {path}")
    return rules


def power_charts(sim, inputs, labels, colors, legend_ranks):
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
    rules = read_rules(inputs / "NEW_NTOM_BIOP_02APR2025_CONFIG.csv")

    ratings = {}
    for name in PLANTS:
        for table, column in ((penstocks, "cfs"), (capacity, "mw")):
            points = table.loc[table["plant"].eq(name), ["elev", column]].sort_values("elev")
            if len(points) < 2 or points["elev"].duplicated().any():
                raise ValueError(f"Missing or duplicate {column} curve for {name}")
            ratings[name, column] = (points["elev"], points[column])

    def daily_mw(name, dates, frame):
        elevation = frame[f"{name}__Elev"].to_numpy()
        outflow = frame[f"{name}__Flow-OUT"].to_numpy()
        month_day = dates.month * 100 + dates.day
        spill = np.zeros(len(dates))
        matched = np.zeros(len(dates), dtype=bool)
        for start, end, operation, threshold, share in rules[PLANTS[name]]:
            season = ((month_day >= start) & (month_day <= end) if start <= end
                      else (month_day >= start) | (month_day <= end))
            active = season & (elevation < threshold if operation == "<" else elevation > threshold)
            if np.any(matched & active):
                raise ValueError(f"Overlapping spill rules for {name}")
            matched |= active
            spill[active] = share
        turbine_flow = np.minimum(outflow, np.interp(elevation, *ratings[name, "cfs"], left=0))
        head = np.maximum(elevation - tailwater[name.casefold()], 0)
        operating_mw = MW_PER_CFS_FT * efficiency.loc[name] * turbine_flow * head
        limit = np.interp(elevation, *ratings[name, "mw"], left=0)
        return np.minimum(operating_mw, limit) * (1 - spill)

    columns = [f"{name}__{field}" for name in ("Hills Creek", "Lookout Point")
               for field in ("Elev", "Flow-OUT")]
    monthly = {"Hills Creek": {}, "Lookout Point + Dexter": {}}
    for number, trial in enumerate(TRIALS):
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
        power = {name: daily_mw(name, dates, frame) for name in PLANTS}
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
        plots.append(figure.to_html(full_html=False, include_plotlyjs=False,
                                    config={"displaylogo": False}))
    return plots
