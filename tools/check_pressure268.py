"""Replay the two local sightings and the next eligible outpost review.

python3 -IB tools/check_pressure268.py [MOD [PRIOR_MOD]]
The bilateral dispute, sensors, standing mandate and surveyed opportunity
are inputs. No intervention in fleet movement, warfare or construction.
"""
from pathlib import Path
import sys

sys.path.insert(0,str(Path(__file__).resolve().parent))
from check_colony_weight import holds
from check_engine_scopes import DEFAULT, named, statements
from prepare_dpe46 import need


def fixture(mod):
    def table(group, *files):
        return {k:v for file in files for k,v,_ in statements(mod/'common'/group,'sihai_'+file+'.txt')}
    gate=table('scripted_triggers','local','projects','survey','plan')
    effects=table('scripted_effects','local','survey','civil71')
    def event(file,num):
        e,=[v for k,v,_ in statements(mod/'events','sihai_'+file+'.txt')
            if k=='country_event' and named(v,'id')=='sihaiwater.'+str(num)]
        return e
    follow=event('local',50)
    hearing=event('civil71',7110)
    first=named(named(event('security',11),'immediate'),'if')
    need(named(first,'sh_border_review')=='yes' and named(named(first,'limit'),'from')
         and named(named(named(first,'limit'),'from'),'sh_pressure')=='yes','Check first contact scope')
    opening=named(named(hearing,'immediate'),'if')
    need(named(opening,'sh_chart28_reconsider')=='yes','Check hearing route')
    admission,=[named(v,'limit') for k,v,_ in effects['sh_c71_sites'] if k=='if'
                and named(named(v,'sh229_rank'),'KIND')=='post']

    def run(fleets,again=None,*,patrol=False,extra=(),lead=390,dispute='yes',charted='yes'):
        # The same prior survives all local sightings. No new relative-fleet
        # intel, no emergency and no outstanding hedging commitment.
        flags={'sh_outmatched@from','sh_chart28_lead','sh_c76_build','sh_n71_hearing',*extra}
        peer=dict(sh_pressure=dispute,fleets=fleets)
        star=dict(has_star_flag={'sh_chart28_mine@root'},timed_flag_days_left={'sh_chart28_mine@root':lead},
                  sh234_charted=charted)
        base=dict(is_controlled_by='root',exists='solar_system',
                  solar_system=dict(is_owned_by='root',any_neighbor_system=[star]))
        country=dict(has_country_flag=flags,has_global_flag={'sh_runtime40_ready'},is_difficulty=5,
                     is_at_war='no',sh_active='yes',sh_028_active='yes',sh_special_danger='no',
                     exists={'from'},is_nomadic='no',has_truce='other',
                     sh_trend_fresh=dict(PEER='from',INTEL='none'),
                     sh_mode30_civil='yes',sh_settle_outpost_cost='yes',country_uses_bio_ships='no',
                     any_owned_starbase=[base],timed_flag_days_left={'sh_chart28_lead':lead},**{'from':peer})
        calls=[]
        expiry={}
        def refresh():
            country['sh_live_front']='yes' if holds(gate['sh_live_front'],country) else 'no'
        def execute(body,scope):
            taken=False
            for k,v,loc in body:
                if k in ('limit','log'):
                    continue
                if k in ('if','else_if','else'):
                    if k=='if':
                        taken=False
                    if not taken and (k=='else' or holds(named(v,'limit'),scope)):
                        execute(v,scope)
                        taken=True
                elif k in ('sh_clear_edge','sh_sample_edge','sh_chart28_reconsider'):
                    need(scope is country and v=='yes',str(loc))
                    execute(effects[k],country)
                elif k=='random_controlled_fleet':
                    need(scope is peer and named(named(v,'limit'),'sh_local_contact')=='yes',str(loc))
                    # No test arm has two eligible contacts. Do not replace a real draw.
                    seen=[x for x in peer['fleets'] if holds(gate['sh_local_contact'],x)]
                    need(len(seen)<=1,'Ambiguous sample')
                    if seen:
                        execute(v,seen[0])
                elif k in ('from','solar_system','root'):
                    execute(v,country if k=='root' else scope[k])
                elif k=='save_event_target_as':
                    need(v=='sh_edge',str(loc))
                    # The ready-patrol predicate is supplied at the chosen point.
                    country['any_controlled_fleet']=[dict(sh_ready_patrol='yes')] if patrol else []
                elif k=='remove_country_flag':
                    flags.discard(v)
                elif k=='set_timed_country_flag':
                    need(scope is country,str(loc))
                    flag=named(v,'flag')
                    flags.add(flag)
                    expiry[flag]=int(named(v,'days'))
                elif k=='country_event':
                    need(named(named(v,'scopes'),'from')=='from',str(loc))
                    calls.append((named(v,'id'),int(named(v,'days'))))
                else:
                    raise AssertionError((k,loc))
        refresh()
        execute(effects['sh_border_review'],country)
        if again is not None:
            need(calls==[('sihaiwater.50',30)],'Missing or duplicate follow-up')
            flags.difference_update(f for f,t in expiry.items() if t<=30)
            peer['fleets']=again
            need(holds(named(follow,'trigger'),country),'Selected frontier not eligible for review')
            refresh()
            execute(named(follow,'immediate'),country)
        need('sh_outmatched@from' in flags,'Local evidence erased a prior')
        need(len(calls)<=1,'Follow-up loop')
        # At an otherwise eligible hearing, will a surveyed outpost
        # actually be admitted to the comparison with the other projects?
        need(holds(named(hearing,'trigger'),country),'No hearing')
        for key in ('sh_chart28_witness','sh_project_safe'):
            country[key]='yes' if holds(gate[key],country) else 'no'
        if holds(named(opening,'limit'),country):
            execute(opening,country)
        country['sh_site63_post_open']='yes' if holds(gate['sh_site63_post_open'],country) else 'no'
        admitted=holds(admission,country) and holds(gate['sh229_site_post'],star)
        return 'sh_edge_gap' in flags,'sh_edge_patrol' in flags,admitted
    return run


