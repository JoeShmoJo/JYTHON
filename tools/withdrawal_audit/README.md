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
