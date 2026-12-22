"""Rebuild the offline review from the saved workbook and the tracked schedules.
Run with Python 3 and openpyxl. Excel formulas must have saved results.
"""
import calendar
import csv
import json
import math
from pathlib import Path

import openpyxl
from openpyxl.formula import Tokenizer
from openpyxl.utils import get_column_letter as col, range_boundaries

OUT = Path(__file__).resolve().parent
ROOT = OUT.parent
BOOK = ROOT / 'BA_ReEval_Ag plus MI Diversion_Base and PA.xlsx'
RULES = ROOT / 'NWP_Willamette_Master_2026_11_10_Multithread/scripts/externalRules'
PROJECTS = ['Hills Creek', 'Lookout Point', 'Cougar', 'Green Peter', 'Foster',
            'Detroit', 'Fall Creek', 'Cottage Grove', 'Dorena', 'Blue River', 'Fern Ridge']
SITES = ['1 down', '1 up'] + list(map(str, range(2, 16)))
book = openpyxl.load_workbook(BOOK)
cache = openpyxl.load_workbook(BOOK, data_only=True)
nodes = {}


def trace(sheet, address):
    key = sheet + '!' + address
    if key in nodes:
        return key
    cell = book[sheet][address]
    result = cache[sheet][address]
    if result.data_type == 'e' or (cell.data_type == 'f' and result.value is None):
        raise ValueError('Missing result or Excel error at ' + key)
    refs = []
    formula = cell.value if cell.data_type == 'f' else ''
    nodes[key] = [result.value, formula, refs]
    if formula:
        for token in Tokenizer(formula).items:
            if token.subtype != 'RANGE':
                continue
            tab, _, ref = token.value.replace('$', '').rpartition('!')
            left, top, right, bottom = range_boundaries(ref)
            for row in range(top, bottom+1):
                for c in range(left, right+1):
                    refs.append(trace(tab.strip("'") or sheet, col(c)+str(row)))
    return key


def number(sheet, address):
    return nodes[trace(sheet, address)][0] or 0


def check(a, b, label):
    if not math.isclose(a, b, abs_tol=1e-6):
        raise ValueError((label, a, b))


def write(name, rows):
    with (OUT/name).open('w', encoding='utf-8', newline='') as f:
        csv.writer(f, lineterminator='\n').writerows(rows)


def schedule(name):
    with (RULES/(name+'.csv')).open(encoding='utf-8-sig') as f:
        rows = list(csv.DictReader(line for line in f if not line.startswith('#')))
    if len({(int(r['Month']), int(r['Day'])) for r in rows}) != 365:
        raise ValueError(name)
    return rows


matrix = [['Variant', 'Reach', 'Project', 'Storage AF', 'Share', 'Share cell',
           'Month', 'Reach demand cfs', 'Project contribution cfs', 'Contribution cell']]
sites = [['Variant', 'Site', 'Month', 'Diversion cfs', 'Return signed cfs',
          'Diversion cell', 'Return cell']]
comparison = [['Variant', 'Schedule', 'Month', 'Column', 'Workbook cfs',
               'Rounded cfs', 'CSV cfs', 'Days different']]
bridge = [['Variant','Reach','Month','Ag AF','MI AF','Storage demand AF',
           'Permit AF (whole reach)','Gross site AF','Return magnitude AF','Net site AF',
           'Storage plus permits less modeled gross AF']]
