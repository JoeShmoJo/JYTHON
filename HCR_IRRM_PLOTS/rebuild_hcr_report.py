"""Rebuild the HCR four-trial report from the plotting scripts and new run outputs."""
import argparse
import filecmp
import html
import json
import math
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory
from hcr_report_power import SPILL_CONFIG
from salem_years import salem_data
from plot_settings import apply_axis_titles, YEARS_AXIS_TITLE

PAGES = (
    ("plot_hcr_irrm_plotly.py", "HCR_IRRM_interactive.html", "Overview and annual plots"),
    ("plot_hcr_irrm_year_overlay.py", "HCR_IRRM_year_overlays.html", "Multi-year overlays"),
    ("plot_hcr_irrm_monthly_volume.py", "HCR_IRRM_monthly_volume.html", "Monthly volume"),
)
PAIR = '(("Hills Creek", "HCR"), ("Lookout Point", "LOP"))'
TRIO = '(("Hills Creek", "HCR"), ("Lookout Point", "LOP"), ("Blue River", "BLU"))'

JUNE_PLOTS = '''
from pathlib import Path as _OutputPath
for _trial, _frame in scope["data_by_scn"].items():
    if _trial in ("baseline", "alt1", "alt2", "alt3"):
        _frame.to_csv(_OutputPath("DSS_" + _trial + ".csv"), encoding="utf-8-sig")

def add_june_storage():
    runs = scope["data_by_scn"]
    aliases = scope["reservoir_alias_map"]
    excluded = scope["STORAGE_EXCLUDE_ALIASES"]
    usable = scope["compute_usable_storage_on_mmdd_by_year"]
    rank = scope["get_sorted_values_and_percent_time_met"]
    samples = {}
    for trial, frame in runs.items():
        floors = scope["min_con_by_scn"][trial]
        samples[trial] = pd.concat({
            alias: usable(frame, alias, 6, 1, floors).set_index("Year")["UsableStorage"]
            for alias in aliases.values() if alias not in excluded
        }, axis=1)
    groups = {
        "Hills Creek": ["HCR"],
        "Lookout Point": ["LOP"],
        "Hills Creek and Lookout Point Combined": ["HCR", "LOP"],
        "System": list(next(iter(samples.values())).columns),
    }
    pair = pd.concat({trial: frame[["HCR", "LOP"]]
                      for trial, frame in samples.items()}, axis=1).dropna()
    for name, group in groups.items():
        totals = pd.concat({
            trial: frame[group].sum(axis=1, min_count=len(group))
            for trial, frame in samples.items()
        }, axis=1).dropna()
        if name != "System":
            totals = totals.loc[totals.index.intersection(pair.index)]
        if totals.empty:
            raise ValueError(f"No shared June 1 usable storage for {name}")
        plot_storage({trial: rank(values.to_numpy()) for trial, values in totals.items()},
                     f"{name} Conservation Storage on June 1",
                     "Usable Storage (KAF)", None)
        print(f"{name}: {len(totals)} shared June 1 observations")

add_june_storage()
'''

ANNUAL_MAX_PLOTS = '''
def add_annual_maximum_elevation():
    for name, alias in (("Hills Creek", "HCR"), ("Lookout Point", "LOP"), ("Blue River", "BLU")):
        peaks = {}
        for trial, frame in scope["data_by_scn"].items():
            elevation = frame[f"{alias}_elev"].dropna()
            daily = elevation.groupby(elevation.index.normalize()).max()
            yearly = daily.groupby(daily.index.year)
            counts = yearly.count()
            days = [pd.Timestamp(int(year), 12, 31).dayofyear for year in counts.index]
            peaks[trial] = yearly.max().loc[counts == days]
        shared = pd.concat(peaks, axis=1).dropna()
        if shared.empty:
            print(f"No shared complete calendar years for {name} maximum elevations")
            continue
        curves = {}
        for trial, values in shared.items():
            levels, counts = np.unique(values.to_numpy(), return_counts=True)
            curves[trial] = (100 * np.cumsum(counts[::-1]) / len(shared), levels[::-1])
        add_plot(curves, f"{name} Annual Maximum Elevation",
                 YEARS_LABEL, "Maximum daily elevation (ft)")
        figures[-1].update_traces(mode="lines+markers", line_shape="vh", marker=dict(size=4))
        figures[-1].update_xaxes(range=[0, 100])

add_annual_maximum_elevation()

'''

