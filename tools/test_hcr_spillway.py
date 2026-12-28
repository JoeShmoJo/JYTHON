import sys
import unittest
from pathlib import Path
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "HCR_IRRM_PLOTS"))
from hcr_spillway import evaluate


class SpillwayTest(unittest.TestCase):
    def test_dates_and_thresholds(self):
        dates = pd.date_range("2000-03-15", "2000-10-31")
        levels = pd.DataFrame(887.5, index=dates, columns=["a","b","c"])
        levels.loc["2000-03-15","a"] = 891
        levels.loc["2000-10-12","b"] = 892
        levels.loc["2000-10-13","c"] = 891
        levels.loc["2000-10-31","c"] = 890
        result = evaluate(levels,887.5)
        self.assertEqual(result.plot_day.tolist(),[0,211,212])
        self.assertTrue(pd.isna(result.days_to_891.iloc[2]))
        self.assertEqual(result.status.iloc[2],"Not reached")
        self.assertAlmostEqual(result.pct_above_crest.iloc[2],200/231)
        self.assertAlmostEqual(result.pct_at_least_891.iloc[2],100/231)
        levels.loc["2000-10-31","a"] = None
        partial = evaluate(levels,887.5)
        self.assertTrue(partial.pct_above_crest.isna().all())
        self.assertEqual(partial.plot_day.tolist(),[0,211,212])
        levels.loc["2000-10-12","a"] = None
        self.assertTrue(evaluate(levels,887.5).plot_day.isna().all())


if __name__ == "__main__":
    unittest.main()
