"""Replay same-direction, same-day gather reports on staged copies only.

python3 -IB tools/check_repeats283.py PLAYER OBSERVER [--before OLD_OBSERVER]
"""
from argparse import ArgumentParser
from pathlib import Path
from tempfile import TemporaryDirectory
import re
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
from prepare_dpe46 import need
from check_collection_log79 import EFFECT
from evidence_repeats283 import report, _REASONS
from observe_repeats283 import instrument

REL = 'events/sihai_covert78.txt'
PAIR = 'A / B'
_MARKERS = _REASONS | {'ai', 'player', 'unset'}


def operation(day, kind, names=PAIR):
    return [(day, item + ' ' + names) for item in (
        f'SIHAI122 OP {kind}_probe',
        f'SIHAI122 VIEW {kind}_relative_fleet_fresh',
        f'SIHAI122 VIEW {kind}_diplomatic_pacts_fresh')]


def marker(day, token, names=PAIR):
    msg = f'SIHAI283 REPEAT {token} {names}'
    line = f'[2200.1.5] Log effect, file: {REL} line: 112. {msg}'
    matched = EFFECT.search(line)
    need(matched and matched[4] == msg, 'Missing receipt ' + token)
    need(not EFFECT.search(line.replace(REL, 'events/other.txt'))
         and not EFFECT.search(line.replace('Log effect', 'Log trigger')), 'False receipt ' + token)
    return day, msg


def check_views():
    # A changing contact set can make an aggregate look like a stable information gap.
    from evidence_coverage import report as coverage
    day = 2210 * 360
    records = [(day - 1, marker) for marker in ('SIHAI COLLECTION 1.1.0 RC43', 'SIHAI START test', 'SIHAI147 OBS ready')]
    records.extend([
        (day - 1, 'SIHAI123 relative_fleet missing A / B'),
        (day - 1, 'SIHAI123 relative_fleet fresh B / A'),
        (day - 1, 'SIHAI123 relative_fleet fresh B / A'),
        (day - 1, 'SIHAI123 relative_fleet missing A / C'),
        (day, 'SIHAI123 relative_fleet fresh C / A'),
        (day, 'SIHAI123 relative_fleet fresh A / B'),
        (day, 'SIHAI123 relative_fleet fresh B / A'),
        (day, 'SIHAI123 diplomatic_pacts stale A / B'),
        (day, 'SIHAI123 diplomatic_pacts missing B / A'),
        (day, 'SIHAI123 diplomatic_pacts fresh A / C'),
        (day, 'SIHAI123 diplomatic_pacts stale A / C'),
        (day, 'SIHAI123 diplomatic_pacts fresh C / A'),
    ])
    result = coverage(records)
    expected = {
        '2200 年代相对军力': '状态不同 1，双方有效 0',
        '2210 年代相对军力': '状态不同 0，双方有效 1',
        '2210 年代外交协定': '状态不同 1，双方有效 0',
    }
    for label, facts in expected.items():
        need(sum(s.startswith(label) and '1 对次。' + facts in s for s in result) == 1,
             'Duplicate reading, mixed topics, conflicting status or wrong date at ' + label)
    need(any('双向相对军力情报 2 对次。状态不同 1 对次' in s for s in result),
         'Fleet summary mixed with treaties')
    print('Same-day views checked across decade, subject and direction changes.')


def replay():
    old = operation(5, 'finished')
    new = operation(11, 'created')
    late = operation(12, 'created')
    read = (5, 'SIHAI268 READ repeat ' + PAIR)
    other = (5, 'SIHAI268 READ special_repeat B / A')
    matched = '0 至 6 天内再启动 1 次'
    empty = '0 至 6 天内再启动 0 次'
    def run(rows):
        return '\n'.join(report(rows))

    for gate in _MARKERS:
        marker(5, gate)
    valid = run(old + [marker(5, 'ai'), read, read, other] + new + late)
    need(matched in valid and 'repeat 1 次' in valid and 'special_repeat 0 次' in valid
         and 'ai 1' in valid, 'Read duplication or wrong direction')
    duplicate = run(old + [marker(5, 'ai')] * 2 + new)
    need('结案标记 未知 1' in duplicate and 'ai 1' not in duplicate, 'Duplicate retention accepted')
    for codes in ((), ('ai', 'player'), ('unset', 'war', 'war'), ('unset', 'unknown'), ('ai', 'rival')):
        unverified = run(old + [marker(5, k) for k in codes] + new)
        need('结案标记 未知 1' in unverified, 'Nonunique receipt accepted')
    multi = run(old + [marker(5, k) for k in ['unset','claim','rival']] + new)
    need('claim 1' in multi and 'rival 1' in multi and 'unset 1' in multi, 'Multiple guards lost')
    need('同日 1 次' in run(old + operation(5, 'created')), 'Same day order')
    need('读取未知 1 次' in run([read] + old + new), 'Read before close counted')
    need('读取未知 1 次' in run(old + operation(5, 'created') + [read]), 'Later read counted')
    for rows in [
        old + late,
        old + operation(11, 'created', 'B / A'),
        operation(5, 'created') + old,
        old[:-1] + new,
        old + [old[-1]] + new,
        old + [(5, 'SIHAI122 OP finished_sabotage ' + PAIR)] + new,
        old + operation(8, 'created')[:1] + new,
        old + operation(8, 'finished')[:1] + new,
        old + [(11, new[1][1].replace('fresh', 'missing'))] + new,
    ]:
        need(empty in run(rows), 'Ambiguous, stale or missing report joined')
    need('倒退' in run(new + old), 'Date rollback ignored')
    print('Directed restarts, witness source, window endpoints and negative controls passed.')


def validate(player, observer, before):
    p = (player / REL).read_bytes()
    o = (observer / REL).read_bytes()
    need(b'SIHAI283 REPEAT' not in p and b'SIHAI283 REPEAT' in o, 'Wrong deployment')
    marks = re.findall(rb'log = "SIHAI283 REPEAT (\w+) ', o)
    need(set(k.decode() for k in marks) == _MARKERS, 'Observer/report marker drift')
    if before:
        with TemporaryDirectory() as folder:
            root = Path(folder)
            file = root / REL
            file.parent.mkdir()
            file.write_bytes((before / REL).read_bytes())
            for rel in ('events/sihai_observe131.txt', 'common/scripted_triggers/sihai_partner79.txt',
                        'common/scripted_triggers/sihai_covert78.txt'):
                (root / rel).parent.mkdir(parents=True, exist_ok=True)
                (root / rel).write_bytes((before / rel).read_bytes())
            instrument(root)
            need(file.read_bytes() == o, 'Unexpected event change')
            try:
                instrument(root)
            except (AssertionError, ValueError, RuntimeError):
                pass
            else:
                raise ValueError('Accepted repeated instrumentation')
            need(file.read_bytes() == o, 'Duplicate attempt modified file')
    print(len(marks), 'observer sites. No repeat receipts in the player event.')


if __name__ == '__main__':
    parser = ArgumentParser(description=__doc__)
    parser.add_argument('player', type=Path)
    parser.add_argument('observer', type=Path)
    parser.add_argument('--before', type=Path)
    args = parser.parse_args()
    check_views()
    replay()
    validate(args.player, args.observer, args.before)
