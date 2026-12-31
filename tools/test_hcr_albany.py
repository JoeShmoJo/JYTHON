import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "HCR_IRRM_PLOTS"))
from rebuild_hcr_report import add_albany_misses


class AlbanyTest(unittest.TestCase):
    def test_sites(self):
        code = """
def run():
    curves_salem_missed: dict = {}
    for scn, df in data_by_scn.items():
        missed = compute_targets_missed_by_year(
            df["SLM_flow"], df["SLM_target"], threshold_percent=0.0)
        curves_salem_missed[scn] = missed
    plot_targets_missed_multi(
        curves_salem_missed,
        title="Minimum Flow Targets Missed per Year for Salem",
        ylabel="Number of Days Min Flow Targets Missed",
        out_path="9_Salem_Min_Flow_Targets_Missed.png")
run()
"""
        updated = add_albany_misses(code)
        self.assertEqual(updated, add_albany_misses(updated))
        plots = []
        def missed(flow, target, threshold_percent):
            self.assertEqual(threshold_percent, 0)
            return sum(f < t for f,t in zip(flow,target))
        exec(updated, dict(data_by_scn={"baseline":dict(SLM_flow=[10,10], SLM_target=[10,10],
                                                        ALB_flow=[4,5], ALB_target=[5,5])},
                           compute_targets_missed_by_year=missed,
                           plot_targets_missed_multi=lambda curves, **kw: plots.append((curves,kw))))
        self.assertEqual([kw["title"].split()[-1] for _,kw in plots], ["Salem","Albany"])
        self.assertEqual([c["baseline"] for c,_ in plots], [0,1])
