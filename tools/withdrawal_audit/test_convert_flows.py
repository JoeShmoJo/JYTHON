import tempfile
import unittest
from pathlib import Path

from audit import read_daily
from convert_flows import convert


class FlowNames(unittest.TestCase):
    def test_legacy_and_processed(self):
        with tempfile.TemporaryDirectory() as folder:
            for width in (205, 245):
                old = Path(folder) / ('report%d.csv' % width)
                names = ['P%d__%s' % (i, f) for i in range(19)
                         for f in ('original', 'withdrawn', 'returned', 'adjusted')]
                names.extend('other%d' % i for i in range(width-77))
                old.write_text('Timestamp,' + ','.join(names) + '\n2001-05-01 24:00,' +
                               '100,20,5,85,' * 19 + ','.join(['0'] * (width-77)) + '\n')
                new = convert(old)
                self.assertTrue(read_daily(old, width).equals(read_daily(new, width)))
                result = read_daily(new, width)
                self.assertEqual(result['P0__original'].iloc[0], 100)
                self.assertEqual(result['P0__adjusted'].iloc[0], 85)
                self.assertTrue(new.read_text().startswith('Timestamp,P0__raw,P0__withdrawn,P0__returned,P0__original,'))
                with self.assertRaises(ValueError):
                    convert(new)
