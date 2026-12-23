"""Rebuild independent 2070 reference from the original workbook and network."""
import io
import json
import subprocess
from pathlib import Path
import openpyxl

BOOK = '28bd121424a930c3929d96c5473cbc206ed4931b:BA_ReEval_Ag plus MI Diversion_Base and PA.xlsx'
NET = ('29515bf:NWP_Willamette_Master_2026_11_10_Multithread/scripts/'
       'rts-setup-package/optional-diversion-postprocess/network.json')


def blob(key):
    return subprocess.check_output(['git','show',key])


def build():
    book = blob(BOOK)
    values = openpyxl.load_workbook(io.BytesIO(book),data_only=True)
    formulas = openpyxl.load_workbook(io.BytesIO(book))
    flow = values['Flow to meet Demand']
    network = json.loads(blob(NET))['network']['elements']
    projects = ['Hills Creek','Lookout Point','Cougar','Green Peter','Green Peter',
                'Detroit','Fall Creek','Cottage Grove','Dorena','Blue River','Fern Ridge']
    totals = {}
    for m in range(1,13):
        amounts = dict.fromkeys(projects,0.)
        if 4 <= m <= 10:
            for col,p in enumerate(projects,4):
                amounts[p] += flow.cell(182+m,col).value or 0
        for p,q in amounts.items():
            totals.setdefault(p,[]).append(round(q))
    sites = {}
    for j,key in enumerate(['1 down','1 up']+list(map(str,range(2,16)))):
        weights = {}
        for col,p in enumerate(projects,4):
            w = flow.cell(4+12*max(0,j-1),col).value or 0
            if w:
                weights[p] = weights.get(p,0)+w
        assert abs(sum(weights.values())-1)<1e-9
        sites[key] = {'weights':weights}
        for label,row in [('Diversion',8+j),('Return',30+j)]:
            name = label+' '+key
            point = network['diversion:'+name]['junction']
            monthly = []
            for col in range(3,15):
                cell = values['Div-Return Paste'].cell(row,col)
                q = cell.value or 0
                ratio = 0
                if q:
                    addr = formulas['Div-Return Paste'][cell.coordinate].value.split('!')[1].replace('$','')
                    storage = values['2070AgMI'][addr].value or 0
                    permit = values['MI permits'][addr].value or 0
                    assert abs(q-storage-permit)<1e-7
                    ratio = storage/q
                monthly.append([round(q),ratio])
            sites[key][label] = [point,monthly]
    Path(__file__).with_name('reference.json').write_text(json.dumps(
        dict(book=BOOK,network=NET,demand=totals,sites=sites),indent=1)+'\n')


if __name__ == '__main__':
    build()
