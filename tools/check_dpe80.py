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
                           INITIALIZER, SCANDAL, compact, masked, need, prepare, read)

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


def check_clash(game, workshop, dpe, base_overlay):
    """Verify the DPE-only and installed DPE + Bug Fix routes independently."""
    profiles = [(dpe, base_overlay)]
    fix = workshop/'3804350662'
    if fix.is_dir():
        from prepare_dpefix80 import prepare as fixed
        profiles.append((fix, fixed(game, workshop)))

    for top, overlay in profiles:
        def active(path):
            if path in overlay:
                return overlay[path]
            return read(top if (top/path).is_file() else dpe, path)

        age = 'is_capital=nocolony_age>25'
        protected = 'is_capital=nois_colony=yesis_under_colonization=nocolony_age>25'
        if top == fix:
            for path, event_id, number in ((INITIALIZER, 'dpe_init.1006', 1),
                                          ('events/cc_political_events.txt', 'cc_events_mod.57', 2)):
                current = active(path)
                targets = [compact(body) for key,body,depth in blocks(masked(current))
                           if not depth and key=='country_event'
                           and re.match(r'\s*id\s*=\s*'+re.escape(event_id)+r'\b',body)]
                need(len(targets)==1 and targets[0].count(protected)==number
                     and compact(current).count(protected)==number, 'DPE patent scope: '+path)
                if path != INITIALIZER:
                    need(compact(current).replace(protected, age)==compact(read(fix,path)),
                         'Unrelated DPE political changes')
        hooks = active('common/on_actions/dpe_event_init_on_actions.txt')
        need(any(not depth and k=='on_yearly_pulse_country' and 'dpe_init.1008' in body
                 for k,body,depth in blocks(masked(hooks))), 'Missing DPE conflict callback')
        # The scheduled check can run after a ruler change. Both events
        # must validate the current species before enumerating pop groups.
        for name, ident in ((INITIALIZER,'dpe_init.1029'), (SCANDAL,'dpe_scandal.10')):
            original = read(top if (top/name).is_file() else dpe, name)
            revised = active(name)
            events = [compact(body) for key,body,depth in blocks(masked(revised))
                      if not depth and key=='country_event' and compact(body).startswith('id='+ident)
                      and re.match(r'\s*id\s*=\s*'+re.escape(ident)+r'\b',body)]
            guard = 'exists=rulerruler={exists=species}'
            test = 'any_owned_pop_group={is_same_species=root.ruler.speciesis_enslaved=yes}'
            checked = compact(revised)
            if top == fix and name == INITIALIZER:
                checked = checked.replace(protected, age, 1)
            need(len(events)==1 and events[0].count(guard+test)==1
                 and checked.replace(guard+test,test.replace('.species',''),1)==compact(original),
                 'DPE ruler guard or unrelated changes: '+ident)
        source = masked(active(INITIALIZER))
        init = [compact(body) for key,body,depth in blocks(source) if not depth
                and key=='country_event' and re.match(r'\s*id\s*=\s*dpe_init\.1008\b',body)]
        need(len(init)==1 and 'carrier_event={id=cc_xeno_clashes.1days=' in init[0]
             and 'is_ai=no' not in init[0],
             'Review DPE conflict eligibility')
        clashes = masked(active('events/cc_xeno_clashes.txt'))
        writers = [(key,compact(body)) for key,body,depth in blocks(clashes)
                   if not depth and 'flag=cc_interspecies_genocideyears=' in compact(body)]
        need(len(writers)==1 and writers[0][0]=='carrier_event'
             and writers[0][1].startswith('id=cc_xeno_clashes.37title=')
             and 'owner={set_timed_country_flag={flag=cc_interspecies_genocideyears=10}}'
             in writers[0][1] and 'kill_pop_group=' in writers[0][1],
             'Review DPE crisis scope or severity')

    repo = Path(__file__).resolve().parents[1]
    adapter = compact(read(repo,'integrations/politics/mod/sihai_politics/events/sihai_politics79.txt'))
    need('has_country_flag=sh_dpe79_baselineis_at_war=noNOT={has_country_flag=sh_dpe79_rest}'
         'OR={AND={has_country_flag=sh_dpe84_clearhas_country_flag=cc_interspecies_genocide}' in adapter
         and 'remove_country_flag=sh_dpe84_clearif={limit={NOT={has_country_flag=cc_interspecies_genocide}}'
         'set_timed_country_flag={flag=sh_dpe84_cleardays=45}}' in adapter
         and adapter.count('set_timed_country_flag={flag=sh_dpe79_shockdays=90}')==1
         and 'set_timed_country_flag={flag=sh_dpe79_restdays=360}' in adapter,
         'Review DPE crisis baseline and recovery window')
    print('Verified owner-scoped interspecies crisis signal in', len(profiles), 'DPE profiles.')


def audit(game, workshop, docs):
    overlay = prepare(game,workshop)
    dpe = workshop/'1227620643'

    check_clash(game, workshop, dpe, overlay)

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
