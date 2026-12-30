"""Replay first-claim predicates in actor/peer scope, with and without an ally.
python3 -IB tools/check_opening285.py PLAYER OBSERVER --before PRIOR_PLAYER
Checks offer eligibility only. It neither invokes nor simulates a game order.
"""
import argparse
from collections import Counter, defaultdict
import re
from itertools import product
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
from check_engine_scopes import named, statements
from prepare_dpe46 import need


def fixture(mod):
    p = mod/'common'
    rules = {k: v for f in ('plan', 'trend', 'account')
             for k, v, _ in statements(p/'scripted_triggers', 'sihai_'+f+'.txt')}
    # Trace both call sites to the real offer, live influence budget and callback.
    def contains(body, key, value):
        return any((k == key and v == value) or (isinstance(v, list) and contains(v, key, value))
                   for k, v, _ in body)
    for route, peer in [('sh_claim70_response','prev'), ('sh_counterclaim','prev'),
                        ('sh_account28_rival','from')]:
        calls = []
        def collect(body):
            for k, v, _ in body:
                if k == 'sh_claim108_initiative':
                    calls.append(named(v, 'PEER'))
                elif isinstance(v, list):
                    collect(v)
        collect(rules[route])
        need(calls and set(calls) == {peer}, 'Incorrect peer for '+route)
    budget = named(statements(p/'ai_budget', 'sihai_plan.txt'), 'sihai_plan_claims')
    need(named(budget,'category') == 'claims' and named(budget,'resource') == 'influence'
         and named(named(budget,'potential'),'sh_bill_safe') == 'yes'
         and contains(rules['sh_bill_safe'],'sh_counterclaim','yes'), 'Check budget consumer')
    # The fixtures vary only what this decision maker can know. Other actors
    # can differ freely on the unseen side of the frontier.
    def run(scope, fleet, pacts, power, bloc, incentive, obstacle):
        facts = {'relative_fleet':fleet, 'diplomatic_pacts':pacts}
        flags = {'sh_aim31_edge', 'sh_aid28_proven@other', 'sh_w30_costly@other'}
        if obstacle == 'home':
            flags.remove('sh_aim31_edge')
        if obstacle in ('aid28_proven', 'w30_costly'):
            flags.add('sh_'+obstacle+'@'+scope)
        def test(body, where='actor', intel=None):
            def one(row):
                key, val, loc = row
                sub = lambda b: test(b,where,intel)
                if key == 'OR': return any(map(one,val))
                if key == 'NOR': return not any(map(one,val))
                if key == 'NOT': return not sub(val)
                if key == 'AND': return sub(val)
                if key == 'always': return val == 'yes'
                if key == 'if':
                    need(named(body,'else') != '', 'Missing unknown-intel branch')
                    if not sub(named(val,'limit')):
                        return sub(named(body,'else'))
                    return sub([x for x in val if x[0] != 'limit'])
                if key == 'else': return True
                if where == 'third':
                    need((key,val) == ('is_guaranteeing','prev'), 'Misdirected guarantee')
                    return bloc == 'guarantee'
                if where == 'peer':
                    if key == 'sh198_no_bloc': return sub(rules[key])
                    if key == 'any_relation': return test(val,'third')
                    if key == 'num_defensive_pacts':
                        need((row.operator,val) == ('>','0'), 'Pact threshold')
                        return bloc == 'pact'
                    need(key in ('has_federation','is_subject','is_overlord') and val == 'yes', loc)
                    return bloc == key
                if key == '$PEER$':
                    need(pacts == fleet == 'fresh', 'Read unseen diplomacy')
                    return test(val,'peer')
                if key == 'has_country_flag': return val.replace('$PEER$',scope) in flags
                if key == 'sh_trend_fresh':
                    need(named(val,'PEER') == '$PEER$', 'Different intel target')
                    return test(rules[key],where,named(val,'INTEL'))
                if key in ('has_intel','has_stale_intel','relative_power'):
                    need(named(val,'who') == '$PEER$', 'Misdirected intel')
                    if key == 'relative_power':
                        need(fleet == 'fresh' and named(val,'category') == 'fleet', 'Unseen comparison')
                        return power == named(val,'value')
                    kind = named(val,'intel')
                    state = facts[intel if kind == '$INTEL$' else kind]
                    return state == 'old' if key == 'has_stale_intel' else state != 'missing'
                if key == 'sh_claim103_style': return incentive != 'other'
                if key == 'is_at_war': return (obstacle == 'war') == (val == 'yes')
                need(val == '$PEER$', loc)
                return {'has_rival':incentive=='rival','is_guaranteeing':obstacle=='our_protection',
                        'has_research_agreement':obstacle=='research','has_communications':True}[key]
            return all(map(one,body))
        return test(rules['sh_claim108_initiative'])
    return run


