"""Build a new research ZIP from the literal, portable mod tree. No deployment."""
from pathlib import Path
import json
import subprocess
import sys
import zipfile

ROOT = Path(__file__).resolve().parents[2]
HERE = Path(__file__).resolve().parent


def node(file):
    return subprocess.check_output(['node', str(ROOT / file)], cwd=ROOT)


def build(dst):
    if (ROOT / 'mod/sihai/events/sihai_frontier.txt').exists():
        raise ValueError('Historical package only. Use tools/package.py for main.')
    if dst.suffix != '.zip' or dst.exists() or dst.is_symlink():
        raise ValueError('Provide an unused .zip filename')
    audit = node('lab/portable.cjs')
    contents = json.loads(audit)
    node('lab/review.cjs')
    node('research/requirements-check.cjs')
    old = HERE.parent / 'accord'
    trace = node('lab/accord-check.cjs')
    if trace != (HERE / 'accord.json').read_bytes():
        raise ValueError('Stale bilateral protocol')
    results = node('lab/exchange-check.cjs')
    if results != (HERE / 'results.json').read_bytes():
        raise ValueError('Stored results differ')
    terrain = node('lab/landscape-check.cjs')
    plan = node('experiments/accord/galaxies.cjs')
    if terrain != (old / 'terrain.json').read_bytes() or plan != (old / 'plan.csv').read_bytes():
        raise ValueError('Stale map or scenario data')
    node('experiments/exchange/view-check.cjs')
    payload = {
        '请先阅读.md': (HERE / 'INSTALL.zh.md').read_bytes(),
        '需求与缺口.html': node('research/requirements.cjs'),
        '实机记录与环境对照.html': node('experiments/exchange/view.cjs'),
        'evidence/accord.json': trace,
        'evidence/exchange.json': results,
        'evidence/terrain.json': terrain,
        'evidence/plan.csv': plan,
        'evidence/live.json': (HERE / 'live.json').read_bytes(),
        'evidence/native.json': (HERE / 'native.json').read_bytes(),
        'evidence/age.json': (HERE.parent / 'age' / 'results.json').read_bytes(),
        'evidence/queues.json': (HERE / 'queues.json').read_bytes(),
        'evidence/observations.json': (HERE / 'observations.json').read_bytes(),
        'evidence/portable.json': audit,
    }
    for name, size in contents['files']:
        data = (ROOT / 'mod' / name).read_bytes()
        if len(data) != size:
            raise ValueError(name)
        payload['mod/' + name] = data
    with zipfile.ZipFile(dst, 'x') as z:
        for name, data in sorted(payload.items()):
            item = zipfile.ZipInfo(name)
            item.create_system = 0
            item.compress_type = zipfile.ZIP_DEFLATED
            z.writestr(item, data)
    with zipfile.ZipFile(dst) as z:
        if z.namelist() != sorted(payload) or any(z.read(k) != v for k, v in payload.items()):
            raise ValueError('Failed round trip')
    return {'files': len(payload), 'mod': contents['count'], 'bytes': dst.stat().st_size}


if __name__ == '__main__':
    if len(sys.argv) != 2:
        raise SystemExit('Supply a new output zip path')
    print(json.dumps(build(Path(sys.argv[1]))))