def contact(*,home=False,near=True,**changes):
    system=dict(is_within_borders_of='root' if home else 'other',
                any_neighbor_system=[dict(is_within_borders_of='root')] if near else [])
    f=dict(is_in_sensor_range_of_country='root',is_cloaked='no',is_ship_class='shipclass_military',
           exists={'solar_system'},solar_system=system,is_in_combat='no',is_disabled='no')
    f.update(changes)
    return f


def check(mod,prior=None):
    run=fixture(mod)
    ready=contact()
    busy=contact(is_in_combat='yes')
    down=contact(is_disabled='yes')
    # Missing keys on these objects are deliberate. Looking up combat,
    # power, orders or location outside the observation would fail.
    blind=dict(is_in_sensor_range_of_country='none')
    cloaked=dict(is_in_sensor_range_of_country='root',is_cloaked='yes')
    guarded=(True,False,False)
    open_site=(False,False,True)
    if prior:
        old=fixture(prior)
        need(old([ready])==old([busy])==old([down])==old([ready],[busy])==guarded,
             'Review former local pressure rule')
    for fleet in (busy,down,blind,cloaked,contact(near=False),contact(is_ship_class='shipclass_constructor')):
        need(run([fleet])==run([ready],[fleet])==open_site,'Unavailable fleet kept the gap active')
    for ships in ([ready],[busy,ready],[ready,down],[blind,ready],[contact(home=True,is_in_combat='yes')]):
        need(run(ships)==run([ready],ships)==guarded,'Lost an available or home contact')
    need(run([ready],patrol=True)==(False,True,True),'Existing patrol ignored')
    need(run([ready],dispute='no')==open_site,'Unrelated fleet raised an alarm')
    for case in (dict(extra={'sh_defend'}),dict(lead=230),dict(charted='no')):
        need(run([busy],**case)==(False,False,False),'Suppression bypassed another veto')
    print('Free outside fleet blocks admission. Visible engagement elsewhere or disablement releases it.')
    print('Day-30 resample, home intrusion, local patrol, hidden fleets and independent vetoes checked.')
    print('Conditional hearing only. No inference about orders or build counts.')


if __name__=='__main__':
    check(Path(sys.argv[1]) if len(sys.argv)>1 else DEFAULT, Path(sys.argv[2]) if len(sys.argv)>2 else None)