def observer_check(mod):
    from evidence_muster import _OPENING, report
    text = (mod/'events/sihai_plan.txt').read_text(encoding='utf-8-sig')
    codes = re.findall(r'SIHAI285 CHECK (\w+)',text)
    if not codes:
        return False
    need(Counter(codes) == Counter(_OPENING.keys()), 'Unknown or duplicate opening reason')
    need(text.index('sh_aim31_choose = yes') < text.index('SIHAI285 CHECK ')
         < text.index('sh_w130_nominate = yes'), 'Read the chosen direction before the draw')
    rows = [(804100,'SIHAI285 CHECK '+key+' A / B') for key in codes]
    rows += [(804100,'SIHAI285 CLAIM proposed A / B'),(804102,'SIHAI285 CLAIM accepted B / A')]
    lines = report(rows)
    a, = [line for line in lines if line.startswith('A → B')]
    b, = [line for line in lines if line.startswith('B → A')]
    need(all(reason+' 1' in a for reason in _OPENING.values()) and '提名' in a
         and '接纳首次' not in a and '接纳首次' in b and '提名' not in b, 'Mixed directions')
    print(len(codes),'diagnostic outcomes. Opposite-direction acceptance kept separate.')
    return True


def history(log):
    from review_decisions import read_campaign
    _,rows,_ = read_campaign(log,require_new_trial=True)
    reports = defaultdict(set)
    last = {}
    count = Counter()
    pairs = set()
    current = 0
    for day, msg in rows:
        item = re.fullmatch(r'SIHAI129 WAR (stronger|weaker|parity) (.+ / .+)',msg)
        if item:
            reports[day,item[2]].add(item[1])
            last[item[2]] = day
        blocked = re.fullmatch(r'SIHAI130 MUSTER blocked no_claim (.+ / .+)',msg)
        if blocked:
            pair = blocked[1]
            pairs.add(pair)
            stamp = last.get(pair)
            known = reports[stamp,pair] if stamp is not None and 0 <= day-stamp < 360 else set()
            current += stamp == day
            count[next(iter(known)) if len(known) == 1 else 'unknown'] += 1
    print('No-claim observations:',sum(count.values()),'name pairs:',len(pairs),
          'same-day fleet reports before the check:',current)
    print('Last recorded comparison <360 days old:',dict(count), 'Not current eligibility.')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('mods', type=Path, nargs='+')
    parser.add_argument('--before', type=Path, required=True)
    parser.add_argument('--log',type=Path)
    args = parser.parse_args()
    if args.log:
        history(args.log)
    old = fixture(args.before)
    states = ('fresh','old','missing')
    if len(args.mods) == 2:
        need(not observer_check(args.mods[0]) and observer_check(args.mods[1]), 'Observer separation')
    for path in args.mods:
        current = fixture(path)
        n = changed = 0
        for row in product(('prev','from'),states,states,('inferior','equivalent','superior','overwhelming'),
                           ('alone','has_federation','is_subject','is_overlord','pact','guarantee'),
                           ('frontier','rival','other'),
                           ('clear','war','home','aid28_proven','w30_costly','research','our_protection')):
            _, fleet, pacts, power, bloc, incentive, obstacle = row
            baseline = (incentive != 'other' and obstacle not in ('research','our_protection')
                        and (incentive == 'rival' or (fleet == 'fresh' and power == 'overwhelming')))
            opening = row[1:] == ('fresh','fresh','superior','alone','frontier','clear')
            a,b = old(*row),current(*row)
            need(a == baseline and b == (baseline or opening), f'{row}: {a} -> {b}')
            n += 1
            changed += a != b
        need(changed == 2, 'Expected one new case in each scope')
        print(n, 'first-claim checks.',changed,'eligibility changes across the two scopes.')


if __name__ == '__main__':
    main()
