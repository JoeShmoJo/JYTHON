"""Run standalone under Jython 2.7. Uses actual CSV readers with synthetic ResSim objects."""
import csv
import datetime
import json
import os
import shutil
import sys
import tempfile
import types
import unittest

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "../../.."))
sys.path.insert(0, os.path.join(ROOT, "scripts"))


class Time(object):
    def __init__(self, day=1):
        self.date = datetime.date(2024, 7, day)

    def setYearMonthDay(self, y, m, d, minutes):
        self.date = datetime.date(y, m, d)

    def compareTimes(self, other):
        return (self.date - other.date).days

    def year(self): return self.date.year
    def month(self): return self.date.month
    def day(self): return self.date.day
    def dayOfYear(self): return self.date.timetuple().tm_yday
    def clone(self): return Time(self.day())
    def showTimeAsBeginningOfDay(self, value): pass
    def dateAndTime(self, fmt): return str(self.date)


for name in ("hec", "hec.rss", "hec.rss.model", "hec.heclib", "hec.heclib.util",
             "NWDJyLib.cTimes"):
    sys.modules[name] = types.ModuleType(name)
sys.modules["hec.rss.model"].OpRule = object
sys.modules["hec.rss.model"].OpValue = object
sys.modules["hec.heclib.util"].HecTime = Time
sys.modules["NWDJyLib.cTimes"].getHecTimeFromRuntimestep = None
sys.modules["hec.script"] = types.ModuleType("hec.script")
sys.modules["hec.script"].Constants = type("Constants", (), {"TRUE": True})
import withdrawal_accounting as wa
from externalRules import MinFlowPlusWithdrawal as rule


class Series(object):
    def __init__(self, pool): self.pool = pool
    def getTimeSeriesContainer(self): return self
    def getTimes(self): return self
    def timeArray(self): return [Time(i) for i in range(1, 5)]
    def getTSArray(self):
        if self.pool == "Detroit": return [-1e38, 1368, 900, 1600]
        if self.pool == "Foster": return [0, 1108, 1108, 1108]
        return [5000] * 4


class Network(object):
    def varPut(self, k, v): self.settings[k] = v
    def varExists(self, key): return key in self.settings

    def __init__(self, folder):
        self.computeSV = True
        self.resvNamesSupporting = ["Detroit"]
        self.settings = {"fileNameSimulation": os.path.join(folder, "simulation.dss"),
                         "_computeReport": {"compute_id": "abc", "output_fpart": "C:01|A"},
                         "thisSV": self}
        self.table = rule.loadDailyConfig(
            self.makeAbsolutePathFromWatershed("scripts/externalRules/MinFlowConfig.csv"), "min")

    def getStateVariable(self, name):
        return self
    def get365List(self, p): return self.table[p]
    def varGet(self, key): return self.settings.get(key)
    def getRssRun(self): return self
    def getRunTimeWindow(self): return self
    def getStartTime(self): return Time(2)
    def getEndTime(self): return Time(4)
    def getTimeSeries(self, kind, p, element, param): return Series(p)
    def makeAbsolutePathFromWatershed(self, path): return os.path.join(ROOT, path)
    def printMessage(self, text): pass


