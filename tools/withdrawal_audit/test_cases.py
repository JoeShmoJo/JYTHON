import unittest
from cases import classify, interpretation


class Cases(unittest.TestCase):
    def test_release_scenarios(self):
        self.assertEqual(classify(1000,800,800.03),'At reduced cap')
        self.assertEqual(classify(1000,800,610),'Below reduced cap')
        self.assertEqual(classify(1000,800,850),'Above reduced cap')
        for limit in (None,1000,1500):
            self.assertEqual(classify(1000,limit,700),'Below request without reduction')
        self.assertEqual(classify(1000,0,0),'At reduced cap')
        self.assertEqual(classify(1000,None,1000),'Request met without reduction')

    def test_unexplained_shortage(self):
        self.assertIn('unresolved',interpretation({},700,1000,None))
        self.assertIn('ceiling',interpretation({'DAM FLOW-MAXLIM':700},700,1000,800))
