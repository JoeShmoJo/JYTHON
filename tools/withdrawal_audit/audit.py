"""Offline daily audit of a paired Willamette compute. No ResSim or DSS imports."""
import argparse
import hashlib
import json
from pathlib import Path
import re
import numpy as np
import pandas as pd

AF = 86400 / 43560
GP = 'Green Peter'
HC = 'Hills Creek'
REF = Path(__file__).with_name('reference.json')


def read_daily(path, width):
    with path.open(encoding='utf-8-sig') as stream:
        sep = '\t' if '\t' in stream.readline() else ','
    x = pd.read_csv(path, sep=sep, encoding='utf-8-sig')
    # Normalize new exports to the legacy internal names for QA and plotting.
    raw = [k for k in x if k.endswith('__raw')]
    if raw:
        pairs = {k: k[:-5]+'__original' for k in raw}
        if len(raw) != 19 or not set(pairs.values()).issubset(x) or any(k.endswith('__adjusted') for k in x):
            raise ValueError('Incomplete or mixed junction schema in '+str(path))
        x.rename(columns={**pairs, **{v: k[:-5]+'__adjusted' for k,v in pairs.items()}}, inplace=True)
    if len(x.columns) != width or x.empty:
        raise ValueError('Unexpected schema or empty file '+str(path))
    t = x.pop('Timestamp').astype(str).str.strip()
    if t.str.fullmatch(r'\d+(?:\.0+)?').all():
        dates = pd.to_datetime(t.astype(float), unit='D', origin='1899-12-30')-pd.Timedelta(days=1)
    else:
        dates = pd.to_datetime(t.str.replace(r'[ T]24:?00(?::00)?$', '', regex=True))
        if t.str.contains(r'[ T]00:?00(?::00)?$').all():
            dates -= pd.Timedelta(days=1)
    if dates.isna().any() or not dates.diff().iloc[1:].eq(pd.Timedelta(days=1)).all():
        raise ValueError('Gaps or duplicates in '+path.name)
    x.index = pd.DatetimeIndex(dates,name='date')
    return x


