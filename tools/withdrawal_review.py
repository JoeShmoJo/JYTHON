"""Review the latest ALL_D daily compute.
Run from the JYTHON checkout. No branch switch, network edits or DSS writes.
"""
import argparse
import csv
import json
from pathlib import Path

SOURCE = 'NWP_Willamette_Master_2026_11_10_Multithread/scripts/withdrawal_accounting.py'


def latest(sim):
    reports = list((sim / 'modelReports').glob('ALL_D-----0_*.json'))
    if not reports:
        raise SystemExit('No ALL_D compute report in ' + str(sim / 'modelReports'))
    report = max(reports, key=lambda p: p.stat().st_mtime_ns)
    c = json.loads(report.read_text(encoding='utf-8-sig'))['compute']
    if c['output_fpart'] != 'ALL_D-----0' or report.stem != 'ALL_D-----0_' + c['compute_id']:
        raise ValueError('Compute ID or F-part mismatch')
    config = c['effective_alternative_configuration']
    print('Newest report:', report.name)
    for key in ('withdrawalAccounting', 'withdrawalConfigCSV', 'diversionConfigCSV', 'cutMinFlowsActive'):
        print(key, config.get(key, 'unspecified'))
    mode = config.get('withdrawalShortfallMethod','priority').lower()
    print('Method:', mode)
    path = sim / (('shared_' if mode == 'shared' else '') + 'withdrawals_' + report.stem + '.csv')
    if not path.exists():
        print('No matching CSV. Partial file exists:', Path(str(path)+'.partial').exists())
        return None, config
    with path.open(encoding='utf-8-sig', newline='') as f:
        header = f.readline()
        width = len(next(csv.reader([header], delimiter="\t" if "\t" in header else ",")))
    print('Matching output:', width, 'columns', path.name)
    return path, config


