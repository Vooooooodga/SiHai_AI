"""Compare the actual defensive request scope and voluntary withdrawal rule.

python3 -IB tools/check_commitment285.py [MOD] [--before OLD_MOD]
H requested aid, R replied against E. L is a different principal, X another enemy.
Controlled cases assume the response was already accepted, never that help arrived.
"""
import argparse
from itertools import product
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
from check_alliance281 import withdrawal
from check_engine_scopes import DEFAULT, named, statements
from prepare_dpe46 import need


def channel(mod):
    # Evaluate only the shared-war part of an otherwise admissible letter.
    body = named(statements(mod/'common/scripted_triggers', 'sihai_aid.txt'), 'sh_aid28_channel')
    criteria = named(body, 'any_war')
    need(criteria and named(body, 'sh_aid28_single_front'), 'Missing war checks')
    people = {'from':'H', 'root':'R', 'fromfromfrom':'E'}

    def accepts(defenders, attackers, cases):
        sides = {'defenders':defenders, 'attackers':attackers}
        for key, arg, loc in criteria:
            if key == 'has_war_flag':
                need(arg == 'sh_sol_case@from', 'Wrong war marker')
                if 'H' not in cases:
                    return False
            else:
                need(key == 'is_war_participant', 'Unexpected war test '+str(loc))
                if people[named(arg, 'who')] not in sides[named(arg, 'side')]:
                    return False
        return True
    return accepts


def compare(mod, prior):
    eligible, current = channel(mod), withdrawal(mod)
    old = withdrawal(prior) if prior else None
    total = changed = 0

    def test(fronts, veto, *, formerly=None, **options):
        nonlocal total, changed
        # A true game-rule result allows departure. No actual order follows.
        actual = current(fronts=fronts, **options)
        need(actual == (not veto), 'Wrong withdrawal rule '+str((fronts, options)))
        if old:
            before = old(fronts=fronts, **options)
            need(before == (not (veto if formerly is None else formerly)),
                 'Baseline drift '+str((fronts, options)))
            changed += actual != before
        total += 1

    for defenders, attackers, cases in product(
            ('HR', 'HLR', 'LHR', 'LRH', 'LR', 'RLH'), ('E', 'XE', 'EX', 'X'), ('', 'H', 'L', 'HL')):
        fronts = {'W': (defenders, attackers, cases)}
        valid = eligible(*fronts['W'])
        need(valid == ('H' in defenders and 'E' in attackers and 'H' in cases),
             'A common defence needs a participating petitioner, invader and matching war')
        for pact, watch, ticket in product(('pact', 'federation', 'none'), ('H', 'L'),
                                            ('live', 'closed', 'try', 'invited')):
            # Preserve the principal's own peace choice. L also has a
            # treaty with R but must not borrow H's invitation or response.
            veto = (valid and defenders[0] != 'R' and pact != 'none'
                    and watch == 'H' and ticket == 'live')
            test(fronts, veto, formerly=veto and defenders[0]=='H',
                 pact=pact, watch=watch, ticket=ticket)

    for order in ('LHR', 'LRH'):
        live = (order, 'E', 'H')
        for guard in (dict(emergency=True), dict(cap=.64), dict(income=0), dict(exhaustion=.35),
                      dict(pledged=False), dict(live=False), dict(enabled=False), dict(total=True),
                      dict(contact=False), dict(opposed=False)):
            test({'W':live}, False, **guard)
        test({'W':live}, True, military=True)  # unchanged stock veto
        # H has a second war outside R's view. Its prior marker must
        # neither create a veto on the new war nor erase a valid one.
        test({'W':(order,'E',''), 'Z':('H','X','H')}, False)
        test({'W':live, 'Z':('H','X','')}, True, formerly=False)
        # If R also fights a second war the rule cannot identify which
        # one it might leave. Never transfer evidence across the fronts.
        test({'W':live, 'Z':('LR','X','')}, False)
        test({'W':(order,'X','H'), 'Z':('LR','E','')}, False)
        test({'W':('LR','E',''), 'Z':(order,'X','H')}, False)
    print(total, 'defensive commitment checks passed.')
    if old:
        print(changed, 'co-defender outcomes changed.')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('mod', nargs='?', type=Path, default=DEFAULT)
    parser.add_argument('--before', type=Path)
    args = parser.parse_args()
    compare(args.mod, args.before)
