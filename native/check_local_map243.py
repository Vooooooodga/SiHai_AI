"""Offline RC43 map checks. python3 -IB native/check_local_map243.py [path/to/sihai_collection_462]"""
from argparse import ArgumentParser
from dataclasses import dataclass
from itertools import product
from operator import eq, gt, ge, lt
from pathlib import Path
import re
import sys
from unittest.mock import patch

HERE = Path(__file__).resolve().parent
CORE = HERE.parent/'mod/sihai'
sys.path[:0] = [str(HERE), str(HERE.parent/'tools')]
import check_engine_scopes as engine
import local_map243 as local
import stage_frontier as stage
from check_engine_scopes import named
from prepare_dpe46 import block, compact, masked, need, read

RUN = '1298765432101234'
HULLS = 'common/ship_sizes/00_ship_sizes.txt'
TRIGGERS = 'common/scripted_triggers/sihai_survey.txt'
EVENTS = 'events/sihai_survey.txt'
ARMS = {'survey-control':'shvc', 'survey-once':'shvt', 'control':'shbc', 'once':'shbt'}


def scripts(mod, arm):
    def get(root, name):
        if mod==CORE and name=='common/game_rules/00_rules.txt':
            return ''
        return read(root,name)
    with patch.object(stage,'read',get):
        view = stage.overlay(mod,read(mod,local.START),RUN,arm)
    files = {local.START,local.CLEAR,local.PULSE}
    if not arm.startswith('survey-'):
        files.add('events/sihai_settlement.txt')
    need(set(view)==files, 'Unexpected files in map arm')
    need('sh243_' not in read(mod,local.PULSE),'Observation escaped into player scripts')
    need('sh234_survey_next' not in view[local.PULSE], 'Unexpected nomination dispatch')
    view[TRIGGERS]=read(mod,TRIGGERS)
    view[EVENTS]=read(mod,EVENTS)
    need(not re.search(r'\bsh234_(?:survey|search|scout|ours|chosen|clear|release|consider|rate|wait)\b',
                       masked('\n'.join(data for key,data in view.items() if key!=local.START))), 'Old ship nomination still active')
    need('sh234_charted = yes' in view[EVENTS] and 'sh_chart28_mine@root' in view[EVENTS],
         'Missing real survey memory')
    return view


def callers(mod,view):
    actions = read(mod,'common/on_actions/sihai.txt')
    events = view[local.PULSE]
    for hook, number in [('on_game_start_country',1),('on_monthly_pulse_country',6),
                         ('on_single_player_save_game_load',550)]:
        ident = r'sihaiwater\.'+str(number)+r'\b'
        need(len(re.findall(ident,masked(block(actions,hook)))) == 1, 'Unexpected pulse '+hook)
        kind = 'event' if number == 550 else 'country_event'
        src = view[local.START] if number == 550 else events
        evt = block(src,kind+r'(?=\s*=\s*\{\s*id\s*=\s*'+ident+')')
        immediate = compact(block(evt,'immediate'))
        if number == 550:
            need('SIHAI NATIVE RESUME' in evt, 'Reload hook lost')
        else:
            gate = 'years_passed<1' if number == 1 else 'sh_active=yes'
            need('limit={'+gate+'}sh243_observe=yes' in immediate,
                 'Survey entry must be a direct country effect')
    need(masked(events).count('sh243_observe') == 2,'Unexpected extra pulse')


