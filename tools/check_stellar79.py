"""Read static Sihai and installed Stellar AI scripts. No save or playset access."""
from argparse import ArgumentParser
from pathlib import Path
import json
import re

from check_collection79 import blocks, text
from check_espionage_stack import read, rows, top
from prepare_dpe46 import masked, need, subscription

ROOT = Path(__file__).resolve().parents[1]
CORE = ROOT/'mod/sihai'
ADAPTER = ROOT/'integrations/stellar/mod/sihai_stellar'
BUDGET = 'common/ai_budget'
PLANS = 'common/economic_plans'
HOOK = 'on_stellarai_strategic_refresh'
PROFILES = {'science':'erudite_explorers', 'friend':'fanatic_befrienders',
            'bloc':'federation_builders', 'trade':'peaceful_traders',
            'closed':'xenophobic_isolationists', 'honor':'honorbound_warriors',
            'hegemony':'hegemonic_imperialists', 'profit':'ruthless_capitalists'}


def compact(body):
    return ' '.join(body.split())


def one(body,name):
    found=[s for key,s in top(body) if key==name]
    need(len(found)==1,'Expected one direct child: '+name)
    return found[0]


def contains(body,*parts):
    clean=compact(body)
    for part in parts:
        need(part in clean,'Missing reviewed clause: '+part)


def budgets(root):
    table={}
    for p in sorted((root/BUDGET).glob('*.txt')):
        source=text(p,root)
        need(not re.search(r'\binline_script\s*=',masked(source)), 'Review indirect budget '+p.name)
        for name,fields in blocks(source):
            if not name:
                continue
            group=tuple(fields.get(k,'') for k in ('resource','type','category'))
            need(name not in table and all(re.fullmatch(r'\w+',v) for v in group),'Review key '+name)
            table[name]=group
    return table


def budgets_and_plans(stellar):
    for root in (CORE, ADAPTER):
        need(not any((root/PLANS).rglob('*.txt')), 'Unexpected economic plan in '+str(root))
        for path in root.rglob('*.txt'):
            body=source(root,path.relative_to(root))
            need('sh_stellar_owner89' not in body, 'Obsolete economic authority in '+path.name)
            if root==CORE:
                need('stellarai_managed_empire' not in body, 'Stellar dependency in core '+path.name)
    need(not any((ADAPTER/BUDGET).rglob('*.txt')), 'Unexpected adapter budget')
    ours,theirs=budgets(CORE),budgets(stellar)
    common=set(ours.values()) & set(theirs.values())
    need(not ours.keys() & theirs.keys(),'Same-key budget override needs review')
    need((len(ours),len(theirs),len(common))==(4,56,0),'Changed budget inventory')
    # Category overlap undercounts indirect competition for resources.
    # Preserve only explicit diplomatic bids, never an influence-wide exemption.
    diplomacy={
        'sihai_inquiry_reserve':'operations',
        'sihai_plan_council':'resolutions',
        'sihai_plan_negotiation':'agreement_proposals',
        'sihai_plan_claims':'claims',
    }
    for key,category in diplomacy.items():
        need(ours.get(key)==('influence','expenditure',category) and ours[key] not in common,
             'Review exclusive influence responsibility: '+key)
    checked=set()
    for key,body in rows(read(CORE,BUDGET)):
        potential=compact(one(body,'potential'))
        need(potential.startswith('has_global_flag = sh_runtime40_ready ')
             and 'always = no' not in potential, 'Review diplomatic budget eligibility: '+key)
        checked.add(key)
    need(checked==ours.keys()==diplomacy.keys(), 'Unexpected diplomatic budget set')
    need(len({name for name,_ in rows(read(stellar,PLANS))})==6, 'Changed Stellar plan keys')
    print('Four diplomatic influence budgets, no Sihai economic plans or Stellar budget overlaps.')


def event(root,name,kind='country_event'):
    matches=[]
    for typ,body in rows(read(root,'events')):
        if typ==kind and re.match(r'\s*id\s*=\s*'+re.escape(name)+r'\b',body):
            matches.append(body)
    need(len(matches)==1,'Missing or duplicate event: '+name)
    return matches[0]


def source(root,path):
    return masked(text(root/path,root))


def hook(stellar,game):
    actions='common/on_actions/'
    effects='common/scripted_effects/'
    one(source(game,actions+'00_on_actions.txt'),'on_monthly_pulse')
    pulse=one(source(stellar,actions+'stellarai_commitment_on_actions.txt'),'on_monthly_pulse')
    need('stellarai_commitment.898' in one(pulse,'events').split(),'Missing monthly dispatch')
    dispatch=one(one(event(stellar,'stellarai_commitment.898','event'),'immediate'),'every_country')
    contains(dispatch,'is_country_type = default','stellarai_managed_empire = yes',
             'country_event = { id = stellarai_commitment.904 }')
    worker=event(stellar,'stellarai_commitment.904')
    contains(one(worker,'trigger'),'stellarai_managed_empire = yes')
    contains(one(worker,'immediate'),'stellarai_queue_monthly_planning = yes')
    eligibility=one(source(stellar,'common/scripted_triggers/stellarai_planning_triggers.txt'),
                    'stellarai_managed_empire')
    contains(eligibility,'is_ai = yes','is_country_type = default','is_nomadic = no',
             'NOT = { has_origin = origin_nomadic_purger }')
    schedule=one(source(stellar,effects+'stellarai_scheduling_effects.txt'),'stellarai_queue_monthly_planning')
    slots=[compact(b) for k,b in top(schedule) if k=='inline_script']
    for i in range(9):
        arm='if' if i==0 else 'else_if'
        need(f'script = stellarai/planning_slot_arm BRANCH = {arm} BUCKET = {i} DELAY = {2+3*i}' in slots,
             'Review planning bucket '+str(i))
    need(len(slots)==9,'Changed planning slots')
    inline='common/inline_scripts/stellarai/'
    contains(source(stellar,inline+'planning_slot_arm.txt'),
             'which = stellarai_planning_bucket value = $BUCKET$',
             'script = stellarai/queue_planning_slot RESEARCH_DELAY = $DELAY$')
    contains(source(stellar,inline+'queue_planning_slot.txt'),
             'country_event = { id = stellarai_commitment.906 days = $RESEARCH_DELAY$ }')
    contains(one(event(stellar,'stellarai_commitment.906'),'immediate'),
             'which = stellarai_research_due_day value = trigger:days_passed',
             'stellarai_managed_empire = yes','stellarai_refresh_strategic_facts = yes')
    facts=one(source(stellar,effects+'stellarai_strategy_effects.txt'),'stellarai_refresh_strategic_facts')
    contains(one(facts,'fire_on_action'),'on_action = '+HOOK)
    one(source(stellar,actions+'stellarai_strategy_on_actions.txt'),HOOK)
    receiver=one(source(ADAPTER,actions+'sihai_stellar79.txt'),HOOK)
    need(compact(one(receiver,'events'))=='sihaistellar.1','Check receiver')
    body=event(ADAPTER,'sihaistellar.1')
    contains(one(body,'trigger'),'sh_028_active = yes','is_nomadic = no',
             'NOT = { has_origin = origin_nomadic_purger }')
    refresh=one(body,'immediate')
    need(compact(one(refresh,'set_timed_country_flag'))=='flag = sh_stellar79 days = 45',
         'Expected direct expiring country flag')
    contains(refresh,'remove_country_flag = sh_stellar79 set_timed_country_flag',
             'sh_persona79_refresh = yes')
    print('Monthly pulse -> .898 -> .904 -> nine fixed slots (days 2..26) -> .906 -> country hook -> 45-day refresh.')


def personas(stellar,game):
    stock={k for k,_ in rows(read(game,'common/personalities'))}
    upstream={k for k,_ in rows(read(stellar,'common/personalities'))}
    effect=one(source(ADAPTER,'common/scripted_effects/sihai_persona79.txt'),'sh_persona79_refresh')
    outer=one(effect,'if')
    contains(one(outer,'limit'),'sh_028_active = yes')
    switch=one(outer,'if')
    contains(one(switch,'limit'),'years_passed < 41 is_at_war = no')
    branches=[b for k,b in top(switch) if k in ('if','else_if')]
    need(len(branches)==len(PROFILES),'Changed personality branches')
    access=source(CORE,'common/scripted_triggers/sihai_persona79.txt')
    rest='\n'.join(source(CORE,p.relative_to(CORE)) for p in CORE.rglob('*.txt')
                   if p.name!='sihai_persona79.txt')
    need('has_ai_personality = expansionists_' not in compact(rest+access),'Optional ID leaked to core')
    for tag,personality in PROFILES.items():
        alt='expansionists_'+personality
        flag='sh_persona79_'+tag
        need(personality in stock and personality in upstream and alt in upstream,
             'Missing personality or opening variant: '+personality)
        contains(one(access,'sh_style84_native'),'has_ai_personality = '+personality)
        contains(outer,'remove_country_flag = '+flag)
        need(any(compact(one(b,'limit'))=='has_ai_personality = '+alt and
                 compact(one(b,'set_timed_country_flag'))=='flag = '+flag+' days = 45' for b in branches),
             'Missing matching writer for '+alt)
        gate_name='sh_style79_'+tag
        contains(one(access,gate_name),'has_ai_personality = '+personality,
                 'has_country_flag = '+flag+' is_at_war = no years_passed < 41 sh_style84_native = no')
        contains(rest,gate_name+' = yes')
    court=one(source(CORE,'common/scripted_effects/sihai_competition79.txt'),'sh_court79')
    choices=one(court,'random_list')
    show=one(choices,'32')
    contains(show,'modifier = { factor = 0 sh_show79 = no }',
             'modifier = { factor = 0.5 has_country_flag = sh_bill_civic }',
             'modifier = { factor = 1.4 sh_style79_honor = yes has_country_flag = sh_bill_civic }',
             'modifier = { factor = 1.4 sh_style79_hegemony = yes has_country_flag = sh_bill_claim }',
             'modifier = { factor = 0.6 sh_style79_profit = yes has_policy_flag = diplo_stance_cooperative '
             'any_relation = { has_commercial_pact = root } }',
             'sh_execute_stance = { STANCE = diplo_stance_belligerent }')
    contains(one(choices,'28'),'modifier = { factor = 0 sh_retreat79 = no }')
    contains(one(choices,'45'),'flag = sh_court79_rest days = 360')
    print('Eight opening personalities: native definitions, timed aliases, guarded stance weights and consumers present.')


ROUTE='common/scripted_triggers/sihai_mask80_route.txt'
FOCUS='common/scripted_triggers/stellarai_reactive_triggers.txt'


