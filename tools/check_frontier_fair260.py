"""Replay the production frontier events. Supply AI status and the player's
choice as facts. No game, save, timer service or stockpile is modified.

python3 -IB tools/check_frontier_fair260.py [GENERATED_MOD]
"""
from itertools import product
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
from check_colony_weight import holds
from check_engine_scopes import named, statements
from prepare_dpe46 import need


def run(events, num, flags, *, aid=False, active=True, occupied=False, deficit=False):
    """A single planet and its original AI. FROM/FROMFROM refer to that AI."""
    country = dict(sh_028_active='yes' if active else 'no', is_nomadic='no',
                   sh_deficit='yes' if deficit else 'no')
    world = dict(owner=country, exists={'owner','from','fromfrom'},
                 is_under_colonization='yes' if num==1190 else 'no',
                 is_owned_by='from', is_colony='yes', is_controlled_by='owner',
                 is_occupied_flag='yes' if occupied else 'no',
                 has_global_flag={'sh_runtime40_ready'}, sh260_story_aid='yes' if aid else 'no')
    actions = []

    def flag(name):
        return name.replace('@fromfrom','@owner').replace('@from','@owner')

    def test(body,scope):
        world['has_planet_flag'] = {f.replace('@owner',suffix) for f in flags
                                    for suffix in ('@owner','@from','@fromfrom')}
        return holds(body,scope)

    def play(body,scope):
        for key,val,place in body:
            if key in ('limit','log'):
                continue
            if key=='if':
                taken = test(named(val,'limit'),scope)
                if taken:
                    play(val,scope)
            elif key=='else':
                if not taken:
                    play(val,scope)
            elif key=='owner':
                play(val,country)
            elif key=='set_timed_planet_flag':
                flags[flag(named(val,'flag'))] = int(named(val,'days'))
            elif key=='set_planet_flag':
                flags[flag(val)] = None
            elif key=='remove_planet_flag':
                flags.pop(flag(val),None)
            elif key=='carrier_event':
                actions.append((named(val,'id'),named(val,'days'),named(named(val,'scopes'),'from')))
            elif key=='add_resource' and scope is country:
                actions.append(tuple((k,int(v)) for k,v,_ in val))
            elif key in ('sh_fit_step','sh_cost_step') and scope is country:
                need([v for _,v,_ in val]==['sh_frontier_fit','sh_frontier_again','sh_frontier_poor'],
                     'Frontier experience routed elsewhere')
                actions.append(key)
            else:
                raise ValueError((key,place))

    if test(named(events[num],'trigger'),world):
        play(named(events[num],'immediate'),world)
    return actions


def check(mod):
    events = {int(named(v,'id').split('.')[1]):v
              for k,v,_ in statements(mod/'events','sihai_frontier119.txt') if k.endswith('_event')}
    need(set(events)==set(range(1190,1196)),'Review frontier callbacks')
    n = 0
    for colony in (True,False):
        start, end, label, ttl, minerals = ((1190,1191,'landing',1800,150) if colony else
                                            (1192,1193,'rebuild',390,200))
        ordinary = 'sh119_'+label+'@owner'
        approved = 'sh260_'+label+'@owner'
        grant = (('minerals',minerals),('energy',100))
        for before,after,legacy,deficit in product((False,True),repeat=4):
            flags = {}
            initial = [] if colony else [('sihaiwater.1193','360','owner')]
            need(run(events,start,flags,aid=before)==initial and flags.get(ordinary)==ttl,
                 'Start or 360-day review changed')
            need(flags.get(approved)==(ttl if before else None),'Unexpected eligibility lifetime')
            if legacy:
                flags.pop(approved,None)   # old save has only the original receipt
            pending = flags.copy()
            need(not run(events,start,flags,aid=True) and flags==pending,'Duplicate start rewrote a receipt')
            feedback = ['sh_cost_step' if deficit else 'sh_fit_step'] if colony else []
            due = [grant] if before and after and not legacy else []
            need(run(events,end,flags,aid=after,deficit=deficit)==feedback+due,
                 f'Wrong feedback or grant {label} {before=} {after=} {legacy=} {deficit=}')
            need(ordinary not in flags and approved not in flags and
                 not run(events,end,flags,aid=True),'Late or repeated payment')
            n += 1
        flags = {}
        run(events,start,flags,aid=True)
        for cancel in (1194,1195):
            lost = flags.copy()
            run(events,cancel,lost)
            need(ordinary not in lost and approved not in lost and
                 not run(events,end,lost,aid=True),'Returned world retained the grant')
        need(not run(events,end,flags.copy(),active=False,aid=True),'Received by ineligible owner')
        if not colony:
            need(not run(events,end,flags,occupied=True,aid=True) and
                 not run(events,end,flags,aid=True),'Occupied world paid at or after review')
    print(n,'frontier receipt replays passed, including old saves and funding off. '
          'Also checked cancellation, inactive actors and occupation. No game execution.')


if __name__=='__main__':
    check(Path(sys.argv[1]) if len(sys.argv)>1 else Path(__file__).resolve().parents[1]/'mod/sihai')