def wiring(view, arm):
    start, clear = view[local.START], view[local.CLEAR]
    resume = start.split('SIHAI NATIVE RESUME 1.1.0"',1)[1]
    cleanup = resume.split('sh_runtime71_begin',1)[0]
    need('remove_global_flag = sh233_trial' in cleanup and 'remove_global_flag = sh243_open' in cleanup
         and 'every_country = {' in cleanup and 'limit =' not in cleanup, 'Incomplete global load reset')
    need('flag = sh233_trial days = 18000' in start and 'flag = sh243_open days = 17970' in start
         and start.count('set_global_flag = sh233_started') == 1 and
         'NOT = { has_global_flag = sh233_started }' in start,'Trial expiry or re-entry changed')
    entry = compact(block(clear,'sh243_observe'))
    need('has_global_flag=sh233_trialhas_global_flag=sh243_openis_same_value=root'
         'is_multiplayer=nois_ironman=nosh234_eligible=yeshas_country_flag=sh_stellar79'
         'NOT={has_country_flag=sh243_sampled}' in entry,'Missing actor or time guard')
    need(entry.count('sh243_sample={PAIR=') == 32 and entry.count('set_global_flag=sh233_used_') == 32,
         'Expected 32 permanent slots')
    for letter in '0123456789abcdefghijklmnopqrstuv':
        actor, lock = 'sh243_actor_'+letter, 'sh233_used_'+letter
        suffix = letter+'_'+RUN
        need(f'OR={{has_country_flag={actor}NOR={{has_country_flag=sh243_registeredhas_global_flag={lock}}}}}' in entry
             and f'set_global_flag={lock}set_country_flag={actor}set_country_flag=sh243_registered' in entry
             and f'limit={{has_country_flag={actor}has_global_flag={lock}}}sh243_sample={{PAIR={suffix}}}' in entry
             and clear.count(rf'SIHAI243 ACTOR {RUN} {letter} \\[Root.GetName]') == 1,
             'Slot allocation drift '+letter)
        for key in (ARMS[arm],'shps','shpe','shpd'):
            need(len(key+suffix) == 22 and 'remove_country_flag = '+key+suffix in cleanup,
                 'Stale key across reload '+key)
    sample = clear[clear.index('\nsh243_place = {'):]
    need(sample.count('sh243_sample = {') == 1 and sample.count('sh243_place = {') == 2 and
         'every_owned_starbase={limit={is_controlled_by=rootexists=solar_system}'
         'solar_system={if={limit={is_owned_by=root}every_neighbor_system=' in compact(sample),
         'Expected one local traversal rooted at a controlled base')
    need(not re.search(r'(?:every|any|random)_(?:system|country|owned_fleet)\b|save_event_target|country_event',sample)
         and sample.count('every_owned_starbase =')==1 and sample.count('every_neighbor_system =')==2,
         'Unexpected traversal or timer')
    status = 'no' if arm.startswith('survey-') else 'yes'
    need('has_hyperlane_to=previs_in_sensor_range_of_country=rootNOT={has_star_flag=shlo$PAIR$}'
         '}if={limit={has_owner=nois_surveyed={who=rootstatus='+status+'}sh_chart28_open=yes}'
         'sh243_place={PAIR=$PAIR$}' in compact(sample),'Unsafe or redundant first ring')
    if status=='yes':
        need('sh243_place={PAIR=$PAIR$}sh246_register={PAIR=$PAIR$}' in compact(sample),
             'Receipt number must follow, never gate, the local observation')
    else:
        need('sh246_' not in clear, 'Unexpected keyed receipts in survey arm')
    need(sample.count('any_system_planet') == sample.count('shlh$PAIR$') == int(status=='yes'),
         'Survey must not inspect prospective worlds')
    need(sample.count('sh250_route = yes')==sample.count('shli$PAIR$')==int(status=='yes')
         and sample.count('has_country_flag = sh_temper31_outward')==int(status=='yes'),
         'Only construction can use verified two-hop opportunities')
    need('flag = '+ARMS[arm]+'$PAIR$' in sample and 'flag = sh243_sampled' in sample
         and set(re.findall(r'days\s*=\s*(\d+)',sample)) == {'29'}, 'Possible overlap on monthly expiry')
    # Removing a suffix still yields the same decoded feature name, but
    # would share the bit with other countries surveying the same place.
    tags = re.findall(r'set_timed_star_flag\s*=\s*\{\s*flag\s*=\s*(\S+)', masked(sample))
    need(tags and all(tag.endswith('$PAIR$') for tag in tags) and len(set(tags))==len(tags),
         'Missing observer scope or repeated star observation')
    need('sh_028_active=yesis_ironman=nois_difficulty>2is_nomadic=nois_at_war=no'
         'NOR={has_country_flag=sh_defendhas_country_flag=sh_military_call}' in
         compact(block(view[TRIGGERS],'sh234_eligible')), 'Review the actual actor eligibility')


