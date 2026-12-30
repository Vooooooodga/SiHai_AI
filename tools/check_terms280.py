"""Replay the paid treaty question on actual generated scripts, without a game process.

python3 -IB tools/check_terms280.py PLAYER [--before PREVIOUS_PLAYER]
Both paths point to the generated mod directory, not the launcher descriptor.
"""
from argparse import ArgumentParser
from itertools import product
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
from check_engine_scopes import statements, named
from prepare_dpe46 import need


def check(mod, previous=False):
    triggers = dict((k, v) for k, v, _ in statements(mod/'common/scripted_triggers', 'sihai_covert78.txt'))
    events = {named(v, 'id'): v for k, v, _ in statements(mod/'events', 'sihai_operation92.txt')
              if k.endswith('_event')}
    creation = named(named(events['sihaioperation92.1'], 'immediate'), 'if')
    receipt = 'sh211_owner@root.owner'
    arm, = [v for k, v, _ in creation if k == 'if' and named(v, 'set_espionage_operation_flag') == receipt]
    review = events['sihaioperation92.5']
    need('sh280_paid_terms' in triggers if not previous else 'sh280_paid_terms' not in triggers,
         'Expected current and pre-fix player trees respectively')

    def eligible(context, known, block='', op='operation_gather_information'):
        def matches(row):
            key, value, _ = row
            if key == 'NOR':
                return not any(map(matches, value))
            if key in ('owner', 'spynetwork'):
                return all(map(matches, value))
            if key == 'has_espionage_type':
                return op == value
            if key == 'sh114_context':
                return context
            if key == 'sh280_paid_terms':
                need(named(value, 'PEER') == 'root.spynetwork.target', 'Wrong network target')
                return all(map(matches, triggers[key]))
            if key in ('has_espionage_operation_flag', 'has_country_flag'):
                return value.replace('$PEER$', 'root.spynetwork.target') == block
            if key == 'sh_028_active':
                return block != 'inactive'
            if key in ('sh_observer28_pair', 'sh_trend_fresh'):
                peer = 'root.spynetwork.target' if previous else '$PEER$'
                need(named(value, 'PEER') == peer, 'Wrong country')
                if key == 'sh_observer28_pair':
                    return block != 'contact'
                need(named(value, 'INTEL') == 'diplomatic_pacts', 'Wrong intelligence axis')
                return known
            raise ValueError('Unmodelled opening condition '+key)
        return all(map(matches, named(arm, 'limit')))

    for context, known in product((True, False), repeat=2):
        need(eligible(context, known) == (not known and (context or not previous)),
             'Paid review dropped a real gap or reopened known treaties')
    if previous:
        return
    for flag in ('inactive', 'contact', 'sh78_window', 'sh79_partner', 'sh92_checked',
                 'sh86_matched', 'sh79_observed', 'sh188_reserved@', 'sh130_review@',
                 'sh130_review_fleet@', 'sh_cancel@', 'sh130_pause_treaties@'):
        key = flag+'root.spynetwork.target' if flag.endswith('@') else flag
        need(not eligible(False, False, key), 'Missing protection '+key)
        if flag.endswith('@'):
            need(eligible(False, False, flag+'other'), 'Foreign block '+flag)
    need(not eligible(True, False, op='operation_sabotage_starbase'), 'Other operation credited')
    # Read the resulting action tree. A stale result cannot forgive a miss.
    def branch_actions(rows):
        for key, value, _ in rows:
            if key in ('if', 'else_if', 'else'):
                yield from branch_actions(value)
            elif key not in ('limit', 'log'):
                yield key, named(value, 'flag') if isinstance(value, list) else value
    trigger = named(review, 'trigger')
    need({v for k, v, _ in trigger if k == 'has_country_flag'} ==
         {'sh130_review@from', 'sh188_contact@from'}, 'Receipt must be live at readback')
    body = named(review, 'immediate')
    rejected, fresh, missing = [v for k, v, _ in body if k in ('if', 'else_if', 'else')]
    need(named(named(named(named(rejected, 'limit'), 'NOT'), 'sh130_same'), 'HUMAN') ==
         'sh130_review_human', 'Controller check missing')
    axis = named(named(fresh, 'limit'), 'sh_trend_fresh')
    need(named(axis, 'PEER') == 'from' and named(axis, 'INTEL') == 'diplomatic_pacts',
         'Stale or foreign evidence')
    armed = any(k=='sh292_resolved' for k,_,_ in statements(mod/'common/scripted_effects','sihai_covert78.txt'))
    resolved = [('remove_country_flag', 'sh130_miss_treaties@from')]
    if armed:
        need(named(named(fresh,'sh292_resolved'),'TOPIC')=='sh222_terms','Retired the wrong question')
        resolved.append(('sh292_resolved',''))
    need(not list(branch_actions(rejected)) and list(branch_actions(fresh)) == resolved and list(branch_actions(missing)) ==
         [('set_timed_country_flag', 'sh130_pause_treaties@from')], 'Wrong review outcome')
    tag, = [v for k,v,_ in arm if k == 'if' and named(v,'set_espionage_operation_flag') == 'sh280_passive']
    need(named(named(named(tag, 'limit'), 'spynetwork'), 'sh114_context') == 'no',
         'The passive path must follow the original context')
    timer = named(named(missing, 'if'), 'limit')
    need({v for k,v,_ in named(timer, 'NOR') if k == 'has_country_flag'} ==
         {'sh280_passive@from', 'sh130_pause_treaties@from'},
         'A passive observation must not pause a future local inquiry')
    need(named(named(named(fresh, 'if'), 'limit'), 'has_country_flag') == 'sh130_miss_treaties@from',
         'Never claim a debt cleared unless it existed')
    need(named(named(named(missing, 'if'), 'limit'), 'is_at_war') == 'no',
         'No new cooldown from a wartime failure')
    # Verify the actual consumer. This debt would otherwise turn the next
    # unresolved treaty question into a 900-day pause instead of a first miss.
    gap, = [v for k,v,_ in statements(mod/'common/scripted_effects', 'sihai_covert78.txt')
            if k == 'sh130_check_gap']
    unanswered = named(gap, 'if')
    again = named(unanswered, 'else_if')
    old = named(named(again, 'limit'), 'has_country_flag')
    need(old.replace('$QUESTION$', 'treaties') == named(fresh, 'remove_country_flag') and
         named(named(again, 'set_timed_country_flag'), 'days') == '900' and
         named(named(named(unanswered, 'else'), 'set_timed_country_flag'), 'flag') == old,
         'Receipt is disconnected from original and repeated failures')
    print('Paid treaty review OK. Non-neighbour and wartime starts eligible, known intelligence skipped, '
          'only live reports clear the same peer’s treaty miss.')


if __name__ == '__main__':
    parser = ArgumentParser(description=__doc__)
    parser.add_argument('player', type=Path)
    parser.add_argument('--before', type=Path)
    args = parser.parse_args()
    if args.before:
        check(args.before, True)
    check(args.player)
