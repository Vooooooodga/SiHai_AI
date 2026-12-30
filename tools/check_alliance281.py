"""Replay the installed withdrawal rule and its directed aid condition.

python3 -IB tools/check_alliance281.py [MOD] [--before OLD_MOD]
No engine execution. The fixtures supply domestic conditions, never foreign power.
"""
import argparse
from itertools import product
from operator import eq, gt, ge, lt
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
from check_engine_scopes import DEFAULT, named, statements
from prepare_dpe46 import need


def withdrawal(mod):
    common = mod / 'common'
    gate = named(statements(common/'scripted_triggers','sihai_campaign.txt'), 'sh_war39_keep_support')
    rule = named(statements(common/'game_rules','sihai_war.txt'), 'ai_will_leave_wars')
    need(gate and rule, 'No withdrawal gate')
    # R = respondent, H = requesting home, E = named invader, X = another attacker.
    def run(*, pact='federation', troop='E', ticket='live', contact=True, opposed=True,
            emergency=False, marked=True, wars=1, cap=.65, exhaustion=.34, income=1,
            military=False, enabled=True, total=False, pledged=True, fronts=None,
            watch='H', live=True):
        rf = {'sh_mode30_valid','sh_aid28_watch@'+watch,'sh_aid28_against@E'}
        if live:
            rf.add('sh_sortie28_live')
        if pledged:
            rf.add('sh_aid28_pledged')
        if emergency:
            rf.add('sh_ground_alert')
        hf = {'sh_aid28_open','sh_aid28_try@R','sh_aid28_invited@R'}
        if ticket == 'closed':
            hf.remove('sh_aid28_open')
        elif ticket in ('try','invited'):
            hf.remove('sh_aid28_'+ticket+'@R')
            hf.add('sh_aid28_'+ticket+'@X')
        # Each war supplies its defenders (principal first), attackers and
        # homes with a request on that war. Only R's wars are in scope.
        if fronts is None:
            fronts = {'W': ('HR', troop, 'H' if marked else '')}
        active = [w for w,(d,a,_) in fronts.items() if 'R' in d+a]
        flags = {'H': hf, 'L': set(), 'R': rf}
        for w,(_,_,cases) in fronts.items():
            flags[w] = {'sh_sol_case@'+home for home in cases}
        facts = dict(is_militarist=military, is_multiplayer=False, is_ai=True, sh_028_active=True,
                     is_subject=False, is_nomadic=False, is_at_war=bool(active), sh_war_load=wars>1 or len(active)>1,
                     sh_rationing=False, sh166_alloy=True, sh166_food=False, sh166_needs_minerals=False,
                     sh_front41_loss_live=False, sh_special_danger=False)
        def check(row, here='R', prev=None, older=None):
            k, v, loc = row
            def enter(target, body=v):
                return all(check(r,target,here,prev) for r in body)
            scope = {'prev':prev, 'prevprev':older}
            if here in fronts:
                defenders, attackers, _ = fronts[here]
                scope['defender'] = defenders[0]
            if k in ('OR','AND','NOR','NOT','custom_tooltip'):
                hits = (check(r,here,prev,older) for r in v)
                return all(hits) if k in ('AND','custom_tooltip') else any(hits)==(k=='OR')
            if k == 'fail_text':
                return True
            if k == 'sh_war39_keep_support':
                return all(check(r) for r in gate)==(v=='yes')
            if k in scope:
                return enter(scope[k])
            if k == 'any_war':
                need(here == 'R', 'Wrong war scope')
                return any(enter(w) for w in active)
            if k in ('any_attacker','any_defender'):
                need(here in fronts, 'Wrong participant scope')
                return any(enter(target) for target in (attackers if k=='any_attacker' else defenders))
            if k in ('has_country_flag','has_war_flag'):
                name, _, suffix = v.partition('@')
                return (name+'@'+scope[suffix] if suffix else name) in flags[here]
            if k == 'has_global_flag':
                return enabled and v=='sh_runtime40_ready'
            if k == 'has_communications':
                return (here,scope[v]) in {('H','R'), ('L','R'), ('R','X')} or (here,scope[v])==('R','E') and contact
            if k == 'is_at_war_with':
                return here=='R' and (scope[v]=='X' or scope[v]=='E' and opposed)
            if k in ('is_same_value','is_in_federation_with','has_defensive_pact'):
                if k=='is_same_value':
                    return here==scope[v]
                return (here,scope[v]) in {('H','R'), ('L','R')} and pact==('federation' if k=='is_in_federation_with' else 'pact')
            if here in fronts:
                if k=='exists':
                    return v=='defender'
                if k=='is_total_war':
                    return total==(v=='yes')
                if k=='is_war_participant':
                    return scope[named(v,'who')] in {'defenders':defenders,'attackers':attackers}[named(v,'side')]
                if k=='defender_war_exhaustion':
                    return {'<':lt}[row.operator](exhaustion,float(v))
            need(here=='R','Unexpected foreign data at '+str(loc))
            if k in ('has_monthly_income','check_variable'):
                param, value = v
                current = {'energy':income,'alloys':1,'food':1,'minerals':1,'sh_mode30':5}[param[1]]
                return {'=':eq,'>':gt}[value.operator](current,float(value[1]))
            if k=='used_naval_capacity_percent':
                return {'>=':ge}[row.operator](cap,float(v))
            return facts[k]==(v=='yes')
        return all(map(check,rule))
    return run


def compare(mod, prior):
    now = withdrawal(mod)
    old = withdrawal(prior) if prior else None
    checked = changed = 0
    for pact, troop, ticket, contact, opposed in product(
            ('federation','pact','none'), ('E','XE','EX','X'), ('live','closed','try','invited'),
            (False,True), (False,True)):
        sample = dict(pact=pact,troop=troop,ticket=ticket,contact=contact,opposed=opposed)
        live = pact != 'none' and 'E' in troop and ticket=='live' and contact and opposed
        for guards, allowed in (({},not live), ({'military':True},False), ({'enabled':False},True),
                ({'emergency':True},True), ({'wars':2},True), ({'marked':False},True),
                ({'total':True},True), ({'cap':.64},True), ({'exhaustion':.35},True),
                ({'income':0},True), ({'pledged':False},True)):
            need(now(**sample,**guards)==allowed, str((sample,guards)))
            if old:
                previous = old(**sample,**guards)
                need(previous==(allowed if guards else pact=='none'), 'Baseline drift '+str(sample))
                changed += previous!=allowed
            checked += 1
    print(checked,'withdrawal scenarios passed.',changed if old else 'No baseline, no','differences checked.')


if __name__=='__main__':
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('mod',nargs='?',type=Path,default=DEFAULT)
    p.add_argument('--before',type=Path)
    args = p.parse_args()
    compare(args.mod,args.before)
