"""Read installed Stellaris definitions only. Never download, enable or edit a mod."""
from argparse import ArgumentParser
from collections import Counter
from itertools import combinations
from pathlib import Path
import re
from check_save_surface import blocks, code

STRATEGIES = 'common/ai_espionage/spynetworks'
POLICIES = 'common/ai_espionage/operations'
OPS = 'common/espionage_operation_types'
IDS = {'Base':'2994821528', 'EED':'2574175110', 'CCO':'3496262792'}


def top(body):
    for name, data, depth in blocks(body):
        if depth == 0 and name:
            yield name, data


def read(root, folder):
    result = {}
    for p in sorted((root/folder).glob('*.txt')):
        if p.is_symlink() or not p.resolve().is_relative_to(root.resolve()):
            raise ValueError('Unexpected script link')
        result[p.name] = list(top(code(p.read_bytes())))
    return result


def rows(files):
    return [pair for pairs in files.values() for pair in pairs]


def menu(entries):
    for strategy, body in entries:
        for key, actions in top(body):
            if key == 'operations':
                for action, rule in top(actions):
                    policy = re.search(r'\boperation_policy\s*=\s*(\w+)',rule)
                    yield strategy, action, policy[1] if policy else '<unresolved>'


def price(body):
    values=[]
    for expr in (r'\bcost\s*=\s*\{\s*influence', r'\bspy_power_cost'):
        found = re.findall(expr+r'\s*=\s*(\d+)\b(?!\.)', body)
        if len(found)!=1:
            return None
        values.append(int(found[0]))
    return values


def inventory(root):
    paths, keys, events = set(), set(), set()
    for folder in ('common','events'):
        for f in sorted((root/folder).rglob('*.txt')):
            if f.is_symlink() or not f.resolve().is_relative_to(root.resolve()):
                raise ValueError('Unexpected script link')
            rel=f.relative_to(root)
            paths.add(rel.as_posix())
            try:
                body=code(f.read_bytes())
            except UnicodeDecodeError:
                print('Skipped undecodable script keys',rel)
                continue
            for key, raw in top(body):
                if folder=='events':
                    ident=re.search(r'\bid\s*=\s*([\w.]+)', raw)
                    if key.endswith('_event') and ident:
                        events.add(ident[1])
                elif rel.parts[1]=='defines':
                    for leaf in re.findall(r'(?m)^\s*(\w+)\s*=',raw):
                        keys.add((rel.parent.as_posix(), key+'.'+leaf))
                elif rel.parts[1] not in ('on_actions','inline_scripts','scripted_variables','scripted_loc','special_projects'):
                    keys.add((rel.parent.as_posix(), key))
    return paths, keys, events


def check_watch_choice(core):
    """Apply full-window pauses to both inquiry draws, never direct defence."""
    source = code((core/'common/scripted_effects/sihai_warning166.txt').read_bytes())
    annual, = [body for key, body in top(source) if key == 'sh166_assess']
    triggers = code((core/'common/scripted_triggers/sihai_warning166.txt').read_bytes())
    window, = [' '.join(body.split()) for key, body in top(triggers) if key == 'sh189_window']
    lasting, funded, defence, known, draw = [' '.join(body.split()) for key, body, _ in blocks(annual)
                                             if key == 'random_neighbor_country']
    # sh114_context rejects these pairs, including sh_burned via sh_no_reentry.
    pauses = ' '.join(
        f'AND = {{ has_country_flag = {flag}@prev '
        f'timed_flag_days_left = {{ flag = {flag}@prev value > 384 }} }}'
        for flag in ('sh_cancel', 'sh_empty', 'sh_burned', 'sh79_defer', 'sh130_pause_fleet'))
    if (window != 'NOR = { '+pauses+' }' or any('sh189_window' in s for s in (lasting, funded, defence)) or
            'sh166_contact = yes sh166_danger = { DAYS = 1 }' not in funded or
            not known.startswith('limit = { sh166_contact = yes OR = { sh166_fleet = { DAYS = 0 } sh166_industry = yes } '
                                 'root = { sh189_window = yes } } sh166_bind = yes ') or
            'flag = sh166_watch days = 385' not in known):
        raise ValueError('Review the defence and inquiry selection windows')
    if not draw.startswith(
            'limit = { sh166_uncertain = yes root = { sh189_window = yes } } '
            'sh166_stamp = yes root = { set_timed_country_flag = { flag = sh166_watch days = 385 } '
            'set_timed_country_flag = { flag = sh166_watch@prev days = 385 } '
            'set_timed_country_flag = { flag = sh166_blind@prev days = 385 }'):
        raise ValueError('Review bilateral pauses and the missing-report WATCH lifetime')
    for selection, delay in ((known, 241), (draw, 120)):
        callback = 'country_event = { id = sihaiwater.16605 days = '+str(delay)+' scopes = { from = prev } }'
        if selection.count('id = sihaiwater.16605') != 1 or callback not in selection:
            raise ValueError('Each WATCH schedules its own one-shot comparison with the selected neighbour')


def check_muster(core, adapter):
    """Static scope and lifetime checks. No assumptions about live operation selection."""
    def section(root, filename, key):
        records = [body for name, body in top(code((root / filename).read_bytes())) if name == key]
        if len(records) != 1:
            raise ValueError('Missing or ambiguous '+key)
        return ' '.join(records[0].split())

    def expect(body, *patterns):
        for pattern in patterns:
            if pattern not in body:
                raise ValueError('Review muster/espionage contract: '+pattern)

    # The country holds the neighbour-specific flag. A cancelled pair
    # remains marked but cannot overlap the next annual commitment.
    plan = section(core, 'common/scripted_effects/sihai_plan.txt', 'sh_w30_plan')
    expect(plan, 'NOR = { has_country_flag = sh_w30_rest',
           'random_neighbor_country = { limit = { sh_w30_contact = yes }',
           'root = { random_list = {', 'limit = { sh_w30_ready = yes } sh_w98_commit = yes')
    commit = section(core, 'common/scripted_effects/sihai_plan.txt', 'sh_w98_commit')
    expect(plan,'sh_w98_commit = yes sh_mode30_enter = { CODE = 4 }')
    for flag, days in [('target@prev',350), ('window',350), ('committed',350), ('rest',730)]:
        expect(commit, f'set_timed_country_flag = {{ flag = sh_w30_{flag} days = {days} }}')
    active = section(core, 'common/scripted_triggers/sihai_plan.txt', 'sh_mode30_muster')
    cancel = section(core, 'common/scripted_effects/sihai_national71.txt', 'sh_w30_cancel')
    expect(active, 'check_variable = { which = sh_mode30 value = 4 }', 'sh_peace39_clear = yes sh201_mandate = yes')
    for flag in ('window','committed'):
        expect(active, 'has_country_flag = sh_w30_'+flag)
        expect(cancel, 'remove_country_flag = sh_w30_'+flag)

    def gate(name):
        return section(adapter, 'common/scripted_triggers/sihai_covert78.txt', 'sh78_'+name)

    expect(gate('pair'), 'exists = owner exists = target exists = leader')
    expect(gate('focus'), 'OR = { NOT = { has_country_flag = sh_w30_committed } sh201_mandate = no AND = { '
           'has_country_flag = sh_w30_window has_country_flag = sh_w30_target@$PEER$ '
           'has_claim = $PEER$ NOT = { has_truce = $PEER$ } } }')
    expect(gate('pair'), 'OR = { is_neighbor_of = prev.target has_rival = prev.target has_country_flag = sh_incoming_claim@prev.target } NOT = { has_overlord = prev.target } sh78_focus = { PEER = prev.target }')
    expect(gate('dispute'), 'sh88_hostile_reserve = yes is_subject = no is_neighbor_of = prev.target')
    expect(section(adapter,'common/scripted_triggers/sihai_partner79.txt','sh79_clear'),'is_subject = no')
    expect(section(adapter,'common/scripted_triggers/sihai_partner79.txt','sh79_interest'),
           'sh78_focus = { PEER = $PEER$ }')
    if 'shv91_' in commit or 'shv100_' in commit:
        raise ValueError('Military commitment must not manage subject proposals')
    expect(gate('live'), 'has_spynetwork_flag = sh78_nominated', 'sh78_pair = yes')
    expect(gate('objective'), 'sh_mode30_muster = yes has_country_flag = sh_w30_target@prev.target '
           'has_claim = prev.target NOR = { has_country_flag = sh_w30_hold has_truce = prev.target }')
    expect(gate('muster'), 'sh78_dispute = yes owner = { sh78_objective = yes',
           'NOT = { has_stale_intel = { who = prev.target intel = relative_fleet } }')
    expect(gate('tech'), 'sh78_dispute = yes owner = { has_intel = { who = prev.target',
           'OR = { has_country_flag = sh_aim31_lab has_valid_civic = civic_technocracy sh78_objective = yes }')
    for name in ('infiltrate','industry'):
        expect(gate(name), 'has_available_spy_power >= 50 sh78_muster = yes')
    expect(gate('funded'), 'sh_mode30_civil = yes sh_mode30_muster = yes AND = { has_country_flag = sh_mode30_valid '
           'check_variable = { which = sh_mode30 value = 0 } sh_task290_live = yes sh_d35_hold = no '
           'sh_mode30_inputs = no sh_peace39_clear = yes }')
    expect(gate('funded'), 'has_resource = { type = influence amount >= 20 }',
           'has_resource = { type = energy amount >= 400 }',
           'has_monthly_income = { resource = energy value >= 4 }',
           'sh_runway_short = no sh_deficit = no sh_mode30_alarm = no',
           'check_variable_arithmetic = { which = value:sh_stock46|GOOD|influence| '
           'value >= value:sh_operation_units|MODIFIER|operations_cost_mult|UNITS|20| }',
           'check_variable_arithmetic = { which = value:sh_net46|GOOD|energy| '
           'value >= value:sh_operation_units|MODIFIER|operations_upkeep_mult|UNITS|4| }')
    expect(section(adapter,'common/scripted_triggers/sihai_covert78.txt','sh88_hostile_reserve'),
           'has_resource = { type = influence amount >= 300 }',
           'has_resource = { type = energy amount >= 800 }',
           'has_monthly_income = { resource = energy value >= 12 }')
    expect(gate('dispute'), 'owner = { OR = { sh_task290_live = no sh_mode30_muster = yes } sh88_hostile_reserve = yes is_subject = no is_neighbor_of = prev.target NOT = { has_truce = prev.target }',
           'NOR = { has_non_aggression_pact = prev.target has_research_agreement = prev.target has_commercial_pact = prev.target }',
           'OR = { has_rival = prev.target has_country_flag = sh_incoming_claim@prev.target '
           'AND = { sh_attribution = { PEER = prev.target } NOT = { sh_disputed = { PEER = prev.target } } } }')
    expect(gate('envoy'), 'is_spynetwork_level >= 50 has_available_spy_power >= 26',
           'NOT = { has_spynetwork_flag = recently_discredited_envoy } sh78_dispute = yes',
           'target = { is_country_type = default is_galactic_community_member = yes }',
           'owner = { is_galactic_community_member = yes NOT = { has_truce = prev.target } '
           'OR = { has_country_flag = sh_aim31_exchange has_valid_civic = civic_shadow_council '
           'has_valid_civic = civic_cutthroat_politics AND = { has_valid_civic = civic_diplomatic_corps has_rival = prev.target } } }')
    expect(gate('probe'), 'OR = { NOT = { sh_trend_fresh = { PEER = prev.target INTEL = relative_fleet } } '
           'NOT = { sh_trend_fresh = { PEER = prev.target INTEL = diplomatic_pacts } } }')
    for who,body in [('$PEER$',section(adapter,'common/scripted_triggers/sihai_partner79.txt','sh79_interest'))]:
        expect(body,'OR = { NOT = { has_intel = { who = '+who+' intel = relative_fleet } } '
               'has_stale_intel = { who = '+who+' intel = relative_fleet } }')
    expect(gate('tech'),'NOT = { has_stale_intel = { who = prev.target intel = intel_tech_relative_power } }')
    border=section(core,'common/scripted_effects/sihai_attention.txt','sh_focus28_border')
    expect(border,'flag = sh_observing days = 80','id = sihaiwater.11 days = 60')
    check_watch_choice(core)
    hook=section(core,'common/on_actions/sihai.txt','on_yearly_pulse_country')
    expect(hook,'sihaiwater.10')
    partner_path='common/scripted_triggers/sihai_partner79.txt'
    question=section(adapter,partner_path,'sh93_border_question')
    expect(question, 'has_rival = $PEER$ NOR = { has_non_aggression_pact = $PEER$ '
           'has_commercial_pact = $PEER$ has_research_agreement = $PEER$ }')
    expect(question, 'has_country_flag = sh_watch79@$PEER$ OR = { has_valid_civic = civic_police_state',
           'has_country_flag = sh_incoming_claim@$PEER$ OR = { is_militarist = yes',
           'has_country_flag = sh_hurt28_invaded@$PEER$ has_country_flag = sh_repeated_claim@$PEER$')
    frontier=section(adapter,partner_path,'sh101_frontier')
    expect(frontier,'is_difficulty > 2 has_country_flag = sh_aim31_edge has_claim = $PEER$',
           'is_pacifist = no is_homicidal = no','has_non_aggression_pact = $PEER$',
           'has_research_agreement = $PEER$ has_commercial_pact = $PEER$',
           'has_country_flag = sh_hurt28_relief@$PEER$', 'has_country_flag = sh_skip32_edge',
           'is_militarist = yes','has_valid_civic = civic_shadow_council')
    if '$PEER$ = {' in frontier or 'relative_power' in frontier:
        raise ValueError('Frontier question must not consult the target or presume current power')
    interest=section(adapter,partner_path,'sh79_interest')
    expect(interest,'sh101_frontier = { PEER = $PEER$ } sh93_border_question = { PEER = $PEER$ }')
    expect(interest, 'has_communications = $PEER$ is_neighbor_of = $PEER$',
           'has_truce = $PEER$ has_defensive_pact = $PEER$ is_in_federation_with = $PEER$',
           'sh_disputed = { PEER = $PEER$ } sh_sensitive_link = { PEER = $PEER$ }',
           'is_democratic_authority = no is_pacifist = no NOT = { has_valid_civic = civic_parliamentary_system }',
           'sh93_border_question = { PEER = $PEER$ } AND = { NOR = { has_country_flag = sh_incoming_claim@$PEER$',
           'has_country_flag = sh_mask88_intent has_country_flag = sh_mask88_contact@$PEER$ '
           'sh_mask80_ready = yes $PEER$ = { sh_mask88_public = yes }')
    expect(section(adapter,partner_path,'sh93_pact_question'),
           'OR = { has_country_flag = sh_watch79@$PEER$ $PEER$ = { sh_028_active = yes } }')
    expect(interest,'NOT = { has_country_flag = sh130_pause_fleet@$PEER$ }')
    expect(section(adapter,partner_path,'sh79_same'),'sh79_interest = { PEER = $PEER$ }')
    expect(section(adapter,partner_path,'sh79_staffed'),
           'sh_probe28_station = yes is_running_espionage_operation = no '
           'is_spynetwork_level >= 10 has_available_spy_power >= 10 owner = {',
           'OR = { has_country_flag = sh_watch79@prev.target NOR = { has_country_flag = sh_incoming_claim@prev.target '
           'has_claim = prev.target has_rival = prev.target } } sh79_clear = yes sh79_interest = { PEER = prev.target }')
    expect(gate('pair'),'has_country_flag = sh_watch79@prev.target')
    expect(gate('funded'),'has_country_flag = sh_watch has_country_flag = sh_observing has_country_flag = sh_recall')
    spare = section(adapter, 'common/scripted_triggers/sihai_partner79.txt', 'sh79_post_spare')
    expect(spare, 'sh_dispatch_available = yes OR = { NOT = { any_active_first_contact = { always = yes } } '
           'count_envoy = { count >= 2 limit = { has_envoy_task = { task = none } has_envoy_cooldown = no } } }')
    strategy = section(adapter, STRATEGIES+'/sihai_partner79.txt', 'sh79_partner_inquiry')
    expect(strategy, 'AND = { has_country_flag = sh79_post sh79_post_spare = yes '
           'NOT = { any_envoy = { has_envoy_task = { task = spy_network target = prevprev } } }',
           'NOT = { exists = leader } owner = { has_country_flag = sh79_post sh79_post_spare = yes '
           'NOT = { any_envoy = { has_envoy_task = { task = spy_network target = prevprev.target } } }',
           'target = { is_same_value = prevprevprev } sh_probe28_station = yes')
    if re.findall(r'\boperation_\w+\s*=\s*\{',strategy) != ['operation_gather_information = {']:
        raise ValueError('Inquiry must never allow sabotage')
    print('Verified static muster mandate: owner -> nominated network target, pause, truce, cancellation and research exceptions.')


