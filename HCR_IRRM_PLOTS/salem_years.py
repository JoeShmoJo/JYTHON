"""Salem seasonal volumes following Willamette_FIRO rank_wat_storage.rank_flow."""
from pathlib import Path
import pandas as pd
import numpy as np


def volumes(path):
    daily = pd.read_csv(path, usecols=["Date","SLM_Unreg"], encoding="utf-8-sig")
    dates = pd.DatetimeIndex(pd.to_datetime(daily.Date, errors="raise"))
    if dates.empty or dates.hasnans or dates.has_duplicates or not dates.equals(dates.normalize()):
        raise ValueError(f"Expected unique daily Salem dates in {path}")
    flow = pd.Series(pd.to_numeric(daily.SLM_Unreg, errors="coerce").to_numpy(), index=dates)
    rows = []
    for year in range(dates.year.min(), dates.year.max()+1):
        season = flow.reindex(pd.date_range(f"{year}-02-01", f"{year}-08-31"))
        if np.isfinite(season).all() and season.ge(0).all():
            rows.append((year, season.sum() * (86400 / 43560 / 1000)))
    result = pd.DataFrame(rows, columns=["Year","Feb_Aug_KAF"]).sort_values(["Feb_Aug_KAF","Year"])
    result.insert(0, "Dry_rank", range(1,len(result)+1))
    return result


def salem_data(watershed, output):
    source = watershed / "Daily_Unreg.csv"
    if source.is_file():
        table = volumes(source)
    else:
        source = Path(__file__).with_name("Salem_years.csv")
        table = pd.read_csv(source)
    print("Salem Feb-Aug volumes", source, len(table), "complete years")
    dest = output / "Salem_years.csv"
    data = table.to_csv(index=False).encode()
    if not dest.exists() or dest.read_bytes() != data:
        dest.write_bytes(data)
    return dict(zip(table.Year, table.Feb_Aug_KAF))