def check_trend_budgets(route, budgets):
    """Trace the annual defensive choice into one existing category per input."""
    choice=one(source(CORE,'common/scripted_effects/sihai_trend.txt'),'sh_trend_defence')
    contains(choice, 'limit = { sh159_front = { DAYS = 55 } }',
             'factor = 0 sh159_port_room = no', 'sh161_patrol_room = no',
             'sh161_defence_open = yes sh_posture42_hold = no OR = { sh161_patrol_room = yes sh159_port_room = yes }')
    need(compact(choice).count('flag = sh_trend_posture@prev days = 55') == 2,
         'Review the source of both defensive preferences')
    contains(one(route,'sh159_clear'), 'is_same_value = root',
             'stellarai_managed_empire = yes sh161_defence_open = yes has_country_flag = sh_stellar79 '
             'stellarai_economic_crisis = no stellarai_war_fleet_push = no',
             'any_neighbor_country = { root = { has_country_flag = sh_trend_posture@prev } '
             'sh159_front = { DAYS = 0 } }')
    need('sh_intel123_rearm' not in one(route,'sh159_clear')
         and 'sh128_ship_bias' not in one(route,'sh159_clear'),
         'Routine rearm must not veto or recurse into a defensive choice')
    for mode, other, site in (('ports','patrol','sh159_port_room'),('patrol','ports','sh_mask80_route')):
        need(compact(one(route,'sh159_'+mode)) ==
             f'sh_trend_{mode} = yes NOT = {{ has_country_flag = sh_trend_{other} }} '
             f'sh159_clear = yes sh_posture42_hold = no sh128_alarm = no sh_mask80_stellar = no {site} = yes',
             'Check exclusive trend route '+mode)
        contains(choice, 'flag = sh_trend_'+mode+' days = 55')
    scripts=masked('\n'.join(budgets.values()))
    for key, rule in [('alloys_expenditure_starbases','sh159_ports'),
                      ('alloys_expenditure_ships','stellarai_alloy_navy = yes sh159_patrol'),
                      ('minerals_expenditure_ships','stellarai_mineral_navy = yes sh159_patrol'),
                      ('stellarai_food_routine_ships','stellarai_food_navy = yes sh159_patrol')]:
        budget=one(scripts,key)
        weights=[compact(b) for name,b in top(one(budget,'weight'))
                 if name=='modifier' and re.search(r'\bsh159_\w+\s*=\s*yes\b', b)]
        need(weights == ['factor = 1.15 '+rule+' = yes'], 'Check one defensive preference in '+key)
    need(len(re.findall(r'\bsh159_\w+\s*=\s*yes\b',scripts)) == 4, 'Unexpected extra defensive budget')