def check_inquiry_budget(game, core, adapter):
    """Check a single spending source and the adapter's opt-in override."""
    def load(root, path, name):
        bodies=[' '.join(raw.split()) for k,raw in top(code((root/path).read_bytes())) if k==name]
        if len(bodies)!=1:
            raise ValueError('Review inquiry definition: '+name)
        return bodies[0]

    stock=load(game,'common/ai_budget/04_influence_budget.txt','influence_expenditure_operations')
    native=load(core,'common/scripted_triggers/sihai_funding.txt','sh_grant28_native')
    if (native!='has_resource = { type = influence amount > 250 } any_spynetwork = { '
                'owner = { is_same_value = $SELF$ } is_spynetwork_level >= 20 }'
            or 'potential = { '+native.replace('$SELF$','root')+' }' not in stock):
        raise ValueError('Review native influence and network allocation thresholds')
    grants=[k for root in dict.fromkeys((core,adapter)) for k,b in rows(read(root,'common/ai_budget'))
            if re.search(r'\bcategory\s*=\s*operations\b',b)]
    if core==adapter:
        from prepare_influence268 import BUDGET, STOCK, revised
        if grants.count(BUDGET)!=1 or (core/STOCK).read_bytes()!=revised(game):
            raise ValueError('Unexpected change to native operations funding')
        grants.remove(BUDGET)
    grant=load(core,'common/ai_budget/sihai_funding.txt','sihai_inquiry_reserve')
    # Compare both desired amounts. A 20-point check with a 25-point
    # price must not leave the old 20-point request in either field.
    bands = ' '.join('modifier = { check_modifier_value = { modifier = operations_cost_mult value > '+v+
                     ' } add = 1 }' for v in ('0','0.05','0.10','0.15','0.20'))
    quote = ' '.join(key+' = { base = 20 '+bands+' }' for key in ('desired_min','desired_max'))
    if (grants!=['sihai_inquiry_reserve'] or
            'potential = { has_global_flag = sh_runtime40_ready '
            'OR = { AND = { sh_mode30_civil = yes sh_inquiry_envelope = yes } sh90_inquiry = yes } }' not in grant
            or not grant.endswith(quote)):
        raise ValueError('Review sole operations supplement')
    path='common/scripted_triggers/sihai_inquiry90.txt'
    if core!=adapter and load(core,path,'sh90_inquiry')!='always = no':
        raise ValueError('Unexpected standalone optional funding')
    extra=load(adapter,path,'sh90_inquiry')
    case=load(adapter,path,'sh90_case')
    # The standalone adapter lacks the collection's WATCH and pact menus.
    # The flattened version must not require a mutually exclusive nomination
    # for these two bids or let several staffed networks share one request.
    gate='OR = { has_country_flag = sh78_window has_country_flag = sh79_partner '
    conflict='any_spynetwork = { owner = { is_same_value = root } exists = leader sh90_case = no }'
    eligible='sh90_case = yes is_spynetwork_level >= 10 has_available_spy_power >= 10'
    if core==adapter or 'sh114_can_probe' in extra:
        gate+=('AND = { OR = { has_country_flag = sh166_watch has_country_flag = sh_aim31_edge } '
               'is_playable = yes is_galactic_emperor = no is_homicidal = no '
               'NOT = { has_ascension_perk = ap_become_the_crisis } } ')
        conflict='count_spynetwork = { count >= 2 limit = { owner = { is_same_value = root } exists = leader } }'
        eligible=('OR = { AND = { '+eligible+' } AND = { sh114_can_probe = yes OR = { sh166_blind_bid = yes '
                  'AND = { owner = { has_country_flag = sh_aim31_edge } sh211_pact_bid = yes } } } }')
    if not extra.startswith(gate+'} '):
        raise ValueError('Review direct investigation mandate and allocation guards')
    finance='common/scripted_triggers/sihai_funding.txt'
    if (load(core,finance,'sh_inquiry_payback') !=
            'is_difficulty > 3 has_resource = { type = influence amount > 200 } '
            'resource_income_compare = { resource = influence value >= 4 } '
            'resource_income_compare = { resource = energy value > 9 } NOT = { has_country_flag = sh_hazard } '
            'sh_inquiry_margin = { MONTHS = 5 }'
            or 'sh_inquiry_margin = { MONTHS = 7 }' not in load(adapter,path,'sh90_dual_repay')
            or load(core,finance,'sh_inquiry_finance') !=
            'OR = { has_resource = { type = influence amount > 250 } AND = { has_country_flag = sh_capacity '
            'sh_inquiry_payback = yes } }' or 'sh_capacity' in extra or 'is_spynetwork_level <' in extra):
        raise ValueError('Review independent inquiry mandates and shared repayment terms')
    for body,part in [
        (extra,'has_resource = { type = influence amount > 200 } '
               'sh78_funded = yes sh_d35_hold = no sh_mode30_inputs = no '
               'has_monthly_income = { resource = influence value > 0 } '
               'NOT = { sh_grant28_native = { SELF = root } }'),
        (extra,'NOR = { sh_joint_alert = yes has_country_flag = sh_hit_unknown '
               'has_country_flag = sh_observing has_country_flag = sh_gathering has_country_flag = sh_defend '
               +conflict+' } any_spynetwork = { owner = { is_same_value = root } '
               'OR = { owner = { OR = { has_resource = { type = influence amount > 250 } '
               'sh_inquiry_payback = yes } } sh90_dual_repay = yes } '+eligible+' }'),
        (case,'sh_probe28_station = yes is_running_espionage_operation = no OR = { '
              'AND = { has_spynetwork_flag = sh78_nominated has_spynetwork_flag = sh86_bid_probe '
              'owner = { has_country_flag = sh78_window has_country_flag = sh86_peer@prev.target } '
              'sh78_pair = yes sh78_probe = yes } owner = { has_country_flag = sh79_partner '
              'sh79_clear = yes sh79_same = { PEER = prev.target } } }')]:
        if part not in body:
            raise ValueError('Review optional investigation grant: '+part)
    print('Single operations supplement: staffed inquiry at 10+ only when native allocation unavailable.')


# Only the slots present in the merged peacetime menus can be biased.
_AGRO={'agro_empire','agro_federation_empire'}
_INDUSTRY=_AGRO|{'corp_empire','corp_federation_empire'}
BID_SLOTS={
    'tech': ('operation_steal_technology','spy_policy_steal_technology',
             _INDUSTRY|{'default_empire','federation_empire','diplo_empire','diplo_federation_empire'}),
    'muster': ('operation_sabotage_starbase','spy_policy_sabotage_starbase',_AGRO),
    'industry': ('operation_industrial_sabotage','war_or_rival',_INDUSTRY),
    'envoy': ('operation_discredit_envoy_ai','discredit_envoy_policy',{'agro_empire'}),
    'infiltrate': ('operation_infiltrate_fleet_command_ai','infiltrate_fleet_command_policy',{'agro_empire'}),
}