@dataclass(frozen=True)
class Edge:
    visible: bool = True
    owner: str = 'other'
    known: bool = True
    direct: bool = True
    hostile: bool = False
    claim: bool = False
    treaty: bool = False
    contact: bool = True
    base: bool = True
    controlled: bool = True


def place(rows, edges, habitable=False, *, seeking=False, route=False):
    """Evaluate the emitted counting and packing clauses on one star, not the scheduler."""
    var, flags = {}, set()
    def predicate(row, e):
        key,v,_ = row
        if key in ('AND','OR','NOR','NOT','root','owner'):
            hit = (any if key in ('OR','NOR') else all)(predicate(x,e) for x in v)
            return not hit if key in ('NOR','NOT') else hit
        if key=='check_variable':
            return {'=':eq,'>':gt,'>=':ge,'<':lt}[v[1].operator](var[named(v,'which')],int(named(v,'value')))
        if key=='any_system_planet':
            return habitable  # Full visible planet predicate checked separately in retire().
        if key=='sh249_seeking':
            return seeking
        if key=='sh250_route':
            return route  # Replayed independently from the collection in check_passage249.
        if key=='exists' and v=='root.species':
            return True
        if key=='has_hyperlane_to':
            return e.direct
        if key=='is_in_sensor_range_of_country':
            return e.visible
        if key=='intel_level':
            need(named(v,'level')=='low' and v[0].operator=='>=' and named(v,'system')=='prev',
                 'Unknown contact disclosed')
            return e.known
        need(e.visible, 'Read hidden neighbour: '+key)
        if key=='exists' and v=='starbase':
            need(e.owner=='self','Foreign base inspection')
            return e.base
        if key=='starbase':
            need(e.owner=='self' and e.base,'Unknown station control')
            return all(predicate(x,e) for x in v)
        if key=='is_controlled_by':
            need(v=='root' and e.owner=='self' and e.base,'Wrong observer for station control')
            return e.controlled
        return {'is_owned_by': e.owner=='self', 'hostile_military_power':e.hostile,
                'exists':bool(e.owner), 'has_communications':e.contact,
                'has_country_flag': e.claim and v=='sh_incoming_claim@prev',
                'has_truce':e.treaty, 'has_defensive_pact':False,
                'has_non_aggression_pact':False,'is_in_federation_with':False}[key]

    def execute(body, edge=None):
        taken = False
        for key,v,_ in body:
            if key=='limit':
                continue
            if key in ('if','else_if','else'):
                if key=='if':
                    taken = False
                if not taken and all(predicate(x,edge) for x in named(v,'limit',[])):
                    taken = True
                    execute(v,edge)
            elif key=='every_neighbor_system':
                for other in edges:
                    if all(predicate(x,other) for x in named(v,'limit')):
                        execute(v,other)
            elif key=='prev':
                execute(v,edge)
            elif key=='clear_variable':
                del var[v]
            elif key=='set_timed_star_flag':
                flags.add(named(v,'flag').removesuffix('$PAIR$'))
            else:
                name,value = named(v,'which'),int(named(v,'value'))
                if key=='set_variable':
                    var[name] = value
                elif key=='change_variable':
                    var[name] += value
                elif key=='subtract_variable':
                    var[name] -= value
                else:
                    raise ValueError('Unhandled local effect '+key)
    execute(rows)
    need(not var,'Count carried to another observer')
    return flags


