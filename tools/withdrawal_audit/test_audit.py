"""Run from this directory using python -m unittest."""
import unittest
import pandas as pd
from audit import AF, replay_inputs


class RuleReplay(unittest.TestCase):
    def setUp(self):
        days = pd.date_range('2001-09-29',periods=2)
        self.z = pd.DataFrame(dict(prev_storage_af=5000.,sep_target_af=5000.,
            hcr_prev_af=800.,hcr_target_af=700.,inflow_cfs=300.,curve_af=5000.,
            unreg30_kaf=1.,salem_cfs=200.,albany_cfs=400.,buffer_af=5000.),index=days)
        self.params = pd.DataFrame(dict(Intercept=1.,Slope=1.,Std_Err=.75,Min_Vol=.9),index=days)

    def compare(self,name,actual,expected,mask):
        pd.testing.assert_series_equal(actual,expected,check_names=False,check_dtype=False)

    def test_combined_storage_forecast_floor_and_buffer(self):
        # 900 AF forecast floor plus 100 AF from Hills Creek. On Sep 29
        # the curve term (300 cfs) controls. Sep 30 has one day left.
        s = lambda values: pd.Series(values,index=self.z.index)
        replay_inputs('Lookout Point',self.z,self.params,s(True),10,
                      s([300.,1000/AF]),s(100),s(300),s(100),self.compare)

    def test_foster_balance(self):
        z = self.z[['inflow_cfs']].copy()
        z['foster_local_cfs'] = [25,200]
        z['foster_curve_af'] = [10*AF,0]
        z['foster_prev_curve_af'] = 0
        s = lambda values: pd.Series(values,index=z.index)
        replay_inputs('Green Peter',z,self.params,s(True),10,s(0),s([85,0]),s(0),s(100),self.compare)