def check_operation_intel(policies, strategies):
    """Inspect final providers, including shared policies used during war."""
    absolute = re.compile(r'\b(?:fleet_power|num_fleets|num_ships|tech_unlocked_ratio|'
                          r'sabotage_empire_debuff|predator_operation_active)\b')
    for key,body in policies.items():
        if absolute.search(body):
            raise ValueError('Unexpected private target statistics in '+key)
        for kind,modifier,depth in blocks(body):
            if kind != 'modifier':
                continue
            rule=''.join(modifier.split())
            if 'add=-9999' in rule:
                continue
            intel = None
            if 'relative_power=' in rule:
                # Each comparison must have a fresh report in its own scope.
                category = re.search(r'category=(fleet|technology|all)value',rule)
                if not category:
                    raise ValueError('Unknown comparison in '+key)
                axis={'fleet':'relative_fleet','technology':'intel_tech_relative_power',
                      'all':'relative_power'}[category[1]]
                expected = 'owner={sh_trend_fresh={PEER=root.targetINTEL='+axis+'}relative_power={who=root.target'
                if expected not in rule or rule.count('relative_power=')!=1:
                    raise ValueError('Unguarded relative comparison in '+key)
            elif any(k in rule for k in ('num_owned_planets','planet_stability','planet_crime')):
                intel = 'intel_economy_colonies_full'
            elif 'target={is_subject=' in rule or 'target={is_at_war=' in rule:
                intel = 'diplomatic_pacts'
            elif 'target={is_friendly_to=root.owner' in rule:
                intel = 'opinion_breakdown'
            elif 'target={is_gestalt=' in rule:
                intel = 'ethics'
            if intel and not rule.startswith('owner={sh_trend_fresh={PEER=root.targetINTEL='+intel+'}}target={'):
                raise ValueError('Missing target observation '+intel+' in '+key)
    for key in ('sh118_infiltrate', 'infiltrate_fleet_command_policy'):
        policy=''.join(policies[key].split())
        if (not policy.startswith('weight={base=150') or
                any(term not in policy for term in ('category=fleetvalue<equivalent}}add=50',
                                                     'category=fleetvalue>equivalent}}add=-10',
                                                     'category=technologyvalue<equivalent}}add=5'))):
            raise ValueError('Review CCO public comparison scores '+key)
    for key in ('sh118_tech', 'spy_policy_steal_technology'):
        unknown='owner={has_communications=root.targetNOT={sh_trend_fresh={PEER=root.targetINTEL=intel_tech_relative_power}}}add=10'
        if unknown not in ''.join(policies[key].split()):
            raise ValueError('Missing unconfirmed technology score in '+key)
    seen=0
    for name,body in strategies:
        for section,data in top(body):
            if section!='network_weight':
                continue
            if 'has_crisis_level' in data:
                raise ValueError('Network score reads hidden crisis stage in '+name)
            if 'sihai_opinion_secret121_partner' in data:
                rule=''.join(data.split())
                expected=('owner={has_communications=root.targetOR={root.target={has_country_flag=declared_crisis}'
                          'has_opinion_modifier={who=root.targetmodifier=sihai_opinion_secret121_partner}'
                          'has_opinion_modifier={who=root.targetmodifier=sihai_opinion_secret121_alarm}}}')
                if expected not in rule:
                    raise ValueError('Review public crisis notice in '+name)
                seen+=1
    if seen!=12:
        raise ValueError('Review public crisis menu coverage')
    print('Verified fresh fleet, technology, power and colony scores, plus 12 public crisis filters.')


def check_final_menus(game, root, order):
    """Check the generated files in load order, including the stock fallback."""
    tables={k:{} for k in (STRATEGIES,POLICIES,OPS)}
    for provider in [game]+[root/descriptor[:-4] for descriptor in order]:
        for folder,table in tables.items():
            table.update(read(provider,folder))
    selected=list(menu(rows(tables[STRATEGIES])))
    for index,folder in enumerate((STRATEGIES,OPS,POLICIES)):
        counts=Counter(k for k,_ in rows(tables[folder]))
        invalid={row[index] for row in selected if counts[row[index]]!=1}
        if invalid:
            raise ValueError(f'Missing or ambiguous {folder}: {invalid}')
    pairs={(strategy,operation) for strategy,operation,_ in selected}
    if not selected or len(pairs)!=len(selected):
        raise ValueError('Empty or repeated operation in merged strategy menus')
    # Check the effective providers, after any other mod overrides.
    from prepare_inquiry95 import PEACE
    expected = {(name,'operation_gather_information') for group in PEACE.values() for name in group}
    if {(s,a) for s,a,p in selected if p=='sh106_gather'} != expected:
        raise ValueError('Review eight peacetime gather policy slots')
    peace = {name for name,_ in expected}
    if len(peace) != 8:
        raise ValueError('Review peacetime strategy coverage')
    indirect = set()
    for name in peace:
        raid = name in ('agro_empire', 'agro_federation_empire')
        indirect.add((name, 'operation_arm_privateers', 'sh109_raid' if raid else 'sh109_mask_raid'))
        indirect.add((name, 'operation_covert_fleet_support_ai',
                      'sh109_aid' if name == 'agro_empire' else 'sh109_mask_aid'))
    if {(s,a,p) for s,a,p in selected if p.startswith('sh109_')} != indirect:
        raise ValueError('Unexpected indirect intervention menu')
    policies = dict(rows(tables[POLICIES]))
    check_operation_intel(policies, rows(tables[STRATEGIES]))
    if {(s,a) for s,a,p in selected if p=='sh146_hire'}!={(s,'operation_acquire_asset') for s in peace}:
        raise ValueError('Review eight peacetime recruitment slots')
    old=''.join(policies['until_max_network_cap_policy'].split())
    fresh=''.join(policies['sh146_hire'].split())
    if (old!='weight={modifier={is_spynetwork_max_level<100weight=60}}' or
            not fresh.startswith(old[:-1]+'modifier={has_spynetwork_flag=sh146_vacancyis_spynetwork_max_level<100') or
            fresh.count('modifier=')!=2 or not fresh.endswith('factor=1.5}}') or
            'num_espionage_assets=0has_nemesis=yessh114_can_probe=yes' not in fresh or
            'is_spynetwork_level>=30has_available_spy_power>=30'
            'target={is_primitive=nois_wilderness_empire=no}' not in fresh):
        raise ValueError('Review recruitment capacity, budget or network conditions')

    if ('sh130_pause_' in fresh or fresh.count('factor=') != 1 or
            'has_resource={type=influenceamount>=45}has_resource={type=energyamount>=400}'
            'has_monthly_income={resource=energyvalue>=6}'
            'check_variable_arithmetic={which=value:sh_stock46|GOOD|influence|'
            'value>=value:sh_operation_units|MODIFIER|operations_cost_mult|UNITS|45|}'
            'check_variable_arithmetic={which=value:sh_net46|GOOD|energy|'
            'value>=value:sh_operation_units|MODIFIER|operations_upkeep_mult|UNITS|6|}' not in fresh or
            'NOR={has_country_flag=sh120_review@prev.targethas_country_flag=sh130_review_fleet@prev.target'
            'has_country_flag=sh130_review@prev.target}' not in fresh or
            'OR={AND={has_spynetwork_flag=sh222_humantarget={sh_player28=yes}}'
            'AND={NOT={has_spynetwork_flag=sh222_human}target={sh_active=yes}}}' not in fresh or
            'OR={AND={has_spynetwork_flag=sh222_fleetowner={NOT={sh_trend_fresh={PEER=prev.targetINTEL=relative_fleet}}}}'
            'AND={has_spynetwork_flag=sh222_termsowner={NOT={sh_trend_fresh={PEER=prev.targetINTEL=diplomatic_pacts}}}}}' not in fresh):
        raise ValueError('Paid recruitment must use the unanswered original question, not a gather cooldown')

    def direct(body):
        # A guard inside NOT, OR or another scope cannot authorize a score.
        while '{' in body:
            body, count = re.subn(r'\b[\w.]+\s*=\s*\{[^{}]*\}', ' ', body)
            if not count:
                raise ValueError('Unrecognized indirect policy structure')
        return body

    for key in ('sh109_mask_raid', 'sh109_mask_aid'):
        if re.search(r'\b(?:sh78_window|sh79_partner|sh_w30_committed|sh_watch|sh_observing|has_resource|has_monthly_income)\b', policies[key]):
            raise ValueError('Unrelated veto or duplicate cost in '+key)
        parts = list(top(policies[key]))
        if len(parts) != 1 or parts[0][0] != 'weight' or direct(policies[key]).strip():
            raise ValueError('Unexpected weight wrapper for '+key)
        score = parts[0][1]
        if not re.fullmatch(r'\s*base\s*=\s*0(?:\.0+)?\s*', direct(score)):
            raise ValueError('Missing zero baseline for '+key)
        positive = False
        for kind, modifier in top(score):
            if kind != 'modifier':
                raise ValueError('Unexpected scoring block for '+key)
            for field, value in re.findall(r'\b(weight|add)\s*=\s*([^\s{}]+)', direct(modifier)):
                if float(value) <= 0:
                    continue
                positive = True
                if not any(scope == 'owner' and all(re.search(pattern, direct(owner)) for pattern in (
                    r'\bsh_mask80_ready\s*=\s*yes\b', r'\bhas_communications\s*=\s*root\.target\b',
                    r'\bsh_deficit\s*=\s*no\b')) for scope,owner in top(modifier)):
                    raise ValueError('Unguarded positive '+field+' for '+key)
        if not positive:
            raise ValueError('Missing conditional positive weight for '+key)
    expected_bids={(s,a,'sh118_'+k) for k,(a,_,names) in BID_SLOTS.items() for s in names}
    special={'crisis_empire','emperor_empire','insurrectionist_empire'}
    expected_bids.update((s,'operation_steal_technology','sh118_tech') for s in special)
    if {(s,a) for s,a,p in selected if p=='sh_special_probe'} != {
            (s,'operation_gather_information') for s in special}:
        raise ValueError('Review three special inquiry slots')
    if {row for row in selected if row[2].startswith('sh118_')}!=expected_bids:
        raise ValueError('Unexpected live bid slot changes')
    for k,(_,policy,_) in BID_SLOTS.items():
        base=''.join(policies[policy].split())
        if k=='envoy':
            for condition,points in (('galactic_community_rank>=8','5'),
                                     ('is_galactic_community_member=no','100'),('is_subject=yes','6')):
                penalty='target={'+condition+'}factor=-'+points+'}'
                if base.count(penalty)!=1:
                    raise ValueError('Review CCO discredit target '+condition)
                base=base.replace(penalty,penalty.replace('factor=-','add=-'))
        live='modifier={has_spynetwork_flag=sh86_bid_'+k+'sh78_live=yessh78_'+k+'=yes'
        if k in ('industry', 'muster'):
            peer = 'root.target' if k == 'industry' else 'root.target.owner'
            if base!=('weight={base=0modifier={owner={OR={has_rival='+peer+
                      'is_at_war_with='+peer+'}}weight=20}}'):
                raise ValueError('Review accepted neutral and rival baselines '+k)
            extra=live+'add=20}'
        else:
            extra=live+'factor=2}'
        if k=='tech':
            extra=(live+'owner={sh_trend_fresh={PEER=root.targetINTEL=intel_tech_relative_power}'
                   'relative_power={who=root.targetcategory=technologyvalue>equivalent}}add=10}'+extra)
        if ''.join(policies['sh118_'+k].split())!=base[:-1]+extra+'}':
            raise ValueError('Changed upstream policy or missing live bid guards '+k)
    # A second nomination must neither veto gathering nor double-count a network.
    probe = 'has_spynetwork_flag=sh86_bid_probesh78_live=yessh78_probe=yes'
    retry = 'modifier={sh234_retry=yes'+probe+'factor=1.75}'
    if ''.join(policies['sh_special_probe'].split()) != (
            'weight={base=10modifier={'+probe+'factor=3}'+retry+'modifier={sh268_repeat=yesfactor=0.25}}'):
        raise ValueError('Review special inquiry live nomination and same-network repeat discount')
    partner = ('exists=ownerexists=targetowner={has_country_flag=sh79_partnerhas_country_flag=sh79_peer@prev.target}'
               'sh79_network=yesOR={sh_probe28_station=yesAND={NOT={exists=leader}'
               'owner={has_country_flag=sh79_postsh79_post_spare=yes'
               'NOT={any_envoy={has_envoy_task={task=spy_networktarget=prevprev.target}}}}}}')
    direct_net = ('sh114_context=yesis_running_espionage_operation=no'
                  'owner={sh_observer28_pair={PEER=prev.target}NOT={sh_probe62_pause={PEER=prev.target}}sh78_funded=yes}'
                  'OR={sh_probe28_station=yesAND={NOT={exists=leader}owner={sh79_clear=yessh79_post_spare=yes'
                  'NOT={any_envoy={has_envoy_task={task=spy_networktarget=prevprev.target}}}}}}')
    watch = 'sh166_verify=yes'+direct_net
    security = ('exists=ownerexists=targetowner={OR={sh_mask121_invader={PEER=prev.target}'
                'has_country_flag=sh_incoming_claim@prev.targethas_country_flag=sh_watch79@prev.target'
                'has_claim=prev.targethas_rival=prev.targetsh_attribution={PEER=prev.target}}'
                'NOR={has_country_flag=sh120_reserved@prev.targethas_country_flag=sh120_review@prev.target}}'
                'sh114_security=yes')
    strategies = dict(rows(tables[STRATEGIES]))
    if Counter(name for name,body in rows(tables[STRATEGIES])
               for _ in re.finditer(r'\bsh166_\w+',body)) != Counter({name: 2 for name in peace}):
        raise ValueError('Expected a WATCH bid and its fallback exclusion in each peaceful strategy only')
    for name in peace:
        network, = [body for key,body in top(strategies[name]) if key == 'network_weight']
        modifiers = [''.join(body.split()) for key,body in top(network)
                     if key == 'modifier' and re.search(
                         r'\b(?:sh86_bid_\w+|sh79_network|sh78_live|sh166_\w+|sh_mask121_invader)\b', body)]
        bids = ''.join('AND={has_spynetwork_flag=sh86_bid_'+k+'sh78_'+k+'=yes}'
                       for k,(_,_,names) in BID_SLOTS.items() if name in names)
        guard = 'exists=ownerexists=targetowner={NOT={is_in_federation_with=prev.target}}OR={'
        if modifiers != [
                guard+'AND={'+partner+'}AND={'+probe+'}AND={'+watch+'}}weight=10',
                guard+'AND={has_spynetwork_flag=sh78_nominatedsh78_live=yes'
                'NAND={has_spynetwork_flag=sh86_bid_probesh78_probe=yes}OR={'+bids+'}}'
                'AND={OR={AND={'+security+'}sh211_pact_interest=yes}sh166_verify=no'+direct_net+'}}weight=5']:
            raise ValueError('Review exclusive funded inquiry and fallback for '+name)
    gather = ''.join(policies['sh106_gather'].split())
    if gather != ('weight={base=10modifier={'+probe+'factor=4}'+retry+
                'modifier={exists=ownerexists=targetowner={has_country_flag=sh79_partnerhas_country_flag=sh79_peer@prev.target}'
                'sh79_network=yessh_probe28_station=yesis_spynetwork_level>=10has_available_spy_power>=10factor=4}'
                'modifier={sh166_blind_bid=yessh114_can_probe=yessh114_security=yesfactor=4}'
                'modifier={sh166_blind_bid=yessh114_can_probe=yessh114_security=nofactor=2.5}'
                'modifier={sh114_can_probe=yessh114_security=yessh166_blind_bid=nofactor=3}'
                'modifier={sh114_can_probe=yessh114_security=nosh166_blind_bid=nosh211_pact_bid=yesfactor=3}'
                'modifier={sh114_can_probe=yessh114_security=nosh114_market=yessh166_blind_bid=nosh211_pact_bid=nofactor=2}'
                'modifier={sh114_can_probe=yessh124_gap=yessh166_blind_bid=nosh211_pact_bid=nofactor=1.5}'
                'modifier={sh114_can_probe=yessh114_security=nosh114_market=nosh124_gap=nosh166_verify=yessh166_blind_bid=nofactor=1.5}'
                'modifier={sh223_repeat=yessh166_blind_bid=nosh211_pact_bid=nofactor=0.25}'
                'modifier={sh223_fit=yessh114_can_probe=yessh166_blind_bid=nosh211_pact_bid=nofactor=1.25}'
                'modifier={sh114_context=yessh114_current=yessh166_verify=nosh268_repeat=nofactor=0.5}'
                'modifier={sh268_repeat=yesfactor=0.25}}'):
        raise ValueError('Review direct investigation factors and nomination priority')
    if ''.join(policies['fix_chance_10'].split()) != 'weight={base=10}':
        raise ValueError('Review upstream gather fallback score')
    print('Verified final operation and policy providers for',len(pairs),'menu entries.')


