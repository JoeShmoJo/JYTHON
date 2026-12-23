"""Trace one archived compute from daily release decisions to individual sites."""
import argparse
from collections import defaultdict
import json
from pathlib import Path
import shutil
from datetime import datetime
import tempfile

import numpy as np
import pandas as pd
from audit import GP, REF, assess, read_daily

TEST = 'ALL_D-----0_b29332725f9440db92c45ccaa3d6329e'
TOL = .1
FIELDS = ('RULEID','CONSTRAINTID','ZONEID','FLOW-MAXLIM','FLOW-MINLIM',
          'FLOW-DECISION','FLOW-GC-RELEASE')


def classify(request, limit, release):
    if pd.isna(request) or pd.isna(release) or request <= 0:
        return 'No comparable request'
    if pd.notna(limit) and limit < request:
        if abs(release-limit) <= TOL:
            return 'At reduced cap'
        if release < limit:
            return 'Below reduced cap'
        return 'Above reduced cap'
    if release < request-TOL:
        return 'Below request without reduction'
    return 'Request met without reduction'


def read_blocks(fid, paths, dates):
    blocks = []
    for path in paths:
        ts = fid.read_ts(path, trim_missing=False)
        if ts is None or ts.times is None or ts.values is None:
            continue
        stamps = [t.datetime() if callable(getattr(t,'datetime',None)) else t for t in ts.times]
        idx = pd.DatetimeIndex(stamps)-pd.Timedelta(days=1)
        v = np.array(ts.values,dtype=float)
        if getattr(ts,'nodata',None) is not None:
            v[np.asarray(ts.nodata,dtype=bool)] = np.nan
        v[(v < -1e30) | np.isin(v,[-901,-902])] = np.nan
        blocks.append(pd.Series(v,index=idx))
    if not blocks:
        return pd.Series(np.nan,index=dates)
    x = pd.concat(blocks).dropna()
    if x.index.has_duplicates and (x.groupby(level=0).nunique()>1).any():
        raise ValueError('Conflicting DSS blocks')
    return x[~x.index.duplicated()].reindex(dates)