def add_albany_misses(code):
    """Mirror the local Salem calculation in the temporary DSS helper only."""
    import ast
    title = "Minimum Flow Targets Missed per Year for Salem"
    if title.replace("Salem", "Albany") in code:
        return code
    lines = code.splitlines(keepends=True)
    for call in ast.walk(ast.parse(code)):
        if not isinstance(call, ast.Call) or getattr(call.func, "id", "") != "plot_targets_missed_multi":
            continue
        if not any(isinstance(n, ast.Constant) and n.value == title for n in ast.walk(call)):
            continue
        start = next((i for i in reversed(range(call.lineno - 1))
                      if re.match(r"\s*curves_salem_missed\s*[:=]", lines[i])), None)
        if start is None:
            break
        block = "".join(lines[start:call.end_lineno])
        if not all(key in block for key in ("SLM_flow", "SLM_target", "compute_targets_missed_by_year(")):
            break
        albany = (block.replace("SLM_flow", "ALB_flow").replace("SLM_target", "ALB_target")
                  .replace("curves_salem_missed", "curves_albany_missed")
                  .replace("Salem", "Albany").replace("9_Albany_", "9b_Albany_"))
        lines.insert(call.end_lineno, "\n" + albany + "\n")
        return "".join(lines)
    raise ValueError("Could not identify Salem missed-target calculation in plot_hcr_irrm_dss.py")


def stage_sources(plots, stage, sim, inputs):
    filenames = ["plot_hcr_irrm_dss.py", *(item[0] for item in PAGES)]
    for name in filenames:
        shutil.copyfile(plots / name, stage / name)
    helper = stage / filenames[0]
    code = helper.read_text(encoding="utf-8-sig")
    code, count = re.subn(r'(["\']Packard Creek["\']\s*:\s*)\d+(?:\.\d+)?', r'\g<1>1447', code)
    if count != 1:
        raise ValueError("Could not find the Packard Creek boat ramp in the DSS script")
    helper.write_text(add_albany_misses(code), encoding="utf-8")

    scenarios = {name: {"fpart": f"ALL_D-----{number}", "dss_path": str(sim / "simulation.dss")}
                 for number, name in enumerate(("baseline", "alt1", "alt2", "alt3"))}
    # The installed companion scripts read the overview setup before scope.update().
    overview = stage / PAGES[0][0]
    code = overview.read_text(encoding="utf-8-sig")
    anchor = 'exec(compile(definitions, str(source), "exec"), scope)'
    if code.count(anchor) != 1 or "\nscope.update(" not in code:
        raise ValueError("Could not find the overview scenario setup")
    setup = (
        f'\nscope["scenario_configs"] = {scenarios!r}\n'
        'labels["alt3"] = "BLU 1340\'"\n'
        'legend_ranks["alt3"] = 3\ncolors["alt3"] = "#7545a0"\n'
    )
    code = code.replace(anchor, anchor + setup)
    code = code.replace(PAIR, TRIO)
    code = code.replace('(("HCR", "HILLS CREEK"), ("LOP", "LOOKOUT POINT"))',
                        '(("HCR", "HILLS CREEK"), ("LOP", "LOOKOUT POINT"), ("BLU", "BLUE RIVER"))')
    code = code.replace('{"HCR_rule_elev", "LOP_rule_elev"}',
                        '{"HCR_rule_elev", "LOP_rule_elev", "BLU_rule_elev"}')
    code, count = re.subn(
        r'(def audit\(df, scenario, needed, attempted\):[\s\S]*?)(    data_by_trial\[scenario\] = [\s\S]*?)(\n    for key in sorted)',
        r'\1    data_by_trial[scenario] = df[[key for key in df if key in {"HCR_elev", "LOP_elev", "BLU_elev", "HCR_rule_elev", "LOP_rule_elev", "BLU_rule_elev"}]]\3',
        code, count=1,
    )
    if not count or "\nadd_september_storage()" not in code:
        raise ValueError("Could not find the overview data or September storage section")
    code = code.replace("\nadd_september_storage()", "\n" + JUNE_PLOTS + "\nadd_september_storage()", 1)
    code = code.replace("['annual-hcr', 'annual-lop']", "['annual-hcr', 'annual-lop', 'annual-blu']")
    code = code.replace('if alias == "HCR" and scenario in irrm:\n                level = irrm[scenario]',
                        'if (alias == "HCR" and scenario in irrm) or (alias == "BLU" and scenario == "alt3"):\n'
                        '                level = 1340 if alias == "BLU" else irrm[scenario]')
    code = code.replace('("Lookout Point", "LOP_elev"))',
                        '("Lookout Point", "LOP_elev"), ("Blue River", "BLU_elev"))')
    if "def add_annual_maximum_elevation(" not in code:
        code = code.replace("def annual_plots():", ANNUAL_MAX_PLOTS.replace("YEARS_LABEL", repr(YEARS_AXIS_TITLE)) + "def annual_plots():", 1)
    overview.write_text(code, encoding="utf-8")

    for filename, _, _ in PAGES[1:]:
        path = stage / filename
        code = path.read_text(encoding="utf-8-sig")
        if PAIR not in code and TRIO not in code:
            raise ValueError(f"Could not find the reservoir list in {filename}")
        code = code.replace(PAIR, TRIO)
        if filename == PAGES[2][0]:
            anchor = '\nchecks = '
            if anchor not in code:
                raise ValueError('Could not find the monthly plot insertion point')
            code = code.replace(anchor, (
                '\nimport json as _json\nfrom pathlib import Path as _StylePath\n'
                '_StylePath("style.json").write_text(_json.dumps([labels, colors, legend_ranks]), encoding="utf-8")\n'
                + anchor
            ), 1)
        path.write_text(code, encoding="utf-8")

    for module in ("hcr_report_power.py", "hcr_outlets.py", "hcr_spillway.py"):
        shutil.copyfile(Path(__file__).with_name(module), stage / module)
    for path in stage.glob("*.py"):
        compile(path.read_text(encoding="utf-8-sig"), str(path), "exec")