def check_direct_pauses(source):
    """Validate shared network eligibility and the separate gather requirements."""
    rules = {name: ' '.join(body.split()) for name, body in top(source)}
    if rules.get('sh114_context') != (
            'exists = owner exists = target NOT = { has_spynetwork_flag = sh78_nominated } '
            'owner = { sh_028_active = yes has_communications = prev.target is_at_war = no '
            'OR = { is_neighbor_of = prev.target has_rival = prev.target has_country_flag = sh_incoming_claim@prev.target } '
            'sh78_focus = { PEER = prev.target } NOR = { has_country_flag = sh78_window has_country_flag = sh79_partner '
            'has_country_flag = sh79_defer@prev.target has_country_flag = sh_cancel@prev.target '
            'has_country_flag = sh_empty@prev.target has_country_flag = sh78_rest has_country_flag = sh_probe_spacing '
            'sh_no_reentry = { PEER = prev.target } } }'):
        raise ValueError('Review shared eligibility, mandate priority and target-specific exclusions')
    if rules.get('sh114_can_probe') != (
            'sh114_context = yes sh_probe28_station = yes is_running_espionage_operation = no '
            'is_spynetwork_level >= 10 has_available_spy_power >= 10 owner = { sh_deficit = no sh_mode30_alarm = no '
            'has_resource = { type = influence amount >= 20 } has_resource = { type = energy amount >= 400 } '
            'has_monthly_income = { resource = energy value >= 4 } '
            'check_variable_arithmetic = { which = value:sh_stock46|GOOD|influence| '
            'value >= value:sh_operation_units|MODIFIER|operations_cost_mult|UNITS|20| } '
            'check_variable_arithmetic = { which = value:sh_net46|GOOD|energy| '
            'value >= value:sh_operation_units|MODIFIER|operations_upkeep_mult|UNITS|4| } }'):
        raise ValueError('Review posting, power, gather cost or upkeep before an operation boost')
    guards = []
    for name, question, intel in (('sh114_security', 'fleet', 'relative_fleet'),
                                  ('sh114_market', 'treaties', 'diplomatic_pacts')):
        guard = ('NOT = { has_country_flag = sh130_pause_'+question+'@prev.target } '
                 'NOT = { sh_trend_fresh = { PEER = prev.target INTEL = '+intel+' } }')
        if not rules[name].startswith('owner = { '+guard+' ') or rules[name].count('sh130_pause_') != 1:
            raise ValueError('Review question-specific investigation guard '+name)
        guards.append('AND = { '+guard+' }')
    if rules['sh124_gap'] != ('sh114_security = no sh114_market = no owner = { OR = { '
                              +' '.join(guards)+' } }'):
        raise ValueError('Fallback must honor each pause independently')
    if rules.get('sh166_verify') != (
            'exists = owner exists = target owner = { NOT = { has_country_flag = sh130_pause_fleet@prev.target } '
            'sh166_watch_live = { PEER = prev.target } }'):
        raise ValueError('Verify the observer, contact, generation and fleet question pause')
    if rules.get('sh166_blind_bid') != (
            'exists = owner exists = target owner = { has_country_flag = sh166_blind@prev.target '
            'NOR = { has_country_flag = sh120_reserved@prev.target has_country_flag = sh120_review@prev.target } '
            'sh_observer28_pair = { PEER = prev.target } NOT = { sh_probe62_pause = { PEER = prev.target } } '
            'sh78_funded = yes } sh166_verify = yes'):
        raise ValueError('Review same-target WATCH bid, funding and pending receipt exclusions')
    if any('sh130_pause_' in rules[key] for key in ('sh114_context','sh114_can_probe','sh79_network')):
        raise ValueError('Ordinary investigation pause applied to a shared gate')
    repeat = rules.get('sh223_repeat', '')
    fit = rules.get('sh223_fit', '')
    if ('NAND = { sh_trend_fresh = { PEER = prev.target INTEL = relative_fleet } '
            'sh_trend_fresh = { PEER = prev.target INTEL = diplomatic_pacts } }' not in repeat
            or 'sh223_same = yes num_espionage_assets > 0 OR = {' not in fit
            or 'sh_observer28_pair = { PEER = prev.target }' not in rules.get('sh223_same','')):
        raise ValueError('Check paired inquiry review or real asset gate')
    for topic, intel, review, stamp in (('fleet','relative_fleet','sh130_review_fleet@prev.target '
            'has_country_flag = sh120_review','fleet'), ('treaties','diplomatic_pacts','sh130_review','terms')):
        gate = ('has_country_flag = '+review+'@prev.target has_country_flag = sh130_pause_'+topic+
                '@prev.target sh_trend_fresh = { PEER = prev.target INTEL = '+intel+' } }')
        if ('OR = { '+gate not in repeat or 'NOR = { '+gate not in fit or
                'AND = { has_spynetwork_flag = sh223_'+stamp+' OR = { has_espionage_asset = ' not in fit):
            raise ValueError('An independent inquiry must remain eligible: '+topic)
    claim = rules.get('sh211_pact_interest', '')
    if (not claim.startswith('exists = owner exists = target owner = { is_difficulty > 2 ')
            or 'is_neighbor_of = prev.target has_claim = prev.target NOR = { '
               'has_country_flag = sh130_pause_treaties@prev.target '
               'has_country_flag = sh188_reserved@prev.target '
               'has_country_flag = sh130_review@prev.target '
               'has_country_flag = sh130_review_fleet@prev.target ' not in claim
            or not claim.endswith(
                'sh_w89_mandate = yes sh201_mandate = yes '
                'NOT = { sh_trend_fresh = { PEER = prev.target INTEL = diplomatic_pacts } } '
                'sh_trend_fresh = { PEER = prev.target INTEL = relative_fleet } '
                'OR = { AND = { has_country_flag = sh_aim31_edge '
                'relative_power = { who = prev.target category = fleet value = equivalent } '
                'OR = { is_democratic_authority = yes has_country_flag = sh_temper31_careful '
                'is_militarist = yes has_country_flag = sh_temper31_enterprising } } '
                'AND = { relative_power = { who = prev.target category = fleet value > equivalent } '
                'OR = { is_militarist = yes has_country_flag = sh_temper31_enterprising } } } }')
            or 'target = {' in claim or 'sh130_pause_fleet' in claim
            or rules.get('sh211_pact_bid') != (
                'sh211_pact_interest = yes owner = { sh_observer28_pair = { PEER = prev.target } '
                'NOT = { sh_probe62_pause = { PEER = prev.target } } sh78_funded = yes }')):
        raise ValueError('Review claimed neighbour, current military evidence and unknown treaties')