def extract(fid, fpart, frame, projects, out):
    paths = [str(p) for p in fid.search_path('/*/*/*/*/*/*/', sort=1)]
    catalog = pd.DataFrame([p.split('/')[1:7]
                            for p in paths],columns=list('ABCDEF'))
    catalog['pathname'] = paths
    catalog.to_csv(out/'catalog.csv',index=False)
    chosen = catalog[(catalog.F.str.upper()==fpart.upper()) & (catalog.E.str.upper()=='1DAY')]
    grouped = defaultdict(list)
    for row in chosen.itertuples():
        grouped[row.B.upper(),row.C.upper()].append(row.pathname)
    print('DSS catalog',len(paths),'paths,',len(grouped),'selected daily series')
    if not grouped:
        print('F parts',catalog.F.value_counts().head(8).to_dict())
        return {}
    audit = []
    evidence = {}
    for p in projects:
        base = p.upper()
        series = {}
        def get(b,c):
            key = (b,c)
            if key in series:
                return series[key]
            paths = grouped.get(key,[])
            error = ''
            try:
                if len({path.split('/')[1].upper() for path in paths})>1:
                    raise ValueError('Ambiguous DSS A parts')
                v = read_blocks(fid,paths,frame.index)
            except Exception as exc:
                error = str(exc)
                v = pd.Series(np.nan,index=frame.index)
            audit.append([p,b,c,len(paths),v.count(),error])
            series[key] = v
            return v
        q = get(base+'-POOL','FLOW-OUT')
        aligned = q.notna().all()
        failures = []
        def verify(actual,expected,label):
            if not np.allclose(actual,expected,atol=.05,rtol=1e-6,equal_nan=True):
                failures.append(label)
        if p!=GP:
            verify(q,frame[p+'__release'],'release')
        else:
            verify(get('FOSTER-POOL','FLOW-OUT'),frame[p+'__release'],'Foster release')
        for suffix,field in [('COMBINED MIN TRIB','combined'),('MIN FLOW CUTS','limit'),
                             ('MAINSTEMFLOWAUG','augmentation')]:
            got = get(base+'-'+suffix,'FLOW-SPEC')
            expected = frame[p+'__'+field]
            if field=='augmentation' and expected.eq(0).all() and got.isna().all():
                continue
            verify(got,expected,field)
        if not aligned or failures:
            print('DSS evidence withheld',p,'missing outflow or disagreement',failures)
            continue
        cols = {'pool_out':q}
        for loc in [base,base+'-DAM']:
            for param in FIELDS:
                v = get(loc,param)
                if v.notna().any():
                    cols[loc+' '+param] = v
        for b,c in [('POOL','STOR'),('POOL','FLOW-IN'),('POOL','ELEV'),('RULE CURVE','STOR-ZONE')]:
            cols[b+' '+c] = get(base+'-'+b,c)
        cols['unregulated'] = get(base+'_IN','FLOW-UNREG')
        if p==GP:
            cols['Foster local'] = get('FOSTER_IN','FLOW-CUMLOC')
            cols['Foster curve'] = get('FOSTER-RULE CURVE','STOR-ZONE')
        for b,c in list(grouped):
            if ((b.startswith(base+'-') and c in ('FLOW-MAX','FLOW-MIN','FLOW-SPEC')) or
                    (base in b and ('MINRELEASEFOR' in b or 'BUFFERSTOR' in b))):
                cols[b+' '+c] = get(b,c)
        evidence[p] = pd.DataFrame(cols)
        evidence[p].to_csv(out/(p+'_evidence.csv'),index_label='date')
    pd.DataFrame(audit,columns=['project','B','C','blocks','days','read_error']).to_csv(
        out/'coverage.csv',index=False)
    print('Projects with matched DSS evidence',len(evidence),'of',len(projects))
    for field in FIELDS:
        print(field,'available at',sum(any(c.endswith(' '+field) for c in df) for df in evidence.values()),'matched projects')
    return evidence


def snapshot(path, report, frame, projects, out, fpart):
    if not path.is_file():
        print('No archived DSS found at',path)
        return {}
    if path.resolve().parent == report.parent.parent.resolve():
        newer = [r for r in report.parent.glob('*.json') if r.stat().st_mtime>report.stat().st_mtime]
        if newer:
            print('Skipping simulation folder DSS because a newer compute exists. Use --dss with an archived copy.')
            return {}
    from pydsstools.heclib.dss import HecDss
    with tempfile.TemporaryDirectory() as tmp:
        copy = Path(tmp)/'test.dss'
        before = path.stat()
        shutil.copyfile(path,copy)
        after = path.stat()
        if (before.st_size,before.st_mtime_ns)!=(after.st_size,after.st_mtime_ns):
            raise ValueError('DSS changed during copy')
        fid = HecDss.Open(str(copy),mode='r')
        try:
            return extract(fid,fpart,frame,projects,out)
        finally:
            fid.close()


def clues(row,q):
    ids, matches = [], []
    for label,value in row.items():
        if pd.isna(value):
            continue
        if label.endswith(('RULEID','CONSTRAINTID','ZONEID','FLOW-MAXLIM','FLOW-MINLIM','FLOW-DECISION')):
            ids.append('%s=%g'%(label,value))
        if label.endswith(('FLOW-MAX','FLOW-SPEC','FLOW-MAXLIM')) and abs(value-q)<=TOL:
            matches.append(label)
    return ' | '.join(ids), ' | '.join(matches)


def interpretation(row, q, request, cap):
    if pd.notna(cap) and cap < request and abs(q-cap)<=TOL:
        return 'Outflow matches the reduced cap. Check rule IDs for ties.'
    if q >= request-TOL:
        return 'No material physical deficit relative to the BiOp request.'
    if pd.notna(cap) and q > cap+TOL:
        return 'The recorded cap was exceeded. Check higher priority operations and timing.'
    for label,val in row.items():
        if label.endswith(' FLOW-MAXLIM') and abs(val-q)<=TOL:
            return f'{label} equals outflow below the request. Check the constraint ID for the source of this ceiling.'
    for label,val in row.items():
        if label.endswith(' FLOW-DECISION') and val>q+TOL:
            return 'Decision exceeds outflow. Check outlet capacity, available storage and decision timing.'
    return 'Cause unresolved. Inspect the active zone, release decision, maximum limits and outlet capacities.'


