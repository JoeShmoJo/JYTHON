# Offline Willamette withdrawal audit

Run after CleanUp finishes, using CPython with NumPy and pandas. No Java, network,
DSS or Excel installation is needed. The current paired CSVs are enough to
replay withdrawal policies. They do not contain all inputs to the operations rules.

    python audit.py WATERSHED --simulation PostProcessWithdrawalsTest
    python audit.py WATERSHED --report PATH_TO_COMPUTE_JSON

The first form selects the newest ALL_D-----0 report. The second pins a compute
in its modelReports folder. Require the same F-part and compute ID, both CSVs,
identical physical input series and consecutive end-of-day timestamps. The date
is the day ending at 24:00. Drop the first all-zero release boundary and
Oct–Dec 1935. WY 1936 is partial. Feb 29 repeats Feb 28 schedule values.
Review dates before accepting totals. The audit cannot detect a common truncated
end date from continuity alone.

Preserve the compute JSON, the priority and shared CSVs, and the named schedules,
regression and support CSVs together. inputs.json identifies the exact files read
by SHA-256. They are local copies at audit time. Later schedule edits can explain
differences. Repeating the audit replaces tables only in audit_<compute tag>.

## Follow a day through the audit

1. Check projects.csv and project_year.csv, then open the project CSV for dates
   of interest. missing_limit and unexpected_limit compare rule availability to
   regression dates and activation. The reference network has no Hills Creek cut
   rule. The current cut script leaves unlisted dictionary entries enabled despite
   its log message. Inspect effective activation when using per-project settings.
   The audit flags caps below the lowest scheduled tributary minimum. It uses
   the supplier CSV used for internal augmentation. Check any run-specific
   overrides against the logged supplier list.
2. For most projects combined should equal the scheduled minimum plus withdrawal
   demand. The larger of combined and augmentation is the uncut target. A numeric
   zero limit binds, a blank means no recorded cap. cut_days counts actual target
   reductions over 0.01 cfs, independent of demand. aug_cut_days counts those
   where augmentation also exceeds combined by over 0.01 cfs.
   above_active_cap and below_capped_target flag physical departures over 0.1 cfs
   for investigation, including possible higher-priority rules. These are not
   automatic violations. Green Peter rule outputs and Foster release refer to
   different pools, so these physical comparisons are omitted there.
3. Project shortage AF is scheduled demand less credit by each policy.
   priority_only and shared_only count positive shortages over 0.01 cfs for
   exactly one policy. Inspect shared_only together with aug_controls.
4. Independent Excel weights, storage components and historical network attachment
   points drive both replay CSVs. Each signed site flow is its rounded schedule
   less the storage-supported part times the weighted shortfall. The permit
   component remains unchanged. Returns use their own monthly storage shares
   and same-day curtailment. Each site is checked against Jython before verifying
   junction balances. annual.csv sums the signed replays in acre-feet by water
   year. A positive difference means more net water removed under shared.
5. mismatches.csv gives counts and first examples. Exit 2 indicates differences,
   exit 1 means incomplete audit. Missing-cap days and physical departures are
   diagnostics even when the accounting agrees. Compare samples to native plots
   to verify record selection. Zero mismatches cannot prove rule precedence.

reference.json is a frozen 2070 lookup compiled from the original workbook and
the former diversion network. To rebuild from a checkout containing both Git
objects, run reference.py with openpyxl. The audit never imports the Jython
helper or its lookup. The same fixed release time series can be used to test
accounting changes, but changes to physical operations require simulation.

## Optional input reconstruction

Pass --inputs FILE for a supplemental daily CSV with compute_id,project,date
(YYYY-MM-DD) and any complete group below. Supply one row per audited project
per day. Use precise native values from the same compute. Only groups with
their first column populated are checked. No automatic DSS extraction occurs.