def check_receipts(adapter, creation=False, *, operation_root=None):
    # A matching observation cannot identify which selector paid for it.
    def read_blocks(folder):
        src = code((adapter/folder/'sihai_covert78.txt').read_bytes())
        return [(key, ' '.join(body.split())) for key,body in top(src)]

    def expect(body, *patterns):
        for pattern in patterns:
            if pattern not in body:
                raise ValueError('Review covert receipt contract: '+pattern)

    gates = dict(read_blocks('common/scripted_triggers'))
    observe = dict(read_blocks('common/scripted_effects'))['sh86_observe']
    policies = dict(read_blocks(POLICIES))
    strategy = read_blocks(STRATEGIES)
    annual, chapter, finish, cancel, posting, schedule, release, resume, stop, running = [body for key,body in read_blocks('events')
                                          if key.endswith('_event')]
    annual_hook=read_blocks('common/on_actions')
    if [v for k,v in annual_hook if k=='on_yearly_pulse_country']!=['events = { sihaicovert.6 }']:
        raise ValueError('Expected one annual delayed inquiry, no same-day proposal')
    expect(schedule,'id = sihaicovert.6 is_triggered_only = yes hide_window = yes '
           'trigger = { sh_028_active = yes } immediate = { ' +
           ' '.join('country_event = { id = sihaicovert.1 days = '+str(d)+' }' for d in (85,175,265,355))+' }')
    for phase,ident in [('finished',3),('cancelled',4)]:
        hire = ' sihaioperation92.'+str(ident+5) if creation else ''
        if [v for k,v in annual_hook if k=='on_operation_'+phase]!=[f'events = {{ sihaicovert.{ident} sihaicovert.7{hire} }}']:
            raise ValueError('Review terminal handoff: '+phase)
    expect(annual,'limit = { is_running_espionage_operation = yes }',
           'set_timed_country_flag = { flag = sh96_wait_end days = 120 }')
    expect(release,'id = sihaicovert.7','exists = owner owner = { has_country_flag = sh96_wait_end }',
           'owner = { remove_country_flag = sh96_wait_end if = { limit = { sh_028_active = yes } set_timed_country_flag = { flag = sh81_review days = 4 } country_event = { id = sihaicovert.8 days = 2 }')
    for hook in ('on_war_beginning','on_war_entered','on_becoming_subject'):
        if [v for k,v in annual_hook if k==hook] != ['events = { sihaicovert.9 }']:
            raise ValueError('Missing peacetime interruption '+hook)
    expect(stop,'id = sihaicovert.9',
           'every_espionage_operation = { limit = { exists = owner owner = { is_same_value = root } sh78_related = yes } '
           'espionage_operation_event = { id = sihaicovert.10 scopes = { from = root } }',
           'remove_country_flag = sh78_window remove_country_flag = sh79_partner remove_country_flag = sh79_post '
           'remove_country_flag = sh96_wait_end remove_country_flag = sh81_review')
    expect(running,'id = sihaicovert.10','owner = { is_same_value = from } sh86_link = yes',
           'has_espionage_operation_flag = sh92_checked','immediate = { sh86_observe = yes')
    expect(resume,'has_country_flag = sh81_review } immediate = { remove_country_flag = sh81_review')
    if (stop.index('sihaicovert.10') > stop.index('remove_country_flag') or
            any(k in stop+running for k in ('sh79_annual','sh78_rest','assign_leader','cancel_espionage_operation','country_event =','set_timed_'))):
        raise ValueError('Interruption must first preserve observations and never issue orders or reset cooldowns')
    expect(resume,'id = sihaicovert.8','has_country_flag = sh79_annual } sh78_funded = yes }',
           'country_event = { id = sihaicovert.1 }')
    expect(gates['sh78_funded'],'sh_028_active = yes has_nemesis = yes is_at_war = no '
           'is_running_espionage_operation = no', 'has_country_flag = sh78_rest')
    if (release.count('country_event =')!=1 or resume.count('country_event =')!=1
            or release.count('set_timed_country_flag') != 1 or 'set_timed_country_flag' in resume or 'sihaicovert.7' in chapter):
        raise ValueError('A deferred review cannot reschedule itself')
    expect(annual,'random_spynetwork = { limit = { owner = { is_same_value = root } '
           'OR = { sh78_available = yes sh79_staffed = yes } }',
           'flag = sh79_post days = 145 } country_event = { id = sihaicovert.5 days = 150 scopes = { from = prev } }')
    expect(posting,'id = sihaicovert.5','exists = from has_country_flag = sh79_peer@from',
           'is_running_espionage_operation = no NOT = { sh79_same = { PEER = from } } } remove_country_flag = sh79_partner',
           'owner = { is_same_value = root } target = { is_same_value = from } sh79_network = yes '
           'sh_probe28_station = yes is_spynetwork_level >= 10 has_available_spy_power >= 10',
           'else_if = { limit = { any_envoy = { has_envoy_task = { task = spy_network target = from } } } log = } '
           'else_if = { limit = { any_spynetwork = { exists = owner owner = { is_same_value = root } '
           'exists = target target = { is_same_value = from } exists = leader } } log = } '
           'else_if = { limit = { sh79_post_spare = no } log = log = remove_country_flag = sh79_partner } else = {',
           'limit = { sh78_funded = yes sh79_clear = yes sh79_same = { PEER = from } } '
           'set_timed_country_flag = { flag = sh79_defer@from days = 540 }')
    if posting.count('set_timed_country_flag =') != 1 or posting.index('sh79_defer@from') < posting.index('sh79_post_spare = no'):
        raise ValueError('Only an unstaffed pair with spare capacity can be deferred')
    if any(k in posting for k in ('assign_leader','country_event =','sh78_rest','flag = sh79_partner days')):
        raise ValueError('Posting review must not dispatch or renew')
    expect(annual,'id = sihaicovert.1','trigger = { sh_028_active = yes NOR = { has_country_flag = sh78_window')
    def mandate(days):
        return ('set_timed_spynetwork_flag = { flag = sh78_nominated days = %d } owner = { '
                'set_timed_country_flag = { flag = sh78_window days = %d } '
                'set_timed_country_flag = { flag = sh86_peer@prev.target days = %d }' % (days,days,days))
    expect(annual, 'limit = { sh78_funded = yes }', 'limit = { OR = { has_country_flag = sh78_window has_country_flag = sh79_partner } } set_timed_country_flag = { flag = sh79_annual days = 350 }',
           'if = { limit = { sh78_probe = yes } set_timed_spynetwork_flag = { flag = sh86_bid_probe days = 240 } '+mandate(240),
           'else = { '+mandate(120)+' log = } }')
    if any(annual.count('flag = '+key+' days =') != 2 for key in ('sh78_nominated','sh78_window','sh86_peer@prev.target')):
        raise ValueError('Expected one ordinary and one hostile-only mandate path')
    expect(annual, 'limit = { sh88_hostile_reserve = no }',
           'has_resource = { type = influence amount < 20 } has_resource = { type = energy amount < 400 } '
           'has_monthly_income = { resource = energy value < 4 }')
    expect(annual, 'sh79_clear = yes NOT = { has_country_flag = sh79_partner } sh79_post_spare = yes } '
           'random_relation = { limit = { NOT = { is_same_value = root } '
           'root = { sh79_interest = { PEER = prev } NOT = { any_envoy = { has_envoy_task = { task = spy_network target = prevprev } } } } }')
    if 'has_envoy_task = { task = spy_network }' in annual or 'assign_envoy' in annual:
        raise ValueError('No unrelated network veto or forced envoy reassignment')
    expect(gates['sh78_live'], 'has_country_flag = sh86_peer@prev.target sh78_funded = yes')
    expect(gates['sh78_probe'], 'OR = { AND = { NOT = { has_spynetwork_flag = sh86_bid_probe } '
           'owner = { OR = { sh224_fleet = yes sh224_treaties = yes } } } '
           'AND = { has_spynetwork_flag = sh86_bid_probe owner = { sh130_open = { PEER = prev.target } } } }')
    questions, retries = [], []
    for key, intel in (('fleet','relative_fleet'), ('treaties','diplomatic_pacts')):
        reviews = ('has_country_flag = sh120_review@prev.target has_country_flag = sh130_review_fleet@prev.target '
                   if key=='fleet' else 'has_country_flag = sh130_review@prev.target ')
        if gates['sh224_'+key] != ('NOR = { '+reviews+'has_country_flag = sh130_pause_'+key+
                '@prev.target sh_trend_fresh = { PEER = prev.target INTEL = '+intel+' } } '
                'OR = { NOT = { has_country_flag = sh130_miss_'+key+'@prev.target } '
                'NOT = { sh130_same = { PEER = prev.target HUMAN = sh130_miss_human_'+key+' } } '
                'has_resource = { type = influence amount > 250 } sh_inquiry_payback = yes }'):
            raise ValueError('Review pair-specific retry finance and pending question: '+key)
        expect(annual, 'limit = { sh224_'+key+' = yes } set_timed_country_flag = { '
               'flag = sh130_need_'+key+'@prev.target days = 250 } '
               'if = { limit = { has_country_flag = sh130_miss_'+key+'@prev.target } '
               'if = { limit = { sh130_same = { PEER = prev.target HUMAN = sh130_miss_human_'+key+' } } log = } '
               'else = { remove_country_flag = sh130_miss_'+key+'@prev.target '
               'remove_country_flag = sh130_miss_human_'+key+'@prev.target } }')
        retries.append('AND = { has_country_flag = sh130_need_'+key+'@prev.target '
                       'has_country_flag = sh130_miss_'+key+'@prev.target sh224_'+key+' = yes }')
        questions.append('AND = { has_country_flag = sh130_need_'+key+'@$PEER$ NOR = { '
                         'has_country_flag = sh130_pause_'+key+'@$PEER$ '
                         'sh_trend_fresh = { PEER = $PEER$ INTEL = '+intel+' } } }')
    if gates.get('sh234_retry') != ('exists = owner exists = target owner = { has_country_flag = sh130_pending '
                                   'OR = { '+' '.join(retries)+' } }'):
        raise ValueError('Retry must be funded, still missing and nominated for the same pair and question')
    if gates['sh130_open'] != ('OR = { NOR = { has_country_flag = sh130_pending '
                              'has_country_flag = sh130_need_fleet@$PEER$ has_country_flag = sh130_need_treaties@$PEER$ } '
                              'AND = { sh130_same = { PEER = $PEER$ HUMAN = sh130_human } OR = { '
                              +' '.join(questions)+' } } }'):
        raise ValueError('Require one original, unresolved question on the same country')
    expect(gates['sh86_link'], 'exists = spynetwork.target', 'owner = { is_same_value = root.owner }')
    expect(gates['sh86_nomination'], 'sh86_link = yes', 'has_country_flag = sh78_window',
           'has_country_flag = sh86_peer@root.spynetwork.target',
           'spynetwork = { has_spynetwork_flag = sh78_nominated }')
    expect(gates['sh86_partner'], 'has_espionage_type = operation_gather_information',
           'sh86_link = yes', 'has_country_flag = sh79_partner', 'has_country_flag = sh79_peer@root.spynetwork.target',
           'has_country_flag = sh79_human@root.spynetwork.target', 'sh_player28 = yes', 'sh_028_active = yes')
    actions = {
        'probe': 'gather_information', 'tech': 'steal_technology', 'muster': 'sabotage_starbase',
        'industry': 'industrial_sabotage', 'infiltrate': 'infiltrate_fleet_command_ai', 'envoy': 'discredit_envoy_ai',
    }
    if sorted(menu(strategy)) != sorted(('sh78_cold_rivalry','operation_'+op,'sh78_policy_'+k)
                                        for k,op in actions.items()):
        raise ValueError('Review covert operation menu')
    expect(policies['sh78_policy_probe'], 'sh78_probe = yes weight = 30 }')
    expect(policies['sh78_policy_probe'], 'modifier = { sh234_retry = yes has_spynetwork_flag = sh86_bid_probe '
           'sh78_live = yes sh78_probe = yes factor = 1.75 }')
    if sum(body.count('sh234_retry') for body in policies.values()) != 1:
        raise ValueError('One retry factor only in the nominated inquiry slot')
    for name,op in actions.items():
        bid = 'sh86_bid_'+name
        expect(annual, f'limit = {{ sh78_{name} = yes }} set_timed_spynetwork_flag = {{ flag = {bid} days = {240 if name == "probe" else 120} }}')
        if name in ('industry','infiltrate'):
            # Both choices imply a separately captured, currently feasible
            # muster bid. No need to nest their full predicates in sh86_menu.
            expect(gates['sh78_'+name], 'has_available_spy_power >= 50 sh78_muster = yes')
        else:
            expect(gates['sh86_menu'], f'AND = {{ has_spynetwork_flag = {bid} sh78_{name} = yes }}')
        expect(policies['sh78_policy_'+name],
               f'base = 0 modifier = {{ sh78_live = yes has_spynetwork_flag = {bid} sh78_{name} = yes weight = ')
        expect(gates['sh86_nomination'],
               f'AND = {{ has_espionage_type = operation_{op} spynetwork = {{ has_spynetwork_flag = {bid} }} }}')
    if creation:
        check_direct_pauses(code((adapter/'common/scripted_triggers/sihai_partner79.txt').read_bytes()))
        # A staged profile keeps the core beside the adapter. The final
        # collection puts the same rules directly in the merged mod.
        check_watch_choice(adapter.parent/'sihai' if operation_root is not None else adapter)
        # The source adapter alone cannot prove that the final build put
        # the question on the same operation and kept cancellation separate.
        def event(path, key, provider):
            events = [body for kind, body in top(code((provider/'events'/path).read_bytes()))
                      if kind.endswith('_event') and re.match(r'\s*id\s*=\s*'+re.escape(key)+r'\b',body)]
            if len(events) != 1:
                raise ValueError('Missing or duplicate inquiry event '+key)
            return ' '.join(events[0].split())

        create = event('sihai_operation92.txt','sihaioperation92.1',operation_root or adapter)
        for n in (8,9):
            receipt=event('sihai_operation92.txt','sihaioperation92.'+str(n),operation_root or adapter)
            expect(receipt,'has_espionage_type = operation_acquire_asset sh86_link = yes '
                   'has_espionage_operation_flag = sh223_owner@root.owner '
                   'has_espionage_operation_flag = sh223_peer@root.spynetwork.target',
                   'remove_espionage_operation_flag = sh223_owner@root.owner '
                   'remove_espionage_operation_flag = sh223_peer@root.spynetwork.target')
            if ('country_event =' in receipt or 'create_espionage_asset' in receipt or
                    'set_spynetwork_flag' in receipt or receipt.count('set_timed_spynetwork_flag') != (3 if n==8 else 0)):
                raise ValueError('Recruitment receipts may only remember a finished operation')
            for mark in ('sh223_fleet','sh223_terms','sh223_human'):
                if n==8:
                    expect(receipt, 'flag = '+mark+' days = 540')
                expect(create, 'remove_spynetwork_flag = '+mark)
        expect(create,
               'set_espionage_operation_flag = sh120_gap@root.spynetwork.target',
               'has_espionage_operation_flag = sh120_owner@root.owner '
               'owner = { has_country_flag = sh166_blind@root.spynetwork.target '
               'has_country_flag = sh120_contact@root.spynetwork.target } '
               'spynetwork = { sh166_verify = yes } } owner = { '
               'set_timed_country_flag = { flag = sh166_asked@root.spynetwork.target days = 540 } '
               'remove_country_flag = sh166_watch@root.spynetwork.target',
               'remove_country_flag = sh189_follow@root.spynetwork.target',
               'flag = sh189_follow@root.spynetwork.target days = 1804')
        assign = event('sihai_operation92.txt','sihaioperation92.7',operation_root or adapter)
        expect(create,'has_nemesis = yes','spynetwork = { sh114_context = yes }',
               'set_espionage_operation_flag = sh146_owner@root.owner',
               'set_espionage_operation_flag = sh146_peer@root.spynetwork.target',
               'espionage_operation_event = { id = sihaioperation92.7 days = 1 }')
        expect(assign,'trigger = { has_espionage_operation_flag = sh146_pending }',
               'immediate = { remove_espionage_operation_flag = sh146_pending',
               'has_nemesis = yes sh78_related = yes sh86_link = yes',
               'has_espionage_operation_flag = sh146_owner@root.owner',
               'has_espionage_operation_flag = sh146_peer@root.spynetwork.target',
               'num_espionage_assets > 0','sh_probe28_station = yes is_running_espionage_operation = yes',
               'any_espionage_operation = { is_same_value = root } NOT = { any_espionage_operation = { NOT = { is_same_value = root } } }',
               'spynetwork = { num_espionage_assets > 0 } } sh146_select = yes')
        if (create.count('id = sihaioperation92.7')!=1 or assign.count('sh146_select = yes')!=1
                or assign.count('espionage_operation_event =') or 'sh146_receipt' in chapter):
            raise ValueError('Expected one delayed assignment and no chapter retry')
        expect(finish,'sh146_report = yes sh146_receipt = { PHASE = finished }')
        expect(cancel,'sh146_receipt = { PHASE = cancelled }')
        staffing=code(((operation_root or adapter)/'common/scripted_effects/sihai_assets146.txt').read_bytes())
        independent = ' '.join(dict(top(staffing))['sh146_report'].split())
        expect(assign, 'has_espionage_operation_flag = sh130_fleet@root.spynetwork.target '
               'has_espionage_operation_flag = sh92_gap@root.spynetwork.target '
               'AND = { has_espionage_operation_flag = sh146_independent '
               'has_espionage_operation_flag = sh120_gap@root.spynetwork.target } } } '
               'set_espionage_operation_flag = sh222_fleet')
        expect(independent, 'has_espionage_operation_flag = sh146_vacant '
               'has_espionage_type = operation_gather_information sh86_link = yes '
               'OR = { has_espionage_operation_flag = sh188_valid has_espionage_operation_flag = sh79_observed }',
               'has_espionage_operation_flag = sh146_owner@root.owner '
               'has_espionage_operation_flag = sh146_peer@root.spynetwork.target num_espionage_assets = 0 '
               'spynetwork = { num_espionage_assets = 0 } OR = { '
               'spynetwork = { NOT = { has_spynetwork_flag = sh146_vacancy } } AND = { OR = { '
               'AND = { has_espionage_operation_flag = sh146_human spynetwork = { has_spynetwork_flag = sh222_human } } '
               'AND = { NOT = { has_espionage_operation_flag = sh146_human } '
               'spynetwork = { NOT = { has_spynetwork_flag = sh222_human } } } }')
        for topic, stamp, intel in (('fleet','sh222_fleet','relative_fleet'),('terms','sh146_treaty','diplomatic_pacts')):
            old,answered=('terms','diplomatic_pacts') if topic=='fleet' else ('fleet','relative_fleet')
            expect(independent, 'has_espionage_operation_flag = '+stamp+' spynetwork = { '
                   'has_spynetwork_flag = sh222_'+old+' NOT = { has_spynetwork_flag = sh222_'+topic+' } } '
                   'owner = { sh_trend_fresh = { PEER = root.spynetwork.target INTEL = '+answered+' } '
                   'NOT = { sh_trend_fresh = { PEER = root.spynetwork.target INTEL = '+intel+' } } }',
                   'limit = { spynetwork = { has_spynetwork_flag = sh146_vacancy '
                   'has_spynetwork_flag = sh222_'+topic+' } } spynetwork = { remove_spynetwork_flag = sh222_'+old+' '
                   'remove_spynetwork_flag = sh146_vacancy remove_spynetwork_flag = sh222_human }')
            expect(independent, 'has_espionage_operation_flag = '+stamp+' '
                   'owner = { NOT = { sh_trend_fresh = { PEER = root.spynetwork.target INTEL = '+intel+' } } } } '
                   'spynetwork = { set_timed_spynetwork_flag = { flag = sh222_'+topic+' days = 1080 } }')
        expect(create,
               'has_espionage_type = operation_gather_information NOR = { '
               'has_espionage_operation_flag = sh92_checked has_espionage_operation_flag = sh86_matched '
               'has_espionage_operation_flag = sh79_observed } '
               'owner = { sh280_paid_terms = { PEER = root.spynetwork.target } } } '
               'set_espionage_operation_flag = sh211_owner@root.owner '
               'set_espionage_operation_flag = sh211_terms@root.spynetwork.target',
               'limit = { spynetwork = { sh114_context = no } } set_espionage_operation_flag = sh280_passive',
               'set_espionage_operation_flag = sh211_human',
               'has_espionage_operation_flag = sh146_independent '
               'has_espionage_operation_flag = sh211_terms@root.spynetwork.target } '
               'owner = { sh_observer28_pair = { PEER = root.spynetwork.target } NOR = { '
               'has_country_flag = sh188_reserved@root.spynetwork.target')
        expect(independent,
               'has_espionage_operation_flag = sh211_owner@root.owner '
               'has_espionage_operation_flag = sh211_terms@root.spynetwork.target',
               'has_espionage_operation_flag = sh188_valid OR = { AND = { '
               'has_espionage_operation_flag = sh211_human root.spynetwork.target = { sh_player28 = yes } }',
               'else = { has_espionage_operation_flag = sh188_valid OR = { AND = { '
               'has_espionage_operation_flag = sh146_human root.spynetwork.target = { sh_player28 = yes } }',
               'has_espionage_operation_flag = sh146_used has_espionage_operation_flag = sh146_topic_terms',
               'limit = { root = { has_espionage_operation_flag = sh280_passive } } '
               'set_timed_country_flag = { flag = sh280_passive@root.spynetwork.target days = 4 }',
               'country_event = { id = sihaioperation92.5 days = 1 scopes = { from = root.spynetwork.target } }')
        if (create.index('set_espionage_operation_flag = sh211_terms@') > create.index('num_espionage_assets > 0')
                or independent.count('id = sihaioperation92.5 ') != 1 or 'sh146_report = yes' in cancel):
            raise ValueError('Keep the independent treaty review separate from staffing and cancellation')
        for terminal in (finish, cancel):
            expect(terminal, 'remove_espionage_operation_flag = sh211_owner@root.owner '
                   'remove_espionage_operation_flag = sh211_terms@root.spynetwork.target '
                   'remove_espionage_operation_flag = sh211_human')
        dispatch=' '.join(dict(top(staffing))['sh146_assign'].split())
        expect(dispatch,'assign_espionage_asset = $TYPE$ if = { limit = { num_espionage_assets = 1 has_espionage_asset = $TYPE$ }',
               'set_espionage_operation_flag = sh146_used')
        if (staffing.count('assign_espionage_asset =')!=1 or
                re.search(r'\b(?:unassign_espionage_asset|create_espionage_asset|destroy_espionage_asset|add_intel(?:_report)?|add_resource|random_list)\s*=',staffing)):
            raise ValueError('Staff only existing operations from the same network')
        expire = event('sihai_retry130.txt','sihairetry130.1',adapter)
        mismatch = ('if = { limit = { has_espionage_type = operation_gather_information sh86_nomination = yes '
                    'owner = { NOT = { sh130_open = { PEER = root.spynetwork.target } } } } '
                    'set_espionage_operation_flag = sh92_checked }')
        expect(create, mismatch)
        partner_guard=('if = { limit = { sh86_partner = yes owner = { OR = { '
                       'NOT = { sh_observer28_pair = { PEER = root.spynetwork.target } } '
                       'AND = { has_country_flag = sh103_terms@root.spynetwork.target OR = { '
                       'NOT = { sh_trend_fresh = { PEER = root.spynetwork.target INTEL = relative_fleet } } '
                       'NOT = { has_stale_intel = { who = root.spynetwork.target intel = diplomatic_pacts } } } } '
                       'AND = { NOT = { has_country_flag = sh103_terms@root.spynetwork.target } '
                       'sh_trend_fresh = { PEER = root.spynetwork.target INTEL = relative_fleet } } } } } '
                       'set_espionage_operation_flag = sh92_checked')
        expect(create.split('sh86_observe = yes')[0],partner_guard)
        follow=event('sihai_operation92.txt','sihaioperation92.4',operation_root or adapter)
        # The general missing-report receipt is independent of both
        # nomination receipts. A second operation, cancelled or not, must
        # not borrow or clear the first operation's owner/target pair.
        expect(create, 'NOR = { has_country_flag = sh120_reserved@root.spynetwork.target '
               'has_country_flag = sh120_review@root.spynetwork.target } } } '
               'set_timed_espionage_operation_flag = { flag = sh120_owner@root.owner days = 1800 } '
               'owner = { set_timed_country_flag = { flag = sh120_reserved@root.spynetwork.target days = 1804 }',
               'flag = sh120_contact@root.spynetwork.target days = 1804',
               'flag = sh120_human@root.spynetwork.target days = 1804')
        probe_release = ('has_espionage_operation_flag = sh120_owner@root.owner '
                   'owner = { has_country_flag = sh120_reserved@root.spynetwork.target } } '
                   'remove_espionage_operation_flag = sh120_owner@root.owner '
                   'owner = { remove_country_flag = sh120_reserved@root.spynetwork.target ')
        expect(finish, probe_release+'if = { limit = { NOT = { sh130_same = { PEER = root.spynetwork.target '
               'HUMAN = sh120_human } } } remove_country_flag = sh120_contact@root.spynetwork.target } '
               'set_timed_country_flag = { flag = sh120_review@root.spynetwork.target days = 4 } '
               'country_event = { id = sihaioperation92.4 days = 2 scopes = { '
               'from = root.spynetwork.target fromfrom = root.owner } }')
        expect(cancel, probe_release+'remove_country_flag = sh120_contact@root.spynetwork.target '
               'remove_country_flag = sh120_human@root.spynetwork.target '
               'remove_country_flag = sh189_follow@root.spynetwork.target')
        expect(follow,'exists = fromfrom is_same_value = fromfrom has_country_flag = sh120_review@from } '
               'immediate = { remove_country_flag = sh120_review@from',
               'NOT = { has_country_flag = sh120_contact@from } NOT = { sh130_same = { PEER = from HUMAN = sh120_human } }',
               'if = { limit = { OR = { AND = { has_country_flag = sh166_watch from = { sh166_chosen = yes } } '
               'has_country_flag = sh189_follow@from } '
               'timed_flag_days_left = { flag = sh143_navy@from value > 238 } }',
               'remove_country_flag = sh120_human@from remove_country_flag = sh189_follow@from',
               'sh_assess_visible = yes sh166_report = yes')
        unknown = follow.split('sh_view28_fleet_end = { PEER = from }', 1)[-1].split('else_if', 1)[0]
        expect(unknown, 'has_country_flag = sh189_follow@from is_at_war = no is_nomadic = no '
               'is_subject = no is_neighbor_of = from NOR = { has_country_flag = sh130_pause_fleet@from '
               'has_truce = from is_in_federation_with = from has_defensive_pact = from '
               'is_overlord_to = from has_overlord = from has_non_aggression_pact = from '
               'has_commercial_pact = from } } set_timed_country_flag = { flag = sh130_pause_fleet@from days = 540 }')
        if follow.count('set_timed_country_flag = { flag = sh130_pause_') != 1:
            raise ValueError('Only an inconclusive WATCH may start one fleet pause at the second review')
        # .4 can reuse a comparison made during the two-day wait or perform
        # a new one. A pre-completion report cannot swallow a live question.
        expect(follow, 'else_if = { limit = { sh205_earlier_report = no '
               'has_country_flag = sh143_navy@from has_country_flag = sh_read_short@from')
        prior, fresh = follow.split('sh_assess_visible = yes')
        if ('sihaioperation92.4' in chapter + cancel or finish.count('sihaioperation92.4') != 1
                or prior.count('sh166_report = yes') != 1 or fresh.count('sh166_report = yes') != 1
                or not prior.endswith('else = { if = { limit = { sh205_earlier_report = yes } log = } ')
                or prior.index('sh166_report = yes') < prior.index('flag = sh143_navy@from value > 238')):
            raise ValueError('Keep fresh and reused assessments mutually exclusive')
        expect(follow.split('sh_assess_visible')[0],
               'OR = { has_non_aggression_pact = from has_commercial_pact = from '
               'has_defensive_pact = from is_in_federation_with = from }')
        if (create.count('sh86_observe = yes') != 1 or create.index(mismatch) > create.index('sh86_observe = yes')
                or 'sh130_open' in gates['sh86_nomination']+observe+chapter+finish+cancel+running):
            raise ValueError('Review original question only at creation, before any chapter reward')
        expect(annual, 'id = sihairetry130.1 days = 241 scopes = { from = prev.target }')
        expect(observe, 'owner = { remove_country_flag = sh130_pending }')
        expect(stop, 'remove_country_flag = sh130_pending')
        expect(expire,'has_country_flag = sh130_pending exists = from',
               'sh130_same = { PEER = from HUMAN = sh130_human }',
               'sh130_check_gap = { QUESTION = fleet INTEL = relative_fleet }',
               'sh130_check_gap = { QUESTION = treaties INTEL = diplomatic_pacts }')
        expect(create, 'AND = { has_espionage_operation_flag = sh86_matched owner = { NOR = { '
               'has_country_flag = sh130_need_fleet@root.spynetwork.target '
               'has_country_flag = sh130_need_treaties@root.spynetwork.target '
               'has_country_flag = sh130_pause_fleet@root.spynetwork.target } } } '
               'has_espionage_operation_flag = sh79_observed')
        expect(create, 'NOR = { has_country_flag = sh188_reserved@root.spynetwork.target '
               'has_country_flag = sh130_review@root.spynetwork.target '
               'has_country_flag = sh130_review_fleet@root.spynetwork.target }',
               'flag = sh188_owner@root.owner days = 1800 } set_espionage_operation_flag = sh188_peer@root.spynetwork.target '
               'owner = { set_timed_country_flag = { flag = sh188_reserved@root.spynetwork.target days = 1804 } '
               'set_timed_country_flag = { flag = sh188_contact@root.spynetwork.target days = 1804 }')
        for terminal in (finish, cancel):
            expect(terminal, 'has_espionage_operation_flag = sh188_owner@root.owner '
                   'has_espionage_operation_flag = sh188_peer@root.spynetwork.target '
                   'owner = { has_country_flag = sh188_reserved@root.spynetwork.target } } '
                   'remove_espionage_operation_flag = sh188_owner@root.owner '
                   'owner = { remove_country_flag = sh188_reserved@root.spynetwork.target } '
                   'if = { limit = { owner = { has_country_flag = sh188_contact@root.spynetwork.target } }',
                   'sh_observer28_pair = { PEER = root.spynetwork.target } } } set_espionage_operation_flag = sh188_valid',
                   'remove_espionage_operation_flag = sh188_valid')
            if terminal.count('flag = sh188_reserved@root.spynetwork.target days = 4') != int(terminal == finish):
                raise ValueError('Review question reservation through both next-day receipts')
        if not (finish.index('set_espionage_operation_flag = sh188_valid') < finish.index('sh146_report = yes')
                < finish.index('remove_espionage_operation_flag = sh188_valid')):
            raise ValueError('Review independent question authorization order')
        cancelled = [body.strip() for key,body in top(dict(top(cancel))['immediate']) if key == 'if']
        for question, intel, stamp, human, receipt, event_id in (
            ('treaties','diplomatic_pacts','sh130_terms','sh130_human','sh130_review','sihaioperation92.5'),
            ('fleet','relative_fleet','sh130_fleet','sh130_fleet_human','sh130_review_fleet','sihaioperation92.6'),
        ):
            review = event('sihai_operation92.txt',event_id,operation_root or adapter)
            if question == 'treaties':
                expect(review, 'has_country_flag = sh280_passive@from has_country_flag = sh130_pause_treaties@from',
                       'remove_country_flag = sh280_passive@from',
                       'remove_country_flag = sh130_miss_treaties@from')
            flag = stamp+'@root.spynetwork.target'
            pause = 'sh130_pause_'+question
            expect(annual,'flag = sh130_need_'+question+'@prev.target days = 250')
            # Independent if blocks allow both questions on one operation.
            # The preceding closing brace rules out an else_if branch.
            expect(create, '} if = { limit = { has_espionage_type = operation_gather_information '
                   'has_espionage_operation_flag = sh86_matched owner = { has_country_flag = sh130_need_'+question+
                   '@root.spynetwork.target sh130_same = { PEER = root.spynetwork.target HUMAN = sh130_human } '
                   'NOT = { has_country_flag = '+pause+'@root.spynetwork.target } '
                   'NOT = { sh_trend_fresh = { PEER = root.spynetwork.target INTEL = '+intel+' } } } } '
                   'set_espionage_operation_flag = '+flag,
                   'set_espionage_operation_flag = '+human+' }')
            if create.index('sh86_observe = yes') > create.index('set_espionage_operation_flag = '+flag):
                raise ValueError('Investigation stamped before matching')
            for terminal in (finish,cancel):
                expect(terminal, '} if = { limit = { has_espionage_type = operation_gather_information '
                       'has_espionage_operation_flag = sh92_checked has_espionage_operation_flag = sh86_matched '
                       'sh86_link = yes has_espionage_operation_flag = '+flag+' } remove_espionage_operation_flag = '+flag)
            expect(finish, 'remove_espionage_operation_flag = '+flag+' if = { limit = { '
                   'has_espionage_operation_flag = sh188_valid OR = { '
                   'AND = { has_espionage_operation_flag = '+human+' root.spynetwork.target = { sh_player28 = yes } } '
                   'AND = { NOT = { has_espionage_operation_flag = '+human+' } root.spynetwork.target = { sh_active = yes } } } '
                   'owner = { NOR = { has_country_flag = '+receipt+'@root.spynetwork.target '
                   'has_country_flag = '+receipt+'_human@root.spynetwork.target } } } owner = { '
                   'set_timed_country_flag = { flag = '+receipt+'@root.spynetwork.target days = 4 } '
                   'if = { limit = { root = { has_espionage_operation_flag = '+human+' } } '
                   'set_timed_country_flag = { flag = '+receipt+'_human@root.spynetwork.target days = 4 } } '
                   'country_event = { id = '+event_id+' days = 1 scopes = { from = root.spynetwork.target } }')
            if event_id in chapter+cancel or finish.count(event_id)!=1:
                raise ValueError('Investigation review requires a single completion: '+question)
            # A cancelled operation consumes only its own stamp, without a
            # completion event or a refresh of the owner's existing cooldown.
            branch, = [body for body in cancelled if 'remove_espionage_operation_flag = '+flag in body]
            expect(branch, 'if = { limit = { has_espionage_operation_flag = sh188_valid sh_matched_finish = no OR = { '
                   'AND = { has_espionage_operation_flag = '+human+' root.spynetwork.target = { sh_player28 = yes } } '
                   'AND = { NOT = { has_espionage_operation_flag = '+human+' } root.spynetwork.target = { sh_active = yes } } } '
                   'owner = { is_at_war = no sh_observer28_pair = { PEER = root.spynetwork.target } NOR = { '
                   'has_country_flag = sh_cancel@root.spynetwork.target has_country_flag = '+pause+'@root.spynetwork.target '
                   'sh_trend_fresh = { PEER = root.spynetwork.target INTEL = '+intel+' } } } } '
                   'owner = { set_timed_country_flag = { flag = '+pause+'@root.spynetwork.target days = 540 } }')
            if (branch.count('set_timed_country_flag') != 1 or branch.count('remove_espionage_operation_flag') != 2
                    or not branch.endswith('remove_espionage_operation_flag = '+human)
                    or any(action in branch for action in ('remove_country_flag', 'country_event', 'add_intel'))
                    or cancel.count('set_timed_country_flag = { flag = '+pause+'@') != 1 or pause in chapter+finish):
                raise ValueError('Review original question cancellation: '+question)
            expect(review,'has_country_flag = '+receipt+'@from has_country_flag = sh188_contact@from',
                   'sh130_same = { PEER = from HUMAN = '+receipt+'_human }',
                   'sh_trend_fresh = { PEER = from INTEL = '+intel+' }',
                   'flag = '+pause+'@from days = 540')
            if review.count('set_timed_country_flag') != 1 or 'sh79_defer' in review or 'add_intel' in review:
                raise ValueError('Unexpected investigation effect: '+question)
        marker='has_espionage_operation_flag = sh92_checked '
        expect(observe,'NOR = { has_espionage_operation_flag = sh78_seen '+marker)
        observe=observe.replace(marker,'',1)
        expect(finish,'has_espionage_operation_flag = sh92_gap@root.spynetwork.target',
               'country_event = { id = sihaioperation92.2 days = 1 scopes = { from = root.spynetwork.target } }')
        expect(finish, 'has_espionage_operation_flag = sh103_terms@root.spynetwork.target',
               'remove_espionage_operation_flag = sh103_terms@root.spynetwork.target owner = { country_event = { id = sihaioperation92.3 days = 1 scopes = { from = root.spynetwork.target } } }')
        if any(key in chapter+cancel for key in ('sihaioperation92.2','sihaioperation92.3')):
            raise ValueError('Review only completed investigations')
    expect(observe, 'NOR = { has_espionage_operation_flag = sh78_seen has_espionage_operation_flag = sh86_matched '
           'has_espionage_operation_flag = sh79_observed }',
           'limit = { sh86_nomination = yes } set_espionage_operation_flag = sh86_matched owner = { remove_country_flag = sh78_window }',
           'limit = { sh86_partner = yes } set_espionage_operation_flag = sh79_observed owner = { remove_country_flag = sh79_partner',
           'OR = { has_espionage_operation_flag = sh86_matched has_espionage_operation_flag = sh79_observed } } '
           'owner = { remove_country_flag = sh78_rest set_timed_country_flag = { flag = sh78_rest days = 540 }')
    for index,body in enumerate((chapter,finish,cancel),2):
        expect(body, f'id = sihaicovert.{index}', 'sh78_related = yes')
        if body.count('sh86_observe = yes') != 1 or any(k in body for k in ('sh78_rest','sh78_window','sh79_partner')):
            raise ValueError('Unscoped cooldown or cancellation in sihaicovert.'+str(index))
    if chapter.index('sh86_observe = yes') > chapter.index('set_espionage_operation_flag = sh78_seen'):
        raise ValueError('Cannot match an already observed chapter')
    expect(cancel, 'has_espionage_type = operation_gather_information has_espionage_operation_flag = sh79_observed sh86_link = yes',
           'flag = sh79_defer@root.spynetwork.target days = 900')
    print('Verified static six-action nomination snapshots, pair-specific inquiry and first matching receipt cooldown.')