def examples(frame,primary,ref,evidence,out):
    records = []
    for p in ref['demand']:
        k = p+'__'
        if p==GP and p not in evidence:
            print('Green Peter physical cases skipped. Foster outflow is not Green Peter outflow.')
            continue
        q = evidence[p].pool_out if p in evidence else frame[k+'release']
        combined,aug,cap = [frame[k+v] for v in ('combined','augmentation','limit')]
        target = np.maximum(combined,aug)
        cases = [classify(t,l,r) for t,l,r in zip(target,cap,q)]
        x = pd.DataFrame(dict(project=p,case=cases,combined=combined,augmentation=aug,
            biop=target,limit=cap,actual=q,driver=np.where(aug>combined,'augmentation','combined'),
            cap_reduction_pct=100*(1-cap/target.where(target>0)).clip(0,1).fillna(0),
            actual_shortfall_pct=100*(1-q/target.where(target>0)).clip(lower=0),
            actual_minus_biop=q-target,actual_minus_cap=q-cap,
            unmet_augmentation_cfs=(aug-q).clip(lower=0),
            shared_fraction=frame[k+'fraction'],priority_fraction=primary[k+'fraction'],
            demand=frame[k+'demand']),index=frame.index)
        records.append(x)
    daily = pd.concat(records).rename_axis('date').reset_index()
    daily.to_csv(out/'scenarios.csv',index=False)
    eligible = daily[(daily.demand>0)&(daily.biop>0)]
    counts = eligible.groupby(['case','driver']).size().unstack(fill_value=0)
    print('Demand project-days by controlling request')
    print(counts.to_string())
    traces = []
    for (case,driver),group in eligible.groupby(['case','driver']):
        # One high-impact date per project and scenario. Trace all its sites.
        for p,days in group.groupby('project'):
            r = days.sort_values(['cap_reduction_pct','actual_shortfall_pct','demand'],
                                 ascending=False).iloc[0]
            day = r.date
            evidence_row = evidence[p].loc[day] if p in evidence else {}
            ids,matches = clues(evidence_row,r.actual)
            reason = interpretation(evidence_row,r.actual,r.biop,r.limit)
            for key,spec in ref['sites'].items():
                if p not in spec['weights']:
                    continue
                factors = {name:w*(1-frame.loc[day,name+'__fraction']) for name,w in spec['weights'].items()}
                reduction = sum(factors.values())
                trace = dict(r)
                trace.update(site=key,weight=spec['weights'][p],project_effect=factors[p],
                             other_effect=reduction-factors[p],site_fraction=1-reduction,
                             decision_records=ids,coincident_limits=matches,interpretation=reason)
                for kind,sign in [('Diversion',1),('Return',-1)]:
                    name = kind+' '+key
                    volume,storage = spec[kind][1][day.month-1]
                    gross = sign*volume
                    trace[kind+'_scheduled'] = gross
                    trace[kind+'_protected'] = gross*(1-storage)
                    trace[kind+'_expected'] = gross*(1-storage*reduction)
                    trace[kind+'_shared'] = sign*frame.loc[day,name]
                    trace[kind+'_priority'] = sign*primary.loc[day,name]
                    trace[kind+'_from_project'] = gross*storage*factors[p]
                traces.append(trace)
    if not traces:
        print('No comparable positive-demand examples.')
        return
    table = pd.DataFrame(traces)
    table.to_csv(out/'site_examples.csv',index=False)
    lines = []
    for (case,driver),group in table[table.Diversion_scheduled>0].groupby(['case','driver']):
        g = group.copy()
        g['isolated'] = g.other_effect.abs()<1e-8
        g['positive_return'] = g.Return_scheduled>0
        g['both_unchanged'] = ((g.Diversion_shared-g.Diversion_scheduled).abs()<1e-5)&(
            (g.Return_shared-g.Return_scheduled).abs()<1e-5)
        if case=='Below request without reduction':
            g = g.sort_values(['both_unchanged','actual_shortfall_pct'],ascending=False)
        elif 'reduced cap' in case:
            g = g.sort_values(['isolated','positive_return','Diversion_from_project'],ascending=False)
        r = g.iloc[0]
        cap = 'absent' if pd.isna(r.limit) else '%.2f'%r.limit
        lines += ['',f'{case} | {driver} | {r.project} | {r.date.date()} | site {r.site}',
                  f'Combined {r.combined:.2f}, augmentation {r.augmentation:.2f}, BiOp {r.biop:.2f}, cap {cap}, released {r.actual:.2f} cfs.',
                  f'Cap reduction {r.cap_reduction_pct:.2f}%, actual shortfall {r.actual_shortfall_pct:.2f}%.',
                  f'Site reduction = {100*r.weight:.2f}% weight x {r.cap_reduction_pct:.2f}% cut + {100*r.other_effect:.2f} points from other suppliers = {100*(1-r.site_fraction):.2f}%.']
        for kind in ['Diversion','Return']:
            lines.append('%s cfs scheduled %.3f, protected %.3f, expected %.3f, shared %.3f, priority %.3f.'%(
                kind,*(r[kind+'_'+field] for field in ['scheduled','protected','expected','shared','priority'])))
        lines.append(r.interpretation)
        lines.append('Decision evidence '+(r.decision_records or 'unavailable'))
        lines.append('Numeric matches only '+(r.coincident_limits or 'none identified'))
    text = '\n'.join(lines)
    (out/'walkthrough.txt').write_text(text,encoding='utf-8')
    print(text)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('root',type=Path)
    parser.add_argument('--simulation',default='PostProcessWithdrawalsTest')
    parser.add_argument('--tag',default=TEST)
    parser.add_argument('--dss',type=Path)
    args = parser.parse_args()
    sim = args.root/'rss'/args.simulation
    report = sim/'modelReports'/(args.tag+'.json')
    if not report.is_file():
        raise SystemExit('Pinned compute report missing: '+str(report))
    doc = json.loads(report.read_text(encoding='utf-8-sig'))
    fpart = doc['compute']['output_fpart']
    diffs = assess(args.root,report)
    out = sim/('audit_'+args.tag)/datetime.now().strftime('cases_%Y%m%d_%H%M%S_%f')
    out.mkdir(exist_ok=True)
    inventory = []
    for op in doc.get('operations',[]):
        for zone,items in op.get('rule_inventory',{}).get('zone_references',{}).items():
            for item in items:
                inventory.append(dict(item,project=op.get('reservoir'),zone=zone))
    pd.DataFrame(inventory).to_csv(out/'rule_inventory.csv',index=False)
    frame = read_daily(sim/('shared_withdrawals_'+args.tag+'.csv'),245)
    primary = read_daily(sim/('withdrawals_'+args.tag+'.csv'),205)
    if args.tag==TEST:
        dates = pd.date_range('2000-10-01','2010-09-30')
        if len(frame)!=len(dates)+1 or not frame.index[-len(dates):].equals(dates):
            raise SystemExit('Expected exactly WY 2001-2010 after initial boundary')
        frame = frame.loc[dates]
        frame.index.name = 'date'
    else:
        frame = frame.loc[pd.read_csv(out.parent/'Detroit.csv',parse_dates=['date']).date]
    ref = json.loads(REF.read_text())
    evidence = {}
    try:
        evidence = snapshot(args.dss or sim/'simulation.dss',report,frame,ref['demand'],out,fpart)
    except Exception as exc:
        print('DSS inspection unavailable:',exc)
    examples(frame,primary.loc[frame.index],ref,evidence,out)
    print('Evidence directory',out)
    if not diffs.empty:
        raise SystemExit(2)


if __name__=='__main__':
    main()