def check_fleet_core():
    """Check the observation and alert scripts even without a generated collection."""
    pulses = source(CORE,'common/on_actions/sihai_reserve166.txt')
    need(compact(one(one(pulses,'on_monthly_pulse_country'),'events')) ==
         'sihaiwater.16602 sihaiwater.16604', 'Review monthly naval scheduler')
    for hook in ('on_war_beginning', 'on_war_entered'):
        need(compact(one(one(pulses, hook), 'events')) == 'sihaiwater.16603',
             'Review peace plan cancellation on '+hook)
    opening = compact(one(event(CORE, 'sihaiwater.16601'), 'immediate'))
    review = compact(one(event(CORE, 'sihaiwater.16602'), 'immediate'))
    release = source(CORE, 'common/scripted_effects/sihai_reserve166.txt')
    contains(opening, 'flag = sh166_save days = 390 } set_timed_country_flag = { flag = sh166_deadline days = 360 } '
             'set_timed_country_flag = { flag = sh190_spare days = 325 }')
    contains(review, 'limit = { sh190_can_wait = yes } remove_country_flag = sh190_spare '
             'set_timed_country_flag = { flag = sh190_wait days = 360 }',
             'OR = { sh166_ready = yes has_country_flag = sh190_wait has_country_flag = sh197_track_alloy '
             'has_country_flag = sh197_track_food has_country_flag = sh197_track_mineral } sh166_bid_open = no',
             'limit = { has_country_flag = sh166_save has_country_flag = sh190_wait } '
             'sh197_interrupt = { WHY = pause } remove_country_flag = sh190_wait')
    interrupt = compact(one(release, 'sh197_interrupt'))
    need(review.count('sh197_interrupt = { WHY = pause }') == 2
         and review.count('sh197_interrupt = { WHY = priority }') == 1
         and interrupt.count('remove_country_flag') == 3
         and all('remove_country_flag = sh197_track_'+good in interrupt for good in ('alloy','food','mineral'))
         and not any(term in interrupt for term in ('sh197_retry', 'sh166_', 'set_timed_country_flag')),
         'Interrupt only the current shortfall observation, never the running budget or prior lesson')
    need(review.count('set_timed_country_flag') == 1 and review.count('sh166_release = yes') == 1
         and review.index('NOT = { has_country_flag = sh166_deadline }') < review.index('sh166_bid_open = no')
         < review.index('remove_country_flag = sh190_wait') < review.index('sh166_release = yes'),
         'Review monthly pause, original deadline and resumed spending')
    for transition in ('sh166_end', 'sh166_release'):
        contains(one(release, transition), 'remove_country_flag = sh190_spare remove_country_flag = sh190_wait')
    # A failed stock target changes one later savings share. It cannot
    # carry forward permission to build, a deadline or a foreign target.
    contains(opening, 'flag = sh166_last_lot days = 360 } sh197_start = yes '
             'country_event = { id = sihaiwater.16607 days = 359 }')
    closing = event(CORE, 'sihaiwater.16607')
    last = compact(one(closing, 'immediate'))
    material_check = compact(one(release, 'sh197_review_material'))
    contains(material_check,
             'has_country_flag = sh166_save sh218_buffer_open = no } sh197_interrupt = { WHY = baseline }')
    funded = one(one(release, 'sh197_start'), 'if')
    contains(funded, 'limit = { sh218_buffer_open = yes }')
    contains(last, 'limit = { has_country_flag = sh190_wait has_global_flag = sh_runtime40_ready '
             'sh166_ready = yes sh166_room = yes sh166_still = yes sh150_muster_yard = yes '
             'sh166_bid_open = yes sh210_refresh_span = yes } remove_country_flag = sh190_wait')
    need(last.index('remove_country_flag = sh190_wait') < last.index('sh166_save_live = no')
         and last.count('remove_country_flag') == 1, 'Resume a recovered reserve only before final validation')
    contains(material_check, 'has_country_flag = sh166_save', 'sh197_interrupt = { WHY = material }')
    contains(review, 'sh197_review_material = yes if = { limit = { has_country_flag = sh166_save sh166_ready = yes }')
    contains(review, 'limit = { has_country_flag = sh166_save sh166_ready = yes sh210_refresh_span = no } '
             'sh197_interrupt = { WHY = refresh }')
    need(review.index('sh166_bid_open = no') < review.index('sh210_refresh_span = no')
         < review.index('remove_country_flag = sh190_wait') < review.index('sh166_release = yes'),
         'A funded monthly release needs evidence through the next refresh')
    contains(last, 'limit = { sh166_ready = no } sh197_review_material = yes')
    need(opening.count('id = sihaiwater.16607') == 1
         and compact(one(closing, 'trigger')) ==
         'has_country_flag = sh166_save has_country_flag = sh166_deadline '
         'timed_flag_days_left = { flag = sh166_save value < 33 } '
         'timed_flag_days_left = { flag = sh166_deadline value < 3 } '
         'NOR = { has_country_flag = sh166_push has_country_flag = sh166_rest } sh_028_active = yes'
         and last.count('sh166_release = yes') == 1
         and last.index('sh166_save_live = no') < last.index('sh166_bid_open = no')
         < last.index('sh166_ready = no') < last.index('sh210_refresh_span = no')
         < last.index('sh166_release = yes sh195_follow = yes')
         and not any(key in last for key in ('country_event', 'set_timed_country_flag',
                                             'sh166_assess', 'sh166_renew', 'sh166_end')),
         'The final review can release one existing SAVE without refilling or extending it')
    contains(review, 'limit = { NOT = { has_country_flag = sh166_deadline } } sh197_elapsed = yes')
    contains(one(release, 'sh197_elapsed'),
             'timed_flag_days_left = { flag = sh166_save value < 31 }',
             'sh166_ready = no sh166_bid_open = yes sh218_buffer_open = yes')
    contains(one(release, 'sh197_begin'), 'flag = sh197_retry_$NAVY$ days = 180',
             'has_country_flag = sh197_miss_$NAVY$')
    contains(one(release, 'sh197_shortfall'), 'flag = sh197_miss_$NAVY$ days = 1080')
    for material, good in (('alloy','alloys'), ('food','food'), ('mineral','minerals')):
        args = ' = { NAVY = '+material+' GOOD = '+good+' }'
        contains(material_check, 'has_country_flag = sh197_track_'+material+' sh166_'+material+' = no')
        contains(funded, 'sh197_begin'+args)
        contains(one(release, 'sh197_elapsed'), 'has_country_flag = sh197_track_'+material+
                 ' sh166_'+material+' = yes } sh197_shortfall'+args)
    contains(one(release, 'sh166_end'), 'sh197_clear_run = yes')
    contains(one(release, 'sh166_release'), compact(one(release, 'sh197_clear_run')))
    contains(one(release, 'sh166_release'), 'country_event = { id = sihaiwater.16606 days = 1 }')
    refresh = event(CORE, 'sihaiwater.16606')
    refresh_body = compact(one(refresh, 'immediate'))
    need(compact(one(refresh, 'trigger')) == 'sh_028_active = yes'
         and release.count('id = sihaiwater.16606') == 1
         and refresh_body.count('run_ai_strategic_data = yes') == 1
         and all(key not in refresh_body for key in ('country_event', 'set_timed_country_flag',
                                                       'sh166_release', 'sh166_assess')),
         'A strategic refresh cannot renew, redirect or reissue a release')
    contains(refresh_body, 'timed_flag_days_left = { flag = sh166_deadline value > 148 }',
             'sh166_push_live = no', 'sh166_bid_open = no')
    contains(opening, 'limit = { sh166_ready = yes } sh166_release = yes sh197_forget = yes')
    contains(one(release, 'sh197_start'), 'sh197_forget = yes')
    contains(one(event(CORE, 'sihaiwater.16603'), 'immediate'),
             'sh197_forget = yes if = { limit = { OR = { has_country_flag = sh166_save has_country_flag = sh166_push } }')
    # All three buyer branches return to the same country synchronously.
    # The receipt can accelerate a qualified SAVE, never open a new plan.
    settled = compact(one(release, 'sh195_filled'))
    contains(settled, 'is_same_value = root is_variable_set = sh195_receipt '
             'check_variable = { which = sh195_receipt value = 1 } NOT = { has_country_flag = sh166_last_lot }',
             'limit = { sh166_ready = no }',
             'else_if = { limit = { has_global_flag = sh_runtime40_ready sh166_bid_open = yes sh166_save_live = yes }',
             'sh166_release = yes sh195_follow = yes')
    need(settled.count('sh166_release = yes') == 1
         and settled.index('sh166_ready = no') < settled.index('sh166_save_live = yes') < settled.index('sh166_release = yes')
         and not any(x in settled for x in ('country_event', 'set_timed_country_flag', 'set_variable', 'sh166_assess')),
         'Do not renew, reassign or reschedule a paid reserve')
    contains(review, 'sh166_release = yes sh195_follow = yes')
    contains(one(release, 'sh195_follow'),
             'has_country_flag = sh166_response has_country_flag = sh166_push has_country_flag = sh166_deadline '
             'NOT = { has_country_flag = sh166_save } '
             'count_neighbor_country = { count = 1 limit = { sh166_alert_peer = yes } }',
             'every_neighbor_country = { limit = { sh166_alert_peer = yes }')
    contains(opening, 'else_if = { limit = { is_same_value = from has_country_flag = sh166_response } '
             'sh166_annual_receipt = yes }')
    receipt = compact(one(release, 'sh166_annual_receipt'))
    contains(receipt, 'has_country_flag = sh166_deadline NOR = { exists = event_target:sh166_annual_peer '
             'exists = event_target:sh166_annual_multiple }',
             'every_neighbor_country = { limit = { sh166_alert_peer = yes } '
             'if = { limit = { exists = event_target:sh166_annual_peer } save_event_target_as = sh166_annual_multiple } '
             'else = { save_event_target_as = sh166_annual_peer } }',
             'exists = event_target:sh166_annual_peer NOT = { exists = event_target:sh166_annual_multiple }',
             'has_country_flag = sh166_save NOT = { has_country_flag = sh166_push }',
             'has_country_flag = sh166_push NOT = { has_country_flag = sh166_save }')
    need(receipt.count('every_neighbor_country') == 1 and not any(k in receipt for k in
         ('country_event', 'set_timed_country_flag', 'set_country_flag', 'sh166_release', 'sh166_assess')),
         'The annual defence receipt must not renew, reselect or spend')
    alert = source(CORE,'common/scripted_triggers/sihai_warning166.txt')
    # A consumed blind probe no longer has its sh166_human flag. The
    # selection's own role and A/B pair must agree for *every* use.
    need(compact(one(alert, 'sh166_chosen')) ==
         'prev = { OR = { AND = { has_country_flag = sh166_b has_country_flag = sh166_b@prev } '
         'AND = { NOT = { has_country_flag = sh166_b } has_country_flag = sh166_a@prev } } '
         'OR = { AND = { has_country_flag = sh192_selected_ai '
         'NOT = { has_country_flag = sh192_selected_player } prev = { is_ai = yes } } '
         'AND = { has_country_flag = sh192_selected_player '
         'NOT = { has_country_flag = sh192_selected_ai } prev = { is_ai = no } } } }',
         'Review target and controller continuity on the original selection')
    contains(one(alert, 'sh166_watch_live'), '$PEER$ = { sh166_chosen = yes if = {')
    need(compact(one(alert,'sh166_alert_peer')) ==
         'prev = { has_country_flag = sh166_alert@prev } sh166_chosen = yes '
         'sh166_contact = yes sh166_danger = { DAYS = 0 }', 'Review identity and evidence for defence')
    contains(one(alert, 'sh166_danger'), 'OR = { sh166_fleet = { DAYS = $DAYS$ } '
             'sh166_pressure = { DAYS = $DAYS$ } sh200_contest = { DAYS = $DAYS$ } }')
    contest = one(alert, 'sh200_contest')
    contains(contest, 'OR = { has_ethic = ethic_militarist is_fanatic_militarist = yes } '
             'NOR = { has_ethic = ethic_pacifist is_fanatic_pacifist = yes } has_country_flag = sh_parity@prev',
             'has_country_flag = sh_hurt28_relief@prev has_country_flag = sh_aid28_proven@prev',
             'has_rival = prev has_country_flag = sh_incoming_claim@prev',
             'relative_power = { who = prev category = fleet value = equivalent }')
    for key in ('sh200_contest', 'sh166_pressure', 'sh166_fleet', 'sh166_danger'):
        rule = one(alert, key)
        for flag in re.findall(r'has_country_flag = (sh_\w+@prev)', compact(rule)):
            # Relief, own losses and aid are current vetoes, not evidence
            # borrowed from the future. Exclude the pressure parity veto.
            if flag in ('sh_hurt28_relief@prev','sh_aid28_proven@prev','sh_trend69_cut@prev') or (
                    key == 'sh166_pressure' and flag == 'sh_parity@prev') or (
                    key == 'sh200_contest' and flag in ('sh_defend@prev','sh_outmatched@prev')):
                continue
            contains(rule, 'timed_flag_days_left = { flag = '+flag+' value > $DAYS$ }')
    contains(one(alert,'sh166_alert_live'), 'any_neighbor_country = { sh166_alert_peer = yes }')
    need(compact(one(alert, 'sh191_alert_span')) == 'sh206_alert_for = { DAYS = 30 }',
         'An unfunded decision that has to wait a month needs the full 30-day window')
    span = one(alert, 'sh206_alert_for')
    peer = one(span, 'any_neighbor_country')
    scoped = one(peer, 'prev')
    contains(span, 'has_country_flag = sh166_alert timed_flag_days_left = { flag = sh166_alert value > $DAYS$ }')
    contains(peer, 'sh166_chosen = yes sh166_contact = yes sh166_danger = { DAYS = $DAYS$ } '
             'prev = { has_country_flag = sh166_alert@prev')
    for key in ('sh166_alert@prev', 'sh143_navy@prev', 'sh_read_mid@prev'):
        contains(scoped, 'timed_flag_days_left = { flag = '+key+' value > $DAYS$ }')
    need(compact(one(scoped, 'OR')) ==
         'AND = { has_country_flag = sh166_b has_country_flag = sh166_b@prev '
         'timed_flag_days_left = { flag = sh166_b value > $DAYS$ } '
         'timed_flag_days_left = { flag = sh166_b@prev value > $DAYS$ } } '
         'AND = { NOT = { has_country_flag = sh166_b } has_country_flag = sh166_a@prev '
         'timed_flag_days_left = { flag = sh166_a@prev value > $DAYS$ } }',
         'Review remaining time on the original neighbour selection')
    contains(span, 'count_neighbor_country = { count = 1 limit = { sh166_alert_peer = yes } }')
    admissible = 'sh210_alert_open = yes'
    need(compact(one(alert, 'sh210_alert_open')) ==
         'if = { limit = { sh166_ready = yes } sh206_alert_for = { DAYS = 1 } } '
         'else = { sh191_alert_span = yes }', 'Separate funded and saving defence horizons')
    contains(opening, 'limit = { sh166_alert_live = yes '+admissible+' } '
             'set_timed_country_flag = { flag = sh166_response days = 570 }')
    reserve = source(CORE, 'common/scripted_triggers/sihai_reserve166.txt')
    # Both the budget read and the monthly cancellation must use the
    # same identity, including the mineral leg of a mixed food fleet.
    inputs = {
        'alloy': 'sh166_alloy = yes',
        'mineral': 'sh166_mineral = yes',
        'food': 'sh166_food = yes sh166_needs_minerals = no',
        'mixed': 'sh166_food = yes sh166_needs_minerals = yes',
    }
    grant = compact(one(release, 'sh166_release'))
    clear = ' '.join('remove_country_flag = sh203_'+kind for kind in inputs)
    contains(one(release, 'sh166_end'), clear)
    stamps = []
    matches = []
    for kind, rule in inputs.items():
        arm = 'else_if' if stamps else 'if'
        stamps.append(arm+' = { limit = { '+rule+' } set_timed_country_flag = { flag = sh203_'+kind+' days = 150 } }')
        matches.append('AND = { has_country_flag = sh203_'+kind+' '+rule+' }')
    contains(grant, clear+' '+' '.join(stamps)+' set_timed_country_flag = { flag = sh166_push days = 180 } '
             'set_timed_country_flag = { flag = sh166_deadline days = 150 }')
    flags = ' '.join('has_country_flag = sh203_'+kind for kind in inputs)
    need(compact(one(reserve, 'sh203_same_input')) ==
         'NOT = { calc_true_if = { amount >= 2 '+flags+' } } OR = { '+' '.join(matches)+' }',
         'A push needs one and only one matching input stamp')
    contains(one(reserve, 'sh166_push_live'), 'has_country_flag = sh166_deadline sh203_same_input = yes')
    changed = 'has_country_flag = sh166_push sh203_same_input = no'
    need(any(name == 'else_if' and changed in compact(body) and 'sh166_end = yes' in compact(body)
             for name, body in top(review)) and
         review.index('sh197_elapsed = yes') < review.index(changed) < review.index('sh166_floor = no'),
         'A changed ship input cancels the old push before its stock floor can be applied')
    contains(one(reserve, 'sh166_still'), 'has_country_flag = sh166_response '
             'NOR = { has_country_flag = sh166_hidden has_country_flag = sh166_expansion } sh166_alert_live = yes')
    contains(one(reserve, 'sh190_can_wait'),
             'OR = { NOT = { has_country_flag = sh166_response } sh191_alert_span = yes }',
             'OR = { NOT = { has_country_flag = sh166_expansion } sh166_frontier = { DAYS = 30 } }')
    frontier = one(reserve, 'sh166_frontier')
    contains(frontier, 'OR = { NOT = { has_country_flag = sh_mask80_cast } AND = { has_country_flag = '
             'sh_mask80_exposed NOT = { has_country_flag = sh_mask121_response } } }')
    contains(frontier, 'has_country_flag = sh_aim31_edge timed_flag_days_left = { flag = sh_aim31_edge value > $DAYS$ }')
    contains(one(frontier, 'any_neighbor_country'),
             'is_country_type = default prev = { has_communications = prev '
             'OR = { has_rival = prev AND = { has_country_flag = sh_incoming_claim@prev '
             'timed_flag_days_left = { flag = sh_incoming_claim@prev value > $DAYS$ } } } '
             'NOR = { has_truce = prev has_defensive_pact = prev has_non_aggression_pact = prev '
             'is_in_federation_with = prev is_overlord_to = prev } }')
    contains(opening, 'limit = { is_same_value = from sh_mask80_hidden = yes }',
             'limit = { is_same_value = from sh166_frontier = { DAYS = 0 } } if = { '
             'limit = { OR = { AND = { sh166_ready = yes sh166_frontier = { DAYS = 1 } } '
             'AND = { sh166_ready = no sh166_frontier = { DAYS = 30 } } } } '
             'set_timed_country_flag = { flag = sh166_expansion days = 570 }')
    need(compact(one(reserve, 'sh210_refresh_span')) ==
         'OR = { NOT = { has_country_flag = sh166_response } sh206_alert_for = { DAYS = 1 } } '
         'OR = { NOT = { has_country_flag = sh166_expansion } sh166_frontier = { DAYS = 1 } }',
         'Keep the next-day test specific to the original defensive or frontier aim')
    contains(one(reserve, 'sh166_still'), 'sh166_frontier = { DAYS = 0 }')
    need(all(term not in one(reserve, key)
             for term in ('sh191_alert_span', 'sh206_alert_for', 'sh166_frontier = { DAYS = 1 }',
                          'sh210_refresh_span', 'sh210_alert_open')
             for key in ('sh166_still', 'sh166_push_live', 'sh166_save_live')),
         'The release horizon cannot veto spending under an already approved plan')
    revisit = event(CORE,'sihaiwater.16604')
    need(compact(one(revisit,'trigger')) ==
         'has_country_flag = sh166_alert has_global_flag = sh_runtime40_ready '
         'NOR = { has_country_flag = sh166_watch has_country_flag = sh166_save '
         'has_country_flag = sh166_push has_country_flag = sh166_rest } '
         'sh166_room = yes sh150_muster_yard = yes sh166_bid_open = yes sh166_alert_live = yes '+admissible,
         'Review eligibility to resume a deferred alert')
    retry = one(revisit,'immediate')
    contains(retry, 'every_neighbor_country = { limit = { sh166_alert_peer = yes }',
             'root = { country_event = { id = sihaiwater.16601 scopes = { from = prev } } }')
    need(retry.count('country_event') == 1 and 'set_timed_country_flag' not in retry
         and 'sh166_release' not in retry, 'Revisit cannot renew or allocate a plan')
    contains(one(event(CORE,'sihaiwater.16601'),'trigger'),
             'is_neighbor_of = from from = { sh166_alert_peer = yes } sh166_alert_live = yes '+admissible)
    military = source(CORE, 'common/scripted_effects/sihai_military.txt')
    assess = one(one(military, 'sh_assess_visible'), 'if')
    weaker = 'relative_power = { who = from category = fleet value < equivalent }'
    holding = 'relative_power = { who = from category = fleet value >= equivalent }'
    contains(one(assess, 'limit'), 'has_communications = from has_intel = { who = from intel = relative_fleet } '
             'NOT = { has_stale_intel = { who = from intel = relative_fleet } } OR = { '+weaker+' '+holding+' }')
    contains(one(assess, 'else'), 'sh_view28_fleet_end = { PEER = from } remove_country_flag = sh_outmatched@from',
             'set_timed_country_flag = { flag = sh_parity@from days = 730 }')
    age = source(CORE,'common/scripted_effects/sihai_age.txt')
    watch = source(CORE,'common/scripted_effects/sihai_vigilance.txt')
    contains(one(age,'sh_date_assessment'),'set_timed_country_flag = { flag = sh143_navy@from days = 240 }')
    contains(one(age,'sh_erase_assessment'),'remove_country_flag = sh143_navy@$PARTY$')
    contains(one(watch,'sh_view28_fleet_end'),'remove_country_flag = sh143_navy@$PEER$')
    contains(one(source(CORE,'common/scripted_effects/sihai_trend.txt'),'sh_trend69_suspend'),
             'remove_country_flag = sh166_alert remove_country_flag = sh166_watch',
             'any_relation = { prev = { OR = { has_country_flag = sh189_follow@prev '
             'has_country_flag = sh281_fall_ai@prev has_country_flag = sh281_fall_player@prev } } }',
             'prev = { remove_country_flag = sh143_navy@prev remove_country_flag = sh189_follow@prev '
             'remove_country_flag = sh281_fall_ai@prev remove_country_flag = sh281_fall_player@prev '
             'remove_country_flag = sh281_repeat@prev }')
    contains(one(age, 'sh_forget_fleet_views'),
             'any_relation = { root = { has_country_flag = sh189_follow@prev } }',
             'has_country_flag = sh166_alert@prev has_country_flag = sh189_follow@prev')
    contains(one(age, 'sh_erase_assessment'), 'remove_country_flag = sh189_follow@$PARTY$')
    contains(one(source(CORE,'common/scripted_triggers/sihai_stakes.txt'),'sh_contact_memory'),
             'has_country_flag = sh143_navy@$PEER$')
    # The operation template is attached later in collection assembly.
    template = source(ROOT, 'integrations/local_templates/sihai_operation92.txt')
    operation_review, = [body for key,body in top(template) if key == 'country_event'
                         and compact(body).startswith('id = sihaioperation92.4 ')]
    follow = one(operation_review, 'immediate')
    need(compact(one(alert, 'sh205_earlier_report')) ==
         'has_country_flag = sh143_navy@from has_country_flag = sh_read_short@from '
         'timed_flag_days_left = { flag = sh143_navy@from value < 239 } '
         'OR = { has_country_flag = sh189_follow@from sh196_selected_watch = yes }',
         'Only re-evaluate an earlier report for the same outstanding question')
    invalid, answered = [s for key,s in top(follow) if key=='if']
    need(compact(answered)==('limit = { has_country_flag = sh120_contact@from '
         'sh130_same = { PEER = from HUMAN = sh120_human } '
         'sh_trend_fresh = { PEER = from INTEL = relative_fleet } } '
         'sh292_resolved = { TOPIC = sh222_fleet }'), 'Review the fleet source retirement')
    contains(one(invalid, 'limit'), 'NOT = { has_country_flag = sh120_contact@from } '
             'NOT = { sh130_same = { PEER = from HUMAN = sh120_human } }')
    contains(follow, 'NOT = { sh_trend_fresh = { PEER = from INTEL = relative_fleet } }',
             'NOR = { '+weaker+' '+holding+' } } sh_view28_fleet_end = { PEER = from }',
             'sh205_earlier_report = no has_country_flag = sh143_navy@from has_country_flag = sh_read_short@from OR = { AND = { has_country_flag = sh_defend@from '
             'has_country_flag = sh_outmatched@from NOT = { has_country_flag = sh_parity@from } '+weaker+
             ' } AND = { has_country_flag = sh_parity@from NOR = { has_country_flag = sh_defend@from '
             'has_country_flag = sh_outmatched@from } '+holding+' } } }')
    contains(one(follow, 'else'), 'sh_assess_visible = yes sh166_report = yes')
    contains(follow, 'OR = { AND = { has_country_flag = sh166_watch from = { sh166_chosen = yes } } '
             'has_country_flag = sh189_follow@from } '
             'timed_flag_days_left = { flag = sh143_navy@from value > 238 }')
    warnings = source(CORE, 'common/scripted_effects/sihai_warning166.txt')
    stamp = compact(one(one(warnings, 'sh166_stamp'), 'root'))
    clear_role = 'remove_country_flag = sh192_selected_ai remove_country_flag = sh192_selected_player'
    contains(stamp, 'sh189_rotate = yes '+clear_role+
             ' if = { limit = { prev = { is_ai = yes } } set_timed_country_flag = { flag = sh192_selected_ai days = 385 } } '
             'else_if = { limit = { prev = { is_ai = no } } set_timed_country_flag = { flag = sh192_selected_player days = 385 } }',
             'flag = sh166_a@prev days = 385', 'flag = sh166_b@prev days = 385')
    contains(one(warnings, 'sh166_assess'), 'remove_country_flag = sh166_watch remove_country_flag = sh166_alert '+clear_role)
    need(warnings.count('flag = sh192_selected_ai days =') == warnings.count('flag = sh192_selected_player days =') == 1,
         'Only a new selection may record the controller')
    report = compact(one(warnings, 'sh166_report'))
    # Rest can outlast a 240-day reading or a 239-day reuse. Otherwise
    # keep the evidence, without dispatching the allocator during rest.
    rest_horizon = ('has_country_flag = sh166_rest OR = { timed_flag_days_left = { flag = sh166_rest value > 239 } '
                    'AND = { timed_flag_days_left = { flag = sh166_rest value > 238 } '
                    'timed_flag_days_left = { flag = sh143_navy@from value < 240 } } }')
    rest_only = 'else_if = { limit = { has_country_flag = sh166_rest }'
    need(report.count('has_country_flag = sh166_rest') == 2
         and report.index(rest_horizon) < report.index('sh166_stamp = yes')
         < report.index('flag = sh166_alert@from days = 240') < report.index(rest_only)
         < report.index('sh166_room = no') < report.index('id = sihaiwater.16601')
         and report.count('country_event =') == 1 and 'remove_country_flag = sh166_rest' not in report,
         'Keep valid evidence through rest without early spending or a new callback')
    contains(report, 'AND = { has_country_flag = sh166_watch from = { sh166_chosen = no } }',
             'AND = { has_country_flag = sh166_alert sh166_alert_live = yes }',
             'NOT = { has_country_flag = sh166_watch } has_country_flag = sh166_recent',
             'limit = { NOT = { has_country_flag = sh166_watch } } from = { sh166_stamp = yes }',
             'limit = { has_country_flag = sh166_watch '
             'from = { sh166_chosen = yes } NOT = { has_country_flag = sh166_recent } '
             'OR = { AND = { has_country_flag = sh189_follow@from '
             'timed_flag_days_left = { flag = sh143_navy@from value > 238 } } '
             'AND = { sh196_selected_watch = yes sh193_reserved = no '
             'timed_flag_days_left = { flag = sh143_navy@from value > 239 } } } '
             'OR = { NOT = { timed_flag_days_left = { flag = sh166_watch value > 30 } } '
             'AND = { NOT = { timed_flag_days_left = { flag = sh166_watch value > 55 } } '
             'from = { sh240_station_case = yes sh166_danger = { DAYS = 55 } } } } } from = { sh166_stamp = yes }',
             'limit = { from = { sh240_station_case = yes sh166_alert_peer = yes } '
             'sh206_alert_for = { DAYS = 55 } } log = from = { sh224_rival_station = yes } } '
             'else_if = { limit = { sh166_room = no }',
             'limit = { NOT = { count_neighbor_country = { count = 1 limit = { sh166_alert_peer = yes } } } }',
             'limit = { sh166_ready = yes NOT = { sh206_alert_for = { DAYS = 1 } } }',
             'limit = { sh166_ready = no sh191_alert_span = no }')
    contains(one(alert, 'sh240_station_case'),
             'root = { used_naval_capacity_percent >= 0.95 is_militarist = yes has_rival = prev '
             'NOR = { has_country_flag = sh_hurt28_relief@prev has_country_flag = sh_aid28_proven@prev '
             'has_country_flag = sh_trend_ports has_country_flag = sh_trend_patrol has_country_flag = sh224_station } } '
             'sh_pressure = yes sh166_pressure = { DAYS = 55 }')
    station = one(source(CORE,'common/scripted_effects/sihai_trend.txt'),'sh224_rival_station')
    contains(station, 'root = { has_country_flag = sh166_alert@prev } sh240_station_case = yes',
             'sh_trend_means = no', 'sh161_defence_open = no', 'sh159_port_room = no',
             'flag = sh_trend_posture@prev days = 55')
    need(report.index(rest_only) < report.index('sh224_rival_station') < report.index('sh166_room = no')
         and report.count('sh224_rival_station') == 1,
         'A full fleet cannot pre-empt rest or compete with the ship allocator')
    need(report.index('NOT = { sh166_danger = { DAYS = 0 } }') < report.index('sh166_stamp = yes') <
         report.rindex('sh166_stamp = yes') < report.index('flag = sh166_alert@from days = 240')
         < report.index('sh166_bid_open = no') < report.index('sh206_alert_for = { DAYS = 1 }')
         < report.index('sh191_alert_span = no')
         < report.index('id = sihaiwater.16601')
         and report.count('sh166_stamp = yes') == 2 and 'flag = sh143_navy@from days =' not in report
         and warnings.count('sh189_rotate = yes') == 1
         and stamp.startswith('sh189_rotate = yes ')
         and 'flag = sh166_recent days = 193' in compact(one(warnings, 'sh189_rotate')),
         'Review fresh late evidence and alternating selection intervals')
    contains(assess, 'sh_trend_observe = yes if = { limit = { has_country_flag = sh166_alert '
             'has_country_flag = sh166_alert@from from = { sh166_chosen = yes '
             'OR = { sh166_contact = no NOT = { sh166_danger = { DAYS = 0 } } } } } '
             'remove_country_flag = sh166_alert@from remove_country_flag = sh166_alert')
    need(compact(one(alert, 'sh204_same_response')) ==
         'has_country_flag = sh166_save has_country_flag = sh166_response '
         'has_country_flag = sh166_alert has_country_flag = sh166_alert@from '
         'timed_flag_days_left = { flag = sh166_alert value < 240 } '
         'timed_flag_days_left = { flag = sh166_alert@from value < 240 } '
         'is_neighbor_of = from sh_observer28_pair = { PEER = from } from = { sh166_alert_peer = yes } '
         'sh193_reserved = no sh166_save_live = yes sh166_bid_open = yes '
         'count_neighbor_country = { count = 1 limit = { sh166_alert_peer = yes } }',
         'Confirm only an independent reading on one eligible, active defensive reserve')
    witness = 'limit = { has_country_flag = sh204_reading@from } remove_country_flag = sh204_reading@from'
    contains(assess, witness+' } if = { limit = { sh204_same_response = yes '
             'timed_flag_days_left = { flag = sh143_navy@from value < 240 } } '
             'set_timed_country_flag = { flag = sh204_reading@from days = 1 } } sh_hedge28_drop',
             witness+' if = { limit = { sh204_same_response = yes '
             'timed_flag_days_left = { flag = sh143_navy@from value > 239 } } '
             'remove_country_flag = sh166_alert remove_country_flag = sh166_alert@from '
             'set_timed_country_flag = { flag = sh166_alert days = 240 } '
             'set_timed_country_flag = { flag = sh166_alert@from days = 240 }')
    need(assess.count('sh204_same_response') == 2 and assess.count('sh204_reading@from') == 5
         and assess.index('sh204_same_response') < assess.index('sh_date_assessment')
         < assess.index('sh_trend_observe') < assess.index('remove_country_flag = sh166_alert@from')
         < assess.rindex('sh204_same_response') < assess.index('sh193_question')
         and all(k not in assess for k in ('sh166_stamp', 'sh166_release', 'sh166_deadline', 'sh189_rotate')),
         'Check the original authority before replacing evidence. Do not renew the selection or budget')
    refresh = event(CORE, 'sihaiwater.16608')
    refresh_body = compact(one(refresh, 'immediate'))
    contains(review, 'has_country_flag = sh166_response has_country_flag = sh166_save '
             'has_country_flag = sh166_deadline has_country_flag = sh166_alert has_global_flag = sh_runtime40_ready '
             'NOR = { has_country_flag = sh166_push has_country_flag = sh190_wait } } '
             'every_neighbor_country = { limit = { prev = { has_country_flag = sh166_alert@prev '
             'has_country_flag = sh143_navy@prev timed_flag_days_left = { flag = sh143_navy@prev value < 240 } '
             'OR = { timed_flag_days_left = { flag = sh143_navy@prev value < 31 } '
             'timed_flag_days_left = { flag = sh166_alert@prev value < 31 } } } sh166_chosen = yes } '
             'root = { country_event = { id = sihaiwater.16608 scopes = { from = prev } } }')
    contains(one(refresh,'trigger'), 'exists = from is_neighbor_of = from sh_028_active = yes '
             'sh_observer28_pair = { PEER = from } has_country_flag = sh166_response '
             'has_country_flag = sh166_alert@from from = { sh166_chosen = yes }')
    need(review.count('id = sihaiwater.16608') == 1
         and review.index('id = sihaiwater.16608') < review.index('sh166_still = no')
         and refresh_body == 'if = { limit = { sh193_reserved = yes } log = } '
             'else_if = { limit = { NOT = { sh_trend_fresh = { PEER = from INTEL = relative_fleet } } } log = } '
             'else_if = { limit = { NOR = { '+weaker+' '+holding+' } } log = } '
             'else_if = { limit = { from = { sh166_alert_peer = no } } log = } '
             'else_if = { limit = { OR = { sh166_save_live = no sh166_bid_open = no '
             'NOT = { count_neighbor_country = { count = 1 limit = { sh166_alert_peer = yes } } } } } log = } '
             'else = { sh_assess_visible = yes if = { limit = { has_country_flag = sh166_alert '
             'timed_flag_days_left = { flag = sh143_navy@from value > 239 } '
             'from = { sh166_alert_peer = yes } } log = } else = { log = } }',
         'Check expiring observations on the sole defence peer before the original monthly decision')
    # A blind watch may be answered before a spy is posted. Only the
    # original observer can refer the fresh reading, never both channels.
    contains(one(alert, 'sh196_selected_watch'),
             'exists = from has_country_flag = sh166_watch has_country_flag = sh166_watch@from '
             'NOT = { has_country_flag = sh166_alert }',
             'is_neighbor_of = from sh_observer28_pair = { PEER = from } from = { sh166_chosen = yes }')
    contains(one(alert, 'sh193_question'),
             'sh196_selected_watch = yes has_country_flag = sh166_blind@from')
    contains(one(alert, 'sh193_reserved'),
             'OR = { has_country_flag = sh120_contact@from has_country_flag = sh189_follow@from '
             'has_country_flag = sh_returned@from has_country_flag = sh_probe28_complete@from sh_own_operation = yes }')
    need('sh166_blind' not in one(age,'sh_date_assessment') and assess.count('sh166_report') == 2
         and assess.index('remove_country_flag = sh166_alert@from') < assess.index('sh193_question')
         < assess.index('sh166_report') < assess.index('remove_country_flag = sh166_blind@from')
         < assess.index('sh196_selected_watch') < assess.rindex('sh166_report')
         and follow.index('sh166_report') < follow.index('remove_country_flag = sh120_contact@from'),
         'Keep the selection and operation identity through defence review')
    contains(assess, 'limit = { has_country_flag = sh166_blind@from } '
             'if = { limit = { sh193_question = yes sh193_reserved = no }',
             'sh166_report = yes remove_country_flag = sh166_watch } remove_country_flag = sh166_watch@from')
    contains(assess,
             'remove_country_flag = sh166_human@from } else_if = { limit = { sh196_selected_watch = yes '
             'timed_flag_days_left = { flag = sh166_watch value < 385 } sh193_reserved = no '
             'NOR = { has_country_flag = sh166_save has_country_flag = sh166_push } '
             'from = { sh166_contact = yes } } if = { limit = { from = { sh166_danger = { DAYS = 0 } } } '
             'log = } else = { log = } sh166_report = yes')
    contains(report, 'else_if = { limit = { from = { NOT = { sh166_danger = { DAYS = 0 } } } } log = }')
    contains(opening, 'is_same_value = from is_subject = no NOR = { has_country_flag = sh166_recent '
             'has_country_flag = sh166_rest } sh166_alert_live = yes } sh166_renew = yes')
    renew = one(warnings, 'sh166_renew')
    def renewal_window(days):
        cutoff = days+1
        return (f'timed_flag_days_left = {{ flag = sh143_navy@prev value > {days} }} '
                f'timed_flag_days_left = {{ flag = sh_read_mid@prev value > {days} }} '
                f'OR = {{ timed_flag_days_left = {{ flag = sh166_alert value < {cutoff} }} '
                f'timed_flag_days_left = {{ flag = sh166_alert@prev value < {cutoff} }} '
                'AND = { has_country_flag = sh166_b OR = { '
                f'timed_flag_days_left = {{ flag = sh166_b value < {cutoff} }} '
                f'timed_flag_days_left = {{ flag = sh166_b@prev value < {cutoff} }} }} }} '
                'AND = { NOT = { has_country_flag = sh166_b } '
                f'timed_flag_days_left = {{ flag = sh166_a@prev value < {cutoff} }} }} }}')
    contains(renew, 'limit = { count_neighbor_country = { count = 1 limit = { sh166_alert_peer = yes } } } '
             'every_neighbor_country = { limit = { sh166_alert_peer = yes OR = { '
             'AND = { sh166_danger = { DAYS = 30 } root = { '+renewal_window(30)+' } } '
             'AND = { root = { sh166_ready = yes '+renewal_window(1)+' } sh166_danger = { DAYS = 1 } } } } '
             'sh166_stamp = yes root = { remove_country_flag = sh166_alert')
    need(renew.count('sh166_stamp') == 1 and renew.count('set_timed_country_flag') == 2
         and all(k not in renew for k in ('sh_assess_visible', 'random_neighbor_country', 'country_event')),
         'A renewal keeps the original peer and cannot create new fleet evidence')
    annual = compact(one(warnings, 'sh166_assess'))
    contains(annual, 'country_event = { id = sihaiwater.16605 days = 120 scopes = { from = prev } }',
             'country_event = { id = sihaiwater.16605 days = 241 scopes = { from = prev } }',
             'limit = { has_country_flag = sh_any_assessment is_at_war = no is_nomadic = no } '
             'if = { limit = { sh166_ready = no } random_neighbor_country = { limit = { root = { '
             'has_country_flag = sh143_navy@prev has_country_flag = sh_read_mid@prev '
             'timed_flag_days_left = { flag = sh143_navy@prev value > 30 } '
             'timed_flag_days_left = { flag = sh_read_mid@prev value > 30 } } '
             'sh166_contact = yes sh166_danger = { DAYS = 30 } }',
             'sh166_bind = yes sh202_annual_alert = yes } } else = { random_neighbor_country = { '
             'limit = { root = { has_country_flag = sh143_navy@prev has_country_flag = sh_read_mid@prev '
             'timed_flag_days_left = { flag = sh143_navy@prev value > 1 } '
             'timed_flag_days_left = { flag = sh_read_mid@prev value > 1 } } '
             'sh166_contact = yes sh166_danger = { DAYS = 1 } }',
             'sh166_bind = yes sh202_annual_alert = yes } } '
             'if = { limit = { NOT = { has_country_flag = sh166_alert } } random_neighbor_country = { '
             'limit = { sh166_contact = yes sh166_danger = { DAYS = 0 } } '
             'sh166_bind = yes sh202_annual_alert = yes } } '
             'if = { limit = { NOT = { has_country_flag = sh166_alert } } random_neighbor_country = {')
    need(annual.count('id = sihaiwater.16605') == 2
         and annual.count('sh202_annual_alert = yes') == 3 and annual.count('random_neighbor_country') == 5
         and compact(one(one(warnings, 'sh202_annual_alert'), 'root')) ==
         'set_timed_country_flag = { flag = sh166_alert days = 385 } '
         'set_timed_country_flag = { flag = sh166_alert@prev days = 385 }',
         'Select at most one neighbour before considering a WATCH, preserving the original alert lifetime')
    look = event(CORE, 'sihaiwater.16605')
    read_back = compact(one(look, 'immediate'))
    contains(one(alert, 'sh205_trend_due'),
             'sh196_selected_watch = yes sh240_watch_due = { LOW = 142 HIGH = 146 } '
             'NOR = { has_country_flag = sh166_recent has_country_flag = sh166_blind@from '
             'has_country_flag = sh_read_short@from has_country_flag = sh_trend_rest@from '
             'has_country_flag = sh166_save has_country_flag = sh166_push has_truce = from '
             'has_non_aggression_pact = from has_defensive_pact = from has_commercial_pact = from '
             'has_research_agreement = from is_in_federation_with = from is_overlord_to = from has_overlord = from }')
    need(compact(one(look, 'trigger')) ==
         'OR = { AND = { has_country_flag = sh166_recent sh240_first_due = yes } sh205_trend_due = yes }'
         and read_back.index('sh193_reserved = yes') < read_back.index('sh_trend_fresh = { PEER = from INTEL = relative_fleet }')
         < read_back.index('NOR = { '+weaker+' '+holding+' }')
         < read_back.index('sh_assess_visible = yes') and read_back.count('sh_assess_visible') == 1
         and not any(k in read_back for k in ('sh166_report', 'sh166_release'))
         and read_back.count('country_event') == read_back.count('set_timed_country_flag') == 1,
         'Review one-shot visibility check on the original neighbour')
    contains(read_back, 'limit = { NOT = { sh_trend_fresh = { PEER = from INTEL = relative_fleet } } } log = '
             'if = { limit = { sh240_retry_open = yes } set_timed_country_flag = { flag = sh240_pending@from days = 181 } '
             'country_event = { id = sihaiwater.16609 days = 180 scopes = { from = from } } log = } }')
    contains(one(alert, 'sh240_retry_open'), 'has_country_flag = sh166_recent sh240_original = { LOW = 263 HIGH = 267 } '
             'NOR = { has_country_flag = sh166_asked@from has_country_flag = sh240_pending@from }')
    original = one(alert,'sh240_original')
    contains(one(alert,'sh240_first_due'), 'sh193_question = yes sh240_watch_due = { LOW = 263 HIGH = 267 } '
             'timed_flag_days_left = { flag = sh166_blind@from value > 263 } '
             'timed_flag_days_left = { flag = sh166_blind@from value < 267 }')
    contains(original, 'sh193_question = yes sh240_watch_due = { LOW = $LOW$ HIGH = $HIGH$ }',
             'sh_w130_open = yes NOT = { is_guaranteeing = root }',
             'prev = { sh240_motive = yes }', 'is_overlord_to = from has_overlord = from',
             *('has_country_flag = '+k+'@from' for k in ('sh_cancel','sh_empty','sh_burned','sh79_defer','sh130_pause_fleet')))
    for clock in ('sh166_watch', 'sh166_watch@from', 'sh166_blind@from'):
        contains(original if 'blind' in clock else one(alert,'sh240_watch_due'),
                 'timed_flag_days_left = { flag = '+clock+' value > $LOW$ } '
                 'timed_flag_days_left = { flag = '+clock+' value < $HIGH$ }')
    later = event(CORE, 'sihaiwater.16609')
    contains(one(later,'trigger'), 'exists = from has_country_flag = sh240_pending@from '
             'timed_flag_days_left = { flag = sh240_pending@from value < 3 }')
    need(compact(one(later, 'immediate')) ==
         'remove_country_flag = sh240_pending@from if = { limit = { sh240_original = { LOW = 83 HIGH = 87 } '
         'NOR = { has_country_flag = sh166_recent has_country_flag = sh143_navy@from '
         'has_country_flag = sh_read_short@from has_country_flag = sh_trend_rest@from } } '
         'if = { limit = { OR = { sh193_reserved = yes has_country_flag = sh166_asked@from } } log = } '
         'else_if = { limit = { NOT = { sh_trend_fresh = { PEER = from INTEL = relative_fleet } } } log = } '
         'else_if = { limit = { NOR = { '+weaker+' '+holding+' } } log = } else = { log = sh_assess_visible = yes } }',
         'A pending question allows one independent read on day 300, never another operation or renewal')
    for file, records, escape in (
        ('events/sihai_reserve166.txt',
         ['LOOK fresh'] + ['RECHECK '+state for state in ('pending','unknown','reserved','incomparable','fresh')], ''),
        ('common/scripted_effects/sihai_military.txt', ['ASSESS defend', 'ASSESS hold'], '\\\\'),
    ):
        script = text(CORE/file,CORE)
        for record in records:
            line = f'log = "SIHAI240 {record} country={escape}[Root.GetName] target={escape}[From.GetName]"'
            need(script.count(line) == 1, 'Check the named military witness: '+record)
    need(follow.count('sh_read_short@from') == 1 and follow.count('sh_assess_visible') == 1,
         'Review early exits and repeated fleet assessments')


