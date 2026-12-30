"""Replay effective pre-FTL penalties without changing a game or a profile.

python3 -IB tools/check_progress282.py GAME MOD --before OLD_MOD --docs DOCS
python3 -IB tools/check_progress282.py GAME OLD_MOD --preview --docs DOCS
"""
from argparse import ArgumentParser
from decimal import Decimal
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
from check_engine_scopes import metadata, statements
from prepare_dpe46 import block, masked, need, read
from prepare_progress282 import COLLAPSE, FLIGHT, event, guard, updates


def check_scopes(docs):
    triggers, _ = metadata(docs/'triggers.log')
    effects, _ = metadata(docs/'effects.log')
    for name in ('situation_progress', 'is_situation_type'):
        need('situation' in triggers[name], 'Review trigger '+name)
    for name in ('add_situation_progress', 'set_situation_progress'):
        need('situation' in effects[name], 'Review effect '+name)
    for name in ('if', 'else_if'):
        need('all' in effects[name], 'Review control '+name)


def actions(base, rel, text, key):
    scope = block(event(text, key), 'random_situation')
    (selection,) = statements(base, rel, extract=lambda _: masked(scope))
    (limit, *effects) = selection[1]
    need(limit[0] == 'limit' and len(limit[1]) == 1 and
         limit[1][0][:2] == ('is_situation_type', 'pre_ftl_tech_progress_situation'), key)
    if rel == COLLAPSE:
        need(effects.pop()[:2] == ('remove_situation_flag', 'has_ongoing_observation_event_chain'),
             'Delayed event lost its cleanup')
    return effects


def apply(rows, progress):
    """Evaluate the actual comparisons, branch order and effect amounts."""
    for row in rows:
        name, body, _ = row
        if name in ('if', 'else_if'):
            condition, effect = body
            (test,) = condition[1]
            need(condition[0] == 'limit' and test[0] == 'situation_progress' and test.operator == '>',
                 'Unexpected progress condition')
            if progress > Decimal(test[1]):
                return apply([effect], progress)
        elif name == 'set_situation_progress':
            return Decimal(body)
        elif name == 'add_situation_progress':
            return progress + Decimal(body)
        else:
            raise ValueError('Unexpected effect '+name)
    return progress


def check(game, base, before=None, preview=False):
    situation = 'common/situations/03_AI_empire_situations.txt'
    def recovery(root):
        return block(block(read(root, situation), 'pre_ftl_tech_progress_situation'), 'on_fail')
    need(recovery(base) == recovery(game), 'Changed pre-FTL failure logging or restart')
    if preview:
        need(before is None, 'Preview uses the input mod as the baseline')
        before = base
    data = updates(game, base) if preview else {}
    if before and not preview:
        need(read(before, situation) == read(base, situation), 'Changed EED monthly progress')
        need(updates(game, before) == {p: (base/p).read_bytes() for p in (FLIGHT, COLLAPSE)},
             'Unexpected changes outside the three setback lines')
    for rel, key, loss in ((FLIGHT, 'fircon.2625', 960), (FLIGHT, 'fircon.2630', 384),
                           (COLLAPSE, 'primitivesexpanded.224', 480)):
        src = data[rel].decode('utf-8-sig') if preview else read(base, rel)
        rows = actions(base, rel, src, key)
        need([k for k, _, _ in rows] == ['if', 'else_if'] and guard(loss) in event(src, key),
             'Missing local setback guard '+key)
        if before:
            prior = actions(before, rel, read(before, rel), key)
            need(apply(prior, loss) == 0 and apply(prior, loss-1) == -1, 'Unconfirmed baseline '+key)
        for p in map(Decimal, (0, '0.1', 1, '1.1', loss-1, loss, f'{loss}.1', loss+1, 1919)):
            result = apply(rows, p)
            expected = p-loss if p > loss else min(p, 1)
            need(result == expected and result <= p and (p == 0 or result > 0),
                 f'{key}: {p} -> {result}, expected {expected}')
        print(key, 'loss', loss, 'nine cases passed, including 0.1 left after full loss')
    print('progress282: offline only. Triggering event in the live game is unknown.')


if __name__ == '__main__':
    parser = ArgumentParser(description=__doc__)
    parser.add_argument('game', type=Path)
    parser.add_argument('mod', type=Path)
    parser.add_argument('--docs', type=Path)
    parser.add_argument('--before', type=Path)
    parser.add_argument('--preview', action='store_true')
    args = parser.parse_args()
    if args.docs:
        check_scopes(args.docs)
    check(args.game, args.mod, args.before, args.preview)
