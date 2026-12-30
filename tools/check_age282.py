"""Replay ordinary pre-FTL government decisions, including a one-test-at-a-time control.

python3 -IB tools/check_age282.py GAME PLAYER_MOD --before PREVIOUS_MOD
"""
from argparse import ArgumentParser
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
from check_engine_scopes import statements
from prepare_dpe46 import block, compact, need, read
from prepare_eed80 import event_spans

EFFECTS = 'common/scripted_effects/pre_ftl_scripted_effects.txt'
EVENTS = 'events/first_contact_dlc_situation_events.txt'
AGES = ('bronze_age', 'iron_age', 'late_medieval_age', 'renaissance_age', 'steam_age', 'industrial_age')
ELIGIBLE = {('is_country_type', 'primitive'), ('is_ai', 'yes'), ('is_gestalt', 'no'),
            ('is_hive_empire', 'no'), ('is_machine_empire', 'no'),
            ('has_government', 'gov_feudal_realms'), ('has_valid_civic', 'civic_landed_nobility'),
            ('has_valid_civic', 'civic_flat_world_theory')}


def transitions(root):
    text = read(root, EVENTS)
    wanted = {'preftl.0', *(f'preftl.{i}99' for i in range(2, 7))}
    found = [(key, text[i:j]) for key, kind, i, j in event_spans(text)
             if key in wanted and kind == 'country_event']
    need(len(found) == len(wanted) and set(dict(found)) == wanted, 'Review pre-FTL event owners')
    return dict(found)


def ordinary(text):
    branch = block(block(text, 'set_pre_ftl_age_effect'), r'^\t\tif')
    need(compact(branch).startswith('if={limit={is_gestalt=no}switch={trigger=has_country_flag'),
         'Unexpected ordinary pre-FTL switch')
    return branch


def exercise(mod, stage):
    (row,) = statements(mod, EFFECTS, extract=lambda text: block(ordinary(text), stage))
    first, second = row[1][:2]
    need((first[0], second[0]) == ('if', 'else'), 'Missing conditional '+stage)
    (limit, log) = first[1]
    (redraw,) = second[1]
    need(limit[0] == 'limit' and log[0] == 'log' and redraw[0] == 'change_government',
         'Unexpected actions '+stage)
    terms = limit[1]
    need(len(terms) == len(ELIGIBLE) and all(t.operator == '=' and t[:2] in ELIGIBLE for t in terms),
         'Changed government predicates '+stage)
    # Keep both civic checks. Mapping a key to a single value would discard one.
    def decide(facts):
        return log[0] if all(t[:2] in facts for t in terms) else redraw[0]
    need(decide(ELIGIBLE) == 'log', 'Valid government rerolled '+stage)
    for term in sorted(ELIGIBLE):
        need(decide(ELIGIBLE - {term}) == 'change_government', f'{stage}: retained without {term}')


def check(game, mod, before):
    stock = transitions(game)
    need(transitions(mod) == stock == transitions(before), 'Changed age dispatcher or follow-up event')
    switch = block(stock['preftl.0'], 'switch')
    for i, (start, end) in enumerate(zip(AGES, AGES[1:]), 2):
        key = f'preftl.{i}99'
        order = ('set_pre_ftl_age_effect={PRE_FTL_AGE='+end+'}'
                 'increase_pre_ftl_pops_by_age_effect={PRE_FTL_AGE='+end+'}')
        need('country_event={id='+key+'}' in compact(block(switch, start))
             and 'has_country_flag='+start in compact(block(stock[key], 'trigger'))
             and order in compact(block(stock[key], 'immediate')), 'Broken age transition '+key)

    native = ordinary(read(game, EFFECTS))
    baseline = read(before, EFFECTS)
    changed = read(mod, EFFECTS)
    current = ordinary(changed)
    draw = block(block(native, 'iron_age'), 'change_government')
    need(compact(draw) == 'change_government={authority=randomcivics={civic=civic_landed_nobility'
         'civic=civic_flat_world_theory}}', 'Unexpected first feudal assignment')
    for stage in AGES[2:5]:
        prev = block(ordinary(baseline), stage)
        branch = block(current, stage)
        retain = block(branch, 'if')
        redraw = block(branch, 'else')
        need(prev == block(native, stage) and block(prev, 'change_government') == draw
             and compact(redraw) == 'else={'+compact(draw)+'}', 'Changed original draw '+stage)
        # Two literal backslashes protect the opening bracket during scripted-effect expansion.
        marker = rf'log = "SIHAI282 AGE {stage} retained country=\\[This.GetName]"'
        need(marker in (line.strip() for line in retain.splitlines()),
             'Missing or unescaped scripted-effect marker '+stage)
        exercise(mod, stage)
        need(branch.replace(retain+'\n'+redraw, draw, 1) == prev, 'Other changes within '+stage)
        changed = changed.replace(branch, prev, 1)
        print(stage, 'retained once, eight failed prerequisites still use original draw')
    need(changed == baseline, 'Hive, other ages or unrelated effects changed')
    print('age282: five transitions, population order and untouched branches checked offline.')


if __name__ == '__main__':
    parser = ArgumentParser(description=__doc__)
    parser.add_argument('game', type=Path)
    parser.add_argument('mod', type=Path)
    parser.add_argument('--before', type=Path, required=True)
    args = parser.parse_args()
    check(args.game, args.mod, args.before)