* Cuts require unreg30_kaf (the exact antecedent volume used by the regression),
  prev_storage_af, sep_target_af (MinConStor), inflow_cfs, curve_af and for
  Lookout Point hcr_prev_af and hcr_target_af. The replay applies the
  two-standard-error hedge and historical minimum, draws to Sep 30 inclusive,
  then takes the maximum of zero, the minimum flow floor, the curve release
  and the forecast-based release. The native antecedent volume is held in
  memory, so verify any reconstruction from unregulated flow against the
  model's averaging convention.
* Internal augmentation requires salem_cfs, albany_cfs (project-specific
  MinReleaseFor requests), buffer_af, prev_storage_af and inflow_cfs.
  This checks the final maximum and storage buffer calculation. Recreating
  the two upstream allocation requests or external forecasts is outside this check.
* Green Peter requires foster_local_cfs (Foster_IN FLOW-CUMLOC), foster_curve_af
  and foster_prev_curve_af. Assumes downstream refill days zero as in the
  reference scripts. Supply Green Peter outflow separately for physical diagnosis.

The optional reconstruction tolerance is 0.1 cfs. Schedule and floor checks
use 0.05 cfs for native rule values and 1e-5 for accounting arithmetic.

## Step-by-step decision audit for the saved 2000–2010 test

Run `python cases.py WATERSHED` for the pinned ALL_D compute ending in d6329e.
The default simulation is PostProcessWithdrawalsTest. Use --dss PATH to name
a separate, closed copy of the original test DSS. Never select a live POR file.
The tool copies the DSS to a temporary directory and opens the copy read-only
with pydsstools 3.1.0. It skips the default file when a newer report exists
in that folder. A copy cannot restore records overwritten by a later run.
The CSV analysis remains available without DSS. Each invocation creates a
new cases subfolder beside the paired audit tables.

1. Verify the run and evidence. Check both CSVs, the report ID, 3,652 retained
   days, and mismatches.csv. catalog.csv lists every DSS pathname. coverage.csv
   shows attempted daily records, usable days and read errors. Check the selected
   F-part, project names and units. Evidence is associated by F-part, dates,
   outflow and rule-series agreement within 0.05 cfs plus floating precision.
   This is a consistency check, not proof of identity. Never infer that an
   absent record means a zero release. Green Peter also needs its own outflow
   and matching Foster outflow for physical examples.
2. Filter scenarios.csv by project, case and driver. BiOp is the greater of
   the recorded combined minimum and the augmentation rule result after internal
   limits. The raw Salem/Albany requests before buffer limits may be larger.
   Check unmet_augmentation_cfs separately. A populated cap can be nonbinding.
   At-cap classification allows 0.1 cfs. Compare cap_reduction_pct to
   actual_shortfall_pct. The former alone controls shared accounting.
3. Open walkthrough.txt and site_examples.csv. For each case and controlling
   request the tool samples the largest percentage cuts, then largest physical
   shortfalls by project on positive-demand days. All sites for these selected
   dates are listed. Missing categories have no comparable examples. Returns
   are positive magnitudes here and negative in the source CSV. The shared
   reduction at one project is multiplied by its fixed reach share and added
   to the other suppliers' effects. Apply the resulting loss only to the
   storage-backed portion of each schedule. The protected shares differ for
   diversion and return. The priority result is a separate comparator.
4. For a below-target example, open the matching project evidence CSV on that
   day and adjacent days. Check reservoir versus dam FLOW-DECISION, FLOW-MAXLIM,
   FLOW-MINLIM, RULEID, CONSTRAINTID and ZONEID. Compare FLOW-MAX and FLOW-SPEC
   candidates, storage, pool inflow, guide curve and elevation. The report's
   rule_inventory.csv contains zone membership and priority when available.
   Do not assume recorded IDs equal inventory indices. Confirm the ID mapping
   and binding constraint in the ResSim decision report or release decision
   display. A matching numeric rule alone cannot resolve ties or higher-priority
   overrides. Missing evidence leaves the cause unresolved.
5. For Green Peter, inspect Foster local flow and change in Foster guide-curve
   storage alongside Green Peter decision and outflow. Do not compare Foster
   outflow directly with a Green Peter cap. The existing priority accounting
   continues to evaluate the downstream Foster target.