def add_box_key(layout, traces):
    """Use Plotly paper coordinates so the key survives zoom and PNG export."""
    boxes = [t for t in traces if t.get("type") == "box"]
    if not boxes:
        return
    extrema = all("lowerfence" in t and "upperfence" in t for t in boxes)
    mean = all(t.get("boxmean", "mean" in t) for t in boxes)
    rows = sum(t.get("showlegend", True) for t in traces)
    top = 24 + 24 * rows if layout.get("showlegend", True) else 16
    margin = layout.setdefault("margin", {})
    margin["r"] = max(196, margin.get("r", 0))
    layout["height"] = max(layout.get("height", 450),
                           top + 184 + margin.get("t", 100) + margin.get("b", 80))
    ink = "#304963"

    def draw(x0, y0, x1, y1, dash="solid", box=False):
        layout.setdefault("shapes", []).append(dict(
            type="rect" if box else "line", xref="paper", yref="paper",
            xsizemode="pixel", ysizemode="pixel", xanchor=1, yanchor=1,
            x0=x0, x1=x1, y0=-top-y0, y1=-top-y1,
            fillcolor="#dbe9f3", line=dict(color=ink, width=1.8, dash=dash)))

    draw(42, 0, 42, 36)
    draw(42, 114, 42, 150)
    draw(32, 0, 52, 0)
    draw(32, 150, 52, 150)
    draw(25, 36, 59, 114, box=True)
    draw(25, 84, 59, 84)
    labels = [(0, "Maximum" if extrema else "Upper whisker"),
              (36, "75th percentile"), (84, "Median"), (114, "25th percentile"),
              (150, "Minimum" if extrema else "Lower whisker")]
    if mean:
        draw(25, 60, 59, 60, dash="dot")
        labels.append((60, "Average"))
    for offset, text in labels:
        layout.setdefault("annotations", []).append(dict(
            xref="paper", yref="paper", x=1, y=1, xshift=66, yshift=-top-offset,
            xanchor="left", yanchor="middle", showarrow=False, text=text,
            font=dict(size=13, color=ink)))


