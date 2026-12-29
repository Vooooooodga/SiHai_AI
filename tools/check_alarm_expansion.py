"""Compare only the alloy ship row. Usage: RC41_PLAYER [NEW_PLAYER].

Tests the actual discount predicates at their call site in memory. The
bilateral assessment is an input. No claim about orders or game frequency.
"""
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from observe_demand155 import expansion_sites
from prepare_dpe46 import block, need, read
from prepare_reserve166 import ALARM_EXEMPT, _alloy_expansion


def ships(mod):
    return block(read(mod, 'common/ai_budget/01_alloys_budget.txt'), 'alloys_expenditure_ships')


def check(before, after=None):
    old = ships(before)
    weight = block(old, 'weight')
    indent = '\n\t\t\t'
    previous = indent+'sh219_rebuild = no'+indent+'sh166_alloy_push = no'
    need(weight.count(previous) == 3, 'Expected the RC41 expansion rows')
    new = old.replace(weight, _alloy_expansion(weight.replace(previous, '')))
    if after:
        need(ships(after) == new, 'Generated ship row differs from comparison')
    need(new.replace(indent+ALARM_EXEMPT, '') == old, 'Unexpected change to ship allocation')
    sites = expansion_sites(new, 180)
    need(len(sites) == 3 and new.count(ALARM_EXEMPT) == 3, 'Expected exactly three exemption sites')
    # NAND suppresses the discount only on a complete match. Flip each input
    # individually, including crisis flags and unconfirmed military reports.
    valid = dict(has_country_flag='sh_defend', is_same_value='root', stellarai_alloy_navy='yes',
                 stellarai_economic_crisis='no', stellarai_energy_critical='no',
                 stellarai_machine_energy_emergency='no', stellarai_machine_minerals_emergency='no',
                 sh128_alarm='yes')
    for row, observed in sites.items():
        need(row.count(ALARM_EXEMPT) == observed.count(ALARM_EXEMPT) == 1,
             'Unexpected alarm reader in the expansion row')
        body, = re.findall(r'NAND\s*=\s*\{([^{}]*sh128_alarm[^{}]*)\}', row)
        tests = re.findall(r'(\w+)\s*=\s*(\w+)', body)
        need(body.strip() == ' '.join(f'{k} = {v}' for k, v in tests)
             and len(tests) == len(valid), 'Unexpected veto condition')
        def discount(state):
            return not all(state[k] == value for k, value in tests)
        need(not discount(valid), 'The confirmed threat still pays the expansion penalty')
        for key, value in valid.items():
            need(discount({**valid, key: 'yes' if value == 'no' else 'no'}),
                 'Expansion penalty removed despite missing '+key)
    print('Alloy ship expansion discounts: 3 variants, 27 cases, all other ship terms unchanged.')


if __name__ == '__main__':
    check(*map(Path, sys.argv[1:]))
