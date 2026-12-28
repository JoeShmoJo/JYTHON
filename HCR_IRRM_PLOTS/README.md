# Hills Creek IRRM plots

Keep this folder alongside the watershed. Copy the four original
`plot_hcr_irrm_*.py` scripts (dss, plotly, year_overlay, monthly_volume)
here once from the briefing folder. Double-click **Build_Report.cmd** or run
`python rebuild_hcr_report.py` in the plotting environment. The launcher uses
hydro13Nov2026 when installed and otherwise uses Python on PATH.

Edit **plot_settings.py** to change the percentage-of-years x-axis title.
The builder applies it to the interactive plots before PNG export.
The report is written to HCR_IRRM_Report.html in this folder.

The builder looks for a sibling with rss/HCR_IRRM_2027/simulation.dss,
ALL_D.csv.gz and ALL_D_trial1 through ALL_D_trial3.csv.gz. With multiple
watersheds, place the desired folder name on one line in watershed.txt.
Keep hydropower input CSVs under scripts/ExternalPython/Hydropower_Estimate
inside the watershed or in Hydropower_Estimate inside this folder.
Explicit paths still work via
`python rebuild_hcr_report.py PLOTS WATERSHED --inputs INPUTS`.
