# WithdrawalAccountingSV daily accounting

At CleanUp, WithdrawalAccountingSV calls withdrawal_accounting.py to read daily
releases and rule outputs. Priority credits releases above tributary minimum.
Shared applies the percent cut from the larger of combined minimum and
augmentation. Supplier weights from withdrawal_allocations.py scale only
storage-supported withdrawals and returns. Routing stays unchanged. DSS publication is optional.

For daily shared output use `withdrawalShortfallMethod: "shared"` and
`withdrawalWriteSharedDSS: true` in ALL_D. The installer flag `--shared-dss`
updates only those settings and the accounting helper on an existing installation.
CleanUp writes raw junction FLOW to the current F-part plus `-BeforeDiversions`
before changing native FLOW values in the compute window. Later consumers
of those records see processed flows. Never apply the same withdrawals again.
Test in a separate simulation. After finalization run
`python tools/withdrawal_audit/verify_shared_dss.py PATH_TO_COMPUTE_JSON`
to check the two sets of daily records against the shared CSV.

Both CSVs report local control-point flow as `__original = __raw - __withdrawn
+ __returned` in cfs. Legacy files used `__original` for raw flow and
`__adjusted` for processed flow. Use the updated audit and review tools for both.

Keep the working native CleanUp call to `withdrawal_accounting.postprocess(network)`.
With ResSim closed, use tools/install_withdrawal_methods.py on the watershed root.
The installer verifies the expected rule return sites, backs up changed files,
removes legacy observation calls from local rules and adds the method to ALL_D if absent.
Existing explicit choices are preserved. Restart ResSim after installation.

Use a daily alternative with diversion elements removed. The 2070 site mix is
specific to the non-Base workbook at 28bd121. Configure scripts/alt_config/ALL_D.txt
with one entry for each setting.

```hjson
withdrawalAccounting: true
withdrawalShortfallMethod: "both"
withdrawalConfigCSV: "scripts/externalRules/WithdrawalConfig.csv"
diversionConfigCSV: "scripts/externalRules/DiversionConfig_ALT.csv"
```

* **priority** (default) retains tributary minimum first. The project fraction is
  (actual release minus tributary minimum) divided by the withdrawal target,
  bounded to 0–1. Zero demand receives fraction 1. Use Foster outflow for Green Peter.
* **shared** uses the native daily combined minimum and mainstem augmentation
  rule outputs. Divide the cuts maximum by the larger target and cap at 1.
  A zero target or inactive cut gives fraction 1. A zero active limit against a
  positive target gives fraction 0. Actual release remains diagnostic only.
  Green Peter uses its own rule outputs after the Foster mass balance.
* **both** runs each accounting method on the same compute. No rule value is
  changed. No routing or DSS modification occurs. Shared delivery is an accounting
  assumption and can exceed physically available release.

All reads and accounting happen in CleanUp. The three operating scripts are
unchanged from before the observation pilot. The previous observation module
can remain unused on disk. The active run provides daily TSRecords through
getTSRecordByPathParts with parameter FLOW-SPEC and names formed from the
project, a hyphen and Combined Min Trib, MainstemFlowAug or Min Flow Cuts.
The script reads arrays once per rule without reopening DSS. Verify record
availability in the simulation output settings. CleanUp uses the active
MainstemFlowAugSV supplier list. For nonparticipants or disabled augmentation,
the augmentation target is zero and the combined minimum sets the target.
A participating project still requires its augmentation record. A missing required record or
misaligned axis stops shared reporting. Hills Creek has no cut rule in the
reference network. Disabled limits are ignored. HEC undefined cut samples
mean no cap, while a numeric zero is a binding cap for a positive target.
Check the logged counts and compare selected dates against ResSim rule plots
before interpreting the policy results.

For each reach, use the storage-weighted mean of its supplier fractions.
Green Peter includes Foster. Reach 11 excludes Fall Creek. Reach 1 up and down
use the same supplier mix on their own schedules. The unexplained Reach 1
difference is never assigned to either site. The monthly protected fraction
is the MI permits value divided by the unrounded live value at the corresponding
Div-Return Paste reference, separately for diversion and return. Apply this
mix to the rounded schedule. Only the balance is reduced. This assumes same-day
scaling for storage-supported returns. Rebuild the lookup before changing scenarios.

## Outputs and checks

Priority writes withdrawals_<F-part>_<compute ID>.csv (205 columns). Shared adds
the prefix shared_ and 40 fields (combined, augmentation, limit, target for ten
projects). Blank limits indicate no recorded cap. Minimum deficit and above
combined remain physical diagnostics. Junction values use raw flow minus local
withdrawals plus local returns, retaining negative results for inspection.

Run tools/withdrawal_review.py with the watershed root. It matches the newest
ALL_D-----0 compute ID in PostProcessWithdrawalsTest, checks schedules, shares,
arithmetic and junction balances, and builds one dashboard per method. Both
also writes daily comparison_cfs and water-year comparison_AF tables next to
the priority report. Positive shared minus priority net means more net water
removed under shared. Review excludes an initial all-zero release boundary
and Oct–Dec 1935 only. Include an explicit method in the effective configuration
so the reviewer can distinguish legacy outputs. Avoid the old helper installer.

Run the Jython test from scripts with
`jython -B externalRules/_offline_tests/check_withdrawal_accounting.py`.

## Internal mainstem augmentation with scheduled net demand

After removing explicit diversions, set `mainstemFlowAugIncludeWaterSupply: true`
in the active alternative. The targeted installer enables it in ALL_D. False
or absent preserves the original operation. External augmentation inputs are
left unchanged. This option assumes separate water supply and hydrologic inputs.

Use full scheduled diversions and signed returns from diversionConfigCSV,
including permits. No feedback from subsequent curtailments or routing delay.
At Albany include Diversions 5–15 and Returns 6–15. Reach 5 returns at Salem.
At Salem include Diversions 2–15 and Returns 2–15, crediting returns at the
junction before the local Reach 1 up diversion. Neither Wilsonville return
is credited. These are cumulative adjustments. Never add Albany to Salem.

The original MinFlowTarget stays available for compliance checks. Each active
target increases by positive net depletion on its own date. Net returns cannot
lower the target and a zero target stays inactive. The operating target is the
larger of today's adjusted target and the adjusted target three days ahead.
NetFlowAdjustment-Salem/Albany records today's applied increment and
OperatingFlowTarget-Salem/Albany records the resulting lookahead target.
Existing incidental-flow credits, allocation, maximum releases, storage buffers,
the higher-of-two project request, and flow cuts remain in force. Actual
delivery can be lower. Run a new compute to evaluate reservoir responses.

From scripts, test with `jython -B externalRules/_offline_tests/check_mainstem_net.py`.
