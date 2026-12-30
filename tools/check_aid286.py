"""Replay the single day-45 aid review and its effect on leaving a defensive war.

python3 -IB tools/check_aid286.py [MOD] [--before OLD_MOD]
Fleet state, visibility, passage and the native route answer are controlled inputs.
"""
import argparse
from itertools import product
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
from check_alliance281 import withdrawal
from check_engine_scopes import DEFAULT, named, statements
from prepare_dpe46 import need


def review(mod):
    common = mod/'common'
    effects = dict((k,v) for k,v,_ in statements(common/'scripted_effects','sihai_aid.txt'))
    gates = dict((k,v) for k,v,_ in statements(common/'scripted_triggers','sihai_aid.txt'))
    event, = [v for k,v,_ in statements(mod/'events','sihai_aid.txt')
              if k=='country_event' and named(v,'id')=='sihaiwater.6101']
    send = named(effects['sh_sortie28_send'], 'root')
    need(any(k=='country_event' and named(v,'id')=='sihaiwater.6101' and named(v,'days')=='45'
             for k,v,_ in send), 'Missing scheduled review')
    leave = withdrawal(mod)

    def run(phase, problem, endpoint, order='none', wars=1):
        # R owns F (selected) and G (unrelated). A is the origin, B the
        # requested system. D is accessible but marked only for G.
        flags = {'R': {'sh_sortie28_live','sh_aid28_pledged','sh_sortie28_rest',
                       'sh_relief50_bound','sh_aid28_proven@H'},
                 'F': {'sh_sortie28_sent@R', 'sh_sortie28_'+phase+('@R' if phase=='arrived' else '')},
                 'G': set(), 'A': {'sh_sortie28_origin@F'}, 'D': {'sh_sortie28_dest@G'},
                 'B': {'sh_sortie28_dest@F'} if endpoint!='unmarked' else set()}
        origin = {'depart':'A','arrived':'B','crossed':None}[phase]
        calls = []
        def test(term, here='R', prev=None, older=None):
            k,v,loc = term
            def enter(target):
                return all(test(child,target,here,prev) for child in v)
            if k in ('AND','OR','NOT','NOR'):
                hits = (test(child,here,prev,older) for child in v)
                return all(hits) if k=='AND' else any(hits)==(k=='OR')
            if k in ('sh_aid61_tracking','sh_aid61_live'):
                return all(test(child,here,prev,older) for child in gates[k]) == (v=='yes')
            if k=='has_global_flag':
                return v=='sh_runtime40_ready'
            if k=='sh_028_active':
                need(here=='R',str(loc))
                return v=='yes'
            if k in ('has_country_flag','has_star_flag','has_fleet_flag'):
                key = v.replace('@prevprev','@'+str(older)).replace('@prev','@'+str(prev)).replace('@owner','@R')
                return key in flags[here]
            if k=='any_owned_fleet':
                need(here=='R',str(loc))
                return any(enter(f) for f in 'GF')
            if k=='exists':
                need(v=='solar_system' and here=='F',str(loc))
                return origin is not None
            if k=='solar_system':
                need(here=='F' and origin, str(loc))
                return enter(origin)
            if k=='any_neighbor_system':
                need(here=='A' and prev=='F',str(loc))
                return any(enter(s) for s in ('D' if endpoint=='cut' else 'DB'))
            if k in ('is_in_sensor_range_of_country','has_access_fleet'):
                need(here=='B' and v=='root', 'Checked a different destination')
                return endpoint != ('unseen' if k=='is_in_sensor_range_of_country' else 'closed')
            if k=='prevprev':
                return enter(older)
            if k=='can_access_system':
                need((here,prev,v)==('F','B','prev'), 'Queried a different fleet or system')
                calls.append(prev)
                return endpoint!='no_route'
            need(here=='F', 'Unexpected fleet scope '+str(loc))
            if k in ('is_owned_by','is_controlled_by'):
                return v=='root' and not (k=='is_controlled_by' and problem=='transferred')
            if k=='has_fleet_order':
                return v==order
            return dict(is_mobile=problem!='immobile',is_in_combat=problem=='combat',
                        is_system_locked=problem=='locked',is_disabled=problem=='disabled',
                        is_leased=False,is_alliance_fleet=False,is_fleet_idle=problem=='idle')[k]==(v=='yes')

        def apply(body):
            for k,v,loc in body:
                if k=='set_timed_country_flag':
                    need(named(v,'flag')=='sh_war72_gap',str(loc))
                    flags['R'].add(named(v,'flag'))
                elif k=='sh_aid58_release':
                    apply(effects[k])
                elif k=='remove_country_flag':
                    flags['R'].discard(v)
                else:
                    need(k=='log','Unexpected effect '+str(loc))

        if all(map(test, named(event,'trigger'))):
            apply(named(event,'immediate'))
        active = 'sh_sortie28_live' in flags['R']
        pledge = 'sh_aid28_pledged' in flags['R']
        need(active==pledge==('sh_relief50_bound' in flags['R'])==('sh_war72_gap' not in flags['R'])
             and {'sh_sortie28_rest','sh_aid28_proven@H'} <= flags['R'], 'Partial release or altered trust')
        allowed = leave(live=active, pledged=pledge, wars=wars)
        return active, allowed, len(calls)
    return run


def compare(mod, prior):
    now = review(mod)
    old = review(prior) if prior else None
    count = changes = permissions = 0
    for args in product(('depart','crossed','arrived'),
                        ('available','combat','locked','immobile','disabled','idle','transferred'),
                        ('clear','cut','unmarked','unseen','closed','no_route'),
                        ('none','repair_fleet_order'), (1,2)):
        phase, problem, endpoint, order, wars = args
        former = (problem!='transferred' and order=='none' and
                  not (phase=='depart' and problem=='idle') and
                  not (phase=='arrived' and endpoint=='unmarked'))
        active = former and (phase!='depart' or (problem=='available' and endpoint=='clear'))
        query = former and phase=='depart' and problem=='available' and endpoint in ('clear','no_route')
        result = now(*args)
        need(result==(active, wars>1 or not active, int(query)), str((args,result)))
        if old:
            baseline = old(*args)
            need(baseline==(former, wars>1 or not former, 0), 'Baseline drift '+str(args))
            changes += baseline[0]!=result[0]
            permissions += baseline[1]!=result[1]
        count += 1
    print(count,'aid review scenarios passed.')
    if old:
        print(changes,'unavailable watches released,',permissions,'withdrawal decisions changed.')


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('mod',nargs='?',type=Path,default=DEFAULT)
    parser.add_argument('--before',type=Path)
    args=parser.parse_args()
    compare(args.mod,args.before)