def customize_page(content, javascript):
    # Also cover JS-created layouts outside literal Plotly.newPlot calls.
    content = content.replace("% of Years Storage Met or Exceeded", YEARS_AXIS_TITLE)
    decoder = json.JSONDecoder()
    edits = []

    def arg(offset):
        while content[offset].isspace():
            offset += 1
        return decoder.raw_decode(content, offset)

    for call in re.finditer(r'Plotly\.newPlot\(\s*(?=")', content):
        try:
            _, end = arg(call.end())
            trace_start = content.index(",", end) + 1
            traces, end = arg(trace_start)
            start = content.index(",", end) + 1
            layout, end = arg(start)
            config, end = arg(content.index(",", end) + 1)
        except ValueError:
            continue
        if not isinstance(layout, dict) or not isinstance(traces, list) or not isinstance(config, dict):
            continue
        apply_axis_titles(layout)
        if layout.get("showlegend") is not False:
            layout.setdefault("legend", {}).update(orientation="v", x=1.02, y=1,
                   xanchor="left", yanchor="top", borderwidth=0,
                   xref="paper", yref="paper", traceorder="normal", font=dict(size=13))
            margin = layout.setdefault("margin", {})
            margin["r"] = max(180, margin.get("r", 0))
        title = layout.get("title", {})
        title = title.get("text", "") if isinstance(title, dict) else title
        add_box_key(layout, traces)
        ylabel = layout.get("yaxis", {}).get("title", "")
        ylabel = ylabel.get("text", "") if isinstance(ylabel, dict) else ylabel
        if ylabel == "Monthly average generation (MW)":
            layout["yaxis"]["title"] = dict(text="Monthly generation (MW)")
        elif ylabel == "Monthly average release (cfs)":
            layout["yaxis"]["title"] = dict(text="Monthly release (cfs)")
        if re.search(r"boat ramp accessibility|accessible (?:boat )?ramps|boat ramps accessible",
                     f"{title} {ylabel}", re.I):
            axis = layout.setdefault("xaxis", {})
            if isinstance(axis.get("title"), dict):
                axis["title"]["text"] = "% of Year"
            else:
                axis["title"] = dict(text="% of Year")
            highest = max(
                (value for trace in traces for value in trace.get("y", [])
                 if isinstance(value, (int, float)) and math.isfinite(value)),
                default=0,
            )
            layout.setdefault("yaxis", {}).update(
                tickmode="linear", tick0=0, dtick=max(1, math.ceil(highest / 10)), tickformat="d"
            )
        if "xaxis2" in layout and "yaxis2" in layout:
            layout["xaxis"]["showticklabels"] = True
            config.setdefault("edits", {})["legendPosition"] = True
        config["modeBarButtonsToRemove"] = list(dict.fromkeys(
            [*config.get("modeBarButtonsToRemove", []), "toImage"]))
        # Apply after loading cached pages, including the legacy annual peak plots.
        changed = False
        for trace in traces:
            axis = layout.get("xaxis" + trace.get("xaxis", "x")[1:], {})
            label = axis.get("title", "")
            label = label.get("text", "") if isinstance(label, dict) else label
            if not re.search(r"%|percent", label or "", re.I):
                continue
            if trace.get("type", "scatter") not in ("scatter", "scattergl"):
                continue
            line = trace.get("line", {})
            if line.get("shape") in ("vh", "hv", "hvh", "vhv"):
                line["shape"] = "linear"
                changed = True
        if changed:
            edits.append((trace_start, start, json.dumps(traces) + ","))
        edits.append((start, end, json.dumps(layout) + ", " + json.dumps(config)))

    if not edits:
        raise ValueError("No Plotly charts were found in a generated page")
    for start, end, replacement in reversed(edits):
        content = content[:start] + replacement + content[end:]
    content = re.sub(r"BLU (?:1340&#x27;|1340')(?=</label>)", "Blue River IRRM 1340 ft", content)
    before, closing, after = content.rpartition("</body>")
    if not closing:
        before, closing, after = content, "", ""
    return before + "<script>" + javascript + "</script>" + closing + after


def fingerprint(paths):
    result = []
    for path in paths:
        info = path.stat()
        result.append([str(path.resolve()), info.st_size, info.st_mtime_ns])
    return result


