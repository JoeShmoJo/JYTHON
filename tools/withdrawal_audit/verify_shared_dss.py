"""Verify shared FLOW records after ResSim finalizes the compute."""
import argparse
import json
from pathlib import Path
import shutil
import tempfile
import numpy as np
import pandas as pd
from pydsstools.heclib.dss import HecDss
from audit import REF, read_daily

SUFFIX = '-BeforeDiversions'


def match(a, b):
    return np.allclose(a, b, atol=0.0001, rtol=1e-7)


def series(fid, path, dates):
    ts = fid.read_ts(path, trim_missing=True, value_precision='double')
    if ts is None or ts.data_units.upper() != 'CFS':
        raise ValueError('Missing CFS series ' + path)
    index = pd.DatetimeIndex([t.datetime() for t in ts.times])
    data = pd.Series(ts.values, index=index).reindex(dates).to_numpy()
    if not np.isfinite(data).all() or (data < -1e30).any() or np.isin(data, [-901, -902]).any():
        raise ValueError('Missing daily data ' + path)
    return data, ts.data_type


def verify(report):
    sim = report.parent.parent
    src = sim / 'simulation.dss'
    info = json.loads(report.read_text(encoding='utf-8-sig'))['compute']
    fp = info['output_fpart']
    tag = fp + '_' + info['compute_id']
    if report.stem != tag or not fp or any(
            p.stat().st_mtime_ns > report.stat().st_mtime_ns
            for p in report.parent.glob(fp + '_*.json')):
        raise ValueError('Require latest matching compute report for this F-part')
    frame = read_daily(sim / ('shared_withdrawals_' + tag + '.csv'), 245)
    if frame.filter(regex='__limit$').shape[1] != 10:
        raise ValueError('Expected shared accounting report')
    # DSS timestamps mark the end of the day labelled 24:00 in the CSV.
    dates = frame.index + pd.Timedelta(days=1)
    points = sorted({v[k][0] for v in json.loads(REF.read_text())['sites'].values()
                     for k in ('Diversion', 'Return')})
    if len(points) != 19:
        raise ValueError('Unexpected junction list')
    with tempfile.TemporaryDirectory(dir=sim, prefix='flow_') as folder:
        staged = Path(folder) / 'stage.dss'
        shutil.copyfile(src, staged)
        with HecDss.Open(str(staged), mode="r") as fid:
            catalog = {}
            for name in fid.search_path('/*/*/*/*/*/*/', sort=1):
                parts = str(name).split('/')
                if parts[3].upper() != 'FLOW' or parts[5].upper() != '1DAY':
                    continue
                parts[4] = ''
                catalog.setdefault('/'.join(parts).upper(), []).append(str(name))
            for point in points:
                keys = [k for k in catalog if k.split('/')[2] == point.upper()
                        and k.split('/')[6] == fp.upper()]
                if len(keys) != 1:
                    raise ValueError('Expected one daily FLOW pathname for %s, got %s' % (point, keys))
                key = keys[0]
                saved = key[:-1] + SUFFIX + '/'
                raw, w, r, processed = [frame[point+'__'+k].to_numpy(dtype=float)
                                        for k in ('original','withdrawn','returned','adjusted')]
                if (not np.isfinite([raw,w,r,processed]).all() or (w < 0).any() or (r < 0).any()
                        or not match(raw-w+r, processed)):
                    raise ValueError('Invalid water balance at ' + key)
                current, kind = series(fid, key, dates)
                old, old_kind = series(fid, saved, dates)
                if not match(old, raw) or old_kind != kind:
                    raise ValueError('Backup differs from raw CSV at ' + saved)
                if not match(current, processed):
                    raise ValueError('Finalized FLOW differs from shared CSV at ' + key)
    print('Verified 19 shared and 19 BeforeDiversions series over',len(dates),'timestamps')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('report',type=Path)
    verify(parser.parse_args().report.resolve(strict=True))
