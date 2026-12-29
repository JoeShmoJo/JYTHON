# Hills Creek IRRM plots

Keep this folder alongside the watershed. Setup only copies files.
Double-click **Build_Report.cmd** or run
`python rebuild_hcr_report.py` in the plotting environment. The launcher uses
hydro13Nov2026 when installed and otherwise uses Python on PATH.

Edit **plot_settings.py** to change the percentage-of-years x-axis title.
The builder applies it to the interactive plots before PNG export.
The report is written to output/HCR_IRRM_Report.html in this folder.

The builder looks for a sibling with rss/HCR_IRRM_2027/simulation.dss,
ALL_D.csv.gz and ALL_D_trial1 through ALL_D_trial3.csv.gz. With multiple
watersheds, place the desired folder name on one line in watershed.txt.
The spill schedule is NEW_NTOM_BIOP_HCR_IRRM_1486.csv.
Keep hydropower input CSVs under scripts/ExternalPython/Hydropower_Estimate
inside the adjacent watershed. Build_Report.cmd ignores copies in the plotting folder.
Explicit paths still work via
`python rebuild_hcr_report.py PLOTS WATERSHED --inputs INPUTS`.

## Regulating outlet assessment

Build_Report.cmd includes Hydropower and Regulating outlets tabs in the main report. It also writes HCR_RO_*.csv
tables using the same watershed.txt, hydropower inputs and three HCR scenarios
as the annual energy summary. The rollups reuse the monthly hydropower calculations. The main report still needs simulation.dss. For each day the
turbine rating limits flow before the configured spill fraction is applied.
The MW rating limits generation only. The reported RO proxy equals total
outflow minus the resulting turbine flow. It includes spillway bypass.
The daily audit splits this residual into excess above turbine capacity,
incremental RO spill and incremental spillway spill, all in cfs.

Monthly boxes use one mean per complete calendar year including zero days.
Annual volume sums daily mean cfs times 86400/43560. The combined row sums
both projects and can count water twice. Positive changes mean more bypass.

## Report navigation

Use Jump to plot to find charts by topic within a tab. Legends start outside
the upper right of the plotting area. PNG export keeps the current view.
Monthly volume has its own tab. Hydropower groups the annual tables and
monthly plots together. Monthly Lookout Point generation includes Dexter,
while the annual Lookout Point totals exclude it.

## Daily data and repeat builds

Open output/Daily_baseline.csv or Daily_alt1.csv through Daily_alt3.csv in Excel.
Each row has the scenario and interval ending date. Columns include elevation,
generation, outflow, turbine flow and bypass components with units. Dexter uses
assumed elevation and Lookout Point outflow. DSS_baseline.csv and DSS_alt1.csv
through DSS_alt3.csv contain the overview input frames with their source index.
The daily operations dates use the existing one-day shift from archive midnight.

The first build creates .hcr_cache beside Build_Report.cmd. The DSS cache holds
generated pages and overview data. A separate operations cache holds tables and
chart sections. The builder checks source paths, sizes and modification times and
the relevant scripts. Changes to spill rules or trial archives only refresh operations.
An unchanged build still assembles HTML and restores missing CSVs. Keep the original
input files available. To force a clean read after replacing a file with identical
size and timestamp, rename .hcr_cache before building. Keep caches local.

## Year order

Year selectors default to their original order. Choose driest or wettest first
to see rank and February–August unregulated Salem volume in thousand acre-feet.
Rank 1 is the driest complete season among the listed years. Missing seasons
remain at the end. Sorting leaves the selected years and plot statistics intact.

A watershed-root Daily_Unreg.csv with Date and SLM_Unreg (daily cfs) takes
precedence. The portable fallback Salem_years.csv was derived with salem_years.volumes
from Willamette_FIRO commit 5e1c7592, Post_Process_Metrics/data/wat/20261221_095802/Daily_Unreg.csv.
See output/Salem_years.csv for all complete years ranked across the source record.