variants = {}
for variant, suffix in [('2070', ''), ('Base', '_Base')]:
    flow = 'Flow to meet Demand' + suffix
    paste = 'Div-Return Paste' + suffix
    reaches = []
    totals = {}
    pairs = {}
    for j in range(15):
        row = 4 + 12*j
        name = book[flow]['A'+str(row-1)].value
        weights = [number(flow,col(4+i)+str(row)) for i in range(11)]
        check(sum(weights), 1, name)
        storage = [number('StoragePercents', 'E'+str(k)) if w else 0
                   for k,w in zip([11,15,23,35,39,43,19,3,7,27,31], weights)]
        demand = {}
        for m in range(4,11):
            r = str(row + m - 2)
            q = number(flow, 'C'+r)
            demand[m] = q
            for i, (w, af) in enumerate(zip(weights, storage)):
                check(w, af/sum(storage), name)
                cell = col(4+i)+r
                part = number(flow, cell)
                check(part, q*w, flow+'!'+cell)
                if w:
                    matrix.append([variant, j+1, PROJECTS[i], af, w, flow+'!'+col(4+i)+str(row),
                                   m, q, part, flow+'!'+cell])
        reaches.append(dict(name=name, weights=weights, demand=demand, row=row))
    for m in range(1,13):
        totals[m] = {}
        for i, project in enumerate(PROJECTS):
            q = number(flow,col(4+i)+str(182+m)) if 4<=m<=10 else 0
            check(q, sum(r['weights'][i]*r['demand'].get(m,0) for r in reaches), project)
            totals[m][project] = q
        totals[m]['Green Peter'] += totals[m].pop('Foster')
        pairs[m] = {}
        for j, site in enumerate(SITES):
            cells = [col(2+m)+str(row+j) for row in (8,30)]
            vals = [number(paste, c) for c in cells]
            sites.append([variant,site,m]+vals+[paste+'!'+c for c in cells])
            for prefix,v in zip(('Diversion ', 'Return '),vals):
                pairs[m][prefix+site] = v
    for name, table in [('WithdrawalConfig',totals),('DiversionConfig_ALT',pairs)]:
        rows = schedule(name)
        different = 0
        for m, cols in table.items():
            for k,v in cols.items():
                values = [float(r[k]) for r in rows if int(r['Month'])==m]
                if len(set(values))!=1:
                    raise ValueError('Unexpected daily variability: '+k)
                n = sum(f != round(v) for f in values)
                different += n
                comparison.append([variant,name,m,k,v,round(v),values[0],n])
        print(variant,name,'daily mismatches',different)
    for j, reach in enumerate(reaches):
        code = col(5 + 3*j)
        members = SITES[:2] if j == 0 else [SITES[j+1]]
        for m in range(1,13):
            conversion = calendar.monthrange(2001,m)[1]*240/121
            gross = sum(pairs[m]['Diversion '+site] for site in members)*conversion
            returned = -sum(pairs[m]['Return '+site] for site in members)*conversion
            ag, mi, permit = [number(tab,code+str(69+m)) if 4<=m<=10 else 0
                              for tab in (variant+'Ag',variant+'MI','MI permits')]
            check(ag+mi, reach['demand'].get(m,0)*conversion,reach['name'])
            bridge.append([variant,j+1,m,ag,mi,ag+mi,permit,gross,returned,gross-returned,
                           ag+mi+permit-gross])
    for tab in (variant+'Ag',variant+'MI',variant+'AgMI',variant+'AgMILive','MI permits'):
        for cell in ('E81','AL13','AU13','AR13','B81'):
            trace(tab,cell)
    annual = number(flow,'O195')
    check(annual, sum(sum(q.values())*calendar.monthrange(2001,m)[1]*240/121 for m,q in totals.items()),flow)
    variants[variant] = dict(flow=flow,paste=paste,reaches=reaches,annual=annual,totals=totals,pairs=pairs)
    for reach in (1,2,3,11):
        print(variant,reach,sum(variants[variant]['reaches'][reach-1]['demand'][m]*calendar.monthrange(2001,m)[1]*240/121 for m in range(4,11)))
    print('annual AF',annual, 'site volumes', [sum(v*calendar.monthrange(2001,m)[1]*240/121 for m,a in pairs.items() for k,v in a.items() if k.startswith(prefix)) for prefix in ('Diversion','Return')])
write('monthly_bridge.csv',bridge)
write('shares.csv',matrix)
write('site_schedules.csv',sites)
write('comparison.csv',comparison)
print('Cells traced',len(nodes))
payload = json.dumps([PROJECTS,SITES,variants,nodes],allow_nan=False, separators=(',',':')).replace('<','\\u003c')
template = (OUT/'template.html').read_text(encoding='utf-8')
(OUT/'explorer.html').write_text(template.replace('/*WORKBOOK*/',payload), encoding='utf-8')