def check_cast(adapter):
    """The original single-player owner may switch to observe before day 3."""
    src = code((adapter/'events/sihai_cast80.txt').read_bytes())
    parts = [''.join(body.split()) for name,body in top(src) if name=='country_event']
    if len(parts)!=2:
        raise ValueError('Review new-game draw entry points')
    start, finish = parts
    if not all(k in start for k in ('id=sihaimask.1','is_multiplayer=no','is_ai=no',
            'NOT={has_global_flag=sh_mask80_drawn}', 'set_global_flag=sh_mask80_drawn',
            'flag=sh_mask80_draw_pendingdays=3','country_event={id=sihaimask.2days=2}')):
        raise ValueError('Missing human-only authorization or short-lived ticket')
    if (not all(k in finish for k in ('id=sihaimask.2','is_multiplayer=no','years_passed<1',
            'is_country_type=default','has_global_flag=sh_runtime40_ready',
            'has_global_flag=sh_boot_registered','has_global_flag=sh_mask80_drawn',
            'has_country_flag=sh_mask80_draw_pending',
            'remove_country_flag=sh_mask80_draw_pendingsh_mask80_pick=yes'))
            or any(k in finish for k in ('is_ai=', 'sh_player28=', 'country_event={id=sihaimask.2'))
            or finish.count('sh_mask80_pick=yes')!=1 or 'random=' in finish):
        raise ValueError('Day-three draw must consume the original authorization once')
    print('New-game casting retains the single-player mandate across an observer switch.')


