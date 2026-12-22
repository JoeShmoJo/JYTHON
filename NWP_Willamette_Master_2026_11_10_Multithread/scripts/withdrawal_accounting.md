# WithdrawalAccountingSV native post-process pilot

Use a pilot alternative with demand included in the release targets and
explicit diversions removed. The report uses the native CleanUp tab like
PostProcess_CSV. It does not edit DSS, route flows or change operating rules.

## Windows installation

Close ResSim. Use the Windows checkout containing this revision. Change $live
if the operating watershed is elsewhere. The block copies only the helper and
prints the three editor source paths. A missing withdrawalAccounting setting
defaults to off, just like the false entry in scripts/alt_config/_default.txt.

If you installed the earlier controller version, move externalSVs/WithdrawalAccountingSV.py
and any matching compiled file outside scripts, remove its compute options row
and remove any earlier custom withdrawal hook from ControllerExternalSV.cleanup.
Keep the existing controller and its other registrations. The controller
auto-discovers matching module names even without a CSV entry.

```powershell
$ErrorActionPreference = 'Stop'
Set-Location -LiteralPath 'C:\Projects\A_Recent_Projects\JYTHON'
$src = 'NWP_Willamette_Master_2026_11_10_Multithread'
$live = Join-Path $PWD 'NWP_Willamette_Master_2026_12_22_WATruns'
$module = 'scripts/withdrawal_accounting.py'
$network = "$src/rss/networks/Default/scripts"
$tabs = foreach ($phase in 'init','main','cleanup') { "$network/WithdrawalAccountingSV_$phase.py" }
$paths = @("$src/$module") + $tabs
git ls-files --error-unmatch -- $paths
if ($LASTEXITCODE -ne 0) { throw 'Missing tracked pilot files.' }
git diff --exit-code --stat HEAD -- $paths
if ($LASTEXITCODE -ne 0) { throw 'Review local source differences first.' }
$external = Join-Path $live 'scripts/externalSVs'
$checks = @("$external/ControllerExternalSV.py","$external/_externalSV_Compute_Options.csv")
if ((Get-ChildItem -LiteralPath $external -Filter 'WithdrawalAccountingSV*') -or
    (Select-String -LiteralPath $checks -Pattern 'withdrawal_accounting|withdrawalAccounting')) {
    throw 'Review the previous controller installation before continuing.'
}
$target = Join-Path $live $module
$source = Join-Path $src $module
if ((Test-Path -LiteralPath $target) -and
    ((Get-FileHash -LiteralPath $source).Hash -ne (Get-FileHash -LiteralPath $target).Hash)) {
    throw "Preserve and review the existing $target first."
}
if (!(Test-Path -LiteralPath $target)) { Copy-Item -LiteralPath $source -Destination $target }
$summary = @("Module $target") + $tabs
$summary
$summary | Set-Clipboard
```

## ResSim editor

Use the existing WithdrawalAccountingSV in Default. Select Jython Script,
Code for both parameter fields, and check **Compute As Post Process**.
Replace the tabs with their corresponding files from the printed paths.
Initialization returns Constants.TRUE. Main contains only pass. CleanUp
imports postprocess from withdrawal_accounting and calls postprocess(network).
No Big Cliff initialization or controller registration is needed for this SV.
Save the network, update the simulation from it and restart ResSim.

Add this line to the pilot alternative override (e.g. scripts/alt_config/ALL_D.txt).

```hjson
withdrawalAccounting: true
withdrawalConfigCSV: "scripts/externalRules/WithdrawalConfig.csv"
diversionConfigCSV: "scripts/externalRules/DiversionConfig_ALT.csv"
```

Run a short summer compute. Verify one Withdrawal accounting message and one
report for this compute. The offline test executes the native scripts with
simulated inputs and cannot verify ResSim scheduling with the checkbox enabled.
If no report appears, check the simulation's network version, effective flag,
and log for import errors or missing CleanUp execution. Remove the override
and repeat to check that the new compute ID produces no report.

Look beside the simulation DSS for withdrawals_<sanitized F-part>_<compute ID>.csv.
Match the ID to the current modelReports JSON and check the row count and
timestamps against the computed Flow-OUT series. A .partial file indicates an
incomplete write. Invalid releases or mismatched axes fail cleanup when enabled.

## Local control point QA

Use these overrides only in a network with physical diversions removed.
Avoid duplicate keys. Flow cuts are optional for accounting. Confirm the
effective schedules in the matched report. The None schedules are unsuitable
for testing summer deliveries.

Each of 19 original junctions has __original, __withdrawn, __returned and
__adjusted in cfs. The positive returned magnitude is the opposite sign of
the individual Return columns. Adjusted = original - withdrawn + returned.
These are independent same-step corrections, with no propagation or routing.
For example, Detroit_OUT loses Diversion 3, and No Santiam_at Mehama gains
Return 3. Salem includes its own local adjustments only. Do not interpret
these as cumulative downstream impacts or actual augmentation deliveries.
Negative results remain visible and trigger a count in the log.
For each row, sum original minus adjusted across the 19 points and compare
with the signed sum of all Diversion and Return columns, allowing rounding.

## Interpretation

Each timestep uses the release at the pool, except Green Peter uses Foster
outflow because the target is at Foster. Check that Detroit at 1,368 cfs on
July 2 with shipped schedules gives minimum 1,200, demand 336, delivered 168,
shortage 168, fraction 0.5, Diversion 3 at 73 and Return 3 at -27.5 cfs.

* Minimum gets first priority. Any deficit below it is reported separately.
* Demand gets the remaining flow up to its scheduled amount.
* above_combined is surplus potentially available to Salem and Albany.
  It does not identify the purpose of a release or measure mainstem compliance.
* The numbered fractions use summed deliveries divided by summed demands
  over participating projects upstream of each diversion in the exported
  network. Each matching return gets the same fraction and keeps its negative
  sign. Positive site flows are withdrawals. All flows are cfs.
* Zero group demand leaves schedules unchanged, including winter returns.
  Do not use this as a zero-diversion scenario. February 29 uses February 28.
* Groups overlap and include serial projects. The fractions approximate
  availability without travel time, return lags or a source-to-site water
  balance. Site reductions need not sum to reservoir shortages. Revisit these
  weights against the demand workbook before using results for allocation.

From scripts, run `jython -B externalRules/_offline_tests/check_withdrawal_accounting.py`
for synthetic network checks with the shipped tables and network export.
