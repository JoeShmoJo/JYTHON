"""Jython 2.7 tests of the real daily reader and internal augmentation compute."""
import unittest
from check_withdrawal_accounting import Network, Time, os, sys, types, ROOT, datetime
import mainstem_net as net

for name in ('hec.model','externalSVs.baseExternalSV','NWDJyLib.DSS','NWDJyLib.ResSim.cResSim'):
    sys.modules[name] = types.ModuleType(name)
sys.modules['hec.model'].PairedValuesExt = object
sys.modules['hec.model'].RunTimeStep = object
sys.modules['hec.rss.model'].RssModelVariableConstants = object
sys.modules['externalSVs.baseExternalSV'].ExternalSV = object
sys.modules['NWDJyLib.DSS'].cDSS = None
sys.modules['NWDJyLib.ResSim.cResSim'].getElevationStorageTable = None
from externalSVs import MainstemFlowAugSV as aug


class Day(Time):
    def addDays(self,n): self.date += datetime.timedelta(days=n)
    def clone(self): return Day(self.day())


class Model(Network):
    def printWarningMessage(self,msg): pass
    def getCurrentComputeBlockRunTimeWindow(self): return self
    def getNumSteps(self): return 0
    def setStep(self,k): pass
    def getCurrentValue(self,t): return 1
    def getTimeStepMinutes(self): return 1440
    def getPeriodAverage(self,k,n): return 4000
    def setValue(self,t,q): pass
    def findReservoir(self,p): return self
    def getStorageFunction(self): return None


class Mainstem(unittest.TestCase):
    def setUp(self):
        self.m = Model('.')
        self.m.settings.update(mainstemFlowAugIncludeWaterSupply=True,
            diversionConfigCSV='scripts/externalRules/DiversionConfig_ALT.csv')

    def test_schedule(self):
        balances = net.load(self.m,self.m,False)
        for name, season in [('Salem',[192,332,509,419,243]),('Albany',[142,236,357,301,181])]:
            for (month,day),value in balances[name].items():
                self.assertEqual(value,season[month-5] if 5<=month<=9 else 0)
        self.assertEqual(net.targets(balances['Albany'],Day(),Day(),0,0),(0,0))
        june = Day()
        june.date = datetime.date(2024,6,30)
        self.assertEqual(net.targets(balances['Salem'],june,Day(),6500,6500),(332,7009))
        self.assertEqual(net.targets(balances['Salem'],june,Day(),8500,6500),(332,8832))

    def test_bypass(self):
        self.assertIsNone(net.load(self.m,self.m,True))
        self.m.settings[net.FLAG] = False
        self.assertIsNone(net.load(self.m,self.m,False))
        del self.m.settings[net.FLAG]
        self.assertIsNone(net.load(self.m,self.m,False))

    def test_compute(self):
        aug.RunTimeStep = lambda win: win
        aug.getHecTimeFromRuntimestep = lambda step: Day()
        aug.interpTbl = lambda table,wy,t: table
        aug.getBufferZoneStor = lambda *args: 0
        for enabled in [True,False]:
            self.m.settings[net.FLAG] = enabled
            sv = aug.MainstemFlowAugSV()
            sv.mainstemNet = net.load(self.m,self.m,False)
            sv.hasComputed = False
            sv.augmentationStatus = type('Status',(object,),{'data':{}})()
            sv.minFlowTableDict = {'Salem':6500,'Albany':5000}
            sv.resvNamesSupporting = ['Cougar']
            sv.resvNamesNonSupporting = []
            sv.pctAllocationDict = {'Cougar':1.}
            sv.resvConfig = dict((k,{'Cougar':10000}) for k in ('SummerBufferElev','MinConElev','MaxRelease'))
            sv.wyTypeTS = self.m
            sv.unregFlowTSDict = dict.fromkeys(['Salem','Albany','Cougar'],self.m)
            out = {}
            sv.setLocalTSValue = lambda key,t,v: out.update({key:v})
            sv.compute(self.m)
            for loc,base,extra in [('Albany',5000,357),('Salem',6500,509)]:
                self.assertEqual(out['MinFlowTarget-'+loc],base)
                self.assertEqual(out['MinReleaseFor_'+loc+'-Cougar'],base-4000+1+(extra if enabled else 0))
                if enabled:
                    self.assertEqual(out['OperatingFlowTarget-'+loc],base+extra)
                    self.assertEqual(out['NetFlowAdjustment-'+loc],extra)
            self.assertIsNone(sv.compute(self.m))

if __name__=='__main__':
    unittest.main()