def check_fleet_evidence(route, budgets):
    """Follow an observer's dated assessment through the three spending paths."""
    check_fleet_core()
    route = masked(route)
    check_trend_budgets(route, budgets)
    contains(one(route,'sh_intel123_rearm'), 'has_country_flag = sh_any_assessment',
             'sh_mask80_route = yes', 'any_neighbor_country = { sh128_pair = yes }')
    contains(one(route,'sh128_pair'), 'has_country_flag = sh143_navy@prev',
             'prev = { has_country_flag = sh_read_short@prev '
             'OR = { has_country_flag = sh_defend@prev has_country_flag = sh_parity@prev } '
             'NOT = { AND = { has_country_flag = sh_defend@prev has_country_flag = sh_parity@prev } } '
             'NOR = { has_truce = prev has_non_aggression_pact = prev has_commercial_pact = prev has_defensive_pact = prev '
             'is_in_federation_with = prev is_overlord_to = prev } '
             'sh_trend_fresh = { PEER = prev INTEL = relative_fleet } '
             'relative_power = { who = prev category = fleet value <= equivalent }')
    contains(one(route,'sh128_disadvantage'), 'sh128_pair = yes prev = { has_country_flag = sh_defend@prev '
             'relative_power = { who = prev category = fleet value < equivalent } }')
    need(compact(one(route,'sh128_weaker')) ==
         'any_neighbor_country = { sh128_pair = yes prev = { relative_power = { who = prev category = fleet value < equivalent } } sh289_tied = no }',
         'Review current fleet disadvantage on the assessed neighbour')
    contains(one(route,'sh289_tied'), 'prev = { is_same_value = root is_difficulty > 3 fleet_power > 0',
             'sh_trend_fresh = { PEER = prev INTEL = intel_military_fleet_details } } '
             'any_controlled_fleet = { is_in_sensor_range_of_country = root is_cloaked = no '
             'is_ship_class = shipclass_military is_owned_by = prev is_leased = no is_alliance_fleet = no '
             'has_ship_owner_type = country is_disabled = no is_in_combat = yes exists = solar_system '
             'solar_system = { NOR = { is_within_borders_of = root any_neighbor_system = { is_within_borders_of = root } } } '
             'fleet_power >= root.trigger:fleet_power } NOT = { any_controlled_fleet = { OR = { sh_local_contact = yes '
             'AND = { is_in_sensor_range_of_country = root is_cloaked = no is_ship_class = shipclass_military '
             'is_owned_by = prev is_leased = no is_alliance_fleet = no has_ship_owner_type = country '
             'is_disabled = no is_in_combat = no exists = solar_system OR = { fleet_power >= root.trigger:fleet_power '
             'AND = { check_variable_arithmetic = { which = trigger:fleet_power multiply = 2 value >= root.trigger:fleet_power } '
             'solar_system = { any_fleet_in_system = { is_in_sensor_range_of_country = root is_cloaked = no '
             'NOT = { is_same_value = prevprev } is_ship_class = shipclass_military is_owned_by = prevprevprev '
             'is_controlled_by = prevprevprev is_leased = no is_alliance_fleet = no has_ship_owner_type = country '
             'is_disabled = no is_in_combat = no check_variable_arithmetic = { which = trigger:fleet_power '
             'add = prevprev.trigger:fleet_power value >= root.trigger:fleet_power } } } } } } } } }')
    rearm = compact(one(route, 'sh_intel123_rearm')).removesuffix(' any_neighbor_country = { sh128_pair = yes }')
    contains(one(route,'sh128_alarm'), 'has_country_flag = sh_defend '+rearm+' any_neighbor_country = { sh128_disadvantage = yes '
             'prev = { OR = { has_country_flag = sh_incoming_claim@prev AND = { '
             'has_country_flag = sh_hurt28_invaded@prev NOT = { has_country_flag = sh_hurt28_relief@prev }')
    contains(one(route,'sh128_ship_bias'), 'sh_intel123_rearm = yes', 'sh128_alarm = no', 'sh132_dispatch = no',
             'sh149_muster = no sh149_after_truce = no',
             'NOT = { has_country_flag = sh_w30_hold }', 'sh_posture42_hold = no')
    hold=compact(one(source(CORE,'common/scripted_triggers/sihai_plan.txt'),'sh_posture42_hold'))
    need(compact(one(route,'sh149_muster')) == 'has_country_flag = sh_w30_ship is_same_value = root '
         'NOT = { has_country_flag = sh_w30_hold } sh_mode30_muster = yes stellarai_managed_empire = yes '
         'sh_mask80_route = yes sh150_muster_yard = yes NOT = { AND = { '+hold+' } } sh_w30_ready = yes sh_arm43_funds = yes '
         'sh_w30_target_valid = yes', 'Check current war target, receipts and fiscal pause')
    need(compact(one(route,'sh149_after_truce')) == 'has_country_flag = sh_arm43_ready is_same_value = root '
         'is_subject = no NOR = { has_country_flag = sh_refit28_build has_country_flag = sh_refit28_upgrade } '
         'stellarai_managed_empire = yes sh_mask80_route = yes sh150_muster_yard = yes '
         'sh_arm43_budget = yes', 'Check the named former enemy and current production capacity')
    need(compact(one(route,'sh149_commit')) == 'OR = { sh149_muster = yes sh149_after_truce = yes } '
         'sh128_alarm = no sh132_dispatch = no sh_mask80_stellar = no stellarai_war_fleet_push = no',
         'Repeated or conflicting peacetime pressure')
    need(compact(one(route,'sh132_dispatch')) == 'has_country_flag = sh_dispatch28_fund '
         'stellarai_managed_empire = yes sh_mask80_route = yes sh_dispatch28_budget = yes',
         'Check temporary priority after an allied warning')
    dispatch=one(source(CORE, 'common/scripted_triggers/sihai_dispatch.txt'),'sh_dispatch28_budget')
    contains(dispatch,'has_country_flag = sh_dispatch28_fund has_country_flag = sh_dispatch28_active '
             'sh_028_active = yes sh_mode30_civil = yes', 'sh_dispatch28_means = yes any_relation = { '
             'is_ai = no has_country_flag = sh_dispatch28_owner prev = { has_country_flag = sh_dispatch28_peer@prev '
             'sh_dispatch28_ally = { HUMAN = prev } NOT = { sh_sensitive_link = { PEER = prev } } '
             'NOT = { sh_disputed = { PEER = prev } }')
    for leaf, key in [('01_alloys_budget', 'alloys_expenditure_ships'),
                      ('00_minerals_budget', 'minerals_expenditure_ships'),
                      ('stellarai_strategy_budgets', 'stellarai_food_routine_ships')]:
        body = masked(budgets[BUDGET+'/'+leaf+'.txt'])
        ships = one(body, key)
        weight = one(ships, 'weight')
        currency = {'alloys_expenditure_ships':'alloy','minerals_expenditure_ships':'mineral',
                    'stellarai_food_routine_ships':'food'}[key]
        intent = [compact(b) for name,b in top(weight) if name == 'modifier' and 'sh149_commit' in b]
        discounts = 3 if currency == 'alloy' else 0
        need(body.count('sh149_') == 1 + discounts and intent ==
             [f'factor = 1.45 stellarai_{currency}_navy = yes sh149_commit = yes'],
             'Check one commitment on each applicable ship input '+key)
        if discounts:
            expansion = [compact(b) for name,b in top(weight)
                         if name == 'modifier' and 'stellarai_expansion_phase' in b]
            end = (' NAND = { stellarai_alloy_navy = yes sh149_muster = yes } '
                   'NOT = { stellarai_opportunity_ready = yes }')
            need(expansion == [
                'factor = @stellarai_expansion_ship_factor stellarai_expansion_phase = yes '
                'is_machine_empire = no NOT = { stellarai_militant_pressure = yes }'+end,
                'factor = @stellarai_expansion_machine_ship_factor stellarai_expansion_phase = yes '
                'is_machine_empire = yes NOT = { has_valid_civic = civic_machine_terminator } '
                'NOT = { stellarai_militant_pressure = yes }'+end,
                'factor = @stellarai_expansion_militant_ship_factor stellarai_expansion_phase = yes '
                'OR = { has_valid_civic = civic_machine_terminator stellarai_militant_pressure = yes }'+end,
            ], 'Review the three alloy ship discounts during a verified muster')
            contains(weight, 'factor = @stellarai_crisis_ship_factor is_at_war = no stellarai_economic_crisis = yes',
                     'factor = @stellarai_energy_critical_ship_factor stellarai_energy_critical = yes')
        factors = [compact(b) for name,b in top(weight) if name == 'modifier' and 'sh128_' in b]
        need(body.count('sh128_ship_bias') == 5
             and [b.split()[:3] for b in factors] == [['factor', '=', value]
                  for value in ('1.10', '1.06', '1.04', '1.08', '1.10')]
             and all('sh128_ship_bias = yes' in b and b.endswith(' sh159_ports = no')
                     and b.startswith('factor = '+b.split()[2]+' stellarai_'+currency+'_navy = yes ') for b in factors)
             and factors[0].endswith('sh128_ship_bias = yes sh159_patrol = no sh159_ports = no')
             and all('sh159_patrol' not in b for b in factors[1:])
             and factors[-1] == 'factor = 1.10 stellarai_'+currency+'_navy = yes sh128_ship_bias = yes sh128_weaker = yes sh159_ports = no',
             'Review military assessment modifiers in '+key)
        if key == 'stellarai_food_routine_ships':
            contains(one(ships,'potential'), 'stellarai_food_navy = yes NOT = { stellarai_war_fleet_push = yes } '
                     'stellarai_fleet_readiness_focus = yes')
        else:
            contains(weight, 'factor = @stellarai_readiness_ship_factor NOT = { stellarai_war_fleet_push = yes } '
                     'stellarai_fleet_readiness_focus = yes')


