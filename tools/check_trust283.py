"""Check and replay the effective shroud.4241 self-trust guards offline.

python3 -IB tools/check_trust283.py GAME MOD
"""
from argparse import ArgumentParser
from pathlib import Path
import re
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
from check_engine_scopes import named, statements
from prepare_dpe46 import compact, need, read
from prepare_eed80 import event_spans

FILE = 'events/shroud_events.txt'
VALUES = 'common/scripted_variables/09_scripted_variables_shroud.txt'
WARDEN = 'event_target:mindwarden_enclave_country'
WALKER = 'event_target:shroudwalker_enclave_country'
RAID = 'event_target:preliminary_target'


def event(text, key='shroud.4241'):
    hits = [text[i:j] for name, kind, i, j in event_spans(text)
            if name == key and kind == 'country_event']
    need(len(hits) == 1, 'Review source of '+key)
    return hits[0]


def tokens(text):
    # Ignore layout and script case without collapsing identifiers or losing quoted data.
    return re.findall(r'"(?:[^"\\]|\\.)*"|#[^\n]*|[{}=<>!]|[^{}\s=<>!#"]+', text.casefold())


def verify(game, mod):
    stock = read(game, FILE)
    caller = compact(event(stock, 'shroud.4240'))
    for i in range(1, 5):
        need('event_target:raid_target_'+str(i)+'={save_event_target_as=preliminary_target}'
             'country_event={id=shroud.4241}' in caller, 'Review employer scope')
    original = event(stock)
    changed, count = re.subn(r'\badd_trust\s*=\s*\{[^{}]*\}',
                             r'if = { limit = { NOT = { is_same_value = root } } \g<0> }', original)
    need(count == 2 and tokens(stock.replace(original, changed, 1)) == tokens(read(mod, FILE)),
         'Expected only the two trust guards inside shroud.4241')
    actual = mod if (mod/VALUES).is_file() else game
    amounts = {k: int(v) for k, v, _ in statements(actual, VALUES)
               if k in ('@positive_opinion', '@negative_opinion')}
    need(amounts == {'@positive_opinion': 30, '@negative_opinion': -30}, 'Review enclave opinion values')
    return amounts


def effects(root):
    (rule,) = statements(root, FILE, extract=lambda s: event(s.lower()))
    return named(rule[1], 'immediate')


def replay(actions, amounts, warden, walker):
    targets = {WARDEN: warden, WALKER: walker, RAID: 'raided'}
    result = []

    def execute(rows, scope):
        for k, v, _ in rows:
            if k in targets:
                need(targets[k] is not None, 'Missing optional enclave accessed')
                execute(v, targets[k])
            elif k == 'if':
                (test,) = named(v, 'limit')
                op, arg, _ = test
                if op == 'exists':
                    passed = targets[arg] is not None
                else:
                    need(op == 'not' and named(arg, 'is_same_value') == 'root', 'Unknown scope guard')
                    passed = scope != 'root'
                if passed:
                    execute(v[1:], scope)
            elif k == 'add_trust':
                need(named(v, 'who') == 'root', 'Different trust recipient')
                result.append((scope, k, amounts[named(v, 'amount')]))
            else:
                result.append((scope, k, tuple((name, val) for name, val, _ in v)))
    execute(actions, 'root')
    return result


def check(game, mod):
    amounts = verify(game, mod)
    before, after = effects(game), effects(mod)
    for warden in ('root', 'warden'):
        for walker in (None, 'root', 'walker'):
            calls = [(warden, 'add_trust', 30), (warden, 'give_mindwarden_dividends_modifiers',
                                                (('flag', 'raid_target_asked'),))]
            if walker:
                calls.append((walker, 'add_trust', -30))
            calls += [
                ('root', 'set_timed_country_flag', (('flag', 'mindwarden_raid_cooldown'), ('days', '3600'))),
                ('root', 'set_saved_date', (('key', 'mindwarden_raid_timer'),
                                           ('days_from_present', '3600'), ('expires', '3600'))),
                ('raided', 'country_event', (('id', 'shroud.4242'),)),
                ('root', 'country_event', (('id', 'shroud.4245'),)),
            ]
            need(replay(before, amounts, warden, walker) == calls, 'Stock raid sequence changed')
            expected = [c for c in calls if c[:2] != ('root', 'add_trust')]
            need(replay(after, amounts, warden, walker) == expected,
                 'Incorrect raid effects '+str((warden, walker)))
    print('trust283: six offline cases, external +30/-30, no self trust. Dividends, timers and events intact.')


if __name__ == '__main__':
    parser = ArgumentParser(description=__doc__)
    parser.add_argument('game', type=Path)
    parser.add_argument('mod', type=Path)
    args = parser.parse_args()
    check(args.game, args.mod)
