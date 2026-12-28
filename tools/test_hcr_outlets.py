"""Run from the repo with the HCR report dependencies."""
import sys
import tempfile
import unittest
from pathlib import Path
import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "HCR_IRRM_PLOTS"))
from hcr_report_power import daily_operations
from hcr_outlets import AF, SCENARIOS, aggregate, load


class OutletTest(unittest.TestCase):
    def test_spill_and_volume(self):
        inputs = ROOT / "NWP_Willamette_Master_2026_12_07_HCR_1486/scripts/ExternalPython/Hydropower_Estimate"
        dates = pd.date_range("1999-01-01", "2001-12-31")
        labels = dict(zip(("alt2", "baseline", "alt1"), SCENARIOS.values()))
        with tempfile.TemporaryDirectory() as folder:
            for n in range(3):
                frame = pd.DataFrame({"Timestamp": dates + pd.Timedelta(days=1),
                    "Hills Creek__Elev": [1443,1480,1443][n],
                    "Lookout Point__Elev": 880 if n == 1 else 910,
                    "Hills Creek__Flow-OUT": [1000,2000,1100][n],
                    "Lookout Point__Flow-OUT": 1400})
                if n == 1:
                    frame = frame.drop(5)
                frame.to_csv(Path(folder)/("ALL_D.csv.gz" if not n else f"ALL_D_trial{n}.csv.gz"),index=False)
            runs = list(daily_operations(Path(folder), inputs, labels))
            q, spill, _ = load(runs, labels)
            _, dates, records = next(run for run in runs if run[0] == "baseline")
            winter = dates.month.isin([11, 12, 1])
            hcr = records["Hills Creek"]
            np.testing.assert_allclose(hcr["ro_spill"], np.where(winter, 170, 0))
            np.testing.assert_allclose(hcr["mw"], hcr["mw"][~winter][0] * np.where(winter, .83, 1))
        monthly, annual, summary = aggregate(q)
        self.assertEqual(list(annual.index), [2000,2001])
        self.assertEqual(len(monthly),24)
        self.assertAlmostEqual(annual.loc[2000,("Hills Creek","1,511 ft")],170*92*AF)
        self.assertAlmostEqual(summary.loc["Hills Creek","1,486 ft"],180*365.5*AF)
        for date, expected in [("2000-05-01",1400),("2000-05-02",840)]:
            self.assertAlmostEqual(spill.loc[date,("Lookout Point","1,511 ft")],expected)
        for date, expected in [("2000-07-14",0),("2000-07-15",840)]:
            self.assertAlmostEqual(q.loc[date,("Lookout Point","1,486 ft")],expected)
        np.testing.assert_allclose(summary.iloc[0]+summary.iloc[1],summary.iloc[2])


if __name__ == "__main__":
    unittest.main()