class Accounting(unittest.TestCase):
    def test_boundaries(self):
        self.assertEqual(wa.account(15, 10, 5)["fraction"], 1.)
        self.assertEqual(wa.account(10, 10, 5)["fraction"], 0.)
        self.assertEqual(wa.account(8, 10, 0)["fraction"], 1.)
        self.assertRaises(ValueError, wa.account, -1e38, 10, 5)

    def test_negative_and_missing(self):
        self.assertEqual(wa.point_flows(30., 50., 5.)[-1], -15.)
        self.assertRaises(ValueError, wa.point_flows, -1e38, 0., 0.)

    def test_upstream_groups(self):
        path = "scripts/rts-setup-package/optional-diversion-postprocess/network.json"
        with open(os.path.join(ROOT, path)) as src:
            elements = json.load(src)["network"]["elements"]
        self.assertEqual(set(wa.LOCATIONS), set(wa.GROUPS))
        for key, group in wa.GROUPS.items():
            pair = tuple(elements["diversion:" + kind + key]["junction"]
                         for kind in ("Diversion ", "Return "))
            self.assertEqual(wa.LOCATIONS[key], pair)
            node = "junction:" + elements["diversion:Diversion " + key]["junction"]
            upstream = [p for p in wa.PROJECTS if node in
                        elements["reservoir:" + p]["downstreamElements"]]
            if key == "11":
                upstream.remove("Fall Creek")
            self.assertEqual(set(group), set(upstream))

    def run_cleanup(self, net):
        prefix = os.path.join(ROOT, "rss/networks/Default/scripts/WithdrawalAccountingSV_")
        scope = {"network": net, "currentVariable": object()}
        execfile(prefix + "init.py", scope)
        self.assertTrue(scope["initStateVariable"](scope["currentVariable"], net))
        folder = os.path.dirname(net.varGet("fileNameSimulation"))
        for unused in range(3):
            execfile(prefix + "main.py", scope)
        self.assertEqual(os.listdir(folder), [])
        execfile(prefix + "cleanup.py", scope)
        files = os.listdir(folder)
        if files:
            return os.path.join(folder, "withdrawals_C_01_A_abc.csv")

    def test_no_controller_registration(self):
        root = os.path.join(ROOT, "scripts/externalSVs")
        self.assertFalse(os.path.exists(os.path.join(root, "WithdrawalAccountingSV.py")))
        with open(os.path.join(root, "_externalSV_Compute_Options.csv")) as src:
            self.assertNotIn("WithdrawalAccountingSV", src.read())

    def test_disabled(self):
        folder = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, folder)
        net = Network(folder)
        self.assertIsNone(self.run_cleanup(net))
        self.assertEqual(os.listdir(folder), [])

    def test_methods(self):
        folder = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, folder)
        net = Network(folder)
        net.settings.update(withdrawalAccounting=True, withdrawalShortfallMethod="both")
        calls = []
        def lookup(name, parameter):
            self.assertEqual(parameter, "FLOW-SPEC")
            self.assertNotIn(name, calls)
            calls.append(name)
            project, suffix = name.split("-", 1)
            if name == "Hills Creek-Min Flow Cuts":
                return None
            values = {"Combined Min Trib": [1500]*4, "MainstemFlowAug": [2000]*4,
                      "Min Flow Cuts": [None,1500,-3.402823466e38,0] if project=="Detroit" else [None]*4}
            record = Series(project)
            record.getTSArray = lambda: values[suffix]
            return record
        net.getTSRecordByPathParts = lookup
        path = self.run_cleanup(net)
        self.assertEqual(len(calls),21)
        self.assertNotIn("Hills Creek-MainstemFlowAug", calls)
        with open(os.path.join(folder, "shared_"+os.path.basename(path))) as src:
            a,b,c = list(csv.DictReader(src))

        self.assertEqual(float(a["Hills Creek__augmentation"]), 0.)
        self.assertEqual(float(a["Hills Creek__target"]), 1500.)
        self.assertEqual(float(a["Detroit__fraction"]), .75)
        self.assertAlmostEqual(float(a["Diversion 3"]), 146*(.75+.25*.360662232949))
        self.assertEqual(float(b["Diversion 3"]), 146.)
        self.assertAlmostEqual(float(c["Return 3"]), -55*.524170154793)
        self.assertEqual(float(b["Detroit__release"]), 900.)
        self.assertEqual(float(a["11__fraction"]), 1.)
        self.assertEqual(float(a["Detroit__target"]), 2000.)
        self.assertEqual(float(a["Detroit__shortage"]),84.)
        self.assertAlmostEqual(float(a["Detroit_OUT__adjusted"]),5000-float(a["Diversion 3"]))
        self.assertEqual(len(a),245)
        self.assertTrue(os.path.exists(path))

    def test_mainstem_participation(self):
        net = Network(".")
        times = Series("Hills Creek").timeArray()
        def lookup(name, param):
            return None if name.endswith("-MainstemFlowAug") else Series(name)
        net.getTSRecordByPathParts = lookup
        self.assertRaises(ValueError, wa.rule_series, net, net, times)
        net.computeSV = False
        streams = wa.rule_series(net,net,times)
        self.assertTrue(all("augmentation" not in v for v in streams.values()))
        values = wa.rule_values({"combined":[100.], "limit":[60.]},0)
        self.assertEqual(wa.shared_account(wa.account(0,10,5),values)["fraction"],.6)

    def test_record_checks(self):
        folder = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, folder)
        net = Network(folder)
        net.getTSRecordByPathParts = lambda name, parameter: None
        times = Series("Detroit").timeArray()
        self.assertRaises(ValueError, wa.rule_series, net, net, times)
        net.getTSRecordByPathParts = lambda name, parameter: Series(name)
        self.assertRaises(ValueError, wa.rule_series, net, net, times[1:])
        net.settings["cutMinFlowsActive"] = False
        streams = wa.rule_series(net,net,times)
        self.assertTrue(all("limit" not in v for v in streams.values()))

    def test_shared_boundaries(self):
        a = wa.account(0, 10, 5)
        for combined, aug, limit, expected in [(0,0,0,1.),(20,10,10,.5),(15,10,20,1.)]:
            b = wa.shared_account(a,dict(combined=combined,augmentation=aug,limit=limit))
            self.assertEqual(b["fraction"],expected)
        self.assertRaises(ValueError,wa.shared_account,a,dict(limit=1))
        self.assertRaises(ValueError,wa.shared_account,a,dict(limit=-1e38))
        self.assertEqual(wa.scale("Diversion 2",7,42.,0.),0.)
        self.assertEqual(sum(wa.STORAGE.values()),1591498.)

    def test_report(self):
        folder = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, folder)
        net = Network(folder)
        net.settings["withdrawalAccounting"] = True
        path = self.run_cleanup(net)
        with open(path) as src:
            a, b, c = list(csv.DictReader(src))
        self.assertEqual(float(a["Detroit__fraction"]), .5)
        w = 146*(.5+.5*.360662232949)
        r = 55*(.5+.5*.524170154793)
        self.assertAlmostEqual(float(a["Diversion 3"]), w)
        self.assertAlmostEqual(float(a["Return 3"]), -r)
        self.assertAlmostEqual(float(a["Detroit_OUT__adjusted"]), 5000-w)
        self.assertAlmostEqual(float(a["No Santiam_at Mehama__adjusted"]), 5000+r)
        self.assertAlmostEqual(float(b["Detroit_OUT__adjusted"]), 5000-146*.360662232949)
        self.assertEqual(float(c["Detroit_OUT__adjusted"]), 4854.)
        for row in (a, b, c):
            self.assertAlmostEqual(float(row["MF Willamette_at Jasper__adjusted"]),
                5000. - sum(float(row[n]) for n in ("Diversion 10", "Diversion 11",
                                                     "Return 11", "Return 12")))
            points = [k[:-10] for k in row if k.endswith("__adjusted")]
            self.assertEqual(len(points), 19)
            self.assertAlmostEqual(
                sum(float(row[p+"__original"]) - float(row[p+"__adjusted"]) for p in points),
                sum(float(row[n]) for n in row if n.startswith(("Diversion ", "Return "))), 5)
        self.assertEqual(float(a["Green Peter__fraction"]), 1.)
        self.assertAlmostEqual(float(a["2__fraction"]), 1.-.5*281600/556300)
        self.assertEqual(float(b["Detroit__minimum_deficit"]), 300.)
        self.assertAlmostEqual(float(b["Diversion 3"]), 146*.360662232949)
        self.assertEqual(float(c["Detroit__above_combined"]), 64.)
        self.assertEqual(float(c["Return 3"]), -55.)


if __name__ == "__main__":
    unittest.main()