def assess(root, report, raw=None):
    c = json.loads(report.read_text(encoding='utf-8-sig'))['compute']
    tag = c['output_fpart']+'_'+c['compute_id']
    if tag != report.stem:
        raise ValueError('Report name and compute identity differ')
    cfg = c['effective_alternative_configuration']
    print('Compute',tag, 'method',cfg.get('withdrawalShortfallMethod'))
    if str(cfg.get('withdrawalShortfallMethod')).lower() != 'both':
        raise ValueError('Need both methods from one compute')
    sim = report.parent.parent
    files = [sim/(prefix+'withdrawals_'+tag+'.csv') for prefix in ('','shared_')]
    for path in files:
        if not path.is_file():
            raise ValueError('No completed '+path.name+'. Check CleanUp and wait for completion.')
    a,b = [read_daily(path,w) for path,w in zip(files,[205,245])]
    if not a.index.equals(b.index):
        raise ValueError('Paired date axes differ')
    same = a.filter(regex='__(original|release|minimum|demand)$')
    if not np.array_equal(same.values,b[same.columns].values):
        raise ValueError('Physical flows or schedules differ between methods')
    boundary = (a.filter(regex='__release$').iloc[0]==0).all()
    keep = ~((a.index>='1935-10-01') & (a.index<'1936-01-01'))
    if boundary:
        keep[0] = False
    a,b = a.loc[keep],b.loc[keep]
    dates = a.index
    if dates.empty:
        raise ValueError('No evaluation dates')
    print('Dates',dates[0].date(),dates[-1].date(),'days',len(dates),'excluded',sum(~keep))
    out = sim/('audit_'+tag)
    out.mkdir(exist_ok=True)
    ref = json.loads(REF.read_text())
    sources = [report, REF]+files
    def table(key):
        path = root/cfg[key]
        sources.append(path)
        with path.open(encoding='utf-8-sig') as stream:
            start = next((i for i,line in enumerate(stream) if line.startswith(('Month,','Variable,','Location,'))),None)
        if start is None:
            raise ValueError('Missing table header in '+str(path))
        return pd.read_csv(path,skiprows=start,comment='#',encoding='utf-8-sig')
    md = [(t.month,28 if t.month==2 and t.day==29 else t.day) for t in dates]
    month = dates.month.to_numpy()-1
    def schedule(key):
        frame = table(key).set_index(['Month','Day']).fillna(0)
        daily = frame.loc[md].copy()
        daily.index = dates
        return frame, daily
    year, mins = schedule('minFlowConfigCSV')
    _, demand = schedule('withdrawalConfigCSV')
    _, sites = schedule('diversionConfigCSV')
    regress = table('residualVolumeRegressionsCSV')
    support = table('mainstemFlowAugReservoirConfigCSV').set_index('Variable')
    if raw:
        sources.append(raw)
        extra = pd.read_csv(raw,parse_dates=['date']).set_index(['project','date'])
        if set(extra.compute_id.astype(str)) != {str(c['compute_id'])} or not extra.index.is_unique:
            raise ValueError('Supplement has incorrect compute ID or duplicate days')
    issues = []
    def check(label, actual, expected, tol=1e-5):
        x,y = np.broadcast_arrays(np.asarray(actual,float), np.asarray(expected,float))
        bad = ~np.isfinite(x) | ~np.isfinite(y) | (np.abs(x-y)>tol)
        if bad.any():
            i = np.flatnonzero(bad)[0]
            issues.append([label,bad.sum(),dates[i].date(),x[i],y[i]])
    factors = {'priority':{},'shared':{}}
    summary = []
    yearly = []
    wy = dates.year+(dates.month>=10)
    for p,monthly in ref['demand'].items():
        k = p+'__'
        q,m,d = b[k+'release'],mins[p],demand[p]
        combined,aug,cap = [b[k+v] for v in ('combined','augmentation','limit')]
        check(k+'minimum',b[k+'minimum'],m)
        check(k+'demand',b[k+'demand'],d)
        check(k+'workbook demand',d,np.take(monthly,month))
        check(k+'release valid',q,q.clip(lower=0))
        if p != GP:
            check(k+'combined vs min+demand',combined,m+d,.05)
        participates = str(support.loc['SupportsSalem',p]).lower()=='true'
        if not participates:
            check(k+'nonparticipant augmentation',aug,0)
        check(k+'augmentation valid',aug,aug.clip(lower=0))
        check(k+'combined valid',combined,combined.clip(lower=0))
        enabled = cfg.get('cutMinFlowsActive',True)
        if isinstance(enabled,dict):
            enabled = enabled.get(p,True)
        params = regress.loc[regress.Location==p].set_index(['Month','Day']).reindex(md)
        params.index = dates
        expected = params.Intercept.notna() & (dates.month<=9) & (str(enabled).lower()=='true') & (p!=HC)
        floor = year[p].min()
        target = pd.concat([combined,aug],axis=1).max(axis=1)
        cut = (target-cap).clip(lower=0).fillna(0.)
        check(k+'target',b[k+'target'],target)
        check(k+'cap floor',cap.fillna(floor),cap.fillna(floor).clip(lower=floor),.05)
        physical = (q-m).clip(lower=0).clip(upper=d)
        ratios = [1-(d-physical)/d.where(d>0),1-cut/target.where(target>0)]
        for method,frame,r in zip(factors,[a,b],ratios):
            r = r.fillna(1.).clip(0,1)
            factors[method][p] = r
            for name,val in [('fraction',r),('delivered',d*r),('shortage',d*(1-r)),
                            ('minimum_deficit',(m-q).clip(lower=0)),('above_combined',(q-m-d).clip(lower=0))]:
                check(method+' '+k+name,frame[k+name],val)
        priority,shared = [d*(1-factors[v][p]) for v in factors]
        active = cut>.01
        binding = pd.concat([target,cap],axis=1).min(axis=1)
        detail = pd.DataFrame(dict(wy=wy,release=q,minimum=m,demand=d,combined=combined,
            augmentation=aug,limit=cap,target=target,cut_cfs=cut,capped_target=binding,
            missing_limit=expected & cap.isna(),unexpected_limit=~expected & cap.notna(),
            aug_controls=aug>combined+.01,priority_shortage=priority,shared_shortage=shared,
            priority_only=(priority>.01)&(shared<=.01),shared_only=(shared>.01)&(priority<=.01)))
        if p != GP:
            detail['release_minus_capped_target'] = q-binding
            detail['above_active_cap'] = active & (q>cap+.1)
            detail['below_capped_target'] = q<binding-.1
        if raw and p in extra.index.get_level_values(0):
            z = extra.loc[p].reindex(dates)
            replay_inputs(p,z,params,expected,floor,cap,combined,aug,m+d,check)
        detail.to_csv(out/(p+'.csv'),float_format='%.7g')
        flags = detail.select_dtypes(include='bool').astype(int)
        flags['cut_days'] = active.astype(int)
        flags['cap_days'] = cap.notna().astype(int)
        flags['aug_cut_days'] = (active & detail.aug_controls).astype(int)
        flags['priority_AF'] = priority*AF
        flags['shared_AF'] = shared*AF
        yearly.append(flags.groupby(wy).sum().assign(project=p))
        summary.append(dict(project=p,**flags.sum().to_dict()))
    totals = pd.DataFrame(index=dates)
    for method,x in [('priority',a),('shared',b)]:
        points = {}
        amounts = {}
        for site,spec in ref['sites'].items():
            missing = sum(w*(1-factors[method][p]) for p,w in spec['weights'].items())
            check(method+' '+site+' fraction',x[site+'__fraction'],1-missing)
            for kind,sign in [('Diversion',1),('Return',-1)]:
                name = kind+' '+site
                point,monthly = spec[kind]
                q,scalable = np.array(monthly)[month].T
                if method=='priority':
                    check(name+' workbook schedule',sites[name],q)
                amounts[name] = q*(1-missing*scalable)
                check(method+' '+name,x[name],amounts[name])
                points.setdefault(point,{'Diversion':0.,'Return':0.})[kind] += amounts[name]*sign
        for point,v in points.items():
            k = point+'__'
            adjusted = x[k+'original']-v['Diversion']+v['Return']
            for field,val in [('withdrawn',v['Diversion']),('returned',v['Return']),('adjusted',adjusted)]:
                check(method+' '+k+field,x[k+field],val)
            new = (adjusted<-.00001)&(x[k+'original']>=0)
            if new.any():
                print(method,point,'new negative days',new.sum())
        daily = pd.DataFrame(amounts)
        daily.to_csv(out/(method+'_replay.csv'),float_format='%.8f')
        totals[method+'_net_AF'] = daily.sum(axis=1)*AF
    totals['shared_minus_priority_AF'] = totals.shared_net_AF-totals.priority_net_AF
    totals['days'] = 1
    annual = totals.groupby(wy).sum()
    annual.to_csv(out/'annual.csv',index_label='water_year')
    print('Largest net differences in AF')
    print(annual.loc[annual.shared_minus_priority_AF.abs().nlargest(5).index].round(1).to_string())
    pd.concat(yearly).to_csv(out/'project_year.csv',index_label='water_year')
    results = pd.DataFrame(summary).set_index('project')
    results.to_csv(out/'projects.csv')
    print(results.round(1).to_string(na_rep='n/a'))
    diffs = pd.DataFrame(issues,columns=['check','days','first_date','actual','expected'])
    diffs.to_csv(out/'mismatches.csv',index=False)
    (out/'inputs.json').write_text(json.dumps({str(f):hashlib.sha256(f.read_bytes()).hexdigest()
                                              for f in sources},indent=2))
    print('Audit folder',out)
    print('Checks with differences',len(diffs))
    if issues:
        print(diffs.head(12).to_string(index=False))
    if not raw:
        print('Output audit only. Cap reconstruction, augmentation inputs and Foster balance unverified.')
    return diffs


