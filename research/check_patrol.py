"""Offline tests for the local Wenkwort patrol guard. Only read local game files."""
from argparse import ArgumentParser
from itertools import product
from pathlib import Path
import re
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'tools'))
from prepare_dpe46 import block, compact, need, read
from stage_collection79 import guard_wenkwort

EVENT = 'events/federations_events_3.txt'
STOCK = 'common/scripted_effects/federations_event_effects.txt'
LOCAL = 'common/scripted_effects/sihai_wenkwort_patrol.txt'


def check(game, mod):
    need(not (mod / STOCK).exists(), 'Do not replace other federation effects')
    effect = read(mod, LOCAL)
    name = 'sh_wenkwort_patrol'
    need(effect.count(name) == 2 and read(mod, EVENT).count('arrival_effect = '+name) == 1,
         'Check the entry and continued patrol')
    targets = re.findall(r'exists = event_target:(\w+)', block(effect, 'OR'))
    choices = compact(block(effect, 'random_list'))
    terms = re.findall(r'(\d+)=\{modifier=\{factor=0NOT=\{exists=event_target:(\w+)\}\}'
                       r'event_target:(\w+)=\{save_event_target_as=wenkwort_patrol_destination\}\}',
                       choices)
    need(len(set(targets)) == len(targets) == len(terms) == 6 and all(a == b for _, a, b in terms),
         'Missing or mismatched destination checks')
    need(effect.count('auto_move_to_planet') == 1 and
         'limit={exists=event_target:wenkwort_patrol_destination}auto_move_to_planet={' in compact(effect),
         'No check just before movement')
    for bits in product([False, True], repeat=len(targets)):
        active = {t for b, t in zip(bits, targets) if b}
        valid = {b:int(weight) for weight, a, b in terms if a in active}
        expected = {t:v for t, v in zip(targets, [2, 2, 2, 1, 1, 1]) if t in active}
        need(valid == expected, 'Availability changed the surviving weights')
    for path in (EVENT, STOCK, 'common/scripted_effects/other_provider.txt'):
        entries = {'mod/example/'+path:b'wenkwort_continue_patrol = {}'}
        guard_wenkwort(game, entries)
        need(not any(k.endswith(LOCAL) or name.encode() in v for k,v in entries.items()),
             'Patrol guard overrode another provider')


if __name__ == '__main__':
    parser = ArgumentParser(description=__doc__)
    parser.add_argument('game', type=Path)
    parser.add_argument('collection', type=Path)
    args = parser.parse_args()
    check(args.game, args.collection)
    print('6 patrol targets, 64 availability combinations, 3 alternative provider checks. Model only.')