def cached_files(cache, key, stage, generate):
    """Store only generated report files. Never run code from the cache."""
    from zipfile import ZipFile, BadZipFile, ZIP_DEFLATED
    from tempfile import NamedTemporaryFile
    cache.parent.mkdir(parents=True, exist_ok=True)
    signature = key()
    try:
        with ZipFile(cache) as archive:
            if json.loads(archive.read("key.json")) == signature:
                names = [n for n in archive.namelist() if n != "key.json"]
                for name in names:
                    if not re.fullmatch(r"(?:DSS_(?:baseline|alt[123])\.csv|page[0-2]\.html|style\.json|sections\.json|tables/[\w.-]+\.csv(?:\.gz)?)", name):
                        raise ValueError("Unexpected cache file")
                    archive.extract(name, stage)
                print("Reusing", cache.name, flush=True)
                return
    except (OSError, BadZipFile, KeyError, ValueError):
        pass
    print("Building", cache.name, flush=True)
    files = generate()
    if signature != key():
        raise RuntimeError("Source changed during report build. Retry after simulation finishes.")
    with NamedTemporaryFile(dir=cache.parent, delete=False) as tmp:
        temp = Path(tmp.name)
    try:
        with ZipFile(temp, "w", ZIP_DEFLATED, compresslevel=1) as archive:
            archive.writestr("key.json", json.dumps(signature))
            for path in files:
                archive.write(path, path.relative_to(stage).as_posix())
        os.replace(temp, cache)
    finally:
        temp.unlink(missing_ok=True)