def check_refit_budgets(route, budgets):
    """Trace each build/upgrade decision to one existing expenditure weight."""
    route = masked(route)
    scripts = {path: masked(body) for path,body in budgets.items()}
    need(compact(one(route, 'sh135_refit_clear')) ==
         'NOT = { has_country_flag = sh_w30_ship } stellarai_managed_empire = yes '
         'stellarai_mineral_navy = no sh_mask80_route = yes sh_intel123_rearm = no',
         'Check refit eligibility and conflicting priorities')
    targets = (
        ('01_alloys_budget', 'alloys_expenditure_ships', 'build', 'alloys'),
        ('01_alloys_budget', 'alloys_expenditure_ship_upgrades', 'upgrade', 'alloys'),
        ('stellarai_strategy_budgets', 'stellarai_food_routine_ships', 'build', 'food'),
        ('~stellarai_food_budget', 'food_expenditure_ship_upgrades', 'upgrade', 'food'),
    )
    # Count all references, including any in potential, mineral budgets or a
    # second provider under a different filename. Each must be accounted for.
    refs = re.compile(r'\b(?:sh135_\w+|(?:sh_bid33_)?sh_refit28_(?:build|upgrade)\w*)\b')
    expected = []
    all_budgets = '\n'.join(scripts.values())
    for leaf,key,action,resource in targets:
        path = BUDGET+'/'+leaf+'.txt'
        budget = one(all_budgets, key)
        need(path in scripts and budget == one(scripts[path], key), 'Missing Stellar budget '+path)
        category = 'ships' if action == 'build' else 'ship_upgrades'
        contains(budget, f'resource = {resource} type = expenditure category = {category}')
        trigger = f'sh135_{action}_{resource}'
        expected.append(trigger)
        weights = [compact(b) for k,b in top(one(budget, 'weight')) if k == 'modifier' and refs.search(b)]
        need(weights == [f'factor = 1.25 {trigger} = yes'], 'Check direct refit factor in '+key)
        other = 'upgrade' if action == 'build' else 'build'
        bio = 'yes' if resource == 'food' else 'no'
        # The upstream upgrade bid is resource-neutral despite its name.
        bid = 'upgrade_alloys' if action == 'upgrade' else 'build_'+resource
        need(compact(one(route, trigger)) ==
             f'has_country_flag = sh_refit28_{action} NOT = {{ has_country_flag = sh_refit28_{other} }} '
             f'country_uses_bio_ships = {bio} sh135_refit_clear = yes sh132_dispatch = no '
             f'sh_mask80_stellar = no sh_bid33_sh_refit28_{bid} = yes',
             'Check exclusive refit decision in '+trigger)
    need(all('sh135_' not in body for key,body in top(route) if key not in expected),
         'Refit decisions must not activate the readiness selector')
    need(sorted(refs.findall(all_budgets)) == sorted(expected),
         'Extra refit budget or misplaced refit trigger')