def audit(game, workshop):
    roots={'Game':game, 'Sihai':Path(__file__).resolve().parents[1]/'mod/sihai'}
    if not (game/STRATEGIES/'00_base_strategies.txt').is_file():
        raise ValueError('Expected the Stellaris root')
    ids = dict(IDS)
    if (workshop/'3571310683'/'descriptor.mod').is_file():
        ids['Patch']='3571310683'
    else:
        print('Patch descriptor not found, skipping merged-file audit.')
    for label, ident in [('DPE','1227620643'), ('VER','1813104049')]:
        if (workshop/ident/'descriptor.mod').is_file():
            ids[label]=ident
    for label, ident in ids.items():
        path=workshop/ident
        desc=path/'descriptor.mod'
        if not desc.is_file():
            raise ValueError('Missing subscription '+label)
        if path.is_symlink() or desc.is_symlink():
            raise ValueError('Expected local directories and descriptors')
        raw=desc.read_text(encoding='utf-8-sig')
        if not re.search(r'(?m)^\s*remote_file_id\s*=\s*"'+ident+'"',raw):
            raise ValueError('Subscription ID mismatch: '+label)
        if re.search(r'(?m)^\s*replace_path\s*=',raw):
            raise ValueError('Manual replace_path review required: '+label)
        version=re.search(r'(?m)^\s*version\s*=\s*"([\d.*]+)"',raw)
        support=re.search(r'(?m)^\s*supported_version\s*=\s*"([^"]+)"',raw)
        print(label,ident,'version',version[1] if version else 'unknown','game',support[1] if support else 'unknown')
        roots[label]=path
    adapter=Path(__file__).resolve().parents[1]/'integrations/espionage/mod/sihai_espionage'
    check_cast(adapter)
    check_muster(roots['Sihai'],adapter)
    check_receipts(adapter)
    check_inquiry_budget(game,roots['Sihai'],adapter)
    if 'Patch' in ids and adapter.is_dir():
        roots['Adapter']=adapter
    items={label:inventory(path) for label,path in roots.items() if label!='Game'}
    for a,b in combinations(items,2):
        for field, left, right in zip(['paths','named definitions (selected folders)','event IDs'],items[a],items[b]):
            if left & right:
                print('Overlap',a,b,field,len(left & right),sorted(left & right)[:12])
    data={k:{f:read(p,f) for f in [STRATEGIES,POLICIES,OPS]} for k,p in roots.items()}
    gather = [body for key,body in rows(data['EED'][OPS]) if key=='operation_gather_information']
    if len(gather)!=1 or price(gather[0])!=[20,10] or 'upkeep = { energy = 4 }' not in ' '.join(gather[0].split()):
        raise ValueError('Review EED gather operation costs')
    smear = [body for key,body in rows(data['CCO'][OPS]) if key=='operation_discredit_envoy_ai']
    if len(smear)!=1 or price(smear[0])!=[75,26]:
        raise ValueError('Review CCO envoy operation costs')
    rule = ' '.join(smear[0].split())
    for token in ('upkeep = { energy = 10 }', 'has_nemesis = yes', 'target = { is_country_type = default }',
                  'NOT = { has_spynetwork_flag = recently_discredited_envoy }',
                  'target = { is_galactic_community_member = yes }', 'is_running_espionage_operation = no'):
        if token not in rule:
            raise ValueError('Review CCO envoy operation rule: '+token)
    print('Static inventory only. No playset, DLC, actual dispatch or load-order verification.')
    stock={k for k,_ in rows(data['Game'][OPS])}
    for label, folders in data.items():
        strategy=rows(folders[STRATEGIES])
        actions={k for k,_ in rows(folders[OPS])}
        listed={op for _,op,_ in menu(strategy)}
        print(label,'strategies',len(strategy),'operations',len(actions),'new',len(actions-stock),
              'new listed here',len((actions-stock)&listed))
        if label=='EED':
            print('New without local strategy',sorted(actions-stock-listed))
        if label=='Sihai':
            print('Sihai candidates',sorted(listed))
        if label=='CCO':
            paired=dict(rows(folders[OPS]))
            for op in sorted(actions):
                if not op.endswith('_ai'):
                    continue
                human=price(paired.get(op[:-3],''))
                ai=price(paired[op])
                print(op,'listed',op in listed,'base influence/infiltration',human,'AI',ai)
    for a,b in combinations([*ids,'Sihai'],2):
        for folder in data[a]:
            for name in sorted(data[a][folder].keys() & data[b][folder].keys()):
                print('Same relative path',a,b,folder+'/'+name)
    # Compare literal file inventories. This makes no assumption that same-key
    # declarations in different paths are merged or selected in this order.
    orders=[('EED','CCO'),('CCO','EED')]
    if 'Patch' in ids:
        orders.append(('EED','CCO','Patch'))
    for pair in orders:
        files={f:{} for f in (STRATEGIES,POLICIES,OPS)}
        for layer in ['Game','Base',*pair,'Sihai']:
            for f in files:
                files[f].update(data[layer][f])
        if 'Patch' in pair and 'Adapter' in data:
            for folder in files:
                files[folder].update(data['Adapter'][folder])
        print('If the same path comes from',pair[-1])
        selection=list(menu(rows(files[STRATEGIES])))
        actions={k for k,_ in rows(files[OPS])}
        policies={k for k,_ in rows(files[POLICIES])}
        listed={op for _,op,_ in selection}
        if 'Patch' in pair:
            cco_ai={o for o,_ in rows(data['CCO'][OPS]) if o.endswith('_ai')}
            print('CCO AI operations included', sorted(cco_ai & listed & actions))
            for label in ['CCO','Patch']:
                print(label,'AI entries by strategy',Counter(s for s,o,_ in menu(rows(data[label][STRATEGIES])) if o in cco_ai))
            for label in ['EED','CCO']:
                original=rows(data[label][STRATEGIES])
                print(label,'strategy names lost',sorted({k for k,_ in original}-{k for k,_ in rows(files[STRATEGIES])}))
                delta=set(menu(original))-set(selection)
                print(label,'missing strategy/action/policy triples',len(delta),Counter(s for s,_,_ in delta))
        for label in pair:
            local={op for _,op,_ in menu(rows(data[label][STRATEGIES]))}
            print(label,'candidates absent from all surviving lists',sorted(local-listed))
        print('Unresolved operation IDs',sorted(listed-actions))
        print('Unresolved policy IDs',sorted({p for _,_,p in selection}-policies))
        print('Repeated in one strategy',[k for k,n in Counter((s,o) for s,o,_ in selection).items() if n>1])


if __name__=='__main__':
    parser=ArgumentParser(description=__doc__)
    parser.add_argument('game',type=Path)
    parser.add_argument('workshop',type=Path,help='Steam workshop/content/281990 directory')
    opt=parser.parse_args()
    audit(opt.game,opt.workshop)
