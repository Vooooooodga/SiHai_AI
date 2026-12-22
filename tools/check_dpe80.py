"""Read-only checks for the *in-memory* private DPE overlay against 4.6.2.

Pass the game, Steam workshop/content/281990 and an existing engine
script_documentation directory. Does not install, launch or write the overlay.
"""
import argparse
from pathlib import Path
import re

from check_engine_scopes import metadata
from check_save_surface import blocks
from prepare_dpe46 import (ELECTION, FACTIONS, FLEET, MISSION, PROJECT, STOCK_DRILL,
                           compact, masked, need, prepare, read)

# Reviewed 4.6.2 00_on_actions.txt. Colony/planet receivers are carrier events.
HOOKS = {
    'carrier_event': {'on_colony_10_years_old', 'on_colony_transfer',
                      'on_colony_ownerless', 'on_pop_purged', 'on_planet_bombarded'},
    'event': {'on_game_start', 'on_monthly_pulse', 'on_yearly_pulse',
              'on_bi_yearly_pulse', 'on_decade_pulse'},
    'country_event': {'on_leader_death', 'on_policy_changed', 'on_war_won',
                      'on_rebels_take_planet', 'on_war_ended', 'on_war_beginning',
                      'on_ruler_set', 'on_war_lost', 'on_fleet_destroyed_perp',
                      'on_country_destroyed', 'on_election_started', 'on_election_ended',
                      'on_yearly_pulse_country', 'on_bi_yearly_pulse_country',
                      'on_five_year_pulse_country', 'on_ship_destroyed_perp', 'on_space_battle_won'},
}


def audit(game, workshop, docs):
    overlay = prepare(game,workshop)
    dpe = workshop/'1227620643'

    def top(folder):
        files = {f.relative_to(dpe).as_posix() for f in (dpe/folder).glob('*.txt')}
        files.update(k for k in overlay if k.startswith(folder+'/'))
        for key in sorted(files):
            body = overlay[key] if key in overlay else read(dpe,key)
            for name,data,depth in blocks(masked(body)):
                if not depth:
                    yield name,data

    events = {}
    for kind,body in top('events'):
        header = re.match(r'\s*id\s*=\s*(\w+\.\d+)\b',body)
        need(header and header[1] not in events, 'Missing or duplicate DPE event ID')
        events[header[1]] = kind
    stock = masked(read(game,'common/on_actions/00_on_actions.txt'))
    calls = []
    for hook,body in top('common/on_actions'):
        need(re.search(r'(?m)^'+re.escape(hook)+r'\s*=\s*\{',stock), 'Unknown callback: '+hook)
        for target in re.findall(r'\b\w+\.\d+\b',body):
            need(hook in HOOKS.get(events.get(target),set()), 'Review scope: '+hook+' -> '+target)
            calls.append((hook,target))
    need([x for hook,x in calls if hook=='on_pop_purged']==['sihaidpe80.7','cc_cleanup_events.9999'],
         'Purge dispatch changed')
    need('leader.1' not in events and calls.count(('on_fleet_destroyed_perp','sihaidpe80.1'))==1,
         'Officer selector conflict')
    need(events.get('cc_cleanup_events.9997')=='pop_group_event'
         and events.get('cc_cleanup_events.9992')=='carrier_event'
         and all(events.get(k)=='country_event' for k in ('leader.91','leader.92')),
         'Wrong follow-up receiver')
    bridge = compact(overlay['events/sihai_dpe_bridge80.txt'])
    need('fromfrom={pop_group_event={id=cc_cleanup_events.9997scopes={from=root}}}' in bridge
         and 'exists=fromfromis_controlled_by=from' in bridge, 'Missing purge scope guard')
    need('exists=fromfromexists=fromfrom.solar_system' in bridge
         and bridge.count('has_hp>0')==6, 'Review living officer ship checks')

    # Joint80: unresolved ship callback, empty options, removed ethos helper
    # and unavailable ECAF / authority IDs. No unknown third-party hooks.
    drill=overlay[FLEET]
    need(drill.count('name = "'+STOCK_DRILL+'"')==2 and 'DPE_FLEET_MANEUVERS' not in drill
         and 'count_owned_fleet' not in masked(drill), 'Invalid exercise option')
    need('dpe_fleet.1011' not in masked(overlay[PROJECT])
         and 'on_progress_50={ship_event={id=diplomatic.1010}}' in compact(overlay[PROJECT]),
         'Invalid exercise progress')
    need('pop_group_transfer_ethic' not in masked(overlay[MISSION])
         and compact(overlay[MISSION]).count('pop_change_ethic={ethic=ethic_spiritualistpercentage=100}')==3,
         'Invalid conversion effect')
    need(not re.search(r'auth_(strict|dict|direct)_democratic\b',masked(overlay[ELECTION]))
         and not re.search(r'is_pop_faction_type\s*=\s*(bankers|socialists)\b',masked(overlay[FACTIONS])),
         'Optional government or faction baseline changed')

    # Verify the actual export, not the country.leader spelling alone.
    scopes,outputs = metadata(docs/'scopes.log')
    triggers,_ = metadata(docs/'triggers.log')
    effects,_ = metadata(docs/'effects.log')
    need({'country','fleet'} <= scopes['leader'] and outputs['leader']=='leader'
         and 'fleet' in scopes['solar_system'], 'Leader or fleet scope changed')
    for table,required in (
        (triggers, {'leader_class':{'leader'}, 'has_modifier':{'pop_group'},
                    'is_owned_by':{'leader','ship'}, 'is_controlled_by':{'colony'},
                    'has_carrier_flag':{'colony'}, 'has_hp':{'ship'}, 'any_controlled_ship':{'fleet'}}),
        (effects, {'pop_change_ethic':{'pop_group'}, 'enable_special_project':{'all'},
                   'pop_group_event':{'pop_group'}, 'carrier_event':{'colony'},
                   'set_timed_carrier_flag':{'colony'}, 'country_event':{'country'}})):
        for cmd,where in required.items():
            need(where <= table.get(cmd,set()), 'Missing documented scope: '+cmd)
    print(len(overlay),'private paths,',len(events),'DPE event IDs,',len(calls),
          'direct registrations on',len({h for h,_ in calls}),'callbacks.')
    print('Static signatures only. No live targets, event timing, save or load-order validation.')


if __name__=='__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ('game','workshop','docs'):
        parser.add_argument(name,type=Path)
    args = parser.parse_args()
    try:
        audit(args.game,args.workshop,args.docs)
    except (OSError,ValueError,KeyError,IndexError) as e:
        raise SystemExit(str(e))