def check_naval_inputs(entries, layers):
    """Evidence from the staged providers, independent of the rewrite templates."""
    def provider(leaf, expected):
        names=['mod/'+layer+'/common/scripted_triggers/'+leaf+'.txt' for layer in layers]
        hits=[n for n in names if n in entries]
        need(hits and hits[-1].split('/')[1] == expected, 'Check staged provider of '+leaf)
        return masked(entries[hits[-1]].decode('utf-8-sig'))

    rules=provider('stellarai_strategy_triggers','sihai_local80')
    crisis='has_ascension_perk = ap_become_the_crisis has_crisis_level = crisis_level_2'
    need(compact(one(rules,'stellarai_alloy_navy')) ==
         'country_uses_bio_ships = no uses_fauna_ship_sizes = no NOT = { AND = { '+crisis+' } }'
         and compact(one(rules,'stellarai_food_navy')) ==
         'OR = { country_uses_bio_ships = yes uses_fauna_ship_sizes = yes }'
         and compact(one(rules,'stellarai_mineral_navy')) ==
         'OR = { uses_fauna_ship_sizes = yes AND = { '+crisis+' } }',
         'Review the three actual Stellar fleet currencies')
    reserve = provider('sihai_reserve166','sihai')
    need(compact(one(reserve,'sh166_food')) == compact(one(rules,'stellarai_food_navy'))
         and compact(one(reserve,'sh166_needs_minerals')) == compact(one(rules,'stellarai_mineral_navy'))
         and compact(one(reserve,'sh166_mineral')) == 'sh166_food = no sh166_needs_minerals = yes',
         'Mixed fleets need both ship inputs but only one primary reserve')
    plan=provider('sihai_plan','sihai')
    peace=provider('sihai_peace','sihai')
    trend=provider('sihai_trend','sihai')
    campaign=provider('sihai_campaign','sihai')
    front=one(campaign,'sh_front41_funded')
    move=one(campaign,'sh_campaign_move')
    leave=one(campaign,'sh_war39_keep_support')
    danger=one(campaign,'sh_campaign_peril')
    home=one(trend,'sh_trend69_keep_home')
    contains(one(campaign,'sh_front41_review'),
             'sh_front41_live = yes sh_front41_funded = yes sh150_muster_yard = yes')
    contains(danger,'sh_trend_fresh = { PEER = from INTEL = relative_fleet } '
             'relative_power = { who = from category = fleet value < equivalent }')
    for gate,good,stock,rapid,net in (('sh166_alloy','alloys',350,500,5),
                                    ('sh166_food','food',500,650,6),
                                    ('sh166_needs_minerals','minerals',500,650,6)):
        start='OR = { '+gate+' = no '
        income='resource_income_compare = { resource = '+good+' value '
        contains(home,'AND = { '+gate+' = yes '+income+'<= 0 } }')
        contains(leave,start+'has_monthly_income = { resource = '+good+' value > 0 } }')
        contains(danger,gate+' = yes OR = {', 'sh_due46 = { GOOD = '+good+' MONTHS = 12 }')
        for body,limit,balance in ((front,stock,0),(move,rapid,net)):
            contains(body,start+'AND = { has_resource = { type = '+good+' amount > '+str(limit)+
                     ' } '+income+'> '+str(balance)+' } } }')
    need(all('country_uses_bio_ships' not in body for body in (front,move,leave,danger,home)),
         'Review wartime hull costs, especially mineral and mixed fleets')
    means=one(trend,'sh_trend_means')
    contains(means, 'is_difficulty > 4 is_subject = no', 'has_country_flag = sh_refit28_build',
             'has_country_flag = sh_w30_committed')
    patrol=one(trend,'sh161_patrol_room')
    contains(patrol,'used_naval_capacity_percent < 0.85','sh150_muster_yard = yes')
    contains(one(trend,'sh_trend_patrol'),'sh_trend_means = yes sh161_patrol_room = yes')
    contains(one(trend,'sh161_defence_open'),
             'NOR = { has_country_flag = sh_w30_ship has_country_flag = sh_w30_hold '
             'has_country_flag = sh_arm43_ready has_country_flag = sh_dispatch28_fund '
             'has_country_flag = sh_refit28_upgrade } sh_mode30_civil = yes')
    contains(one(trend,'sh_trend69_remaining'),
             'timed_flag_days_left = { flag = sh143_navy@$PEER$ value > $DAYS$ }')
    port=means+one(trend,'sh159_port_room')+one(trend,'sh_trend_ports')+one(trend,'sh161_defence_open')
    need(not re.search(r'used_naval_capacity|stellarai_\w+_navy|sh161_patrol_room|sh150_muster_yard',port),
         'A fleet restriction would block an otherwise eligible base')
    contains(one(trend,'sh159_front'),
             'root = { has_country_flag = sh_defend@prev has_country_flag = sh143_navy@prev '
             'sh_trend69_remaining = { PEER = prev DAYS = $DAYS$ }',
             'sh_trend_fresh = { PEER = prev INTEL = relative_fleet } '
             'relative_power = { who = prev category = fleet value < equivalent } } sh_pressure = yes')
    contains(one(trend,'sh159_port_room'), 'has_resource = { type = alloys amount > 550 } '
             'resource_income_compare = { resource = alloys value > 6 }',
             'any_owned_starbase = { can_be_upgraded = yes', 'solar_system = { sh_refit141_system = yes }')
    base=one(plan,'sh_w98_base')
    reserve=one(plan,'sh_posture42_reserve')
    funds=one(peace,'sh_arm43_funds')
    for body in (base,reserve,funds):
        contains(body,'NOT = { sh_due46 = { GOOD = alloys MONTHS = 12 } }')
        need('country_uses_bio_ships' not in body, 'Unexpected binary construction gate')
    ready=[]
    waiting=[]
    overdue=[]
    for kind,good,full,low,net in (('alloy','alloys',450,250,4), ('food','food',650,350,6),
                                   ('mineral','minerals',650,350,6)):
        start='OR = { stellarai_'+kind+'_navy = no '
        stock=f'has_resource = {{ type = {good} amount > {full} }}'
        income='resource_income_compare = { resource = '+good+' value '
        floor, balance = (550,6) if kind == 'alloy' else (750,8)
        contains(patrol,start+f'AND = {{ has_resource = {{ type = {good} amount > {floor} }} '
                 +income+f'> {balance} }} }} }}')
        ready.append(start+stock+' }')
        waiting.append(start+f'has_resource = {{ type = {good} amount > {low} }} }}')
        overdue.append('AND = { stellarai_'+kind+'_navy = yes sh_due46 = { GOOD = '+good+' MONTHS = 12 } }')
        contains(base,start+income+'> '+str(net)+' } }')
        contains(funds,start+'AND = { '+stock+' '+income+'> 0 } } }')
        contains(reserve,start+income+'>= 0 } }',
                 start+'AND = { '+stock+' has_monthly_income = { resource = '+good+' value > 0 } } }')
    need(compact(one(plan,'sh_w98_stock'))==' '.join(ready)
         and compact(one(plan,'sh_w98_consider')) ==
         'sh_w98_base = yes OR = { sh_w98_stock = yes AND = { has_country_flag = sh_aim31_edge '
         +' '.join(waiting)+' } }', 'Review independent navy floors and deferred eligibility')
    lab=('AND = { has_country_flag = sh_aim31_lab country_uses_consumer_goods = yes '
         'OR = { has_resource = { type = consumer_goods amount < 300 } '
         'resource_income_compare = { resource = consumer_goods value < 0 } } }')
    contains(one(plan, 'sh230_alloy_gap'), 'has_resource = { type = alloys amount <= 450 }',
             'has_country_flag = sh_site63_guide_post', 'has_country_flag = sh_chart28_lead',
             'has_country_flag = sh_chart28_route','has_resource = { type = alloys amount >= 200 }')
    civil_stock = 'NAND = { OR = { stellarai_alloy_navy = no sh230_alloy_gap = no } '+' '.join(ready[1:])+' }'
    need(compact(one(plan,'sh_course48_short')) ==
         'OR = { NOT = { sh_treasury = yes } sh_risk46 = { MONTHS = 12 } '+lab+
         ' AND = { has_country_flag = sh_aim31_edge '+civil_stock+' } }'
         and compact(one(plan,'sh_route50_pause')) ==
         'has_country_flag = sh_stage48_execute OR = { AND = { has_country_flag = sh_aim31_edge '
         'OR = { has_country_flag = sh_mask45_low has_country_flag = sh_mask45_surge '
         +civil_stock+' '+' '.join(overdue)+' } } '+lab+' }',
         'Check frontier preparation and interruption against the actual ship inputs')


