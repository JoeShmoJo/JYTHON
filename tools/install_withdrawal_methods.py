"""Remove the legacy per-step hooks and install CleanUp accounting. Run from a staged archive."""
from pathlib import Path
import re
import sys
import shutil
import tempfile

SOURCE = Path(__file__).resolve().parents[1] / 'NWP_Willamette_Master_2026_11_10_Multithread/scripts'
RULES = {
    'externalRules/MinFlowPlusWithdrawal.py': ('combined', ['0.0', 'totalFlow']),
    'externalSVs/MainstemFlowAugSV.py': ('augmentation', ['0', '0', 'tsCur', '0', 'ruleValue']),
    'externalRules/MinFlowCuts.py': ('limit', ['None', 'None', 'None', 'releaseLimit']),
}


def remove_hooks(data, kind, expected):
    text = data.decode('latin1')
    lines = text.splitlines(True)
    seen = []
    out = []
    for line in lines:
        match = re.fullmatch(r'( +)opValue.init\(OpRule.RULETYPE_(?:MIN|MAX), ([\w.]+)\)', line.rstrip())
        if match or (kind == 'limit' and line.strip() == 'return None'):
            indent, value = match.groups() if match else (line[:len(line)-len(line.lstrip())], 'None')
            seen.append(value)
            newline = '\r\n' if line.endswith('\r\n') else '\n'
            hook = [indent + 'from withdrawal_observations import observe_rule' + newline,
                    indent + 'observe_rule(network, currentRule, currentRuntimestep, "%s", %s)' % (kind, value) + newline]
            if out[-2:] == hook:
                del out[-2:]
        out.append(line)
    if seen != expected or any('observe_rule' in s for s in out):
        raise ValueError('Unexpected local rule structure for ' + kind)
    return ''.join(out).encode('latin1')


def install(root, shared_dss=False):
    edits = {}
    for name, args in (() if shared_dss else RULES.items()):
        edits[name] = remove_hooks((root/name).read_bytes(), *args)
    for name in (('withdrawal_accounting.py',) if shared_dss else ('withdrawal_accounting.py', 'withdrawal_allocations.py')):
        edits[name] = (SOURCE/name).read_bytes()
    config = 'alt_config/ALL_D.txt'
    data = (root/config).read_bytes()
    if not re.search(rb'(?im)^\s*withdrawalAccounting:\s*true\s*$', data):
        raise ValueError('Enable withdrawalAccounting in ALL_D first')
    if not re.search(rb'(?m)^\s*withdrawalShortfallMethod:', data):
        edits[config] = data.rstrip(b'\r\n') + b'\r\nwithdrawalShortfallMethod: "both"\r\n'
    if shared_dss:
        if not (root/'withdrawal_allocations.py').is_file():
            raise ValueError('Install withdrawal accounting first')
        for name, value in [(b'withdrawalShortfallMethod', b'"shared"'),
                            (b'withdrawalWriteSharedDSS', b'true')]:
            pattern = rb'(?m)^[ \t]*' + name + rb'[ \t]*:[^\r\n]*'
            line = name + b': ' + value
            data, count = re.subn(pattern, line, data)
            if count > 1:
                raise ValueError('Duplicate setting ' + name.decode())
            if not count:
                data = data.rstrip(b'\r\n') + b'\r\n' + line + b'\r\n'
        edits[config] = data
    backup = Path(tempfile.mkdtemp(prefix='withdrawal-backup-', dir=str(root.parent)))
    changed = []
    for name, content in edits.items():
        target = root/name
        if target.exists():
            if target.read_bytes() == content:
                continue
            (backup/name).parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(target, backup/name)
        changed.append(name)
    try:
        for name in changed:
            (root/name).write_bytes(edits[name])
            if (root/name).read_bytes() != edits[name]:
                raise IOError(name)
    except Exception:
        for name in changed:
            if (backup/name).exists():
                shutil.copy2(backup/name, root/name)
            elif (root/name).exists():
                (root/name).unlink()
        raise
    print('Updated', changed)
    print('Backup', backup)


if __name__ == '__main__':
    install(Path(sys.argv[1]).resolve() / 'scripts', '--shared-dss' in sys.argv[2:])
