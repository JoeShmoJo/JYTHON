import sys
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "HCR_IRRM_PLOTS"))
from salem_years import salem_data


class YearTest(unittest.TestCase):
    def test_local_precedence_and_leap_day(self):
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            reference = salem_data(root, root)
            self.assertEqual(len(reference), 84)
            self.assertEqual(min(reference, key=reference.get), 1941)
            dates = pd.date_range("2000-02-01","2001-08-31")
            frame = pd.DataFrame({"Date":dates, "SLM_Unreg":1000})
            frame[frame.Date != "2000-02-29"].to_csv(root/"Daily_Unreg.csv",index=False)
            result = salem_data(root,root)
            self.assertEqual(list(result),[2001])
            self.assertAlmostEqual(result[2001],212*86400/43560)
