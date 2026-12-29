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

    def test_ramp_title_and_box_key(self):
        import json
        import plotly.graph_objects as go

        def render(title, ylabel, traces):
            layout = dict(title=title, xaxis=dict(title="% Years"), yaxis=dict(title=ylabel))
            call = 'Plotly.newPlot("plot",' + json.dumps(traces) + ',' + json.dumps(layout) + ',{})'
            result = customize_page(call, "")
            return json.loads("[" + result.split("(", 1)[1].split(")<script>")[0] + "]")[2]

        ramp = render("Boat Ramp Accessibility", "Ramps", [{"y":[1, 2]}])
        self.assertEqual(ramp["xaxis"]["title"]["text"], "% of Year")
        self.assertNotIn("shapes", ramp)
        layout = render("Power", "Monthly average generation (MW)",
                        [dict(type="box", lowerfence=[1], upperfence=[5], boxmean=True)])
        fig = go.Figure(layout=layout)
        self.assertEqual(fig.layout.yaxis.title.text, "Monthly generation (MW)")
        self.assertEqual({a.text for a in fig.layout.annotations},
                         {"Minimum","Maximum","25th percentile","75th percentile","Median","Average"})
        self.assertTrue(any(s.line.dash == "dot" for s in fig.layout.shapes))
        ro = render("Estimated RO use", "Monthly average release (cfs)", [dict(type="box")])
        self.assertEqual(ro["yaxis"]["title"]["text"], "Monthly release (cfs)")
        raw = render("Volume", "KAF", [dict(type="box")])
        self.assertIn("Upper whisker", [a["text"] for a in raw["annotations"]])

    def test_cached_duration_lines(self):
        import json
        for label in ("% Years", "% of Year", "% Time", "Date"):
            layout = {"xaxis":{"title":{"text":label}}}
            traces = [{"type":"scatter","line":{"shape":"vh"},"x":[25,100],"y":[12,8]}]
            page = 'Plotly.newPlot("p",' + json.dumps(traces) + ',' + json.dumps(layout) + ',{})'
            result = customize_page(page, "")
            data = json.loads("[" + result.split("(",1)[1].split(")<script>")[0] + "]")[1]
            self.assertEqual(data[0]["line"]["shape"], "vh" if label=="Date" else "linear")
            self.assertEqual(data[0]["y"], [12,8])
