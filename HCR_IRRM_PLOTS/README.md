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