def build_sources(stage, sim, inputs, cache):
    import hashlib
    from hcr_report_power import report_charts
    scripts = [stage / name for name in ["plot_hcr_irrm_dss.py", *(p[0] for p in PAGES)]]
    scripts_hash = [hashlib.sha256(p.read_bytes()).hexdigest() for p in scripts]
    style = stage / "style.json"
    pages = [stage / f"page{i}.html" for i in range(len(PAGES))]

    def generate_pages():
        for (script, filename, _), page in zip(PAGES, pages):
            subprocess.run([sys.executable, str(stage / script)], cwd=stage, check=True)
            matches = list(stage.rglob(filename))
            if len(matches) != 1:
                raise ValueError(f"Expected one generated {filename}, found {len(matches)}")
            shutil.copyfile(matches[0], page)
        return pages + [style] + [stage / f"DSS_{trial}.csv"
                                  for trial in ("baseline", "alt1", "alt2", "alt3")]

    cached_files(cache / "dss.zip", lambda: [scripts_hash, fingerprint([sim / "simulation.dss"])],
                 stage, generate_pages)

    def generate_tables():
        report_charts(sim, inputs, *json.loads(style.read_text(encoding="utf-8")), stage)
        return [stage / "sections.json", *(stage / "tables").iterdir()]

    sources = [sim / ("ALL_D" + (f"_trial{i}" if i else "") + ".csv.gz") for i in range(4)]
    sources += [inputs / n for n in [SPILL_CONFIG, "TailwaterElev.csv", "PowerhouseCapacity.csv",
                                     "PowerhouseEfficiency.csv", "ReleaseCapacity.csv"]]
    modules = [stage / n for n in ("hcr_report_power.py", "hcr_outlets.py", "hcr_spillway.py")]
    version = [hashlib.sha256(p.read_bytes()).hexdigest() for p in [style, scripts[1], *modules]]
    cached_files(cache / "operations.zip", lambda: [version, fingerprint(sources)], stage, generate_tables)
    return pages


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("plots", nargs="?", type=Path, default=Path(__file__).resolve().parent)
    parser.add_argument("watershed", nargs="?", type=Path)
    parser.add_argument("--inputs", type=Path, help="Hydropower input folder")
    args = parser.parse_args()
    plots = args.plots.resolve()
    if args.watershed:
        watershed = args.watershed.resolve()
    else:
        choice = plots / "watershed.txt"
        name = choice.read_text(encoding="utf-8-sig").strip() if choice.exists() else ""
        candidates = [d for d in plots.parent.iterdir()
                      if (d / "rss/HCR_IRRM_2027/simulation.dss").is_file()]
        if name and (plots.parent / name) in candidates:
            watershed = plots.parent / name
        elif len(candidates) == 1 and (not name or not (plots.parent / name).exists()):
            watershed = candidates[0]
        else:
            parser.error("Set watershed.txt to the sibling folder name containing "
                         "rss/HCR_IRRM_2027/simulation.dss. Found " + str(candidates))
    print("Watershed", watershed, flush=True)
    sim = watershed / "rss" / "HCR_IRRM_2027"
    inputs = (args.inputs or watershed / "scripts/ExternalPython/Hydropower_Estimate").resolve()
    spill_config = inputs / SPILL_CONFIG
    print("Spill configuration", spill_config, flush=True)
    for filename in (SPILL_CONFIG, "TailwaterElev.csv", "PowerhouseCapacity.csv",
                     "PowerhouseEfficiency.csv", "ReleaseCapacity.csv"):
        if not (inputs / filename).is_file():
            raise FileNotFoundError(inputs / filename)
    for path in [sim / "simulation.dss", sim / "ALL_D.csv.gz",
                 *(sim / f"ALL_D_trial{i}.csv.gz" for i in (1, 2, 3))]:
        if not path.is_file():
            raise FileNotFoundError(path)
    javascript = Path(__file__).with_name("hcr_report_export.js").read_text(encoding="utf-8")
    tabs, pages = [], []
    target = plots / "output" / "HCR_IRRM_Report.html"
    target.parent.mkdir(exist_ok=True)
    volumes = salem_data(watershed, target.parent)
    javascript = "window.hcrSalem = " + json.dumps(volumes, allow_nan=False) + ";\n" + javascript

    def add_tab(title, content):
        index = len(tabs)
        tabs.append(f'<button type="button" data-page="{index}">{title}</button>')
        pages.append(f'<template id="page-{index}"><iframe title="{title}" '
                     f'srcdoc="{html.escape(content, quote=True)}"></iframe></template>')

    with TemporaryDirectory(prefix="hcr-report-") as temp:
        stage = Path(temp)
        stage_sources(plots, stage, sim, inputs)
        raw = build_sources(stage, sim, inputs, plots / ".hcr_cache")
        for (_, _, title), page in zip(PAGES, raw):
            add_tab(title, customize_page(page.read_text(encoding="utf-8-sig"), javascript))
        energy, outlets, spillway = json.loads((stage / "sections.json").read_text(encoding="utf-8"))
        for title, page in [("Hydropower", energy), ("Regulating outlets", outlets),
                            ("LOP spillway", spillway)]:
            add_tab(title, customize_page(page, javascript))
        for table in [*(stage / f"DSS_{trial}.csv" for trial in ("baseline","alt1","alt2","alt3")),
                      *(stage / "tables").iterdir()]:
            destination = target.parent / table.name
            if not destination.exists() or not filecmp.cmp(table, destination, shallow=False):
                shutil.copyfile(table, destination)
    temporary = target.with_suffix(".tmp")
    temporary.write_text(
        '<!doctype html><html lang="en"><meta charset="utf-8">'
        '<meta name="viewport" content="width=device-width,initial-scale=1">'
        '<title>Hills Creek IRRM report</title>'
        '<style>body{margin:0;height:100vh;display:grid;grid-template-rows:auto 1fr;'
        'font:16px system-ui}nav{padding:10px;display:flex;gap:8px;flex-wrap:wrap}'
        'nav button{padding:7px 12px;color:#143955;background:white;border:1px solid #bed1dd;'
        'border-radius:5px;cursor:pointer}nav button[aria-pressed=true]{background:#143955;color:white}'
        'main{min-height:0}iframe{width:100%;height:100%;border:0}iframe[hidden]{display:none}</style>'
        '<body><nav>' + "".join(tabs) + '</nav><main></main>' + "".join(pages) +
        '''<script>
        const main = document.querySelector("main");
        const tabs = [...document.querySelectorAll("[data-page]")];
        const frames = new Map();
        function show(tab) {
          const id = tab.dataset.page;
          if (!frames.has(id)) {
            const template = document.querySelector("#page-" + id);
            const frame = document.importNode(template.content.firstElementChild, true);
            frames.set(id, frame);
            main.append(frame);
          }
          for (const [key, frame] of frames) frame.hidden = key !== id;
          for (const button of tabs) button.setAttribute("aria-pressed", button === tab);
        }
        for (const tab of tabs) tab.onclick = () => show(tab);
        show(tabs[0]);
        </script></body></html>''', encoding="utf-8",
    )
    os.replace(temporary, target)
    print(f"REPORT={target}")


if __name__ == "__main__":
    main()
