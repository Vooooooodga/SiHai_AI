"""Read-only comparison with Stellaris 4.6.2 rules and exported script documentation.

No saves, launcher data or game launch. Symbol membership and selected event
declarations only. This does not resolve engine execution, timing or all scopes.
"""
import argparse
import re
from pathlib import Path
from check_loading import HEADER, TEXT
from check_save_surface import EVENT, blocks

ROOT = Path(__file__).resolve().parents[1] / 'mod' / 'sihai'
# One rule may use the same name repeatedly. Check literal keys, not line counts.
LITERAL = {
    'traits': ('has_trait',),
    'ship_sizes': ('is_ship_size',),
    'country_types': ('is_country_type',),
    'pop_jobs': ('job',),
    'traditions': ('has_tradition',),
    'technology': ('has_technology','has_tech_option','is_researching_technology','last_increased_tech'),
    'espionage_operation_types': ('has_espionage_type',),
    'ethics': ('has_ethic',),
    'leader_tiers': ('is_leader_tier',),
    'megastructures': ('is_megastructure_type',),
    'planet_classes': ('is_planet_class',),
    'starbase_modules': ('has_starbase_module','is_starbase_building_module'),
    'colony_types': ('has_designation', 'set_colony_type'),
    'strategic_resources': ('resource',),
    'policies': ('can_change_policy',),
    'governments/civics': ('has_valid_civic', 'has_origin'),
    'ascension_perks': ('has_ascension_perk',),
}
# Declared root types reviewed against common/on_actions/00_on_actions.txt
# and the matching stock events. This table does not test the engine callback.
ENTRY = {
    'on_pop_group_abducted': (480,'pop_group'),
    'on_leaving_system_fleet': (444,'fleet'),
    'on_system_controller_changed': (453,'system'),
    'on_system_lost': (452,'country'),
    'on_entering_system_fleet': (445,'fleet'),
    'on_fleet_destroyed_victim': (407,'country'),
    'on_post_communications_established_always_fire': (121,'country'),
    'on_ship_order': (401,'ship'),
    'on_ship_destroyed_perp': (404,'country'),
    'on_ship_destroyed_victim': (405,'country'),
    'on_ship_upgraded': (284,'ship'),
    'on_war_beginning': (487,'country'),
    'on_cloaking_deactivated': (511,'fleet'),
    'on_war_entered': (285,'country'),
    'on_war_exited': (281,'country'),
    'on_space_battle_lost': (223,'country'),
    'on_space_battle_won': (226,'country'),
    'on_resolution_failed': (177, 'country'),
    'on_resolution_passed': (178, 'country'),
    'on_resolution_vetoed': (399, 'country'),
    'on_join_federation': (400, 'country'),
    'on_leave_federation': (400, 'country'),
    'on_agreement_change_accepted': (138, 'agreement'),
    'on_district_queued': (60, 'carrier'),
    'on_building_queued': (61, 'carrier'),
    'on_district_unqueued': (394, 'carrier'),
    'on_district_complete': (395, 'carrier'),
    'on_tech_increased': (392, 'country'),
    'on_policy_changed': (170, 'country'),
    'on_spynetwork_formed': (17, 'country'),
    'on_operation_finished': (12, 'espionage_operation'),
    'on_operation_cancelled': (13, 'espionage_operation'),
    'on_new_country_selected': (389, 'country'),
    'on_yearly_pulse_country': (380, 'country'),
    'on_leader_hired': (381, 'leader'),
    'on_ship_built': (382, 'ship'),
    'on_system_survey': (384, 'country'),
    'on_leader_unassigned': (385, 'leader'),
    'on_building_starbase_outpost': (243, 'ship'),
    'on_colonization_started': (350, 'planet'),
    'on_colonized': (351, 'carrier'),
    'on_colony_transfer': (352, 'carrier'),
    'on_colony_ownerless': (352, 'carrier'),
    'on_colony_destroyed': (353, 'carrier'),
    'on_starbase_transfer': (354, 'ship'),
    'on_agenda_finished': (290, 'country'),
    'on_megastructure_build_start': (414, 'country'),
    'on_megastructure_upgrade_begin': (414, 'country'),
    'on_first_contact_started': (421,'first_contact'),
    'on_first_contact_finished': (422,'first_contact'),
    'on_country_attacked': (32, 'country'),
}
# Declaration and parameter names, not alternative engine commands.
FIELDS = set('''days limit modifier factor flag value id type resource trigger amount
is_triggered_only immediate hide_window who weight scopes which category option
namespace potential policy tags variable status name job base weights parameters
cooldown side localization years desc count task title picture trade_type scope
country disabled in_construction pre_triggers safety_buffer include_deprioritized_jobs
ship_size role desired_min desired_max'''.split())


def read(path):
    if not path.is_file() or path.is_symlink():
        raise ValueError('Expected a regular file: ' + path.name)
    return path.read_text(encoding='utf-8-sig')


def folder(path):
    if not path.is_dir() or path.is_symlink():
        raise ValueError('Expected an ordinary directory: ' + path.name)
    return '\n'.join(TEXT.sub(' ', read(f)) for f in sorted(path.glob('*.txt')))


def expect(condition, detail):
    if not condition:
        raise ValueError(detail)


def check_diplomacy(game,local,source,events,docs):
    """Guard literal staffing scope, vote sources and recall call sites only."""
    def compact(text):
        return ' '.join(TEXT.sub(' ', text).split())
    def definitions(kind):
        return {k:compact(b) for k,b,d in blocks(folder(local/kind)) if not d}
    effects = definitions('scripted_effects')
    triggers = definitions('scripted_triggers')
    records = {}
    for k,b,d in blocks(events):
        if d == 0 and k.endswith('_event'):
            match = re.search(r'\bid\s*=\s*sihaiwater\.(\d+)\b', b)
            if match:
                records[int(match[1])] = compact(b)
    raw = compact(source)
    stock = compact(read(game/'events'/'first_contact_dlc_situation_events.txt'))
    tasks = read(docs/'triggers.log')
    expect('unassign_leader = this' in stock and 'exists = envoy_location_country' in stock
           and 'task = improve_relations' in stock and 'has_envoy_cooldown - ' in tasks,
           'Review stock envoy interface')
    expect('sh_envoy_recall_allowed' not in triggers and 'unassign_leader =' not in raw
           and 'remove_envoys_to' not in raw and 'end_rivalry =' not in raw
           and not any(key in effects for key in ('sh_envoy28_consider','sh_flank40_consider',
                                                 'sh_envoy28_request','sh_flank40_request')),
           'Sihai must not take over native envoy assignments')
    for num,case in ((396,'sh_envoy28_case'),(484,'sh_flank40_case')):
        expect('remove_country_flag = '+case+'@from' in records[num]
               and 'country_event =' not in records[num] and 'random_list =' not in records[num],
               'Old queued envoy hearings must only close the pending case')
    expect(raw.count('sh_envoy28_notify = yes') == 1 and 'sh_envoy28_notify = yes' in records[397]
           and 'has_envoy_task = { task = none }' in records[397]
           and 'is_improving_relations_with = from' in records[397], 'Review player notice')
    expect('position_on_last_resolution = support' in compact(read(game/'events'/'galactic_community_events.txt'))
           and 'position_on_last_resolution = oppose' in compact(read(game/'events'/'biogenesis_origin_events.txt'))
           and {i for i,b in records.items() if 'sh_floor28_observe = yes' in b} == {177,178}
           and 'from = { remove_country_flag = sh_senate_support' in records[399]
           and 'from = { remove_country_flag = sh_ally_seen' in records[400],
           'Verify resolution and federation observations')
    expect('sh_office28_assembly' in records[136] and 'sh_office28_contract' in records[138]
           and all('sh_office28_review' in records[i] for i in (136,138)), 'Review project credit')
    expect('NOT = { has_country_flag = sh_late_existing28@from }' in records[191]
           and 'has_country_flag = sh_missed_grant@from' in records[191]
           and 'sh_end_unilateral' not in records[192], 'Review late access withdrawal')
    print('Envoy: one scoped unassignment, identity/task guards, two follow-ups. Vote and late access declarations checked.')


def check_security(base,local,source):
    """Review literal declarations. No test of AI selection, execution, or timing."""
    triggers = {k:b for k,b,d in blocks(folder(local/'scripted_triggers')) if d == 0}
    attribution = {'opinion_caught_spying','opinion_smear_campaign_caught'}
    for name in ('sh_attribution','sh_sensitive_link'):
        records = set(re.findall(r'\bmodifier\s*=\s*(\w+)',triggers[name]))
        # Only direct observations identify an attacker. The inlined no-reentry
        # conditions additionally protect sensitive links against known exposure.
        expected = attribution if name == 'sh_attribution' else attribution | {
            'opinion_exposed_espionage', 'opinion_blackmailed_espionage'}
        expect(records == expected and all(
            ('has_opinion_modifier = { who = $PEER$ modifier = '+key+' }') in ' '.join(triggers[name].split())
            for key in expected), 'Review attribution in '+name)
    expect('sh_own_exposure = { PEER = $PEER$ }' in triggers['sh_no_reentry']
           and 'modifier = opinion_exposed_espionage' in triggers['sh_own_exposure']
           and 'modifier = opinion_blackmailed_espionage' in triggers['sh_no_reentry']
           and all('has_country_flag = sh_burned@$PEER$' in triggers[key] for key in ('sh_no_reentry','sh_sensitive_link')),
           'Sensitive-link protection must match the exposure and no-reentry checks')
    opinions = set(HEADER.findall(folder(base/'opinion_modifiers')))
    used = set(re.findall(r'\bmodifier\s*=\s*(opinion_\w+)\b',source))
    expect(attribution <= used <= opinions,'Review opinion modifiers ' + str(sorted(used-opinions)))
    expect('espionage_operation_targeted_by' not in source, 'Private target marker used')
    print('Stock opinions referenced:',len(used),'direct sources:',', '.join(sorted(attribution)))

    network = folder(local/'ai_espionage'/'spynetworks')
    policy = folder(local/'ai_espionage'/'operations')
    policies = set(HEADER.findall(policy))
    references = set(re.findall(r'\boperation_policy\s*=\s*(\w+)',network))
    expect(references == policies == {'sihai_collect'},'Review operation selection')
    selected = ' '.join(network.split())
    expect('has_country_flag = sh_watch sh_watch_budget = yes sh_mission_priority = yes' in selected
           and 'any_relation = { root = { has_country_flag = sh_case@prev } sh_pressure = yes' in selected
           and 'sh_probe62_mandate = { PEER = prev }' in selected
           and 'sh_probe62_pause = { PEER = prev } sh_trend_fresh = { PEER = prev INTEL = relative_fleet }' in selected
           and 'target = { is_same_value = prevprevprev } sh_probe28_station = yes' in selected
           and 'sh_network_case = yes owner = { sh_probe62_mandate = { PEER = prev.target } } '
               'OR = { sh_probe28_station = yes AND = { NOT = { exists = leader } owner = { NOT = { '
               'any_envoy = { has_envoy_task = { task = spy_network target = prevprev.target }' in selected,
           'Review inquiry target, live mandate and in-transit envoy')
    expect(re.search(r'\bsh_ready_operation\s*=\s*yes\b',policy) and
           re.search(r'\bsh_network_case\s*=\s*yes\b',network) and
           'sh_ready_operation = yes sh_grant28_route = { SELF = root.owner } weight = 10' in ' '.join(policy.split()) and
           'sh_listen28_close' in triggers['sh_ready_operation'], 'Review investigation links')
    stock = {k:b for k,b,d in blocks(folder(base/'espionage_operation_types')) if not d}
    gather = stock['operation_gather_information']
    for field,number in [('spy_power_cost',10),('influence',20),('energy',4)]:
        expect(re.search(r'\b' + field + r'\s*=\s*' + str(number) + r'\b',gather),'Review action price ' + field)
    level = {k:b for k,b,d in blocks(folder(base/'intel_levels')) if not d}['level_3']
    military = {k:b for k,b,d in blocks(folder(base/'intel_categories')) if not d}['military']
    levels = [b for k,b,d in blocks(military) if not d and k=='intel_level']
    expect('intel = { 30 39 }' in ' '.join(level.split()) and re.search(r'military\s*=\s*1\b',level)
           and 'relative_fleet' in levels[1],'Review military observation threshold')
    print('Gather base influence 20, energy upkeep 4, infiltration 10. Military tier 1 at intel 30.')

    techs = {k:b for k,b,d in blocks(folder(base/'technology')) if not d}
    for tech in ('tech_encryption_1','tech_encryption_2','tech_encryption_3'):
        body = ' '.join(techs[tech].split())
        expect('category = { computing }' in body and 'intel_encryption_add' in body,
               'Review computing category ' + tech)
    stock_policies = read(base/'policies'/'00_policies.txt')
    physics = stock_policies.split('physics_research_policy = {',1)[1].split('society_research_policy = {',1)[0]
    expect('ap_technological_ascendancy' in physics and 'name = "research_policy_computing"' in physics and
           'category_computing_draw_chance_mult' in physics and
           'category_computing_research_speed_mult' in physics, 'Review physics specialization')
    print('Stock physics specialization and three computing technologies located.')


def check_naval(base, local, events, links, ids, docs):
    """Check actual component keys including size templates and the trip from ship to country."""
    for hook, num, scope in [
            ('on_ship_built',188,'ship'), ('on_ship_built',283,'ship'),
            ('on_ship_upgraded',189,'ship'), ('on_ship_destroyed_victim',186,'country'),
            ('on_ship_destroyed_victim',280,'country'), ('on_ship_destroyed_victim',7103,'country'),
            ('on_war_beginning',16603,'country'), ('on_war_entered',16603,'country'),
            ('on_war_entered',20901,'country'), ('on_ship_destroyed_victim',489,'country'),
            ('on_ship_built',490,'ship'),
            ('on_war_exited',128,'country'),
            ('on_war_entered',8,'country'), ('on_space_battle_lost',227,'country')]:
        name = 'sihaiwater.' + str(num)
        expect((hook,name) in links and ids[name] == scope + '_event','Review ' + name)
    def compact(text):
        return ' '.join(TEXT.sub(' ', text).split())
    def data(category,domain):
        return compact(read(local/category/('sihai_'+domain+'.txt')))
    arsenal = data('scripted_triggers','arsenal')
    sizes = set(re.findall(r'has_component = ([A-Z]+)_\$PART\$', arsenal))
    expect(sizes == {'SMALL','MEDIUM','LARGE'}, 'Review component template')
    families = set(re.findall(r'sh_has_sizes = \{ PART = (\w+) \}', arsenal))
    used = {size+'_'+part for part in families for size in sizes}
    used |= set(re.findall(r'has_component = ([A-Z_0-9]+)(?![\w$])',arsenal))
    keys = set()
    for file in sorted((base/'component_templates').glob('*.txt')):
        raw = re.sub(r'(?m)#.*$', '', read(file))
        keys.update(re.findall(r'\bkey\s*=\s*"?(\w+)"?', raw))
    expect(families and used <= keys, 'Review component keys ' + str(sorted(used-keys)))
    preferences = set(re.findall(r'set_country_flag\s*=\s*(preferred_(?:weapon|defense)_\w+)',folder(base/'policies')))
    actions = data('scripted_effects','arsenal')
    checks = data('scripted_triggers','service')
    service = data('scripted_effects','service')
    adopted = set(re.findall(r'sh_adapt_ship = \{ [^{}]*? CURRENT = (\w+) ',actions))
    expect(len(adopted)==6 and adopted <= preferences, 'Review ship policies')
    for policy in adopted:
        expect('has_country_flag = sh_service28_'+policy+' has_country_flag = '+policy in checks
               and 'sh_service28_review = { CURRENT = '+policy+' }' in compact(events)
               and 'remove_country_flag = sh_service28_for_'+policy+'@$PEER$' in service
               and actions.count('has_country_flag = sh_service28_for_'+policy+'@from') == 3
               and all(actions.count('modifier = { factor = '+factor+' is_difficulty > 4 has_country_flag = sh_service'+mark+
                                     '@from has_country_flag = sh_service28_for_'+policy+'@from }') == 1
                       for factor,mark in [('1.12','28_good'),('0.82','28_bad'),('0.55','39_repeat')]),
               'Review ship evidence for '+policy)
    expect('fromfrom = { has_ship_flag = sh_service28_sample@root }' in checks
           and 'has_war_flag = sh_service28_war@root sh_campaign_opposed = yes' in checks
           and 'has_country_flag = sh_service28_peer@from' in checks
           and 'has_country_flag = sh_service28_hit@from has_country_flag = sh_service28_lost@from' in service
           and service.count('country_event =') == 1
           and 'id = sihaiwater.406 days = 30 scopes = { from = from }' in service, 'Review combat attribution')
    refit = data('scripted_triggers','refit')
    orders = set(re.findall(r'has_fleet_order = (\w+)',refit))
    details = re.search(r'(?m)^has_fleet_order - (.+)$',read(docs/'triggers.log'))
    expect(details and orders and orders <= set(details[1].split()),'Review fleet orders')
    records = compact(read(ROOT/'events'/'sihai_refit.txt'))
    expect('flag = sh_refit28_target@root.owner days = 160' in records
           and 'has_ship_flag = sh_refit28_target@root.owner' in records
           and 'is_leased = no is_alliance_fleet = no' in refit
           and 'flag = sh_refit28_watch days = 160' in records, 'Review postwar ship selection')
    print('Naval references:',len(used),'component keys,',len(adopted),'preferences,',len(orders),'fleet orders, 9 extra callback links')


def check_aid(base,local,docs,events,effects,triggers,links,ids):
    """Check contracts and exclusivity of declarations, without executing them."""
    def need(body,*terms):
        for term in terms:
            expect(term in body,'Review allied response: '+term)
    def sequence(body,*terms):
        i=0
        for term in terms:
            expect(term in body[i:],'Review response order: '+term)
            i=body.index(term,i)+len(term)
    def unique(key,numbers):
        return sorted(n for n,b in events.items() if key in b)==numbers
    for name,number in [('leaving_system_fleet',444),('entering_system_fleet',445),
                       ('entering_battle',446),('leave_federation',447),('new_country_selected',448),
                       ('war_exited',448),('sign_defensive_pact',449),('fleet_destroyed_victim',450),
                       ('fleet_destroyed_victim',6102)]:
        event='sihaiwater.'+str(number)
        expect(('on_'+name,event) in links and ids[event]==('fleet_event' if number in (444,445)
               else 'country_event'),'Review aid callback '+name)
    require_scope=read(base/'on_actions'/'00_on_actions.txt')
    expect(re.search(r'(?im)^# FROM = system\s*^# FROMFROM = country \(new owner\)\s*^# this = country \(previous owner\)\s*^on_system_lost\s*=',require_scope)
           and re.search(r'(?im)^# THIS = System:.*\n# FROM = Country: New controller of the system\s*^# FROMFROM = Country: Old controller of the system\s*^on_system_controller_changed\s*=',require_scope)
           and re.search(r'\bsystem_event\s*=\s*\{\s*id\s*=\s*grand_archive\.4550\b',TEXT.sub(' ',read(base.parent/'events'/'grand_archive_events.txt')))
           and 'has_star_flag = sh_sol_site@root' in events[452]
           and 'has_star_flag = sh_sol_site@fromfrom' in events[453]
           and all('sh_aid28_site_end = yes' in events[n] for n in (452,453)),
           'Review system loss and old controller')

    for hook in ('on_entering_system_fleet','on_leaving_system_fleet'):
        expect(re.search(r'(?m)^# Scope = Fleet\s*^# From = System\s*^'+hook+r'\s*=',require_scope),
               'Unexpected system travel callback '+hook)
    expect(re.search(r'fromfromfrom\s*=\s*from\b',TEXT.sub(' ',read(base.parent/'events'/'nomads_arkship_events.txt'))),
           'Review third explicit argument syntax')
    need(read(docs/'triggers.log'),'as perceived by the given country','safety_buffer = yes value > 5000')
    need(events[216],'flag = sh_aid28_seed days = 9','is_leased = no is_alliance_fleet = no',
         'sihaiwater.441 days = 5 scopes = { from = from fromfrom = fromfrom.solar_system }')
    need(triggers['sh_aid28_candidate'],'has_defensive_pact = root','is_in_federation_with = root',
         'sh_sol_case@root','sh_sol_defence = yes','is_war_participant = { who = prev side = defenders }')
    need(triggers['sh_aid28_channel'],'sh_aid28_ticket@from','sh_aid28_delivery','sh_aid28_open',
         'sh_aid28_invited@root','sh_sol_attacker@fromfromfrom','sh_sol_site@from','is_owned_by = from',
         'is_in_sensor_range_of_country = from is_in_sensor_range_of_country = root','sh_sol_case@from',
         'who = from side = defenders','who = root side = defenders','who = fromfromfrom side = attackers',
         'sh_aid28_sender@from','sh_aid28_origin','sh_aid28_single_front = { ENEMY = fromfromfrom }')
    # The responder may oppose this invader in another war without the
    # requester. Count either direction, not all of the responder's wars.
    expect(triggers['sh_aid28_single_front'] == (
        'count_war = { count = 1 limit = { OR = { '
        'AND = { is_war_participant = { who = prev side = defenders } '
        'is_war_participant = { who = $ENEMY$ side = attackers } } '
        'AND = { is_war_participant = { who = prev side = attackers } '
        'is_war_participant = { who = $ENEMY$ side = defenders } } } } }'),
        'Review opposing wars from the responder scope')
    for key in ('sh_aid28_candidate','sh_aid28_public','sh_aid28_offer','sh_aid28_player'):
        expect(not re.search(r'has_resource|fleet_power|owned_fleet|can_access_system|resource_income_compare',
                             triggers[key]),'Review private readiness read in '+key)
    need(events[441],'sh_aid28_home = yes','random_relation = { limit = { sh_aid28_candidate = yes }',
         'sh_aid28_asked@prev days = 1080','sh_aid28_proven@prev','sh_aid28_open days = 114',
         'sihaiwater.442 days = 3 scopes = { from = root fromfrom = fromfrom fromfromfrom = from }',
         'sihaiwater.443 days = 6 scopes = { from = root fromfrom = fromfrom fromfromfrom = from }')
    need(triggers['sh_aid28_public'],'OR = { is_difficulty > 3 has_country_flag = sh_d35_ready }')
    need(triggers['sh_aid28_own_loss'],'sh_player28_peer = yes','sh_aid28_available = yes',
         'is_owned_by = root is_controlled_by = root','is_mobile = yes','is_leased = no',
         'is_in_sensor_range_of_country = root','count_war = { count = 1 limit = { sh_sol_defence = yes } }')
    need(events[450],'sh_aid28_own_loss = yes','sh_aid28_public = yes','flag = sh_sol_lock days = 540',
         'sihaiwater.451 days = 3 scopes = { from = prev fromfrom = fromfrom.solar_system fromfromfrom = from }')
    expect('sihaiwater.443' not in events[450] and 'sh_aid28_ticket' not in events[450],
           'Review unsolicited aid request')
    for n,names in [(442,['SKIP','TRY','MUTE']),(451,['PASS','SEND','OFF'])]:
        need(events[n],'sh_aid28_available = yes','flag = sh_aid28_mail days = 360',
             'flag = sh_aid28_letter@from days = 15','sh_player28 = no')
        options=[b.strip() for k,b,d in blocks(events[n]) if k=='option' and not d]
        expect(len(options)==3 and options[0]=='name = SIHAI_AID_'+names[0]+' default_hide_option = yes'
               and options[1].startswith('name = SIHAI_AID_'+names[1]+' ')
               and options[2].startswith('name = SIHAI_AID_'+names[2]+' '),'Review voluntary aid')
        need(options[2],'set_country_flag = sh_aid28_quiet')
        expect('country_event =' not in options[2] and 'sh_aid28_accept' not in options[2]
               and 'sh_sortie28_send' not in events[n], 'Review player control')
        if n==451:
            need(options[1],'sh_aid28_offer = yes','sh_aid28_sender@root days = 114',
                 'sihaiwater.443 days = 6 scopes = { from = root fromfrom = fromfrom fromfromfrom = fromfromfrom }')
        else:
            need(options[1],'sh_aid28_player = yes','sh_aid28_accept = yes','localization = SIHAI_AID_ACK')
    expect(unique('sh_sortie28_send = yes',[443]) and unique('sh_aid28_recognise =',[446])
           and events[443].count('random_owned_fleet =') == events[443].count('sh_sortie28_send = yes') == 1
           and all('sh_sortie28_send = yes' not in body for body in effects.values()),
           'Review extra movement or opinion callers')
    # Both inboxes lock before scheduling. Even the longest 100-day pair
    # of identity flags, accepted within 24 days, expires before day 125.
    for n in (441,451):
        need(events[n],'limit = { NOT = { has_country_flag = sh_aid28_cool } sh_aid28_outstanding = no } '
             'set_timed_country_flag = { flag = sh_aid28_cool days = 125 } '
             'set_timed_country_flag = { flag = sh_aid28_delivery days = 24 } '
             'set_timed_country_flag = { flag = sh_aid28_ticket@root days = 24 }')
    expect(unique('sh_aid28_accept = yes',[442])
           and [key for key,body in effects.items() if 'sh_aid28_accept = yes' in body] == ['sh_sortie28_send']
           and all('remove_country_flag = sh_aid28_cool' not in body and 'remove_country_flag = sh_sortie28_rest' not in body
                   for group in (events,effects) for body in group.values()),
           'Review aid consent, inbox and fleet observation cooldowns')
    need(triggers['sh_sortie28_ready'],'sh_028_active = yes','sh_sortie28_slot = yes','is_difficulty > 3',
         'has_country_flag = sh_sortie28_rest','sh_exhausted = yes','sh_war_load = yes','sh_rationing = yes',
         'resource_income_compare = { resource = energy value > 3 }','has_ground_combat = yes')
    expect(triggers['sh_sortie28_slot']==triggers['sh_executive_room'].replace('has_country_flag = sh_joint_reserve ',''),
           'Any other exception to the action budget needs review')
    need(triggers['sh_sortie28_target'],'is_in_sensor_range_of_country = root','is_owned_by = from',
         'is_controlled_by = from','has_access_fleet = root','is_cloaked = no')
    need(triggers['sh_sortie28_available'],'is_owned_by = root is_controlled_by = root',
         'is_ship_class = shipclass_military','is_alliance_fleet = no is_leased = no','is_mobile = yes',
         'is_fleet_idle = yes has_auto_move_target = no','is_in_combat = no','is_being_repaired = no')
    need(triggers['sh_sortie28_fleet'],'sh_sortie28_available = yes','fleet_power > 1000',
         'has_hyperlane_to = fromfrom','is_capital_system = no',
         'hostile_military_power = { who = root safety_buffer = yes value < prev.trigger:fleet_power }')
    need(triggers['sh_sortie28_reserve'],'any_owned_fleet','NOT = { is_same_value = prevprev }',
         'fleet_power > 750','fleet_power >= prevprev.trigger:fleet_power','is_owned_by = root')
    sequence(events[443],'sh_028_active = yes','sh_aid28_channel = yes','sh_sortie28_ready = yes',
             'fromfrom = { sh_sortie28_target = yes }','random_owned_fleet','sh_sortie28_fleet = yes',
             'sh_sortie28_reserve = yes','can_access_system = fromfrom','sh_sortie39_flank = yes','sh_aid46_capital = yes','random_list','sh_sortie28_send = yes')
    sequence(events[443],'sh_aid75_scan = yes','random_owned_fleet','sh_sortie28_fleet = yes',
             'sh_aid75_spare = yes','sh_sortie28_reserve = yes','sh_sortie28_send = yes',
             'clear_variable = sh_aid75_first','clear_variable = sh_aid75_second')
    need(triggers['sh_aid75_rear'],'sh_role44_hold = no','has_hyperlane_to = root.capital_scope.solar_system')
    need(triggers['sh_aid75_spare'],'sh_aid75_second value >= prev.trigger:fleet_power',
         'sh_aid75_first value >= prev.trigger:fleet_power')
    need(effects['sh_aid75_scan'],'every_owned_fleet','which = sh_aid75_second value = sh_aid75_first',
         'which = sh_aid75_first value = prev.trigger:fleet_power')
    sequence(effects['sh_sortie28_send'],'sh_aid28_accept = yes',
             'sh_sortie28_rest days = 720','sh_sortie28_live days = 100','sh_sortie28_sent@owner days = 100',
             'sh_sortie28_origin@prev','sh_sortie28_dest@prev')
    sequence(events[444],'remove_fleet_flag = sh_sortie28_depart','sh_sortie28_origin@root',
             'sh_sortie28_sent@owner','sh_sortie28_live','flag = sh_sortie28_crossed days = 100')
    sequence(events[445],'sh_sortie28_crossed sh_aid28_path = yes','flag = sh_sortie28_arrived@owner',
             'remove_fleet_flag = sh_sortie28_crossed','remove_fleet_flag = sh_sortie28_depart')
    need(triggers['sh_aid28_path'],'sh_sortie28_dest@root','sh_sol_site@owner','sh_sol_case@prev',
         'sh_aid28_try@root.owner','sh_aid28_watch@from.owner','is_in_sensor_range_of_country = from.owner',
         'owner = { sh_028_active = yes sh_speaker = yes','sh_sol_attacker@prev',
         'root.owner = { has_country_flag = sh_aid28_against@prev has_communications = prev '
         'is_at_war_with = prev sh_aid28_single_front = { ENEMY = prevprev } }')
    need(events[446],'sh_aid46_player_pair = yes','sh_aid46_notify = { ALLY = root }','sh_aid46_notify = { ALLY = from }','sh_sol_visible_pair = yes','ALLY = root ENEMY = from FLEET = fromfrom',
         'ALLY = from ENEMY = root FLEET = fromfromfrom')
    need(triggers['sh_aid28_evidence'],'sh_aid28_try@$ALLY$','sh_sol_engagement = { ALLY = $ALLY$ ENEMY = $ENEMY$ }',
         'sh_aid28_pledged','sh_aid28_watch@prev','sh_sortie28_arrived@owner','sh_aid28_human@$ALLY$')
    sequence(effects['sh_aid28_recognise'],'remove_country_flag = sh_aid28_open',
             'flag = sh_aid28_proven@$ALLY$ days = 1800','NOT = { has_opinion_modifier',
             'add_opinion_modifier = { who = $ALLY$ modifier = sihai_opinion_aid_seen }')
    expect(sum(s.count('add_opinion_modifier = { who = $ALLY$ modifier = sihai_opinion_aid_seen }')
               for s in effects.values())==1 and 'sh_aid28_stop = yes' in effects['sh_cancel_session']
           and 'sh_aid28_disconnect' in effects['sh_sol_clear_peer'], 'Review interruption or repeated credit')
    need(triggers['sh_aid58_bound'],'has_country_flag = sh_relief50_bound','has_country_flag = sh_posture42_relief',
         'has_country_flag = sh_observe50','sh_028_active = yes')
    for event,stage in [(444,'departure'),(445,'arrival')]:
        sequence(events[event],'sh_aid58_bound = yes','sh_outcome50 = { KIND = relief_'+stage+' }',
                 'sh_aid58_transit_lost = yes')
    sequence(effects['sh_aid58_transit_lost'],'sh_sortie28_sent@owner','sh_sortie28_live','sh_aid28_pledged',
             'sh_aid58_bound = yes','KIND = relief_unconfirmed','sh_aid58_release = yes')
    def pledge(days):
        return (f'set_timed_country_flag = {{ flag = sh_aid28_pledged days = {days} }} '
                f'set_timed_country_flag = {{ flag = sh_aid28_watch@from days = {days} }} '
                f'set_timed_country_flag = {{ flag = sh_aid28_against@fromfromfrom days = {days} }} '
                f'from = {{ set_timed_country_flag = {{ flag = sh_aid28_try@root days = {days} }} }}')
    need(effects['sh_aid28_accept'],'if = { limit = { has_country_flag = sh_call44_wait } '
         +pledge(92)+' } else = { '+pledge(100)+' }')
    for flag in ('sh_aid28_watch@','sh_aid28_against@','sh_aid28_pledged','sh_aid28_try@',
                 'sh_aid28_cool','sh_aid28_ticket@','sh_aid28_delivery','sh_sortie28_live'):
        writer = re.compile(r'\bset_(?:timed_)?country_flag = (?:\{ flag = )?'+re.escape(flag))
        expect(sum(len(writer.findall(body)) for group in (events,effects) for body in group.values()) == 2,
               'Review extra aid invitation or commitment writer for '+flag)
    need(effects['sh_aid28_site_end'],'sh_aid28_invited@prev','sh_aid28_try@prev','sh_aid58_release = yes')
    for path in ('sh_aid28_evidence','sh_aid46_help_seen'):
        need(triggers[path],'sh_sortie28_sent@owner','sh_sortie28_arrived@owner','sh_sortie28_dest@prev',
             'has_country_flag = sh_aid28_watch@prev',
             'has_country_flag = sh_aid28_against@$ENEMY$ has_communications = $ENEMY$ '
             'is_at_war_with = $ENEMY$ sh_aid28_single_front = { ENEMY = $ENEMY$ }')
    need(triggers['sh_aid46_help_seen'],'$ALLY$ = { sh_028_active = yes sh_speaker = yes')
    for ally,enemy,wing in (('root','from','fromfrom'),('from','root','fromfromfrom')):
        for gate,receipt in (('sh_aid28_evidence','sh_aid28_recognise'),('sh_aid46_help_seen','sh_aid46_notify')):
            need(events[446],f'limit = {{ {gate} = {{ ALLY = {ally} ENEMY = {enemy} FLEET = {wing} }} }} '
                 f'{receipt} = {{ ALLY = {ally} }}')
    expect(effects['sh_aid58_release'].strip() == 'remove_country_flag = sh_aid28_pledged remove_country_flag = sh_sortie28_live remove_country_flag = sh_relief50_bound',
           'Ending an inconclusive watch must retain cooldowns and reputation')
    print('Allied requests: two voluntary letters, one AI watch, departure, first transit and witnessed combat declarations checked')


def check_concealment(base, events, effects, triggers):
    """Static boundaries for the observer, the acting country and the broker."""
    def need(body,*terms):
        expect(all(x in body for x in terms), 'Review concealment: '+str([x for x in terms if x not in body]))
    need(events[125], 'sh_mask45_review = yes')
    need(triggers['sh_mask45_contact'], 'has_communications = prev', 'sh_trend_fresh = { PEER = prev INTEL = relative_fleet }')
    need(triggers['sh_mask45_actor'],'sh_028_active = yes','is_at_war = no',
         'civic_hive_devouring_swarm','civic_machine_terminator','civic_fanatic_purifiers','ap_become_the_crisis')
    need(effects['sh_mask45_review'],'sh_mask45_funded = yes sh_yard_alternative = yes sh194_naval_first = no',
         'flag = sh_mask45_buffer days = 120',
         'flag = sh_mask45_low days = 330','sh_veil45_candidate = yes',
         'id = sihaiwater.510 days = 322 scopes = { from = prev }')
    need(events[510], 'sh_executive_room = yes','has_first_contact_dlc = yes',
         'has_technology = tech_cloaking_1','sh_mask45_pressure = yes',
         'has_fleet_flag = sh_veil45_candidate@root','sh_veil45_candidate = yes',
         'set_cloaking_active = yes','is_cloaked = yes',
         'option = research_policy_field_manipulation cooldown = yes')
    need(events[511], 'remove_fleet_flag = sh_veil45_candidate@owner')
    need(triggers['sh_veil45_candidate'],'sh_sortie28_available = yes','has_cloaking_strength > 0',
         'is_designable = yes','is_owned_by = root','is_controlled_by = root')
    need(triggers['sh_veil45_science'],'has_ascension_perk = ap_technological_ascendancy',
         'can_change_policy = physics_research_policy','can_set_policy = { policy = physics_research_policy')
    need(effects['sh_break_contact'],'sh_mask45_clear = yes','sh_tip45_cancel')
    need(effects['sh_reopen'],'sh_mask45_clear = yes')
    observed = ' '.join(v for k,v in triggers.items() if k.startswith('sh_fog45_'))
    need(observed,'has_stale_intel','sh_use_fleet_prior = yes','sh_role44_verify = yes')
    expect(not re.search(r'sh_(mask45|veil45|withheld|reneged)', observed),
           'Observer must not inspect private preparation')
    for k in ('sh_mask45_review','sh_tip45_result'):
        expect(not re.search(r'\b(?:create_message|add_intel|add_resource|give_technology|declare_war)\s*=',effects[k]),k)
    need(effects['sh_tip45_result'],'sh_tip45_supplier@$SOURCE$','sh_tip45_broker@prev',
         'sh_tip45_$RESULT$@prev days = 1800')
    need(events[5],'sh_tip45_result = { SOURCE = from RESULT = unproductive }')
    for k in ('sh_echo','sh_mineral28_retract'):
        need(effects[k],'sh_tip45_result = { SOURCE = root RESULT = useful }')
    stock = (base/'on_actions'/'00_on_actions.txt').read_text(encoding='utf-8-sig')
    expect(re.search(r'(?m)^# This = Fleet\s*^on_cloaking_deactivated\s*=',stock),
           'Review deactivation callback owner')
    print('Preparation, cloaking, private information and referral checks passed.')


def check_actor_roles(events, effects, triggers):
    """Direct role assignments and observed limits, not an AI simulation."""
    selectors = ('sh_offer_warning', 'sh_pass_bulletin', 'sh_dispatch28_ask')
    for key in selectors:
        body = effects[key]
        expect('root = { sh_role44_stake = { PEER = prev } }' in body,
               'Recipient preferences must belong to sender in ' + key)
        if key != 'sh_dispatch28_ask':
            expect('root = { sh_role44_disclose = { PEER = prev } }' in body,
                   'Missing source disclosure test in ' + key)
    for role in ('restrict','verify','outreach','hold','stake'):
        text = triggers['sh_role44_' + role]
        expect('sh_028_active = yes' in text and 'has_valid_civic =' in text
               and not re.search(r'\b(?:root|from|prev|fromfrom)\b', text),
               'Review local identity test ' + role)
    checks = [
        (202, 'sh_role44_verify = yes', 'sh_pass_bulletin = yes'),
        (204, 'sh_role44_stake = { PEER = fromfrom }', 'sh_ask_origin = yes'),
        (205, 'NOT = { sh_role44_disclose = { PEER = from } }', 'sh_crisis_here = yes'),
        (417, 'sh_role44_restrict = yes', 'sh_dispatch28_may_answer = yes'),
        (441, 'root = { sh_role44_stake = { PEER = prev } }', 'sh_aid28_candidate = yes'),
        (443, 'root = { sh_role44_stake = { PEER = from } }', 'sh_sortie28_send = yes'),
    ]
    for number, role, operation in checks:
        expect(role in events[number] and operation in events[number],
               'Review actor or counterpart in event ' + str(number))
    expect('NOT = { AND = { is_difficulty > 4 sh_role44_verify = yes } }'
           in triggers['sh_dispatch28_authorized'], 'Review higher-tier corroboration')
    expect('fleet_power > 750 fleet_power >= prevprev.trigger:fleet_power' in triggers['sh_sortie28_reserve'],
           'Every responder must retain another fleet of at least equal power')
    expect('sh_role44_hold = yes' in triggers['sh_aid46_capital'] and
           'is_in_sensor_range_of_country = root' in triggers['sh_aid46_capital'],
           'Review home-first capital defence')
    expect('sh_role44_' not in events[408] + events[442], 'Human choice must stay voluntary')
    print('Role checks: warning, relay, inquiry, witness, aid, reserve and human options.')


def check_inquiry(events, effects, triggers):
    """Read the actual owner, reply and timer declarations. No game simulation."""
    def duration(body, name):
        values=re.findall(r'\bflag = '+re.escape(name)+r' days = (\d+) }',body)
        expect(len(values)==1,'Ambiguous flag duration '+name)
        return int(values[0])

    def delays(body, number):
        return [int(v) for v in re.findall(r'\bid = sihaiwater\.'+str(number)+r' days = (\d+)\b',body)]

    def has(body,*parts):
        return all(s in body for s in parts)

    accept=effects['sh_accept']
    echo=effects['sh_echo']
    offer=effects['sh_pledge28_offer']
    for n in (3,6):
        expect('sh_consider_supply = yes if = { limit = { NOT = { has_country_flag = sh_inquiry28_pause } } sh_inquiry28_external = yes }' in events[n], 'Supply pause lost')
    expect('sh_inquiry28_screen = yes } if = { limit = { NOT = { has_country_flag = sh_inquiry28_pause } } sh_inquiry28_compare = yes }' in effects['sh_consider_supply'], 'Shortfall before comparison')
    expect('sh_consider = yes if = { limit = { has_country_flag = sh_commit } sh_open_partnership = yes sh_strategy_spend = yes }' in effects['sh_update_action'], 'Commit before scheduling and spending')
    stance=triggers['sh_cooperate']
    monthly=events[6]
    expect(duration(monthly,'sh_short')==duration(monthly,'sh_confirmed_short')==44
           and monthly.index('remove_country_flag = sh_confirmed_short')
           < monthly.index('flag = sh_confirmed_short days')
           < monthly.index('remove_country_flag = sh_short')
           < monthly.index('flag = sh_short days')
           < monthly.index('sh_consider_supply = yes'), 'Review continuous mineral readings')
    expect('has_country_flag = sh_confirmed_short has_country_flag = sh_rx_attempt '
           'NOT = { has_country_flag = sh_due } has_country_flag = sh_helped@root '
           'has_commercial_pact = root OR = { is_difficulty < 2 has_country_flag = sh_followed@root }' in stance
           and has(accept,'remove_country_flag = sh_rx_attempt','flag = sh_due days = 110')
           and echo.index('remove_country_flag = sh_due') < echo.index('sh_update_action = yes'),
           'Current confirmation required independently of old correspondence')
    expect(events[4].count('sh_pledge28_offer = yes')==1
           and events[4].index('sh_pledge28_offer = yes') < events[4].index('sh_ask29_inbox = yes')
           < events[4].index('sh_accept = { KIND = sh_spare }') < events[4].index('flag = sh_pledge28_received@root')
           and all('sh_pledge28_offer' not in events[n] for n in (311,312,313))
           and all('sh_debit' not in events[n] for n in (311,312,313,15,416))
           and has(events[5],'has_country_flag = sh_pledge28_received@from',
                   'has_country_flag = sh_rx_open@from','has_country_flag = sh_due',
                   'NOT = { has_country_flag = sh_mineral28_report }','sh_debit = { PEER = from }')
           and 'sh_pledge28_sent@from' not in events[5],
           'Only an explicit AI undertaking can count as a missed check-in')
    expect(events[4].count('sh_answer86_delivered = yes')==2
           and has(events[4],'sh_accept = { KIND = sh_spare } sh_answer86_delivered = yes',
                   'sh_accept = { KIND = sh_tight } sh_answer86_delivered = yes sh_introduce = yes',
                   'sh_accept = { KIND = sh_tight } set_timed_country_flag = { flag = sh_withheld@from days = 360 } } else = { sh_ask29_lapse = yes }')
           and 'remove_country_flag = sh_withheld@from' not in events[4]
           and 'remove_country_flag = sh_reneged@from' not in events[4]
           and has(effects['sh_answer86_delivered'],'remove_country_flag = sh_withheld@from',
                   'remove_country_flag = sh_reneged@from')
           and not any(s in effects['sh_ask29_lapse'] for s in ('sh_withheld','sh_reneged','sh_answer86_delivered','set_timed_country_flag','change_variable')),
           'Do not score an undelivered answer as deception or repair')
    for key in ('sent','received','retry'):
        stamp='sh_pledge28_'+key+'@$PEER$'
        expect('remove_country_flag = '+stamp in effects['sh_break_contact']
               and 'has_country_flag = '+stamp in triggers['sh_contact_memory'],
               'Review contact interruption '+key)
    expect(delays(accept,5)==[90] and delays(events[4],15)==[65] and delays(events[15],416)==[12]
           and not delays(events[416],416)
           and has(events[416],'sh_pledge28_sent@from','sh_pledge28_retry@from',
                   'sh_pledge28_channel = yes','sh_free = yes','sh_ask29_ticket = yes',
                   'sh_pledge28_received@root')
           and has(triggers['sh_ask29_ticket'],'sh_due','sh_spare','sh_source@root','sh_report')
           and duration(offer,'sh_pledge28_sent@from')>65+12
           and duration(events[15],'sh_pledge28_retry@from')>12
           and duration(events[4],'sh_pledge28_received@root')>90
           and duration(effects['sh_pledge28_reply'],'sh_rx_open@root')>90-65
           and duration(effects['sh_pledge28_reply'],'sh_rx28_window@root')>90-65,
           'Review promised retry, expiry or repeat scheduling')
    promise=effects['sh_pledge28_reply']
    expect(all(has(events[n], 'sh_pledge28_channel = yes sh_free = yes } sh_pledge28_reply = yes')
               if n==15 else has(events[n],'sh_pledge28_channel = yes sh_free = yes',
                                  'immediate = { sh_pledge28_reply = yes }') for n in (15,416))
           and has(promise,'sh_pledge28_sent@from } log = from = { if = { limit = { sh_028_active = yes has_country_flag = sh_pledge28_received@root sh_update_channel = yes sh_free = yes',
                   'flag = sh_rx28_window@root days = 40')
           and promise.index('flag = sh_rx28_window@root')<promise.index('sh_surplus = yes')
           and all('flag = sh_rx28_window@root days' not in ev for ev in events.values())
           and has(events[5],'has_country_flag = sh_rx28_window@from','has_country_flag = sh_ask29_ack','from = { sh_028_active = yes sh_speaker = yes }')
           and 'sh_reneged' not in events[5], 'Review shared opportunity for promised follow-up')
    expect(has(events[2],'sh_mineral28_cancel = { PEER = root }','sh_break_contact = { PEER = from }')
           and 'sh_forget = yes' not in events[2] and 'sh_close_partnership = yes' not in events[2]
           and all(has(effects[name], 'sh_pivot28_cancel = { PEER = $PEER$ }',
                       'remove_country_flag = sh_rx28_window@$PEER$', 'has_country_flag = sh_wait@$PEER$',
                       'has_country_flag = sh_source@$PEER$', 'has_country_flag = sh_partner@$PEER$')
                   for name in ('sh_mineral28_cancel','sh_break_contact')), 'Review bilateral cancellation')
    expect(has(triggers['sh_deficit'],'resource_income_compare = { resource = minerals value < -1 }')
           and 'resource_income_compare = { resource = minerals value >= 0 }' in monthly,
           'Use a net mineral balance for both shortage and recovery')
    expect(re.findall(r'name = SIHAI_TRADE_(\w+)',events[311])==['SILENT','PRIVATE','YES','MUTE','TIGHT'],
           'Check neutral timeout and retained mineral letter option order')
    short=events[311].split('name = SIHAI_TRADE_TIGHT')[-1]
    expect(has(short,'sh_mineral28_pending = yes has_country_flag = sh_mineral28_letter@from',
               'flag = sh_mineral28_report days = 180','sh_accept = { KIND = sh_tight }',
               'STATUS = ACK','STATUS = LAPSED') and 'country_event =' not in short
           and 'sh_mineral28_decline' not in short and 'has_resource =' not in short,
           'Tight reply must remain voluntary, without a follow-up or inventory query')
    expect(delays(events[5],440)==[1] and duration(events[5],'sh_pivot28_lock')==360
           and duration(events[5],'sh_pivot28_due')==duration(events[5],'sh_pivot28_peer@from')
           ==duration(events[5],'sh_pivot28_human')==5
           and has(events[5],'has_country_flag = sh_tight has_country_flag = sh_confirmed_short NOR = { has_country_flag = sh_spare',
                   'from = { has_source_for_sihai = yes }','id = sihaiwater.440 days = 1 scopes = { from = from }')
           and events[5].index('sihaiwater.440') < events[5].index('sh_forget = yes')
           and has(events[440],'sh_028_active = yes exists = from has_country_flag = sh_pivot28_due has_country_flag = sh_pivot28_peer@from',
                   'sh_pivot28_ready = yes','flag = sh_tight140_market days = 32',
                   'flag = sh_tight140_peer@from days = 32','flag = sh_tight140_human days = 32',
                   'flag = sh_quote_lock days = 360',
                   'flag = sh_pace days = 90','sh_pivot28_cancel = { PEER = from }')
           and not delays(events[440],440)
           and not any(k in events[440] for k in ('sh_debit','sh_staff28','sh_ore28','add_resource','sh_inquiry28_urgent'))
           and has(triggers['sh_tight140_available'],'sh_mode30_supply = yes','sh_wait_possible = yes',
                   'sh_inquiry28_liquid = yes','sh_urgent_front = no','has_country_flag = sh_funds28_local',
                   'has_country_flag = sh_confirmed_short','sh_due46 = { GOOD = minerals MONTHS = 12 }')
           and has(triggers['sh_pivot28_ready'],'sh_executive_room = yes','sh_tight140_available = yes',
                   'has_country_flag = sh_quote_lock','has_country_flag = sh_source@from',
                   'has_country_flag = sh_pivot28_human from = { sh_player28_supplier = yes }',
                   'NOT = { has_country_flag = sh_pivot28_human } from = { sh_contact = yes }')
           and has(triggers['sh_tight140_ticket'],'sh_tight140_available = yes','any_relation = {',
                   'flag = sh_tight140_peer@prev value > 1','has_country_flag = sh_source@prev',
                   'sh_player28_supplier = yes','sh_contact = yes','flag = sh_tight140_market value > 1')
           and all('sh_tight140_cancel = { PEER = $PEER$ }' in effects[k] for k in ('sh_mineral28_cancel','sh_break_contact'))
           and all('sh_tight140_end = yes' in effects[k] for k in ('sh_inquiry28_end','sh_funds28_end','sh_tight140_cancel','sh_tight140_consume'))
           and has(effects['sh_tight140_end'],'remove_country_flag = sh_tight140_market','remove_country_flag = sh_tight140_human')
           and 'remove_country_flag = sh_pivot28_due' in effects['sh_funds28_end'],
           'Review tight reply, one market decision, identity and interruption')
    # Walk local trigger calls from the address declarations, not merely
    # the files containing their names. This is not a full information-flow proof.
    def reachable(body):
        parts=[body]
        seen=set()
        for item in parts:
            for name in re.findall(r'\b(sh_\w+)\s*=',item):
                if name in triggers and name not in seen:
                    seen.add(name)
                    parts.append(triggers[name])
        return ' '.join(parts)
    def source_blocks(body, key):
        return [' '.join(b.split()) for k,b,_ in blocks(body) if k==key]
    addresses = [triggers['sh_ask29_public'], triggers['sh_ask29_ticket']]
    for body in (triggers['sh_ready'],offer,events[15],events[416]):
        recipients=source_blocks(body,'from')
        expect(recipients,'Review addressed supplier path')
        addresses.extend(recipients)
    for body in addresses:
        # Cross-country reads may only establish identity, public relations
        # and the open request. Neither a ledger nor a private policy gate.
        closure=reachable(body)
        private=re.findall(r'\b(?:has_resource|resource_\w+|has_monthly_income|sh_(?:wait_possible|sensitive_link|update_channel|special_danger|free|alarm|reset|pace|disputed|deficit|pledge28_channel)|has_intel|any_owned_\w+)\b',closure)
        flags=set(re.findall(r'\bhas_country_flag = ([\w@]+)',closure))
        expect(not private and flags <= {
            'sh_start','sihai_l3_initial_ai','sihai_l4_initial','sh_retired','sh_campaign_028',
            'sh_asking','sh_wait@root','sh_source@root','sh_spare','sh_due','sh_report',
            'sh_mineral28_report','sh_pledge28_received@root'},
            'Private state in mineral address '+str(private)+' '+str(sorted(flags)))
    expect(all(has(events[n],'sh_ask29_public = yes','sh_update_channel = yes')
               and 'sh_pledge28_channel' not in events[n] and 'sh_sensitive_link' not in events[n]
               for n in (120,228))
           and 'sh_ask29_ticket = yes' in events[15]
           and not any('sh_update_channel' in events[n] for n in (15,416))
           and all('sh_rx_attempt' not in events[n] for n in (15,416))
           and 'sh_wait_possible = yes' in triggers['sh_ask29_inbox']
           and events[4].count('from = { sh_ask29_inbox = yes }')==4
           and events[4].count('sh_ask29_lapse = yes')==4
           and 'sh_update_channel = yes has_country_flag = sh_due' in echo
           and 'sh_update_channel = yes has_country_flag = sh_due' in promise,
           'Separate private supplier decisions from buyer-side receipt and review')
    expect(duration(promise,'sh_ask29_ack')>90-65
           and duration(promise,'sh_pace')==90 and 'flag = sh_pace days' not in echo
           and promise.index('flag = sh_pace days') < promise.index('sh_update_channel = yes')
           and promise.index('flag = sh_ask29_ack') < promise.index('sh_surplus = yes')
           and all('remove_country_flag = sh_ask29_ack' in effects[n] for n in ('sh_accept','sh_forget'))
           and all('remove_country_flag = sh_ask29_checked@$PEER$' in effects[n]
                   for n in ('sh_break_contact','sh_mineral28_cancel'))
           and 'sh_ask29_checked@$PEER$' in triggers['sh_contact_memory']
           and 'NOT = { has_country_flag = sh_ask29_checked@from }' in events[15],
           'Review explicit acknowledgement, own pace and interruption')
    approach=effects['sh_approach']
    expect('sh_update_action' not in accept and 'sh_executive_room' not in accept
           and 'resource_income_compare = { resource = minerals value >= 0 }' not in effects['sh_inquiry28_screen']
           and 'sh_can_ask = yes' in events[3] and 'sh_can_ask = yes' in events[6]
           and 'sh_wait_possible = yes' in triggers['sh_can_ask']
           and 'sh_need = yes' in triggers['sh_wait_possible'] and 'sh_deficit = yes' in triggers['sh_need'],
           'No immediate action or contradictory current balance')
    expect('flag = sh_pace days = 90' in approach and 'flag = sh_asking days = 45' in approach,
           'Check initial inquiry pace')
    for first,review,update in ((4,228,15),(311,313,313)):
        expect(delays(approach,first)==[30] and delays(events[first],review)==[62]
               and delays(events[first],update)==([65] if first==4 else [62])
               and duration(accept,'sh_first_review@root')>62
               and 30+62>90 and has(events[review],'sh_first_review@root','sh_executive_room = yes',
                                   'sh_first_review_allowed = yes','sh_update_action = yes'),
               'Review cold-start mineral timing '+str(first))
    print('Mineral replies: scoped request and receipt, acknowledgement, day 62/65/77 and day 91 alternatives checked statically')
    remaining=duration(accept,'sh_source@root')-delays(accept,5)[0]
    waits=delays(echo,120)
    bounds=[int(v) for v in re.findall(r'timed_flag_days_left = { flag = sh_source@root value > (\d+)',echo)]
    expect(waits==[20,10,1] and bounds==[remaining+n for n in [1,20,10]]
           and duration(echo,'sh_deferred@root')>max(waits)
           and 'flag = sh_source@root value > '+str(remaining)+' }' in events[120]
           and has(events[120],'sh_executive_room = yes','sh_rx_attempt','sh_update_channel = yes'),
           'Review last possible deferred action')
    expect(has(effects['sh_inquiry28_screen'],'export_resource_stockpile_to_variable',
               'trigger = resource_income_compare','sh_inquiry28_liquid = yes',
               'clear_variable = sh_inquiry28_stock','clear_variable = sh_inquiry28_flow')
           and has(triggers['sh_inquiry28_local'],'has_country_flag = sh_mine134_recovering',
                   'sh_mode30_supply = yes','sh_due46 = { GOOD = minerals MONTHS = 6 }',
                   'sh_mine134_same = yes','num_assigned_jobs = { job = miner value > 0 }',
                   'planet_resource_compare = { resource = minerals type = balance value > 0 }')
           and 'sh_inquiry28_end = yes' in effects['sh_reopen'],
           'Review home evaluation')
    begin,review=effects['sh_mine134_begin'],effects['sh_mine134_review']
    expect('sh_ore28_case' not in triggers['sh_inquiry28_local']
           and 'sh_mine134_begin = yes' in effects['sh_watch_shortfall']
           and delays(effects['sh_watch_shortfall'],330)==[64]
           and duration(begin,'sh_mine134_rest') > duration(begin,'sh_mine134_other@root')
           == duration(begin,'sh_mine134_home@root') > 64+duration(review,'sh_mine134_recovering')
           and 'sh_mine134_review = yes' in events[330]
           and has(begin, 'ordered_owned_colony = {','sh_mine134_site = yes','position = 0',
                   'order_by = value:count_owned_pop_job_type|JOB_TYPE|miner|',
                   'free_jobs_of_type = { job = miner include_deprioritized_jobs = no value >= 50 }')
           and has(review,'sh_mine134_same = yes','which = sh_mine134_workers value >= prev.sh_mine134_employed',
                   'which = sh_mine134_local value >= prev.sh_mine134_balance','which = sh_mine134_after value <= sh_mine134_flow',
                   'sh_mine134_clear = yes','sh_mine134_close = yes')
           and has(effects['sh_inquiry28_compare'],'sh_mine134_recheck = yes',
                   'remove_country_flag = sh_mine134_recovering',
                   'which = sh_mine134_after value > sh_mine134_flow',
                   'flag = sh_inquiry28_pause days = 28','sh_mine134_close = yes')
           and has(effects['sh_mine134_recheck'],'sh_inquiry28_local = yes','sh_mine134_same = yes',
                   'sh_mine134_read = yes','which = sh_mine134_workers value < prev.sh_mine134_employed',
                   'which = sh_mine134_local value < prev.sh_mine134_balance',
                   'variable = sh_mine134_after','sh_mine134_clear = yes')
           and has(effects['sh_review_quote'],'is_variable_set = sh_mine134_workers',
                   'NOR = { has_country_flag = sh_mine134_due has_country_flag = sh_mine134_recovering }',
                   'sh_mine134_close = yes')
           and not re.search(r'\b(?:add_resource|set_colony_type|check_planet_employment|random_\w+) =',
                             begin+review+effects['sh_mine134_recheck']),
           'Review local mineral evidence, expiry or ownership')
    print('Mineral reply declarations: explicit AI commitments, one +12 retry, source deadline',remaining,
          'days left, delayed reviews',waits)


def check_decision_evidence(base, docs, links, events, effects, triggers):
    """Review connections in source, without scoring countries or simulating choices."""
    def contains(body,*terms):
        return all(term in body for term in terms)
    rules=folder(base/'defines')
    timers=[int(re.search(r'\b'+key+r'\s*=\s*(\d+)',rules)[1]) for key in (
        'RESOLUTION_VOTE_TIMER','RESOLUTION_VOTE_PREMATURE_TIMER')]
    expect(min(timers)>150 and 'is_proposing_resolution - ' in read(docs/'triggers.log')
           and 'sh_assembly = yes' in effects['sh_account28_start']
           and contains(events[127],'sh_account28_assembly','is_proposing_resolution','sh_progress_pact')
           and 'NOT = { has_country_flag = sh_account28_terms }' in events[136]
           and 'sh_senate_support' in events[178] and 'sh_senate_rebuff' in events[177]
           and 'sh_account28_contract' in events[138], 'Review proposal, vote and agreement observations')
    expect('sh_contract' not in triggers['sh_account28_room']
           and effects['sh_learn_plan'].count('sh_account28_room = yes')==6
           and events[127].index('sh_learn_plan = yes') < events[127].index('sh_end_plan = yes')
           and 'sh_account28_spare = yes' in triggers['sh_bill_ready']
           and 'sh_account28_rival = yes' in events[135], 'Review plan eligibility after progress')
    expect(contains(events[414],'sh_account28_mega','sh_plan_midpoint','sh_progress_site')
           and contains(events[350],'sh_account28_colony','sh_progress_site')
           and contains(events[243],'sh_chart28_mine@root.owner','sh_account28_post','sh_progress_site')
           and 'NOT = { has_country_flag = sh_account28_terms }' in events[137], 'Review project dates')
    measure=effects['sh_account28_measure']
    exports=re.findall(r'export_resource_produce_to_variable = \{ resource = (\w+) variable = sh_account28_\w+ \}',measure)
    expected={'unity','trade','engineering_research','physics_research','society_research'}
    expect('export_resource_produce_to_variable - ' in read(docs/'effects.log')
           and set(exports)==expected and len(exports)==7 and not re.search(r'\b(?:from|prev|owner|target)\b',measure),
           'Review production observations')
    expect(contains(effects['sh_enact'],'sh_account28_start = yes','id = sihaiwater.127 days = 150')
           and contains(effects['sh_account28_compare'],'id = sihaiwater.415 days = 90',
                        'sh_account28_up days = 100','sh_account28_down days = 100')
           and contains(events[415],'sh_account28_room = yes','sh_account28_field = yes','sh_account28_close = yes')
           and 'sh_account28_close = yes' in effects['sh_end_plan']
           and all('clear_variable = sh_account28_'+v in effects['sh_account28_close'] for v in ('low','high')),
           'Review production window and cleanup')
    # Leave scientist assignments to the game. Keep survey
    # intelligence, but never enqueue, assign or score an inherited crew.
    expect('limit = { always = no' in effects['sh_chart28_queue']
           and 'always = no' in triggers['sh_chart28_window']
           and 'remove_country_flag = sh_chart28_pending if = { limit = { sh_chart28_window = yes' in events[383]
           and 'always = no has_country_flag = sh_chart28_observe fromfrom' in events[384]
           and 'remove_country_flag = sh_chart28_observe if = { limit = { always = no' in events[386]
           and 'sh_chart28_mine = yes' in events[384], 'Review science crew restrictions')
    # Sampling, scoring and an already queued second observation each need
    # their own owner check. Keep the cleanup path available after upgrades.
    expect('always = no has_country_flag = sh_course48_term sh_gap32_ready = yes' in events[7101]
           and 'else = { sh_gap32_reset = yes } remove_country_flag = sh_input38_on_track' in events[7101]
           and 'is_difficulty > 3 always = no' in effects['sh_account28_start']
           and 'OR = { always = no has_country_flag = sh_bill_claim has_country_flag = sh_bill_pact } } sh_learn_plan = yes' in events[127]
           and all('always = no sh_account28_room = yes sh_account28_field = yes' in events[j] for j in (127,415))
           and events[415].rindex('sh_account28_close = yes') > events[415].rindex('sh_account28_revise'),
           'Review delegated economic feedback and old callbacks')
    for topic in ('lab','firm','civic'):
        expect(('TOPIC = '+topic) in events[415] and contains(effects['sh_propose'],
               'sh_learned_'+topic,'sh_account28_soft_'+topic,'sh_strain_'+topic), 'Review plan '+topic)
    expect('sh_use_fleet_prior = yes' in effects['sh_note_prior_choice']
           and 'has_stale_intel' in triggers['sh_fleet_prior']
           and contains(effects['sh_assess_visible'],'has_intel = { who = from intel = relative_fleet }',
                        'sh_review_prior_choice = yes sh_date_assessment = yes')
           and contains(effects['sh_review_prior_choice'],'remove_country_flag = sh_prior_choice@from',
                        'has_country_flag = sh_fleet_flip@from','sh_prior_recheck@from days = 720')
           and 'sh_inquest28_decide = yes' in events[11] and 'sh_inquest28_decide = yes' in events[433]
           and contains(effects['sh_inquest28_decide'],'sh_check_instead = yes sh_prior_caution = no',
                        'factor = 1.65 sh_prior_caution = yes','sh_begin_inquiry = yes')
           and 'sh_prior_caution = yes' in effects['sh_listen28_compare'], 'Review prior use and reassessment')
    expect(('on_fleet_destroyed_victim','sihaiwater.340') in links
           and contains(events[340],'sh_sol_visible_pair = yes','sh_sol_partner@from','sh_sol_partner@root',
                        'ALLY = from ENEMY = root','ALLY = root ENEMY = from')
           and contains(triggers['sh_sol_engagement'],'sh_sol_case@prev','side = attackers','side = defenders')
           and triggers['sh_sol_visible_pair'].count('is_cloaked = no')==2
           and contains(events[218],'sh_sol_enemy_loss@from','sh_sol_paid@from')
           and all('sh_sol_build_war = yes' in events[i] for i in (219,220)), 'Review battlefield evidence')
    expect('sh_account28_discretion = { PEER = prev }' in effects['sh_approach']
           and 'sh_account28_repair = { PEER = from }' in events[4]
           and 'sh_supply_call' in effects['sh_focus28_select']
           and all('remove_country_flag = '+k+'@$PEER$' in effects['sh_break_contact']
                   for k in ('sh_withheld','sh_reneged')), 'Review supplier memory and first-year shortages')
    print('Annual review at 150 days, vote timers',timers,'five domestic output types, prior choices and joint defence checked')


def check_vigilance(base, events, effects, triggers):
    """Source and timer invariants only. No event execution or simulated games."""
    def require(body,*terms):
        for term in terms:
            expect(term in body, 'Review country observations: '+term)

    def ordered(body,*terms):
        pos=0
        for term in terms:
            place=body.find(term,pos)
            expect(place>=pos,'Review observation order: '+term)
            pos=place+len(term)

    stock={k:' '.join(v.split()) for k,v,d in blocks(read(base/'intel_categories'/'05_intel_diplo_pacts.txt')) if not d}
    require(stock['commercial_pact'],'intel_economy_relative_power')
    require(stock['defensive_pact'],'relative_fleet')
    estimate=effects['sh_est28_record']
    stale=triggers['sh_est28_prior']
    require(stale,'sh_028_active = yes','is_difficulty > 2','has_country_flag = sh_est28_history',
            'has_country_flag = sh_est28_seen@$PEER$','has_communications = $PEER$',
            'NOT = { has_intel = { who = $PEER$ intel = intel_economy_relative_power } }',
            'has_stale_intel = { who = $PEER$ intel = intel_economy_relative_power }',
            'is_difficulty < 5','sh_est28_revised@$PEER$','sh_rep28_cooperation@$PEER$',
            'sh_late_peer@$PEER$','sh_rep28_gap@$PEER$','is_xenophile = yes','is_megacorp = yes')
    expect(not re.search(r'\b(relative_power|has_resource|has_monthly_income|set_timed_country_flag)\b',stale)
           and 'has_resource' not in estimate,'Review estimates for foreign resource queries')
    ordered(estimate,'has_intel = { who = $PEER$ intel = intel_economy_relative_power }',
            'NOT = { has_stale_intel','relative_power','flag = sh_est28_revised@$PEER$ days = 900',
            'flag = sh_est28_history days = 905','flag = sh_est28_seen@$PEER$ days = 900',
            'category = economy value < equivalent','flag = sh_est28_stronger@$PEER$ days = 900',
            'category = economy value > equivalent','flag = sh_est28_weaker@$PEER$ days = 900')
    ask=effects['sh_approach']
    record='sh_est28_dispatch = yes'
    require(effects['sh_est28_dispatch'],'sh_est28_prior = { PEER = prev }',
            'else = { sh_est28_record = { PEER = prev } }')
    expect('set_timed_country_flag' not in effects['sh_est28_dispatch'], 'Review stale timer refresh')
    expect(ask.count(record)==1 and ask.count('sh_est28_prior = { PEER = prev }')==4,
           'Review target selection, player and AI dispatch')
    ordered(ask,'flag = sh_wait@prev days = 45',record,'limit = { sh_player28_peer = yes }',
            'id = sihaiwater.311 days = 30','limit = { sh_free = yes is_at_war = no',
            'id = sihaiwater.4 days = 30')
    expect('flag = sh_wait@prev days = 45 } sh_est28_dispatch = yes }' in ask,
           'Buyer estimate must precede any private recipient availability decision')
    for direction,early,late in [('stronger','1.16','1.08'),('weaker','0.90','0.95')]:
        for factor,compare in ((early,'>'),(late,'<=')):
            require(ask,'factor = '+factor+' root = { has_country_flag = sh_est28_'+direction+
                    '@prev timed_flag_days_left = { flag = sh_est28_seen@prev value '+compare+
                    ' 360 } sh_est28_prior = { PEER = prev }')
    require(effects['sh_forget_fleet_views'],'has_country_flag = sh_est28_seen@prev',
            'remove_country_flag = sh_est28_history','sh_erase_assessment = { PARTY = prev }')
    require(effects['sh_erase_assessment'],'sh_est28_clear = { PEER = $PARTY$ }')
    require(effects['sh_break_contact'],'sh_est28_clear = { PEER = $PEER$ }')
    require(triggers['sh_contact_memory'],'has_country_flag = sh_est28_seen@$PEER$')
    for name in ('stronger','weaker','seen','revised'):
        require(effects['sh_est28_clear'],'remove_country_flag = sh_est28_'+name+'@$PEER$')

    ordered(events[11],'remove_country_flag = sh_observing','sh_border_review = yes',
            'NOT = { has_intel = { who = from intel = relative_fleet } }',
            'sh_hedge28_case = yes','sh_hedge28_choice = yes','flag = sh_pace days = 90')
    require(triggers['sh_hedge28_case'],'has_country_flag = sh_edge_check@from','has_country_flag = sh_edge_gap',
            'has_country_flag = sh_outmatched@from','sh_policy_room = yes','sh_use_fleet_prior = yes',
            'sh_probe_option = yes','has_country_flag = sh_incoming_claim@from')
    require(effects['sh_hedge28_choice'],'sh_note_prior_choice = { DIRECTION = outmatched }',
            'flag = sh_hedge28_live days = 60','flag = sh_hedge28_peer@from days = 60',
            'flag = sh_strategy_rest days = 320','has_country_flag = sh_outlook_risk')
    require(effects['sh_border_review'],'flag = sh_edge_check@from days = 40',
            'id = sihaiwater.50 days = 30 scopes = { from = from }')
    ordered(events[50],'has_country_flag = sh_edge_check@from','sh_sample_edge = yes',
            'flag = sh_edge_check@from days = 35',
            'has_country_flag = sh_hedge28_peer@from','sh_hedge28_review = yes')
    ordered(events[50],'sh_live_front = yes','has_intel = { who = from intel = relative_fleet }',
            'sh_hedge28_drop = { PEER = from }','sh_assess_visible = yes','sh_hedge28_review = yes')
    ordered(effects['sh_hedge28_review'],'sh_live_front = yes','sh_hedge28_spending = yes',
            'sh_use_fleet_prior = yes','sh_hedge28_drop = { PEER = from }')
    expect('set_timed_country_flag' not in effects['sh_hedge28_review']
           and not re.search(r'\b(set_policy|add_resource|sh_begin_inquiry|relative_power)\b',
                             effects['sh_hedge28_choice']+effects['sh_hedge28_review']),
           'Review stale evidence spending boundary')
    require(events[493], 'sh_player28 = yes', 'has_country_flag = sh_home41_seen',
            'name = SIHAI_HOME_SKIP default_hide_option = yes', 'id = sihaiwater.494 days = 360')
    require(events[494], 'sh_player28 = yes', 'has_planet_flag = sh_home41_site@root',
            'is_owned_by = root', 'is_controlled_by = root', 'resource_income_compare = { resource = energy value >= 0 }')
    expect(not any(key in events[i] for i in (493,494) for key in (
        'add_resource =','add_modifier =','set_policy =','declare_war =','queue_actions =','set_closed_borders =',
        'set_country_flag = sh_start','any_country =','any_relation =')), 'Civilian objective must be voluntary and local')
    require(events[487],'sh_028_active = yes','is_war_participant = { who = root side = defenders }',
            'is_war_participant = { who = root side = attackers }', 'sh_front209_free = yes',
            'from = { sh_front209_begin = yes }')
    ordered(events[20901], 'exists = from is_at_war_with = from', 'sh_front209_free = yes',
            'count_war = { count = 1 limit = { sh_front209_leader = yes } }',
            'random_war = { limit = { sh_front209_leader = yes } sh_front209_begin = yes')
    require(triggers['sh_front209_leader'], 'sh_campaign_opposed = yes',
            'who = root side = defenders } exists = attacker attacker = { is_same_value = from }',
            'who = root side = attackers } exists = defender defender = { is_same_value = from }')
    require(triggers['sh_front209_free'], 'is_difficulty > 2', 'is_nomadic = no',
            'NOR = { has_country_flag = sh_front41_rest has_country_flag = sh_front41_watch has_country_flag = sh_front41_build }')
    start = effects['sh_front209_begin']
    require(start, 'sh_front41_clear = yes', 'sh_front41_watch days = 540',
            'sh_front41_rest days = 720', 'sh_front41_war@root days = 540',
            'sh_front64_defender@prev days = 540', 'sh_front64_attacker@prev days = 540',
            'defender = { is_same_value = root }', 'sh_front41_defence days = 540',
            'id = sihaiwater.488 days = 90', 'id = sihaiwater.488 days = 45')
    expect('from =' not in start and 'sh_w30_bind' not in events[20901],
           'Never interpret a late opposing leader as a war or certify an opening')
    vote = 'sh_front41_review = yes sh_front209_route = yes'
    require(events[488], 'sh_front41_retry days = 500','id = sihaiwater.488 days = 210')
    require(events[489], 'sh_front209_own = { COUNTRY = root }', 'has_communications = from',
            'has_war_flag = sh_front41_war@root sh_campaign_opposed = yes',
            'count_war = { count = 1 limit = { sh_campaign_opposed = yes } }',
            'flag = sh_front41_retry value > 291','id = sihaiwater.488 days = 1')
    ordered(events[488], 'sh_front41_live = yes', 'NOT = { has_country_flag = sh_front209_decided }',
            vote, 'flag = sh_front209_decided days = 540','sh_front41_choose = yes')
    require(effects['sh_front41_clear'], 'remove_country_flag = sh_front209_decided',
            'remove_country_flag = sh_front209_uncertain')
    require(events[490], 'sh_front209_own = { COUNTRY = root.owner }', 'remove_country_flag = sh_front41_build',
            'flag = sh_front209_uncertain days = 150')
    require(events[491], 'has_war_flag = sh_front41_war@root','sh_front41_clear = yes')
    require(events[492], 'sh_front41_live = yes', 'sh_front41_funded = yes', 'sh150_muster_yard = yes',
            'sh_front209_route = yes', 'NOT = { has_country_flag = sh_front209_uncertain }')
    require(triggers['sh_front41_review'], 'sh_front41_live = yes', 'sh_front41_funded = yes',
            'sh150_muster_yard = yes')
    require(triggers['sh_front41_funded'],'is_at_war = yes','sh_rationing = no','sh_exhausted = no')
    require(triggers['sh_hedge28_spending'],'has_country_flag = sh_hedge28_live','has_country_flag = sh_edge_gap',
            'sh_hedge28_means = yes')
    expect('any_' not in triggers['sh_hedge28_means'] and 'has_intel' not in triggers['sh_hedge28_means'],
           'Review budget traversal')
    for number in (9,121,199):
        for peer in ('from','root'):
            require(events[number],'sh_view28_deescalate = { PEER = '+peer+' }')
    # First assessment and the optional second one share the very same
    # choice, including the benefit of fresh non-military comparisons.
    require(effects['sh_inquest28_decide'],'has_country_flag = sh_production_review@from',
            'sh_begin_inquiry = yes','sh_note_prior_choice = { DIRECTION = parity }')
    ordered(effects['sh_focus28_border'],'intel = { who = prev value < 28 }',
            'flag = sh_inquest28_low@prev days = 75','intel = { who = prev value < 29 }',
            'flag = sh_inquest28_mid@prev days = 75','id = sihaiwater.11 days = 60')
    ordered(events[11],'sh_inquest28_wait = yes','sh_inquest28_book = yes',
            'sh_inquest28_can_ask = yes','sh_inquest28_scrutiny = no','sh_inquest28_decide = yes')
    require(triggers['sh_inquest28_near'],'who = from value >= 28','who = from value < 30',
            'sh_inquest28_seen@from','sh_inquest28_dry@from','sh_inquest28_mid@from','who = from value >= 29')
    require(triggers['sh_inquest28_wait'],'sh_028_active = yes','is_difficulty > 2',
            'sh_observer28_reason = yes','sh_inquest28_urgent = no','sh_inquest28_near = yes',
            'sh_inquest28_scrutiny = yes','has_country_flag = sh_cancel@from')
    require(triggers['sh_inquest28_scrutiny'],'is_pacifist = yes','is_democratic_authority = yes',
            'civic_shadow_council','civic_parliamentary_system','ruler.pop_faction = { faction_approval < 0.5 }')
    require(triggers['sh_inquest28_authorized'],'sh_inquest28_sponsor@ruler','sh_inquest28_hearing',
            'sh_inquest28_scrutiny = yes','sh_inquest28_support = yes')
    ordered(triggers['sh_inquest28_support'],'sh_incoming_claim@from','intel = intel_economy_relative_power',
            'intel = intel_tech_relative_power','category = economy value < equivalent',
            'category = technology value < equivalent')
    require(triggers['sh_inquest28_can_ask'],'sh_watch_budget = yes','sh_staff_case = yes',
            'sh_observer28_reason = yes','sh_no_reentry = { PEER = from }','sh_probe_option = yes')
    booking=effects['sh_inquest28_book']
    require(booking,'sh_inquest28_lock days = 115','sh_inquest28_due days = 105',
            'sh_inquest28_sponsor@ruler days = 105','sh_inquest28_peer@from days = 105',
            'id = sihaiwater.433 days = 95 scopes = { from = from }')
    ordered(events[433],'sh_inquest28_due','exists = from','sh_inquest28_peer@from',
            'sh_pressure = yes','sh_inquest28_note = yes','intel = relative_fleet','sh_assess_visible = yes',
            'sh_inquest28_authorized = no','sh_free = yes','sh_sample_edge = yes',
            'flag = sh_edge_check@from days = 35','limit = { has_country_flag = sh_edge_gap }',
            'sh_inquest28_can_ask = yes',
            'sh_read_position = yes','sh_pace days = 90','sh_inquest28_decide = yes','sh_inquest28_stop = yes')
    expect(sum(b.count('id = sihaiwater.433 days') for b in list(events.values())+list(effects.values()))==1
           and not any(x in booking+events[433]+effects['sh_inquest28_note'] for x in
                       ('sh_begin_inquiry','sh_debit','sh_credit','add_intel','add_resource','relative_power =')),
           'Review scope of second look, privilege or repeat')
    for block in ('sh_reopen','sh_displace','sh_probe_disconnect'):
        require(effects[block],'sh_inquest28_stop = yes')
    for k in ('seen','dry'):
        require(effects['sh_inquest28_note'],'sh_inquest28_'+k+'@from days = 1080')
        require(effects['sh_probe_disconnect'],'remove_country_flag = sh_inquest28_'+k+'@$PEER$')
    require(triggers['sh_mission_priority'],'has_country_flag = sh_dispatch','sh_dispatch_available = yes',
            'owner = { is_same_value = root }','sh_case@prev.target','task = spy_network target = prev.target',
            'sh_network_case = yes')
    require(triggers['sh_dispatch_available'],'task = none','has_envoy_cooldown = no','any_active_first_contact',
            'count >= 2')
    require(triggers['sh_network_case'],'sh_dispatch_available = yes')
    ordered(events[16],'sh_staff_case = no','sh_end_inquiry = yes','has_country_flag = sh_dispatch','sh_end_inquiry = yes')
    expect('sh_inconclusive' not in events[16].split('sh_staff_case = no')[-1],
           'Dispatch without assignment must not count as an inconclusive result')
    ordered(effects['sh_record_exposure'],'sh_own_exposure =','sh_burned@$PEER$ days = 1080',
            'has_country_flag = sh_probe_key@$PEER$','sh_probe_drop = yes','remove_country_flag = sh_probe_key@$PEER$')
    require(effects['sh_listen28_compare'],'has_country_flag = sh_cancel@from')
    require(triggers['sh_inquest28_can_ask'],'sh_grant28_prospect = yes','sh_field28_capped = no')
    require(triggers['sh_grant28_prospect'],'is_difficulty < 3','sh_assigned = yes','amount > 250',
            'amount > 240','amount > 230','amount > 180','resource = influence value >= 4')
    require(triggers['sh_probe28_station'],'exists = leader','is_owned_by = prev.owner',
            'has_envoy_task = { task = spy_network target = prev.target }')
    for key in ('sh_ready_operation','sh_own_network_ready','sh_listen28_close','sh_field28_capped'):
        require(triggers[key],'sh_probe28_station = yes')
    require(triggers['sh_field28_capped'],'owner = { is_same_value = root }','target = { is_same_value = from }',
            'is_spynetwork_max_level < 10','is_spynetwork_level < 10','has_available_spy_power < 10')
    require(triggers['sh_listen28_close'],'is_spynetwork_level >= 28','is_spynetwork_max_level >= 30',
            'intel = { who = prev.target value >= 28 }','intel = { who = prev.target value < 30 }')
    expect('is_spynetwork_level < 30' not in triggers['sh_listen28_close'],'Review passive wait with lagging intel')
    require(effects['sh_listen28_compare'],'who = prev.target value >= 29','who = prev.target value < 29',
            'sh_passive28 days = 180','sh_passive28 days = 300')
    ordered(effects['sh_begin_inquiry'],'sh_end_inquiry = yes','sh_case@from days = 555','sh_spent days = 720')
    ordered(events[16],'sh_probe28_low_cap sh_field28_capped = yes','sh_end_inquiry = yes',
            'sh_probe28_low_cap days = 45','sh_listen28_close = yes','remove_country_flag = sh_passive28',
            'sh_ready_operation = yes','sh_grant28_route = { SELF = root }','sh_grant28_seen days = 540')
    require(effects['sh_end_inquiry'],'remove_country_flag = sh_probe28_low_cap','remove_country_flag = sh_grant28_seen')
    ordered(events[12],'sh_matched_finish = yes','sh_inflight_visible','sh_late_exposure_check = yes',
            'sh_probe28_complete@root.spynetwork.target days = 4','id = sihaiwater.18 days = 1')
    ordered(events[18],'sh_receipt_only@from','sh_valid_case = no','intel = relative_fleet',
            'sh_probe28_complete@from','sh_inconclusive = yes','remove_country_flag = sh_probe28_complete@from')
    code = ' '.join((*events.values(),*effects.values()))
    expect(code.count('sh_inconclusive = yes')==1 and code.count('flag = sh_empty@from days')==1
           and code.count('flag = sh_probe28_complete@root.spynetwork.target days')==1
           and 'sh_probe28_complete' not in events[13]+effects['sh_late_exposure_check'],
           'Cannot rate unknown, cancelled or unconfirmed results')
    require(effects['sh_record_exposure'],'who = $PEER$ modifier = opinion_blackmailed_espionage')
    for record in ('opinion_caught_hacking','opinion_disavowed_agent_caught'):
        require(events[168],'has_opinion_modifier = { modifier = '+record+' }')
        require(triggers['sh_safeguard_peer'],'has_opinion_modifier = { who = prev modifier = '+record+' }')
        expect(code.count(record)==1 and sum(t.count(record) for t in triggers.values())==1,
               'Review domestic use of security history')
    ordered(events[169],'sh_withdrawal_case = yes','random_list = {',
            'factor = 0.55 is_difficulty > 3 has_country_flag = sh_helped@from',
            'set_closed_borders =','sh_rep28_clear_credit = { PEER = from }','remove_country_flag = sh_helped@from')
    expect('remove_country_flag = sh_helped@from' not in events[169].split('random_list')[0],
           'Help must survive until the choice')
    print('Inquiry: funding gates, cap, own readings, completed receipts, exposure, domestic evidence and access checked')
    for number in (172,229,231,426):
        ordered(events[number],'has_intel = { who = from intel = relative_fleet }',
                'relative_power = { who = from category = fleet')
    expect('sh_worsening' not in events[172],'Review unrelated wartime alert')
    for number in (229,231,426):
        require(events[number],'has_country_flag = sh_defend@from','sh_view28_fleet_end = { PEER = from }')
    ordered(events[426],'sh_assess_visible = yes','sh_trend_means = no','sh_view28_posture_end = { PARTY = from }')
    require(events[426], 'sh161_defence_open = no', 'sh_posture42_hold = yes',
            'sh_trend69_remaining = { PEER = from DAYS = 30 }',
            'AND = { has_country_flag = sh_trend_patrol sh161_patrol_room = no }',
            'AND = { has_country_flag = sh_trend_ports sh159_port_room = no }')
    require(triggers['sh_trend69_remaining'],
            'timed_flag_days_left = { flag = sh143_navy@$PEER$ value > $DAYS$ }')
    for key,days in [('sh_worsening',400),('sh_defend',359),('$ATTENTION$',390)]:
        body=effects['sh_compare_position'] if key.startswith('$') else effects['sh_assess_visible']
        require(body,'flag = '+key+'@from days = '+str(days),'flag = '+key+' days = '+str(days))
        require(body+effects['sh_read_position'],'id = sihaiwater.425 days = '+str(days+1))
    for key in ('sh_worsening','sh_defend','sh_production_review','sh_science_review'):
        require(events[425],'sh_view28_trim = { KIND = '+key+' }')
    require(effects['sh_view28_trim'],'any_neighbor_country = { prev = { has_country_flag = $KIND$@prev',
            'has_communications = prev','remove_country_flag = $KIND$')
    expect('set_timed_country_flag' not in effects['sh_view28_trim']+events[425]+events[426]
           and effects['sh_trend_defence'].count('id = sihaiwater.426 days = 25 scopes = { from = prev }')==2,
           'Review expiry checks or 55-day preference')
    print('Bilateral estimates, border checks, source-specific withdrawals checked')


def check_trade_review(base, links, events, effects, triggers):
    """Check the two actual stock conversions and the observation paths."""
    def contains(body, *tokens):
        for token in tokens:
            expect(token in body,'Review trade policy: '+token)
    def ordered(body, *tokens):
        for token in tokens:
            expect(token in body,'Review trade review sequence: '+token)
            body=body.split(token,1)[1]
    raw=read(base/'policies'/'00_policies.txt')
    policy,=[b for k,b,d in blocks(re.sub(r'#[^\n]*','',raw)) if k=='trade_policy' and not d]
    options={}
    for key,body,depth in blocks(policy):
        if key!='option' or depth:
            continue
        name=re.search(r'\bname\s*=\s*"?(\w+)',body)
        if name:
            options[name[1]]=' '.join(body.split())
    contains(options['trade_policy_default'], 'is_worker_coop_empire = no',
             'set_trade_conversions = { trade = 0.5 energy = 0.5 }','trade_conversion_default')
    contains(options['trade_policy_consumer_goods'],'tr_mercantile_adaptive_economic_policies',
             'trade_federation_passive','set_trade_conversions = { trade = 0.5 consumer_goods = 0.25 }',
             'trade_conversion_consumer_goods')
    expect('trade_policy' in HEADER.findall(folder(base/'economic_categories')),
           'Unknown ledger category trade_policy')
    for event,hook in ((116,'on_monthly_pulse_country'),(454,'on_policy_changed')):
        expect({k for k,v in links if v=='sihaiwater.'+str(event)}=={hook},'Trade review callback')
    ordered(effects['sh_sup_assess'],
            'option = trade_policy_consumer_goods cooldown = yes',
            'has_policy_flag = trade_conversion_consumer_goods NOT = { can_change_policy = trade_policy }',
            'flag = sh_sup_lock days = 3600','sh_return29_country = yes',
            'flag = sh_return29_owner days = 7200','sihaiwater.119 days = 75')
    contains(triggers['sh_return29_country'],'sh_028_active = yes','is_difficulty > 2',
             'is_subject = no','is_gestalt = no','is_homicidal = no','is_worker_coop_empire = no')
    contains(triggers['sh_return29_current'],'sh_return29_country = yes','trade_conversion_consumer_goods',
             'tr_mercantile_adaptive_economic_policies','NOT = { has_federation_perk = trade_federation_passive }')
    contains(events[116],'sh_028_active = yes has_country_flag = sh_return29_owner } sh_return29_review = yes',
             'sh_goods29_read = yes')
    contains(triggers['sh_return29_open'],'has_country_flag = sh_sup_lock','is_at_war = no',
             'type = energy amount < 600','resource_income_compare = { resource = energy value < -1 }',
             'has_resource = { type = consumer_goods amount > 300 }',
             'can_change_policy = trade_policy','can_set_policy = { policy = trade_policy option = trade_policy_default }',
             'sh_staff28_room = yes','sh_joint_alert = no')
    review=effects['sh_return29_review']
    ordered(review,'sh_return29_current = no','sh_return29_close = yes','sh_return29_open = yes',
            'resource_revenue_compare parameters = { resource = consumer_goods category = trade_policy }',
            'trigger = resource_expenses_compare','export_resource_stockpile_to_variable','sh_return29_compare = yes')
    for balance in ('energy','goods','stock','spend','loss'):
        variable='sh_return29_'+balance
        ordered(review, 'variable = '+variable,'is_variable_set = '+variable,'sh_return29_compare = yes','clear_variable = '+variable)
    compare=effects['sh_return29_compare']
    ordered(compare,'subtract_variable = { which = sh_return29_goods value = sh_return29_loss }',
            'multiply_variable = { which = sh_return29_loss value = 2 }',
            'change_variable = { which = sh_return29_energy value = sh_return29_loss }',
            'multiply_variable = { which = sh_return29_spend value = 6 }',
            'subtract_variable = { which = sh_return29_stock value = sh_return29_spend }',
            'divide_variable = { which = sh_return29_spend value = 60 }',
            'subtract_variable = { which = sh_return29_goods value = sh_return29_spend }',
            'sh_return29_affordable = yes','has_country_flag = sh_return29_seen','sh_return29_close = yes',
            'set_policy = { policy = trade_policy option = trade_policy_default cooldown = yes }',
            'has_policy_flag = trade_conversion_default NOT = { can_change_policy = trade_policy }',
            'flag = sh_sup_lock days = 3600','flag = sh_pace days = 90',
            'flag = sh_return29_follow days = 105','sihaiwater.455 days = 75','flag = sh_return29_seen days = 44')
    contains(triggers['sh_return29_affordable'],'sh_return29_costly','sh_return29_energy value > 15',
             'sh_return29_stock value >= 0','sh_return29_goods value > 5')
    contains(events[454],'last_changed_policy = trade_policy','sh_return29_close = yes',
             'sh_goods29_close = yes','remove_country_flag = sh_return29_follow')
    contains(effects['sh_reopen'],'sh_goods29_reset = yes','remove_country_flag = sh_return29_seen',
             'remove_country_flag = sh_return29_follow','remove_country_flag = sh_return29_owner',
             'remove_country_flag = sh_return29_costly')
    ordered(events[119],'consumer_goods category = trade_policy value > 0',
            'has_country_flag = sh_return29_owner','flag = sh_goods29_goods days = 3600')
    ordered(events[455],'has_country_flag = sh_return29_follow','energy category = trade_policy value > 0',
            'consumer_goods category = trade_policy value <= 0','flag = sh_goods29_energy days = 3600',
            'remove_country_flag = sh_return29_costly','flag = sh_return29_costly days = 10800')
    ordered(effects['sh_goods29_read'],'sh_goods29_record = no','sh_goods29_pressure = yes',
            'has_country_flag = sh_goods29_seen','flag = sh_goods29_gap days = 44','flag = sh_goods29_seen days = 44')
    contains(triggers['sh_goods29_local'],'NOT = { has_country_flag = sh_sup_lock }',
             'sh_goods29_gap','sh_goods29_record = yes','sh_goods29_pressure = yes',
             'resource_income_compare = { resource = energy value > 2 }')
    contains(triggers['sh_factory_ready'],'sh_goods29_local = yes','sh_processing_country = yes','sh_factory_site = yes')
    contains(triggers['sh_cap28_factory'],'sh_goods29_local = yes','sh_cap28_feed = yes','tech_luxuries_1')
    code=' '.join(list(events.values())+list(effects.values()))
    expect(code.count('flag = sh_return29_owner days')==1 and 'remove_country_flag = sh_sup_lock' not in code
           and 'set_trade_conversions =' not in code and 'reset_policy_cooldowns =' not in code
           and len(re.findall(r'\bset_policy = \{ policy = trade_policy\b',code))==2,
           'Recheck policy provenance, cooldown or direct conversion')
    print('Trade: base conversion ratios, provenance, two monthly readings, 75-day revenue and local factory conditions checked statically')


def check_player_border(bodies, triggers, effects, links):
    """Track both dispatch paths, the addressed reply and the delivery lock."""
    def section(number, key):
        rows = [b.strip() for k,b,d in blocks(bodies[number]) if not d and k == key]
        expect(len(rows) == 1, f'Review border event {number} {key}')
        return rows[0]

    # .142 calls the same candidate predicate before and during selection.
    # THIS is the recipient, ROOT is the sponsor. The AI branch has no inbox.
    expect('any_relation = { sh_access_candidate = yes }' in bodies[142]
           and 'sh_request_access = yes' in bodies[142]
           and effects['sh_request_access'].startswith('random_relation = { limit = { sh_access_candidate = yes } ')
           and effects['sh_request_access'].endswith('sh_route28_send = yes }')
           and 'OR = { sh_access_public = yes AND = { sh_player28_gate = yes sh_journal59_mail_free = yes '
               'can_control_access_for = root } }' in triggers['sh_access_candidate'],
           'Check both annual draws against the human inbox')
    expect('exists = from from = { sh_player28_link = yes can_control_access_for = root }'
           in triggers['sh_player28_invite']
           and 'sh_player28_invite = yes from = { sh_journal59_mail_free = yes }' in section(7420,'trigger')
           and 'from = { sh_route28_send = yes }' in bodies[7420],
           'Check bilateral invitation permission and recipient inbox before dispatch')
    # The five-day transit can race another letter. Keep the original AI
    # cooldown and do not restart one already running in an earlier save.
    send = effects['sh_route28_send']
    expect(send.count('sh_access_backoff') == 1
           and 'if = { limit = { prev = { sh_player28 = yes } } set_timed_country_flag = { flag = sh_route28_human@prev days = 295 } } '
               'else = { set_timed_country_flag = { flag = sh_access_backoff@prev days = 1080 } }' in send
           and 'if = { limit = { sh_player28 = yes } country_event = { id = sihaiwater.303 days = 5 scopes = { from = root } } }' in send
           and 'sh_player28_letter = yes' in section(303,'trigger')
           and section(303,'trigger').endswith(triggers['sh_journal59_mail_free'])
           and 'from = { if = { limit = { NOT = { has_country_flag = sh_access_backoff@root } } '
               'set_timed_country_flag = { flag = sh_access_backoff@root days = 1075 } } }' in section(303,'immediate'),
           'Review sender/recipient binding and day-1080 invitation cooldown')
    # A recent signature only excludes initial dispatch. While the UI is
    # open, keep the address, safety and mute checks on every response.
    sender, live = triggers['sh_border130_sender'], triggers['sh_border130_live']
    expect(('on_yearly_pulse_country','sihaiwater.13000') in links
           and 'id = sihaiwater.13001 days = 130 scopes = { from = root }' in bodies[13000]
           and 'exists = from from = { sh_player28_gate = yes sh_border130_free = yes' in section(13001,'trigger')
           and 'sh_border130_sender = { PEER = from } NOT = { has_country_flag = sh_route74_signed@from }' in section(13001,'trigger')
           and bodies[13001].count('from = { country_event = { id = sihaiwater.13002 scopes = { from = root } } }') == 2
           and 'sh_route74_signed' not in sender + live + bodies[13002],
           'Review pact priority and scope of the new border letter')
    expect(sender.startswith('sh_028_active = yes sh_gate_actor = yes is_at_war = no is_neighbor_of = $PEER$ '
                             'has_communications = $PEER$ can_control_access_for = $PEER$ NOR = { is_hostile = $PEER$ has_rival = $PEER$ ')
           and live.startswith('sh_player28_peer = yes is_at_war = no exists = from has_communications = from ')
           and 'has_country_flag = sh_route28_quiet has_rival = from is_hostile = from } from = { sh_border130_sender = { PEER = root }' in live
           and 'sh_border130_live = no' in section(13002,'abort_trigger')
           and bodies[13002].count('limit = { sh_border130_live = yes has_country_flag = sh_border130_letter@from } '
                                  'remove_country_flag = sh_border130_letter@from') == 4
           and 'id = sihaiwater.13003 days = 390 scopes = { from = root }' in bodies[13002]
           and 'sh_player28_invite = yes NOT = { has_country_flag = sh_journal59_offer@from } '
               'from = { sh_journal59_mail_free = yes }' in bodies[13003]
           and 'id = sihaiwater.7420 scopes = { from = from }' in bodies[13003],
           'Review border answer, current ownership, withdrawal or follow-up')


def check_reports(base, local, events, links, ids, docs):
    """Selected scope, route, time-window and privacy declarations, not runtime tests."""
    def compact(value):
        return ' '.join(TEXT.sub(' ',value).split())
    def rules(group):
        return {k:compact(b) for k,b,d in blocks(folder(local/group)) if not d}
    triggers = rules('scripted_triggers')
    effects = rules('scripted_effects')
    budget = rules('ai_budget')
    disabled = 'always = no '
    expect(not any(k.startswith('sh_local45_') for k in triggers), 'Retired disconnected budgets')
    for retired in ('sh_stellar_owner89','sh_choose_industry','sh_collective_industry'):
        expect(retired not in events and all(retired not in key + rule
               for group in (triggers,effects,budget) for key,rule in group.items()),
               'Retired economic control returned: '+retired)
    diplomacy88 = {'sihai_inquiry_reserve':'operations','sihai_plan_council':'resolutions',
                   'sihai_plan_negotiation':'agreement_proposals','sihai_plan_claims':'claims'}
    names = [key for key,_,depth in blocks(folder(local/'ai_budget')) if not depth]
    expect(len(names) == len(diplomacy88) and budget.keys() == diplomacy88.keys(),
           'Only four unique diplomatic influence budgets are permitted')
    for key, rule in budget.items():
        potentials = [compact(b) for k,b,d in blocks(rule) if k == 'potential' and not d]
        expect(len(potentials)==1 and potentials[0].startswith('has_global_flag = sh_runtime40_ready '),
               'Missing single runtime gate '+key)
        gate = potentials[0]
        prefix = 'resource = influence type = expenditure category = '+diplomacy88[key]+' potential = { '
        expect(rule.startswith(prefix) and all(rule.count(field+' = ') == 1 for field in ('resource','category','type')),
               'Review diplomatic authority '+key)
        if key == 'sihai_inquiry_reserve':
            expect(gate.endswith('OR = { AND = { sh_mode30_civil = yes sh_inquiry_envelope = yes } sh90_inquiry = yes }'),
                   'Review inquiry eligibility')
        else:
            expect(gate.startswith('has_global_flag = sh_runtime40_ready sh_mode30_build = yes sh_active = yes '
                                   'is_nomadic = no has_country_flag = sh_plan_live '), 'Missing plan gate '+key)
            if key != 'sihai_plan_claims':
                option = 'assembly' if key == 'sihai_plan_council' else 'contract'
                expect(gate.endswith('has_country_flag = sh_bill_pact sh_bill_safe = yes sh_'+option+
                                     ' = yes sh_office28_public = { OPTION = '+option+' }'), 'Missing pact gate '+key)
    pieces37 = triggers['sh_chain37_open']
    for token in ('sh_028_active = yes','sh_mode30_supply = yes','sh_mode30_alarm = no','sh_prep48_inputs = yes','sh_task290_busy = no'):
        expect(token in pieces37, 'Missing dependency gate '+token)
    for role in ('energy','minerals','food','hulls','organics','consumer_goods'):
        branch=triggers['sh_target_'+role]
        expect('sh_chain37_'+role+' = yes' in branch and 'sh_chain37_active = no' in branch,
               'Missing production path '+role)
        expect('sh_chain37_open = yes' in triggers['sh_chain37_'+role], 'Unscoped planning task '+role)
    expect('sh_chain37_active = no' in triggers['sh_target_home'],'Mixed reserve must yield to specific input')
    print('Diplomatic influence budgets checked:', len(budget))
    bodies = {}
    for kind,body,depth in blocks(events):
        if depth or (kind != 'event' and not kind.endswith('_event')):
            continue
        ref = re.search(r'\bid\s*=\s*sihaiwater\.(\d+)\b', body)
        if ref:
            bodies[int(ref[1])] = compact(body)
    expect('immediate = { if = { limit = { is_gestalt = no }' in bodies[166]
           and bodies[166].count('sh_supplier_choice = yes') == 2,
           'Keep both supplier choices restricted to non-gestalts')
    # Never score construction. Preserve cleanup of queued callbacks.
    expect(all(triggers[t].startswith('always = no sh_project_safe = yes')
               for t in ('sh_project_open','sh_project_pending'))
           and all('sh_project_pending = yes' in bodies[n] for n in (44,45))
           and all('sh_project_open = yes' in bodies[n] for n in (40,41,42,43,261))
           and 'always = no' in bodies[260]
           and 'always = yes } sh_drop_project = yes if = { limit = { has_country_flag = sh_dev_live } sh_dev_stop = yes }' in bodies[6]
           and 'sh_dev_live always = no' in triggers['sh_dev_same']
           and 'is_nomadic = no always = no' in effects['sh_dev_district']
           and '} sh_dev_clear_site = { WHO = from } from = { sh_dev_stop = yes }' in bodies[232],
           'Review construction handoff and old project cleanup')
    for n,guard,cleanup in [(495,'sh_jobs60_same',None),(496,'sh_jobs60_same','clear_variable = sh_jobs42_base'),
                            (513,'sh_jobs66_stable','remove_planet_flag = sh_jobs47_pending'),
                            (7237,'sh_jobs66_stable','remove_planet_flag = sh_jobs72_window')]:
        marker='from = { always = no } '+guard+' = yes'
        expect(marker in bodies[n] and (not cleanup or cleanup in bodies[n].split(marker,1)[1]),
               'Review employment handoff at '+str(n))
    # Keep diplomatic stance and supplier decisions independent of economic control.

    for key in ('sh_staff28_room','sh_ore28_case','sh_ore28_funds','sh_sup_opportunity',
                'sh_research_site_ready','sh_world_program'):
        expect(triggers[key].startswith(disabled),'Review delegated action '+key)
    for key,scope in [('sh_ore28_start','owner'),('sh_ore28_result','from'),('sh_ore28_reconsider','from'),
                      ('sh_specialise_world','root'),('sh_redirect_world','root')]:
        expect(effects[key].count(scope+' = { '+disabled)==(2 if key=='sh_ore28_start' else 1),
               'Review delegated colony scope '+key)
    expect('limit = { '+disabled+'sh_sup_budget = yes sh_sup_due = yes }' in effects['sh_sup_assess']
           and 'limit = { '+disabled+'sh_return29_affordable = yes }' in effects['sh_return29_compare'],
           'Review delegated trade policy switches')
    stance = read(base/'policies'/'00_policies.txt').split('diplomatic_stance = {',1)[1]
    expect('sh_domestic79_hearing = yes sh_bill_safe = yes OR = { sh_show79 = yes sh_retreat79 = yes } } log = sh_court79 = yes'
           in bodies[142] and 'can_change_policy = diplomatic_stance' in triggers['sh_domestic79_hearing']
           and 'set_policy = { policy = diplomatic_stance option = $STANCE$ cooldown = yes }' in effects['sh_execute_stance']
           and 'flag = sh_court79_rest days = 360' in effects['sh_court79'], 'Review domestic stance review')
    for gate,option in [('sh_show79','diplo_stance_belligerent'),('sh_retreat79','diplo_stance_isolationist')]:
        expect('name = "'+option+'"' in stance
               and 'can_set_policy = { policy = diplomatic_stance option = '+option+' }' in triggers[gate]
               and 'factor = 0 '+gate+' = no' in effects['sh_court79']
               and 'sh_execute_stance = { STANCE = '+option+' }' in effects['sh_court79']
               and 'has_country_flag = sh_switched_'+option+' has_policy_flag = '+option in bodies[151],
               'Review guarded stance '+option)
    intel = ' = { who = from intel = intel_economy_relative_power }'
    expect('intel_economy_relative_power' in folder(base/'intel_categories')
           and 'has_intel'+intel+' NOT = { has_stale_intel'+intel+' }' in triggers['sh_margin79_peer']
           and 'has_country_flag = sh_margin79_rest' in triggers['sh_margin79_peer'],
           'Review supplier competition evidence')
    for num,gate,surplus in [(4,'sh_margin79_minerals','sh_surplus'), (182,'sh_margin79_initial','sh_vendor_surplus')]:
        expect(surplus+' = yes' in triggers[gate] and 'sh_margin79_peer = yes' in triggers[gate]
               and 'factor = 0.5 '+gate+' = yes sh_rep28_reliable = { PEER = from }' in bodies[num]
               and 'flag = sh_margin79_rest days = 1080' in bodies[num], 'Review supplier refusal '+gate)
    expect('flag = sh_margin79_initial_deep days = 115' in effects['sh_store_question']
           and 'has_country_flag = sh_margin79_initial_deep sh_offer_still_holds = yes sh_margin79_deep = no sh_margin79_peer = yes'
           in triggers['sh_margin79_contracted']
           and 'factor = 0 sh_margin79_contracted = no } modifier = { factor = 0 sh_quote67_reserve = yes }' in bodies[195]
           and 'flag = sh_withheld@from days = 1080 } from = { country_event = { id = sihaiwater.197 days = 8 scopes = { from = root } } }'
           in bodies[195], 'Review supplier withdrawal receipt')
    print('Economic actions disabled. Two stance options and three supplier decisions checked.')
    expect(all('always = no' in triggers[t] for t in ('sh_industry_room','sh_policy36_production'))
           and 'sh_policy36_production = yes' in triggers['sh_demobilize']
           and 'sh_policy36_production = yes sh_industry_room = yes' in effects['sh_shift_industry']
           and 'limit = { has_country_flag = sh_conversion always = yes } sh_end_conversion = yes remove_country_flag = sh_ind33_check' in bodies[70]
           and bodies[70].index('sh_end_conversion = yes') < bodies[70].index('sh_arms35_review = yes'),
           'Review production policy restrictions')
    expect('has_country_flag = sh_conversion' in triggers['sh_demobilize']
           and 'sh_demobilize = yes' in bodies[14]
           and all('sh_ind33_pause days = 3600' in bodies[i] for i in (70,71))
           and 'sh_trade33_yield days = 3960' in effects['sh_trade33_pause']
           and sum('NOT = { has_country_flag = sh_trade33_yield }' in t
                   for t in triggers.values()) == 2, 'Check policy ownership and release')
    # Compare each actual pact with its own stock opinion on the observer.
    # A single on_commercial_pact_broken callback does not establish direction.
    topics = (
        ('defence','defensive_pact','defensive_pact',7200),
        ('peace','non_aggression_pact','non_aggression_pact',7200),
        ('science','research_agreement','research_pact',5400),
        ('trade','commercial_pact','commercial_pact',5400),
    )
    expect({k for k,v in links if v=='sihaiwater.427'} == {'on_sign_'+t[2] for t in topics}
           and ('on_yearly_pulse_country','sihaiwater.429') in links
           and ('on_commercial_pact_broken','sihaiwater.2') in links
           and all(ids['sihaiwater.'+str(n)]=='country_event' for n in range(427,431)),
           'Review bilateral signing and annual observation hooks')
    stock_opinions = set(HEADER.findall(folder(base/'opinion_modifiers')))
    start = effects['sh_bond28_record']
    watch = effects['sh_bond28_read']
    def pieces(text, *need):
        for s in need:
            expect(s in text,'Review report declaration '+s)
    # Optional research visit: never query an AI's private willingness in the UI.
    pieces(bodies[560], 'sh_journal59_opt_in = yes', 'random_relation = { limit = { sh_journal59_candidate = yes }',
           'flag = sh_journal59_partner@prev days = 390', 'id = sihaiwater.5900 days = 30 scopes = { from = root }')
    pieces(triggers['sh_journal59_link'], 'has_communications = root', 'has_research_agreement = root',
           'has_truce = root', 'can_control_access_for = root', 'can_control_access_for = prev')
    pieces(triggers['sh_journal59_candidate'],'is_neighbor_of = root','sh_journal59_link = yes',
           'OR = { has_closed_borders = root root = { has_closed_borders = prev } }')
    for key in ('sh_route28_quiet','sh_route28_mail','sh_kin28_mail_recent','sh_trade28_mail','sh_dispatch28_mail','sh_aid28_mail'):
        for block in (triggers['sh_journal59_mail_free'],bodies[303]):
            pieces(block,'has_country_flag = '+key)
    check_player_border(bodies, triggers, effects, links)
    pieces(triggers['sh_journal59_opt_in'],'sh_journal59_mail_free = yes','sh_player28_peer = yes')
    expect([k for k,v in links if v=='sihaiwater.301']==['on_sign_commercial_pact'],
           'A research signature must not start or reset the commercial appointment')
    pieces(bodies[301], 'id = sihaiwater.302 days = 100 scopes = { from = from }',
           'id = sihaiwater.302 days = 100 scopes = { from = root }')
    pieces(bodies[143],'has_commercial_pact = from','has_research_agreement = from','NOT = { is_at_war_with = from }')
    pieces(effects['sh_route28_send'],'sh_route74_inbound@root days = 6')
    pieces(bodies[302],'flag = sh_route74_signed@from value > 10','has_commercial_pact = from','id = sihaiwater.7420 scopes = { from = from }')
    pieces(triggers['sh_access_candidate'],'sh_journal59_offer@prev','sh_route74_inbound@prev')
    pieces(bodies[5900],'sh_028_active = yes','sh_journal59_mail_free = yes','has_research_agreement = from',
           'has_country_flag = sh_journal59_partner@root','id = sihaiwater.7420 scopes = { from = from }')
    pieces(bodies[7420],'sh_player28_invite = yes','NOT = { has_country_flag = sh_journal59_offer@from }',
           'flag = sh_journal59_offer@from days = 360 } random_list')
    pieces(triggers['sh_journal59_same'],'sh_journal59_link = yes','has_country_flag = sh_journal59_partner@prev')
    pieces(triggers['sh_journal39_met'],'sh_journal59_same = yes','NOT = { has_closed_borders = root }',
           'NOT = { has_closed_borders = prev }')
    pieces(bodies[564],'flag = sh_journal39_cooldown days = 391','id = sihaiwater.561 days = 180','id = sihaiwater.562 days = 360')
    pieces(bodies[561],'flag = sh_journal59_low days = 205')
    pieces(bodies[562],'NOR = { has_country_flag = sh_journal39_half has_country_flag = sh_journal59_low }')
    for n in (562,563):
        pieces(bodies[n],'remove_country_flag = sh_journal59_visit','remove_country_flag = sh_journal59_low')
    expect(all('set_closed_borders' not in bodies[n] for n in (560,561,562,563,564,5900)),
           'A player visit must never change access')
    # A pact with another neighbour cannot satisfy this voluntary project.
    pieces(triggers['sh_journal69_start'],'count_relation = { limit = { sh_journal69_candidate = yes } count = 1 }')
    pieces(triggers['sh_journal69_candidate'],'is_improving_relations_with = prev','has_non_aggression_pact = root')
    pieces(triggers['sh_journal78_start'],'has_country_flag = sh_journal78_window','sh_journal59_mail_free = yes',
           'count_relation = { limit = { sh_journal78_peer = yes } count = 1 }')
    pieces(triggers['sh_journal78_peer'],'sh_journal59_candidate = yes','has_non_aggression_pact = root',
           'root = { has_country_flag = sh_journal78_witness@prev }')
    pieces(bodies[560],'sh_journal78_start = yes','flag = sh_journal78_return days = 390',
           'flag = sh_journal59_partner@prev days = 390','id = sihaiwater.5900 days = 30 scopes = { from = root }')
    pieces(bodies[564],'remove_country_flag = sh_journal78_window','flag = sh_journal39_cooldown days = 391')
    for n in (561,562):
        pieces(bodies[n],'any_relation = { sh_journal78_identified = yes }')
    pieces(bodies[5900],'NOT = { has_country_flag = sh_journal78_return } has_non_aggression_pact = root')
    pieces(triggers['sh_journal39_met'],'root = { NOT = { has_country_flag = sh_journal78_return } } has_non_aggression_pact = root')
    pieces(bodies[562],'flag = sh_journal78_window days = 360','flag = sh_journal78_witness@prev days = 360')
    # A field visit follows a verified pact. The scope of an actual fleet
    # entry matters, as does the direction of both bilateral callbacks.
    for n, hooks in ((13400, {'on_entering_system_fleet'}),
                     (13402, {'on_post_communications_established_always_fire','on_sign_non_aggression_pact'}),
                     (13403, {'on_sign_research_pact'})):
        ref='sihaiwater.'+str(n)
        expect({k for k,v in links if v==ref}==hooks and ids[ref]==('fleet_event' if n==13400 else 'country_event'),
               'Check fieldwork hook and scope '+ref)
    pieces(triggers['sh_journal134_start'],'has_country_flag = sh_journal78_window',
           'count_relation = { limit = { sh_journal134_candidate = yes } count = 1 }')
    pieces(triggers['sh_journal134_candidate'],'has_country_flag = sh_journal78_witness@prev',
           'is_neighbor_of = root','sh_journal134_open = yes')
    pieces(triggers['sh_journal134_open'],'sh_journal59_link = yes','has_non_aggression_pact = root',
           'NOT = { has_closed_borders = root }','root = { NOT = { has_closed_borders = prev } }')
    pieces(bodies[560],'flag = sh_journal134_field days = 390','sh_journal134_start = yes')
    pieces(bodies[13400],'owner = { sh_journal134_recording = yes }','is_leased = no',
           'is_ship_class = shipclass_science_ship','is_cloaked = no','is_controlled_by = owner',
           'leader = { leader_class = scientist is_owned_by = root.owner }',
           'owner = { has_country_flag = sh_journal59_partner@from.owner }',
           'id = sihaiwater.13401 scopes = { from = from.owner fromfrom = root }')
    pieces(bodies[13401],'from = { sh_journal134_partner = yes }','solar_system = { is_owned_by = from }',
           'is_owned_by = root','is_controlled_by = root','flag = sh_journal134_arrived days = 390')
    for n,gate in ((13402,'history'),(13403,'contract')):
        key='sh_journal134_'+gate
        pieces(bodies[n],key+' = { PEER = from }','from = { '+key+' = { PEER = root } }',
               'sh_journal134_invalidate = yes')
    for n in (561,562):
        pieces(bodies[n],'sh_journal134_current = yes','has_country_flag = sh_journal134_arrived')
    pieces(bodies[562],'has_country_flag = sh_journal39_half sh_journal134_current = yes',
           'SIHAI_JOURNAL_FIELD_DONE','SIHAI_JOURNAL_FIELD_MISS')
    for n in (562,563,6901):
        pieces(bodies[n],'sh_journal134_clear = yes')
    for n in (563,6901):
        pieces(bodies[n],'remove_country_flag = sh_journal78_return','remove_country_flag = sh_journal78_window')
    pieces(bodies[560],'sh_journal69_start = yes','flag = sh_journal69_neighbor@prev days = 390')
    pieces(triggers['sh_journal69_receipt'],'has_country_flag = sh_journal69_neighbor@$PEER$','has_country_flag = sh_journal69_pact')
    pieces(bodies[6900],'has_global_flag = sh_runtime40_ready','sh_journal69_receipt = { PEER = from }',
           'from = { sh_journal69_receipt = { PEER = root } }')
    pieces(triggers['sh_journal39_met'],'has_country_flag = sh_journal69_signed',
           'any_relation = { sh_journal69_target = yes has_non_aggression_pact = root }')
    for n in (561,562):
        pieces(bodies[n],'sh_journal69_known = no')
    for n in (562,563,6901):
        pieces(bodies[n],'remove_country_flag = sh_journal69_pact','remove_country_flag = sh_journal69_signed')
    # No inferred enemy totals. A dated observation of domestic fleet power
    # precedes the new relative sample and is never borrowed by a third party.
    trend=effects['sh_trend_observe']
    expect(trend.index('sh_trend69_measure = yes') < trend.index('sh_trend_sample = { AXIS = fleet'),
           'Old relative observation must still be present')
    pieces(effects['sh_trend69_measure'],'has_country_flag = sh_trend69_peer@from',
           'which = sh_trend69_floor value = trigger:fleet_power','which = sh_trend69_floor value = 0.80',
           'which = sh_trend69_high value = 1.20')
    pieces(bodies[6392],'flag = sh_mask69_recheck@from days = 295')
    pieces(effects['sh_mask45_review'],'flag = sh_mask69_recheck@prev value > 35',
           'flag = sh_mask45_peer@prev value > 35','which = sh_mask69_power value = 1.15','flag = sh_mask45_surge days = 35')
    pieces(triggers['sh_mask45_build'],'has_country_flag = sh_mask39_lock',
           'is_variable_set = sh_mask69_power','which = sh_mask69_power value <= trigger:fleet_power')
    pieces(effects['sh_campaign_recheck'],'sh_trend69_suspend = yes')
    pieces(bodies[11],'sh_consult70_window = yes sh_inquest28_can_ask = yes',
           'sh_consult70_offer = yes','sh_inquest28_wait = yes AND = { has_country_flag = sh_consult70_open NOT = { has_country_flag = sh_inquest28_lock } OR = { has_country_flag = sh_consult70_ai@from has_country_flag = sh_consult70_human@from }')
    pieces(triggers['sh_consult70_window'],'has_country_flag = sh_edge_gap')
    pieces(effects['sh_consult70_offer'],'id = sihaiwater.7010 days = 10 scopes = { from = root fromfrom = from }',
           'flag = sh_consult70_rest days = 720')
    pieces(triggers['sh_consult70_reply'],'has_defensive_pact = from','has_intel = { who = fromfrom intel = relative_fleet }',
           'NOT = { has_stale_intel = { who = fromfrom intel = relative_fleet } }')
    pieces(bodies[433],'sh_consult70_review = yes','sh_consult70_keep = yes')
    pieces(triggers['sh_probe_cost'],'has_country_flag = sh_envoy28_open','has_country_flag = sh_market_review')
    pieces(triggers['sh_ore28_expand'],'sh_staff70_other = { OTHER = technician }',
           'sh_staff70_union = { JOB = miner OTHER = technician BOTH = 250 }',
           'free_amenities >= 125','miner_is_thermoforger_trigger = yes')
    pieces(triggers['sh_mig70_pair'],'sh_mig70_actor = yes','has_country_flag = sh_bond28_ai@from',
           'has_diplo_migration_treaty = from','has_diplo_migration_treaty = root')
    pieces(triggers['sh_mig70_room'],'sh_mode30_civil = yes','sh_executive_room = yes',
           'has_defensive_pact = from','has_truce = from','opinion = { who = from value < 0 }')
    pieces(bodies[7021],'has_global_flag = sh_runtime40_ready','sh_mig70_room = yes',
           'sh_mig70_incident = yes','sh_mig70_breaches = yes','sh_mig70_decide = yes')
    # A correction survives repeat readings. Withdraw trends independently of memory.
    pieces(effects['sh_est28_record'],'has_country_flag = sh_est28_seen@$PEER$',
           'remove_country_flag = sh_est28_revised@$PEER$ set_timed_country_flag = { flag = sh_est28_revised@$PEER$ days = 900 }')
    expect(effects['sh_est28_record'].count('remove_country_flag = sh_est28_revised@$PEER$') == 1,
           'A repeated reading must not reset a correction')
    pieces(triggers['sh_trend_fresh'],'has_communications = $PEER$ has_intel =','NOT = { has_stale_intel =')
    pieces(triggers['sh_trend_still_down'],'NOT = { has_commercial_pact = $PEER$ }')
    pieces(effects['sh_view28_fleet_end'],'NOT = { sh_trend_fresh = { PEER = $PEER$ INTEL = relative_fleet } }',
           'sh_trend_clear_axis = { AXIS = fleet')
    for axis in ('fleet','technology','economy'):
        pieces(effects['sh_view28_deescalate'],'sh_trend_clear_axis = { AXIS = '+axis+' PEER = $PEER$ }')
    # An interrupted source or an already spent reply cannot authorize a new response.
    pieces(effects['sh_offer_warning'],'flag = sh_warning59_live days = 163')
    pieces(effects['sh_cancel_bulletin'],'remove_country_flag = sh_warning59_live')
    for block in (triggers['sh_warnable'],triggers['sh_warning59_first'],triggers['sh_bulletin_mandate'],
                  triggers['sh_verified_front'],effects['sh_check_warning'],bodies[306],bodies[202],bodies[205]):
        pieces(block,'has_country_flag = sh_warning59_live')
    pieces(bodies[33],'remove_country_flag = sh_consider_inquiry','remove_country_flag = sh_confirming')
    pieces(bodies[205],'flag = sh_answer59_to@from days = 12')
    pieces(triggers['sh_bulletin_reply'],'has_country_flag = sh_answer59_to@root')
    for n in (206,207):
        pieces(bodies[n],'sh_bulletin_reply = yes','from = { remove_country_flag = sh_answer59_to@root }')
    pieces(effects['sh_forget_bulletin'],'remove_country_flag = sh_answer59_to@$PEER$')
    # The 145-day token is observable until after settlement on day 126.
    pieces(triggers['sh_quote59_open'],'flag = sh_market_review value > $MIN$', 'flag = sh_market_review@$PEER$ value > $MIN$')
    pieces(triggers['sh_trade28_review'],'sh_quote59_open = { PEER = root MIN = 19 }')
    for block in (triggers['sh_receive_quote_update'],effects['sh_quote28_apply']):
        pieces(block,'sh_quote59_open = { PEER = from MIN = 19 }')
    for wait in (16,1):
        pieces(effects['sh_quote28_receive'], 'sh_quote59_open = { PEER = from MIN = '+str(19+wait)+
               ' } } country_event = { id = sihaiwater.317 days = '+str(wait)+' scopes =')
    pieces(triggers['sh_quote28_budget'],'flag = sh_market_review@prev value > 19')
    pieces(triggers['sh_mineral28_update'],'flag = sh_report value > 90','flag = sh_source@root value > 90')
    for key,pact,_,term in topics:
        flag = 'sh_bond28_'+key+'@from'
        opinion = 'opinion_broke_'+pact
        expect(opinion in stock_opinions, 'Stock opinion missing: '+opinion)
        marker = 'has_opinion_modifier = { who = from modifier = '+opinion+' }'
        check = 'has_'+pact+' = from'
        arm = start.split('limit = { '+check+' }',1)[1].split('days = 10800',1)[0]
        pieces(arm, 'NOT = { '+marker+' }','flag = '+flag)
        case = watch.split('limit = { has_country_flag = '+flag+' }',1)[1].split('else_if = {',1)[0]
        pieces(case, 'limit = { '+marker+' } remove_country_flag = '+flag,
               'if = { limit = { NOT = { '+check+' } }','sh_bond28_note = { TERM = '+str(term)+' }')
        pieces(effects['sh_bond28_stop'],'remove_country_flag = sh_bond28_'+key+'@$PEER$')
        if term == 7200:
            pieces(triggers['sh_bond28_severe'],'sh_bond28_lost_'+key+'@$PEER$',
                   'NOT = { has_'+pact+' = $PEER$ }',marker.replace('from','$PEER$'))
    expect(watch.count('sh_bond28_note =')==4 and watch.count('else_if =')==4,
           'Unexpected extra bond notes or missing silent closure')
    for peer in ('root','from'):
        pieces(bodies[427],'sh_bond28_prime = { PEER = '+peer+' }',
               'sihaiwater.428 days = 2 scopes = { from = '+peer+' }')
        pieces(bodies[2],'sh_bond28_commerce = { PEER = '+peer+' }',
               'sh_bond28_queued@'+peer+' days = 4','sihaiwater.430 days = 2 scopes = { from = '+peer+' }')
    pieces(triggers['sh_bond28_commerce'],'sh_028_active = yes','sh_bond28_trade@$PEER$',
           'NOT = { has_country_flag = sh_bond28_queued@$PEER$ }')
    pieces(bodies[429],'has_country_flag = sh_bond28_live','sh_bond28_watch@prev',
           'NOT = { has_country_flag = sh_bond28_queued@prev }','sihaiwater.430 scopes = { from = prev }')
    for n in (428,430):
        pieces(bodies[n],'sh_bond28_pair = yes','sh_bond28_same = { PEER = from }')
    pieces(triggers['sh_bond28_pair'],'has_communications = from','has_communications = root',
           'NOT = { is_at_war_with = from }','sh_player28_peer = yes')
    pieces(effects['sh_bond28_note'],'sh_rep28_clear_credit = { PEER = from }',
           'timed_flag_days_left = { flag = sh_bond28_caution@from value > $TERM$ }')
    pieces(effects['sh_bond28_repair'],'NOT = { has_country_flag = sh_bond28_recent@from }',
           'sh_bond28_step@from days = 2160','sh_bond28_recent@from days = 360','sh_bond28_relax =')
    pieces(effects['sh_rep28_cooperate'],'sh_bond28_repair = yes','sh_incoming_claim@from',
           'sh_disputed =','sh_attribution =','else_if = { limit = { is_difficulty > 3 }')
    pieces(bodies[198],'sh_rep28_clear_credit = { PEER = root }')
    pieces(bodies[169],'remove_country_flag = sh_hurt28_relief@from')
    for k in ('sh_approach','sh_supplier_choice','sh_request_access'):
        pieces(effects[k],'sh_bond28_wary = { PEER = prev }')
    for k,peer in [('sh_access_candidate','prev'),('sh_player28_invite','from')]:
        pieces(triggers[k],'NOT = { sh_bond28_wary = { PEER = '+peer+' } }')
    pieces(bodies[384], 'exists = fromfrom', 'OR = { is_scope_type = ship is_scope_type = fleet }',
           'exists = fleet fleet = { is_ship_class = shipclass_science_ship is_owned_by = root is_controlled_by = root is_leased = no',
           'from = { is_scope_type = galactic_object exists = solar_system } fromfrom = {',
           'is_leased = no exists = solar_system solar_system = { is_same_value = from.solar_system }', 'is_in_sensor_range_of_country = root',
           'fromfrom = { fleet = { sh_chart28_pair = yes } }')
    # Own priorities cannot be selected by a foreign reply. The same
    # national-interest filter applies to all cooperative stance changes.
    pieces(bodies[125],'sh_course48_stage = yes','sh_mode30_muster = yes has_country_flag = sh_w30_muster','sh_rally48_try = yes')
    pieces(bodies[7101],'sh_course48_before = yes','is_at_war = yes has_country_flag = sh_stage48_defend sh_posture42_guard = yes sh_aid28_outstanding = no } sh_rally48_try = yes')
    expect('sh_stage48_defend' not in bodies[125] and 'sh_course48_before' not in bodies[125],
           'A peaceful vote cannot be the sole place for wartime orders or discard fresh advice')
    pieces(effects['sh_mode30_enter'],'sh_stage48_clear = yes','flag = sh_stage48_defend days = 75',
           'is_at_war = no check_variable = { which = sh_mode30 value = 3 }','flag = sh_stage48_recover days = 75')
    pieces(triggers['sh_national71_free'],'sh_mode30_inputs = yes sh_gap32_ready = yes sh_peace39_clear = yes',
           'sh_direction41_single = yes','has_country_flag = sh_i72_wait')
    expect(bodies[7101].index('sh_course48_before = yes') < bodies[7101].index('sh_input38_forecast = yes')
           < bodies[7101].index('sh_gap32_record') < bodies[7101].index('flag = sh_n71_hearing days = 3')
           < bodies[7101].index('id = sihaiwater.7110') < bodies[7101].index('id = sihaiwater.7102 days = 1'),
           'Check mandate, productive history, proposal and hearing order')
    expect(effects['sh_aim31_choose'].count('sh_course48_term days = 2880') == 4
           and effects['sh_propose'].count('factor = 0 NOT = { has_country_flag = sh_aim31_') == 6,
           'Review multi-year priorities and allowed proposals')
    # Native action lock. Keep emergency release, completion, and retry
    # checks independent of any count of newly declared flags.
    pieces(triggers['sh_executive_room'],'sh_task290_live = no','sh_home_breached','sh_ground_alert','sh_hit_crisis')
    pieces(triggers['sh_task290_live'],'sh_task290_active','sh_plan_midpoint','sh_plan_live')
    pieces(triggers['sh_task290_busy'],'sh_task290_jobs')
    expect('sh_sortie28_live' not in triggers['sh_task290_busy'] and 'sh_rally50_pending' not in triggers['sh_task290_busy'], 'Observation must not prevent investment')
    for watch in ('sh_sortie28_send','sh_rally48_send'):
        expect('sh_strategy_spend' not in effects[watch], 'Observation must not consume an action')
    pieces(effects['sh_gap32_record'],'sh_repair32_tried','sh_aim31_clear = yes')
    for aim in ('edge','exchange','home','lab'):
        gate = 'NOT = { OR = { has_country_flag = sh_skip32_'+aim+' sh_admission39_'+aim+' = no'
        pieces(effects['sh_aim31_choose'],'has_country_flag = sh_advice39_'+aim+' '+gate)
    proposals = [compact(b) for k,b,d in blocks(effects['sh_propose']) if d==1 and k.isdigit()]
    for topic,axis in [('lab','lab'),('civic','home'),('site','edge'),('claim','edge'),('pact','exchange'),('firm','exchange')]:
        matches = [b for b in proposals if 'flag = sh_bill_'+topic+' ' in b]
        expect(len(matches)==1 and 'modifier = { factor = 0 NOT = { has_country_flag = sh_aim31_'+axis+' } }' in matches[0],
               'Review directional veto '+topic)
    for good in ('energy','minerals','food','consumer_goods','alloys'):
        pieces(bodies[7101],'sh_gap32_record = { GOOD = '+good+' }')
    pieces(effects['sh_enact'],'sh_task290_active days = 180','id = sihaiwater.127 days = 150')
    pieces(effects['sh_end_plan'],'sh_task290_release = yes')
    pieces(bodies[6],'sh_task290_live = yes','sh_task290_review = yes')
    pieces(bodies[127],'sh_task290_release = yes')
    pieces(effects['sh_task290_review'],'sh_task290_crisis = yes','sh_risk46 = { MONTHS = 6 }',
           'sh_task290_warning days = 45','remove_country_flag = sh_task290_warning')
    pieces(effects['sh_schedule_return_review'],'sh_late_existing28@from','id = sihaiwater.192 days = 260','id = sihaiwater.191 days = 260')
    pieces(effects['sh_staff31_apply'],'sh_jobs47_pending days = 105','id = sihaiwater.513 days = 90')
    expect(effects['sh_staff28_evaluate'].index('sh_staff29_hold days = 110') < effects['sh_staff28_evaluate'].index('check_planet_employment = yes'),'Reserve before employment review')
    pieces(effects['sh_rally48_send'],'sh_rally50_pending days = 100','sh_rally50_backoff days = 1080')
    pieces(bodies[522],'sh_rally50_capital@root','remove_country_flag = sh_rally50_backoff')
    # One authoritative mode. The plan and the observed receipt may
    # request a transition, never write the state variable themselves.
    state_text = ' '.join(list(effects.values()) + list(bodies.values()))
    expect(state_text.count('set_variable = { which = sh_mode30 ') == 1
           and 'set_variable = { which = sh_mode30 value = $CODE$ }' in effects['sh_mode30_enter']
           and set(re.findall(r'sh_mode30_enter = \{ CODE = (\d+) \}',state_text)) == set('03456'),
           'Review unique FSM writer and reachable transition requests')
    for gate,codes in [('civil','0'),('supply','036'),('build','0'),('defence','456'),('war','56')]:
        rule = triggers['sh_mode30_'+gate]
        expect(set(re.findall(r'which = sh_mode30 value = (\d+)',rule)) == set(codes)
               and 'NOT = { has_country_flag = sh_mode30_valid }' in rule, 'Review FSM admission: '+gate)
        pieces(rule,'sh_unmanaged36 = yes NOT = { has_country_flag = sh_mode30_valid }')
    pieces(triggers['sh_unmanaged36'],'NOT = { has_country_flag = sh_campaign_028 }','is_nomadic = yes')
    pieces(bodies[6],'limit = { sh_028_active = yes is_nomadic = no } sh_mode30_tick = yes if = { limit = { has_country_flag = sh_d35_ready } sh_balance31_review = yes }')
    expect(bodies[6].count('sh_mode30_tick = yes') == 1 and 'sh_basic34_tick' not in bodies[6],
           'Exactly one monthly FSM for all seven levels')
    pieces(effects['sh_basic34_tick'],'sh_mode30_alarm = yes } remove_country_flag = sh_mode30_calm sh_mode30_enter = { CODE = 6 }',
           'is_at_war = yes NOT = { AND = { has_country_flag = sh_mode30_valid check_variable = { which = sh_mode30 value = 6 } } } } sh_mode30_enter = { CODE = 5 }')
    expect('sh_mode30_tick' not in effects['sh_basic34_tick'] and effects['sh_basic34_tick'].count('sh_mode30_enter') == 2, 'Off-cycle escalation only')
    pieces(effects['sh_mode30_tick'],
           'sh_mode30_alarm = yes } remove_country_flag = sh_mode30_calm sh_mode30_enter = { CODE = 6 } } '
           'else_if = { limit = { has_country_flag = sh_mode30_valid check_variable = { which = sh_mode30 value = 6 } '
           'is_at_war = no OR = { has_country_flag = sh118_stabilize sh_risk46 = { MONTHS = 3 } } } remove_country_flag = sh_mode30_calm sh_mode30_enter = { CODE = 6 } } '
           'else_if = { limit = { has_country_flag = sh_mode30_valid check_variable = { which = sh_mode30 value = 6 } '
           'NOT = { has_country_flag = sh_mode30_calm } } set_timed_country_flag = { flag = sh_mode30_calm days = 45 } '
           'sh_mode30_enter = { CODE = 6 } log = } '
           'else_if = { limit = { is_at_war = yes } sh_mode30_enter = { CODE = 5 }')
    pieces(effects['sh_mode30_enter'],'set_variable = { which = sh_mode30 value = $CODE$ } remove_country_flag = sh_mode30_calm')
    entry = effects['sh_mode30_enter']
    pieces(entry, 'is_at_war = no has_country_flag = sh_mode30_rebuild sh_risk46 = { MONTHS = 2 }',
                  'flag = sh118_stabilize days = 90')
    expect(entry.count('flag = sh118_stabilize days =') == 1 and
           entry.index('flag = sh118_stabilize days =') < entry.index('sh_w30_cancel = yes'),
           'Relapse timer belongs only to transition entry')
    pieces(entry,'} if = { limit = { has_country_flag = sh_w30_committed NOT = { check_variable = { which = sh_mode30 value = 4 } } } sh_w30_cancel = yes } remove_country_flag = sh_mode30_valid')
    expect(entry.index('set_variable = { which = sh_mode30') < entry.index('sh_w30_cancel = yes')
           < entry.index('flag = sh_mode30_valid days = 75'), 'Cancel stale objectives before mode renewal')
    pieces(triggers['sh_w30_contact'],
           'has_country_flag = sh_hurt28_scar@prev AND = { OR = { relative_power = { who = prev category = fleet value > equivalent } AND = { has_country_flag = sh_w30_committed has_country_flag = sh_w30_window has_country_flag = sh_w30_target@prev has_country_flag = sh_mode30_valid check_variable = { which = sh_mode30 value = 4 } } } OR = { has_valid_civic = civic_nationalistic_zeal AND = { is_militarist = yes')
    for event in (8,125,487):
        pieces(bodies[event],'sh_basic34_tick = yes')
        expect('sh_mode30_tick' not in bodies[event], 'Extra calm reading outside the monthly pulse')
    pieces(triggers['sh_w98_base'],'is_difficulty > 2')
    for key in ('sh_w98_base', 'sh_w30_target_valid'):
        expect('is_subject = no' not in triggers[key], 'Use target-specific war rights in '+key)
    pieces(triggers['sh_w30_contact'], 'has_claim = prev', 'can_declare_war = { target = prev attacker_war_goal = wg_conquest }')
    pieces(triggers['sh_w30_target_valid'], 'has_country_flag = sh_w30_target@prev } sh_w30_contact = yes')
    pieces(effects['sh_rally48_try'],'sh_aid28_outstanding = no')
    pieces(bodies[521],'sh_aid28_outstanding = no')
    for gate in ('civil','build'):
        pieces(triggers['sh_mode30_'+gate],'sh_peace39_clear = yes')
    pieces(triggers['sh_peace39_clear'],'is_at_war = no NOR = { has_country_flag = sh_home_breached has_country_flag = sh_ground_alert has_country_flag = sh_hit_crisis }')
    # The defence gate already requires mode validity. Compare its inlined
    # mobilization arm with the full admission rule to prevent drift.
    valid = 'has_country_flag = sh_mode30_valid '
    expect(triggers['sh_mode30_muster'].startswith(valid), 'Missing muster validity check')
    muster = triggers['sh_mode30_muster'][len(valid):]
    pieces(triggers['sh_mode30_defence'],
           'AND = { has_country_flag = sh_mode30_valid OR = { '
           'AND = { ' + muster + ' } '
           'AND = { check_variable = { which = sh_mode30 value = 5 } is_at_war = yes } '
           'AND = { check_variable = { which = sh_mode30 value = 6 } OR = { is_at_war = yes')
    pieces(triggers['sh_mode30_muster'],
           'has_country_flag = sh_w30_window has_country_flag = sh_w30_committed sh_peace39_clear = yes sh201_mandate = yes')
    pieces(triggers['sh_posture42_eligible'],
           'has_country_flag = sh_w30_window has_country_flag = sh_w30_committed sh201_mandate = yes')
    expect('sh_make_' not in effects['sh_end_plan'] and 'sh_supply_call' not in effects['sh_end_plan'],
           'Bill cleanup must not cancel a supply emergency')
    pieces(bodies[125],'sh_focus34_year = yes sh_end_plan = yes',
           'sh_balance31_covered = no } sh_cover46 = yes')
    annual = (local.parent/'events'/'sihai_plan.txt').read_text(encoding='utf-8-sig')
    annual = annual.split('id = sihaiwater.125',1)[1].split('SIHAI FRAME end',1)[0]
    pieces(annual,'SIHAI FRAME focus_blocked','SIHAI FRAME focus_free')
    pieces(triggers['sh_first46'],'NOT = { sh_risk46 = { MONTHS = 1 } }')
    pieces(triggers['sh_focus34_exclusive'],'has_country_flag = sh_mode30_valid',
           'check_variable = { which = sh_mode30 value = 6 }','sh_balance31_covered = yes')
    for role in ('target_hulls','target_organics','target_resupply','target_home','mat_focus','staff31_steel','factory_ready'):
        pieces(triggers['sh_'+role], 'sh_focus34_exclusive = no')
    pieces(effects['sh_inspect_industry'],'sh_focus34_exclusive = no has_country_flag = sh_make_$RESOURCE$')
    for good in ('energy','food','minerals','consumer_goods'):
        flag = 'sh_make_'+good
        setter = 'sh_focus34_set_'+good
        expect(state_text.count('flag = '+flag+' days =') == 1, 'Multiple supply writers '+flag)
        pieces(effects[setter],'sh_focus34_clear = yes set_timed_country_flag = { flag = '+flag+' days = 375 }')
        pieces(effects['sh_focus34_clear'],'remove_country_flag = '+flag)
        for route in ('sh_relieve','sh_cover46','sh_focus34_year'):
            pieces(effects[route],setter+' = yes')
        pieces(triggers['sh_balance31_covered'],flag+' sh_due46 = { GOOD = '+good+' MONTHS = 1 }')
        pieces(triggers['sh_target_'+good],flag+' sh_focus34_exclusive = no')
        pieces(annual,'sh_target_'+good+' = yes } log = "SIHAI FRAME focus_'+good)
    print('Annual and emergency supply ownership: four resources and basic state gates checked')
    profiles = [(1.5,.25,2,0,24),(1.25,.6,5,10,18),(1,1,12,25,12),(.9,1.25,15,45,9),
                (.8,1.5,20,65,6),(.65,2,30,85,4),(.5,2.5,50,100,3)]
    keys = ('trust_gain_mult','grudge_mult','memory_years','opportunism_prob','arbitrator_cd')
    choices = [b for k,b,d in blocks(effects['sh_d35_init']) if not d and k in ('if','else_if')]
    expect(len(choices)==7 and ('on_space_battle_lost','sihaiwater.535') in links
           and ('on_space_battle_won','sihaiwater.536') in links,'Difficulty branch or combat hook missing')
    for n,(row,choice) in enumerate(zip(profiles,choices)):
        actual = re.findall(r'set_variable = \{ which = sihai_(\w+) value = ([.0-9]+) \}',choice)
        expect('limit = { is_difficulty = '+str(n)+' }' in choice and
               [(k,float(v)) for k,v in actual]==list(zip(keys,row)), 'Difficulty calibration '+str(n))
        for domain in ('review','refit'):
            days = 30*row[-1] - int(domain=='review')
            pieces(effects['sh_d35_'+domain+'_spent'],
                   f'which = sihai_arbitrator_cd value = {row[-1]} }} }} set_timed_country_flag = {{ flag = sh_d35_{domain}_wait days = {days} }}')
    for n in (1,307):
        pieces(bodies[n],'sh_d35_init = yes')
    pieces(bodies[6],'sh_d35_review_spent = yes sh_d35_arbitrate = yes','sh_coal35_review = yes')
    pieces(effects['sh_d35_arbitrate'],'sh_task290_live = yes','sh_watch_shortfall = yes',
           'sh_stage48_prepare','sh_stage48_execute','sh_mode30_civil = yes')
    pieces(effects['sh_d35_compare'],'sh_tight_$GOOD$ = yes','sh_d35_after value > sh_d35_before')
    for field in keys:
        expect('check_variable = { which = sihai_'+field+' ' in state_text+' '+' '.join(triggers.values()),
               'Unused difficulty variable '+field)
    for n,(row,choice) in enumerate(zip(profiles,choices)):
        signature='LEVEL = '+str(n)+' '+' '.join(k+' = '+str(v) for k,v in zip(('TRUST','GRUDGE','MEMORY','CHANCE','MONTHS'),row))
        pieces(choice,'set_country_flag = sh_d35_ready sh_d77_profile = { '+signature+' }')
    for field,arg in zip(keys,('TRUST','GRUDGE','MEMORY','CHANCE','MONTHS')):
        pieces(effects['sh_d77_profile'],'which = sihai_'+field+' value = $'+arg+'$')
    pieces(bodies[553],'sh_d35_init = yes')
    pieces(bodies[222],'is_difficulty < 2','which = sh_d77_ideology value = value:ideological_strength_difficulty_bonus',
           'which = sh_d77_ideology value = 0','clear_variable = sh_d77_ideology')
    pieces(triggers['sh_d77_due'],'is_variable_set = sihai_arbitrator_cd',
           'sh_due46 = { GOOD = $GOOD$ MONTHS = sihai_arbitrator_cd }')
    for key in ('sh_d35_compare','sh_cover55_feedback'):
        pieces(effects[key],'sh_d77_due = { GOOD = $GOOD$ }','has_country_flag = sh_make_$GOOD$','sh_tight_$GOOD$ = yes')
    for good in ('energy','food','minerals','consumer_goods'):
        pieces(triggers['sh_d35_hold'],f'has_country_flag = sh_d35_failed_{good} has_country_flag = sh_make_{good} sh_tight_{good} = yes')
    pressure=effects['sh_coal35_review']
    expect(pressure.count('sh_coal35_roll = yes')==1 and
           pressure.index('sh_coal35_first@prev value < 26') < pressure.index('has_global_flag = sh_coal77_turn@prev')
           < pressure.index('sh_coal35_roll = yes'), 'Observe before gating one roll')
    pieces(pressure,'sh_coal77_same = { PEER = prev }','sh_coal35_known = { PEER = prev }',
           'flag = sh_coal77_turn@prev days = 270','flag = sh_coal77_invite@prevprev days = 270',
           'sh_coal77_listener = yes','sh_coal35_known = { PEER = prevprev }',
           'sh_coal35_danger = { PEER = prevprev }','sh_coal35_again@prev days = 110')
    roll=effects['sh_coal35_roll']
    expect(roll.index('prev = { is_ai = yes }') < roll.index('random_list = { 25 =') <
           roll.index('random_list = { 45 ='), 'Computer target uses the baseline probability')
    for odds in (10,25,45,65,85):
        pieces(roll,f'random_list = {{ {odds} = {{ sh_coal35_commit = yes }} {100-odds} = {{ }} }}')
    pieces(roll,'sihai_opportunism_prob value = 100 } } sh_coal35_commit = yes')
    for key in ('sh_access_both','sh_route39_kept','sh_route56_endorsed'):
        credit=triggers['sh_route56_credit']
        expect(credit.index(key+'@$PEER$') < credit.index('is_difficulty < 2'),'Credit requires '+key)
    for key in ('sh_gap35','sh_route39_kept','sh_route39_repair','sh_route39_repeat','sh_route39_receipt','sh_route56_endorsed'):
        pieces(triggers['sh_contact_memory'],'has_country_flag = '+key+'@$PEER$')
        pieces(effects['sh_clear_quote_memory' if key=='sh_route39_receipt' else 'sh_forget_stakes'],'remove_country_flag = '+key+'@$PEER$')
    for body,peer in ((effects['sh_request_access'],'prev'),(bodies[7420],'from')):
        pieces(body,'NOT = { sh_credit35 = { PEER = '+peer+' } } NOT = { sh_gap35_live = { PEER = '+peer+' } }')
    armed=bodies[187].split('sh_d35_refit_spent = yes')[0]
    expect('sh_d35_refit_spent = yes' in bodies[187] and armed.count('sh_arsenal_permitted =')==4
           and armed.count('sh_missile_choice = yes')==1 and armed.count('sh_craft_choice =')==2,
           'Check all refit alternatives before charging review')
    pieces(armed,'sh_refit_means = yes')
    pieces(triggers['sh_refit_means'],'sh_posture42_reserve = yes')
    pieces(triggers['sh_refit28_room'],'sh_mode30_alarm = no','sh_posture42_reserve = yes',
           'sh_war71_preserve = no','sh_restore39_damage = yes')
    pieces(triggers['sh152_refit_stock'],'country_uses_bio_ships = no has_resource = { type = alloys amount > 1200 }',
           'country_uses_bio_ships = yes has_resource = { type = food amount > 1500 }')
    pieces(triggers['sh152_refit_gap'],'has_country_flag = sh_refit28_due has_country_flag = sh_refit28_lock',
           'timed_flag_days_left = { flag = sh_refit28_due value <= 134 }',
           'timed_flag_days_left = { flag = sh_refit28_due value > 14 }',
           'sh152_refit_stock = no','type = alloys amount > 1100','type = food amount > 1400',
           'sh_refit28_room = yes sh_executive_room = yes sh_refit141_yard = yes sh156_build_clear = yes',
           'OR = { NOT = { has_country_flag = sh_refit28_launch } AND = { sh_refit137_tracked = yes sh155_receipts_cover = no } } sh155_refit_capacity = yes')
    expect(triggers['sh152_refit_gap'].count('sh_refit28_launch')==1,
           'Do not discard partial deliveries before checking the remaining shortfall')
    pieces(triggers['sh155_receipts_cover'],
           'OR = { AND = { has_country_flag = sh_refit141_pair sh_refit141_two_serving = yes } AND = { NOT = { has_country_flag = sh_refit141_pair } sh_refit137_serving = yes } }')
    pieces(triggers['sh_refit28_replace'],'NOT = { has_country_flag = sh_refit28_launch } sh155_refit_capacity = yes')
    for consumer in (bodies[282], *(triggers['sh_bid33_sh_refit28_'+k] for k in
                                       ('build_alloys','build_food','upgrade_alloys'))):
        pieces(consumer,'sh_refit28_room = yes sh152_refit_stock = yes')
    fit=effects['sh_adapt_ship']
    expect(fit.index('set_policy =') < fit.index('has_country_flag = $CURRENT$ NOT = { can_change_policy = $POLICY$ }') <
           fit.index('flag = sh_arsenal_rest days = 720'), 'Only a confirmed change starts the observation lock')
    pieces(effects['sh_arms35_review'],'has_country_flag = sh_screen_lock has_policy_flag = fleet_doctrine_phalanx',
           'remove_country_flag = sh_line_refit')
    print('Seven difficulty profiles: 35 values, review intervals, admission and receipt routes checked')
    pieces(effects['sh_balance31_review'],'sh_balance31_covered = no','sh_risk46 = { MONTHS = 2 }','sh_cover46 = yes')
    pieces(triggers['sh_first46'],'NOT = { sh_risk46 = { MONTHS = 2 } }')
    for good in ('energy','food','minerals','consumer_goods'):
        pieces(triggers['sh_balance31_covered'],'sh_make_'+good+' sh_due46 = { GOOD = '+good+' MONTHS = 2 }')
        pieces(triggers['sh_target_'+good],'sh_mode30_supply = yes','sh_mode30_war = yes')
    for send,eligible,receipt in [('sh_sortie28_send','sh_sortie28_fleet',445),('sh_rally48_send','sh_rally48_wing',522)]:
        pieces(effects[send],'flag = sh_move31_unconfirmed@owner days = 1440')
        pieces(triggers[eligible],'NOT = { has_fleet_flag = sh_move31_unconfirmed@owner }')
        pieces(bodies[receipt],'remove_fleet_flag = sh_move31_unconfirmed@owner')
    pieces(effects['sh_jobs42_read'],'sh_j31_first_$JOB$@from days = 245','sh_j31_short_$RESOURCE$@from days = 720')
    pieces(effects['sh_jobs47_check'],'sh_j31_retry_$JOB$@from days = 1800')
    frame = read(local.parent/'events'/'sihai_plan.txt').split('id = sihaiwater.125',1)[1].split('\n}',1)[0]
    pieces(frame,'SIHAI FRAME open [Root.GetName]', 'SIHAI FRAME end34 [Root.GetName]')
    pieces(triggers['sh_mode30_civil'],'sh_task290_live = no',
           'NOT = { AND = { '+triggers['sh_mode30_inputs'].strip()+' } }')
    pieces(effects['sh_mode30_tick'],'sh_mode30_low days = 45','sh_mode30_sustained days = 45',
           'check_variable = { which = sh_mode30 value = 3 } has_country_flag = sh_mode30_low',
           'has_country_flag = sh_mode30_calm has_country_flag = sh_mode30_low')
    pieces(bodies[191],'remove_country_flag = sh_missed_grant@from')
    expect('id = sihaiwater.192' not in bodies[191], 'Do not reschedule the second access check')
    pieces(effects['sh_mode30_tick'],'sh_mode30_calm days = 45','sh_mode30_rebuild days = 90',
           'sh_mode30_alarm = yes','sh_task290_live = yes','sh_w30_still = no')
    pieces(effects['sh_mode30_tick'],'sh_w30_hold days = 45','sh_w30_target_valid = no')

    pieces(triggers['sh_w30_contact'],'has_claim = prev','has_truce = prev','sh_trend_fresh = { PEER = prev INTEL = relative_fleet }',
           'can_declare_war = { target = prev attacker_war_goal = wg_conquest }')
    pieces(triggers['sh_rally48_ready'],'sh_w30_still = yes')
    pieces(bodies[125], 'sh_temper31_init = yes if = { limit = { sh_mode30_alarm = no sh_urgent_front = no NAND = { is_difficulty > 3 sh_risk46 = { MONTHS = 24 } } } sh_w30_plan = yes } if = { limit = { sh_mode30_muster = no } sh_aim31_choose = yes }')
    pieces(bodies[125],'sh_mode30_muster = no } sh_course48_stage = yes')
    expect(bodies[125].index('sh_mobilize = yes') < bodies[125].index('else_if = { limit = { sh_mode30_muster = yes }')
           < bodies[125].index('sh_bill_ready = yes') < bodies[125].index('sh_rally48_try = yes'),
           'Annual mobilization must skip civilian approvals after emergency checks')
    expect(bodies[125].count('sh_w30_plan = yes')==1,'One annual muster draw')
    for name in ('sh_w98_base','sh_w30_target_valid'):
        pieces(triggers[name],'sh_w89_mandate = yes')
    pieces(triggers['sh_w89_mandate'],'NOR = { has_country_flag = sh_aim31_home has_country_flag = sh_aim31_lab has_country_flag = sh_aim31_exchange','has_country_flag = sh_mask80_orders')
    expect('sh_mask80_hidden' not in triggers['sh_w89_mandate'], 'Concealment alone cannot block readiness')
    pieces(triggers['sh_w30_contact'],'OR = { has_country_flag = sh_aim31_edge relative_power = { who = prev category = fleet value > equivalent } }','has_country_flag = sh_hurt28_invaded@prev')
    pieces(effects['sh_w98_commit'],'sh_w30_target@prev days = 350','sh_w30_rest days = 730')
    pieces(effects['sh_w98_commit'],
           'remove_country_flag = sh201_independent if = { limit = { is_subject = yes exists = overlord } '
           'set_timed_country_flag = { flag = sh_w134_liege@root.overlord days = 350 } } '
           'else_if = { limit = { is_subject = no } set_timed_country_flag = { flag = sh201_independent days = 350 } }')
    pieces(effects['sh_w30_plan'], 'has_country_flag = sh_strategy_rest } sh201_mandate = yes }')
    pieces(effects['sh_w30_cancel'], 'remove_country_flag = sh201_independent')
    pieces(effects['sh_assess_visible'],'flag = sh_parity@from days = 730')
    pieces(triggers['sh150_frontier_interest'],
           'has_country_flag = sh_aim31_edge has_country_flag = sh_parity@$PEER$ '
           'NOR = { has_country_flag = sh_outmatched@$PEER$ has_country_flag = sh_lost_to@$PEER$ '
           'has_country_flag = sh_w30_costly@$PEER$ has_country_flag = sh_worsening@$PEER$ } '
           'OR = { is_militarist = yes AND = { OR = { is_authoritarian = yes '
           'has_valid_civic = civic_nationalistic_zeal has_valid_civic = civic_barbaric_despoilers } '
           'relative_power = { who = $PEER$ category = fleet value > equivalent } } }')
    pieces(triggers['sh_w30_contact'],'has_communications = prev has_claim = prev',
           'sh_trend_fresh = { PEER = prev INTEL = relative_fleet } relative_power = { who = prev category = fleet value >= equivalent }',
           'NOT = { has_country_flag = sh_hurt28_relief@prev } OR = { AND = { is_militarist = yes',
           'has_country_flag = sh_hurt28_humiliated@prev sh150_frontier_interest = { PEER = prev }',
           'can_declare_war = { target = prev attacker_war_goal = wg_conquest }')
    pieces(triggers['sh_w30_contact'], 'sh_w145_viable = { PEER = prev }',
           'is_militarist = yes has_country_flag = sh_fleet_flip@prev has_country_flag = sh_parity@prev '
           'relative_power = { who = prev category = fleet value > equivalent }')
    expect('sh_worsening@prev' not in triggers['sh_w30_contact']
           and triggers['sh_w145_viable'] == 'exists = $PEER$', 'No offensive use of a live defensive alarm')
    pieces(effects['sh_mode30_tick'],'has_country_flag = sh_w30_hold NAND = { '
           'has_country_flag = sh_aim31_edge sh_w98_stock = no sh_w98_consider = yes }')
    pieces(bodies[135],'sh_account28_rival = yes } remove_country_flag = sh_w130_recent_observe@from '
           'remove_country_flag = sh_w130_recent_contest@from set_timed_country_flag = { flag = sh145_claim@from days = 720 }')
    pieces(effects['sh_forget_stakes'],'remove_country_flag = sh145_claim@$PEER$')
    pieces(effects['sh_w30_plan'],'factor = 2 root = { has_country_flag = sh145_claim@prev }',
           'has_country_flag = sh_hurt28_scar@prev has_country_flag = sh145_claim@prev')
    pieces(effects['sh_rally48_try'],'is_at_war = no has_country_flag = sh_w30_muster '
           'NOT = { has_country_flag = sh_w30_hold } sh_w30_still = yes sh_posture42_hold = no } '
           'run_ai_strategic_data = yes')
    expect(effects['sh_rally48_try'].count('run_ai_strategic_data')==1, 'Recompute once on admission')
    expect(triggers['sh_w30_ready']=='sh_w98_base = yes sh_w98_stock = yes','Only funded plans can execute')
    pieces(triggers['sh_w98_stock'],'type = alloys amount > 450','type = food amount > 650')
    pieces(triggers['sh_w98_base'],'sh_treasury = yes','sh_guard61_yard = yes','resource = alloys value > 4','resource = food value > 6')
    pieces(triggers['sh_w98_consider'],'sh_w98_base = yes OR = { sh_w98_stock = yes AND = { has_country_flag = sh_aim31_edge')
    pieces(effects['sh_w30_plan'],'sh_w98_consider = yes','limit = { sh_w30_ready = yes } sh_w98_commit = yes sh_mode30_enter = { CODE = 4 }',
           'flag = sh_w98_wait days = 190 } country_event = { id = sihaiwater.9801 days = 180 scopes = { from = prev }')
    pieces(bodies[125],'flag = sh_cycle_lock days = 270')
    pieces(triggers['sh150_review_preempted'],'NOT = { has_country_flag = sh_aim31_edge }',
           'NOT = { has_country_flag = sh_mode30_valid } NOT = { check_variable = { which = sh_mode30 value = 0 } } '
           'sh_d35_hold = yes sh_peace39_clear = no sh_task290_live = yes has_country_flag = sh_n71_committed',
           'sh_mode30_alarm = yes sh_urgent_front = yes sh_free = no sh_task290_busy = yes',
           'has_country_flag = sh_w30_rest has_country_flag = sh_strategy_rest has_country_flag = sh_n71_hearing has_country_flag = sh_w30_committed')
    pieces(bodies[9801],'remove_country_flag = sh_w98_wait','sh150_review_preempted = yes',
           'exists = from is_neighbor_of = from from = { sh_w30_contact = yes }','sh_w30_ready = no',
           'sh150_muster_yard = no','sh_risk46 = { MONTHS = 24 }','from = { root = { sh_w98_commit = yes } } sh_mode30_enter = { CODE = 4 }')
    pieces(bodies[9801],'sh_mode30_enter = { CODE = 4 } if = { limit = { sh_mode30_muster = yes has_country_flag = sh_w30_muster } sh_rally48_try = yes }')
    pieces(effects['sh_w30_plan'],'flag = sh_w142_review@prev days = 190')
    pieces(effects['sh_w30_plan'],'flag = sh151_review_liege@root.overlord days = 190',
           'is_subject = no } set_timed_country_flag = { flag = sh151_review_independent days = 190')
    pieces(triggers['sh151_review_rights'],'is_subject = no has_country_flag = sh151_review_independent',
           'is_subject = yes exists = overlord has_country_flag = sh151_review_liege@root.overlord',
           '$PEER$ = { NOR = { is_same_value = root.overlord has_overlord = root has_overlord = root.overlord } }',
           'is_same_value = root sh201_mandate = yes')
    pieces(bodies[9801],'sh151_review_rights = { PEER = from }','sh_mode30_civil = no sh_w30_ready = no')
    expect(not any(key in triggers['sh150_review_preempted'] for key in
                   ('sh_mode30_civil', 'sh_course48_short', 'sh_stage48_prepare')),
           'Preparation may not veto the market purchase for that shortage')
    pieces(bodies[125],'sh_mask80_hidden = yes NOT = { has_country_flag = sh_w98_wait }')
    expect(bodies[125].index('sh_mode30_muster = yes } log =') <
           bodies[125].index('else_if = { limit = { has_country_flag = sh_w98_wait }') <
           bodies[125].index('sh_input74_mandate = yes'),'Do not award two votes for one material shortage')
    pieces(bodies[9801], 'has_country_flag = sh_w98_wait exists = from has_country_flag = sh_w142_review@from',
           'remove_country_flag = sh_w142_review@from remove_country_flag = sh_w98_wait')
    pieces(effects['sh_forget_stakes'], 'remove_country_flag = sh_w142_review@$PEER$ remove_country_flag = sh_w98_wait')
    pieces(triggers['sh_arm43_funds'], 'root = { has_country_flag = sh_w30_target@prev } sh_w30_contact = yes')
    expect(bodies[9801].count('sh_rally48_try')==1 and not any(k in bodies[9801] for k in ('random_', 'country_event =','sh_w30_plan')),
           'Do not redraw or reschedule the deferred pair')
    for key in ('sh_aim31_clear','sh_mode30_enter','sh_reopen','sh_role65_review','sh_retire28'):
        pieces(effects[key],'remove_country_flag = sh_w98_wait')
    pieces(bodies[125],'if = { limit = { sh_mask81_slot = yes } sh_mask80_prepare = yes }',
           'if = { limit = { NOT = { has_country_flag = sh_mask80_orders } } sh_mask99_nominate = yes }')
    pieces(triggers['sh_mask81_slot'],'sh_mode30_civil = yes sh_urgent_front = no',
           'NOR = { has_country_flag = sh_mask80_orders has_country_flag = sh_mask81_rest has_country_flag = sh_n71_committed }',
           'NAND = { '+triggers['sh194_naval_first']+' }')
    expect(not any(x in triggers['sh_mask81_slot'] for x in ('sh_risk46', 'sh_plan_live', 'sh_debate', 'sh_n71_hearing')),
            'Duplicate forecast or discussion veto in covert admission')
    pieces(triggers['sh_bill_ready'],'NOT = { has_country_flag = sh_mask80_orders }')
    pieces(triggers['sh_national71_free'],'NOR = { has_country_flag = sh_mask80_orders has_country_flag = sh_n71_committed')
    pieces(effects['sh_mask80_prepare'],'flag = sh_mask80_record days = 180 }','flag = sh_mask81_rest days = 540 }',
           'limit = { has_country_flag = sh_mask88_bound sh_mask99_surplus = no }',
           'else_if = { limit = { has_country_flag = sh_mask88_bound } remove_country_flag = sh_mask88_bound }')
    pieces(effects['sh_mask121_confirm'],'flag = sh_mask121_evidence days = 720')
    pieces(effects['sh_mask80_reveal'],'has_country_flag = sh_mask121_evidence','flag = sh_mask121_response years = 5')
    pieces(effects['sh_w98_commit'],'sh_mask121_invader = { PEER = prev }','sh_mask121_open = yes')
    pieces(effects['sh_mask121_open'],'set_country_flag = sh_mask121_unleashed country_event = { id = sihaiwater.12104 }')
    secret = effects['sh_mask121_tick']
    pieces(secret, 'num_ascension_perks > 2 sh_mask121_path = yes NOR = { has_country_flag = sh_mask121_granted '
           'has_modifier = sh_secret121_slot has_country_flag = sh_mask121_retry',
           'is_variable_set = sh_mask121_failures check_variable = { which = sh_mask121_failures value >= 3 }',
           'which = trigger:num_ascension_perk_slots value <= trigger:num_ascension_perks } } '
           'add_modifier = { modifier = sh_secret121_slot days = -1 }',
           'add_ascension_perk = ap_become_the_crisis if = { limit = { has_ascension_perk = ap_become_the_crisis } '
           'set_country_flag = sh_mask121_granted clear_variable = sh_mask121_failures',
           'else = { if = { limit = { has_modifier = sh_secret121_slot } remove_modifier = sh_secret121_slot }',
           'change_variable = { which = sh_mask121_failures value = 1 }',
           'check_variable = { which = sh_mask121_failures value < 3 } } '
           'set_timed_country_flag = { flag = sh_mask121_retry days = 360 }')
    expect(secret.count('set_country_flag = sh_mask121_granted') == secret.count('add_ascension_perk =') == 1
           and 'used_naval_capacity_percent' not in triggers['sh_mask121_power'],
           'Only a confirmed perk gets a receipt. Bonus capacity cannot delay disclosure.')
    pieces(triggers['sh_mask121_power'], 'type = alloys amount >= 5000',
           'used_naval_capacity_integer >= 150 fleet_power >= 25000')
    pieces(effects['sh_mask121_share'],'which = sh121_fraction value = 0.30','subtract_variable = { which = sh121_margin value = prev.sh121_fraction }')
    pieces(effects['sh_mask121_council'],
           'any_war = { exists = defender defender = { is_same_value = root } '
           'using_war_goal = { type = wg_declared_crisis owner = attacker } }')
    pieces(triggers['sh_mask121_formal'],
           'root = { has_communications = prev NOR = { is_megacorp = yes has_civic = civic_inwards_perfection '
           'has_country_flag = heir_of_the_khan_khan } }',
           'NOR = { has_civic = civic_inwards_perfection has_origin = origin_nomadic_purger }',
           'OR = { root = { has_origin = origin_imperial_vassal_overlord } tech_unlocked_ratio = { who = root ratio >= 0.4 } }')
    expect(bodies[12101].split('option = {', 1)[1].startswith(' name = SIHAI121_OATH_NO default_hide_option = yes ')
           and bodies[12101].count('default_hide_option') == 1, 'Never pledge on behalf of a player')
    pieces(bodies[12101], 'has_communications = root root = { sh_mask121_patron = yes has_communications = prev } } '
           'set_country_flag = sh121_oath@root',
           'trigger = { from = { sh_mask121_formal = yes } } from = { if = { '
           'limit = { sh_mask121_formal = yes root = { sh_mask121_patron = yes } } '
           'set_subject_of = { who = root preset = preset_vassal } if = { '
           'limit = { exists = overlord overlord = { is_same_value = root } } sh_fund121_tick = yes')
    oath = effects['sh_mask121_oath']
    pieces(oath, 'every_relation = { limit = { root = { has_country_flag = sh121_oath@prev } }',
           'sh_mask121_patron = yes has_communications = root root = { has_communications = prev is_at_war = no '
           'sh_deficit = no has_resource = { type = alloys amount >= 2000 } NOT = { has_country_flag = sh121_paid } } } '
           'export_resource_maximum_to_variable = { resource = alloys variable = sh121_room } '
           'export_resource_stockpile_to_variable = { resource = alloys variable = sh121_balance } '
           'subtract_variable = { which = sh121_room value = sh121_balance } '
           'if = { limit = { check_variable = { which = sh121_room value >= 200 } } '
           'root = { set_timed_country_flag = { flag = sh121_paid days = 360 } add_resource = { alloys = -200 } } '
           'add_resource = { alloys = 200 }', 'clear_variable = sh121_balance clear_variable = sh121_room')
    expect(oath.count('add_resource =') == 2 and 'export_resource_maximum_to_variable - ' in read(docs/'effects.log'),
           'Only settle one paired tribute when the recipient can store all 200 alloys')
    pieces(bodies[9902],'sh_mask99_line = yes } } sh_mask121_confirm = yes')
    expect('sh_mask121_confirm' not in effects['sh_mask80_prepare'], 'Opening a budget is not evidence')
    expect('sh_mask81_rest' not in effects['sh_mask99_nominate'], 'No cooldown on an unfunded intent')
    meeting = bodies[125]
    expect(meeting.index('sh_mobilize = yes') < meeting.index('else_if = { limit = { sh_mode30_muster = yes }')
           < meeting.index('else_if = { limit = { has_country_flag = sh_mask80_orders }')
           < meeting.index('else_if = { limit = { has_country_flag = sh_mask99_standby }')
           < meeting.index('sh194_naval_first = yes') < meeting.index('sh_input74_mandate = yes')
           < meeting.index('sh_review41_track = yes'),
           'Emergency and defence before covert orders, covert orders before new civil bills')
    pieces(effects['sh_mask99_nominate'],'random_neighbor_country = { limit = { sh_mask88_public = yes }',
           'flag = sh_mask88_contact@prev days = 720','flag = sh_mask99_wait days = 190',
           'id = sihaiwater.9901 days = 180 scopes = { from = prev }')
    pieces(bodies[9902], 'remove_country_flag = sh_mask99_standby',
           'used_naval_capacity_percent < 0.85','exists = from from = { has_fleet_flag = sh_mask99_reserve@root sh_mask99_line = yes }')
    expect(bodies[9902].index('remove_country_flag = sh_mask99_standby') < bodies[9902].index('sh_mask99_line = yes'),
           'Release own slot before checking original fleet availability')
    pieces(bodies[9901],'remove_country_flag = sh_mask99_wait','exists = from is_neighbor_of = from',
           'has_country_flag = sh_mask88_contact@from from = { sh_mask88_public = yes }',
           'OR = { sh_mask80_ready = no sh_mask81_slot = no }',
           'sh_mask80_prepare = yes if = { limit = { has_country_flag = sh_mask80_orders }')
    expect(all(k not in bodies[9901]+effects['sh_mask80_prepare'] for k in
               ('random_neighbor_country','country_event =','sh_mask99_nominate')),
           'No retarget or retry during a covert review')
    pieces(bodies[499],'sh_refit28_own = { COUNTRY = root.owner }',
           'has_country_flag = sh_mask80_orders has_country_flag = sh_mask80_record sh_mask80_ready = yes } '
           'sh_mask121_confirm = yes remove_country_flag = sh_mask80_orders remove_country_flag = sh_mask88_bound')
    pieces(bodies[8022], 'has_global_flag = sh_mask80_drawn has_espionage_type = operation_gather_information',
           'exists = owner exists = spynetwork exists = spynetwork.target',
           'sh_probe28_station = yes owner = { is_same_value = root.owner } is_spynetwork_level >= 60',
           'NOT = { is_same_value = root.owner } has_communications = root.owner',
           'OR = { sh_player28 = yes sh_028_active = yes } NOT = { has_country_flag = sh_mask81_checked@root.spynetwork.target }',
           'sh_trend_fresh = { PEER = root.spynetwork.target INTEL = relative_fleet }',
           'flag = sh_mask81_checked@root.spynetwork.target days = 360',
           'spynetwork.target = { sh_mask80_reveal = yes }')
    expect(not any(k in bodies[8022] for k in ('random_', 'sh_mask80_cast','sh_mask80_record','sh_mask80_exposed')),
           'Targeted eligibility must never depend on a hidden identity or plan')
    pieces(effects['sh_mask80_reveal'],'if = { limit = { has_country_flag = sh_watch79@prev } remove_country_flag = sh_watch79@prev } set_timed_country_flag = { flag = sh_watch79@prev days = 720 }')
    for key in ('sh_aim31_clear','sh_mode30_enter','sh_reopen','sh_role65_review','sh_retire28','sh_mask80_reveal'):
        pieces(effects[key],'remove_country_flag = sh_mask99_wait remove_country_flag = sh_mask80_orders remove_country_flag = sh_mask88_bound')
        expect('remove_country_flag = sh_mask80_record' not in effects[key],'Do not erase historical evidence on interruption')
    pieces(bodies[487],'sh_w30_bind = yes sh_w30_cancel = yes sh_war58_change = yes sh_trend69_suspend = yes if = { limit = { is_nomadic = no is_at_war = yes } sh_basic34_tick = yes }')
    pieces(bodies[8],'exists = from is_at_war_with = from } sh_war58_change = yes } sh_basic34_tick = yes')
    pieces(bodies[491],'sh_war58_change = yes sh_trend69_suspend = yes sh_arms39_retire_war = yes')
    pieces(effects['sh_war58_change'],'has_country_flag = sh_observe50','sh_bridge42_withdraw = yes')
    pieces(effects['sh_bridge42_withdraw'],'remove_country_flag = sh_call44_sampled',
           'flag = sh_revoke41_ticket days = 60','sh_posture42_clear = yes')
    for name in ('sh_war58_change','sh_bridge42_withdraw','sh_posture42_clear'):
        expect(not re.search(r'remove_country_flag = sh_(?:home53_recent|aid28_ticket|ticket39)\b', effects[name]),
               'A change of front must not erase danger, obligations or an outstanding ticket')
    for flag in ('hold','window','muster','committed','ship'):
        pieces(effects['sh_w30_cancel'],'remove_country_flag = sh_w30_'+flag)
    # A live reservation can resume after a pause. Execution cannot.
    expect(triggers['sh_w81_authorized'] == valid + muster.replace('sh_peace39_clear = yes','NOT = { has_country_flag = sh_w30_hold }'),
           'A war receipt needs the active, unpaused commitment even after war entry')
    pieces(bodies[499],'sh_w30_ship sh_mode30_muster = yes } remove_country_flag = sh_w30_ship if = { limit = { sh_w81_authorized = yes }')
    pieces(effects['sh_w30_bind'],'sh_w81_authorized = yes','remove_country_flag = sh_w81_pending')
    pieces(effects['sh_w98_commit'],'flag = sh_w81_pending days = 400')
    pieces(effects['sh_mode30_tick'],'has_country_flag = sh_w81_pending NOT = { has_country_flag = sh_w30_window } } sh_w30_cancel = yes')
    pieces(effects['sh_w30_cancel'],'remove_country_flag = sh_w81_pending')
    pieces(effects['sh_w30_resolve'],'sh_w30_offensive@root','sh_w30_opponent@from')
    expect(not re.search(r'\bdeclare_war\s*=',state_text),'No forced war')
    annual = bodies[125]
    expect(annual.index('sh_course48_stage = yes') < annual.index('sh_mask45_review = yes') < annual.index('sh_bill_ready = yes'),
           'Set stage before evaluating covert spending and civilian proposals')
    for check in ('sh_bill_ready','sh_bill_safe','sh_settle_room'):
        pieces(triggers[check],'sh_route50_pause = no')
    pieces(triggers['sh_bill_safe'],'sh_route50_pause = no')
    pieces(triggers['sh_route50_pause'],'sh_stage48_execute','sh_aim31_edge','sh_aim31_lab',
           'sh_mask45_low','sh_mask45_surge','country_uses_consumer_goods = yes')
    for selector, good, floor in (('sh166_food = no sh166_needs_minerals = no','alloys',450),
                                  ('sh166_food = yes','food',650), ('sh166_needs_minerals = yes','minerals',650)):
        stock = 'has_resource = { type = '+good+' amount < '+str(floor)+' }'
        pieces(triggers['sh_course48_short'], 'AND = { '+selector+' '+stock+' }')
        pieces(triggers['sh_route50_pause'], 'AND = { '+selector+' OR = { '+stock+
               ' sh_due46 = { GOOD = '+good+' MONTHS = 12 } } }')
    pieces(effects['sh_approach'],'sh_account50_partner = { PEER = prev }')
    pieces(triggers['sh_front41_funded'],'sh_stage48_recover','sh_home_breached','sh_front41_defence')
    pieces(triggers['sh_jobs50_room'],'is_at_war = no', *('resource = '+x+' value >= 0' for x in ('energy','alloys','minerals','food','consumer_goods')))
    for stage in ('recover','prepare','execute','defend'):
        if stage != 'defend':
            pieces(effects['sh_course48_stage'],'flag = sh_stage48_'+stage+' days = 375')
        pieces(effects['sh_stage48_clear'],'remove_country_flag = sh_stage48_'+stage)
    pieces(effects['sh_rally48_try'],'id = sihaiwater.521 days = 1 scopes = { from = prev fromfrom = prevprev }')
    pieces(bodies[521],'sh_rally48_ready = yes','sh_rally48_wing = yes','sh_rally48_exit = yes','sh_rally48_send = yes')
    pieces(triggers['sh_rally48_ready'],'has_country_flag = sh_rally41_rest')
    pieces(effects['sh_rally48_send'],'sh_rally41_rest days = 720',
           'id = sihaiwater.522 days = 80')
    expect(bodies[522].count('sh_rally48_present = yes')==2, 'Review both original fleets')
    pieces(effects['sh_end_unilateral'],'sh_appeal48_begin = yes')
    pieces(bodies[514],'sh_appeal48_letter@from days = 60','default_hide_option = yes',
           'sh_appeal48_challenge@root','sh_appeal48_signal@root')
    expect(not re.search(r'set_closed_borders|sh_open_own_side|sh_appeal48_grant|sh_strategy_spend|sh_late_return',bodies[514]),
           'Player reply cannot order access or repair relations')
    pieces(bodies[515],'sh_appeal48_link = yes','sh_appeal48_open = yes','sihaiwater.516 days = 40')
    for n in (516,518):
        pieces(bodies[n],'sh_appeal48_link = yes','NOT = { has_closed_borders = from }',
               'from = { NOT = { has_closed_borders = root } }')
    pieces(bodies[518],'has_country_flag = sh_appeal48_seen@from','sh_late_return = yes')
    pieces(bodies[520],'sh_may_close_grant = yes','sh_security_review = yes','sh_access_ready = yes',
           'has_country_flag = sh_appeal48_owned@from')
    expect('sh_end_unilateral' not in bodies[520] and 'sh_appeal48_begin' not in bodies[520], 'No recursive appeal')
    print('Annual goals, defensive rally, player reply and bilateral review guards checked')
    pieces(bodies[125],'OR = { sh_task290_live = no sh_task290_crisis = yes }')
    pieces(bodies[8],'exists = from is_at_war_with = from','sh_campaign_recheck = yes',
           'sh_war37_review days = 90 } run_ai_strategic_war_data = yes')
    pieces(bodies[8],'NOT = { has_country_flag = sh_war37_review }')
    pieces(effects['sh_war39_reassess'],'sh_mode30_war = yes NOR = { has_country_flag = sh_reset has_country_flag = sh_war37_review }',
           'NOT = { any_owned_fleet = { is_ship_class = shipclass_military is_controlled_by = prev is_in_combat = yes } }',
           'sh_war37_review days = 90 } run_ai_strategic_war_data = yes')
    expect(state_text.count('run_ai_strategic_war_data = yes') == 2,'War review outside the two guarded paths')
    pieces(bodies[6],'always = no sh_chain37_active = yes } sh_input38_review = yes','has_country_flag = sh_input38_retry } remove_country_flag = sh_input38_retry','sh_staff28_room = yes sh_free = yes } sh_input38_vacancy = yes')
    pieces(effects['sh_input38_account'],'trigger = resource_stockpile_compare','trigger = resource_income_compare',
           'sh_staff28_room = yes sh_free = yes','flag = sh_input38_retry days = 1')
    for role in ('energy','minerals','food','consumer_goods','hulls','organics'):
        pieces(effects['sh_input38_review'],'sh_chain37_'+role+' = yes sh_target_'+role+' = yes')
        pieces(effects['sh_input38_clear'],'remove_country_flag = sh_input38_'+role)
    pieces(bodies[7101],'sh_input38_forecast = yes','remove_country_flag = sh_input38_on_track')
    pieces(bodies[125],'sh_aim31_choose = yes','sh_cycle_lock days = 270')
    pieces(effects['sh_input38_forecast'],'NOT = { has_country_flag = sh_input38_extended }','sh_gap32_ready = yes','sh_treasury = yes')
    pieces(effects['sh_input38_outlook'],'sh_input38_annual value > sh_input38_stock','sh_input38_projection value > 0','sh_input38_projection value = 12')
    pieces(effects['sh_gap32_record'],'flag = sh_input38_extended days = 400')
    own=effects['sh_aim31_choose']
    for key in ['edge','exchange']:
        gate='sh_direction36_'+key+'_open'
        pieces(own,gate+' = yes')
        if key == 'edge':
            pieces(own,'sh_admission39_edge = no sh_direction36_edge_open = no } }')
            pieces(triggers['sh_admission39_edge'],'OR = { ai_colonize_plans > 0 has_ai_expansion_plan = yes sh_claim87_independent = yes }')
            pieces(effects['sh_c71_regular'],'NOT = { has_country_flag = sh_skip32_edge }','sh_admission39_edge = yes')
        else:
            pieces(triggers['sh_admission39_exchange'],gate+' = yes')
    pieces(triggers['sh_direction36_edge_open'],'sh_direction34_edge_support = yes has_country_flag = sh_chart28_lead sh_chart28_witness = yes')
    pieces(triggers['sh_direction36_exchange_open'],'NOR = { sh_speaker = no is_fanatic_xenophobe = yes has_valid_civic = civic_inwards_perfection }')
    for key,count in [('home',12),('lab',4),('edge',11),('exchange',6)]:
        group=triggers['sh_direction34_'+key+'_civic']
        expect(len(set(re.findall(r'has_valid_civic = (civic_\w+)',group)))>=count,'Check national direction coverage '+key)
    expect(not re.search(r'\b(?:from|prev|root|any_relation)\b|@',own), 'Peer data in priority roll')
    expect(own.count('days = 900')==4 and 'sh_temper31_init = yes' in bodies[125], 'Priority duration')
    pieces(effects['sh_temper31_init'],'NOT = { has_country_flag = sh_temper31_set }',
           'set_country_flag = sh_temper31_set')
    expect('sh_temper31_' not in triggers['sh_aim31_national'], 'Random temperament cannot veto cooperation')
    # The game owns both clocks. A load only discards the former transport
    # state, not ongoing political decisions or the quarter's slot.
    for n, hook in [(221,'on_game_start_country'), (550,'on_single_player_save_game_load'),
                    (7100,'on_monthly_pulse_country')]:
        expect((hook,'sihaiwater.'+str(n)) in links,'Missing lifecycle callback '+hook)
    for n in (221,222,551,552,553,7100,7101,7102,7110):
        expect(ids.get('sihaiwater.'+str(n))=='country_event', 'Review country scope '+str(n))
    pieces(bodies[221],'is_multiplayer = no is_ai = no is_country_type = default',
           'sh_runtime71_begin = yes sh_runtime40_reset = yes','id = sihaiwater.222 days = 1')
    pieces(bodies[550],'trigger = { is_multiplayer = no }','sh_runtime71_begin = yes every_country =',
           'sh_runtime40_reset = yes','sh_active = yes','sh_bridge39_clear = yes','id = sihaiwater.553',
           'id = sihaiwater.307')
    pieces(bodies[552],'hide_window = yes','immediate = { remove_country_flag = sh_runtime40_announced }')
    registered='any_country = { sh_028_active = yes }'
    pieces(bodies[551],'NOT = { '+registered+' } } text = SIHAI_NONE78')
    for tier in range(7):
        for kind in ('WAIT','DONE'):
            pieces(bodies[551],registered+' } text = SIHAI_'+kind+'721_'+str(tier))
    pieces(effects['sh_status45_online'],registered,'localization = SIHAI_NONE78')
    pieces(bodies[222],'trigger = { sh_player28 = yes NOT = { has_modifier = sihai45_online } }')
    for n in (553,307):
        pieces(bodies[n],'sh_d35_init = yes',
               'limit = { has_country_flag = sh_mode30_valid NOT = { is_variable_set = sh_mode30 } } remove_country_flag = sh_mode30_valid')
    expect(state_text.count('sh_mode30_tick = yes')==1,'Only monthly pulse may advance mode observations')
    expect(effects['sh_runtime71_begin']=='remove_global_flag = sh_status721_adopted remove_global_flag = sh_runtime40_ready remove_global_flag = sh_runtime45_session set_global_flag = sh_runtime40_ready'
           and state_text.count('sh_runtime71_begin = yes') == 2
           and 'flag = sh_runtime40_ready days =' not in state_text,
           'Single-player activation must survive a load without timed renewal')
    pieces(effects['sh_runtime40_clear'],'remove_country_flag = sh_runtime40_wait',
           'remove_country_flag = sh_return68_open','remove_country_flag = sh_probe70_check')
    expect(not re.search(r'\b(?:sh_bridge39_export|sh_posture42_export|sh_runtime40_ack|sh_runtime40_ping)\b',state_text),
           'Unexpected external planner entry')
    pieces(bodies[7100],'sh_028_active = yes is_nomadic = no','NOT = { has_country_flag = sh_n71_quarter }',
           'flag = sh_n71_quarter days = 89','NOT = { is_variable_set = sh_n71_slot }',
           'which = sh_n71_slot min = 1 max = 6 rounded = yes','flag = sh_n71_pending days = 27')
    expect(re.findall(r'id = sihaiwater\.7101 days = (\d+)', bodies[7100]) == ['2','6','10','14','18','22'],
           'Review per-country scheduling')
    pieces(bodies[7101],'has_country_flag = sh_n71_pending','sh_028_active = yes is_nomadic = no',
           'remove_country_flag = sh_n71_pending sh_role65_review = yes sh_basic34_tick = yes',
           'sh_posture42_eligible = yes } sh_war71_plan = yes','else_if = { limit = { sh_national71_free = yes }',
           'id = sihaiwater.7110','id = sihaiwater.7102 days = 1')
    pieces(bodies[7102],'sh_mode30_civil = yes','has_country_flag = sh_n71_hearing','has_country_flag = sh_n71_committed',
           'sh_adopt65_changed = yes','id = sihaiwater.125')
    pieces(triggers['sh_national71_free'],'sh_mode30_civil = yes','has_country_flag = sh_n71_committed',
           'has_country_flag = sh_vote_open','has_country_flag = sh_consult39_rest')
    pieces(triggers['sh_bill_ready'],'NOR = { has_country_flag = sh_n71_committed has_country_flag = sh_n71_callback }')
    pieces(effects['sh_enact'],'flag = sh_n71_committed days = 151','flag = sh_n71_callback days = 151')
    pieces(effects['sh_retire28'],'remove_country_flag = sh_n71_callback')
    pieces(effects['sh_enact'],'id = sihaiwater.127 days = 150')
    pieces(triggers['sh_task290_live'],'OR = { has_country_flag = sh_task290_active has_country_flag = sh_n71_committed }')
    pieces(triggers['sh_bill41_aligned'],'sh_bill71_single = yes','sh_task290_live = yes NOR = { has_country_flag = sh_aim31_lab')
    pieces(effects['sh_reopen'],'remove_country_flag = sh_n71_hearing','limit = { has_country_flag = sh_retired } sh_aim31_clear = yes')
    pieces(effects['sh_mode30_enter'],'remove_country_flag = sh_n71_hearing')
    expect('sh_n71_callback' not in effects['sh_end_plan'], 'Cancellation must preserve the old checkpoint exclusion')
    expect('remove_country_flag = sh_n71_callback' not in effects['sh_task290_release'],
           'An interrupted project must not lend its day-150 callback to a new plan')
    pieces(effects['sh_task290_release'],'remove_country_flag = sh_n71_committed')
    pieces(triggers['sh_bill_safe'],'sh_bill71_single = yes sh_bill41_aligned = yes')
    purposes = ('civic','lab','site','claim','firm','pact')
    for kind in purposes:
        exclusions = ' '.join('has_country_flag = sh_bill_'+other for other in purposes if other!=kind)
        pieces(triggers['sh_bill71_single'],'AND = { has_country_flag = sh_bill_'+kind+' NOR = { '+exclusions+' } }')
    # Delayed evidence is bound to this actor, sponsor and neighbour.
    pieces(bodies[7102],'NOT = { has_country_flag = sh_i72_wait }')
    for f in ('sh_mode30_enter','sh_reopen','sh_retire28','sh_role65_review'):
        pieces(effects[f],'remove_country_flag = sh_n71_hearing','remove_country_flag = sh_i72_wait')
    pieces(bodies[122],'remove_country_flag = sh_i72_wait','sh_bridge42_withdraw = yes')
    pieces(bodies[7102],'sh_bridge42_withdraw = yes')
    pieces(bodies[7110],'has_country_flag = sh_n71_hearing','sh_i72_observed = yes','sh_i72_worth_waiting = yes',
           'flag = sh_i72_wait days = 83','flag = sh_n71_hearing days = 83','flag = sh_i72_sponsor@ruler days = 83',
           'id = sihaiwater.7112 days = 80 scopes = { from = prev }')
    pieces(triggers['sh_i72_observed'],'sh_observe@prev value > 20','sh_question62_case = { PEER = prev }')
    pieces(triggers['sh_i72_current'],'sh_i72_sponsor@ruler','sh_i72_human@from','sh_i72_ai@from','sh_adopt65_changed = no')
    for key in ('sh_i72_ai','sh_i72_human','sh_i72_read','sh_i72_blank','sh_question62_seen'):
        pieces(triggers['sh_contact_memory'],'has_country_flag = '+key+'@$PEER$')
        pieces(effects['sh_probe_disconnect'],'remove_country_flag = '+key+'@$PEER$')
    expect('remove_country_flag = sh_i72_wait' not in effects['sh_probe_disconnect'],
           'Disconnection must not start an early vote')
    pieces(triggers['sh_i75_local_pressure'],'sh_incoming_claim@from value > 900','sh_repeated_claim@from value > 360')
    pieces(triggers['sh_i75_actionable'],'sh_i75_local_pressure = yes','sh_role44_verify = no',
           'flag = sh_consult70_weaker value > 60','sh_temper31_careful')
    pieces(triggers['sh_i72_partner_caution'],'sh_i75_actionable = yes')
    for event in (229,231):
        pieces(bodies[event],'OR = { relative_power = { who = from category = fleet value < equivalent } relative_power = { who = from category = fleet value >= equivalent } }')
    pieces(triggers['sh_i72_partner_caution'],'sh_consult70_pair = { PEER = from }','sh_rep28_reliable = { PEER = prev }')
    pieces(bodies[7112],'has_country_flag = sh_n71_hearing','has_country_flag = sh_i72_wait',
           'remove_country_flag = sh_i72_wait','sh_i72_current = no','sh_trend_fresh = { PEER = from INTEL = relative_fleet }',
           'sh_i72_partner_caution = yes','sh_i72_blank@from days = 750','id = sihaiwater.7102')
    expect(bodies[7112].index('sh_trend_fresh') < bodies[7112].index('relative_power') < bodies[7112].index('sh_i72_partner_caution'),
           'Fresh direct reports take precedence')
    expect(not any(x in bodies[7112] for x in ('sihaiwater.7110','sh_civil71_plan','sh_enact = yes','sh_propose = yes')),
           'Information cannot roll another plan or authorize spending')
    # A single follow-up is bound to the original staffing episode.
    pieces(effects['sh_jobs66_shift'],'remove_planet_flag = sh_jobs72_fresh@from')
    for n in (60,61):
        pieces(bodies[n],'remove_planet_flag = sh_jobs72_fresh@owner')
    pieces(effects['sh_jobs47_check'],'sh_jobs72_book = { JOB = $JOB$ GOOD = $GOOD$ }')
    pieces(effects['sh_jobs72_book'],'NOT = { has_planet_flag = sh_jobs72_window }',
           'flag = sh_jobs72_window days = 280','id = sihaiwater.7237 days = 270 scopes = { from = from }')
    pieces(bodies[7237],'is_owned_by = from is_controlled_by = from','has_planet_flag = sh_jobs72_fresh@from',
           'sh_jobs66_stable = yes','remove_planet_flag = sh_jobs72_window')
    for job,good in (('technician','energy'),('farmer','food'),('miner','minerals'),('foundry','alloys'),('artisan','consumer_goods')):
        pieces(bodies[7237],'sh_jobs72_'+job+'@from } sh_jobs72_revisit = { JOB = '+job+' GOOD = '+good+' }')
    pieces(effects['sh_jobs72_revisit'],'which = sh_jobs72_open value = sh_jobs72_capacity',
           'which = sh_jobs72_now value > sh_jobs72_workers','which = sh_jobs72_balance value > sh_jobs72_net',
           'remove_planet_flag = sh_j31_retry_$JOB$@from','NOT = { sh_staff28_labour = { JOB = $JOB$ MIN = 50 } }')
    expect('planet_event =' not in effects['sh_jobs72_revisit'] and 'planet_event =' not in bodies[7237],
           'The day-360 reading must not reschedule')
    # Guard may yield only once, on the original call and with verified relief.
    pieces(triggers['sh_war72_petition'],'has_country_flag = sh_call44_wait','has_country_flag = sh_aid28_ticket@from',
           'sh_posture42_guard = yes','sh_loss53 = no','count_war = { count = 1','has_country_flag = sh_war72_heard')
    pieces(effects['sh_war72_petition_review'],'which = sh_war71_relief value > sh_war71_guard',
           'flag = sh_war72_waiver days = 1')
    pieces(effects['sh_war72_commit'],'sh_aid28_channel = yes','sh_posture42_can_relief = yes','sh_posture42_accept = { AXIS = relief }')
    expect(bodies[443].count('remove_country_flag = sh_war72_waiver')==2 and
           bodies[443].index('sh_war72_petition_review') < bodies[443].index('sh_sortie28_ready')
           < bodies[443].index('sh_war72_commit') < bodies[443].rindex('sh_posture42_relief = yes')
           < bodies[443].index('sh_sortie28_send') < bodies[443].rindex('remove_country_flag = sh_war72_waiver'),
           'Guard exception needs reapproval before starting an aid observation')
    pieces(triggers['sh_war72_continue'],'sh_aid58_bound = yes','sh_aid61_live = yes','sh_loss53 = no')
    pieces(bodies[6101],'flag = sh_war72_gap days = 100')
    pieces(bodies[6102],'flag = sh_war72_lost days = 100')
    civil, regular = effects['sh_civil71_plan'], effects['sh_c71_regular']
    review75 = effects['sh_c75_review']
    pieces(review75,'sh_ward32_placement = yes','sh_assim32_housing = yes','sh_direction34_review = yes',
           'which = sh_c71_home value > 99999','which = sh_c71_lab value > 99999')
    expect(set(re.findall(r'sh_c75_reason = \{ KIND = (\w+) \}',review75)) ==
           set('ward assimilation legion swarm purifier parliament technocracy'.split()),'Missing doctrine')
    expect(regular.index('sh_c71_identity = { AXIS = lab') < regular.index('sh_c75_review = yes')
           < regular.index('sh_c71_sites = yes'),'Review must precede site choice')
    pieces(regular,'limit = { NOT = { has_country_flag = sh_course48_term } } sh_c75_review = yes')
    pieces(effects['sh_c71_sites'],'NOT = { has_country_flag = sh_c75_settle }',
           'NOT = { has_country_flag = sh_c75_review_claim }')
    for flag in ('settle','refit','review_claim'):
        pieces(effects['sh_c71_release'],'remove_country_flag = sh_c75_'+flag)
    identity, output = effects['sh_c71_identity'], effects['sh_c71_observe']
    war, compare, port = effects['sh_war71_plan'], effects['sh_war71_compare'], effects['sh_war71_check_port']
    pieces(bodies[7110],'sh_028_active = yes','is_nomadic = no sh_mode30_civil = yes',
           'NOT = { has_country_flag = sh_consult39_rest }','sh_civil71_plan = yes','sh_c71_release = yes')
    pieces(civil,'sh_consult39_rest days = 353','sh_ticket42_draw = { MIN = 100 MAX = 549 }',
           'sh_direction41_single = no','sh_course48_stalled','sh_c71_repair','sh_c71_regular = yes')
    pieces(war,'sh_posture42_eligible = yes','sh_war71_check_port = yes sh_bridge39_clear = yes',
           'sh_ticket42_draw = { MIN = 550 MAX = 999 }','sh_war71_compare = yes')
    for plan in (civil,war):
        expect('every_country' not in plan and 'sh_runtime40_wait' not in plan,
               'A country may only plan for itself')
    bridge = " ".join(re.sub(r'(?m)#.*$', '', read(local/'scripted_effects'/'sihai_bridge.txt')).split())
    ticket_suffix = ' '.join(r'\\[This.sh_ticket39_' + field + ']' for field in 'abcd')
    for record in re.findall(r'log = "SIHAI39 ([^"]+)"', bridge):
        expect(record.endswith(' '+ticket_suffix), 'Untagged local outcome: '+record)
    pieces(triggers['sh_hazard68_peer'], 'has_country_flag = sh_hazard68_$KIND$@prev', 'has_communications = prev', 'is_hostile = prev')
    pieces(triggers['sh_hazard68_home'], 'is_in_sensor_range_of_country = prevprev', 'is_within_borders_of = prevprev',
           'is_cloaked = no', 'is_ship_class = shipclass_military', 'is_owned_by = prev', 'is_leased = no', 'is_disabled = no')
    pieces(bodies[34], 'sh_scan68_crisis@from.owner days = 35', 'sh_scan68_raider@from.owner days = 35',
           'id = sihaiwater.35 days = 24 scopes = { from = from.owner }')
    pieces(bodies[35], 'has_country_flag = sh_scan68_crisis@from', 'has_country_flag = sh_scan68_raider@from',
           'sh_notice_environment = { KIND = exposure68 }')
    pieces(effects['sh_refresh_outlook'], 'sh_update_outlook = { KIND = exposure68 FRESH = 1.50 OLD = 1.15 }',
           'remove_country_flag = sh_fresh_exposure68')
    pieces(effects['sh_staff28_evaluate'], 'set_planet_flag = sh_staff68_capture sh_meter47_sample = { JOB = $JOB$ } '
           'remove_planet_flag = sh_staff68_capture check_planet_employment = yes')
    pieces(effects['sh_jobs47_check'], 'set_planet_flag = sh_staff68_follow', 'remove_planet_flag = sh_staff68_follow',
           'check_variable = { which = sh_staff68_after value > sh_staff68_before }', 'sh_staff68_weak_$JOB$@from days = 1080')
    pieces(triggers['sh_staff68_marginal'], 'has_planet_flag = sh_staff68_weak_$JOB$@root', 'root = { sh_staff68_gap_$JOB$ = yes }')
    for job,resource in [('farmer','food'),('miner','minerals'),('technician','energy'),('artisan','consumer_goods'),('foundry','alloys')]:
        pieces(triggers['sh_staff68_gap_'+job], 'resource_income_compare = { resource = '+resource+' value < 0 }')
    # A selected purpose goes directly to a scoped local hearing. No global
    # iteration or player counters are needed for a country proposal.
    expect('prev =' not in effects['sh_ticket42_draw'] and 'root =' not in effects['sh_ticket42_draw'],
           'Country proposal must not update a foreign counter')
    pieces(identity,'multiply_variable = { which = sh_c71_$AXIS$ value = 1000 }',
           'change_variable = { which = sh_c71_$AXIS$ value = sh_$DRAW$ }')
    pieces(civil,'which = sh_c71_draw value = sh_ticket39_a','which = sh_c71_draw value = 2')
    pieces(regular,'sh_c71_sites = yes','sh_c71_trade = yes','sh_c71_observe = yes')
    # Every selected expansion purpose must survive the same vote. Only a
    # matching observation can be used at the 150-day checkpoint.
    pieces(effects['sh_c71_sites'],'sh_site63_colony_open = yes','sh_site63_post_open = yes',
           'sh_large_project = yes','sh_claim70_open = yes','sh_costly_contest = no')
    pieces(effects['sh_site63_accept'], 'sh_bridge39_accept = { AXIS = edge }',
           'remove_country_flag = sh_site63_offer_$PROJECT$', 'remove_country_flag = sh_question62_offer')
    pieces(effects['sh_c71_sites'],'sh_claim70_response = yes','flag = sh_claim70_named@prev days = 18')
    # An old plan may occupy the last day before the annual vote. Only a
    # reviewed, matched outpost permits a nomination (not a second order).
    pieces(bodies[127], 'sh_task290_live = yes', 'has_country_flag = sh_bill44_enacted',
           'has_country_flag = sh_site63_post', 'has_country_flag = sh_account28_post',
           'has_country_flag = sh_progress_site', 'flag = sh_claim130_reviewed days = 225')
    pieces(effects['sh_end_plan'],'remove_country_flag = sh_claim130_reviewed')
    pieces(triggers['sh_claim130_slot'],
           'NOR = { has_country_flag = sh_plan_live has_country_flag = sh_bill_site }',
           'has_country_flag = sh_claim130_reviewed','sh_bill71_single = yes',
           'has_country_flag = sh_w130_live','sh_task290_busy = no','sh_w89_mandate = yes')
    pieces(triggers['sh_claim130_pair'],'has_country_flag = sh_w130_peer@prev',
           'NOR = { has_claim = prev has_country_flag = sh_w30_costly@prev }')
    for name,n in (('sh_c71_sites',1),('sh_bridge39_accept',2)):
        pieces(effects[name],'sh_claim130_slot = yes')
        expect(effects[name].count('sh_claim70_response = yes sh_claim130_pair = yes') == n,
               'Check same-neighbour advice in '+name)
    pending='set_country_flag = sh_w130_pending'
    pieces(effects['sh_w130_prepare'],pending)
    pieces(effects['sh_w130_nominate'],'sh_w89_mandate = yes','sh_w130_cooldown = { KIND = observe }',
           'sh_w130_cooldown = { KIND = contest }')
    pieces(effects['sh_w130_cooldown'],'has_country_flag = sh_w130_recent_$KIND$@prev')
    hearing=bodies[125]
    dispatch='limit = { has_country_flag = sh_w130_pending } remove_country_flag = sh_w130_pending sh_w130_nominate = yes'
    pieces(hearing,dispatch)
    expect(hearing.index('sh_w30_plan = yes') < hearing.index('sh_aim31_choose = yes') < hearing.index(dispatch)
           and hearing.count('sh_w130_nominate = yes') == 1,
           'Only a failed draw may nominate a target after choosing the national direction')
    for route in ('post','colony','mega','claim'):
        for verify in ('yes','no'):
            pieces(bodies[7110],'sh_site63_accept = { PROJECT = '+route+' VERIFY = '+verify+' }')
    pieces(triggers['sh_site70_contest'],'has_country_flag = sh_site63_guide_claim NOT = { has_country_flag = sh_claim70_cooldown }')
    pieces(bridge,'SIHAI44 PROJECT claim')
    pieces(effects['sh_bridge39_accept'],'sh_claim70_response = yes','has_country_flag = sh_claim70_named@prev',
           'flag = sh_claim70_peer@prev days = 750','flag = sh_claim70_cooldown days = 751')
    pieces(effects['sh_trace44_clear'],'remove_country_flag = sh_site63_guide_claim')
    pieces(effects['sh_propose'],'factor = 0 sh_site70_build = no','factor = 0 sh_site70_contest = no',
           'flag = sh_claim70_bound days = 376')
    pieces(triggers['sh_site70_build'],'NOT = { has_country_flag = sh_site63_guide_claim }')
    for typ in ('post','colony','mega'):
        pieces(triggers['sh_site70_contest'],'has_country_flag = sh_site63_guide_'+typ)
    pieces(triggers['sh_claim108_initiative'],'sh_claim103_style = yes OR = { has_rival = $PEER$ AND = { has_intel = { who = $PEER$ intel = relative_fleet } NOT = { has_stale_intel = { who = $PEER$ intel = relative_fleet } } relative_power = { who = $PEER$ category = fleet value = overwhelming } } }',
           'NOR = { has_research_agreement = $PEER$ is_guaranteeing = $PEER$ }')
    pieces(triggers['sh_claim70_response'],'NOT = { has_claim = prev } sh_claim108_initiative = { PEER = prev }')
    pieces(triggers['sh_counterclaim'],'has_country_flag = sh_claim108_first@prev NOT = { has_claim = prev } sh_claim108_initiative = { PEER = prev }')
    pieces(triggers['sh_account28_rival'],'has_country_flag = sh_claim108_first@from sh_claim108_initiative = { PEER = from }')
    pieces(effects['sh_bridge39_accept'],'flag = sh_claim108_first@prev days = 750')
    pieces(bridge,'SIHAI108 CLAIM first accepted')
    pieces(bodies[135],'has_country_flag = sh_claim108_first@from')
    pieces(read(local.parent/'events'/'sihai_plan.txt'),'SIHAI108 CLAIM first observed')
    pieces(triggers['sh_claim103_style'],'is_difficulty > 3','is_fanatic_militarist = yes',
           'has_valid_civic = civic_nationalistic_zeal','is_militarist = yes')
    pieces(triggers['sh_claim103_repeat'],'sh_claim103_style = yes has_country_flag = sh_incoming_claim@$PEER$ has_country_flag = sh_repeated_claim@$PEER$',
           'has_truce = $PEER$','has_research_agreement = $PEER$','is_guaranteeing = $PEER$')
    pieces(triggers['sh_claim70_open'],'OR = { num_rivals > 0 sh_claim103_style = yes }','has_country_flag = sh_guard')
    pieces(triggers['sh_claim70_rival'],'OR = { has_rival = prev sh_claim103_repeat = { PEER = prev } AND = { NOT = { has_country_flag = sh_incoming_claim@prev } sh_claim108_initiative = { PEER = prev } } }')
    pieces(triggers['sh_counterclaim'],'AND = { has_rival = prev NOR = { has_country_flag = sh_claim70_bound has_country_flag = sh_site63_guide_claim }',
           'OR = { has_country_flag = sh_claim70_bound has_country_flag = sh_site63_guide_claim } has_country_flag = sh_claim70_peer@prev')
    pieces(triggers['sh_account28_rival'],'OR = { has_rival = from '
           'AND = { has_country_flag = sh_claim70_bound sh_claim103_repeat = { PEER = from } } '
           'AND = { has_country_flag = sh_claim70_bound NOT = { has_country_flag = sh_incoming_claim@from } '
           'has_country_flag = sh_claim108_first@from sh_claim108_initiative = { PEER = from } } }')
    pieces(triggers['sh_counterclaim'],triggers['sh_claim70_rival'].rstrip()[:-1].rstrip(),
           'has_country_flag = sh_claim70_peer@prev','has_country_flag = sh_incoming_claim@prev')
    pieces(triggers['sh_account28_rival'],'has_country_flag = sh_claim70_peer@from',
           'NOT = { has_stale_intel = { who = from intel = relative_fleet } }')
    pieces(triggers['sh_account28_rival'], 'NOR = { has_country_flag = sh_lost_to@from '
           'has_country_flag = sh121_oath@from has_truce = from is_guaranteeing = from '
           'has_research_agreement = from has_defensive_pact = from')
    for flag in ('sh_claim108_first','sh_w130_peer','sh_w130_follow','sh_w30_target'):
        pieces(triggers['sh_contact_memory'],'has_country_flag = '+flag+'@$PEER$')
        pieces(effects['sh_forget_stakes'],'remove_country_flag = '+flag+'@$PEER$')
    pieces(bodies[135],'immediate = { set_timed_country_flag = { flag = sh_claim70_served days = 375 } '
           'if = { limit = { has_country_flag = sh_claim70_bound } if = { limit = { sh_account28_rival = yes }')
    pieces(budget['sihai_plan_claims'],'NOT = { has_country_flag = sh_claim70_served } has_country_flag = sh_plan_midpoint')
    expect('sh_claim70_bound' not in budget['sihai_plan_claims'] and
           bodies[135].count('flag = sh_claim70_served days =') == 1, 'Claim receipt and subsidy windows drifted')
    for key in ('sh_claim70_rival','sh_counterclaim'):
        pieces(triggers[key],'NOT = { has_country_flag = renounced_claims@prev }')
    pieces(triggers['sh_w140_claim_review'],'prev = { NOT = { has_country_flag = renounced_claims@root } }')
    pieces(triggers['sh_account28_rival'],'from = { NOT = { has_country_flag = renounced_claims@root } }')
    pieces(effects['sh_war28_record'],'has_country_flag = sh_arm145_sampled@$PEER$',
           'sh_arm145_same = { PEER = $PEER$ }','remove_country_flag = sh_arm43_lock@$PEER$',
           'flag = sh_arm145_flush@$PEER$ days = 1020','id = sihaiwater.497 days = 2880',
           'remove_country_flag = sh_arm145_sampled@$PEER$')
    pieces(triggers['sh_arm145_same'],'has_country_flag = sh_arm145_flush@$PEER$',
           'has_country_flag = sh_arm145_ai@$PEER$ $PEER$ = { is_ai = no }',
           'has_country_flag = sh_arm145_human@$PEER$ $PEER$ = { is_ai = yes }')
    pieces(triggers['sh_arm43_pair'],'sh_arm145_same = { PEER = from }')
    pieces(triggers['sh_arm43_budget'],'sh_mode30_civil = yes sh_arm43_funds = yes sh_arm149_principal = yes')
    pieces(effects['sh_mode30_enter'], 'remove_country_flag = sh_arm43_ready')
    pieces(effects['sh_mode30_tick'], 'has_country_flag = sh_arm43_ready OR = { NOT = { has_country_flag = sh_mode30_valid } '
           'NOT = { check_variable = { which = sh_mode30 value = 0 } } sh_arm149_principal = no } } remove_country_flag = sh_arm43_ready')
    pieces(triggers['sh_arm149_principal'], 'sh_arm145_same = { PEER = prev }',
           'has_country_flag = sh_arm43_chosen@prev has_country_flag = sh_arm43_case@prev',
           'OR = { has_claim = prev has_rival = prev }')
    pieces(triggers['sh_dispatch28_budget'], 'NOT = { AND = { has_country_flag = sh_arm43_ready '
           'sh_arm43_funds = yes sh_arm149_principal = yes } }')
    pieces(effects['sh_arm43_prepare'], 'sh_arm43_commit = yes set_timed_country_flag = { flag = sh_arm43_ready days = 120 } '
           'if = { limit = { sh149_after_truce = yes } run_ai_strategic_data = yes')
    expect(effects['sh_arm43_prepare'].count('run_ai_strategic_data')==1,
           'A post-truce bid must request a single refresh on admission')
    pieces(bodies[497],'flag = sh_arm145_sampled@from days = 1020','id = sihaiwater.498 days = 810')
    for event in (497,498,500):
        pieces(bodies[event],'sh_arm43_pair = yes')
    pieces(read(local.parent/'events'/'sihai_plan.txt'),'SIHAI44 CLAIM same_rival','SIHAI44 CLAIM unverified')
    pieces(budget['sihai_plan_claims'],'sh_bill_safe = yes','NOT = { has_country_flag = sh_claim70_served }')
    pieces(effects['sh_review_bill'], 'sh_site63_bind = yes','sh_site63_authorised = no')
    pieces(effects['sh_enact'], 'sh_bill_safe = yes sh_site63_authorised = yes')
    pieces(effects['sh_site63_observe'], 'has_country_flag = sh_bill44_bound',
           'has_country_flag = sh_site63_$PROJECT$', 'NOT = { has_country_flag = sh_progress_site }')
    pieces(triggers['sh_site63_post_open'], 'sh_chart28_witness = yes', 'sh_settle_outpost_cost = yes')
    pieces(triggers['sh_site63_colony_open'], 'sh_settle_colony_cost = yes')
    # Independent colony report, if the engine ever emits one. Neither
    # its witness nor its mandate may enable another frontier project.
    ready86, launch86 = triggers['sh_col86_ready'], triggers['sh_col86_launch']
    pieces(triggers['sh_frontier'], 'has_ai_expansion_plan = yes')
    domestic87 = ('OR = { has_ai_expansion_plan = no NOT = { has_country_flag = sh_scout } '
                  'has_country_flag = sh_col87_guide has_country_flag = sh_col86_term }')
    pieces(ready86, triggers['sh_frontier'].replace('has_ai_expansion_plan = yes', domestic87),
           'is_difficulty > 2 country_uses_bio_ships = no is_country_type = default',
           'type = alloys amount > 450', 'type = energy amount > 600',
           'NOR = { has_country_flag = sh_settle_consolidate', 'has_country_flag = sh_bill_claim')
    pieces(launch86, 'sh_col86_ready = yes sh_site63_colony_open = yes sh_orbit_room = yes sh_route50_pause = no',
           'NOT = { sh_risk46 = { MONTHS = 12 } }', 'any_owned_fleet = { is_ship_class = shipclass_colonizer }',
           'is_controlled_by = root has_starbase_module = shipyard', 'is_disabled = no is_in_combat = no',
           'is_owned_by = root is_within_borders_of = root has_access_fleet = root',
           'any_system_planet = { is_in_sensor_range_of_country = root is_surveyed = { who = root status = yes }',
           'has_owner = no is_under_colonization = no can_colonize = { who = root status = yes }')
    pieces(triggers['sh_claim87_independent'], 'is_difficulty > 2 country_uses_bio_ships = no sh_claim70_open = yes',
           'sh_costly_contest = no NOT = { sh_risk46 = { MONTHS = 24 } }',
           'any_neighbor_country = { '+triggers['sh_claim70_response'].strip()+' }')
    pieces(triggers['sh_direction36_edge_open'], 'sh_claim87_independent = yes')
    pieces(effects['sh_c71_sites'],'limit = { has_ai_expansion_plan = yes OR = { AND = { has_country_flag = sh_course48_term')
    narrow86 = regular.partition('sh_c71_sites = yes')[2].partition('which = sh_c71_site value = 5')[0]
    pieces(regular, 'limit = { is_difficulty > 2 country_uses_bio_ships = no } if = { limit = { OR = { has_ai_expansion_plan = yes sh_claim87_independent = yes } } sh_c71_sites = yes }')
    pieces(effects['sh_c71_sites'], 'AND = { has_country_flag = sh_course48_term NOT = { has_country_flag = sh_col86_term } } '
           'AND = { has_country_flag = sh_scout sh_asset_plan = yes')
    pieces(narrow86, 'check_variable = { which = sh_c71_site value = 0 } '
           'OR = { has_ai_expansion_plan = no NOT = { has_country_flag = sh_scout } }',
           'NOR = { has_country_flag = sh_plan_live has_country_flag = sh_debate has_country_flag = sh_bill_site',
           'has_country_flag = sh_c75_settle } sh_task290_busy = no sh_col86_launch = yes } '
           'set_variable = { which = sh_c71_site value = 1 }')
    expect(narrow86.count('which = sh_c71_site') == 2 and 'sh_c71_sites =' not in narrow86
           and 'sh_scout' not in launch86 and ready86.count('sh_scout') == 1,
           'A domestic fallback must only replace an empty site with purpose 1')
    pieces(effects['sh_bridge39_accept'], 'flag = sh_site63_guide_colony days = 359 } if = { limit = { '
           'is_difficulty > 2 country_uses_bio_ships = no OR = { has_ai_expansion_plan = no NOT = { has_country_flag = sh_scout } } } '
           'set_timed_country_flag = { flag = sh_col87_guide days = 359 }')
    pieces(effects['sh_trace44_clear'], 'remove_country_flag = sh_col87_guide')
    pieces(triggers['sh_asset_plan'], 'OR = { AND = { sh_frontier = yes has_country_flag = sh_scout',
           'AND = { OR = { AND = { has_country_flag = sh_advice39_edge has_country_flag = sh_site63_guide_colony NOT = { has_country_flag = sh_bill_site } } '
           'AND = { has_country_flag = sh_bill_site has_country_flag = sh_bill44_bound has_country_flag = sh_site63_colony } } '
           'sh_col86_ready = yes sh_settle_colony_cost = yes }')
    pieces(triggers['sh_site63_authorised'], 'AND = { has_ai_expansion_plan = yes has_country_flag = sh_scout '
           'NOR = { has_country_flag = sh_col87_guide has_country_flag = sh_col86_term } } '
           'is_difficulty < 3 country_uses_bio_ships = yes sh_col86_launch = yes')
    pieces(effects['sh_aim31_choose'], 'AND = { has_ai_expansion_plan = yes has_country_flag = sh_scout '
           'NOT = { has_country_flag = sh_col87_guide } } is_difficulty < 3 country_uses_bio_ships = yes sh_col86_launch = yes',
           'has_country_flag = sh_site63_guide_colony OR = { has_country_flag = sh_col87_guide has_ai_expansion_plan = no '
           'NOT = { has_country_flag = sh_scout } } } set_timed_country_flag = { flag = sh_col86_term days = 2880 }')
    pieces(effects['sh_aim31_clear'], 'remove_country_flag = sh_col86_term')
    pieces(triggers['sh_site70_build'], 'NOR = { has_country_flag = sh_col86_term has_country_flag = sh_site63_guide_colony')
    pieces(triggers['sh_site70_contest'], 'OR = { NOT = { has_country_flag = sh_col86_term } has_country_flag = sh_site63_guide_claim }')
    pieces(effects['sh_research_choice'], 'factor = 0 NOT = { has_country_flag = sh_site63_colony }')
    pieces(effects['sh_enact'], 'any_owned_fleet = { is_ship_class = shipclass_colonizer }',
           'flag = sh_site63_served days = 365')
    pieces(bodies[242], 'has_country_flag = sh_bill_site has_country_flag = sh_site63_colony',
           'flag = sh_site63_served days = 365')
    expect('sh_progress_site' not in bodies[242], 'Colony ship cannot count as a landing')
    for route, event in [('post',243),('colony',350),('mega',414)]:
        pieces(bridge,'SIHAI44 PROJECT '+route+' ')
        pieces(effects['sh_trace44_clear'], 'remove_country_flag = sh_site63_guide_'+route)
        pieces(effects['sh_end_plan'], 'remove_country_flag = sh_site63_'+route)
        pieces(effects['sh_account28_start'],'has_country_flag = sh_site63_'+route,
               'flag = sh_account28_'+route+' days = 165')
        pieces(bodies[event],'sh_site63_observe = { PROJECT = '+route+' }',
               'flag = sh_progress_site days = 365')
        pieces(effects['sh_settle_consider'],'OR = { has_country_flag = sh_bill_lab has_country_flag = sh_site63_'+route+' }')
    pieces(bodies[127],'has_country_flag = sh_bill_site has_country_flag = sh_progress_site')
    pieces(triggers['sh_inv63_host'], 'has_communications = root', 'has_commercial_pact = root',
           'has_country_flag = sh_inv63_avoid@prev', 'has_resource = { type = influence amount >= 300 }')
    pieces(triggers['sh_inv63_options'],'count_relation = { limit = { sh_inv63_host = yes } count >= 2 }')
    pieces(bodies[6493],'branch_office_value = { who = from value > 10 }', 'id = sihaiwater.6395 days = 100')
    pieces(bodies[6395],'has_country_flag = sh_inv39_partner@from.owner',
           'branch_office_value = { who = root value > 10 }', 'sh_inv63_avoid@from.owner days = 720')
    pieces(identity,'NOT = { has_country_flag = sh_outlook62_revised }')
    pieces(regular,'has_country_flag = sh_outlook62_contested','set_country_flag = sh_c71_verify',
           'NOT = { check_variable = { which = sh_c71_open_best value = sh_c71_pick } }')
    pieces(bodies[7110],'has_country_flag = sh_c71_verify','sh_question62_accept = { AXIS = home }')
    pieces(effects['sh_question62_accept'], 'set_country_flag = sh_question62_offer',
           'sh_bridge39_accept = { AXIS = $AXIS$ }','remove_country_flag = sh_question62_offer')
    pieces(effects['sh_bridge39_accept'], 'has_country_flag = sh_question62_offer',
           'has_country_flag = sh_outlook62_contested', 'flag = sh_question62_due days = 230')
    pieces(effects['sh_trace44_clear'], 'remove_country_flag = sh_question62_due')
    pieces(triggers['sh_question62_case'], 'sh_mode30_civil = yes', 'has_country_flag = sh_question62_due',
           'has_country_flag = sh_trace44_live','has_truce = $PEER$','has_communications = $PEER$',
           'has_stale_intel = { who = $PEER$ intel = relative_fleet }','sh_risk46 = { MONTHS = 24 }')
    pieces(bodies[10], 'limit = { OR = { sh_pressure = yes AND = { sh_w130_observe = yes sh_w140_claim_review = yes } } }',
           'sh_question62_case = { PEER = prev }')
    pieces(triggers['sh_w140_claim_review'], 'has_claim = prev', 'is_pacifist = no',
           'OR = { has_claim = prev AND = { prev = { NOT = { has_country_flag = renounced_claims@root } } '
           'NOT = { has_country_flag = sh_incoming_claim@prev } sh_claim103_style = yes '
           'sh_claim146_policy = { PEER = prev } sh_w130_means = yes } }',
           'sh_w89_mandate = yes', 'sh_mode30_civil = yes', 'sh_urgent_front = no')
    pieces(effects['sh_w130_nominate'],'sh_w130_open = yes',
           'OR = { sh_pressure = yes sh_w140_claim_review = yes } root = { NOT = { sh_trend_fresh = { PEER = prev INTEL = relative_fleet } } }')
    pieces(bodies[11], 'has_country_flag = sh_w130_follow@from from = { sh_w130_open = yes sh_w140_claim_review = yes }',
           'limit = { from = { sh_pressure = yes } } sh_border_review = yes sh_read_position = yes',
           'limit = { from = { sh_pressure = yes } sh_hedge28_case = yes }',
           'from = { sh_pressure = yes } sh_consult70_window = yes',
           'NOT = { has_stale_intel = { who = from intel = relative_fleet } } } sh_assess_visible = yes',
           'else_if = { limit = { from = { sh_pressure = no } }')
    pieces(effects['sh_focus28_border'], 'flag = sh_question62_seen@prev days = 165')
    pieces(effects['sh_inquest28_decide'], 'has_country_flag = sh_question62_seen@from',
           'sh_question62_case = { PEER = from }','sh_last_envoy = no','remove_country_flag = sh_question62_due',
           'factor = 1.45 has_country_flag = sh_question62_draw','remove_country_flag = sh_question62_draw')
    pieces(triggers['sh_est28_prior'],'has_country_flag = sh_est62_available@$PEER$',
           'has_country_flag = sh_outlook62_contested')
    pieces(triggers['sh_inquest28_can_ask'],'sh_probe62_pause = { PEER = from }')
    for k in ('sh_joint_alert','sh_urgent_front'):
        pieces(triggers[k],'sh_warning62_current = { SOURCE = first OTHER = second }',
               'sh_warning62_current = { SOURCE = second OTHER = first }')
    pieces(triggers['sh_warning62_current'],'has_country_flag = sh_warning59_live',
           'has_country_flag = sh_$SOURCE$@prev', 'has_country_flag = sh_$OTHER$@prev')
    # Distinguish a clear front, an outstanding obligation and a conflict.
    pieces(war,'NOR = { sh_front64_free = yes sh_front64_aid = yes }',
           'AND = { sh_front64_aid = yes sh_loss53 = yes }',
           'NOT = { count_war = { count = 1 limit = { always = yes } } }')
    pieces(compare,'sh_posture42_can_press = yes','sh_posture42_can_relief = yes')
    for option in ('press','guard','relief'):
        pieces(war,'sh_posture42_accept = { AXIS = '+option+' }')
        pieces(compare,'which = sh_war71_'+option+' value = 0.25')
        for other in ('press','guard','relief'):
            if other != option:
                pieces(war,'factor = 0 check_variable = { which = sh_war71_'+other+' value > sh_war71_'+option+' }')
    for k in ('sh_front64_free','sh_front64_aid'):
        pieces(triggers[k],'has_country_flag = sh_rally50_pending','has_country_flag = sh_aid28_pledged',
               'has_country_flag = sh_sortie28_live','has_country_flag = sh_aid28_open',
               'has_country_flag = sh_aid28_outbox','has_country_flag = sh_aid28_seed')
    for k in ('can_press','press','can_relief'):
        pieces(triggers['sh_posture42_'+k],'sh_front64_free = yes')
    pieces(triggers['sh_posture42_can_relief'],'has_country_flag = sh_call44_sampled','sh_front64_aid = yes sh_loss53 = no')
    pieces(triggers['sh_sortie28_ready'],'sh_posture42_press = no')
    pieces(triggers['sh_force75_line'],'is_in_combat = no')
    pieces(bodies[443],'sh_sortie64_local_cover = yes')
    pieces(triggers['sh_sortie64_local_cover'],'has_starbase_module = shipyard','is_colony = yes',
           'NOT = { is_same_value = prevprev }','fleet_power >= prevprev.trigger:fleet_power')
    pieces(triggers['sh_front64_interest'],'has_war_flag = sh_front41_war@prev',
           'has_war_flag = sh_front64_defender@prev','has_war_flag = sh_front64_attacker@prev')
    pieces(triggers['sh_front64_partner'],'has_loyalty >= 25','sh_war_load = no')
    pieces(bodies[6491],'has_country_flag = sh_restore64_due','remove_country_flag = sh_restore64_due',
           'sh_restore64_peace = yes sh_restore64_room = yes sh_restore39_damage = yes')
    hulls = re.findall(r'flag = sh_refit64_lost_(\w+) days = 1280',bodies[280])
    expect(len(hulls)==len(set(hulls))==18,'Review loss families and replacement receipts')
    watches=re.findall(r'sh_refit68_observe = \{ HULL = (\w+) DAYS = (\d+) \}',effects['sh_refit68_open'])
    costs=re.findall(r'sh_refit68_design = \{ HULL = (\w+) SIZE = (\d+) \}',triggers['sh155_refit_capacity'])
    expect(len(watches)==len(costs)==18 and set(dict(watches))==set(hulls)
           and {k.replace('_stage_1','') for k,v in costs}==set(hulls),
           'Review replacement coverage for all recorded hulls')
    pieces(effects['sh_refit68_observe'],'flag = sh_refit64_lost_$HULL$ days = $DAYS$',
           'flag = sh_refit64_typed days = $DAYS$', 'flag = sh_refit28_watch days = $DAYS$')
    pieces(triggers['sh_refit68_capital_ready'],'has_starbase_building = capital_yards',
           'sh_yard68_operating = yes', 'sh_refit68_shared = { SIZE = 80 }')
    pieces(triggers['sh155_refit_capacity'], 'used_naval_capacity_percent < 0.85','sh_refit68_shared = { SIZE = 32 }', 'sh_refit68_capital_ready = yes')
    pieces(bodies[282], 'flag = sh_refit28_build days = 90', 'sh_refit68_open = yes')
    pieces(bodies[282], 'sh139_refit_priority = yes OR = { sh_bid33_sh_refit28_build_alloys = yes '
           'sh_bid33_sh_refit28_build_food = yes sh_bid33_sh_refit28_upgrade_alloys = yes } } run_ai_strategic_data = yes')
    expect(bodies[282].count('run_ai_strategic_data = yes') == 1 and
           bodies[282].index('remove_country_flag = sh_refit28_due') <
           bodies[282].index('remove_country_flag = sh_refit28_candidate') <
           bodies[282].index('run_ai_strategic_data = yes'),
           'Refresh once after committing to a live postwar budget')
    limits=' '.join(folder(base/'country_limits'/'ship_of_size_limits').split())
    pieces(limits,'titan_ships_limit = { ship_types = { titan cosmo_crisis_titan bio_titan cosmo_crisis_stinger } '
           'base = 80 max = 1600 naval_cap_fraction = 0.10')
    for hull in hulls:
        pieces(triggers['sh_refit64_match'],'has_country_flag = sh_refit64_lost_'+hull+' }')
        pieces(bodies[280],'remove_country_flag = sh_refit64_lost_'+hull+' ')
    pieces(bodies[283],'sh_refit64_match = { COUNTRY = root.owner }',
           'has_country_flag = sh_refit28_build has_country_flag = sh_refit64_typed')
    pieces(bodies[280], 'flag = sh_refit28_loss days = 720', 'sh_refit137_next = yes')
    expect('sh151_note_loss' not in bodies[280] and 'sh_refit141_pair' not in bodies[7103]
           and 'sh_refit28_lock' not in bodies[7103] and 'issue_contract' not in bodies[7103],
           'A postwar case cannot suppress a new defensive casualty or issue a contract')
    pieces(bodies[7103], 'has_global_flag = sh_runtime40_ready has_nomads_dlc = yes',
           'is_difficulty > 2 is_at_war = yes is_nomadic = no is_subject = no sh_028_active = yes',
           'exists = from exists = fromfrom is_at_war_with = from',
           'count_war = { count = 1 limit = { always = yes } }',
           'fromfrom = { sh_refit28_own = { COUNTRY = root } }',
           'immediate = { sh151_note_loss = yes }')
    pieces(effects['sh151_note_loss'],
           'sh151_main_defence = yes is_war_participant = { who = from side = attackers }',
           'NOT = { has_war_flag = sh151_requested@root }',
           'OR = { NOT = { has_war_flag = sh151_loss@root } timed_flag_days_left = { flag = sh151_loss@root value <= 330 } }',
           'remove_war_flag = sh151_loss@root set_timed_war_flag = { flag = sh151_loss@root days = 360 }')
    pieces(bodies[7101], 'sh151_review_relief = yes',
           'sh_war71_plan = yes if = { limit = { is_at_war = yes } sh151_seek_relief = yes }')
    pieces(triggers['sh151_may_request'],'has_nomads_dlc = yes','has_war_flag = sh151_loss@root',
           'is_subject = no','count_war = { count = 1 limit = { always = yes } }',
           'has_country_flag = sh151_unverified_cost','has_resource = { type = trade amount >= 12000 }',
           'count_issued_contracts = 0','can_issue_contracts_trigger = yes')
    pieces(triggers['sh151_nomad_contact'], 'NOR = { has_event_chain = contract_join_war_chain is_at_war_with = root',
           'root = { opinion_level = { who = prev level >= neutral } NOT = { is_hostile = prev } '
           'if = { limit = { sh_trend_fresh = { PEER = prev INTEL = diplomatic_pacts } } '
           'NOT = { any_relation = { has_communications = root is_at_war_with = root '
           'OR = { has_non_aggression_pact = prevprev has_defensive_pact = prevprev } } } } }')
    pieces(effects['sh151_seek_relief'],'sh151_needs_relief = yes sh151_may_request = yes',
           'random_relation = { limit = { sh151_nomad_contact = yes } weights = {',
           'factor = 2 root = { has_country_flag = sh157_fought@prev }',
           'factor = 1.25 root = { has_country_flag = sh151_prior_service@prev NOT = { has_country_flag = sh157_fought@prev }',
           'flag = sh151_relief_rest days = 2160',
           'flag = sh151_operator@prev days = 1980',
           'flag = sh157_watch@prev days = 1800 } remove_country_flag = sh151_second_front '
           'set_timed_country_flag = { flag = sh151_followup days = 1980 }',
           'has_country_flag = join_war_contract_active any_issued_mission = { is_mission_type = contract_join_war }')
    pieces(triggers['sh157_relief_seen'],
           'has_country_flag = sh157_watch@$OPERATOR$ has_country_flag = sh151_operator@$OPERATOR$ has_country_flag = hired_nomad_merc@$OPERATOR$',
           'sh_refit28_national = { COUNTRY = $OPERATOR$ } is_cloaked = no is_in_sensor_range_of_country = prev',
           'is_controlled_by = $ENEMY$ is_cloaked = no is_in_sensor_range_of_country = prev',
           'has_war_flag = sh151_relief_war@prev exists = defender defender = { is_same_value = prevprev }',
           'is_war_participant = { who = $OPERATOR$ side = defenders } is_war_participant = { who = $ENEMY$ side = attackers }')
    expect(('on_entering_battle','sihaiwater.7104') in links and ids['sihaiwater.7104']=='country_event',
           'Missing the defensive hire combat callback')
    pieces(bodies[7104], 'is_at_war_with = from exists = fromfrom.solar_system.owner',
           'fromfromfrom.solar_system = { is_same_value = fromfrom.solar_system }',
           'immediate = { fromfrom.solar_system.owner = { if =',
           'OPERATOR = root ENEMY = from FLEET = fromfrom OPPOSING = fromfromfrom } } remove_country_flag = sh157_watch@root',
           'OPERATOR = from ENEMY = root FLEET = fromfromfrom OPPOSING = fromfrom } } remove_country_flag = sh157_watch@from',
           'flag = sh157_fought@root days = 3600', 'flag = sh157_fought@from days = 3600')
    for operator in ('root', 'from'):
        pieces(bodies[7104], f'remove_country_flag = sh157_watch@{operator} '
               'if = { limit = { has_country_flag = sh151_followup } '
               'sh159_confirm_relief = { OPERATOR = '+operator+' }',
               f'remove_country_flag = sh151_operator@{operator} remove_country_flag = sh157_fought@{operator}')
    expect(effects['sh159_close_relief'] ==
           'remove_country_flag = sh151_followup remove_country_flag = sh151_relief_live '
           'remove_country_flag = sh151_second_front', 'Do not remove the operator watch or the contract rest')
    expect(effects['sh159_confirm_relief'] ==
           'sh159_close_relief = yes remove_country_flag = sh151_prior_service@$OPERATOR$ '
           'set_timed_country_flag = { flag = sh151_prior_service@$OPERATOR$ days = 3600 }',
           'The first confirmed join closes exactly one pending review')
    review = effects['sh151_review_relief']
    expect('sh157_fought' not in review, 'Joining a war cannot certify a fleet encounter')
    pieces(review, 'has_war_flag = sh151_relief_war@root sh151_main_defence = yes } every_defender = { '
           'limit = { root = { has_country_flag = sh151_followup has_country_flag = sh151_operator@prev '
           'has_country_flag = hired_nomad_merc@prev } } root = { sh159_confirm_relief = { OPERATOR = prev } }',
           'if = { limit = { has_country_flag = sh151_followup OR = { NOT = { has_country_flag = sh151_relief_live } '
           'NOT = { any_war = { has_war_flag = sh151_relief_war@root sh151_main_defence = yes } }',
           'every_relation = { limit = { root = { has_country_flag = sh151_operator@prev } } root = { '
           'remove_country_flag = sh157_watch@prev remove_country_flag = sh151_operator@prev } } sh159_close_relief = yes')
    pieces(bodies[286], 'flag = sh_refit28_lock days = 560', 'flag = sh_refit28_due days = 405',
           'flag = sh_refit139_first days = 380', 'id = sihaiwater.282 days = 361')
    pieces(bodies[282], 'sh156_review_open = yes sh139_refit_priority = yes',
           'limit = { sh_refit28_ordered = no sh_refit28_available = yes } set_timed_country_flag = { flag = sh_refit28_candidate days = 1 }',
           'sh139_refit_currency = yes', 'has_country_flag = sh_refit139_first',
           'flag = sh_refit139_wait days = 40', 'id = sihaiwater.282 days = 30',
           'remove_country_flag = sh_refit139_first', 'remove_country_flag = sh_refit139_wait')
    pieces(bodies[285], 'sh_refit139_interrupt = yes', 'remove_country_flag = sh_refit28_due')
    pieces(bodies[282], 'sh_refit137_tracked = yes', 'sh_refit137_serving = yes',
           'sh_refit68_serving = no', 'has_country_flag = sh_refit39_completed')
    pieces(bodies[283], 'sh_refit28_own = { COUNTRY = root.owner }', 'sh_refit68_new_hull = yes',
           'limit = { has_country_flag = sh_refit28_loss } sh_refit137_mark = yes',
           'limit = { has_country_flag = sh_refit28_due } sh_refit137_mark = yes')
    pieces(triggers['sh_refit137_serving'],'any_owned_ship = { sh_refit141_survivor = yes }')
    pieces(triggers['sh_refit141_survivor'],'sh_refit141_current = yes',
           'sh_refit64_match = { COUNTRY = root }','sh_refit28_own = { COUNTRY = root }')
    pieces(triggers['sh_refit141_two_serving'],
           'count_owned_ship = { limit = { sh_refit141_survivor = yes } count >= 2 }')
    pieces(bodies[280],'sh_refit64_match = { COUNTRY = root } sh_refit141_current = no',
           'flag = sh_refit141_pair days = 1280', 'remove_country_flag = sh_refit141_pair',
           'flag = sh_refit28_lock value <= 520','flag = sh_refit141_cooldown days = 2340')
    pieces(bodies[282],'sh155_receipts_cover = no } remove_country_flag = sh_refit28_launch',
           'NOT = { has_country_flag = sh_refit141_slot } timed_flag_days_left = { flag = sh_refit28_due value <= 45 }',
           'every_owned_ship = { limit = { sh_refit141_survivor = yes }',
           'flag = sh_refit141_active@root days = 94','sh_refit141_yard = yes')
    pieces(bodies[283],'has_ship_flag = sh_refit141_active@root.owner NOT = { is_same_value = root }',
           'flag = sh_refit141_active@root.owner days = 94')
    pieces(effects['sh_refit141_war_entry'],'has_country_flag = sh_refit28_due',
           'has_country_flag = sh_refit28_lock','is_at_war = yes','sh_028_active = yes',
           'flag = sh_refit141_reopen days = 560')
    for n,reset in [(8,'sh_reopen = yes'),(285,'sh_refit139_interrupt = yes')]:
        expect(bodies[n].index('sh_refit141_war_entry = yes') < bodies[n].index(reset),
               'A war-entry callback may discard the review before recording it')
    pieces(effects['sh_refit137_mark'],'has_country_flag = sh_refit141_slot } root = { set_timed_ship_flag = { flag = sh_refit141_receipt@root.owner days = 1120 }')
    pieces(triggers['sh_refit141_current'],'has_ship_flag = sh_refit141_receipt@root root = { has_country_flag = sh_refit141_slot }')
    pieces(triggers['sh152_late_loss'],'timed_flag_days_left = { flag = sh_refit28_loss value <= 360 }',
           'NOR = { has_country_flag = sh_refit28_lock has_country_flag = sh_refit28_due '
           'has_country_flag = sh_refit141_slot has_country_flag = sh_refit141_reopen '
           'has_country_flag = sh152_late_slot has_country_flag = sh152_late_rest }',
           'sh_refit141_two_serving = no')
    pieces(bodies[280],'has_country_flag = sh_refit28_loss sh152_late_loss = no',
           'limit = { sh_refit137_serving = no } set_timed_country_flag = { flag = sh_refit141_pair days = 1280 }',
           'remove_country_flag = sh_refit28_loss set_timed_country_flag = { flag = sh152_late_slot days = 1280 } '
           'set_timed_country_flag = { flag = sh152_late_rest days = 2340 }',
           'remove_country_flag = sh152_late_slot remove_country_flag = sh_refit28_lock',
           'remove_country_flag = sh152_late_slot remove_country_flag = sh_refit141_slot sh_refit137_next = yes')
    expect(bodies[280].count('sh_refit137_next = yes')==1
           and bodies[280].count('flag = sh_refit28_loss days = 720')==1
           and bodies[280].index('sh_refit137_serving = no') < bodies[280].index('flag = sh152_late_slot days')
           < bodies[280].index('flag = sh_refit28_loss days = 720'),
           'A late second loss must read prior deliveries before opening its own slot')
    pieces(triggers['sh_refit137_tracked'],'has_country_flag = sh152_late_slot')
    pieces(effects['sh_refit137_mark'],'has_country_flag = sh152_late_slot } root = { set_timed_ship_flag = { flag = sh152_late_receipt@root.owner days = 1120 }')
    pieces(triggers['sh_refit141_current'],'has_ship_flag = sh152_late_receipt@root root = { has_country_flag = sh152_late_slot NOT = { has_country_flag = sh_refit141_slot } }')
    for slot,nxt in zip('abc','bca'):
        cursor='sh_refit137_slot_'+slot
        receipt='sh_refit137_receipt_'+slot
        pieces(effects['sh_refit137_next'],'remove_country_flag = '+cursor+
               ' set_timed_country_flag = { flag = sh_refit137_slot_'+nxt+' days = 2340 }')
        pieces(effects['sh_refit137_mark'],'has_country_flag = '+cursor+
               ' } root = { set_timed_ship_flag = { flag = '+receipt+'@root.owner days = 1120 }')
        pieces(triggers['sh_refit141_current'],'has_ship_flag = '+receipt+
               '@root root = { has_country_flag = '+cursor+
               ' NOR = { has_country_flag = sh_refit141_slot has_country_flag = sh152_late_slot } }')
    expect('sh_refit68_new_hull' not in triggers['sh_refit141_survivor']
           and 'sh_refit39_completed' not in bodies[283]
           and all('sh_refit39_delivered' not in bodies[n] for n in (282,283,284)),
           'Do not lose grown replacements or turn an unassigned launch into order history')
    pieces(triggers['sh156_national_upgrade'],'sh_refit28_national = { COUNTRY = root } OR = { is_upgrading = yes sh_refit28_command = yes }')
    pieces(triggers['sh_refit28_ordered'],'any_owned_fleet = { sh156_national_upgrade = yes }')
    pieces(triggers['sh156_parallel_build'],
           'has_country_flag = sh_refit64_typed sh_refit137_tracked = yes sh_refit68_capital = no uses_fauna_ship_sizes = no',
           'count_owned_fleet = { count = 1 limit = { sh156_national_upgrade = yes } }',
           'any_owned_fleet = { sh156_national_upgrade = yes any_owned_ship = { sh_refit28_own = { COUNTRY = root } } NOT = { any_owned_ship = { sh_refit64_match = { COUNTRY = root } } } }',
           'count_owned_starbase = { count >= 2 limit = { sh_yard68_operating = yes } }')
    pieces(triggers['sh156_build_clear'],'OR = { sh_refit28_ordered = no sh156_parallel_build = yes }')
    pieces(triggers['sh156_review_open'],
           'OR = { sh_refit28_ordered = no AND = { sh156_parallel_build = yes sh155_receipts_cover = no sh155_refit_capacity = yes } }')
    pieces(triggers['sh_bid33_sh_refit28_upgrade_alloys'],'sh_refit28_ordered = no sh_refit28_available = yes')
    expect(bodies[280].count('sh156_record_source =') == 5 and
           all('sh156_record_source = { SLOT = '+s+' }' in bodies[280] and
               'sh156_source_pair = { SLOT = '+s+' }' in triggers['sh156_original']
               for s in ('a','b','c','late','reentry')), 'Review casualty origin slots')
    pieces(effects['sh156_record_source'],'flag = sh156_source_$SLOT$@fromfrom.fleet days = 1120',
           'flag = sh156_source_$SLOT$@root days = 1120')
    pieces(triggers['sh156_source_pair'], 'has_fleet_flag = sh156_source_$SLOT$@root root = { has_country_flag = sh156_source_$SLOT$@prev }')
    pieces(bodies[282],'NOT = { has_country_flag = sh_refit141_pair } count_owned_fleet = { count = 1 limit = { sh156_original = yes } }',
           'flag = sh156_accept days = 300','flag = sh156_home@root days = 345','flag = sh156_home@prev days = 345')
    pieces(bodies[283],'AND = { has_country_flag = sh156_accept has_country_flag = sh_refit64_typed }',
           'remove_country_flag = sh_refit28_build remove_country_flag = sh_refit28_watch if = { limit = { '
           'has_country_flag = sh156_accept has_country_flag = sh_refit64_typed is_at_war = no sh156_join_candidate = yes',
           'remove_country_flag = sh156_accept','flag = sh156_new@root days = 44',
           'flag = sh156_new@root.owner days = 44','flag = sh156_launch@root.owner days = 15',
           'country_event = { id = sihaiwater.7156 days = 10 }')
    # Both war entry and peacetime mandate changes must invalidate an
    # unsent merge without losing the receipt of an already issued order.
    pieces(bodies[285], 'has_country_flag = sh156_accept has_country_flag = sh156_pending',
           'sh_refit139_interrupt = yes')
    for route in ('sh_reopen', 'sh_displace'):
        pieces(effects[route], 'sh_cancel_session = yes')
    pieces(effects['sh_cancel_session'], 'sh_refit139_interrupt = yes')
    interrupted = effects['sh_refit139_interrupt']
    pieces(interrupted, 'remove_country_flag = sh156_accept remove_country_flag = sh156_pending')
    expect('remove_country_flag = sh156_sent' not in interrupted,
           'Interrupting an unsent join must not cancel its post-order readback')
    pieces(bodies[7156], 'trigger = { has_country_flag = sh156_pending sh_028_active = yes }')
    pieces(bodies[283], 'root.fleet = { if = { limit = { sh156_launch_free = yes } set_timed_fleet_flag = { flag = sh156_launch@root.owner days = 15 } } }')
    pieces(triggers['sh156_launch_free'], 'num_ships = 1 NOT = { exists = leader } is_fleet_idle = yes has_auto_move_target = no')
    pieces(triggers['sh156_home'],'sh156_home_for = { COUNTRY = root }')
    pieces(triggers['sh156_home_for'],'has_fleet_flag = sh156_home@$COUNTRY$ $COUNTRY$ = { has_country_flag = sh156_home@prev } sh_refit28_national = { COUNTRY = $COUNTRY$ }')
    pieces(triggers['sh156_join_candidate'],'root.fleet = { sh156_home_for = { COUNTRY = root.owner } }',
           'root.fleet = { sh156_launch_free = yes exists = solar_system }',
           'any_owned_fleet = { sh156_home_for = { COUNTRY = root.owner } exists = solar_system solar_system = { is_same_value = root.fleet.solar_system } }')
    pieces(triggers['sh156_new_ship'],'has_ship_flag = sh156_new@root root = { has_country_flag = sh156_new@prev } sh_refit28_own = { COUNTRY = root }')
    pieces(triggers['sh156_idle'],'sh_sortie28_available = yes is_garrison = no is_designable = yes fleet_size > 0')
    pieces(triggers['sh156_singleton'],'has_fleet_flag = sh156_launch@root num_ships = 1 NOT = { exists = leader } sh156_idle = yes any_owned_ship = { sh156_new_ship = yes }')
    pieces(triggers['sh156_can_receive'],'sh156_home = yes NOT = { is_same_value = from } sh156_idle = yes',
           'solar_system = { is_same_value = from.solar_system sh_refit141_system = yes }',
           'which = trigger:fleet_size add = from.trigger:fleet_size value <= root.trigger:command_limit')
    pieces(bodies[7156],'sh156_returned = yes','sh_mode30_alarm = no',
           'count_owned_fleet = { count = 1 limit = { sh156_home = yes } }',
           'count_owned_fleet = { count = 1 limit = { sh156_singleton = yes } }',
           'every_owned_fleet = { limit = { sh156_singleton = yes } root = { country_event = { id = sihaiwater.7157 scopes = { from = prev } } } }',
           'remove_country_flag = sh156_pending')
    pieces(bodies[7157],'sh_028_active = yes has_country_flag = sh156_pending NOT = { has_country_flag = sh156_sent }',
           'is_at_war = no is_subject = no is_nomadic = no exists = from from = { sh156_singleton = yes }',
           'count_owned_fleet = { count = 1 limit = { sh156_can_receive = yes } }',
           'every_owned_fleet = { limit = { sh156_can_receive = yes }',
           'id = sihaiwater.7158 days = 30','from = { queue_actions = { merge_fleet = { target = prev } } }')
    pieces(triggers['sh156_returned'],'any_owned_fleet = { sh156_home = yes any_owned_ship = { sh156_new_ship = yes } }')
    pieces(bodies[7158],'remove_country_flag = sh156_sent','sh156_returned = yes')
    expect('country_event =' not in bodies[7158] and 'queue_actions' not in bodies[7158],
           'No second join request or callback from the receipt')
    for material in ('food','alloys'):
        pieces(triggers['sh_bid33_sh_refit28_build_'+material],'sh_refit28_replace = yes sh156_build_clear = yes sh_refit141_yard = yes')
    pieces(triggers['sh_refit28_available'],'sh_yard_alternative = yes')
    pieces(triggers['sh_refit141_yard'],'any_owned_nonprimary_starbase = { is_orbital_ring = yes',
           'has_starbase_module = orbital_ring_shipyard','is_occupied_flag = no',
           'any_owned_megastructure = {','sh_refit141_mega_safe = yes')
    pieces(triggers['sh_refit141_system'],'is_within_borders_of = root','is_controlled_by = root',
           'is_in_combat = no','any_fleet_in_system = {')
    pieces(triggers['sh_refit68_capital_ready'],'is_megastructure_type = mega_shipyard_3',
           'is_megastructure_type = mega_shipyard_restored','sh_refit141_mega_safe = yes')
    station=effects['sh141_station_finish']
    pieces(station,'is_preferred_weapons = $TYPE$ is_preferred_starbase_weapons = $TYPE$',
           'any_owned_starbase = { sh141_station_safe = no }',
           'any_owned_nonprimary_starbase = { sh141_station_safe = no }')
    expect(station.count('rebuild_owned_starbase_designs = yes')==1
           and station.index('ship = { $PART$ = no }') < station.index('remove_country_flag = sh141_station_pending')
           < station.index('rebuild_owned_starbase_designs = yes') < station.index('ship = { $PART$ = yes }'),
           'Review the single national station refresh and same-station comparison')
    # Keep the normal fleet choice available before medium missiles unlock.
    # Only the station refresh needs the vanilla swarmer technology gate.
    swarm_gate = 'OR = { has_technology = tech_swarmer_missiles_1 has_technology = tech_swarmer_missiles_2 }'
    pieces(effects['sh_choose_adaptation'],
           'limit = { sh_missile_choice = yes } if = { limit = { '+swarm_gate+' } '
           'sh141_station_begin = { CURRENT = preferred_weapon_explosive TYPE = weapon_type_explosive } } '
           'else = { remove_country_flag = sh141_station_pending } '
           'sh_adapt_ship = { MATCH = sh_choose_kinetic TECH = tech_missiles_2 CURRENT = preferred_weapon_explosive '
           'POLICY = weapon_preference PICK = weapon_preference_explosive WATCH = sh_check_explosive } '
           'sh141_station_finish = { CURRENT = preferred_weapon_explosive TYPE = weapon_type_explosive PART = sh141_station_swarmer }')
    expect(triggers['sh141_station_swarmer'] ==
           'OR = { has_component = SWARMER_MISSILE_1 has_component = SWARMER_MISSILE_2 }',
           'Only medium swarmer missiles can confirm a station swarmer change')
    missiles = read(base/'component_templates/00_weapons_missiles.txt')
    for tier in ('1','2'):
        pieces_for_slot = [b for k,b,d in blocks(re.sub(r'(?m)#.*$', '', missiles))
                           if not d and k == 'weapon_component_template' and f'key = "SWARMER_MISSILE_{tier}"' in b]
        expect(len(pieces_for_slot) == 1, 'Review the vanilla swarmer missile definition '+tier)
        pieces(' '.join(pieces_for_slot[0].split()), 'size = medium',
               f'prerequisites = {{ "tech_swarmer_missiles_{tier}" }}', 'weapon_type_explosive', 'm_slot')
    pieces(compact(read(base/'policies/06_policies_fleets_and_starbases.txt')),
           'potential = { '+swarm_gate+' } on_enabled = { clear_starbase_weapon_preference_flags = yes '
           'set_country_flag = preferred_starbase_weapon_explosive set_ai_starbase_weapon_preference = weapon_type_explosive')
    # The shipyard builds the first stage of a biological hull. Later
    # growth must not close dispatch, readiness or covert bids.
    for event in (283,438,499,565,6393):
        pieces(bodies[event], 'sh_refit28_own = { COUNTRY = root.owner }', 'sh_refit68_new_hull = yes')
    pieces(triggers['sh_front209_own'], 'sh_refit28_own = { COUNTRY = $COUNTRY$ }',
           'is_ship_size = crisis_corvette', 'is_ship_size = crisis_destroyer', 'is_ship_size = crisis_cruiser',
           'ship_uses_space_fauna_computers = yes', 'has_ship_owner_type = country',
           'is_owned_by = $COUNTRY$ is_controlled_by = $COUNTRY$ exists = fleet',
           'fleet = { sh_refit28_national = { COUNTRY = $COUNTRY$ } }')
    pieces(triggers['sh_front209_new_hull'], 'sh_refit68_new_hull = yes', 'ship_uses_space_fauna_computers = no',
           'is_ship_size = space_amoeba', 'is_ship_size = space_whale_3', 'is_ship_size = voidworms_small',
           'is_ship_size = crystal_ship_small_blue', 'is_ship_size = cutholoids_hatchling')
    pieces(bodies[490], 'sh_front209_new_hull = yes', 'has_war_flag = sh_front41_war@prev',
           'limit = { has_country_flag = sh_front41_unfilled } remove_country_flag = sh_front41_unfilled')
    pieces(triggers['sh_war39_decline_front'],
           'AND = { has_country_flag = sh_front41_watch has_country_flag = sh_front41_unfilled }')
    pieces(bodies[115],'sh_screen64_line = yes')
    # A role snapshot lasts through delivery. It cannot renew a previous
    # commitment, including when a new request is refused.
    for role in ('subject','independent'):
        pieces(effects['sh_ticket42_draw'], 'sh_role65_'+role+' days = 60')
        pieces(effects['sh_bridge39_clear'], 'remove_country_flag = sh_role65_'+role)
        pieces(effects['sh_adopt65_bind'], 'sh_adopt65_'+role+' days = $DAYS$')
        pieces(effects['sh_bridge42_withdraw'], 'remove_country_flag = sh_adopt65_'+role)
    for action in ('sh_cover54_accept','sh_bridge39_accept','sh_posture42_accept'):
        pieces(effects[action],'sh_role65_same = yes')
    pieces(effects['sh_bridge39_accept'],'sh_adopt65_bind = { DAYS = 360 }')
    pieces(effects['sh_posture42_accept'],'sh_adopt65_bind = { DAYS = 100 }')
    for posture in ('guard','press','relief','supply','repair','prepare','hold'):
        pieces(triggers['sh_posture42_'+posture], 'sh_adopt65_changed = no')
    for key, count in [('sh_aim31_choose',4),('sh_propose',5),('sh_bill44_bind',1)]:
        expect(effects[key].count('sh_adopt65_changed = no')==count,'Check live role before '+key)
    pieces(triggers['sh_question62_case'],'sh_adopt65_changed = no')
    for number in (146,147):
        pieces(bodies[number],'sh_access65_permit = yes')
    expect(bodies[147].count('sh_access65_defer = yes')==2,'Review symmetric public deferral')
    pieces(effects['sh_access65_defer'],'flag = sh_access65_deferred@root days = 70')
    pieces(triggers['sh_access65_reply'],'sh_route28_reply@from','sh_access65_deferred@from')
    expect(effects['sh_access_result'].index('sh_access65_reply = yes') <
           effects['sh_access_result'].index('sh_gap35_note = yes'),'Missing visible commitment before blame')
    pieces(bodies[193],'sh_route65_trade@from','sh_route65_science@from')
    pieces(bodies[520],'sh_access39_free = yes')
    pieces(triggers['sh_envoy28_pair'],'NAND = { has_country_flag = sh_envoy28_human@from has_country_flag = sh_envoy28_ai@from }')
    pieces(triggers['sh_market65_priority'],'sh_mode30_supply = yes','sh_due46 = { GOOD = minerals MONTHS = 2 }')
    pieces(effects['sh_supplier_choice'],'sh_market65_priority = yes')
    pieces(triggers['sh_supplier_ready'],'sh_market65_priority = yes')
    pieces(effects['sh_office28_allocate'],'sh_sponsor65_window = yes','sh_sponsor65_live days = 150')
    pieces(triggers['sh_sponsor65_window'],'sh_firm65_only = yes','has_valid_civic = civic_private_prospectors',
           'ai_colonize_plans > 0','has_resource = { type = trade amount > 500 }','is_controlled_by = prev')
    pieces(bodies[242],'remove_country_flag = sh_sponsor65_live')

    for option, fallback in [('repair','supply'),('prepare','hold')]:
        pieces(war,'sh_posture42_can_'+option+' = yes sh_war71_preserve = no',
               'sh_posture42_accept = { AXIS = '+option+' }','sh_posture42_accept = { AXIS = '+fallback+' }')
    pieces(rules('script_values')['sh_line61_floor'],'add = trigger:fleet_power mult = 0.20')
    pieces(triggers['sh_force75_line'],'sh_refit28_national = { COUNTRY = prev }',
           'is_mobile = yes','exists = solar_system','is_disabled = no','is_upgrading = no',
           'is_being_repaired = no','sh_refit28_command = no','has_fleet_order = repair_fleet_order',
           'has_fleet_order = return_fleet_order','has_fleet_order = merge_fleet_order',
           'has_fleet_order = evade_hostiles_order','has_fleet_flag = sh_sortie28_crossed',
           'fleet_power > 0','fleet_size >= 80 fleet_power >= prev.value:sh_line61_floor')
    pieces(triggers['sh_force75_line'],'is_system_locked = no','has_fleet_order = follow_order')
    pieces(triggers['sh_force61_ready'],'sh_war75_exposed = yes',
           'count_owned_fleet = { count >= 2 limit = { sh_force75_line = yes } }',
           'any_owned_fleet = { sh_force75_line = yes is_fleet_idle = yes',
           'is_in_sensor_range_of_country = prevprev','is_controlled_by = prevprevprev',
           'is_capital_system = yes', 'NOT = { has_country_flag = sh_war75_capital }',
           'hostile_military_power = { who = prevprev safety_buffer = no value <= 0 }',
           'else = { any_owned_fleet = { sh_force75_line = yes } }')
    pieces(triggers['sh_war75_exposed'],'has_country_flag = sh_war75_capital',
           'has_country_flag = sh_war75_repeat','sh_bold52 = no','sh_war75_contact value > 180')
    pieces(effects['sh_war75_record_home'],'is_capital_system = yes','sh_war75_capital days = 360',
           'NOT = { has_country_flag = sh_home53_recent }','sh_war75_repeat days = 360','sh_war75_contact days = 360')
    expect(bodies[566].count('sh_war75_record_home = yes')==2, 'Record only our own conflict on both callback sides')
    for k in ('can_repair','can_prepare','can_press','press'):
        pieces(triggers['sh_war76_prepared' if k == 'can_prepare' else 'sh_posture42_'+k],'sh_guard61_yard = yes')
        if k.endswith('press'):
            pieces(triggers['sh_posture42_'+k],'sh_force61_ready = yes')
    for k in ('yard','site'):
        pieces(triggers['sh_guard61_'+k],'any_owned_starbase','is_controlled_by = prev',
               'has_starbase_size >= starbase_starport','fleet = { is_disabled = no is_in_combat = no }')
    pieces(triggers['sh_guard61_yard'],'has_starbase_module = shipyard prev = { uses_fauna_ship_sizes = no }',
           'has_starbase_module = beastport prev = { uses_fauna_ship_sizes = yes }')
    pieces(triggers['sh150_muster_yard'],'limit = { uses_fauna_ship_sizes = yes }',
           'has_starbase_module = beastport','solar_system = { sh_refit141_system = yes }',
           'else = { any_owned_starbase = { sh_yard68_operating = yes } }')
    pieces(effects['sh_w30_plan'],'sh150_muster_yard = yes')
    pieces(bodies[498],'sh_arm43_funds = yes sh150_muster_yard = yes')
    pieces(triggers['sh_guard61_rebuild'],'uses_fauna_ship_sizes = no','used_naval_capacity_percent < 0.75',
           'NOR = { has_country_flag = sh_launch50_seen has_country_flag = sh_port51_watch }',
           'sh_guard61_yard = no sh_guard61_site = yes')
    pieces(triggers['sh_fortify'],'sh_posture42_eligible = yes','sh_guard61_rebuild = yes')
    pieces(effects['sh_posture42_accept'],'sh_guard61_rebuild = yes',
           'NOR = { has_starbase_module = shipyard is_starbase_building_module = shipyard }',
           'flag = sh_port61_empty days = 99','flag = sh_port61_track days = 99')
    pieces(port,'has_country_flag = sh_port61_track','has_country_flag = sh_observe50 sh_posture42_guard = yes',
           'sh_outcome50 = { KIND = guard_yard_added }','sh_outcome50 = { KIND = guard_yard_queued }')
    expect(port.count('has_starbase_flag = sh_port61_empty is_owned_by = prev is_controlled_by = prev')==2,
           'Both yard outcomes must refer to the same controlled baseline')
    pieces(effects['sh_port51_drop'],'remove_starbase_flag = sh_port61_empty')
    for n in (567,568):
        pieces(bodies[n],'remove_country_flag = sh_port61_track')
    pieces(effects['sh_sortie28_send'],'country_event = { id = sihaiwater.6101 days = 45 }')
    pieces(bodies[6101],'NOT = { any_owned_fleet = { sh_aid61_tracking = yes } }')
    pieces(bodies[6102],'exists = fromfrom','is_owned_by = root','has_fleet_flag = sh_sortie28_sent@owner')
    pieces(bodies[444],'remove_fleet_flag = sh_sortie28_arrived@owner','sh_aid58_release = yes')
    for n in (6101,6102):
        pieces(bodies[n],'sh_aid61_live = yes','sh_aid58_release = yes')
        expect(not any(task in bodies[n] for task in ('country_event =','queue_actions','sh_aid28_recognise','sh_sortie28_send')),
               'Observation release cannot issue another order or reward')
    for role in ('invasion','commit'):
        flag='sh_front61_'+role
        pieces(bodies[487],'flag = '+flag+'@root days = 5400')
        pieces(triggers['sh_war39_decline_front'],'has_war_flag = '+flag+'@prev')
        pieces(bodies[491],'remove_war_flag = '+flag+'@root')
    pieces(triggers['sh_war39_decline_front'],'defender_war_exhaustion > 0.35','attacker_war_exhaustion > 0.45',
           'has_country_flag = sh_front61_regroup used_naval_capacity_percent < 0.70')
    pieces(bodies[491],'flag = sh_front61_regroup days = 180','remove_country_flag = sh_restore39_due',
           'timed_flag_days_left = { flag = sh_restore39_due value > 79 }',
           'flag = sh_restore39_lock days = 1','flag = sh_restore39_due days = 80','id = sihaiwater.6391 days = 60')
    pieces(bodies[6391],'timed_flag_days_left = { flag = sh_restore39_due value < 21 }')
    for good in ('energy','food','minerals','alloys','consumer_goods'):
        pieces(output,'has_country_flag = sh_yield60_'+good,
               'resource_income_compare = { resource = '+good+' value > 0 }')
        pieces(effects['sh_yield60_clear'],'remove_country_flag = sh_yield60_'+good)
    for reset in ('sh_forget_projects','sh_displace'):
        pieces(effects[reset],'sh_yield60_clear = yes')
    pieces(output,'has_country_flag = sh_home_fit','NOR = { has_country_flag = sh_home_poor',
           'country_uses_bio_ships = yes','country_uses_bio_ships = no')
    # Only real, current exchange opportunities can bind a new term.
    pieces(triggers['sh_direction36_exchange_open'],'OR = { sh_coalition = yes sh_new_capital = yes }')
    partner = triggers['sh_trade67_partner']
    pieces(partner,'has_communications = prev has_commercial_pact = prev',
           'prev = { has_communications = prev', 'sh_sensitive_link = { PEER = prev }',
           'sh_disputed = { PEER = prev }','has_country_flag = sh_conf39_private@prev')
    expect('root' not in partner,'Review participant scope')
    pieces(effects['sh_c71_trade'],'sh_trade67_partner = yes','sh_new_capital = yes','sh_coalition = yes',
           'prev = { sh_trade67_reciprocal = { PEER = prev } }',
           'prev = { NOT = { sh_trade67_uncertain = { PEER = prev } } }',
           'sh_contract = yes','sh_assembly = yes')
    pieces(regular,'sh_c71_trade = yes','check_variable = { which = sh_c71_trade_pick value > 0 }')
    pieces(effects['sh_exchange67_accept'],'set_country_flag = sh_exchange67_offer_$PURPOSE$',
           'sh_bridge39_accept = { AXIS = exchange }','remove_country_flag = sh_exchange67_offer_$PURPOSE$')
    for kind,other,legal in [('firm','pact','sh_new_capital'),('pact','firm','sh_coalition')]:
        pieces(effects['sh_bridge39_accept'],'has_country_flag = sh_exchange67_offer_'+kind+
               ' NOT = { has_country_flag = sh_exchange67_offer_'+other+' } '+legal+' = yes',
               'flag = sh_exchange67_guide_'+kind+' days = 359')
        pieces(effects['sh_propose'],'factor = 0 '+legal+' = no } modifier = { factor = 0 has_country_flag = sh_exchange67_guide_'+other)
        pieces(effects['sh_trace44_clear'],'remove_country_flag = sh_exchange67_guide_'+kind)
        pieces(bodies[127],'has_country_flag = sh_bill_'+kind+' has_country_flag = sh_progress_'+kind)
        pieces(bridge,'SIHAI44 EXCHANGE '+kind+' ')
        for verify in ('yes','no'):
            pieces(bodies[7110],'sh_exchange67_accept = { PURPOSE = '+kind+' VERIFY = '+verify+' }')
    expect(bodies[127].index('flag = sh_progress_pact days') < bodies[127].index('sh_bill44_clear = yes'),
           'Missing assembly update before exchange result')
    # A price correction is not evidence of fraud or an undelivered good.
    pieces(bodies[195],'factor = 0 sh_quote67_reserve = no','flag = sh_withheld@from days = 1080',
           'id = sihaiwater.197 days = 8 scopes = { from = root }')
    pieces(bodies[196],'sh_note_quote = { NEW = stable OLD = changing WITHDRAW = no }')
    pieces(bodies[197],'sh_note_quote = { NEW = changing OLD = stable WITHDRAW = yes }')
    pieces(bodies[316],'sh_quote67_topic = yes sh_mode30_supply = yes sh_task290_live = no sh_funds28_reprice = yes',
           'flag = sh_supplier_spot days = 32')
    pieces(effects['sh_quote67_record'],'remove_country_flag = sh_quote67_repeat_$GOOD$@from',
           'sh_quote67_same = { GOOD = $GOOD$ PEER = from }','flag = sh_quote67_repeat_$GOOD$@from days = 1080',
           'flag = sh_quote67_ai_$GOOD$@from days = 1800','flag = sh_quote67_human_$GOOD$@from days = 1800')
    # Quote stability outlives the dispatch address. Check the author's
    # control type at receipt and again wherever stability changes a choice.
    for event in (196,197):
        pieces(bodies[event],'sh_receive_quote_update = yes')
    pieces(triggers['sh_receive_quote_update'],'NOT = { has_country_flag = sh_quote_counted@from }','sh_quote28_current = yes')
    pieces(triggers['sh_quote28_current'],'from = { sh_quote28_partner = yes }')
    pieces(triggers['sh_quote28_partner'],'sh_link = yes root = { NOT = { has_country_flag = sh_quote28_human@prev } }',
           'sh_player28_supplier = yes root = { has_country_flag = sh_quote28_human@prev }')
    pieces(effects['sh_note_quote'],'flag = sh_quote_counted@from days = 160')
    for reset in ('sh_break_contact','sh_mineral28_cancel'):
        pieces(effects[reset],'sh_clear_quote_memory = { PEER = $PEER$ }')
    pieces(effects['sh_shift_quote'],
           'NOT = { sh_quote_same_author = { GOOD = $GOOD$ PEER = from } } } remove_country_flag = sh_quote_$OLD$_$GOOD$@from } '
           'remove_country_flag = sh_quote_author_ai_$GOOD$@from remove_country_flag = sh_quote_author_human_$GOOD$@from '
           'if = { limit = { has_country_flag = sh_quote_$OLD$_$GOOD$@from } remove_country_flag = sh_quote_$OLD$_$GOOD$@from',
           'flag = sh_quote_$NEW$_$GOOD$@from days = 1800 } if = { limit = { has_country_flag = sh_quote28_human@from } '
           'set_timed_country_flag = { flag = sh_quote_author_human_$GOOD$@from days = 1800 } } '
           'else = { set_timed_country_flag = { flag = sh_quote_author_ai_$GOOD$@from days = 1800 } }')
    for author,other,ai in (('ai','human','yes'),('human','ai','no')):
        pieces(triggers['sh_quote_same_author'],'AND = { has_country_flag = sh_quote_author_'+author+'_$GOOD$@$PEER$ '
               'NOT = { has_country_flag = sh_quote_author_'+other+'_$GOOD$@$PEER$ } $PEER$ = { is_ai = '+ai+' } }')
    pieces(effects['sh_supplier_choice'],'sh_quote_memory = { STATE = stable PEER = prev }',
           'sh_quote_memory = { STATE = changing PEER = prev }')
    pieces(triggers['sh_quote28_wait_reason'],'sh_quote_memory = { STATE = changing PEER = from }')
    pieces(bodies[316],'sh_quote_memory = { STATE = stable PEER = from } } set_timed_country_flag = { flag = sh_supplier_signal days = 42 }')
    for good in ('power','food','goods'):
        pieces(effects['sh_note_quote'],'has_country_flag = sh_seek_'+good+' } sh_shift_quote = { GOOD = '+good+' NEW = $NEW$ OLD = $OLD$ }')
        pieces(triggers['sh_quote_memory'],'AND = { has_country_flag = sh_seek_'+good+' has_country_flag = sh_quote_$STATE$_'+good+
               '@$PEER$ sh_quote_same_author = { GOOD = '+good+' PEER = $PEER$ } }')
        for author in ('ai','human'):
            pieces(effects['sh_clear_quote_memory'],'remove_country_flag = sh_quote_author_'+author+'_'+good+'@$PEER$')
        pieces(triggers['sh_quote67_unsettled'],'sh_quote67_repeat_'+good+'@$PEER$')
        pieces(effects['sh_clear_quote_memory'],'remove_country_flag = sh_quote67_repeat_'+good+'@$PEER$')
    pieces(triggers['sh_quote67_pair'],'is_difficulty > 3','has_commercial_pact = $PEER$',
           'has_intel = { who = $PEER$ intel = resource_production }')
    # Observe one's own civilian traffic. A review cannot issue a new opening.
    pieces(triggers['sh_route67_civilian'],'is_controlled_by = root','is_cloaked = no')
    pieces(triggers['sh_route67_means'],'sh_risk46 = { MONTHS = 12 }','sh_route67_civilian = yes')
    pieces(bodies[193],'sh_route67_civilian = yes','is_owned_by = from','flag = sh_route67_use@from days = 2160')
    expect('sh_open_own_side' not in bodies[193], 'A transit observation issued an opening')
    for event in (144,147):
        pieces(bodies[event],'sh_route67_protect = yes','sh_route67_leverage = yes')
    pieces(effects['sh_break_contact'],'remove_country_flag = sh_route67_use@$PEER$')
    pieces(triggers['sh_inquiry_envelope'],'sh_ready_operation = yes owner = { sh_probe62_mandate = { PEER = prev.target } }')
    pieces(triggers['sh_probe67_origin'],'sh_probe67_sponsor@ruler','sh_probe67_ai@from','sh_probe67_human@from')
    for event in (229,231):
        pieces(bodies[event],'sh_probe67_origin = no','sh_probe62_mandate = { PEER = from }')
    expect(not any(k in triggers for k in ('sh_envoy28_room','sh_envoy28_same','sh_flank40_same')),
           'Retired recall selection may not restart')
    pieces(bodies[397],'sh_envoy67_cause@from','sh_attribution = { PEER = from }','flag = sh_envoy67_recalled@from days = 720')
    pieces(triggers['sh_envoy67_restraint'],'sh_attribution = { PEER = $PEER$ }','sh_disputed = { PEER = $PEER$ }')
    for stamp in ('sh_envoy28_spy','sh_envoy67_recalled','sh_flank40_case','sh_flank40_verify','sh_flank40_follow'):
        pieces(triggers['sh_contact_memory'],'has_country_flag = '+stamp+'@$PEER$')
        pieces(effects['sh_probe_disconnect'],'remove_country_flag = '+stamp+'@$PEER$')
    pieces(triggers['sh_course48_feasible'],
           'NOT = { has_country_flag = sh_exchange67_guide_pact } sh_new_capital = yes',
           'NOT = { has_country_flag = sh_exchange67_guide_firm } sh_coalition = yes')
    pieces(output,'has_country_flag = sh_course48_term','has_country_flag = sh_c71_fragile',
           'has_country_flag = sh_c71_lab_short','has_country_flag = sh_c71_edge_short')
    pieces(identity,'check_variable = { which = sh_c71_$AXIS$ value > 99 }',
           'check_variable = { which = sh_c71_yield value = $ID$ }')
    # Re-evaluate the same site, owner and occupation in the acting country.
    staff = triggers['sh_jobs66_report']
    pieces(staff, 'has_country_flag = sh_jobs66_shift_$GOOD$',
           'resource_income_compare = { resource = $GOOD$ value < 0 }',
           'any_owned_planet = { has_planet_flag = sh_jobs66_shift_$GOOD$@prev',
           'is_owned_by = prev is_controlled_by = prev',
           'is_variable_set = sh_jobs66_base_$GOOD$',
           'num_assigned_jobs = { job = $JOB$ value <= sh_jobs66_base_$GOOD$ }',
           'has_forbidden_jobs = $JOB$',
           'free_jobs_of_type = { job = $JOB$ include_deprioritized_jobs = no value >= 50 }')
    expect('root' not in staff.lower() and staff.index('has_country_flag')<staff.index('any_owned_planet'),
           'Recheck country scope and prefilter before scanning colonies')
    pieces(effects['sh_jobs66_shift'],'trigger = num_assigned_jobs parameters = { job = $JOB$ }',
           'variable = sh_jobs66_base_$RESOURCE$', 'is_variable_set = sh_jobs66_base_$RESOURCE$',
           'flag = sh_jobs66_shift_$RESOURCE$@from days = 540','flag = sh_jobs66_shift_$RESOURCE$ days = 540')
    pieces(effects['sh_jobs60_drop_role'],'remove_planet_flag = sh_jobs66_shift_$GOOD$@$WHO$',
           'clear_variable = sh_jobs66_base_$GOOD$')
    pairs = [('energy','technician'),('minerals','miner'),('food','farmer'),('alloys','foundry'),('consumer_goods','artisan')]
    for good,job in pairs:
        pieces(output,'sh_jobs66_report = { GOOD = '+good+' JOB = '+job+' } } set_country_flag = sh_c71_vacant_'+good)
        pieces(effects['sh_jobs66_forget'],'remove_country_flag = sh_jobs66_shift_'+good)
        pieces(effects['sh_c71_release'],'remove_country_flag = sh_c71_vacant_'+good)
        pieces(bodies[512],'sh_jobs66_divert = { JOB = '+job+' GOOD = '+good+' }')
    for reset in ('sh_forget_projects','sh_displace'):
        pieces(effects[reset],'sh_jobs66_forget = yes')
    pieces(triggers['sh_jobs66_divert'],'sh_task290_live = no','has_planet_flag = sh_jobs66_divert@root',
           'NOT = { sh_staff28_labour = { JOB = $JOB$ MIN = 50 } }')
    pieces(staff, 'sh_jobs66_stable = yes')
    pieces(triggers['sh_jobs66_stable'],'has_building_construction = no','has_current_purge = no',
           'has_orbital_bombardment = no','has_carrier_flag = sh_booking@owner')
    meter66 = ' '.join(re.sub(r'(?m)#.*$', '', read(local/'scripted_effects'/'sihai_orders.txt')).split())
    pieces(meter66,'job = $JOB$ include_deprioritized_jobs = no value >= 50 } } log = "SIHAI JOBS eligible opening at least 50"',
           'job = $JOB$ include_deprioritized_jobs = no value > 0 } } log = "SIHAI JOBS residual opening below 50"',
           'SIHAI JOBS no active opening')
    pieces(triggers['sh_ore28_expand'],'count >= 200 limit = { sh_labour66_available = yes can_work_specific_job = miner')
    pieces(triggers['sh_labour66_available'],'is_unemployed = yes','is_pop_category = civilian',
           'free_amenities >= 100','resource_income_compare = { resource = trade value >= 3 }',
           'habitability = { who = prev value >= 0.65 }')
    pieces(triggers['sh_cap28_worker'],'count >= $MIN$','sh_labour66_available = yes','can_work_specific_job = $JOB$')
    pieces(triggers['sh_lab39_pair'],'count >= 120','can_work_specific_job = $FIRST$','can_work_specific_job = $SECOND$')
    science = ('engineer','physicist','biologist')
    pieces(triggers['sh_cap28_site'],'count >= 180')
    for i,job in enumerate(science):
        pieces(triggers['sh_cap28_site'],'sh_cap28_worker = { JOB = '+job+' MIN = 60 }')
        for second in science[i+1:]:
            pieces(triggers['sh_cap28_site'],'sh_lab39_pair = { FIRST = '+job+' SECOND = '+second+' }')
    for job in ('artisan','foundry'):
        pieces(triggers['sh_cap28_site'],'sh_cap28_worker = { JOB = '+job+' MIN = 200 }')
    for good in ('energy','minerals','food','alloys','consumer_goods'):
        pieces(civil,'has_country_flag = sh_gap32_'+good+' sh_gap32_'+good+' = yes')
    for branch in ('sh_inspect_industry','sh_specialise_world'):
        pieces(effects[branch],'NOR = { has_planet_flag = sh_staff29_hold has_planet_flag = sh_jobs47_pending }')
    pieces(bodies[330],'has_country_flag = sh_d35_switch_minerals','flag = sh_ore55_deferred days = 100')
    pieces(bodies[331],'sh_ore28_case = yes','has_country_flag = sh_ore55_deferred','sh_ore28_funds = yes','remove_country_flag = sh_ore55_now')
    pieces(effects['sh_ore28_choose'],'has_country_flag = sh_ore55_now','sh_ore28_funds = yes')
    pieces(effects['sh_d35_compare'],'has_country_flag = sh_make_$GOOD$','sh_target_$GOOD$ = yes')
    pieces(effects['sh_mode30_enter'],'flag = sh_cover55_interrupted days = 100')
    pieces(bodies[569],'has_country_flag = sh_cover55_interrupted','sh_peace39_clear = no',
           'sh_mode30_supply = no','sh_chain37_active = yes','is_variable_set = sh_cover54_good',
           'NOT = { check_variable = { which = sh_mode30 value = 0 } }')
    expect('sh_target_' not in bodies[569], 'A recovered deficit must remain measurable')
    for letter in 'abcd':
        pieces(bodies[569],'is_variable_set = sh_cover54_'+letter,
               'which = sh_cover54_'+letter+' value >= 100',
               'which = sh_cover54_'+letter+' value <= '+('549' if letter=='a' else '999'))
    for good in ('energy','food','minerals','consumer_goods'):
        pieces(effects['sh_cover54_accept'],'resource = '+good+' } variable = sh_cover55_before')
        pieces(bodies[569],'NOT = { has_country_flag = sh_make_'+good+' } check_variable = { which = sh_cover55_after value < 0 }',
               'resource = '+good+' } variable = sh_cover55_after',
               'sh_cover55_feedback = { GOOD = '+good+' }')
    pieces(effects['sh_cover55_feedback'],'sh_cover55_after value > sh_cover55_before',
           'sh_cover55_after value > sh_d35_before','remove_country_flag = sh_d35_failed_$GOOD$',
           'remove_country_flag = sh_d35_switch_$GOOD$','remove_country_flag = sh_ore55_deferred')
    expect('set_timed_country_flag' not in bodies[569]+effects['sh_cover55_feedback'], 'Cover review must not create a second penalty')
    pieces(effects['sh_cover54_accept'],'sh_focus54_current = no','sh_mode30_civil = yes','sh_mode30_supply = yes',
           'sh_chain37_active = no','sh_risk46 = { MONTHS = 12 }','sh_revoke41_ticket',
           'sh_receipt43_advice = yes','sh_receipt43_veto = yes','sh_bridge39_clear = yes')
    pieces(effects['sh_cover46'],'sh_focus54_current = no')
    pieces(effects['sh_cover54_accept'],'sh_cover54_wait days = 100','id = sihaiwater.569 days = 90')
    pieces(effects['sh_bridge39_forget'],'sh_cover54_clear = yes')
    pieces(bodies[569],'sh_028_active = yes','has_country_flag = sh_cover54_wait','sh_cover54_clear = yes')
    for field in 'abcd':
        pieces(effects['sh_cover54_accept'],'which = sh_cover54_'+field+' value = sh_ticket39_'+field)
        pieces(effects['sh_cover54_clear'],'clear_variable = sh_cover54_'+field)
    for good in ('energy','food','minerals','consumer_goods'):
        for result in ('balanced','short','buffered','redirected','improving','interrupted','unknown'):
            pieces(read(local.parent/'events'/'sihai_outcome.txt').split('id = sihaiwater.569',1)[1],
                   'SIHAI44 COVER '+good+'_'+result+' '+' '.join('[This.sh_cover54_'+f+']' for f in 'abcd'))
    pieces(civil,'sh_risk46 = { MONTHS = 12 } } sh_c71_shortage = yes')
    for good in ('energy','food','minerals','consumer_goods'):
        for tag in ('ADVICE cover_','VETO cover_'):
            pieces(bridge,'SIHAI39 '+tag+good+' '+ticket_suffix)
        pieces(effects['sh_c71_shortage'],'sh_first46 = { GOOD = '+good+' }','has_country_flag = sh_make_'+good)
        pieces(bodies[7110],'sh_cover54_accept = { AXIS = cover_'+good+' }')
        gate='sh_first46 = { GOOD = '+good+' }'
        pieces(triggers['sh_focus54_current'],'has_country_flag = sh_make_'+good,gate)
        pieces(effects['sh_cover54_accept'],gate,'has_country_flag = sh_offer39_cover_'+good+' } sh_focus34_set_'+good+' = yes')
    for axis in ('home','lab','edge','exchange'):
        pieces(triggers['sh_admission39_'+axis],'NOT = { sh_risk46 = { MONTHS = 12 } }')
    for route in ('lab','edge'):
        pieces(regular,'has_country_flag = sh_c71_'+route+'_delay } subtract_variable = { which = sh_c71_'+route+' value = 2 }')
    # Retire the ambiguous legacy signal even in campaigns imported mid-plan.
    # Observation must not change the original reward for higher difficulty.
    pieces(effects['sh_enact'], 'flag = sh_plan_midpoint days = 210', 'sh_civic73_begin = yes', 'sh_lab73_start = yes')
    pieces(effects['sh_end_plan'], 'sh_civic73_clear = yes', 'sh_lab73_clear = yes', 'sh_bill44_clear = yes')
    pieces(bodies[132], 'sh_lab73_observe = yes', 'OR = { is_difficulty < 4 NOT = { has_country_flag = sh_account28_terms } }', 'flag = sh_progress_lab days = 165')
    for k in ('sh_lab73_review', 'sh_civic73_review'):
        expect(bodies[127].index(k+' = yes') < bodies[127].index('sh_bill44_clear = yes'), 'Missing project identity at review')
    for n, kind in [(131,'agenda'), (134,'tradition')]:
        pieces(bodies[n], 'sh_civic73_observe = { KIND = '+kind+' }', 'sh_civic44_observe = yes')
    pieces(effects['sh_civic73_observe'], 'sh_civic73_live = yes', 'sh_civic73_ticket = yes', 'remove_country_flag = sh_civic73_watch')

    for n in range(7301,7307):
        pieces(bodies[n], 'sh_pact73_unseen', 'set_timed_country_flag', 'days = 1')
        expect('create_message' not in bodies[n] and 'add_opinion_modifier' not in bodies[n], 'Pact reporting must be passive')
    expect('sh_progress_civic' not in state_text and state_text.count('flag = sh_reform49_seen days = 165') == 1,
           'Only a verified civic milestone can record progress')
    expect(state_text.count('sh_civic44_observe = yes') == 2 and
           all('sh_civic44_observe = yes' in bodies[e] for e in (131,134)),
           'Civic progress must originate at agenda completion or tradition adoption')
    for hook,num,scope in [('on_ship_built',565,'ship'),('on_entering_battle',566,'country')]:
        ident='sihaiwater.'+str(num)
        expect((hook,ident) in links and ids[ident]==scope+'_event','Missing posture observation '+hook)
        pieces(bodies[num], 'has_global_flag = sh_runtime40_ready','has_country_flag = sh_observe50','sh_028_active = yes')
    pieces(bodies[565], 'sh_refit28_own = { COUNTRY = root.owner }','sh_launch50_seen days = 100')
    pieces(bodies[566], 'is_at_war_with = from','sh_refit28_national = { COUNTRY = root }',
           'fromfrom.solar_system.owner = { is_same_value = root }','sh_contact50_seen days = 100')
    pieces(bodies[566],'fromfromfrom = { sh_refit28_national = { COUNTRY = from } }',
           'solar_system = { is_same_value = fromfrom.solar_system }')
    for event,number,scope in [('on_starbase_transfer',567,'ship'),('on_starbase_occupied',568,'country')]:
        ident = 'sihaiwater.'+str(number)
        expect((event, ident) in links and ids[ident]==scope+'_event','Review ownership change '+event)
        pieces(bodies[number], 'sh_port51_sample = yes','sh_port51_drop = yes','remove_country_flag = sh_port51_watch')
    for module in ('shipyard','anchorage'):
        pieces(effects['sh_posture42_accept'],'is_starbase_building_module = '+module+' NOT = { has_starbase_module = '+module+' }',
               'flag = sh_port51_'+module+' days = 99')
        pieces(port,'has_starbase_flag = sh_port51_'+module+' has_starbase_module = '+module)
        pieces(effects['sh_port51_drop'],'remove_starbase_flag = sh_port51_'+module)
    for path in ('sh_posture42_accept','sh_war71_check_port'):
        pieces(effects[path],'is_owned_by = prev is_controlled_by = prev')
    pieces(port,'sh_outcome50 = { KIND = guard_port_module }','sh_port51_drop = yes')
    pieces(effects['sh_posture42_clear'],'remove_country_flag = sh_relief50_bound',
           'remove_country_flag = sh_contact50_seen','remove_country_flag = sh_launch50_seen')
    for field in 'abcd':
        pieces(effects['sh_posture42_accept'],'which = sh_observe50_'+field+' value = sh_ticket39_'+field)
        pieces(effects['sh_posture42_clear'],'clear_variable = sh_observe50_'+field)
    pieces(war,'has_country_flag = sh_posture42_guard has_country_flag = sh_observe50 has_country_flag = sh_contact50_seen')
    pieces(compare,'has_country_flag = sh_posture42_press has_country_flag = sh_observe50 has_country_flag = sh_contact50_seen',
           'sh_war71_arrival = yes')
    pieces(triggers['sh_war71_arrival'],
           'sh_aid58_bound = yes has_country_flag = sh_aid28_pledged has_country_flag = sh_sortie28_live',
           'has_fleet_flag = sh_sortie28_sent@owner has_fleet_flag = sh_sortie28_arrived@owner is_controlled_by = owner',
           'solar_system = { has_star_flag = sh_sortie28_dest@prev }')
    evidence = ticket_suffix.replace('ticket39','observe50')
    log_text = read(local/'scripted_effects'/'sihai_war71.txt')
    for stance in ('press','relief'):
        expect(log_text.count('SIHAI58 FOLLOW '+stance+' '+evidence+' '+ticket_suffix)==1,
               'Only verified follow-through may bias the next review')
    expect(bodies[566].count('flag = sh_home53_recent days = 100') == 2 and
           'sh_observe50' not in bodies[566].split('immediate =')[0], 'Home alarm must cover both sides without a ticket')
    pieces(triggers['sh_posture42_front'],'sh_war_load = no','has_country_flag = sh_home53_recent',
           'has_country_flag = sh_ground_alert','has_country_flag = sh_home_breached')
    pieces(triggers['sh_posture42_can_relief'],'sh_posture42_front = yes')
    pieces(compare,'sh_loss53 = yes')
    pieces(triggers['sh_posture42_can_prepare'],'sh_posture42_can_hold = yes','sh_war76_prepared = yes')
    pieces(triggers['sh_war76_prepared'],'sh_loss53 = no','sh_posture42_reserve = yes')
    pieces(triggers['sh_posture42_hold'],'has_country_flag = sh_posture42_prepare sh_war76_prepared = no','sh_posture42_can_hold = yes')
    pieces(triggers['sh_posture42_can_repair'],'sh_loss53 = yes')
    pieces(triggers['sh_loss53'],'sh_front41_loss_live = yes','sh_refit28_due','sh_refit28_build')
    pieces(triggers['sh_war39_keep_support'],'sh_front41_loss_live = yes')
    pieces(triggers['sh_front41_loss_live'], 'has_country_flag = sh_front41_loss has_country_flag = sh_front41_watch',
           'has_war_flag = sh_front41_war@prev', 'who = prev side = defenders', 'who = prev side = attackers')
    pieces(war,'sh_posture42_front = no','sh_posture42_accept = { AXIS = guard }')
    # A declined call cannot turn into a new appeal later in the quarter.
    pieces(war,'has_country_flag = sh_aid28_delivery has_country_flag = sh_call44_wait sh_front64_free = yes',
           'flag = sh_call44_sampled days = 20')
    pieces(triggers['sh_posture42_can_relief'],
           'OR = { AND = { sh_front64_free = yes has_country_flag = sh_aid28_delivery has_country_flag = sh_call44_wait has_country_flag = sh_call44_sampled } AND = { sh_front64_aid = yes sh_loss53 = no } }')
    pieces(triggers['sh_front64_aid'],'has_country_flag = sh_aid28_pledged has_country_flag = sh_sortie28_live NOR = {')
    pieces(bodies[443], 'has_country_flag = sh_aid28_ticket@from has_country_flag = sh_call44_sampled',
            'sh_posture42_relief = yes', 'remove_country_flag = sh_aid28_delivery')
    expect('remove_country_flag = sh_aid28_delivery' not in bodies[443].split('sh_posture42_relief = yes')[0],
           'Do not consume the delivery before scoring the relief reply')
    expect('sh_call42_recent' not in state_text and 'sh_call44_source' not in state_text,
           'The delivery ticket owns the lifetime of the request')
    pieces(compare,'sh_front46_clear = yes sh_front46_advantage = yes')
    pieces(triggers['sh_front46_clear'], 'any_war_participant', 'is_at_war_with = prev',
           'sh_trend_fresh = { PEER = prev INTEL = relative_fleet }', 'sh_war_load = no')
    pieces(triggers['sh_front46_clear'], 'count_war_participant = { count > 1')
    pieces(compare,'sh_bold52 = yes','sh_war71_attacker = yes','sh_war71_defender = yes',
           'is_war_leader = yes','is_war_leader = no','is_subject = yes','is_gestalt = yes')
    pieces(triggers['sh_war71_review'],'sh_succession','sh_new_mandate','is_democratic_authority','is_oligarchic_authority')
    pieces(triggers['sh_war71_industry'],'is_megacorp = yes','civic_crafters','civic_merchant_guilds',
           'civic_technocracy','civic_machine_introspective')
    pieces(triggers['sh_war71_total'],'civic_fanatic_purifiers','civic_hive_devouring_swarm','civic_machine_terminator')
    pieces(compare,'is_imperial_authority','is_dictatorial_authority','is_machine_empire','is_hive_empire',
           'civic_death_cult','civic_inwards_perfection','civic_barbaric_despoilers','civic_warrior_culture',
           'civic_diplomatic_corps','civic_machine_assimilator','civic_machine_servitor','civic_hive_empath')
    for ethic in ('militarist','pacifist','materialist','spiritualist','egalitarian','authoritarian','xenophile','xenophobe'):
        pieces(compare,'is_'+ethic+' = yes','is_fanatic_'+ethic+' = yes')
    for side,role in [('attacker','attackers'),('defender','defenders')]:
        pieces(triggers['sh_war71_'+side],'is_war_participant = { who = prev side = '+role+' }')
    for guard in ('sh_posture42_can_press' ,'sh_posture42_press'):
        pieces(triggers[guard], 'sh_loss53 = no', 'sh_front46_clear = yes', 'sh_posture42_front = yes',
               'OR = { sh_bold52 = yes sh_front46_advantage = yes }')
    pieces(triggers['sh_lab46_occupied'], 'has_any_research_zone = yes',
           'num_assigned_jobs = { job = engineer value > 0 }', 'has_forbidden_jobs = engineer')
    pieces(effects['sh_ticket42_draw'], 'which = sh_ticket39_a min = $MIN$ max = $MAX$ rounded = yes')
    pieces(regular,'has_country_flag = sh_temper31_local','has_country_flag = sh_temper31_careful',
           'has_country_flag = sh_temper31_enterprising','has_country_flag = sh_temper31_measured',
           'has_country_flag = sh_temper31_outward')
    pieces(identity,'has_country_flag = sh_path34_$AXIS$ sh_direction34_$AXIS$_support = yes sh_direction34_review = no')
    for part,value in [('ethic','3'),('civic','3'),('authority','2')]:
        pieces(identity,'sh_direction34_$AXIS$_'+part+' = yes } change_variable = { which = sh_c71_$AXIS$ value = '+value+' }')
    pieces(triggers['sh_direction34_review'],'sh_new_mandate','sh_bloc_changed','is_democratic_authority')
    for key in ['edge','home','exchange','lab']:
        direction='sh_direction34_'+key
        pieces(regular,'sh_c71_identity = { AXIS = '+key,'NOT = { has_country_flag = sh_skip32_'+key+' }',
               'sh_admission39_'+key+' = yes')
        for part in ('ethic','civic','authority'):
            source=direction+'_'+part
            pieces(triggers[direction+'_support'],source+' = yes')
            inputs=triggers[source]
            if part=='civic':
                # Only known, locally observed conditions may qualify the
                # institutional vote. Never use a correspondent's record.
                allowed_flags={
                    'home':{'sh_new_mandate','sh_succession','sh_recent_defeat','sh_outlook_mixed',
                            'sh_pact_shock','sh_bloc_changed','sh_office_lost','sh_uneasy'},
                    'lab':{'sh_knowledge'},
                    'edge':{'sh_border_risk','sh_service28_replace'},
                    'exchange':{'sh_pact_shock'},
                }[key]
                markers=set(re.findall(r'\bhas_country_flag = (\w+)',inputs))
                expect(markers==allowed_flags,'Review domestic evidence in '+source)
                inputs=re.sub(r'\bhas_country_flag = sh_\w+','',inputs)
                if key=='exchange':
                    pieces(triggers['sh_contract'],'NOT = { has_country_flag = sh_contract_rest } is_overlord = yes ai_wants_to_negotiate_agreement = yes')
            expect(not re.search(r'\b(from|root|prev|any_relation|has_country_flag|random_\w+)\b|@',inputs), 'Peer or random input in '+source)
        pieces(own,'set_timed_country_flag = { flag = sh_path34_'+key+' days = 1440 }')
        pieces(effects['sh_aim31_clear'],'remove_country_flag = sh_path34_'+key)
        pieces(effects['sh_propose'],direction+'_support = yes')
        pieces(effects['sh_propose'],'has_country_flag = sh_aim31_'+key)
        pieces(effects['sh_aim31_clear'],'remove_country_flag = sh_aim31_'+key)
    pieces(bodies[125],'sh_aim31_choose = yes','sh_review41_track = yes')
    expect('remove_country_flag = sh_advice39_' not in effects['sh_aim31_choose'],
           'Same-day project selection lost the accepted direction')
    pieces(bodies[125], 'sh_review47_pending days = 95', 'id = sihaiwater.554 days = 90')
    # Physical input recovery may unlock one *first* vote, never another
    # annual draw. A timer for a busy slot must not be recycled for it.
    pieces(bodies[125], 'sh_input74_mandate = yes', 'sh_input74_ruler@ruler days = 280')
    pieces(triggers['sh194_naval_first'], 'has_country_flag = sh166_deadline '
           'OR = { sh166_save_live = yes sh166_push_live = yes } sh166_bid_open = yes '
           'OR = { has_country_flag = sh166_push sh218_buffer_open = yes }')
    pieces(triggers['sh190_safety'], 'NOR = { has_country_flag = sh_reset has_country_flag = sh_debate')
    pieces(bodies[125], 'AND = { sh194_naval_first = yes sh_bill_ready = yes sh_course48_feasible = yes }')
    expect(bodies[125].index('sh_stage48_prepare sh_course48_short = yes')
           < bodies[125].index('sh194_naval_first = yes')
           < bodies[125].index('flag = sh_input74_wait days = 280')
           < bodies[125].index('limit = { sh_bill_ready = yes } sh_review41_track = yes')
           and bodies[125].count('flag = sh_input74_wait days = 280') == 1,
           'Input and naval waits must share one slot before the first vote')
    pieces(triggers['sh_input74_mandate'], 'has_country_flag = sh_trace44_live',
           'has_country_flag = sh_course48_term','sh_direction41_single = yes',
           'sh_adopt65_changed = no','flag = sh_consult39_rest value > 70',
           'has_country_flag = sh_review47_pending','has_country_flag = sh_n71_callback')
    for key in ('home','lab','edge','exchange'):
        pieces(triggers['sh_input74_mandate'], 'has_country_flag = sh_aim31_'+key+' has_country_flag = sh_advice39_'+key)
    for source in (effects['sh_trace44_clear'],effects['sh_end_plan'],bodies[122],bodies[141]):
        pieces(source, 'remove_country_flag = sh_input74_wait')
    review=effects['sh_d35_arbitrate']
    pieces(review,'OR = { has_country_flag = sh_stage48_prepare AND = { has_country_flag = sh_stage48_execute has_country_flag = sh_input74_wait } } '
           'sh_course48_short = no sh_course48_feasible = yes sh_urgent_front = no } sh_input148_resume = { FINAL = no }')
    pieces(bodies[6],'} else_if = { limit = { has_country_flag = sh_input74_wait sh_input148_due = yes } sh_input148_resume = { FINAL = yes } }')
    pieces(triggers['sh_input148_last_month'],'has_country_flag = sh_d35_review_wait',
           'flag = sh_consult39_rest value > 70','flag = sh_course48_term value > 65',
           'flag = sh_input74_wait value < 31','flag = sh_consult39_rest value < 101','flag = sh_course48_term value < 96')
    pieces(triggers['sh_input148_due'],'sh_input148_last_month = yes OR = { has_country_flag = sh_stage48_prepare has_country_flag = sh_stage48_execute }',
           'sh_input74_mandate = yes has_country_flag = sh_input74_ruler@ruler sh_bill_ready = yes',
           'sh_task290_live = no sh_mode30_defence = no sh_mode30_alarm = no',
           'NAND = { is_difficulty > 3 sh_risk46 = { MONTHS = 24 } } sh_course48_short = no sh_course48_feasible = yes')
    recovery=effects['sh_input148_resume']
    pieces(recovery,'if = { limit = { has_country_flag = sh_stage48_prepare } sh_stage48_clear = yes',
           'flag = sh_stage48_execute days = 375 } log = } if = { limit = { has_country_flag = sh_input74_wait sh_bill_ready = yes sh194_naval_first = no } remove_country_flag = sh_input74_wait',
           'has_country_flag = sh_input74_ruler@ruler', 'sh_input74_mandate = yes',
           'timed_flag_days_left = { flag = sh_course48_term value > 65 }','always = $FINAL$',
           'flag = sh_review47_pending days = 1','country_event = { id = sihaiwater.554 }')
    expect(recovery.index('flag = sh_stage48_execute days = 375') <
           recovery.index('remove_country_flag = sh_input74_wait') < recovery.index('id = sihaiwater.554')
           and recovery.count('id = sihaiwater.554') == 1 and review.count('sh_input148_resume =') == 1
           and bodies[6].count('sh_input148_resume =') == 1 and recovery.count('flag = sh_stage48_execute days') == 1
           and not any(t in recovery for t in ('sh_enact = yes','sh_d35_review_spent','sh_propose = yes','sh_d35_arbitrate',
                                               'flag = sh_input74_wait days','flag = sh_consult39_rest days')),
           'Recovered supplies must consume the waiting vote before consideration')
    pieces(bodies[124],'flag = sh_vote148_elected@ruler days = 390')
    pieces(bodies[125],'has_country_flag = sh_new_mandate has_country_flag = sh_trace44_live',
           'OR = { has_country_flag = sh_input74_wait has_country_flag = sh_review47_pending }',
           'flag = sh_vote148_review days = 280','flag = sh_vote148_bloc days = 280')
    pieces(triggers['sh_vote148_current'],'has_country_flag = sh_vote148_review has_country_flag = sh_trace44_live exists = ruler has_country_flag = sh_vote148_elected@ruler')
    pieces(triggers['sh_vote148_changed'],'has_country_flag = sh_vote148_bloc sh_vote148_current = yes')
    pieces(effects['sh_review_bill'],'OR = { has_country_flag = sh_new_mandate sh_vote148_current = yes }',
           'factor = 1.8 sh_vote148_changed = yes')
    pieces(triggers['sh_mandate28_scrutiny'],'sh_vote148_changed = yes')
    for source in (effects['sh_trace44_clear'],effects['sh_end_plan'],bodies[122],bodies[141],bodies[554]):
        pieces(source,'remove_country_flag = sh_vote148_review','remove_country_flag = sh_vote148_bloc')
    for n in (122,141):
        pieces(bodies[n],'remove_country_flag = sh_review47_pending')
    pieces(bodies[554], 'sh_adopt65_changed = no','sh_risk46 = { MONTHS = 12 }')
    # No cross-colony comparison of different professions, partial openings
    # or idle workers needed for another urgent vacancy.
    alternate=triggers['sh_staff74_alternative']
    pieces(alternate,'sh_staff68_gap_$JOB$ = yes','sh_staff68_marginal = { JOB = $JOB$ }',
           'sh_staff74_spare = { JOB = $JOB$ }')
    expect(alternate.count('sh_staff74_site_$JOB$ = yes')==2, 'Both sites must qualify')
    pieces(triggers['sh_staff74_spare'],'NOT = { has_planet_flag = sh_staff68_weak_$JOB$@root }',
           'include_deprioritized_jobs = no value >= 50','sh_staff46_idle_group = { JOB = $JOB$ }',
           'sh_staff70_contested_$JOB$ = no')
    for job in ('miner','farmer','technician'):
        pieces(triggers['sh_staff74_site_'+job],'sh_staff28_site = { JOB = '+job+' MIN = 50 }')
    for job in ('artisan','foundry'):
        pieces(triggers['sh_staff74_site_'+job],'sh_staff31_'+job+' = yes')
    for key in ('sh_staff28_try','sh_staff31_industry'):
        pick=effects[key]
        clean='remove_country_flag = sh_staff74_redirect'
        expect(pick.index(clean) < pick.index('sh_staff74_alternative') < pick.index('random_owned_colony')
               < pick.index('sh_staff74_spare') < pick.index('sh_staff28_evaluate') < pick.rindex(clean)
               and pick.count('sh_staff28_evaluate')==1, 'Review one eligible planet only: '+key)
    pieces(effects['sh_ore28_start'],'trigger = planet_resource_compare parameters = { resource = minerals type = balance } variable = sh_site74_base')
    pieces(effects['sh_site74_compare'],'sh_ore28_evidence = yes','sh_ore28_built@from',
           'job = miner value > sh_ore28_miners','sh_deficit = yes','flag = sh_site74_weak@from days = 1080')
    expect(effects['sh_dev_compare'].index('sh_site74_compare = yes') <
           effects['sh_dev_compare'].index('remove_country_flag = sh_gain_'), 'Read colony outcome before learning')
    pieces(effects['sh_ore28_develop'],'has_carrier_flag = sh_site74_weak@root')
    # Only the project planet is measured. An unavailable reading is not
    # a negative outcome. In particular pre-upgrade projects lack a baseline.
    pieces(effects['sh_yield76_material'],'resource = $ACCOUNT$ type = balance')
    for field in ('engineering','physics','society'):
        pieces(effects['sh_yield76_science'],'resource = '+field+'_research type = produces')
    pieces(effects['sh_dev_clear_site'],'clear_variable = sh_yield76_before','clear_variable = sh_yield76_after')
    for key in ('sh_redirect_world','sh_specialise_world'):
        body=effects[key]
        expect(body.index('sh_dev_baseline =') < body.index('OUT = sh_yield76_before') <
               body.index('set_colony_type = $TYPE$'), 'Local pre-designation reading: '+key)
    compare76=effects['sh_dev_compare']
    expect(compare76.index('sh_yield76_science = { OUT = sh_yield76_after }') <
           compare76.index('NOT = { is_variable_set = sh_yield76_after }') < compare76.index('which = sh_yield76_after value >= sh_yield76_before') <
           compare76.index('remove_country_flag = sh_gain_'), 'Missing or conflicting returns must retain prior lessons')
    pieces(compare76,'which = sh_yield76_after value <= sh_yield76_before','which = sh_yield76_after value >= sh_yield76_before')
    midpoint=effects['sh_dev_midpoint']
    expect(midpoint.index('flag = sh_dev_mid@from') < midpoint.index('sh_yield76_unstaffed = yes') <
           midpoint.index('flag = sh_dev_grant'), 'Preserve observation and check staffing before grant')
    for role in 'technician farmer miner technician_drone agri_drone mining_drone artisan foundry engineer physicist biologist'.split():
        pieces(triggers['sh_yield76_unstaffed'],'job = '+role+' include_deprioritized_jobs = no value >= 50')
    pieces(effects['sh_staff31_apply'],'NOR = { has_country_flag = sh_local_lock has_country_flag = sh_dev_live }',
           'flag = sh_staff76_lock_$JOB$@root days = 105')
    pieces(effects['sh_jobs72_book'],'has_planet_flag = sh_staff76_lock_$JOB$@from',
           'has_country_flag = sh_task290_jobs','NOT = { has_country_flag = sh_dev_live }',
           'timed_flag_days_left = { flag = sh_local_lock value = 640 }',
           'remove_country_flag = sh_local_lock')
    for remaining, short in ((640,10),(641,11)):
        pieces(effects['sh_jobs72_book'],'AND = { timed_flag_days_left = { flag = sh_local_lock value = '+str(remaining)+
               ' } timed_flag_days_left = { flag = sh_task290_jobs value = '+str(short)+' } }')
    pieces(effects['sh_jobs72_revisit'],'which = sh_jobs72_workers value >= sh_jobs66_base_$GOOD$',
           'which = sh_jobs72_now value <= sh_jobs72_workers')
    pieces(triggers['sh_staff76_unfilled'],'is_variable_set = sh_jobs72_workers','job = $JOB$ value <= sh_jobs72_workers')
    pieces(triggers['sh_staff76_unfilled'],'has_planet_flag = sh_jobs72_fresh@prev',
           'has_planet_flag = sh_jobs72_$JOB$@prev','has_planet_flag = sh_j31_retry_$JOB$@prev',
           'job = $JOB$ value <= sh_jobs66_base_$GOOD$','include_deprioritized_jobs = no value >= 50')
    for key in ('sh_staff28_try','sh_staff31_industry'):
        pieces(effects[key],'sh_staff76_failed_$JOB$ = yes','sh_staff74_spare = { JOB = $JOB$ }')
    pieces(effects['sh_balance31_review'],'sh_war76_review = yes')
    pieces(effects['sh_war76_review'],'sh_posture42_press = no','sh_posture42_clear = yes',
           'sh_aid61_live = no','sh_posture42_relief = no')
    pieces(triggers['sh_posture42_reserve'],'resource_income_compare = { resource = energy value >= 0 }',
           'resource_income_compare = { resource = alloys value >= 0 }','resource_income_compare = { resource = food value >= 0 }',
           'sh_due46 = { GOOD = alloys MONTHS = 12 }')
    for key in ('sh_war76_prepared','sh_posture42_can_repair'):
        pieces(triggers[key],'sh_war71_preserve = no','sh_guard61_yard = yes')
    pieces(regular,'has_monthly_income = { resource = unity value > 0 }',
           'OR = { has_unlocked_all_traditions = no has_agenda_selected = no }',
           'has_country_flag = sh_c71_vacant_consumer_goods has_resource = { type = consumer_goods amount < 300 }')
    pieces(effects['sh_c71_sites'],'sh_asset_plan = yes','remove_country_flag = sh_c76_build',
           'has_country_flag = sh_c76_build sh_site63_colony_open = yes',
           'has_country_flag = sh_c76_build sh_site63_post_open = yes',
           'has_country_flag = sh_c76_build sh_large_project = yes')
    pieces(bodies[7112],'sh_site70_build = no sh_asset_plan = no','sh_exchange67_guide_firm sh_new_capital = no',
           'sh_exchange67_guide_pact sh_coalition = no')
    expect(bodies[7112].index('sh_i72_current = no') < bodies[7112].index('sh_asset_plan = no') <
           bodies[7112].index('sh_trend_fresh ='), 'Check original project before weighing new intelligence')
    pieces(effects['sh_dev_transfer'],'remove_carrier_flag = sh_site74_weak@$WHO$')
    pieces(effects['sh_dev_clear_site'],'clear_variable = sh_site74_base','clear_variable = sh_site74_now')
    pieces(bodies[332], 'sh_site60_clear = yes')

    for forbidden in ('sh_epoch53_reset','sh_bridge39_forget','sh_aim31_choose','sh_posture42_clear','sh_bill44_clear'):
        expect(forbidden not in bodies[550], 'A load must not replace a saved plan: '+forbidden)
    pieces(effects['sh_bridge39_forget'], 'remove_country_flag = sh_call44_sampled','every_owned_starbase','sh_port51_drop = yes')
    pieces(effects['sh_trace44_clear'], 'remove_country_flag = sh_review47_pending')
    pieces(bodies[554], 'has_global_flag = sh_runtime40_ready', 'has_country_flag = sh_review47_pending',
           'has_country_flag = sh_trace44_live', 'sh_bill_ready = yes sh194_naval_first = no', 'sh_task290_live = no',
           'sh_course48_feasible = yes', 'sh_propose = yes', 'sh_review_bill = yes')
    expect('id = sihaiwater.125' not in bodies[554] and 'sh_enact = yes' not in bodies[554],
           'Delayed consideration must not repeat the annual planner or skip signoff')
    pieces(effects['sh_review41_track'],'sh_course48_feasible = yes','sh_propose = yes')
    pieces(triggers['sh_cooperate'],'sh_aim31_national = yes','has_commercial_pact = root has_defensive_pact = root')
    pieces(triggers['sh_joint_permitted'],'sh_aim31_national = yes')
    pieces(triggers['sh_aim31_national'],'has_ai_expansion_plan = no','ai_colonize_plans < 1','is_fanatic_xenophobe = no')
    for key,peer in [('sh_access_candidate','prev'),('sh_player28_invite','from')]:
        pieces(triggers[key],'sh_aim31_risk = { PEER = '+peer+' }')
        pieces(triggers[key],'sh_pass37_consent = { PEER = '+peer+' }')
    for k in ['security','trade','science','interest','consent','prefer_lab']:
        rule=triggers['sh_pass37_'+k]
        if k=='prefer_lab':
            bound='has_country_flag = sh_bilateral85_peer@$PEER$'
            pieces(rule,'has_research_agreement = $PEER$',
                   'has_country_flag = sh_bill_pact has_country_flag = sh_bilateral85_bound '+bound)
            expect(rule.count(bound)==1,'Only the local mandate may select this peer')
            rule=rule.replace(bound,'')
        expect(not re.search(r'\b(from|prev|root|any_relation)\b|@|\$PEER\$ =',rule),'Check peer access in '+k)
    pieces(triggers['sh_route56_credit'],'has_country_flag = sh_access_both@$PEER$',
           'has_country_flag = sh_route39_kept@$PEER$', 'has_country_flag = sh_route56_endorsed@$PEER$',
           'sh_bond28_wary = { PEER = $PEER$ }','sh_hurt28_unresolved = { PEER = $PEER$ }',
           'sh_pass37_security = no','has_defensive_pact = $PEER$')
    pieces(triggers['sh_credit35'],'sh_route56_credit = { PEER = $PEER$ }')
    pieces(triggers['sh_route56_support'],'sh_route56_credit = { PEER = $PEER$ }',
           'has_defensive_pact = $PEER$','is_in_federation_with = $PEER$','has_country_flag = sh_access_used@$PEER$')
    pieces(triggers['sh_aid35_credit'],'has_country_flag = sh_aid28_proven@$PEER$','sh_route56_support = { PEER = $PEER$ }')
    pieces(effects['sh_late_return'],'remove_country_flag = sh_route39_kept@from','remove_country_flag = sh_route56_endorsed@from')
    pieces(effects['sh_route39_mutual'],'sh_route39_endorse = yes','flag = sh_route56_endorsed@from days = 1440')
    expect(state_text.count('flag = sh_route56_endorsed@from days =') == 1,'Review duplicate transit credit writers')
    pieces(triggers['sh_route39_endorse'],'sh_pass37_security = no','has_defensive_pact = from','sh_bond28_wary = { PEER = from }')
    pieces(bodies[147],'factor = 1.4 sh_route56_credit = { PEER = from }')
    expect('sh_access_both@prev' not in effects['sh_request_access'],'Do not pay twice for the same opening')
    pieces(triggers['sh_pass37_consent'],'has_defensive_pact = $PEER$', 'has_non_aggression_pact = $PEER$')
    pieces(effects['sh_route28_send'],'sh_pass37_prefer_lab = { PEER = prev }')
    pieces(bodies[7420],'factor = 1.15 OR = { sh_assured = { PEER = from } sh_rep28_reliable = { PEER = from } }','sh_pass37_interest = { PEER = from }')
    for n in [144,147]:
        pieces(bodies[n],'factor = 0 NOT = { sh_pass37_consent = { PEER = from } }',
               'factor = 0 NOR = { sh_pass37_consent = { PEER = from } sh_route38_exception = yes }',
               'factor = 0.35 sh_route38_stake = yes')
    pieces(bodies[144],'factor = 0 sh_tempted_by_access = no')
    pieces(bodies[147],'factor = 0 sh_uses_one_way_route = no','factor = 0 NOT = { has_country_flag = sh_private_option }')
    pieces(triggers['sh_route38_exception'],'has_valid_civic = civic_shadow_council','sh_route38_stake = no','sh_route38_corridor = yes')
    pieces(triggers['sh_route38_corridor'],'any_neighbor_system = { is_in_sensor_range_of_country = root is_owned_by = from',
           'any_neighbor_system = { is_in_sensor_range_of_country = root has_owner = no','sh_chart28_mine = yes')
    pieces(triggers['sh_uses_one_way_route'],'NOT = { has_country_flag = sh_route38_lost@from }')
    pieces(bodies[193],'has_country_flag = sh_route_trial@from','flag = sh_route38_lost@from days = 3600')
    pieces(bodies[147],'flag = sh_route_trial@from days = 455','flag = sh_route38_case@from days = 455',
           'id = sihaiwater.193 days = 395 scopes = { from = from }')
    pieces(bodies[193],'NOT = { has_country_flag = sh_route38_case@from } from = { has_closed_borders = root } } set_timed_country_flag = { flag = sh_route_backlash days = 1440 }',
           'has_country_flag = sh_route38_case@from is_neighbor_of = from has_closed_borders = from',
           'remove_country_flag = sh_route38_case@from')
    for flag in ['sh_route38_case','sh_route38_lost']:
        pieces(triggers['sh_contact_memory'],'has_country_flag = '+flag+'@$PEER$')
        pieces(effects['sh_break_contact'],'remove_country_flag = '+flag+'@$PEER$')
    for k,peer in [('sh_access_candidate','prev'),('sh_player28_invite','from')]:
        pieces(triggers[k],'sh_route38_first = { PEER = '+peer+' }')
    pieces(bodies[146],'sh_route38_first = { PEER = from }')
    expect('sh_private_option' not in bodies[146]+bodies[193]+triggers['sh_route38_first'],'Private intent leaked')
    pieces(triggers['sh_protocol_open'],'sh_pass37_security = no','sh_protocol_free = yes','sh_pass37_science = yes')
    for text in (effects['sh_gate_decide'],bodies[144]):
        expect('sh_helped@from' not in text and 'factor = 1.15 OR = { from =' in text, 'Stacked courtesy bonus')
    expect('sh_two_prompt@from' not in triggers['sh_uses_one_way_route'], 'Correspondence vetoes self-interest')
    for name in set(re.findall(r'has_ai_personality = (\w+)',own)):
        expect(name in set(HEADER.findall(folder(base/'personalities'))),'Unknown personality '+name)
    # Empire-specific choices, the raid callback and its restricted memory.
    for k in ('sh_approach','sh_request_access','sh_supplier_choice'):
        expect('sh_helped@prev' not in effects[k], 'Commercial signature counted again by '+k)
    pieces(effects['sh_request_access'],'has_country_flag = sh_aim31_lab has_research_agreement = prev',
           'has_valid_civic = civic_merchant_guilds has_commercial_pact = prev')
    pieces(effects['sh_research_choice'],'civic_hive_devouring_swarm has_country_flag = sh_bill_lab',
           'civic_technocracy has_country_flag = sh_aim31_lab')
    pieces(triggers['sh_changeable_world'],'sh_guild32_city = no','sh_rite32_site = no')
    pieces(triggers['sh_ore28_empty'],'sh_guild32_city = no','sh_rite32_site = no')
    pieces(triggers['sh_rite32_site'],'job = bureaucrat value > 0','job = mortal_initiate value > 0')
    pieces(triggers['sh_guild32_city'],'job = politician value > 0','civic_merchant_guilds')
    pieces(triggers['sh_craft32_shop'],'civic_crafters','civic_corporate_crafters','job = artisan value >= 100')
    pieces(triggers['sh_steel31_need'],'civic_fanatic_purifiers','used_naval_capacity_percent < 0.65')
    pieces(triggers['sh_assim32_housing'],'free_housing < 0','is_being_assimilated = yes')
    pieces(triggers['sh_ward32_placement'],'bio_trophy_unemployment','is_hospitality_servitor_empire = no')
    pieces(bodies[480],'exists = from.owner','exists = root.planet.owner','is_same_value = from.owner',
           'has_valid_civic = civic_barbaric_despoilers','root.planet = { free_housing < 0 }',
           'sh_active = yes','has_communications = prev','sh_raid32_harm@prev days = 4320')
    expect(bodies[480].count('sh_active = yes')==2 and not re.search(
        r'\b(?:add_opinion_modifier|set_closed_borders|set_policy|country_event|add_resource|declare_war)\b',bodies[480]),
        'Raid callback must only record the incident on eligible sides')
    for k in ('sh_gate_option','sh_player28_invite'):
        pieces(triggers[k],'sh_raid32_harm@from')
    pieces(triggers['sh_access_candidate'],'sh_raid32_harm@prev')
    pieces(bodies[144],'sh_raid32_harm@from')
    expect('sh_raid32_harm' not in bodies[147], 'Do not retroactively cancel an outstanding promise')
    vanilla=compact(read(base.parent/'events'/'on_action_events_2.txt'))
    pieces(vanilla,'pop_group_event = { id = action.121','scope = root.planet.owner','scope = from')
    pieces(effects['sh_forget_stakes'],'sh_bond28_forget =','remove_country_flag = sh_envoy28_bond@$PEER$')
    pieces(effects['sh_reopen'],'limit = { has_country_flag = sh_retired } sh_bond28_retire = yes')
    pieces(effects['sh_bond28_retire'],'sh_bond28_forget =')
    print('Four bilateral agreements: clean readings, own stock opinions, annual review, credit, repair, envoy and access declarations checked')

    # Loss as attacker is distinct from a grievance, a truce or an ally's loss.
    goals = {'wg_conquest', 'wg_subjugation', 'wg_tribute', 'wg_megacorp_subjugate'}
    expect(goals <= set(HEADER.findall(folder(base/'war_goals'))), 'Missing stock war goals')
    philosophy = next(compact(b) for k,b,d in blocks(folder(base/'policies'))
                      if not d and k == 'war_philosophy')
    pieces(philosophy, 'allow = { is_at_war = no }', 'policy_flags = { unrestricted_wars }',
           'policy_flags = { liberation_wars }', 'type = cb_ideology')
    defines = read(base/'defines'/'00_defines.txt')
    for key in ('POLICY_YEARS','TRUCE_YEARS'):
        expect(re.search(r'(?m)^\s*'+key+r'\s*=\s*10\s*(?:#|$)',defines), 'Review '+key)
    stock_claim = next(compact(body) for key,body,depth in blocks(read(base/'game_rules'/'00_rules.txt'))
                       if not depth and key == 'can_add_claim')
    claim_threat = ' '.join('has_valid_civic = civic_'+name for name in (
        'hive_devouring_swarm', 'fanatic_purifiers', 'machine_terminator',
        'machine_assimilator', 'scorched_earth', 'hive_scorched_earth'))
    pieces(stock_claim, 'root = { has_policy_flag = unrestricted_wars }', 'owner = { is_gestalt = yes }',
           'NOT = { root = { has_valid_civic = civic_machine_assimilator } }',
           'owner = { OR = { '+claim_threat+' } } root = { NOR = { '+claim_threat+' } }')
    expect({'ethics','authority','civics'} <= set(compact(read(base/'intel_categories'/'00_intel_government.txt')).split()),
           'Review visible ethics, authority and civics')
    expect({('on_war_lost','sihaiwater.175'),('on_war_exited','sihaiwater.128'),
            ('on_policy_changed','sihaiwater.437'),('on_new_country_selected','sihaiwater.389')}
           <= set(links), 'Review war and handover callbacks')
    pieces(bodies[175], 'RESULT = lost ATTACKER = fromfrom.attacker DEFENDER = fromfrom.defender',
           'if = { limit = { sh_writ28_campaign = yes } log = sh_writ28_loss = yes }')
    expect([n for n,s in bodies.items() if 'sh_writ28_loss = yes' in s] == [175],
           'Campaign cost must be recorded only on loss')
    campaign = triggers['sh_writ28_campaign']
    pieces(campaign,'sh_028_active = yes','is_difficulty > 2','is_same_value = fromfrom.attacker',
           'from = { is_same_value = fromfrom.defender','has_country_flag = sh_war28_receipt@from',
           'fromfrom = { is_total_war = no attacker_war_exhaustion > 0.65')
    expect(set(re.findall(r'using_war_goal = \{ owner = root type = (\w+) \}',campaign)) == goals
           and campaign.count('using_war_goal =') == len(goals), 'Review role-specific war goals')
    pieces(effects['sh_writ28_loss'],'flag = sh_writ28_costly@from years = 15',
           'flag = sh_writ28_lock days = 280','flag = sh_writ28_sponsor@ruler days = 255',
           'id = sihaiwater.434 days = 140 scopes = { from = from }')
    # PREV is the neighbour when evaluating a bid; FROM owns the claimed
    # system on receipt. Each must pass the same peacetime policy.
    for key in ('sh_claim70_rival', 'sh_counterclaim'):
        pieces(triggers[key], 'sh_mandate28_peer_affordable = { PEER = prev }')
    pieces(triggers['sh_account28_rival'], 'sh_mandate28_peer_affordable = { PEER = from }')
    pieces(triggers['sh_claim146_policy'],
           'has_communications = $PEER$ NOT = { has_valid_civic = civic_machine_assimilator } '
           'NAND = { has_global_flag = undercoat_active has_government = gov_parasitic_overmind }',
           'OR = { has_policy_flag = unrestricted_wars AND = { has_intel = { who = $PEER$ intel = ethics } '
           'NOT = { has_stale_intel = { who = $PEER$ intel = ethics } } '
           '$PEER$ = { has_ethic = ethic_gestalt_consciousness } } '
           'AND = { has_global_flag = undercoat_active has_policy_flag = liberation_wars '
           'has_authority = auth_democratic has_valid_ai_personality = yes has_ai_personality = democratic_crusaders '
           'has_intel = { who = $PEER$ intel = authority } NOT = { has_stale_intel = { who = $PEER$ intel = authority } } '
           '$PEER$ = { NOT = { has_authority = auth_democratic } } } } '
           'if = { limit = { has_intel = { who = $PEER$ intel = civics } '
           'NOT = { has_stale_intel = { who = $PEER$ intel = civics } } } $PEER$ = { NOR = { '
           +claim_threat+' } } }')
    for exemption, good, stock, income in (('sh166_food = yes sh166_needs_minerals = yes', 'alloys', 600, 6),
                                           ('sh166_food = no', 'food', 800, 8),
                                           ('sh166_needs_minerals = no', 'minerals', 800, 8)):
        pieces(triggers['sh_mandate28_peer_affordable'],
               f'OR = {{ {exemption} AND = {{ has_resource = {{ type = {good} amount > {stock} }} '
               f'has_monthly_income = {{ resource = {good} value > {income} }} }} }}')
    pieces(triggers['sh_mandate28_peer_affordable'],'NOT = { has_truce = $PEER$ }',
           'sh_claim146_policy = { PEER = $PEER$ }',
           'NOT = { has_country_flag = sh_writ28_costly@$PEER$ }',
           'has_intel = { who = $PEER$ intel = intel_economy_relative_power }')
    pieces(triggers['sh_writ28_actor'],'sh_028_active = yes','sh_speaker = yes',
           'is_gestalt = no','has_federation = no','is_crisis_faction = no')
    pieces(triggers['sh_writ28_room'],'sh_writ28_actor = yes','is_at_war = no',
           'sh_policy_room = yes','can_change_policy = war_philosophy')
    pieces(triggers['sh_writ28_motion'],'sh_writ28_room = yes','sh_writ28_peer@from',
           'sh_writ28_sponsor@ruler','has_truce = from','has_policy_flag = unrestricted_wars',
           'can_set_policy = { policy = war_philosophy option = liberation_wars }',
           'sh_writ28_burden = yes')
    pieces(bodies[434],'sh_writ28_motion = yes','sh_writ28_hearing = yes',
           'id = sihaiwater.435 days = 95 scopes = { from = from }')
    pieces(bodies[435],'sh_writ28_motion = yes','sh_writ28_support = yes',
           'sh_writ28_bloc@ruler.pop_faction','sh_writ28_decide = yes')
    for fx,after,before in [('decide','liberation_wars','unrestricted_wars'),
                            ('reconsider','unrestricted_wars','liberation_wars')]:
        change = effects['sh_writ28_'+fx]
        pieces(change, 'set_policy = { policy = war_philosophy option = '+after+' cooldown = yes }',
               'has_policy_flag = '+after, 'NOT = { has_policy_flag = '+before+' }',
               'NOT = { can_change_policy = war_philosophy }','flag = sh_pace days = 90')
    pieces(effects['sh_writ28_decide'],'flag = sh_writ28_origin@from days = 3680',
           'flag = sh_writ28_long_lock days = 3700','id = sihaiwater.436 days = 3660 scopes = { from = from }')
    pieces(bodies[436],'sh_writ28_monitor','sh_writ28_return = yes','sh_writ28_reconsider = yes')
    pieces(triggers['sh_writ28_return'],'sh_writ28_room = yes','sh_writ28_origin@from',
           'can_set_policy = { policy = war_philosophy option = unrestricted_wars }',
           'sh_incoming_claim@from','has_rival = from','NOR = { has_truce = from',
           'intel = relative_fleet','intel = intel_economy_relative_power','sh_treasury = yes',
           'resolution_rulesofwar_last_resort_doctrine','resolution_rulesofwar_demobilization_initiative')
    pieces(bodies[437], 'last_changed_policy = war_philosophy',
           'NOT = { has_country_flag = sh_writ28_order }','sh_writ28_cancel = yes')
    for fx in ('sh_reopen','sh_break_contact','sh_displace'):
        pieces(effects[fx], 'sh_writ28_cancel = yes')
    delayed = ' '.join([bodies[n] for n in range(434,438)] +
                       [v for m in (effects,triggers) for k,v in m.items()
                        if k.startswith('sh_writ28_') and k != 'sh_writ28_campaign'])
    expect(not re.search(r'\b(fromfrom|declare_war|add_claim|set_truce|remove_truce)\b',delayed),
           'Policy must not read expired war or order claim, truce or war')
    for harm in ('cracked','swept','toxified','shielded'):
        opinion = 'opinion_'+harm+'_my_world'
        expect(opinion in stock_opinions, 'Review own victim opinion '+opinion)
        pieces(triggers['sh_hurt28_world'],'who = $PEER$ modifier = '+opinion)
    pieces(triggers['sh_hurt28_unrecorded_world'],'NOR = { has_country_flag = sh_hurt28_scar@$PEER$',
           'has_country_flag = sh_hurt28_prior_world@$PEER$', 'sh_hurt28_world = { PEER = $PEER$ }')
    pieces(effects['sh_hurt28_note_world'],'sh_hurt28_unrecorded_world =',
           'set_country_flag = sh_hurt28_scar@$PEER$', 'sh_hurt28_recent_world@$PEER$ years = 20')
    pieces(bodies[237],'sh_hurt28_note_world = { PEER = from }',
           'has_intel = { who = from intel = intel_economy_colonies_full }')
    pieces(effects['sh_hurt28_prestige'],'remove_country_flag = sh_hurt28_relief@from',
           'flag = sh_hurt28_humiliated@from years = 15')
    # War leaders must be confirmed on this war, never guessed from success.
    for event, result in ((175,'lost'), (176,'won')):
        pieces(bodies[event],'NOT = { has_country_flag = sh_war28_receipt@from }',
               'sh_war28_record = { PEER = from RESULT = '+result,
               'sh_war130_remember = { RESULT = '+result+' }')
        expect(bodies[event].count('sh_war130_remember =') == 1 and
               bodies[event].index('sh_war28_record =') < bodies[event].index('sh_war130_remember ='),
               'The principal must get one receipt before assigning roles')
    pieces(triggers['sh_war130_roles'],'exists = fromfrom fromfrom = { is_scope_type = war',
           'NOR = { any_attacker = { is_same_value = $DEFENDER$ } any_defender = { is_same_value = $ATTACKER$ } }',
           'is_from_proxy_war = no is_total_war = no sh_war130_regular = { LEADER = root } '
           'sh_war130_regular = { LEADER = from } any_attacker = { is_same_value = $ATTACKER$ } '
           'any_defender = { is_same_value = $DEFENDER$ }')
    attribution=effects['sh_war130_remember']
    pieces(attribution, 'has_country_flag = sh_war28_receipt@from has_country_flag = sh_war28_$RESULT$@from',
           'else = { sh_hurt28_note_world = { PEER = from }')
    for role in ('ATTACKER = from DEFENDER = root', 'ATTACKER = root DEFENDER = from'):
        pieces(attribution, 'sh_war130_roles = { '+role+' } } sh_hurt28_remember = { PEER = from '+role+' }')
    expect(attribution.count('sh_hurt28_remember =')==2 and 'sh_war130_' not in bodies[236]
           and 'sh_war130_' not in effects['sh_war28_record'], 'Keep negotiated peace separate')
    reaction=effects['sh_w132_apply']
    opinions=rules('opinion_modifiers')
    expect('opinion_declared_war' in stock_opinions, 'Review stock declaration grievance')
    pieces(effects['sh_w132_defence'],'has_opinion_modifier = { who = $PEER$ modifier = opinion_declared_war }',
           'sh_hurt28_proud = yes', 'has_country_flag = sh_hurt28_again@$PEER$')
    pieces(reaction, 'sh_028_active = yes has_communications = $PEER$ NOT = { is_same_value = $PEER$ }',
           'NOT = { sh_w132_pending = { PEER = $PEER$ } } } add_opinion_modifier = '
           '{ who = $PEER$ modifier = sihai_opinion_w132_$REACTION$ }',
           'has_opinion_modifier = { who = $PEER$ modifier = sihai_opinion_w132_$REACTION$ }')
    pieces(effects['sh_hurt28_ease'], 'has_country_flag = sh_hurt28_relief@$PEER$ '
           'sh_w132_pending = { PEER = $PEER$ } } sh_w132_clear = { PEER = $PEER$ }')
    for kind, amount in [('wary',8),('resolve',12),('again',15),('pride',12)]:
        key='sihai_opinion_w132_'+kind
        pieces(opinions[key],'opinion = { base = -'+str(amount)+' } decay = { base = 1 }')
        pieces(triggers['sh_w132_pending'],'has_opinion_modifier = { who = $PEER$ modifier = '+key+' }')
        pieces(effects['sh_w132_clear'],'remove_opinion_modifier = { who = $PEER$ modifier = '+key+' }')
        pieces(effects['sh_hurt28_prestige' if kind=='pride' else 'sh_w132_defence'],'REACTION = '+kind+' }')
    expect(effects['sh_w132_clear'].count('remove_opinion_modifier =') == 4 and
           not re.search(r'\b(?:set_truce|remove_truce|declare_war|add_claim|add_resource|country_event)\b',
                         ' '.join(v for k,v in effects.items() if k.startswith('sh_w132_'))),
           'Review the limits of the postwar response')
    pieces(triggers['sh_access_needs_opening'],'OR = { has_closed_borders = from from = { has_closed_borders = root } }')
    pieces(bodies[144].split('random_list =',1)[0], 'sh_access_recipient = yes',
           'NOT = { sh_hurt28_hard_line = { PEER = from } }')
    pieces(triggers['sh_access_recipient'],'sh_access_live = yes','has_closed_borders = from')
    pieces(triggers['sh_player28_invite'],'sh_access_needs_opening = yes','has_truce = from')
    pieces(bodies[303],'sh_access_needs_opening = yes','NOT = { has_truce = from }')
    expect('set_closed_borders' not in bodies[303],'Player retains control of access')
    print('War policy: 4 attacker goals, 140/95/3660 day reviews, two cooldowns, 4 victim opinions and access checks validated statically')
    for hook, start, finish, station in (
            ('on_building_mining_station',40,42,'mining'),
            ('on_building_research_station',41,43,'research'),
            ('on_building_mining_station',157,419,'mining')):
        before, after = bodies[start], bodies[finish]
        expect((hook,'sihaiwater.'+str(start)) in links
               and ids['sihaiwater.'+str(start)] == 'ship_event'
               and ids['sihaiwater.'+str(finish)] == 'planet_event'
               and 'is_controlled_by = owner' in before
               and 'from = { is_scope_type = planet }' in before
               and ('planet_event = { id = sihaiwater.%d days = 1 scopes = { from = root.owner } }'%finish) in before
               and 'sh_orbit_visible = yes' in after and 'has_'+station+'_station = yes' in after
               and 'orbital_station = { is_owned_by = from is_controlled_by = from }' in after,
               'Review builder, planet and observation of '+station+' station')
    expect('has_access_fleet = root' in triggers['sh_known_ore']
           and 'has_owner = no' in triggers['sh_known_ore']
           and 'num_minerals > 0' in bodies[157] and 'num_minerals > 0' in bodies[419]
           and 'remove_country_flag = sh_near_ore' not in bodies[157]
           and 'from = { remove_country_flag = sh_near_ore }' in bodies[419]
           and 'set_timed_country_flag' not in bodies[419]
           and 'has_country_flag = sh_near_ore' in triggers['sh_drawdown_station'],
           'Review one-day mineral-station receipt')
    print('Three station callbacks: ship to planet, owner and controller, visibility and one-day delay checked.')
    check_aid(base,local,docs,bodies,effects,triggers,links,ids)
    check_concealment(base,bodies,effects,triggers)
    check_actor_roles(bodies,effects,triggers)
    check_inquiry(bodies,effects,triggers)
    check_trade_review(base,links,bodies,effects,triggers)
    check_decision_evidence(base,docs,links,bodies,effects,triggers)
    check_vigilance(base,bodies,effects,triggers)
    crisis = {k:b for k,b,d in blocks(folder(base/'scripted_triggers')) if not d and k=='is_crisis_faction'}
    examples = set(re.findall(r'is_country_type\s*=\s*(\w+)',crisis['is_crisis_faction']))
    expect({'gray_goo','awakened_marauders','swarm'} <= examples,'Review named crisis examples')
    intel = read(docs/'triggers.log')
    expect('stale intel will not return true' in intel and 'available intel will not return true' in intel,
           'Review freshness semantics')
    expect(('on_new_country_selected','sihaiwater.413') in links
           and all(ids.get('sihaiwater.'+str(n)) == 'country_event' for n in range(407,414)),
           'Review player dispatch callbacks')
    expect('is_ai = no' in bodies[407] and 'has_communications = from' in bodies[407]
           and 'from = { is_crisis_faction = yes }' in bodies[407]
           and 'fromfrom = { is_ship_class = shipclass_military is_owned_by = root' in bodies[407]
           and 'sh_dispatch28_ally = { HUMAN = root }' in bodies[407], 'Review eligible fleet loss')
    expect('is_difficulty > 1' in triggers['sh_dispatch28_ally']
           and 'sh_player28_peer = yes' in triggers['sh_dispatch28_ally']
           and 'has_defensive_pact = $HUMAN$ is_in_federation_with = $HUMAN$' in triggers['sh_dispatch28_ally']
           and 'remove_country_flag = sh_dispatch28_owner' in bodies[413], 'Review alliance or ownership')
    options = [b for k,b,d in blocks(bodies[408]) if k=='option' and d==0]
    expect(len(options) == 3 and options[0].strip() == 'name = SIHAI_DISPATCH_SKIP default_hide_option = yes'
           and 'sh_dispatch28_send@from' in options[1] and 'sihaiwater.409' in options[1]
           and 'sh_dispatch28_quiet' in options[2] and 'sihaiwater.409' not in options[2],
           'Review player consent')
    expect('sh_dispatch28_envelope = yes' in bodies[409]
           and 'sh_dispatch28_send@root' in triggers['sh_dispatch28_envelope']
           and 'sh_dispatch28_ticket@from' in triggers['sh_dispatch28_envelope']
           and 'sh_dispatch28_forget = { PEER = $PEER$ }' in effects['sh_forget_stakes'],
           'Review dispatch addressing')
    text = ' '.join(bodies[i] for i in (*range(407,414),417,418))
    keys = [s for k,s in triggers.items() if k.startswith('sh_dispatch28_')]
    expect(not re.search(r'\b(?:has_resource|has_monthly_income|relative_power|has_intel|set_policy|add_resource|solar_system|every_country)\b',
                         text+' '+triggers['sh_dispatch28_ally']+' '+triggers['sh_dispatch28_offer']),
           'Review player data boundary')
    expect('sh_dispatch28_mail' in bodies[303] and 'sh_dispatch28_mail' in bodies[304]
           and 'sh_dispatch28_mail' in bodies[311] and 'sh_dispatch28_mail' in bodies[238],
           'Review shared letter interval')
    # Compare explicit scheduling and authority windows in source.
    for start,end,days,scope in ((407,408,2,'prev'),(409,410,18,'from'),(409,412,95,'from'),(410,411,30,'from')):
        expect('id = sihaiwater.%d days = %d scopes = { from = %s }'%(end,days,scope) in bodies[start],
               'Review dispatch scheduling '+str(end))
    expect('sh_dispatch28_decide = { LEFT = 72 }' in bodies[410]
           and 'sh_dispatch28_decide = { LEFT = 42 }' in bodies[411]
           and 'sh_dispatch28_fund days = $LEFT$' in effects['sh_dispatch28_decide']
           and 'sh_dispatch28_weigh = yes' in effects['sh_dispatch28_decide']
           and 'sh_dispatch28_aged' in effects['sh_dispatch28_weigh']
           and 'sh_dispatch28_cancel = yes' in bodies[412], 'Review report expiry')
    # .31 invokes sh_displace on a first loss. The later cleanup callback
    # cannot learn from a packet already canceled on the victim's side.
    loss = effects['sh_dispatch28_local_loss']
    expect(('on_fleet_destroyed_victim','sihaiwater.31') in links
           and 'fromfrom = { is_ship_class = shipclass_military is_owned_by = root' in bodies[31]
           and 'sh_dispatch28_local_loss = yes' in bodies[31]
           and bodies[31].index('sh_dispatch28_local_loss = yes') < bodies[31].index('sh_displace = yes')
           and 'sh_dispatch28_cancel = yes' in effects['sh_cancel_session']
           and 'sh_cancel_session = yes' in effects['sh_displace']
           and 'sh_dispatch28_backed' not in bodies[412]
           and all(k in loss for k in ('sh_dispatch28_active','sh_dispatch28_reviewed',
                                       'sh_dispatch28_unseen','NOT = { has_country_flag = sh_hit_crisis }',
                                       'sh_dispatch28_owner','sh_dispatch28_peer@prev',
                                       'sh_dispatch28_ally = { HUMAN = prev }',
                                       'sh_dispatch28_backed@prev days = 1800',
                                       'sh_dispatch28_witness days = 60')),
           'Review local loss, learning and cancellation order')
    ask = effects['sh_dispatch28_ask']
    gate = triggers['sh_dispatch28_can_ask']
    answer = triggers['sh_dispatch28_may_answer']
    receive = triggers['sh_dispatch28_accept']
    evidence = triggers['sh_dispatch28_second']
    expect('sh_dispatch28_can_ask = yes' in bodies[410] and 'sh_dispatch28_ask = yes' in bodies[410]
           and 'sh_dispatch28_ask' not in bodies[411] and 'is_difficulty > 4' in gate
           and all(k in gate for k in ('sh_dispatch28_authorized = no','sh_executive_room = yes',
                                       'sh_dispatch28_means = yes','sh_yard_alternative = yes',
                                       'sh_dispatch28_consult_rest'))
           and ask.count('random_relation =') == 1 and 'sh_warning_link = yes' in ask
           and 'sh_dispatch28_witness' not in ask + gate + receive + evidence
           and 'sh_dispatch28_asked@prev days = 34' in ask
           and 'sh_dispatch28_consult_rest days = 360' in ask and 'flag = sh_pace days = 28' in ask,
           'Review information boundary and single inquiry')
    expect(all(ids.get('sihaiwater.'+str(n)) == 'country_event' for n in (417,418))
           and 'id = sihaiwater.417 days = 8 scopes = { from = root }' in ask
           and 'sh_dispatch28_may_answer = yes' in bodies[417] and 'sh_dispatch28_witness' in answer
           and 'sh_dispatch28_asked@root' in answer and 'sh_executive_room = yes' in answer
           and 'sh_sensitive_link' not in answer and 'sh_disputed' not in answer
           and 'sh_dispatch28_answer@from days = 12' in bodies[417]
           and 'flag = sh_pace days = 90' in bodies[417]
           and 'id = sihaiwater.418 days = 8 scopes = { from = root }' in bodies[417]
           and 'sh_dispatch28_accept = yes' in bodies[418] and 'sh_dispatch28_link = yes' in receive
           and 'sh_dispatch28_asked@from' in receive and 'sh_dispatch28_answer@root' in receive
           and 'remove_country_flag = sh_dispatch28_answer@root' in bodies[418]
           and 'sh_dispatch28_confirm@from days = 20' in bodies[418]
           and not re.search(r'\b(?:sh_dispatch28_fund|sh_dispatch28_backed|fromfrom|sh_dispatch28_send)\b',
                             bodies[417]+bodies[418]+ask), 'Review dispatch reply binding')
    expect('sh_dispatch28_recent days = 60' in bodies[33]
           and 'remove_country_flag = sh_dispatch28_recent' in effects['sh_clear_warning']
           and 'sh_dispatch28_recent' in evidence and 'sh_dispatch28_confirm@prev' in evidence
           and 'sh_dispatch28_asked@prev' in evidence and 'sh_dispatch28_consult' in evidence
           and 'sh_dispatch28_second = yes' in triggers['sh_dispatch28_authorized']
           and 'is_difficulty < 5 sh_rep28_reliable' in triggers['sh_dispatch28_authorized']
           and 'is_difficulty < 6' in triggers['sh_dispatch28_authorized']
           and 'remove_country_flag = sh_dispatch28_consult' in effects['sh_dispatch28_cancel']
           and all('remove_country_flag = sh_dispatch28_'+k+'@$PEER$' in effects['sh_dispatch28_forget']
                   and 'has_country_flag = sh_dispatch28_'+k+'@$PEER$' in triggers['sh_contact_memory']
                   for k in ('asked','answer','confirm')), 'Review dispatch source and cleanup')
    expect('sh_relay_packet@root' in bodies[203] and 'sh_first@fromfrom' in bodies[203]
           and 'sh_asked_origin@root' in bodies[205] and 'sh_via_bulletin@fromfrom' in bodies[205]
           and 'sh_first_dispatch@fromfrom' in triggers['sh_bulletin_reply']
           and 'remove_country_flag = sh_sent@$PEER$' in effects['sh_forget_bulletin'],
           'Review direct delivery and inquiry cancellation')
    # Require the same national loss filters for both directions. The
    # attack callback may preserve an observation, never a spending mandate.
    for n in (31,407):
        pieces(bodies[n],'from = { is_crisis_faction = yes }','exists = fromfrom',
               'fromfrom = { is_ship_class = shipclass_military is_owned_by = root '
               'is_controlled_by = root is_leased = no is_alliance_fleet = no has_ship_owner_type = country }')
    pieces(bodies[31],'flag = sh_dispatch28_alert_rest days = 360',
           'flag = sh_dispatch28_military days = 148','flag = sh_dispatch28_outgoing days = 1',
           'remove_country_flag = sh_dispatch28_outgoing sh_offer_warning = yes')
    expect(bodies[31].index('sh_dispatch28_local_loss = yes') < bodies[31].index('sh_displace = yes')
           < bodies[31].index('sh_offer_warning = yes'), 'Review send vs interruption order')
    for gate in (effects['sh_offer_warning'],triggers['sh_warnable'],
                 triggers['sh_warning28_player_link'],bodies[205]):
        pieces(gate,'has_country_flag = sh_dispatch28_military')
    pieces(bodies[407],'root = { set_timed_country_flag = { flag = sh_dispatch28_rest days = 720 }',
           'flag = sh_dispatch28_case@from days = 30')
    expect(bodies[407].index('random_relation =') < bodies[407].index('flag = sh_dispatch28_rest days'),
           'No eligible addressee must consume no warning cooldown')
    pieces(bodies[409],'flag = sh_dispatch28_receipt_lock days = 105',
           'NOR = { has_country_flag = sh_hit_crisis has_country_flag = sh_fire_crisis }',
           'random_relation = { limit = { has_communications = root root = { has_communications = prev } '
           'is_crisis_faction = yes from = { has_country_flag = sh_dispatch28_case@prev } }',
           'flag = sh_dispatch28_match@prev days = 95')
    expect('from = { random_relation' not in bodies[409] and 'every_relation' not in bodies[409],
           'Do not scan player contacts')
    for k in ('sh_dispatch28_offer','sh_dispatch28_envelope'):
        pieces(triggers[k],'has_country_flag = sh_dispatch28_receipt_lock')
    pieces(bodies[32],'has_country_flag = sh_dispatch28_reviewed',
           'has_country_flag = sh_dispatch28_match@from','sh_dispatch28_link = yes',
           'sh_displace = yes set_timed_country_flag = { flag = sh_dispatch28_post_fire days = 30 }')
    expect('sh_dispatch28_backed' not in bodies[32] and 'sh_dispatch28_fund' not in bodies[32],
           'An attack alone must not grant credit or funds')
    pieces(loss,'has_country_flag = sh_dispatch28_match@from','has_country_flag = sh_dispatch28_post_fire',
           'remove_country_flag = sh_dispatch28_match@from','flag = sh_dispatch28_backed@prev days = 1800')
    pieces(bodies[6],'has_country_flag = sh_dispatch28_post_fire } sh_dispatch28_link = no',
           'has_country_flag = sh_dispatch28_consult has_country_flag = sh_dispatch28_due '
           'sh_dispatch28_witness_link = no } remove_country_flag = sh_dispatch28_consult')
    pieces(triggers['sh_dispatch28_witness_link'],'sh_dispatch28_asked@prev',
           'OR = { has_defensive_pact = root is_in_federation_with = root }','sh_warning_link = yes')
    pieces(triggers['sh_bulletin_mandate'],'sh_first@$ORIGIN$','sh_first_dispatch@prev',
           'has_communications = $ORIGIN$','has_communications = $DEST$',
           'is_neighbor_of = $DEST$','sh_sensitive_link = { PEER = $ORIGIN$ }',
           'sh_sensitive_link = { PEER = $DEST$ }')
    for site,origin,dest in ((triggers['sh_bulletin_chain'],'fromfrom','root'),
                              (bodies[205],'root','from'),(triggers['sh_bulletin_reply'],'from','root')):
        pieces(site,'sh_bulletin_mandate = { ORIGIN = '+origin+' DEST = '+dest+' }')
    pieces(triggers['sh_verified_front'],'sh_notice','sh_warned@prev','sh_alarm_origin@prev')
    roll = effects['sh_dispatch28_weigh']
    pieces(roll,'random_list = { 46 = {','flag = sh_dispatch28_granted days = 1',
           '54 = {','factor = 0.7 has_country_flag = sh_dispatch28_arrival')
    expect('random_list' not in effects['sh_dispatch28_decide'] and '$' not in roll and
           effects['sh_dispatch28_decide'].count('remove_country_flag = sh_dispatch28_granted')==2,
           'Review numeric weights outside the parameterized effect')
    expect(('on_ship_built','sihaiwater.438') in links and ids['sihaiwater.438']=='ship_event',
           'Review domestic launch event')
    pieces(bodies[438],'has_country_flag = sh_dispatch28_active','is_difficulty > 3',
           'sh_refit28_own = { COUNTRY = root.owner }','flag = sh_dispatch28_arrival days = 95',
           'sh_dispatch28_enough = yes','remove_country_flag = sh_dispatch28_fund')
    expect('sh_dispatch28_backed' not in bodies[438] and 'sh_dispatch28_ack' not in bodies[438],
           'A local ship delivery cannot verify any external claim')
    pieces(triggers['sh_dispatch28_means'],'NOT = { has_country_flag = sh_dispatch28_covered }',
           'sh_dispatch28_enough = no')
    for commodity in ('energy','food','alloys'):
        pieces(triggers['sh_dispatch28_enough'],'resource_income_compare = { resource = '+commodity+' value <= 0 }')
    pieces(triggers['sh_dispatch28_enough'],'used_naval_capacity_percent >= 0.8')
    for case in ('arrival','covered','post_fire'):
        pieces(effects['sh_dispatch28_cancel'],'remove_country_flag = sh_dispatch28_'+case)
    print('Dispatch: national fleet, named opponent, attack interruption, witness, relay and ship delivery checks passed')

    # A cooldown must not act as a continuing deficit. Only the buyer's
    # still-addressed report can alter either of the two spending routes.
    pieces(triggers['sh_funds28_report'],'flag = sh_report value > 90',
           'sh_wait_possible = yes','any_relation = { has_source_for_sihai = yes }')
    pieces(triggers['has_source_for_sihai'],'sh_source@prev','sh_contact = yes','sh_player28_supplier = yes')
    for k in ('sh_contact','sh_player28_supplier'):
        pieces(triggers[k],'sh_disputed = { PEER = prev }')
    pieces(triggers['sh_wait_possible'],'resource_income_compare = { resource = minerals value < 0 }')
    pieces(triggers['sh_surplus'],'resource_income_compare = { resource = minerals value > 5 }')
    pieces(bodies[5],'has_source_for_sihai = yes','flag = sh_funds28_local days = 360')
    pieces(effects['sh_mineral28_retract'],'flag = sh_funds28_local days = 180')
    pieces(bodies[120],'sh_ask29_public = yes','sh_update_channel = yes')
    for block in (effects['sh_displace'],effects['sh_reopen'],bodies[2],bodies[6]):
        pieces(block,'sh_funds28_end = yes')
    expect('sh_retry_local' not in effects['sh_funds28_end'] + ''.join(budget.values()),
           'Review stale mineral reports or inquiry cooldown')
    pieces(triggers['sh_funds28_home'],'sh_funds28_report = yes')
    pieces(triggers['sh_local_work'],'sh_funds28_need = yes')
    pieces(effects['sh_supplier_choice'],'flag = sh_supply28_reprice days = 110',
           'id = sihaiwater.432 days = 104','sh_quote28_measure = yes','sh_quote28_clear = yes')
    pieces(bodies[183],'remove_country_flag = sh_supply28_reprice','sh_quote28_measure = yes',
           'sh_wait_for_quote = yes','sh_quote28_clear = yes','sihaiwater.316 days = 78')
    pieces(bodies[184],'has_country_flag = sh_supply28_reprice','remove_country_flag = sh_quote_to@from')
    pieces(bodies[432],'sh_028_active = yes has_country_flag = sh_supply28_reprice',
           'remove_country_flag = sh_supply28_reprice','sh_funds28_reprice = yes',
           'flag = sh_supplier_spot days = 45','flag = sh_pace days = 90')
    expect(not any(x in bodies[432] for x in ('from','@','country_event','sh_credit','sh_debit')),
           'Local reprice must not contact a peer, reschedule or change credit')
    pieces(triggers['sh_funds28_reprice'],'sh_supplier_ready = yes','sh_free = yes',
           'sh_urgent_front = no','sh_supplier_quote = yes','has_country_flag = sh_strategy_rest')
    pieces(effects['sh_clear_supply_review'],'remove_country_flag = sh_supply28_reprice',
           'remove_country_flag = sh_supply28_considered')
    pieces(effects['sh_quote28_measure'],'sh_quote28_clear = yes','which = sh_quote28_flow value = 4',
           'which = sh_quote28_stock value = sh_quote28_flow')
    pieces(triggers['sh_quote28_runway'],'which = sh_quote28_stock value > 0','which = sh_quote28_flow value < 0')
    for topic,resource,threshold in [('power','energy',8),('food','food',5),('goods','consumer_goods',4)]:
        pieces(effects['sh_quote28_measure'],'resource = '+resource+' variable = sh_quote28_stock',
               'parameters = { resource = '+resource+' } variable = sh_quote28_flow')
        pieces(triggers['sh_supplier_need'],'resource_income_compare = { resource = '+resource+' value < 0 }')
        for k in ('sh_vendor_surplus','sh_offer_still_holds'):
            pieces(triggers[k],'resource_income_compare = { resource = '+resource+' value > '+str(threshold)+' }')
        pieces(bodies[185],'flag = sh_supply28_short_'+topic+' days = 1080')
        pieces(triggers['sh_funds28_unresolved'],'sh_seek_'+topic+' has_country_flag = sh_supply28_short_'+topic)
    for block in (bodies[316],effects['sh_quote28_apply']):
        pieces(block,'flag = sh_supply28_considered days = 60')
    pieces(bodies[185],'has_country_flag = sh_supply28_considered sh_quote28_current = yes')
    pieces(bodies[197],'remove_country_flag = sh_supply28_considered')
    expect('sh_supply28_considered' not in bodies[196]+effects['sh_quote28_receive'],
           'A held confirmation must not erase the initial budget decision')
    print('Supply: mineral channel and cooldown, 3 stock projections, one domestic recheck and commodity records checked')
    expect('sh_quote28_budget = yes' in triggers['sh_sup_wait_local']
           and 'sh_quote28_budget = yes' in triggers['sh_mat_safe']
           and 'flag = sh_market_review days = 145' in bodies[183]
           and 'id = sihaiwater.185 days = 126' in bodies[183]
           and 'flag = sh_market_review value > 19' in triggers['sh_quote28_budget']
           and 'sh_clear_supply_review = yes' in bodies[185]
           and 'remove_country_flag = sh_supplier_spot' in effects['sh_clear_supply_review'],
           'Review quote expiry and competing uses')
    expect('sh_use_fleet_prior = yes has_country_flag = sh_outmatched@from' in effects['sh_listen28_compare']
           and 'sh_late_exposure_check = yes' in bodies[13]
           and 'sh_receipt_only@from' in bodies[18] and 'id = sihaiwater.18 days = 2' in bodies[18]
           and 'sh_receipt_only@root.spynetwork.target days = 4' in effects['sh_late_exposure_check'],
           'Review espionage receipts')
    print('Reports: 9 dispatch events,',len(keys),'conditions,',len(examples),
          'stock crisis classes. Checked relay, quote and exposure declarations.')


def check_economic_plans(base, local):
    """Leave all economic planning to the game or other mods."""
    tiers = ['basic','intermediate','advanced','mature','endgame','beyond_endgame']
    plans = {t+'_economy_plan':t for t in tiers}
    known = set(HEADER.findall(folder(base/'economic_plans')))
    expect(plans.keys() <= known, 'Stock plan tiers changed')
    expect(not any((local/'economic_plans').rglob('*.txt')), 'Local economic plans are forbidden')
    print('Stock economic tiers:',len(tiers),'no local economic plans')


def check_extraction(base, local, docs):
    """Compare declarations only. A trait key does not imply its modifier is active."""
    def defs(text):
        return {k:b for k,b,d in blocks(TEXT.sub(' ',text)) if not d}

    path=local/'scripted_triggers'
    mine=defs(read(path/'sihai_extraction.txt'))
    work=defs(read(path/'sihai_workforce.txt'))
    action=defs(read(local/'scripted_effects'/'sihai_extraction.txt'))
    district=defs(read(base/'districts'/'02_rural_districts.txt'))['district_mining']
    sections=defs(district)
    for stock, pattern in [
        ('potential',r'uses_district_set\s*=\s*standard\b'),
        ('potential',r'uses_district_set\s*=\s*shattered_ring_world\b'),
        ('potential',r'NOT\s*=\s*\{\s*has_modifier\s*=\s*resort_colony\b'),
        ('potential',r'is_wilderness_empire\s*=\s*no\b'),
        ('allow',r'NOT\s*=\s*\{\s*has_carrier_flag\s*=\s*arcology_project_construction\b'),
        ('prerequisites',r'\btech_mechanized_mining\b')]:
        expect(re.search(pattern,sections[stock]) and re.search(pattern,mine['sh_ore28_land']),
               'Review mining district requirement '+stock+' '+pattern)
    expect(re.search(r'planet_housing_add\s*=\s*200\b',sections['planet_modifier']),
           'Review mining district housing assumption')
    def compact(body):
        return ' '.join(body.split())

    def require(body,*terms):
        for term in terms:
            expect(term in compact(body),'Review local production: '+term)

    require(district, 'base_buildtime = 240')
    require(mine['sh_ore28_expand'],'sh_ore28_land = yes','free_district_slots > 0',
            'can_work_specific_job = miner','include_deprioritized_jobs = yes value < 1')
    funded='AND = { root = { sh_ore28_funds = yes } sh_ore28_expand = yes }'
    require(mine['sh_ore28_existing'],'has_designation = col_capital_extraction',
            'OR = { sh_ore28_capital = yes '+funded+' }')
    require(mine['sh_ore28_capital'],'resource_income_compare = { resource = consumer_goods value >= 5 }',
            'resource_income_compare = { resource = alloys value >= 8 }')
    require(action['sh_ore28_start'],'OR = { has_carrier_flag = sh_ore28_switched@root '+funded+' }',
            'has_designation = col_city is_capital = no num_districts = { type = district_mining value > 0 }',
            'sh_dev_begin = { TYPE = col_city PRODUCT = minerals }',
            'flag = sh_ore28_tracked@root days = 570','sh_ore28_expand = yes root = { sh_ore28_funds = yes }')
    require(read(base/'defines'/'00_defines.txt'),'AI_FREE_JOBS_DISTRICT_BUILD_CAP = 200')
    require(mine['sh_ore28_expand'],'free_jobs <= 200','num_free_districts = { type = district_mining value > 0 }')
    require(action['sh_ore28_develop'],
            'is_capital = yes sh_ore28_existing = yes sh_ore28_capital = yes',
            'sh_ore28_funds = yes } random_owned_colony = { limit = { exists = planet planet = { OR = { sh_ore28_first = yes',
            'OR = { sh_ore28_urban = yes sh_ore28_existing = yes } sh_ore28_expand = yes')
    require(mine['sh_ore28_first'],'is_owned_by = root is_controlled_by = root','sh_open_site = yes',
            'sh_ore28_empty = yes sh_ore28_expand = yes')
    require(mine['sh_ore28_empty'],'is_capital = yes has_designation = col_capital',
            'is_capital = no has_designation = col_city','is_capital = no has_designation = col_mining',
            'num_districts = { type = district_mining value < 1 }','num_assigned_jobs = { job = miner value < 1 }',
            'has_current_purge = no')
    expect('tags = { minerals }' not in compact(mine['sh_ore28_empty']), 'Other mineral tags are not miners')
    require(mine['sh_ore28_zero'],'is_variable_set = sh_dev_jobs_before',
            'check_variable = { which = sh_dev_jobs_before value >= 0 }')
    for v in ['sh_dev_districts','sh_ore28_miners']:
        require(mine['sh_ore28_zero'],'is_variable_set = '+v, 'check_variable = { which = '+v+' value = 0 }')
    require(read(local.parent/'events'/'sihai_extraction.txt'),'sh_ore28_zero = yes sh_ore28_empty = yes')
    require(action['sh_ore28_reconsider'],'has_carrier_flag = sh_ore28_switched@from')
    require(action['sh_ore28_result'],'has_carrier_flag = sh_ore28_order@from')
    area=local/'scripted_effects'
    review=defs(read(area/'sihai_development.txt'))
    require(mine['sh_ore28_evidence'],'has_carrier_flag = sh_ore28_tracked@from',
            'has_carrier_flag = sh_ore28_mixed@from','has_carrier_flag = sh_ore28_queued@from',
            'has_carrier_flag = sh_ore28_built@from','num_districts = { type = district_mining value > sh_dev_districts }',
            'has_carrier_flag = sh_ore28_switched@from NOT = { has_carrier_flag = sh_ore28_order@from }')
    require(action['sh_ore28_queue'],'has_carrier_flag = sh_ore28_order@owner','flag = sh_ore28_mixed@owner')
    require(review['sh_dev_clear_site'],*[f'remove_carrier_flag = sh_ore28_{m}@$WHO$'
            for m in ('mixed','tracked','queued','built','order','review')])
    compare=review['sh_dev_compare']
    require(review['sh_lab63_count'], *['parameters = { job = '+job+' }'
                                         for job in ('engineer','physicist','biologist')])
    require(read(area/'sihai_workforce.txt'), 'sh_lab63_count = { TOTAL = sh_crew31_before }')
    require(review['sh_crew31_update'], 'sh_lab63_count = { TOTAL = sh_crew31_now }')
    require(compare, 'check_variable = { which = sh_crew31_now value > sh_crew31_before }',
            'check_variable = { which = sh_dev_jobs_after value > sh_dev_jobs_before }')
    expect(compare.index('sh_ore28_evidence = no')<compare.index('remove_country_flag = sh_gain_'),
           'A review without evidence must not erase the last observation')
    require(compare,'num_assigned_jobs = { job = miner value > sh_ore28_miners }',
            'num_assigned_jobs = { job = miner value <= sh_ore28_miners }')
    evt=local.parent/'events'
    expect(read(evt/'sihai_orders.txt').count('sh_ore28_queue = yes')==2,'Review both local queues')
    require(read(evt/'sihai_extraction.txt'),'flag = sh_dev_grant days = 90',
            'has_carrier_flag = sh_eval_col_city has_designation = col_city',
            'has_carrier_flag = sh_ore28_queued@owner NOR = { has_carrier_flag = sh_ore28_mixed@owner')
    employ=defs(read(area/'sihai_employment.txt'))
    people=defs(read(path/'sihai_employment.txt'))
    require(people['sh_staff28_room'],'sh_028_active = yes','is_regular_empire = yes','sh_ore28_room = yes',
            'sh_project_safe = yes','has_country_flag = sh_local_lock','has_country_flag = sh_dev_live')
    require(people['sh_staff28_site'],'is_owned_by = root','is_controlled_by = root','sh_open_site = yes',
            'has_forbidden_jobs = $JOB$','has_planet_flag = sh_staff28_wait@root',
            'sh_staff28_labour = { JOB = $JOB$ MIN = $MIN$ }')
    require(people['sh_staff28_labour'],
            'free_jobs_of_type = { job = $JOB$ include_deprioritized_jobs = no value >= $MIN$ }',
            'count_owned_pop_amount = { count >= 50 limit = {','is_unemployed = yes has_civilian_job_category = yes',
            'can_work_specific_job = $JOB$', 'habitability = { who = prev value >= 0.65 }')
    require(read(docs/'effects.log'),'check_planet_employment = yes Supported Scopes: planet ship colony')
    require(read(docs/'triggers.log'),'include_deprioritized_jobs = <yes/no>',
            'num_assigned_jobs = { job = <key> value > 201 }')
    jobs=set(HEADER.findall(folder(base/'pop_jobs')))
    sources=TEXT.sub(' ',folder(area)+'\n'+folder(evt))
    calls=re.findall(r'\bsh_staff28_try\s*=\s*\{\s*JOB\s*=\s*(\w+)\s+MIN\s*=\s*(\d+)\s*\}',sources)
    expected={'miner':'1','technician':'50','farmer':'50'}
    for job,designation in [('artisan','col_factory'),('foundry','col_foundry')]:
        expect(job in jobs, 'Unknown industrial job '+job)
        require(sources, 'sh_staff31_industry = { SITE = sh_staff31_'+job+' JOB = '+job+' TYPE = '+designation+' }')
        require(read(path/'sihai_employment.txt'), 'sh_staff28_site = { JOB = '+job+' MIN = 50 }')
    require(employ['sh_staff31_industry'],'$SITE$ = yes','sh_staff31_apply = { JOB = $JOB$ }')
    expect(sorted(calls)==sorted(list(expected.items())+[('miner','50')]*3+[('technician','50'),('farmer','50')]*2) and set(expected)<=jobs,
           'Review vacancy thresholds and stock job names')
    expect(len(re.findall(r'\bcheck_planet_employment\s*=',sources))==1
           and len(re.findall(r'\bsh_staff28_evaluate\s*=',sources))==5,
           'Review extra job evaluation or caller')
    require(action['sh_ore28_choose'],'sh_staff28_try = { JOB = miner MIN = 50 }')
    step='sh_ore28_choose = yes if = { limit = { sh_free = yes NOT = { has_country_flag = sh_local_lock } } sh_ore28_develop = yes }'
    for fn,n in [('sihai_extraction.txt',2),('sihai_minerals.txt',0)]:
        text=compact(TEXT.sub(' ',read(evt/fn)))
        expect(text.count(step)==n==text.count('sh_ore28_develop = yes'), 'Mining budget must be rechecked')
    require(defs(read(path/'sihai_market.txt'))['sh_inquiry28_local'],'sh_mine134_same = yes')
    require(read(evt/'sihai_strategy.txt'),'sh_staff28_room = yes } sh_staff28_civil = yes')
    for resource,watch in [('energy','power'),('food','food'),('consumer_goods','goods')]:
        require(employ['sh_staff28_civil'],'has_country_flag = sh_make_'+resource,
                'has_country_flag = sh_watch_'+watch, 'sh_tight_'+resource+' = yes',
                'resource_income_compare = { resource = '+resource+' value < 0 }')
    # One command shared by the original vacancy selection and the late
    # review. Count and charge on the target before reading the new value.
    def ordered(body,*terms):
        cursor=0
        for term in terms:
            cursor=body.index(term,cursor)+len(term)
    follow47 = compact(read(evt/'sihai_orders.txt'))
    ordered(follow47,'sh_jobs47_repeat = yes','id = sihaiwater.512 days = 2 scopes = { from = root }',
            'SIHAI JOBS 300','sh_jobs42_visit = yes','id = sihaiwater.512 hide_window','sh_staff28_room = yes',
            'is_owned_by = root','is_controlled_by = root','id = sihaiwater.513 hide_window',
            'is_owned_by = from','is_controlled_by = from','is_variable_set = sh_jobs47_before')
    for job, good in [('technician','energy'),('farmer','food'),('miner','minerals'),('foundry','alloys'),('artisan','consumer_goods')]:
        require(follow47,'sh_jobs50_stock_'+job+'@root','sh_jobs50_'+job+' = yes','sh_jobs42_need_'+job+'@root','sh_jobs47_apply = { JOB = '+job+' }',
                'sh_jobs47_check = { JOB = '+job+' GOOD = '+good+' }')
    ordered(compact(defs(read(area/'sihai_orders.txt'))['sh_jobs47_apply']),
            'sh_staff28_evaluate = { JOB = $JOB$ }','is_variable_set = sh_staff28_before',
            'sh_jobs47_before value = sh_staff28_before','id = sihaiwater.513 days = 90',
            'sh_staff31_apply = { JOB = $JOB$ }')
    ordered(compact(action['sh_ore28_develop']),'sh_ore28_funds = yes','sh_ore28_first = yes',
            'sh_ore28_start = yes','sh_free = yes','sh_staff28_try = { JOB = miner MIN = 1 }',
            'sh_free = yes','sh_ore28_urban = yes','sh_ore28_capital = yes')
    job=compact(employ['sh_staff28_try'])
    ordered(job,'random_owned_colony','planet = { sh_staff28_site = { JOB = $JOB$ MIN = $MIN$ } }',
            'factor = 0.25','sh_staff31_apply = { JOB = $JOB$ }')
    for k in ['sh_staff28_try','sh_staff31_industry']:
        require(employ[k],'planet = { sh_staff28_evaluate = { JOB = $JOB$ } sh_staff31_apply = { JOB = $JOB$ } }')
    job=compact(employ['sh_staff31_apply'])
    ordered(job,
            'limit = { is_variable_set = sh_staff28_before }','value > sh_staff28_before',
            'flag = sh_local_lock days = 730','flag = sh_staff28_wait@root days = 1440',
            'clear_variable = sh_staff28_before')
    expect(job.count('set_timed_country_flag = { flag = sh_local_lock days = 730 }')==1,'Only an observed increase earns a long lock')
    evaluate=compact(employ['sh_staff28_evaluate'])
    require(evaluate,'owner = { always = no sh_mode30_supply = yes sh_task290_live = no sh_task290_busy = no }',
            'owner = { NOT = { has_country_flag = sh_dev_live } }',
            'has_carrier_flag = sh_dev_site@owner has_carrier_flag = sh_ore28_tracked@owner has_carrier_flag = sh_ore28_review@owner')
    ordered(evaluate,'trigger = num_assigned_jobs','limit = { is_variable_set = sh_staff28_before }',
            'owner = { sh_strategy_spend = yes }','check_planet_employment = yes',
            'value > sh_staff28_before','value < sh_staff28_before')
    require(action['sh_ore28_start'],'sihaiwater.431 days = 504 scopes = { from = root }')
    require(review['sh_dev_begin'],'sihaiwater.232 days = 540 scopes = { from = root }')
    record=compact(TEXT.sub(' ',read(evt/'sihai_extraction.txt')))
    follow,late=record.split('planet_event = { id = sihaiwater.431',1)[1].split('planet_event = { id = sihaiwater.439 hide_window')
    ordered(follow,'sh_staff28_finish = yes','else_if = { limit = { sh_staff28_late_queue = yes }',
            'flag = sh_staff28_late@from days = 22','id = sihaiwater.439 days = 16 scopes = { from = from }')
    require(people['sh_staff28_late_queue'],'sh_dev_same = yes','sh_dev_mid@from','sh_ore28_queued@from',
            'has_carrier_flag = sh_site_busy','value = sh_dev_districts','NOR = { has_carrier_flag = sh_ore28_built@from',
            'has_carrier_flag = sh_ore28_mixed@from','has_carrier_flag = sh_site_unclear')
    ordered(late,'has_planet_flag = sh_staff28_late@from','remove_planet_flag = sh_staff28_late@from','sh_staff28_mine_site = yes')
    for n,body in [(431,follow),(439,late)]:
        ordered(body,'exists = from','sh_028_active = yes has_country_flag = sh_dev_live',
                'is_owned_by = from','is_controlled_by = from','sh_dev_site@from','sh_ore28_review@from',
                'sh_ore28_tracked@from','from = { sh_staff28_mine_owner = yes }','sh_staff28_mine_site = yes',
                'sh_staff28_finish = yes')
        expect(sources.count('id = sihaiwater.'+str(n))==2 and 'sh_dev_compare' not in body
               and 'sh_local_lock' not in body and 'sh_local_lock' not in evaluate
               and 'sh_local_lock' not in employ['sh_staff28_finish'],
               'Unexpected extra appointment, project judgement or renewed lock')
    ordered(compact(employ['sh_staff28_finish']),
            'sh_staff28_evaluate = { JOB = miner }','is_variable_set = sh_staff28_before',
            'value <= sh_staff28_before','flag = sh_staff28_wait@from days = 1440','clear_variable = sh_staff28_before')
    require(people['sh_staff28_mine_owner'],'sh_028_active = yes','is_difficulty > 2',
            'has_country_flag = sh_dev_minerals','has_country_flag = sh_make_minerals',
            'sh_deficit = yes','resource_income_compare = { resource = minerals value < 0 }',
            'sh_project_safe = yes','sh_urgent_front = no','sh_ore28_room = yes',
            'sh_tight_energy = yes','sh_tight_food = yes','sh_tight_consumer_goods = yes')
    require(people['sh_staff28_mine_site'],'sh_dev_same = yes','sh_dev_mid@from','sh_ore28_order@from',
            'sh_ore28_queued@from','sh_ore28_built@from','sh_ore28_evidence = yes',
            'num_districts = { type = district_mining value > sh_dev_districts }',
            'has_planet_flag = sh_staff28_wait@from','sh_staff28_labour = { JOB = miner MIN = 1 }',
            'has_carrier_flag = sh_eval_col_capital_extraction OR = { num_assigned_jobs = { job = miner value < 100 }',
            'percentage < 0.60 limit = { is_pop_category = worker is_unemployed = no }')
    require(mine['sh_ore28_evidence'],'has_forbidden_jobs = miner','has_building_construction = no',
            'has_carrier_flag = sh_site_busy','has_carrier_flag = sh_site_unclear')
    # Pair the queue and physical completion checks by type and reservation key.
    orders35=defs(read(area/'sihai_orders.txt'))
    queued=orders35['sh_note_building']
    finished=defs(read(path/'sihai_orders.txt'))['sh_kind_building']
    require(finished,'has_carrier_flag = sh_zero35@owner')
    require(orders35['sh_clear_site'],'remove_carrier_flag = sh_zero35@$WHO$')
    kinds=re.findall(r'last_building_changed = (building_\w+)',queued)
    expect(len(kinds)==len(set(kinds))==23, 'Review tracked building types')
    for i,typ in enumerate(kinds):
        test='num_buildings = { type = '+typ+' in_construction = no value '
        require(queued,'last_building_changed = '+typ+' } if = { limit = { '+test+
               '= 0 } } set_timed_carrier_flag = { flag = sh_zero35@owner days = 900 } } sh_note_kind = { KEY = b'+str(i)+' }')
        require(finished,'has_carrier_flag = sh_k_b'+str(i)+'@owner last_building_changed = '+typ+' '+test+'> 0 }')
    order=compact(defs(read(area/'sihai_orders.txt'))['sh_order_close'])
    ordered(order,'has_carrier_flag = sh_booking@owner','remove_country_flag = sh_invested',
            'is_controlled_by = owner','NOT = { has_carrier_flag = sh_site_unclear }',
            'NOT = { AND = { has_carrier_flag = sh_k_d4@owner has_carrier_flag = sh_ore28_review@owner has_carrier_flag = sh_ore28_queued@owner } }',
            '$CHECK$ = yes','sh_start_project =','remove_country_flag = sh_build_valid','sh_clear_site =')
    order_checks = defs(read(path/'sihai_orders.txt'))
    district_order = orders35['sh_note_district']
    district_end = order_checks['sh_kind_district']
    kinds=re.findall(r'last_district_changed = (district_\w+)',compact(district_order))
    expect(len(kinds)==len(set(kinds))==13,'Review tracked district types')
    require(orders35['sh_order58_count'],'trigger = num_districts parameters = { type = $TYPE$ } variable = sh_order58_before')
    require(district_end,'is_variable_set = sh_order58_before')
    for i,kind in enumerate(kinds):
        key='d'+str(i)
        require(district_order,'last_district_changed = '+kind+' } sh_note_kind = { KEY = '+key+' } sh_order58_count = { TYPE = '+kind+' }')
        require(district_end,'has_carrier_flag = sh_k_'+key+'@owner last_district_changed = '+kind+
                ' num_districts = { type = '+kind+' value > sh_order58_before }')
    require(orders35['sh_jobs42_book'],'flag = sh_order58_verify days = 135')
    for metric in ('workers','net'):
        require(orders35['sh_meter47_sample'],'check_variable = { which = sh_meter47_'+metric+' value > sh_product58_'+metric+' }')
    require(order_checks['sh_product58_observed'],'has_carrier_flag = sh_order58_site@root',
            'is_owned_by = root is_controlled_by = root has_planet_flag = sh_product58_gain@root')
    for job in ('technician','miner','farmer','foundry','artisan'):
        require(order_checks['sh_jobs47_repeat'],'has_planet_flag = sh_j31_first_'+job+'@from')
        require(order_checks['sh_product58_observed'],'has_planet_flag = sh_jobs42_'+job+'@root')
    project45 = compact(read(evt/'sihai_projects.txt')).split('id = sihaiwater.45 ',1)[1].split('id = sihaiwater.46 ',1)[0]
    ordered(project45,'remove_country_flag = sh_product78_cost','sh_home_test','sh_yield60_clear = yes','sh_order58_verify',
            'every_owned_colony = { limit = { has_carrier_flag = sh_order58_site@root }',
            'sh_product58_observed = yes','root = { has_country_flag = sh_green sh_project_solvent = yes }',
            'sh_product78_flat = yes','set_country_flag = sh_product78_cost','sh_fit_step =',
            'has_country_flag = sh_red sh_project_stress = yes','has_country_flag = sh_product78_cost',
            'sh_cost_step =','remove_country_flag = sh_product78_cost','sh_drop_project = yes')
    expect(project45.count('every_owned_colony')==1 and 'any_owned_colony' not in project45 and
           project45.count('sh_product58_observed = yes')==1,'Repeat local balance scan')
    require(order_checks['sh_product78_flat'],'has_carrier_flag = sh_order58_site@root',
            'is_owned_by = root is_controlled_by = root has_planet_flag = sh_product78_flat@root',
            'sh_jobs60_same = yes is_variable_set = sh_product58_workers is_variable_set = sh_product58_net')
    require(orders35['sh_meter47_sample'],'which = sh_meter47_workers value <= sh_product58_workers',
            'which = sh_meter47_net value <= sh_product58_net','flag = sh_product78_flat@owner days = 60')
    require(orders35['sh_jobs60_lost'],'remove_planet_flag = sh_product78_flat@$WHO$')
    require(orders35['sh_jobs42_start'],'remove_planet_flag = sh_product78_flat@owner')
    require(order_checks['sh_product58_observed'],'sh_jobs60_same = yes','is_variable_set = sh_product58_workers',
            'is_variable_set = sh_product58_net')
    require(orders35['sh_jobs42_start'],'flag = sh_order58_site@owner days = 330',
            'which = sh_jobs42_base value > sh_product58_workers','which = sh_jobs42_base value = sh_product58_workers')
    require(orders35['sh_jobs60_lost'],'remove_planet_flag = sh_jobs60_due@$WHO$',
            'remove_planet_flag = sh_product58_gain@$WHO$')
    for person in ('fromfrom','owner'):
        require(follow47,'remove_carrier_flag = sh_order58_site@'+person+' sh_jobs60_lost = { WHO = '+person+' }')
    early=follow47.split('id = sihaiwater.495 hide_window',1)[1].split('id = sihaiwater.496 hide_window',1)[0]
    require(early,'sh_jobs60_same = yes')
    expect('clear_variable = sh_product58_' not in early, 'Booking erased before day 105')
    ordered(follow47,'id = sihaiwater.496 hide_window','sh_jobs60_same = yes','flag = sh_jobs60_due@from days = 5',
            'clear_variable = sh_product58_workers','clear_variable = sh_product58_net',
            'id = sihaiwater.512 hide_window','has_planet_flag = sh_jobs60_due@root','sh_jobs60_same = yes',
            'sh_jobs47_apply =','remove_planet_flag = sh_jobs60_due@root','clear_variable = sh_product60_count')
    for job,good in [('technician','energy'),('farmer','food'),('miner','minerals'),('foundry','alloys'),('artisan','consumer_goods')]:
        require(order_checks['sh_product58_observed'],'has_planet_flag = sh_jobs42_'+job+'@root '+
                'num_assigned_jobs = { job = '+job+' value > sh_product58_workers } '+
                'planet_resource_compare = { resource = '+good+' type = balance value > sh_product58_net }')
        require(order_checks['sh_product78_flat'],'has_planet_flag = sh_jobs42_'+job+'@root '+
                'num_assigned_jobs = { job = '+job+' value <= sh_product58_workers } '+
                'planet_resource_compare = { resource = '+good+' type = balance value <= sh_product58_net }')
        require(project45,'has_planet_flag = sh_jobs42_'+job+'@root } root = { set_timed_country_flag = { flag = sh_yield60_'+good+' days = 360 }',
                'has_country_flag = sh_yield60_'+good)
        require(follow47,'num_assigned_jobs = { job = '+job+' value <= sh_jobs42_base }')
        require(work['sh_site60_slack_'+good],'sh_site60_slack = { JOB = '+job+' }')
    require(work['sh_site60_clear'],'NOR = { has_planet_flag = sh_staff29_hold has_planet_flag = sh_jobs47_pending }')
    require(work['sh_site60_slack'],'has_planet_flag = sh_j31_retry_$JOB$@root',
            'free_jobs_of_type = { job = $JOB$ include_deprioritized_jobs = no value >= 50 }')
    for site in (work['sh_processing_site'],mine['sh_ore28_urban'],mine['sh_ore28_existing'],mine['sh_ore28_first']):
        require(site,'sh_site60_clear = yes')
    for key in ('sh_ore28_urban','sh_ore28_capital'):
        require(mine[key],'sh_j31_fit = { JOB = miner GOOD = minerals }')
    print('Five jobs, same-site employment and balance, late vacancy, release and placement checks passed statically')
    refs=defs(folder(base/'traits'))
    require(work['sh_fitted_group'], 'has_job_type = $JOB$', 'any_job_pop_group',
            'num_pops_assigned_to_job = { pop_group = prev value >= 50 }')
    require(people['sh_skill63_available'],'count_owned_pop_amount','sh_skill63_$JOB$ = yes',
            'can_work_specific_job = $JOB$')
    for job,size in [('miner',9),('farmer',5),('technician',5),('trader',2)]:
        source = work['sh_fitted_group' if job=='trader' else 'sh_skill63_'+job]
        group=set(re.findall(r'\bhas_trait\s*=\s*(trait_\w+)',source))
        expect(len(group)==size and all(re.search(r'\b'+job+r'_jobs_bonus_workforce_mult\s*=',refs[k])
                                       for k in group), 'Review assigned workforce '+job)
        print('Verified job aptitude keys',job,len(group))
    fields={'trait_natural_engineers':'engineer','trait_natural_physicists':'physicist',
            'trait_natural_sociologists':'biologist'}
    for trigger,body,jobs,n in [
        ('miners',mine['sh_ore28_fit'],('miner',),9),
        ('industry',work['sh_industry_people'],('artisan','foundry'),6),
        ('research',work['sh_science_people'],('researcher',),8)]:
        traits=set(re.findall(r'\bhas_trait\s*=\s*(trait_\w+)',body))
        expect(len(traits)==n and 'is_being_assimilated = no' in body
               and 'habitability' in body and 'can_work_specific_job' in body,
               'Review trait group '+trigger)
        for key in traits:
            for job in jobs:
                target=fields.get(key,job)
                expect(re.search(r'\b'+target+r'_jobs_bonus_workforce_mult\s*=',refs[key]),
                       'Review stock workforce modifier '+key+' '+target)
        if trigger=='research':
            for key,job in fields.items():
                expect('has_trait = '+key+' can_work_specific_job = '+job in body,
                       'Review field-specific research trait '+key)
        print('Trait definitions with corresponding workforce keys:',trigger,len(traits))
    print('Mining district filters, capital designation guards and local order declarations checked')


def check_encounters(game, local, events, links, docs):
    """Inspect the local first-contact sources and downstream policy sites."""
    def top(text):
        return {k:' '.join(b.split()) for k,b,d in blocks(text) if not d}

    def contains(body, *pieces):
        for piece in pieces:
            expect(piece in body, 'Review first contact: '+piece)

    fx = top(folder(local/'scripted_effects'))
    gates = top(folder(local/'scripted_triggers'))
    cases = {int(m[1]):' '.join(b.split()) for k,b,d in blocks(events)
             if not d and (m := re.search(r'\bid\s*=\s*sihaiwater\.(\d+)\b', b))}
    for n, hooks in [(161,{'on_country_attacked'}), (421,{'on_first_contact_started'}),
                     (422,{'on_first_contact_finished'}), (424,{'on_policy_changed'}),
                     (199,{'on_sign_non_aggression_pact','on_sign_defensive_pact'})]:
        expect({k for k,v in links if v == 'sihaiwater.'+str(n)} == hooks,'Check encounter hook '+str(n))
    stock = top(folder(game/'common'/'scripted_effects'))['finish_first_contact_effect']
    contains(stock,'set_country_flag = first_contact_completed@root.contact_country',
             'has_first_contact_flag = hostile_first_contact_attempted','finish_first_contact = yes')
    contains(read(game/'events'/'first_contact_events.txt'), 'on_action = on_first_contact_started')
    contains(read(docs/'triggers.log'),'has_active_first_contact_with = <country>')
    stock_policy = top(read(game/'common'/'policies'/'00_policies.txt'))['first_contact_protocol']
    contains(stock_policy, 'name = "first_contact_proactive"', 'name = "first_contact_cautious"',
             'name = "first_contact_attack_allowed"')
    contains(cases[421],'owner = { sh_028_active = yes','set_first_contact_flag = sh_fc28_peer@contact_country',
             'set_first_contact_flag = sh_fc28_start@owner','has_country_flag = sh_fc28_trial')
    contains(cases[422],'has_first_contact_flag = sh_fc28_peer@from',
             'has_first_contact_flag = sh_fc28_start@owner',
             'NOR = { has_first_contact_flag = hostile_first_contact_attempted has_first_contact_flag = sh_fc28_hit@owner }',
             'id = sihaiwater.423 days = 1 scopes = { from = from }')
    contains(cases[423],'sh_028_active = yes exists = from has_country_flag = sh_fc28_verify@from',
             'sh_fc28_contact = { PEER = from }','flag = sh_fc28_recent@from days = 1080')
    expect('contact_country' not in cases[423] and 'first_contact_flag' not in cases[423],
           'Delayed event reads a retired contact site')
    contains(cases[424],'last_changed_policy = first_contact_protocol',
             'NOT = { has_policy_flag = first_contact_proactive }','remove_country_flag = sh_fc28_trial')
    contains(fx['sh_fc28_attacked'],'NOT = { has_communications = from } has_active_first_contact_with = from',
             'every_active_first_contact = {','contact_country = { is_same_value = from }',
             'NOT = { has_first_contact_flag = sh_fc28_hit@owner }',
             'has_first_contact_flag = sh_fc28_peer@from','has_first_contact_flag = sh_fc28_test@owner',
             'has_country_flag = sh_fc28_trial','is_at_war = no',
             'flag = sh_fc28_lesson days = 4680','flag = sh_protocol_regret days = 4680')
    contains(gates['sh_fc28_contact'],'has_communications = $PEER$', 'has_country_flag = first_contact_completed@$PEER$',
             'opinion_hostile_first_contact_vivisection','opinion_hostile_first_contact_hungry')
    contains(cases[199],'sh_fc28_pact = { PEER = from VIEW = root }','sh_fc28_pact = { PEER = root VIEW = from }')
    contains(fx['sh_fc28_pact'],'remove_country_flag = sh_fc28_recent@$PEER$',
             'NOT = { is_same_value = $PEER$ } $VIEW$ = { has_country_flag = sh_fc28_counted@prev',
             'OR = { has_defensive_pact = prev has_non_aggression_pact = prev }',
             'sh_fc28_contact = { PEER = prev }','flag = sh_fc28_first days = 2160',
             'flag = sh_fc28_counted@$PEER$ days = 2160')
    for site, who in [(cases[8],'from'),(cases[198],'root'),(fx['sh_fc28_attacked'],'from'),
                      (fx['sh_forget_stakes'],'$PEER$')]:
        for marker in ('recent','counted'):
            contains(site,'remove_country_flag = sh_fc28_'+marker+'@'+who)
    contains(gates['sh_protocol_free'],'NOT = { any_active_first_contact = { always = yes } }',
             'can_change_policy = first_contact_protocol')
    contains(fx['sh_spend_contact'],'flag = sh_pace days = 90','flag = sh_access_lock days = 320',
             'flag = sh_protocol_lock days = 3600')
    choice = ' '.join([gates['sh_protocol_open'],gates['sh_protocol_guard'],fx['sh_home_choice'],cases[142]])
    expect(not any(key in choice for key in ('sh_contact_seen','sh_encounter_attack','sh_encounter_repeat')),
           'General contact or combat still directly authorizes a protocol')
    contains(cases[161], 'sh_fc28_attacked = yes', 'sh_notice_environment = { KIND = attack }')
    contains(fx['sh_fc28_review'],'sh_access_start = yes sh_follow_plan = yes')
    menu=cases[142]
    expect(menu.count('random_list = {')==1 and menu.count('sh_fc28_review = yes')==1
           and menu.count('sh_start_study = yes')==1, 'One shared contact and study draw')
    for marker in ('sh_fc28_option','sh_option_study'):
        expect(menu.index('flag = '+marker+' days = 1') < menu.index('random_list = {')
               < menu.index('factor = 0 NOT = { has_country_flag = '+marker+' }')
               < menu.index('remove_country_flag = '+marker), 'Review option lifetime '+marker)
    contains(cases[159], 'has_country_flag = sh_bilateral85_peer@from',
             'from = { sh_bilateral85_partner = yes }','has_country_flag = sh_study_peer@from')
    contains(cases[159], 'any_system_within_border = { any_fleet_in_system = { is_in_sensor_range_of_country = root is_cloaked = no is_disabled = no',
             'is_ship_class = shipclass_constructor } is_owned_by = from')
    contains(gates['sh_study_partner'],'sh_open_science_peer = yes')
    contains(gates['sh_open_science_peer'],'sh_bilateral85_same = yes')
    contains(gates['sh_access_candidate'],'sh_bilateral85_same = yes')
    contains(fx['sh_enact'],'sh_bilateral85_bind = yes')
    contains(fx['sh_end_plan'],'sh_bilateral85_clear = yes')
    script = events+' '+folder(local/'scripted_effects')
    changes = [b for k,b,d in blocks(script) if k=='set_policy' and 'first_contact_protocol' in b]
    expect(len(changes)==2 and 'first_contact_attack_allowed' not in script,'Review first contact policy changes')
    for verb,mode in [('proactive','open'),('cautious','guard')]:
        contains(gates['sh_protocol_'+mode], 'sh_protocol_free = yes',
                 'can_set_policy = { policy = first_contact_protocol option = first_contact_'+verb+' }')
        contains(fx['sh_fc28_'+verb], 'sh_spend_contact = yes set_policy = { policy = first_contact_protocol option = first_contact_'+verb+' cooldown = yes }',
                 'id = sihaiwater.162 days = 90')
    print('First contact: project identity, attack, one-day recheck, two signatories, prior pact and two policy writes checked')


def check_inbox(game, local, events, callbacks):
    """Review the two local UI entries and the two stock decision side effects."""
    def top(text):
        return [(k,' '.join(b.split())) for k,b,d in blocks(text) if not d]

    decisions = top(folder(local/'decisions'))
    expect(sorted(k for k,_ in decisions)==['decision_sihai_inbox','decision_sihai_journal','decision_sihai_resync'],
           'Review manual decision list')
    for key,body in decisions:
        if key=='decision_sihai_resync':
            gate = ('is_scope_type = planet exists = from exists = owner is_capital = yes is_controlled_by = owner '
                    'owner = { is_same_value = from is_multiplayer = no is_country_type = default is_ai = no ')
            rest = 'NOT = { has_country_flag = sh_resync45_rest } '
            expect(body == ('owned_planets_only = yes icon = decision_resources potential = { '+gate+'} } '
                        'allow = { custom_tooltip = { fail_text = SIHAI_RESYNC_COOLDOWN owner = { '+rest+'} } } '
                        'effect = { hidden_effect = { if = { limit = { '+gate+rest+'} } owner = { '
                        'set_timed_country_flag = { flag = sh_resync45_rest days = 60 } '
                        'if = { limit = { has_global_flag = sh_runtime40_ready } country_event = { id = sihaiwater.551 } } '
                        'else = { create_message = { type = SIHAI_START localization = SIHAI_RUNTIME_REQUIRED days = 30 target = from } } '
                        '} } } } ai_weight = { weight = 0 }'), 'Review local status decision: '+body)
            continue
        journal = key == 'decision_sihai_journal'
        extra = 'owner = { sh_journal39_available = yes } ' if journal else ''
        number = '560' if journal else '420'
        expect(body == ('owned_planets_only = yes icon = decision_resources '
                        'potential = { has_global_flag = sh_runtime40_ready sh_inbox28_capital = yes '+extra+'} '
                        'allow = { has_global_flag = sh_runtime40_ready custom_tooltip = { fail_text = SIHAI_INBOX_BLOCKED sh_inbox28_safe = yes } } '
                        'effect = { hidden_effect = { if = { limit = { has_global_flag = sh_runtime40_ready '
                        'sh_inbox28_capital = yes sh_inbox28_safe = yes '+extra+'} '
                        'owner = { country_event = { id = sihaiwater.'+number+' } } } } } ai_weight = { weight = 0 }'),
               'Review manual decision cost, scope and effect '+key)
    expect((game/'gfx/interface/icons/decisions/decision_resources.dds').is_file(),
           'Missing stock decision icon')
    hooks = [v for k,v in top(folder(game/'common'/'on_actions')) if k == 'on_decision_enacted']
    expect(hooks == ['events = { focus.110 timeline.59 }'], 'Review vanilla decision callbacks')
    for file, event, marker in [('focus_events_1','focus.110','planetary_decision_enacted'),
                                ('timeline_events','timeline.59','shattered_ring_repaired_ring')]:
        stock = top(TEXT.sub(' ',read(game/'events'/(file+'.txt'))))
        relevant = [v for k,v in stock if k=='carrier_event' and 'id = '+event+' ' in v]
        expect(len(relevant)==1 and ('NOT = { has_country_flag = '+marker+' }') in relevant[0]
               and ('set_country_flag = '+marker) in relevant[0], 'Review vanilla decision effect '+event)
        if event == 'timeline.59':
            expect('has_origin = origin_shattered_ring' in relevant[0] and
                   'is_planet_class = pc_shattered_ring_habitable' in relevant[0],
                   'Review vanilla ringworld timeline entry')
    triggers = dict(top(folder(local/'scripted_triggers')))
    excluded = (238,303,304,305,311,313,408,420,560,442,451,514,13002)
    expect(any(k == 'country_event' and b.startswith('id = sihaiwater.13002 ')
               and 'sh_border130_free = yes sh_border130_live = yes' in b
               for k,b in top(events)), 'Review new border letter and inbox gate')
    expect(triggers['sh_player28']=='has_global_flag = sh_runtime40_ready is_multiplayer = no is_country_type = default is_ai = no'
           and triggers['sh_inbox28_capital'] == (
               'is_scope_type = planet exists = from exists = owner is_capital = yes is_controlled_by = owner '
               'owner = { is_same_value = from sh_player28 = yes NOR = { ' +
               ' '.join('has_active_event = { sihaiwater.'+str(n)+' }'
                        for n in excluded) + ' } }')
           and triggers['sh_inbox28_safe'] == (
               'exists = owner owner = { has_country_flag = planetary_decision_enacted } '
               'NOT = { AND = { is_planet_class = pc_shattered_ring_habitable owner = { '
               'has_origin = origin_shattered_ring NOT = { has_country_flag = shattered_ring_repaired_ring } } } }'),
           'Review ownership, first decision, ringworld and active letters')
    source = ' '.join((events,callbacks,folder(local/'scripted_effects')))
    expect(source.count('sihaiwater.420') == 1, 'Review new entry to player settings')
    panels = [b for k,b in top(events) if k=='country_event' and 'id = sihaiwater.420 ' in b]
    prefix = ('id = sihaiwater.420 title = decision_sihai_inbox desc = SIHAI_INBOX_TEXT '
              'picture = GFX_evt_diplomatic_visit is_triggered_only = yes trigger = { has_global_flag = sh_runtime40_ready sh_player28 = yes } '
              'abort_trigger = { OR = { NOT = { has_global_flag = sh_runtime40_ready } AND = { sh_player28 = no } } } option = { name = SIHAI_INBOX_CLOSE default_hide_option = yes }')
    for name in ('route','trade','kin','dispatch','aid'):
        flag = 'sh_'+name+'28_quiet'
        expect('set_country_flag = '+flag in events, 'Review mute option '+name)
        prefix += (' option = { name = SIHAI_INBOX_'+name.upper()+' trigger = { has_country_flag = '+flag+
                   ' } hidden_effect = { if = { limit = { has_global_flag = sh_runtime40_ready } if = { limit = { sh_player28 = yes has_country_flag = '+flag+
                   ' } remove_country_flag = '+flag+' } } } }')
    expect(panels == [prefix], 'Review settings options and side effects')
    print(f'Player inbox: owner, two stock decision callbacks, {len(excluded)} exclusions, neutral close, five opt-ins checked')


def check_relief_contract(base, docs, commands):
    """Check the exact optional Nomads contract and its two native receipts."""
    stock = folder(base/'missions'/'missions')
    matches = [b for k,b,d in blocks(stock) if not d and k=='contract_join_war']
    expect(len(matches)==1, 'Missing or repeated Join Wars contract')
    contract = ' '.join(matches[0].split())
    expect('NOT = { any_country = { is_at_war_with = fromfrom OR = { has_non_aggression_pact = root '
           'has_defensive_pact = root' in contract,
           'Review which known pacts with an enemy prevent acceptance of Join Wars')
    expect(re.search(r'\bcost = 10000\b',contract) and all(s in contract for s in (
        'time_to_accept = @contract_time_base',
        'on_issue = { set_timed_country_flag = { flag = join_war_contract_active days = @contract_time_base }',
        'join_war_on_side = { war = prev side = event_target:join_war_contract_issuer }',
        'set_country_flag = hired_nomad_merc@root')),
        'Review native Join Wars price, issuer flag, operator and war side')
    variables = folder(base/'scripted_variables')
    expect(re.findall(r'@contract_time_base\s*=\s*(\w+)',variables)==['1800'],
           'Review the contract acceptance deadline')
    issue = re.compile(r'\bissue_contract\s*=\s*\{\s*contract\s*=\s*contract_join_war\s+'
                       r'location\s*=\s*capital_scope\s+target\s*=\s*event_target:sh151_nomad\s*\}')
    opinion = re.compile(r'\bopinion_level\s*=\s*\{\s*who\s*=\s*prev\s+level\s*>=\s*neutral\s*\}')
    expect('issue_contract - Adds the specified contract' in read(docs/'effects.log')
           and '<target = this>' in read(docs/'effects.log')
           and 'opinion_level = { who = <target> level >= neutral }' in read(docs/'triggers.log')
           and len(issue.findall(commands))==1 and len(re.findall(r'\bissue_contract\s*=',commands))==1
           and len(opinion.findall(commands))==1, 'Review directed contract or issuer opinion arguments')
    return opinion.sub('opinion_level = { }',issue.sub('issue_contract = { }',commands))


def check_agreement_clauses(base, docs, definitions, commands):
    """Validate term/value pairs in their owning triggers before stripping nested fields."""
    signature = read(docs/'triggers.log')
    expect('has_term_value = { term = <term> value = <term_value> }\nSupported Scopes: agreement' in signature
           and 'any_agreement = { <triggers> }\nSupported Scopes: country no_scope' in signature,
           'Review the agreement scope and term signature')
    clause = re.compile(r'\bhas_term_value\s*=\s*\{\s*term\s*=\s*(\w+)\s+value\s*=\s*(\w+)\s*\}')
    defence = [('joins_subject_wars', 'joins_subject_wars_defensive'),
               ('joins_subject_wars', 'joins_subject_wars_all')]
    diplomacy = ('subject_diplomacy', 'subject_can_do_diplomacy')
    requests = {
        'autonomy': [('subject_integration', 'subject_can_not_be_integrated')],
        'ballot': [diplomacy],
        'market': [diplomacy, ('subject_diplomacy', 'subject_can_do_diplomacy_but_not_vote')],
        'survey': [('subject_sensors', 'subject_gets_sensors')],
    }
    expect(sorted(clause.findall(definitions.get('sh_subject78_defence', ''))) == sorted(defence),
           'Review subject defence clauses')
    agreements = [body for key,body,_ in blocks(definitions.get('sh_ratify80_evidence',''))
                  if key == 'any_agreement']
    expect(len(agreements) == 1, 'Review the agreement scope of petition evidence')
    branches = [body for key,body,_ in blocks(agreements[0]) if key == 'AND']
    for name, pairs in requests.items():
        cases = [body for body in branches if re.search(r'\bhas_agreement_flag\s*=\s*shv80_ask_'+name+r'\b',body)]
        expect(len(cases) == 1 and sorted(clause.findall(cases[0])) == sorted(pairs),
               'Review agreement evidence for petition: ' + name)
    mandate = definitions['sh201_mandate']
    current=[body for key,body,_ in blocks(mandate) if key=='any_agreement']
    expect(len(current)==1 and 'owner = { is_same_value = prevprev.overlord }' in current[0]
           and 'target = { is_same_value = prevprev }' in current[0]
           and 'limit = { is_subject = yes exists = overlord }' in mandate
           and 'limit = { has_country_flag = sh_w30_committed } NOT = { has_country_flag = sh201_independent } '
               'overlord = { prev = { has_country_flag = sh_w134_liege@prev } }' in mandate
           and 'else = { is_subject = no OR = { NOT = { has_country_flag = sh_w30_committed } '
               'has_country_flag = sh201_independent } }' in mandate
           and sorted(clause.findall(current[0]))==sorted(requests['market']),
           'Review approval status, original overlord and own diplomacy terms in claimant scope')
    expect('has_claim = from.defender' in definitions['sh_w134_subject_principal']
           and 'sh201_mandate = yes' in definitions['sh_w81_authorized'],
           'Review the mandate before attributing a war to the original attacker')
    muster = definitions['sh_arm43_funds']
    expect('is_same_value = root sh201_mandate = yes any_neighbor_country =' in muster
           and 'NOR = { has_country_flag = sh_w30_hold has_country_flag = sh_arm43_ready }' in muster
           and 'has_country_flag = sh_w30_ship' in muster
           and 'has_country_flag = sh_w30_committed' in muster
           and 'has_overlord = root.overlord' in muster,
           'Review subject-only muster, rights, target exclusions and original overlord')
    reserved = definitions['sh151_review_rights']
    expect('is_same_value = root sh201_mandate = yes' in reserved
           and 'has_country_flag = sh151_review_liege@root.overlord' in reserved
           and 'has_overlord = root.overlord' in reserved,
           'Review the pending purchase against the original overlord and current diplomacy rights')
    expected = defence + [pair for pairs in requests.values() for pair in pairs] + requests['market']
    expect(sorted(clause.findall(commands)) == sorted(expected)
           and len(re.findall(r'\bhas_term_value\s*=', commands)) == len(expected),
           'Unreviewed or malformed agreement clause')
    terms = {k:b for k,b,d in blocks(folder(base/'agreement_terms')) if not d}
    values = {k:b for k,b,d in blocks(folder(base/'agreement_term_values')) if not d}
    for term, value in sorted(set(expected)):
        expect(re.search(r'\bterm_type\s*=\s*discrete\b', terms.get(term,''))
               and re.search(r'\bterm\s*=\s*'+term+r'\b', values.get(value,'')),
               'Missing or mismatched vanilla agreement term: ' + term + ' / ' + value)
    return clause.sub('has_term_value = { }', commands)


def check_claim_war(base, docs, rules, commands):
    """One mandatory conquest gate and its log-only negative diagnostic."""
    signature = re.search(
        r'(?m)^can_declare_war\s*=\s*\{\s*target = <target country>\s+'
        r'attacker_war_goal = <war goal>\s*\}\s*^Supported Scopes: ([^\r\n]+)',
        read(docs/'triggers.log'))
    expect(signature and 'country' in signature[1].split()
           and 'wg_conquest' in HEADER.findall(folder(base/'war_goals')),
           'Check claim war eligibility signature')
    goal = 'target = prev attacker_war_goal = wg_conquest'
    test = 'can_declare_war = { '+goal+' }'
    expect(commands.count(test) == 2 and len(re.findall(r'\bcan_declare_war\s*=', commands)) == 2
           and not re.search(r'\bdeclare_war\s*=', commands),
           'Unexpected war declaration or conquest eligibility check')

    def children(body, key):
        return [' '.join(b.split()) for k,b,d in blocks(body) if not d and k == key]

    # A nested OR or NOT must not turn the mandatory rights check into an option.
    gates = [g for actor in children(rules['sh_w30_contact'], 'root')
             if 'has_claim = prev' in actor for g in children(actor, 'can_declare_war')]
    expect(gates == [goal], 'Require conquest rights in the claimant country')
    # TEXT strips the quoted log string. No action may share the denial branch.
    reports = [branch for pool in children(rules['sh_w130_prepare'], 'every_neighbor_country')
               for actor in children(pool, 'root') for branch in children(actor, 'else_if')
               if 'can_declare_war' in branch]
    expect(reports == ['limit = { NOT = { '+test+' } } log =']
           and 'if = { limit = { NOT = { has_country_flag = sh_w130_drawn } } sh_w130_prepare = yes }'
           in rules['sh_w30_plan'], 'Keep the empty muster diagnostic separate from authorization')
    return commands.replace(test, 'can_declare_war = { target = prev }')


def check(game, docs):
    base = game / 'common'
    local = ROOT / 'common'
    source = '\n'.join(folder(local / sub) for sub in ('scripted_effects','scripted_triggers','ai_budget'))
    events = folder(ROOT / 'events')
    source += '\n' + events
    callbacks = folder(local / 'on_actions')
    hooks = {key for key, _, level in blocks(callbacks) if not level}
    declared = set(re.findall(r'(?m)^\s*(on_\w+)\s*=\s*\{', folder(base / 'on_actions')))
    expect(hooks and hooks <= declared, 'Unknown callbacks: ' + str(sorted(hooks-declared)))
    ids = {event: scope for scope, event in EVENT.findall(events)}
    links = [(key, name) for key, body, level in blocks(callbacks) if not level
             for name in re.findall(r'\bsihaiwater\.\d+\b', body)]
    expect(len(links) == len(set(links)), 'Repeated event within a callback')
    expect(all(name in ids for _, name in links), 'Callback references an absent event')
    for key, (number, scope) in ENTRY.items():
        name = 'sihaiwater.' + str(number)
        expect((key, name) in links and ids[name] == scope + '_event', 'Review ' + key + ' -> ' + name)
    expect([k for k,n in links if n=='sihaiwater.8022']==['on_operation_finished']
           and ids['sihaiwater.8022']=='espionage_operation_event','Only completed operations can trigger targeted checks')
    print('Callback names:',len(hooks),'links:',len(links),'reviewed root declarations:',len(ENTRY))

    # Match lower-case simple names only. Excludes parameter templates and
    # chained scopes. Entries on the left of comparisons need a known name.
    # Event option field, verified separately from effects and triggers.
    # Check for the stock syntax without relying on undocumented timeout behaviour.
    stock = TEXT.sub(' ',read(game / 'events' / 'astral_planes_events.txt'))
    expect(any(key == 'option' and re.search(r'\bdefault_hide_option\s*=\s*yes\b', body)
               for key,body,_ in blocks(stock)), 'Review stock event option field')
    population = read(docs/'triggers.log')
    expect(re.search(r'^pop_amount_percentage = \{\s*percentage\s*>',population,re.M)
           and re.search(r'\bpop_amount_percentage\s*=\s*\{\s*percentage\s*>',read(base/'achievements.txt')),
           'Review population share syntax')
    stock = TEXT.sub(' ', read(game/'events'/'forceofwill_events.txt'))
    letters = [b for k,b,d in blocks(stock) if not d and k == 'country_event'
               and re.search(r'\bid\s*=\s*forceofwill\.7200\b', b)]
    expect(len(letters)==1 and {'abort_trigger','abort_effect'} <=
           {k for k,_,d in blocks(letters[0]) if not d}, 'Review stock letter withdrawal')
    expect(re.search(r'\bEVENT_AUTOSELECT_MONTHS\s*=\s*9\b',folder(base/'defines')),
           'Review event auto-selection period')
    placement = 'set_location = root.capital_scope.star'
    expect('create_random_fleet = { size = $SIZE$ can_overflow = no effect = { '+placement+' if = {' in ' '.join(source.split()), 'Only a newly created reserve fleet can be placed at the capital')
    fleet_source = source.replace(placement, '', 1)
    # A single same-system join is the only exception. The stock AI
    # retains movement, steering, combat and authority to change orders.
    join='from = { queue_actions = { merge_fleet = { target = prev } } }'
    expect(fleet_source.count(join)==1 and 'merge_fleet_order' in read(docs/'triggers.log')
           and not re.search(r'\b(?:queue_actions|merge_fleet|move_to|clear_orders|clear_fleet_actions|auto_follow_fleet|auto_move_to_planet|set_location|set_fleet_stance)\s*=',
                             fleet_source.replace(join,'',1)),
           'Unexpected fleet command outside the verified singleton join')
    known = {'default_hide_option','percentage','abort_trigger','abort_effect','merge_fleet'}
    native = {k:' '.join(b.split()) for k,b,d in blocks(folder(base/'ai_budget')) if not d}
    finance = {k:' '.join(b.split()) for k,b,d in blocks(source) if not d}
    gate = native['influence_expenditure_operations']
    expect('potential = { has_resource = { type = influence amount > 250 } any_spynetwork = { '
           'owner = { is_same_value = root } is_spynetwork_level >= 20 } }' in gate,
           'Review stock operation budget')
    for budget in (gate,finance['sihai_inquiry_reserve']):
        expect('resource = influence type = expenditure category = operations' in budget,
               'Review operation category')
    envelope = finance['sh_inquiry_envelope']
    gate_local = finance['sh_grant28_native'].replace('$SELF$', 'root')
    expect('potential = { '+gate_local+' }' in gate, 'Review stock eligibility copy')
    extra = finance['sh_grant28_extra']
    route = finance['sh_grant28_route']
    expect('NOT = { sh_grant28_native = { SELF = root } } sh_grant28_extra = { SELF = root }' in envelope
           and 'owner = { is_same_value = root } is_spynetwork_level >= 10 sh_ready_operation = yes' in envelope
           and 'has_country_flag = sh_field sh_inquiry_finance = yes' in extra
           and 'NOR = { sh_joint_alert = yes' in extra
           and 'any_spynetwork = { owner = { is_same_value = $SELF$ } exists = leader NOT = { AND = { '
               'exists = target owner = { has_country_flag = sh_case@prev.target } } } }' in extra
           and 'owner = { OR = { sh_grant28_native = { SELF = $SELF$ } AND = { prev = { '
               'is_spynetwork_level >= 10 } sh_grant28_extra = { SELF = $SELF$ } } } }' in route,
           'Review investigation allocation and other staffed network veto')
    print('Stock country event withdrawal, auto-selection and operation budget gates checked')
    for name in ('effects', 'triggers', 'scopes'):
        known.update(re.findall(r'(?m)^(\w+) - ', read(docs / (name + '.log'))))
    for sub in ('scripted_effects','scripted_triggers'):
        known.update(HEADER.findall(folder(base / sub)))
        known.update(HEADER.findall(folder(local / sub)))
    known.update(HEADER.findall(folder(local / 'ai_budget')))
    defines = folder(local/'defines')
    base_ai = [b for k,b,d in blocks(folder(base/'defines')) if k=='NAI' and d==0]
    expect(" ".join(defines.split()) == "NAI = { FLEET_SUPERIORITY_FACTOR = 1.8 VOIDWORMS_MAXIMUM_POPS_TO_KILL_CIVILIAN = 300 }"
           and len(base_ai)==1
           and re.search(r"\bFLEET_SUPERIORITY_FACTOR\s*=\s*1\.5\b",base_ai[0])
           and re.search(r"\bVOIDWORMS_MAXIMUM_POPS_TO_KILL\s*=\s*300\b",base_ai[0])
           and re.search(r"\bVOIDWORMS_MAXIMUM_POPS_TO_KILL_CIVILIAN\s*=\s*100\b",base_ai[0]),
           'Review fleet split threshold and civilian Voidworm limit against stock NAI')
    # The arithmetic fields below are not independent commands.
    forecast = r"check_variable_arithmetic\s*=\s*\{\s*which = value:sh_net46\|GOOD\|\$GOOD\$\|\s+multiply = \$MONTHS\$\s+add = value:sh_stock46\|GOOD\|\$GOOD\$\|\s+value <= 0\s*\}"
    expect(len(re.findall(forecast, source)) == 1 and 'add/subtract/multiply/divide/modulo' in read(docs/'triggers.log'), 'Review monthly depletion arithmetic')
    commands = re.sub(forecast, 'check_variable_arithmetic = { }', source)
    # Keep arithmetic operators scoped to the three naval checks.
    for rule in (r'which = trigger:max_naval_capacity\s+subtract = trigger:used_naval_capacity_integer\s+value >= \$SIZE\$',
                 r'which = value:sh_refit68_titan_load\s+add = \$SIZE\$\s+value <= value:sh_refit68_titan_limit',
                 r'which = trigger:fleet_size\s+add = from\.trigger:fleet_size\s+value <= root\.trigger:command_limit'):
        commands,hits=re.subn(r'check_variable_arithmetic\s*=\s*\{\s*'+rule+r'\s*\}',
                              'check_variable_arithmetic = { }', commands)
        expect(hits==1,'Review conditional fleet capacity arithmetic')
    # Only proposal identifiers and the one saved quarter slot may use
    # random-value parameters. Keep the effect name for the spelling check.
    signature = re.search(
        r'(?m)^set_variable_to_random_value = \{ which = <some_variable> min = -100 '
        r'max = 100 rounded = yes/no \}\s*^Supported Scopes: ([^\r\n]+)',
        read(docs/'effects.log'))
    expect(signature and 'country' in signature[1].split(),
           'Review documented random-value syntax and country scope')
    draw = re.compile(
        r'\bset_variable_to_random_value\s*=\s*\{\s*which\s*=\s*'
        r'(\w+)\s+min\s*=\s*(\S+)\s+max\s*=\s*(\S+)\s+rounded\s*=\s*yes\s*\}')
    draws = [('sh_ticket39_a','$MIN$','$MAX$')] + [('sh_ticket39_'+c,'100','999') for c in 'bcd']
    slot = [('sh_n71_slot','1','6')]
    expect(sorted(draw.findall(read(local/'scripted_effects'/'sihai_bridge.txt'))) == draws
           and draw.findall(read(ROOT/'events'/'sihai_national71.txt')) == slot,
           'Review country draws, bounds and scheduling')
    expect(sorted(draw.findall(commands)) == sorted(draws + slot)
           and len(re.findall(r'\bset_variable_to_random_value\s*=', commands)) == len(draws + slot),
           'Unexpected random-value draw or malformed ticket')
    commands = draw.sub('set_variable_to_random_value = { }', commands)
    assigned = re.compile(r'\bnum_pops_assigned_to_job\s*=\s*\{\s*pop_group\s*=\s*prev\s+value\s*(>=\s*50|>\s*0)\s*\}')
    expect(assigned.search(commands) and 'pop_group = <target> (if not specified, check total number)' in read(docs/'triggers.log'),
           'Review per-group workforce assignment')
    commands = assigned.sub(r'num_pops_assigned_to_job = { value \1 }',commands)
    commands = check_claim_war(base, docs, finance, commands)
    commands = check_agreement_clauses(base, docs, finance, commands)
    commands = check_relief_contract(base, docs, commands)
    # These are fields of one validated trigger and one ordered iterator.
    # Never whitelist them as free-standing engine commands.
    side = re.compile(r'\bis_war_participant\s*=\s*\{\s*war\s*=\s*from\s+side\s*=\s*defenders\s*\}')
    expect('war = <target> side = attackers/defenders/<target>' in read(docs/'triggers.log')
           and side.search(finance['sh_w134_subject_principal']) and len(side.findall(commands))==1,
           'Review original war identity on the defending side')
    commands = side.sub('is_war_participant = { }',commands)
    ranking = re.compile(r'\bposition\s*=\s*0\s+order_by\s*=\s*value:count_owned_pop_job_type\|JOB_TYPE\|miner\|')
    expect('ordered_owned_colony - ' in read(docs/'effects.log')
           and 'order_by = value:count_owned_pop_job_type|JOB_TYPE|$JOB$|' in
               read(base/'scripted_effects'/'forceofwill_scripted_effects.txt')
           and re.search(r'\bcount_owned_pop_job_type\s*=\s*\{[^}]*trigger\s*=\s*num_assigned_jobs',
                         read(base/'script_values'/'09_script_values_forceofwill.txt'))
           and len(ranking.findall(commands))==1 and
           ranking.search(read(local/'scripted_effects'/'sihai_mine134.txt')),
           'Review one ranked mine, job and population source')
    commands = ranking.sub('',commands)
    # Only the narrowly scoped, vanilla single-treaty form is used.
    migration = re.compile(r'clear_relations\s*=\s*\{\s*target\s*=\s*from\s+relations\s*=\s*\{\s*migration_access\s*\}\s*\}')
    stock = read(base/'scripted_effects'/'first_contact_dlc_effects.txt')
    expect(len(migration.findall(commands))==1 and len(re.findall(r'\bclear_relations\s*=',commands))==1
           and migration.search(stock.replace('target = root','target = from'))
           and 'clear_relations - Clears relations between scoped and target countries' in read(docs/'effects.log')
           and ('on_sign_migration_pact','sihaiwater.7020') in links,
           'Review treaty termination range and vanilla callback')
    commands = migration.sub('clear_relations = { target = from }',commands)
    expect(ids.get('sihaiwater.550') == 'event' and ('on_single_player_save_game_load','sihaiwater.550') in links,
           'Single-player restore must have no country ROOT')
    commands = re.sub(r'(?m)^event\s*=\s*\{\s*id\s*=\s*sihaiwater\.550\b','{ id = sihaiwater.550',commands)
    # Whitelist only the verified arguments inside the two exact payouts.
    grants = ' '.join(read(ROOT/'events/sihai_frontier119.txt').split())
    expect('add_resource - Adds specific resource to the stockpile for the country scope' in read(docs/'effects.log')
           and {'minerals','energy'} <= set(HEADER.findall(folder(base/'strategic_resources')))
           and grants.count('add_resource =')==2, 'Check AI settlement grants')
    for hook,num in [('on_colonization_started',1190),('on_colonized',1191),('on_colony_conquer',1192),
                     ('on_colony_transfer',1194),('on_colony_ownerless',1194),('on_colony_destroyed',1195)]:
        expect((hook,'sihaiwater.'+str(num)) in links, 'Missing frontier callback '+hook)
    for amount,guard in ((150,'sh119_landing@owner'),(200,'sh119_rebuild@from')):
        payment='owner = { add_resource = { minerals = '+str(amount)+' energy = 100 } }'
        expect(guard in grants and grants.count(payment)==1 and commands.count(payment)==1,
               'Review AI settlement receipt '+guard)
        commands=commands.replace(payment,'owner = { add_resource = { } }')
    expect('days = 360 scopes = { from = owner }' in grants and
           grants.count('owner = { sh_028_active = yes is_nomadic = no }')==4 and
           'is_controlled_by = owner is_occupied_flag = no' in grants and
           'is_ai = yes' in finance['sh_active'], 'Check ownership and AI-only settlement')
    # Validate new effect fields only in their approved command forms.
    for fragment in (
        'add_resource = { alloys = 100 mult = sh_fund121_pool }',
        'add_resource = { alloys = -200 }','add_resource = { alloys = 200 }',
        'set_subject_of = { who = root preset = preset_vassal }',
        'tech_unlocked_ratio = { who = root ratio >= 0.4 }',
        'propose_resolution = { resolution = resolution_declare_crisis target = event_target:sh121_crisis }',
        'propose_resolution = { resolution = resolution_declare_crisis_empire target = event_target:sh121_crisis }',
    ):
        expect(commands.count(fragment)==1,'Check special command '+fragment)
        commands=commands.replace(fragment,fragment.split()[0]+' = { }')
    commands=re.sub(r'create_random_fleet\s*=\s*\{\s*size\s*=\s*\$SIZE\$\s*can_overflow\s*=\s*no\s*effect\s*=\s*\{','create_random_fleet = { {',commands)
    used = set(re.findall(r'(?<![.$\w:])([a-z_]\w*)\s*[=<>]',commands)) - FIELDS
    expect(not used-known, 'Review command spellings: ' + str(sorted(used-known)))
    print('Distinct simple command/definition names:',len(used))
    total = 0
    for sub, keywords in LITERAL.items():
        available = set(HEADER.findall(folder(base / sub)))
        keys = set(re.findall(r'\b(?:'+'|'.join(keywords)+r')\s*=\s*([a-z_]\w*)\b(?!\$)',source))
        expect(available and keys and keys <= available, 'Review ' + sub + ': ' + str(sorted(keys-available)))
        total += len(keys)
    print('Literal names across',len(LITERAL),'rule folders:',total)

    # Compare local filters to stock examples. Literal matches do not
    # verify pop scope traversal, build orders or designation persistence.
    mining = read(local/'scripted_triggers'/'sihai_extraction.txt')
    ceiling = re.search(r'\bAI_FREE_JOBS_DISTRICT_BUILD_CAP\s*=\s*(\d+)',folder(base/'defines'))
    expect(ceiling and re.search(r'\bfree_jobs\s*<=\s*'+ceiling[1]+r'\b',mining),
           'Review free-job cap for rural districts')
    capitals = {k:b for k,b,d in blocks(folder(base/'colony_types')) if not d}
    target = capitals['col_capital_extraction']
    for pattern in (r'\byears_passed\s*>\s*25\b',r'\bnum_owned_planets\s*>=\s*5\b'):
        expect(re.search(pattern,target) and re.search(pattern,mining),'Review capital restrictions')
    expect(re.search(r'\bmining\s*=\s*1\.5\b',target),'Review capital mining affinity')
    jobs = {k:b for k,b,d in blocks(read(base/'pop_jobs'/'02_specialist_jobs.txt')) if not d}
    for display in ('artificer','catalytic_technician'):
        expect(re.search(r'\bpossible\s*=\s*\{\s*always\s*=\s*no\b',TEXT.sub(' ',jobs[display]))
               and not re.search(r'\b(?:JOB|job|can_work_specific_job)\s*=\s*'+display+r'\b',source),
               'Review display-only job '+display)
    print('District vacancy cap:',ceiling[1],'capital age/size, mining affinity and two display-only jobs checked')
    check_encounters(game,local,events,links,docs)
    check_inbox(game,local,events,callbacks)
    check_economic_plans(base,local)
    check_extraction(base,local,docs)
    check_reports(base,local,events,links,ids,docs)
    check_naval(base,local,events,links,ids,docs)
    check_diplomacy(game,local,source,events,docs)
    check_security(base,local,source)
    check_agendas(base,source)
    print('Static names only. No engine load, live scope execution or effective behavior verified.')


def check_agendas(base,source):
    """Match requests and receipts to the actual 4.6.2 agenda records."""
    agendas = {k:b for k,b,d in blocks(folder(base/'council_agendas')) if d == 0}
    finish = set(HEADER.findall(folder(base / 'static_modifiers')))
    picks, records = (set(re.findall(r'\bsh_council28_'+verb+r'\s*=\s*\{\s*TOPIC\s*=\s*(\w+)\s*\}',source))
                      for verb in ('select','remember'))
    expected_topics = set(('chart_the_unknown superior_colonies departmental_efficiency inner_stability '
                           'military_buildup build_relations virtuality_optimized_network modularity_reshape_form '
                           'nanotech_unstoppable_swarm genetic_pursuit cloning_replication cybernetic_advantage '
                           'synthetic_yield cybernetic_advantage_assimilator mutation_divergence purity_perfection '
                           'psionic_supremacy_shroud').split())
    ethics=set('we_come_in_peace display_of_power open_arms strong_on_our_own give_and_take preserve_the_order a_higher_purpose progressive_growth'.split())
    expected_topics.update(ethics)
    expected_topics.update(t+'_forceofwill' for t in ethics)
    expected_topics.update('gestalt_boost_growth gestalt_boost_cognitive gestalt_boost_regulatory gestalt_boost_legion self_maintenance open_markets'.split())
    expect(picks == expected_topics == records, 'Agenda selection and cooldown lookup differ '+str((expected_topics^picks)|(expected_topics^records)))
    # The five non-Shroud-DLC variants do not use name + "_finish".
    variants = {('psionic_supremacy'+('' if key=='no_covenant' else '_'+key),
                 'psionic_supremacy_finish_'+key)
                for key in ('no_covenant','composer','instrument','eater','whisperers')}
    for verb in ('select','remember'):
        pairs = re.findall(r'\bsh_council63_'+verb+r'\s*=\s*\{\s*TOPIC\s*=\s*(\w+)\s+RESULT\s*=\s*(\w+)\s*\}',source)
        expect(set(pairs)==variants and len(pairs)==len(variants),'Psionic agenda and finish mapping mismatch')
    topics = {(k,k+'_finish') for k in picks} | variants
    for topic,result in topics:
        name = 'agenda_' + topic
        expect(name in agendas and 'agenda_'+result in finish
               and re.findall(r'\bfinish_modifier\s*=\s*(\w+)',agendas[name])==['agenda_'+result]
               and not re.search(r'\bagenda_cooldown\s*=',agendas[name]),
               'Unknown agenda, non-default cooldown or finish mismatch: ' + name)
    psi = {k for k,b,d in blocks(folder(base/'technology'))
           if d==0 and k.startswith('tech_') and re.search(r'\bcategory\s*=\s*\{\s*psionics\s*\}',b)
           and re.search(r'\barea\s*=\s*society\b',b)}
    rules = {k:b for k,b,d in blocks(source) if not d and k.startswith('sh_')}
    for topic,result in topics:
        if topic.startswith('psionic_supremacy'):
            expect('sh_council28_lock_'+topic in rules['sh_psi63_case']
                   and 'agenda_'+result in rules['sh_psi63_case'],
                   'Missing family-wide agenda restriction: '+topic)
    expect(psi and set(re.findall(r'\bis_researching_technology\s*=\s*(\w+)',rules['sh_psi63_research']))==psi,
           'Review current psionics research guard')
    society = [b for k,b,d in blocks(rules['sh_research_choice']) if d==1
               and re.search(r'\bAREA\s*=\s*society_research_policy\b',b)]
    expect(len(society)==4 and all(re.search(r'factor\s*=\s*0\s+sh_psi63_research\s*=\s*yes\b',b) for b in society)
           and any('research_policy_biology' in b and 'has_adopted_psionic_tradition' in b for b in society),
           'Review specialization during psionic research')
    print('Agenda topics with matching records and finish modifiers:',len(topics),'psionic technologies:',len(psi))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('game',type=Path)
    parser.add_argument('docs',type=Path,help='Existing script_documentation directory')
    args = parser.parse_args()
    check(args.game,args.docs)
