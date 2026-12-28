import sys
import unittest
from pathlib import Path
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "HCR_IRRM_PLOTS"))
from rebuild_hcr_report import customize_page
from hcr_report_power import power_charts, TRIALS, PLANTS
from hcr_spillway import plot


class LayoutTest(unittest.TestCase):
    def test_shared_layout(self):
        dates = pd.date_range("2001-01-01", "2001-12-31")
        runs = {t: (dates, {p: pd.Series(1., index=dates) for p in PLANTS}) for t in TRIALS}
        power = power_charts(runs, dict(zip(TRIALS, TRIALS)), dict.fromkeys(TRIALS,"red"),
                             dict(zip(TRIALS, range(4))))
        spill = plot(pd.DataFrame({"a":[880.,890.]}), 887.5)
        for page, count in [("".join(power),2), (spill,1), ("<body>"+spill+"</body>",1)]:
            result = customize_page(page, "EXPORT_TEST()")
            self.assertEqual(result.count('"xanchor": "left", "yanchor": "top"'), count)
            self.assertEqual(result.count("EXPORT_TEST()"), 1)
            self.assertIn("plotly.js v", result.lower())
