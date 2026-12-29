import sys
import unittest
from pathlib import Path
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "HCR_IRRM_PLOTS"))
from hcr_spillway import evaluate, duration


class SpillwayTest(unittest.TestCase):
    def test_duration(self):
        for timing, axis, line in [(False, "% Time", 887.5), (True, "% Years", 220)]:
            fig = duration(pd.DataFrame({"a":[220, 0, 10, 10, None]}), 887.5, timing)
            self.assertEqual(list(fig.data[0].x), [0,25,50,75,100])
            self.assertEqual(list(fig.data[0].y), [0,0,10,10,220])
            self.assertEqual(fig.data[0].line.shape, "linear")
            self.assertEqual(fig.layout.xaxis.title.text, axis)
            self.assertEqual(fig.layout.shapes[0].y0, line)
            self.assertEqual(fig.layout.shapes[0].line.dash, "dash")

    def test_annual_count_curve(self):
        counts = pd.DataFrame({"a":[221, 0, 220, 0, None]})
        fig = duration(counts, 887.5, days_above=True)
        self.assertEqual(list(fig.data[0].x), [0,25,50,75,100])
        self.assertEqual(list(fig.data[0].y), [0,0,0,220,221])
        self.assertEqual(fig.layout.xaxis.title.text, "% Years")
        self.assertEqual(fig.data[0].text[3], "220 days")
        self.assertFalse(fig.layout.shapes)

    def test_dates_and_thresholds(self):
        dates = pd.date_range("2000-03-11", "2000-10-17")
        levels = pd.DataFrame(887.0, index=dates, columns=["a","b","c"])
        levels.loc["2000-03-11","a"] = 887.5
        levels.loc["2000-10-16","b"] = 892
        levels.loc["2000-10-17","c"] = 891
        result = evaluate(levels,887.5)
        self.assertEqual(result.plot_day.tolist(),[0,219,220])
        self.assertEqual(result.days_above_crest.tolist(), [0,1,1])
        self.assertTrue(pd.isna(result.days_to_crest.iloc[2]))
        self.assertEqual(result.status.iloc[2],"Not reached")
        self.assertAlmostEqual(result.pct_above_crest.iloc[2],100/221)
        self.assertAlmostEqual(result.pct_at_least_crest.iloc[2],100/221)
        levels.loc["2000-10-17","a"] = None
        partial = evaluate(levels,887.5)
        self.assertTrue(partial.pct_above_crest.isna().all())
        self.assertEqual(partial.plot_day.tolist(),[0,219,220])
        levels.loc["2000-10-16","a"] = None
        self.assertTrue(evaluate(levels,887.5).plot_day.isna().all())


if __name__ == "__main__":
    unittest.main()
