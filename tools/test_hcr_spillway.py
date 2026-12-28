import sys
import unittest
from pathlib import Path
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "HCR_IRRM_PLOTS"))
from hcr_spillway import evaluate, duration


class SpillwayTest(unittest.TestCase):
    def test_duration(self):
        for timing, axis, line in [(False, "% Time", 887.5), (True, "% Years", 212)]:
            fig = duration(pd.DataFrame({"a":[212, 0, 10, 10, None]}), 887.5, timing)
            self.assertEqual(list(fig.data[0].x), [0,25,75,100])
            self.assertEqual(list(fig.data[0].y), [0,0,10,212])
            self.assertEqual(fig.layout.xaxis.title.text, axis)
            self.assertEqual(fig.layout.shapes[0].y0, line)
            self.assertEqual(fig.layout.shapes[0].line.dash, "dash")

    def test_dates_and_thresholds(self):
        dates = pd.date_range("2000-03-15", "2000-10-31")
        levels = pd.DataFrame(887.0, index=dates, columns=["a","b","c"])
        levels.loc["2000-03-15","a"] = 887.5
        levels.loc["2000-10-12","b"] = 892
        levels.loc["2000-10-13","c"] = 891
        levels.loc["2000-10-31","c"] = 890
        result = evaluate(levels,887.5)
        self.assertEqual(result.plot_day.tolist(),[0,211,212])
        self.assertTrue(pd.isna(result.days_to_crest.iloc[2]))
        self.assertEqual(result.status.iloc[2],"Not reached")
        self.assertAlmostEqual(result.pct_above_crest.iloc[2],200/231)
        self.assertAlmostEqual(result.pct_at_least_crest.iloc[2],200/231)
        levels.loc["2000-10-31","a"] = None
        partial = evaluate(levels,887.5)
        self.assertTrue(partial.pct_above_crest.isna().all())
        self.assertEqual(partial.plot_day.tolist(),[0,211,212])
        levels.loc["2000-10-12","a"] = None
        self.assertTrue(evaluate(levels,887.5).plot_day.isna().all())


if __name__ == "__main__":
    unittest.main()
