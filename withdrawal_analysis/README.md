# Who supplies each Willamette demand?

Open **explorer.html** locally in a browser. Start with July, Detroit and Reach 3. Click a cell reference, then follow its inputs back to the original values. The explorer contains 8,266 cells traced from selected outputs and checks. A literal input is the end of the Excel trail. It cannot identify the source of a pasted number.

## Which scenario is in ResSim?

The unsuffixed sheets match the 2070 schedules in the repository. The comparison uses the workbook saved in commit 28bd121 and the tracked Multithread watershed schedules. It checks every day of a 365-day schedule after rounding to whole cfs. Green Peter includes Foster in the project CSV. The separate Foster column is blank.

|Schedule|Values checked|2070 differences|Base differences|
|---|---:|---:|---:|
|WithdrawalConfig.csv (10 project columns)|3,650|0|1,530|
|DiversionConfig_ALT.csv (16 diversions and 16 signed returns)|11,680|0|6,160|

## How storage demand is divided

For each reach, sum agricultural and municipal/industrial (M&I) storage demand in acre-feet. Convert to cfs by multiplying by 43,560 and dividing by seconds in the month. Divide each eligible project's fixed storage volume by the eligible group total. Multiply the reach demand by each share, then sum down each project column. The shares do not respond to simulated pool levels. The April–October totals are in `Flow to meet Demand!D186:N192`.

|Reach|Suppliers and approximate percentages|
|---|---|
|1|All 11 projects, weighted by 1,591,498 acre-feet of storage|
|2|Detroit 50.62, Green Peter 44.92, Foster 4.46|
|3|Detroit 100|
|4|Green Peter 90.97, Foster 9.03|
|5|Reach 1 group excluding Detroit, Green Peter and Foster|
|6|Fern Ridge 100|
|7|Reach 5 group excluding Fern Ridge|
|8|Cougar 63.44, Blue River 36.56|
|9|Hills Creek 26.84, Lookout Point 44.71, Fall Creek 15.57, Cottage Grove 3.95, Dorena 8.93|
|10|Hills Creek 30.81, Lookout Point 51.32, Fall Creek 17.87|
|11|Hills Creek 37.51, Lookout Point 62.49|
|12|Fall Creek 100|
|13|Cottage Grove 30.68, Dorena 69.32|
|14|Dorena 100|
|15|Cottage Grove 100|

### Follow July through Detroit

Detroit storage is 436,000 less 154,400 = 281,600 acre-feet (`StoragePercents!E43`). Its share varies because each reach has a different set of suppliers.

|Reach|Reach cfs|Detroit share|Detroit cfs|Flow to meet Demand|
|---|---:|---:|---:|---|
|1|1,254.060|17.694%|221.894|I9|
|2|41.555|50.620%|21.035|I21|
|3|93.028|100%|93.028|I33|

The July sum in I189 is 335.957 cfs, rounded to 336. I33 multiplies I28 by C33. Follow C33 through Project Shares L13 and E13, DiversionList I8 and 2070AgMI K76. The 5,720.064 acre-feet there combines 3,408.970 agricultural and 2,311.093 M&I acre-feet before rounding.

### Why the diversion is larger

`Div-Return Paste!I11` follows the live diversion series through `2070AgMILive!L76`. July Reach 3 adds 3,226.794 acre-feet of permits (52.479 cfs) to the storage component, giving 145.507 cfs gross. The signed return in I33 on the paste sheet is −55.065 cfs. See the note in `MI permits!E69` excluding these permits from specified storage releases.

The workbook calculates annual return volumes by sector (20% agriculture, 55% M&I including permits), then distributes them using monthly profiles. Inspect K84 and B85:B96 on the sector sheets. A return can occur in a month with zero storage demand. Same-day proportional return cuts would be a modeling assumption.

## Annual reconciliation before rounding

The 2070 project total is 388,113.945 acre-feet (O195), compared with 29,163 for Base. The 2070 site schedules total 368,664.999 gross less 123,408.941 returned = 245,256.058 net acre-feet. To reconcile gross, add 60,596.538 permit acre-feet to project demand and subtract the following two differences.

* Reach 1 accounts for 273,720.722 acre-feet of storage demand, about 70.5% of the total. On 2070AgMILive, E81 includes permits and totals 299,934.011. AU13 (1b down) plus AR13 (1c up) totals 219,896.071. The 80,037.940 difference splits into 27,314.266 between E81 and AL13, traceable to different M&I inputs on 2070MI, and 52,723.674 between AL13 and the two sites. The paste sheet marks 1a unavailable in rows 7 and 29. Assigning the full gap to 1a is unsupported. Excluding permits, the corresponding E81 less AU13 and AR13 on 2070AgMI is 70,377.51 acre-feet.
* Reach 9 has 7.544 agricultural acre-feet in October (2070Ag AC79) and zero in the pasted diversion schedule (L17).

Separately, 2070AgMI B81 is 9 acre-feet below the reach sum. Use the reach sum to reproduce O195. These discrepancies alone cannot explain any specific simulated flow deficit.

## Implications for withdrawal accounting

Keep the existing priority order. For a positive project target, divide release remaining after the tributary minimum by the target and bound the fraction to 0–1. Apply the same fraction to both Green Peter and Foster where only a combined release is available. For each reach, sum its project contributions multiplied by each project's delivered fraction. Use unrounded shares with the rounded ResSim target as the fraction denominator to avoid artificial shortfalls at full delivery.

The pilot weights projects by their total monthly targets, which include obligations to other reaches. It also includes Fall Creek for Reach 11. The workbook assigns that reach only to Hills Creek and Lookout Point (D124:E124). A Fall Creek cut alone should leave Reach 11 unchanged under this allocation.

Keep permit amounts separate until a curtailment rule is chosen. Resolve the Reach 1 split before assigning its full shortfall to two sites. Decide whether to recompute returns by sector or retain a same-day approximation. Excel provides scheduled allocations, without a shortage priority among water users.

## Audit tables

* **shares.csv** gives each eligible project, fixed share, monthly contribution and cell address.
* **site_schedules.csv** gives gross diversions and signed returns with source cells.
* **monthly_bridge.csv** reconciles reach storage, permits and site volumes in acre-feet. Returns are positive magnitudes here.
* **comparison.csv** counts daily differences by month and schedule column.

To reproduce the tables and explorer from the branch root, run `python withdrawal_analysis/build.py` with Python 3 and openpyxl. The script reads cached workbook values and parses formula references. Recalculate and save any edited workbook in Excel first. The narrative and examples describe the uploaded snapshot. No ResSim files are changed.
