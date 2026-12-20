"""Compare traces at two game-date cutoffs. Use isolated, completed tests only."""
from collections import Counter
import json
from pathlib import Path
import re
import sys

from orders import analyze, check_source, EVENT, EFFECT, HOOK

HERE = Path(__file__).resolve().parent
SRC = HERE.parents[1] / 'mod/sihai'
if len(sys.argv) != 3:
    raise SystemExit('queues.py <finished-M2-pair> <finished-M3-pair>')


def date(text):
    return tuple(map(int,text.split('.')))


def collect(pair, version):
    root = Path(pair).resolve(strict=True) / 'mod'
    if root.is_symlink() or (root/'user').is_symlink():
        raise ValueError('symlink')
    home = root / 'user'
    scripts = check_source(home, SRC)
    raw = home / 'logs/game.log'
    assert raw.resolve(strict=True) == raw and raw.is_file()
    log = raw.read_text(encoding='utf-8', errors='replace').splitlines()
    saved = json.loads((HERE.parent / version / 'live.json').read_text())['arms']['mod']
    assert saved['exit'] == 0 and (root/'exit.txt').read_text().splitlines()[0]=='exit=0'
    assert len([line for line in log if 'SIHAI ' in line]) == len(saved['events'])
    queue = []
    for line in log:
        if not line.endswith('SIHAI ORDER ACCEPT'):
            continue
        stamp = re.search(r'\[(\d+\.\d+\.\d+)\] Log effect',line)[1]
        result = analyze(scripts,line)
        if result:
            # Test the rejection path with invalid call sites and a different event.
            for corrupted in [line.replace('sh_note_kind','unrecognized'),
                              line.replace(EFFECT+':10',EFFECT+':0'),
                              line.replace(EFFECT+':10',EFFECT+':7'),
                              line.replace(EVENT+' line: ', EVENT+' line: 55')]:
                assert analyze(scripts, corrupted) is None
        queue.append([stamp, result])
    assert [t for t,_ in queue] == [t for t,k in saved['events'] if k=='ORDER ACCEPT']
    if 'orders' in saved:
        assert saved['orders'] == queue
    def through(end):
        counts = Counter(x['item'] if x else 'unresolved' for t,x in queue if date(t)<=date(end))
        markers = Counter(k for t,k in saved['events'] if date(t)<=date(end))
        return dict(through=end, logged=sum(counts.values()), items=dict(sorted(counts.items())),
                    completed=markers['PROJECT DOMESTIC COMPLETED'], released=markers['ORDER RELEASED'],
                    withoutCredit=markers['ORDER NOT CREDITED'], stable=markers['PROJECT DOMESTIC STABLE'])
    return dict(toFive=through('2205.05.07'), firstTen=through('2209.12.30'), entries=queue)


print(json.dumps(dict(scope='Actual sampled AI construction queue notifications, not a census or a treatment effect. Dates inclusive. No linkage across records.',
                      sources=[HOOK, EVENT, EFFECT],
                      m2=collect(sys.argv[1],'accord'), m3=collect(sys.argv[2],'exchange')),indent=2))
