import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "HCR_IRRM_PLOTS"))
from rebuild_hcr_report import build_sources, PAGES, SPILL_CONFIG


class CacheTest(unittest.TestCase):
    def test_rebuild(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            dss = root / "simulation.dss"
            for name in [dss.name, "ALL_D.csv.gz", SPILL_CONFIG, "TailwaterElev.csv",
                         "PowerhouseCapacity.csv", "PowerhouseEfficiency.csv", "ReleaseCapacity.csv",
                         *(f"ALL_D_trial{i}.csv.gz" for i in range(1,4))]:
                (root / name).touch()

            def fake_tables(sim, inputs, labels, colors, ranks, stage):
                (stage/"tables").mkdir()
                (stage/"tables"/"Daily_baseline.csv").write_text("sample")
                (stage/"sections.json").write_text("[]")

            def build():
                with tempfile.TemporaryDirectory() as tmp:
                    stage = Path(tmp)
                    for name in ["plot_hcr_irrm_dss.py", "hcr_report_power.py", "hcr_outlets.py",
                                 "hcr_spillway.py"]:
                        (stage/name).touch()
                    for script, page, _ in PAGES:
                        (stage/script).write_text(f"""
from pathlib import Path
with open({str(root/'calls')!r},'a') as f:
    f.write('x')
Path('{page}').write_text('page')
Path('style.json').write_text('[1,2,3]')
for trial in ['baseline','alt1','alt2','alt3']:
    Path('DSS_'+trial+'.csv').write_text('data')
""")
                    build_sources(stage, root, root, root/"cache")
                    self.assertEqual((stage/"DSS_alt3.csv").read_text(),"data")
                    self.assertEqual((stage/"tables/Daily_baseline.csv").read_text(),"sample")

            with patch("hcr_report_power.report_charts", side_effect=fake_tables) as power:
                build()
                build()
                self.assertEqual(power.call_count,1)
                (root/SPILL_CONFIG).write_text("changed")
                build()
                self.assertEqual(power.call_count,2)
                self.assertEqual((root/"calls").read_text(),"xxx")
                dss.write_text("changed")
                build()
                self.assertEqual((root/"calls").read_text(),"xxxxxx")
                self.assertEqual(power.call_count,2)
