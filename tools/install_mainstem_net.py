"""Install the two-station net demand adjustment into a local ALL_D watershed."""
from pathlib import Path
import re
import shutil
import sys
import tempfile

SOURCE = Path(__file__).resolve().parents[1] / 'NWP_Willamette_Master_2026_11_10_Multithread/scripts'
SV = 'externalSVs/MainstemFlowAugSV.py'
CONFIG = 'alt_config/ALL_D.txt'
HELPER = 'mainstem_net.py'
FLAG = b'mainstemFlowAugIncludeWaterSupply'


def patch(data):
    # Preserve local changes outside the three insertion sites.
    source = (SOURCE/SV).read_text()
    code = data.decode('latin1')
    if 'observe_rule(' in code:
        raise ValueError('Legacy per-step observer still present')
    newline = '\r\n' if '\r\n' in code else '\n'
    for start,end,old in [
        ('        self.mainstemNet = None','        self.initializeLocalTSCs(currentVariable, tsNames)',''),
        ('        if self.mainstemNet is not None:\n            from mainstem_net','        self.hasComputed = True',''),
        ('                futureTarget = interpTbl','                #If min flow is 0,',
         '                minFlowTarget = max(minFlowTarget, interpTbl(minFlowTable, wyType, date3Days))\n')]:
        pos = source.index(start)
        new = source[pos:source.index(end,pos)].replace('\n',newline)
        if new in code:
            continue
        anchor = old.replace('\n',newline) or end
        if code.count(anchor)!=1 or start.replace('\n',newline) in code:
            raise ValueError('Unrecognized local changes near '+anchor.strip())
        code = code.replace(anchor,new if old else new+end)
    return code.encode('latin1')


def install(root):
    scripts = root/'scripts'
    cfg = (scripts/CONFIG).read_bytes()
    pattern = rb'(?im)^[ \t]*'+FLAG+rb'[ \t]*:[^\r\n]*'
    hits = re.findall(pattern,cfg)
    if hits and (len(hits)>1 or hits[0].split(b':',1)[1].strip().lower() not in (b'true',b'false')):
        raise ValueError('Ambiguous ALL_D net demand setting')
    setting = FLAG+b': true'
    cfg = re.sub(pattern,setting,cfg) if hits else cfg.rstrip(b'\r\n')+b'\r\n'+setting+b'\r\n'
    helper = (SOURCE/HELPER).read_bytes()
    if (scripts/HELPER).exists() and (scripts/HELPER).read_bytes().replace(b'\r\n',b'\n') != helper.replace(b'\r\n',b'\n'):
        raise ValueError('Local mainstem_net.py differs from the staged helper')
    edits = {HELPER:helper,SV:patch((scripts/SV).read_bytes()),CONFIG:cfg}
    changed = [k for k,v in edits.items() if not (scripts/k).exists() or (scripts/k).read_bytes()!=v]
    if changed:
        backup = Path(tempfile.mkdtemp(prefix='mainstem-backup-',dir=str(root)))
        print('Backup',backup)
        for key in changed:
            if (scripts/key).exists():
                (backup/key).parent.mkdir(parents=True,exist_ok=True)
                shutil.copy2(scripts/key,backup/key)
        try:
            for key in changed:
                (scripts/key).write_bytes(edits[key])
                if (scripts/key).read_bytes()!=edits[key]:
                    raise IOError(key)
        except Exception:
            for key in changed:
                if (backup/key).exists():
                    shutil.copy2(backup/key,scripts/key)
                elif (scripts/key).exists():
                    (scripts/key).unlink()
            raise
    print('Updated',changed)
    print('ALL_D',setting.decode())


if __name__=='__main__':
    install(Path(sys.argv[1]).resolve())