def check_private(entries,order):
    # Require real files in the assembled order, not just source templates.
    layers=[Path(name).stem for name in order]
    check_naval_inputs(entries,layers)
    for path,data in entries.items():
        if path.startswith('mod/sihai') and path.endswith('.txt'):
            need(b'sh_stellar_owner89' not in data, 'Obsolete authority in '+path)
            need('/'+PLANS+'/' not in path, 'Unexpected staged economic plan '+path)
    for name in read(CORE,BUDGET):
        rel='/'+BUDGET+'/'+name
        need([layer for layer in layers if 'mod/'+layer+rel in entries]==['sihai'],
             'Changed diplomatic budget provider '+name)
    paths=[name for name in layers if 'mod/'+name+'/'+ROUTE in entries]
    need(paths==['sihai','sihai_local80'],'Unexpected route precedence')
    route=entries['mod/sihai_local80/'+ROUTE].decode()
    for layer in paths:
        staged=masked(entries['mod/'+layer+'/'+ROUTE].decode('utf-8-sig'))
        need(all(compact(one(staged,key)) == 'always = no' for key in ('sh166_bid_open','sh_front209_route','sh218_buffer_open')),
             'Naval admission requires the final ship and buffer budgets in '+layer)
    check_fleet_evidence(route, {path[len('mod/sihai_local80/'):]:data.decode('utf-8-sig')
                                 for path,data in entries.items()
                                 if path.startswith('mod/sihai_local80/'+BUDGET+'/') and path.endswith('.txt')})
    need(compact(one(route,'sh_mask80_route'))==
         'has_country_flag = sh_stellar79 stellarai_war_economy_sustainable = yes '
         'OR = { stellarai_food_navy = no has_resource = { type = food amount > 650 } } '
         'OR = { stellarai_mineral_navy = no has_resource = { type = minerals amount > 650 } }',
         'Missing private fleet sustainability checks')
    consumers=[name for name in layers if 'mod/'+name+'/'+FOCUS in entries]
    need(consumers==['local_3610149307','sihai_local80'],'Unexpected Stellar trigger provider')
    raw=entries['mod/local_3610149307/'+FOCUS].decode('utf-8-sig').replace('\r\n','\n')
    private=entries['mod/sihai_local80/'+FOCUS].decode()
    insert='    sh128_alarm = yes\n    sh132_dispatch = yes\n    sh_mask80_stellar = yes\n    sh149_muster = yes\n    sh149_after_truce = yes\n'
    need(private.count(insert)==1 and private.replace(insert,'')==raw,
         'Changed a Stellar rule outside peacetime readiness')
    need(compact(one(one(masked(private),'stellarai_fleet_readiness_focus'),'OR'))==
         'sh128_alarm = yes sh132_dispatch = yes sh_mask80_stellar = yes sh149_muster = yes sh149_after_truce = yes stellarai_opportunity_ready = yes '
         'stellarai_science_lead_fleet_conversion = yes stellarai_should_rebuild_fleet = yes',
         'Check private budget dispatch')
    from prepare_war94 import GOALS, GATE, check_war_files
    for path in (GOALS,):
        need([n for n in layers if 'mod/'+n+'/'+path in entries]==['local_3610149307','sihai_local80'],
             'Review Stellar war file provider '+path)
    effective={}
    assembled={}
    for layer in layers:
        prefix='mod/'+layer+'/'
        for path,data in entries.items():
            if path.startswith(prefix+'common/war_goals/') and path.endswith('.txt'):
                effective[path[len(prefix):]]=data.decode('utf-8-sig')
            elif path.startswith(prefix+BUDGET+'/') and path.endswith('.txt'):
                assembled[path[len(prefix):]]=data.decode('utf-8-sig')
    check_refit_budgets(route, assembled)
    need([n for n in layers if 'mod/'+n+'/'+GATE in entries]==['local_3610149307'],
         'Shared strength gate must stay with Stellar')
    check_war_files(effective)
    print('Two private readiness inputs, both requiring fresh Stellar data and solvency.')