def fixtures(view,arm):
    with patch.object(engine,'read',return_value=view[local.CLEAR]):
        rows = named(engine.statements(CORE/'common/scripted_effects','sihai_survey.txt'),'sh243_place')
    home = Edge(owner='self')
    for own in range(1,32):
        outside = 32-own
        result = place(rows,[home]*own+[Edge()]*outside)
        expected = {'shlo'} | {prefix+k for prefix,value in [('shl',own),('shn',outside)]
                               for i,k in enumerate('abcde') if value & (1<<i)}
        need(result == expected,'Wrong five-bit count '+str((own,outside)))
    for bad in ([Edge()], [home]*32, [home]+[Edge()]*32):
        need(not place(rows,bad),'Zero own or overflow still marked')
    need(len(place(rows,[home]*31+[Edge()]*31)) == 11, 'Each count has its own five bits')
    base = {'shlo','shla'}
    for edge,extra in [
        (Edge(direct=False,hostile=True),set()),
        (Edge(visible=False,known=False,hostile=True),set()),
        (Edge(visible=False,claim=True),{'shlu'}),
        (Edge(owner='',hostile=True),{'shna','shlr'}),
        (Edge(owner='self',hostile=True),{'shlb','shlr'}),
        (Edge(claim=True),{'shna','shlr'}),
        (Edge(claim=True,contact=False),{'shna'}),
        (Edge(claim=True,treaty=True),{'shna'}),
    ]:
        expected = (base-{'shla'} if 'shlb' in extra else base) | extra
        need(place(rows,[home,edge]) == expected,'Information leak or wrong threat: '+str(edge))
    need(place(rows,[home],True) == (base if arm.startswith('survey-') else base|{'shlh'}),
         'Unsuitable colony feature')
    # The first base stays ours. Only control of a second owned
    # approach changes. Keep both lanes in the geography in every case.
    def approach(second):
        return place(rows,[home,second,Edge()],seeking=True,route=True)
    safe={'shlo','shlb','shna'}
    if not arm.startswith('survey-'):
        safe.add('shli')
    need(approach(home)==safe,'Safe second approach lost')
    need(approach(Edge(owner='self',controlled=False))=={'shlo','shlb','shna','shlr'},
         'Lost control kept a safe approach or a second-hop bonus')
    need(approach(home)==safe,'Loss survived a new sample after control returned')
    need(approach(Edge(owner='self',base=False,controlled=False))==safe,
         'An absent station was queried or counted as a confirmed loss')
    for edge in (Edge(owner='other',controlled=False),Edge(owner='self',visible=False,controlled=False)):
        need(approach(edge)==approach(Edge(owner=edge.owner,visible=edge.visible)),
             'Control of another country or hidden station affected the sample')
    for seeking,route,direct,edge in product((False,True),(False,True),(False,True),
                                            (Edge(),Edge(visible=False),Edge(hostile=True))):
        facts = place(rows,[home,edge],direct,seeking=seeking,route=route)
        allowed = not arm.startswith('survey-') and seeking and route and not direct and edge.visible and not edge.hostile
        need(('shli' in facts)==allowed and not {'shlh','shli'}<=facts,
             'Two-hop bonus leaked, stacked, or ignored a withdrawal')


def scopes(view, game, docs):
    # Check only source scripts, substituting the generated files in memory.
    # The engine's script_documentation export supplies valid scope names.
    sources = {CORE/key:value for key,value in view.items()}
    original = engine.read
    def replaced(path):
        return sources[path] if path in sources else original(path)
    with patch.object(engine,'read',replaced):
        need(not engine.depth_check(CORE,game/'common','scripted_effects'), 'Unsafe effect depth')
        need(not engine.depth_check(CORE,game/'common','scripted_triggers'), 'Unsafe trigger depth')
        need(not engine.check_scopes(CORE,docs,game/'common'), 'Review unresolved references or scopes')


def main():
    p = ArgumentParser(description=__doc__)
    p.add_argument('mod',nargs='?',type=Path,default=CORE)
    p.add_argument('--game',type=Path,help='Installed Stellaris 4.6.2 folder')
    p.add_argument('--docs',type=Path,help='Matching logs/script_documentation directory')
    args = p.parse_args()
    if bool(args.game) != bool(args.docs):
        p.error('Pass --game and --docs together')
    for arm in ARMS:
        view = scripts(args.mod,arm)
        callers(args.mod,view)
        wiring(view,arm)
        fixtures(view,arm)
        if args.game and arm.endswith('control'):
            scopes(view,args.game,args.docs)
    print('4 offline arms passed. Source only.' if args.mod == CORE else
          '4 offline arms passed against assembled inputs. No engine execution.')


if __name__ == '__main__':
    main()