def replay_inputs(p,z,params,expected,floor,cap,combined,aug,minimum,check):
    """Optional independent reconstruction from aligned daily operational inputs."""
    dates = z.index
    def compare(name,got,want,mask):
        print('Reconstructing',p,name,int(mask.sum()),'days')
        check(p+' '+name,got.where(mask,0),want.where(mask,0),.1)
    if 'unreg30_kaf' in z and z.unreg30_kaf.notna().any():
        remaining = (pd.to_datetime(dates.year.astype(str)+'-09-30')-dates).days+1
        forecast = np.maximum(params.Min_Vol,params.Intercept+params.Slope*z.unreg30_kaf-2*params.Std_Err)
        surplus = z.prev_storage_af-z.sep_target_af
        if p=='Lookout Point':
            surplus += z.hcr_prev_af-z.hcr_target_af
        to_sep = (1000*forecast+surplus)/np.maximum(1,remaining)/AF
        to_curve = z.inflow_cfs+(z.prev_storage_af-z.curve_af)/AF
        compare('cap',cap,np.maximum(to_curve,to_sep).clip(lower=max(0,floor)),expected)
    if p==GP and 'foster_local_cfs' in z and z.foster_local_cfs.notna().any():
        required = minimum+(z.foster_curve_af-z.foster_prev_curve_af)/AF-z.foster_local_cfs
        compare('Foster balance',combined,required.clip(lower=0),minimum.notna())
    if 'salem_cfs' in z and z.salem_cfs.notna().any():
        requested = np.maximum(z.salem_cfs,z.albany_cfs)
        available = z.inflow_cfs+(z.prev_storage_af-z.buffer_af)/AF
        compare('internal augmentation',aug,np.minimum(requested,available).clip(lower=0),minimum.notna())


if __name__=='__main__':
    cli = argparse.ArgumentParser()
    cli.add_argument('root',type=Path)
    cli.add_argument('--simulation',default='PostProcessWithdrawalsTest')
    cli.add_argument('--report',type=Path)
    cli.add_argument('--inputs',type=Path)
    args = cli.parse_args()
    report = args.report
    if not report:
        reports = args.root/'rss'/args.simulation/'modelReports'
        report = max(reports.glob('ALL_D-----0_*.json'),key=lambda f:f.stat().st_mtime_ns,default=None)
        if not report:
            raise SystemExit('No ALL_D report in '+str(reports))
    try:
        differences = assess(args.root,report,args.inputs)
    except (OSError,ValueError,KeyError) as error:
        raise SystemExit('Audit stopped: '+str(error))
    raise SystemExit(0 if differences.empty else 2)