def mask_paths(stellar):
    # A saved role / old order is not evidence of a plan. The new record
    # must have one writer and cannot be manufactured by campaign loading.
    all_core='\n'.join(source(CORE,p.relative_to(CORE)) for p in CORE.rglob('*.txt'))
    effects=source(CORE,'common/scripted_effects/sihai_mask80.txt')
    for rel in ('scripted_effects/sihai_mask80','scripted_triggers/sihai_campaign','scripted_triggers/sihai_mask80'):
        need(compact(source(CORE,'common/'+rel+'.txt')).count('sh_mask87_direction = yes')==1,
             'Recheck role direction independently in readiness and both budgets')
    direction=one(source(CORE,'common/scripted_triggers/sihai_mask80.txt'),'sh_mask87_direction')
    contains(direction,'has_country_flag = sh_aim31_lab any_neighbor_country = {',
             'has_research_agreement = prev','is_in_federation_with = prev','is_hostile = prev')
    need(compact(direction).count('has_closed_borders = prev')==2,'Check both borders')
    internal=one(source(CORE,'common/scripted_triggers/sihai_mask80.txt'),'sh_mask128_internal')
    need(compact(internal)==compact('sh_mask80_hidden = yes used_naval_capacity_percent < 0.85 '
                                     'NOT = { has_country_flag = sh_mask88_bound }'),
         'Concealed shipbuilding must not depend on story aid')
    contains(direction,'sh_mask128_internal = yes')
    opening=one(one(effects,'sh_mask80_prepare'),'if')
    contains(one(opening,'limit'),'sh_mask87_direction = yes OR = { sh_mask128_internal = yes any_neighbor_country = {')
    contains(one(opening,'limit'),'sh_mask80_ready = yes sh_mode30_civil = yes sh_mask99_surplus = yes',
             'sh_free = yes','has_country_flag = sh_mask80_orders')
    contains(opening,'timed_flag_days_left = { flag = sh_mask88_intent value > 180 }',
             'flag = sh_mask88_bound days = 180 } } if = { limit = { has_country_flag = sh_mask88_bound sh_mask99_surplus = no }',
             'else_if = { limit = { has_country_flag = sh_mask88_bound } remove_country_flag = sh_mask88_bound }')
    contains(opening,'used_naval_capacity_percent < 0.85 sh_mask80_route = yes sh150_muster_yard = yes } '
             'remove_country_flag = sh_mask80_record set_timed_country_flag = { flag = sh_mask80_record days = 180 } set_timed_country_flag = { flag = sh_mask80_orders days = 180 }',
             'else_if = { limit = { used_naval_capacity_percent >= 0.85 } sh_mask99_muster = yes }',
             'flag = sh_mask81_rest days = 540 }')
    # One real ship input per primary branch. A food/mineral navy must
    # clear both balances, without borrowing the domestic alloy discount.
    surplus=one(source(CORE,'common/scripted_triggers/sihai_campaign.txt'),'sh_mask99_surplus')
    contains(surplus,'sh_aim31_edge sh166_alloy = yes has_resource = { type = alloys amount < 450 }',
             'NOR = { sh_cp46_short = { SPAN = 24 } sh_due46 = { GOOD = alloys MONTHS = 12 } }')
    lanes=[(key,compact(body)) for key,body in top(one(surplus,'OR'))]
    need(lanes==[
        ('AND','sh166_food = yes has_resource = { type = food amount > 650 } '
         'resource_income_compare = { resource = food value > 6 } '
         'OR = { sh166_needs_minerals = no has_resource = { type = minerals amount > 650 } }'),
        ('AND','sh166_mineral = yes has_resource = { type = minerals amount > 650 } '
         'resource_income_compare = { resource = minerals value > 6 }'),
        ('AND','sh166_alloy = yes OR = { has_resource = { type = alloys amount > 350 } '
         'AND = { sh_mask128_internal = yes has_resource = { type = alloys amount > 250 } '
         'resource_income_compare = { resource = alloys value > 8 } } } '
         'resource_income_compare = { resource = alloys value > 4 }')],
         'Review hidden fleet inputs and internal alloy allowance')
    contains(one(source(CORE,'common/scripted_triggers/sihai_mask80.txt'),'sh_mask80_stellar'),
             'sh_mask80_stock = yes sh_guard61_yard = yes')
    standby=one(effects,'sh_mask99_muster')
    contains(standby,'sh_mask99_line = yes','flag = sh_mask99_reserve@root days = 100',
             'flag = sh_mask99_standby days = 100','id = sihaiwater.9902 days = 90 scopes = { from = prev }')
    need(not any(key in standby for key in ('sh_mask80_orders','queue_actions','add_resource','create_ship')),
         'Standby must not request ship orders, steer fleets or mint resources')
    need(len(re.findall(r'\bset_(?:timed_)?country_flag\s*=\s*(?:\{\s*flag\s*=\s*)?sh_mask121_evidence\b',
                        all_core))==1,'Unexpected retrospective evidence writer')
    reveal=one(source(CORE,'common/scripted_effects/sihai_unmask80.txt'),'sh_mask80_reveal')
    gate=one(one(reveal,'if'),'limit')
    contains(gate,'sh_mask80_hidden = yes OR = { has_country_flag = sh_mask121_evidence',
             'NOT = { has_country_flag = sh_mask80_exposed }')
    need(compact(all_core).count('set_country_flag = sh_mask80_exposed')==1,
         'Exposure bypasses the evidence check')
    for path in ('events/sihai_unmask80.txt','events/sihai_mask80.txt'):
        contains(source(CORE,path),'sh_mask80_reveal = yes' if 'unmask' in path else 'sh_mask121_open = yes')
    for path,rule in [('sihai_campaign','sh_mask45_build'),('sihai_mask80','sh_mask80_stellar')]:
        arm=one(source(CORE,'common/scripted_triggers/'+path+'.txt'),rule)
        contains(arm,'has_country_flag = sh_mask80_orders has_country_flag = sh_mask80_record '
                 'sh_mask80_route = yes sh_mask80_ready = yes')
    need(compact(one(source(CORE,ROUTE),'sh_mask80_route'))=='always = no'
         and not (ADAPTER/ROUTE).exists() and not (ADAPTER/BUDGET).exists(),
         'Only the integrated Stellar budget can offer fleet construction')
    need(compact(all_core).count('sh_mask80_route = yes')==4,'Budget route leaked into unrelated decisions')
    contains(one(source(stellar,FOCUS),'stellarai_war_economy_sustainable'),
             'NOT = { stellarai_economic_crisis = yes }',
             'stellarai_food_navy = no resource_income_compare = { resource = food value > @stellarai_war_food_navy_income }',
             'stellarai_mineral_navy = no resource_income_compare = { resource = minerals value > @stellarai_war_mineral_navy_income }')
    print('Mask: one 720-day evidence writer, both exposure paths, old order blocked, public Stellar yields fleet spending.')


def audit(game,ws):
    meta=json.loads(text(game/'launcher-settings.json',game))
    need(meta.get('gameId')=='stellaris' and meta.get('rawVersion')=='v4.6.2'
         and '(9281)' in meta.get('version',''),'Expected 4.6.2 (9281)')
    stellar=subscription(ws,'3610149307','0.21.8','v4.6.2')
    budgets_and_plans(stellar)
    hook(stellar,game)
    personas(stellar,game)
    check_fleet_core()
    mask_paths(stellar)
    print('Static only. No guarantee of delivery, precedence, effective allocation, release or realized behavior.')


if __name__=='__main__':
    parser=ArgumentParser(description=__doc__)
    parser.add_argument('game',type=Path)
    parser.add_argument('workshop',type=Path)
    args=parser.parse_args()
    audit(args.game,args.workshop)
