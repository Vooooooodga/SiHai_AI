"""Replay the actual peacetime defence permit on the two caller scopes.

python3 -IB tools/check_force280.py [MOD] [--before OLD_MOD]
No orders, flags or engine state are written.
"""
import argparse
from itertools import product
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
from check_engine_scopes import DEFAULT, named, statements, subst
from prepare_dpe46 import need


def permit(mod):
    rules = {k: v for file in ('sihai_trend.txt', 'sihai_warning166.txt')
             for k, v, _ in statements(mod / 'common/scripted_triggers', file)}
    branch, other = rules['sh_trend69_remaining']
    need(branch[0] == 'if' and other[0] == 'else' and branch[1][0][0] == 'limit', 'Decision shape')

    def run(flags, peer_ai, peer, days):
        # B is the named neighbour. C models an unrelated third country.
        args = {'PEER': peer, 'DAYS': str(days)}
        source = 'B' if peer == 'from' else 'C'
        def check(row, who='A', prev='B' if peer == 'prev' else 'C'):
            k, v, loc = row
            key = subst(k, args)
            if key in ('prev', 'from'):
                target = prev if key == 'prev' else source
                return all(check(r, target, who) for r in v)
            if key in ('AND', 'OR', 'NOT', 'NOR'):
                hits = (check(r, who, prev) for r in v)
                return all(hits) if key == 'AND' else any(hits) == (key == 'OR')
            if key in ('sh166_chosen', 'sh224_dated_change'):
                if isinstance(v, list):
                    need(all(subst(value, args) == args[arg] for arg, value, _ in v), 'Bad binding')
                return all(check(r, who, prev) for r in rules[key])
            if key == 'is_ai':
                return (who != 'B' or peer_ai) == (v == 'yes')
            need(who == 'A', 'Only the observer owns evidence')
            def flag(name):
                return flags.get(subst(name, args).replace('@prev', '@'+prev).replace('@from', '@'+source), 0)
            if key == 'has_country_flag':
                return flag(v) > 0
            if key == 'timed_flag_days_left':
                need(v[1].operator == '>', 'Deadline must be strict')
                return flag(named(v, 'flag')) > int(subst(named(v, 'value'), args))
            if key in ('is_militarist', 'has_rival', 'has_overlord'):
                return {'is_militarist': v == 'yes', 'has_rival': subst(v, args) == peer,
                        'has_overlord': False}[key]
            raise ValueError((key, loc))
        active = all(map(check, branch[1][0][1]))
        return all(map(check, branch[1][1:] if active else other[1]))
    return run


def replay(mod, prior):
    current = permit(mod)
    before = permit(prior) if prior else None
    count = changed = 0
    for (peer, days), slot, ai in product((('prev', 0), ('from', 30)), 'ab', (False, True)):
        flags = dict.fromkeys(('sh224_station','sh_trend_ports','sh_trend_posture@B',
            'sh166_alert','sh166_alert@B','sh_defend@B','sh143_navy@B'), 100)
        stamp = 'sh192_selected_ai' if ai else 'sh192_selected_player'
        other = 'sh192_selected_player' if ai else 'sh192_selected_ai'
        pair = 'sh166_'+slot+'@B'
        flags.update({pair: 120, stamp: 120, 'sh166_b': 120 if slot == 'b' else 0})
        cases = [({}, ai, True, True), ({}, not ai, False, True), ({stamp: 0}, ai, False, True),
                 ({other: 120}, ai, False, True), ({pair: 0, pair[:-1]+'C': 120}, ai, False, True),
                 ({'sh166_b': 0 if slot == 'b' else 120}, ai, False, True)]
        for item in ('sh166_alert','sh166_alert@B','sh143_navy@B','sh_defend@B'):
            cases += [({item: days}, ai, False, item == 'sh166_alert' and days > 0),
                      ({item: days+1}, ai, True, True)]
        # Ordinary trend permits must never require an alert or controller stamp.
        for posture, signal in product(('ports', 'patrol'), ('gap', 'slip')):
            for ttl in (days, days+1):
                cases.append(({'sh224_station': 0, stamp: 0, pair: 0, 'sh166_alert': 0,
                               'sh_trend_ports': 0, 'sh_trend_'+posture: 55,
                               'sh_trend_fleet_'+signal+'@B': ttl}, ai, ttl > days, ttl > days))
        for delta, controller, expected, old in cases:
            data = flags | delta
            need(current(data, controller, peer, days) == expected, str((peer, slot, ai, delta)))
            if before:
                need(before(data, controller, peer, days) == old, 'Baseline mismatch '+str(delta))
                changed += old != expected
            count += 1
    print(count, 'permit cases passed.', changed if before else 'No baseline, no', 'differences checked.')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('mod', type=Path, nargs='?', default=DEFAULT)
    parser.add_argument('--before', type=Path)
    args = parser.parse_args()
    replay(args.mod, args.before)