def review(root, path, config, source):
    import ast
    import html
    import numpy as np
    import pandas as pd
    import plotly.offline as po
    # Read literal location data without executing the Jython runtime.
    tree = ast.parse(source)
    locations = next(ast.literal_eval(n.value) for n in tree.body if isinstance(n, ast.Assign)
                     and n.targets[0].id == 'LOCATIONS')
    x = pd.read_csv(path, sep=None, engine='python')
    # Normalize new exports to the legacy internal names for QA and plotting.
    raw = [k for k in x if k.endswith('__raw')]
    if raw:
        pairs = {k: k[:-5]+'__original' for k in raw}
        if len(raw) != 19 or not set(pairs.values()).issubset(x) or any(k.endswith('__adjusted') for k in x):
            raise ValueError('Incomplete or mixed junction schema in '+str(path))
        x.rename(columns={**pairs, **{v: k[:-5]+'__adjusted' for k,v in pairs.items()}}, inplace=True)
    width = len(x.columns)
    projects = [k.split('__')[0] for k in x if k.endswith('__release')]
    points = sorted(set(point for pair in locations.values() for point in pair)) if width in (205,245) else []
    if width not in (129, 205, 245) or len(projects) != 10 or x.empty:
        raise ValueError('Unexpected daily withdrawal schema')
    shared = width == 245
    allocated = shared or 'withdrawalShortfallMethod' in config
    if allocated:
        import runpy
        lookup = runpy.run_path(str(Path(__file__).resolve().parents[1] / SOURCE.replace(
            'withdrawal_accounting.py','withdrawal_allocations.py')))
    stamp = x.pop('Timestamp').astype(str).str.strip()
    if stamp.str.fullmatch(r'\d+(?:\.0+)?').all():
        dates = pd.to_datetime(stamp.astype(float), unit='D', origin='1899-12-30') - pd.Timedelta(days=1)
    else:
        dates = pd.to_datetime(stamp.str.replace(r'[ T]24:?00(?::00)?$', '', regex=True))
        if stamp.str.contains(r'[ T]00:?00(?::00)?$').all():
            dates -= pd.Timedelta(days=1)
    if dates.isna().any() or not dates.diff().iloc[1:].eq(pd.Timedelta(days=1)).all():
        raise ValueError('Expected consecutive daily timestamps')
    x.index = dates
    excluded = (x.filter(regex='__release$').iloc[0] == 0).all()
    if excluded:
        x = x.iloc[1:].copy()
    # Index labels are the day ending at 24:00. Keep the full January 1 day.
    warmup = (x.index >= '1935-10-01') & (x.index < '1936-01-01')
    omitted = int(warmup.sum())
    if omitted:
        x = x.loc[~warmup].copy()
    numeric = x.drop(columns=list(x.filter(regex='__(limit|combined|augmentation)$')))
    if x.empty or not np.isfinite(numeric.to_numpy(dtype=float)).all():
        raise ValueError('No usable intervals or missing numeric values')
    print('Daily intervals:', len(x), 'First all-zero boundary excluded:', bool(excluded))
    def table(key):
        name = root / config[key]
        t = pd.read_csv(name, comment='#', encoding='utf-8-sig').fillna(0).set_index(['Month','Day'])
        days = [(d.month, min(d.day, 28) if d.month == 2 else d.day) for d in x.index]
        result = t.loc[days].copy()
        result.index = x.index
        return result
    sites = table('diversionConfigCSV')
    demand = table('withdrawalConfigCSV')
    minimum = table('minFlowConfigCSV')
    failures = []
    def check(key, expected):
        if not np.allclose(x[key], expected, atol=1e-5, rtol=1e-8):
            failures.append(key)
    for p in projects:
        k = p + '__'
        q, m, d = (x[k+field] for field in ('release','minimum','demand'))
        check(k+'minimum', minimum[p])
        check(k+'demand', demand[p])
        delivery = np.minimum((q-m).clip(lower=0), d)
        ratio = (delivery/d).fillna(1)
        if shared:
            combined, aug, limit = (x[k+field] for field in ('combined','augmentation','limit'))
            target = np.maximum(combined.fillna(0), aug.fillna(0))
            check(k+'target',target)
            if (limit.notna() & (combined.isna() | aug.isna())).any():
                failures.append(p+' incomplete rule inputs')
            ratio = (limit/target.where(target>0)).fillna(1).clip(0,1)
            delivery = d * ratio
        check(k+'delivered', delivery)
        check(k+'shortage', d-delivery)
        check(k+'minimum_deficit', (m-q).clip(lower=0))
        check(k+'above_combined', (q-m-d).clip(lower=0))
        check(k+'fraction', ratio)
    for key, pair in locations.items():
        factor = x[key+'__fraction']
        if allocated:
            suppliers = lookup['GROUPS'][key]
            storage = lookup['STORAGE']
            weighted = sum(x[p+'__fraction']*storage[p] for p in suppliers)
            check(key+'__fraction', weighted/sum(storage[p] for p in suppliers))
        if not factor.between(0,1).all():
            failures.append(key+' fraction')
        for prefix in ('Diversion ', 'Return '):
            name = prefix + key
            protected = np.take(lookup['PERMIT'][name],x.index.month-1) if allocated else 0.
            check(name, sites[name]*(factor+(1-factor)*protected))
            x['scheduled '+name] = sites[name]
    print('Assessing', path.name, x.index.min().date(), 'through', x.index.max().date())
    negatives = 0
    for point in points:
        w = sum(x['Diversion '+g] for g, pair in locations.items() if pair[0] == point)
        r = -sum(x['Return '+g] for g, pair in locations.items() if pair[1] == point)
        k = point + '__'
        check(k+'withdrawn', w)
        check(k+'returned', r)
        check(k+'adjusted', x[k+'original']-w+r)
        neg = x[k+'adjusted'] < 0
        negatives += int(neg.sum())
        if neg.any():
            original = x[k+'original'] < 0
            worst = x[k+'adjusted'].idxmin()
            print(point, 'already negative', int((neg & original).sum()),
                  'newly negative', int((neg & ~original).sum()),
                  'minimum cfs', round(x.loc[worst,k+'adjusted'], 2), worst.date())
    status = ('Review mismatches: ' + ', '.join(failures[:10]) if failures else
              'Release arithmetic and scaling agree with current local schedules.')
    status += (' Negative adjusted values: %d.' % negatives if points else ' Legacy export without junction flows.')
    if excluded:
        status += ' Initial all-zero release boundary excluded.'
    if omitted:
        status += (' Excluded %d warm-up days in Oct-Dec 1935. '
                   'WY 1936 covers only the retained dates.' % omitted)
    print(status)
    x['date'] = x.index.strftime('%Y-%m-%d')
    template = Path(__file__).with_suffix('.html').read_text(encoding='utf-8')
    page = template.replace('@REPORT@', html.escape(path.stem)).replace('@STATUS@', html.escape(status))
    page = page.replace('@DATA@', x.to_json(orient='records',double_precision=12))
    page = page.replace('@PROJECTS@', json.dumps(projects)).replace('@POINTS@', json.dumps(points))
    page = page.replace('@PAIRS@', json.dumps(locations)).replace('@PLOTLY@', po.get_plotlyjs())
    out = path.with_suffix('.review.html')
    out.write_text(page, encoding='utf-8')
    print('Dashboard:', out)
    if failures:
        raise ValueError(status)
    return x


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('watershed', type=Path)
    parser.add_argument('--install', action='store_true')
    parser.add_argument('--simulation', default='PostProcessWithdrawalsTest')
    args = parser.parse_args()
    root = args.watershed.resolve(strict=True)
    if args.install:
        parser.error('Use install_withdrawal_methods.py to install the current scripts')
    source = (Path(__file__).resolve().parents[1] / SOURCE).read_text(encoding='utf-8')
    path, config = latest(root / 'rss' / args.simulation)
    if not path:
        raise SystemExit('No completed output for this compute')
    if path:
        primary = review(root, path, config, source)
        if config.get('withdrawalShortfallMethod','').lower() == 'both':
            other = path.with_name('shared_'+path.name)
            if not other.exists():
                raise SystemExit('Missing shared output for this compute. Check CleanUp log for ' + other.name)
            shared = review(root,other,config,source)
            if not primary.index.equals(shared.index):
                raise ValueError('Daily comparison dates differ')
            import pandas as pd
            if shared.filter(regex='__limit$').shape[1] != 10 or primary.filter(regex='__limit$').shape[1]:
                raise ValueError('Expected priority and shared schemas respectively')
            physical = primary.filter(regex='__(release|original|minimum|demand)$')
            if not physical.equals(shared[physical.columns]):
                raise ValueError('Physical inputs differ between reports')
            print('Project shortages in AF and counts of days with positive demand')
            rows = []
            for column in primary.filter(regex='__demand$'):
                project = column.split('__')[0]
                k = project+'__'
                demand = primary[column] > 0
                a = primary[k+'shortage']
                b = shared[k+'shortage']
                cap = shared[k+'limit']
                rows.append([project,a.sum()*240/121,b.sum()*240/121,
                             int((demand & cap.notna()).sum()),int((demand & cap.eq(0)).sum()),
                             int((b>.01).sum()),int(((a>.01) & (b<=.01)).sum())])
            print(pd.DataFrame(rows,columns=['Project','Priority_AF','Shared_AF','CapDays',
                  'ZeroCapDays','SharedCutDays','PriorityOnlyDays']).round(1).to_string(index=False))
            daily = {}
            for method, frame in [('priority',primary),('shared',shared)]:
                for prefix,sign in [('Diversion ',1),('Return ',-1)]:
                    daily[method+' '+prefix.strip()] = sign*frame.filter(regex='^'+prefix).sum(axis=1)
                daily[method+' net'] = daily[method+' Diversion']-daily[method+' Return']
            daily = pd.DataFrame(daily)
            daily['shared minus priority net'] = daily['shared net']-daily['priority net']
            wy = daily.index.year+(daily.index.month>=10)
            annual = daily.groupby(wy).sum()*240/121
            annual.index.name = 'Water year'
            annual.insert(0,'Days',daily.groupby(wy).size())
            annual.to_csv(path.with_suffix('.comparison_AF.csv'))
            daily.to_csv(path.with_suffix('.comparison_cfs.csv'),index_label='Date')
            print('Water year comparison in acre-feet')
            print(annual.tail(10).round(1).to_string())
            delta = daily['shared minus priority net']
            print('Shared minus priority net AF over all years', round(delta.sum()*240/121,1))
            print('Days with more / less net withdrawal under shared',
                  int((delta>.01).sum()), '/', int((delta<-.01).sum()))
