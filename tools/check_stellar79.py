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
FLAG = 'sh_stellar_owner89'
OWNER = 'common/scripted_triggers/sihai_economy_owner89.txt'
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


def gate(body,expected,name):
    potential=one(body,'potential')
    clauses=[compact(b) for k,b in top(potential) if k=='NOT']
    need((FLAG+' = yes' in clauses)==expected
         and body.count(FLAG)==int(expected), 'Unexpected exclusion: '+name)
    need(any(x in compact(potential) for x in ('has_global_flag = sh_runtime40_ready', 'sh_local45_gate = yes')),
         'Review budget eligibility: '+name)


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
    for base,condition in [(CORE,'always = no'),(ADAPTER,'stellarai_managed_empire = yes')]:
        need(compact(one(source(base,OWNER),FLAG))==condition,'Unexpected economic authority')
    ours,theirs=budgets(CORE),budgets(stellar)
    common=set(ours.values()) & set(theirs.values())
    need(not ours.keys() & theirs.keys(),'Same-key budget override needs review')
    need((len(ours),len(theirs),len(common))==(64,56,17),'Changed budget inventory')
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
        gate(body,key not in diplomacy,key)
        checked.add(key)
    shared={k for k,v in ours.items() if v in common}
    delegated=set(ours)-set(diplomacy)
    need(checked==ours.keys() and len(delegated)==60 and len(shared)==37
         and shared<=delegated, 'Unexpected active budget set')
    print('Budget: 64 Sihai vs 56 Stellar, 17 shared resource/type/category tuples, '
          '60 excluded (all 37 shared plus 23 indirect), four diplomatic bids retained.')
    theirs={name for name,_ in rows(read(stellar,PLANS))}
    plans=rows(read(CORE,PLANS))
    need(len(theirs)==6 and {k for k,_ in plans}==theirs,'Changed plan keys')
    count=0
    for name,plan in plans:
        # Only direct subplans can be gated in the Sihai additions.
        need(not re.search(r'\binline_script\s*=',plan),'Review indirect plan: '+name)
        for key,body in top(plan):
            need(key=='subplan','Unexpected plan member: '+key)
            gate(body,True,name)
            count+=1
    need(count==114,'Changed subplan count')
    print('Plans: six shared keys, 114 Sihai subplans excluded for managed empires, independent of refresh timing.')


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


def check_private(entries,order):
    # Require real files in the assembled order, not just source templates.
    layers=[Path(name).stem for name in order]
    need([name for name in layers if 'mod/'+name+'/'+OWNER in entries]==['sihai','sihai_stellar'],
         'Expected Stellar to own economics from day one')
    need(compact(one(entries['mod/sihai_stellar/'+OWNER].decode(),FLAG))=='stellarai_managed_empire = yes',
         'Wrong staged economic authority')
    paths=[name for name in layers if 'mod/'+name+'/'+ROUTE in entries]
    need(paths==['sihai','sihai_stellar','sihai_local80'],'Unexpected route precedence')
    route=entries['mod/sihai_local80/'+ROUTE].decode()
    need(compact(one(route,'sh_mask80_route'))==
         'has_country_flag = sh_stellar79 stellarai_war_economy_sustainable = yes '
         'OR = { stellarai_food_navy = no has_resource = { type = food amount > 650 } } '
         'OR = { stellarai_mineral_navy = no has_resource = { type = minerals amount > 650 } }',
         'Missing private fleet sustainability checks')
    consumers=[name for name in layers if 'mod/'+name+'/'+FOCUS in entries]
    need(consumers==['local_3610149307','sihai_local80'],'Unexpected Stellar trigger provider')
    raw=entries['mod/local_3610149307/'+FOCUS].decode('utf-8-sig').replace('\r\n','\n')
    private=entries['mod/sihai_local80/'+FOCUS].decode()
    insert='    sh_mask80_stellar = yes\n    AND = { sh_mask80_route = yes sh_stellar_owner89 = yes has_country_flag = sh_w30_ship sh_mode30_muster = yes NOT = { has_country_flag = sh_w30_hold } sh_posture42_hold = no sh_arm43_funds = yes sh_w30_ready = yes }\n'
    need(private.count(insert)==1 and private.replace(insert,'')==raw,
         'Changed a Stellar rule outside peacetime readiness')
    need(compact(one(one(masked(private),'stellarai_fleet_readiness_focus'),'OR'))==
         'sh_mask80_stellar = yes AND = { sh_mask80_route = yes sh_stellar_owner89 = yes has_country_flag = sh_w30_ship sh_mode30_muster = yes NOT = { has_country_flag = sh_w30_hold } sh_posture42_hold = no sh_arm43_funds = yes sh_w30_ready = yes } stellarai_opportunity_ready = yes '
         'stellarai_science_lead_fleet_conversion = yes stellarai_should_rebuild_fleet = yes',
         'Check private budget dispatch')
    from prepare_war94 import GOALS, GATE, check_war_files
    for path in (GOALS,):
        need([n for n in layers if 'mod/'+n+'/'+path in entries]==['local_3610149307','sihai_local80'],
             'Review Stellar war file provider '+path)
    effective={}
    for layer in layers:
        prefix='mod/'+layer+'/'
        for path,data in entries.items():
            if path.startswith(prefix+'common/war_goals/') and path.endswith('.txt'):
                effective[path[len(prefix):]]=data.decode('utf-8-sig')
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
    opening=one(one(effects,'sh_mask80_prepare'),'if')
    contains(one(opening,'limit'),'sh_mask80_ready = yes sh_mode30_civil = yes sh_mask99_surplus = yes',
             'sh_free = yes','has_country_flag = sh_mask80_orders')
    contains(opening,'used_naval_capacity_percent < 0.85 sh_mask80_route = yes sh_yard_alternative = yes } '
             'set_timed_country_flag = { flag = sh_mask80_orders days = 180 }',
             'else_if = { limit = { used_naval_capacity_percent >= 0.85 } sh_mask99_muster = yes }',
             'remove_country_flag = sh_mask80_record set_timed_country_flag = { flag = sh_mask80_record days = 720 }')
    standby=one(effects,'sh_mask99_muster')
    contains(standby,'sh_mask99_line = yes','flag = sh_mask99_reserve@root days = 100',
             'flag = sh_mask99_standby days = 100','id = sihaiwater.9902 days = 90 scopes = { from = prev }')
    need(not any(key in standby for key in ('sh_mask80_orders','queue_actions','add_resource','create_ship')),
         'Standby must not request ship orders, steer fleets or mint resources')
    need(len(re.findall(r'\bset_(?:timed_)?country_flag\s*=\s*(?:\{\s*flag\s*=\s*)?sh_mask80_record\b',
                        all_core))==1,'Unexpected retrospective evidence writer')
    reveal=one(source(CORE,'common/scripted_effects/sihai_unmask80.txt'),'sh_mask80_reveal')
    gate=one(one(reveal,'if'),'limit')
    contains(gate,'sh_mask80_hidden = yes has_country_flag = sh_mask80_record',
             'NOT = { has_country_flag = sh_mask80_exposed }')
    need(compact(all_core).count('set_country_flag = sh_mask80_exposed')==1,
         'Exposure bypasses the evidence check')
    for path in ('events/sihai_unmask80.txt','events/sihai_mask80.txt'):
        contains(source(CORE,path),'sh_mask80_reveal = yes')
    for path,rule in [('sihai_campaign','sh_mask45_build'),('sihai_mask80','sh_mask80_stellar')]:
        arm=one(source(CORE,'common/scripted_triggers/'+path+'.txt'),rule)
        contains(arm,'has_country_flag = sh_mask80_orders has_country_flag = sh_mask80_record '
                 'sh_mask80_route = yes sh_mask80_ready = yes')
    contains(one(source(CORE,ROUTE),'sh_mask80_route'),
             'NOT = { has_country_flag = sh_stellar79 } uses_fauna_ship_sizes = no',
             'NOT = { AND = { has_ascension_perk = ap_become_the_crisis has_crisis_level = crisis_level_2 } }')
    need(compact(one(source(ADAPTER,ROUTE),'sh_mask80_route'))=='always = no'
         and not (ADAPTER/BUDGET).exists(), 'Public Stellar must not write a second budget')
    need(compact(all_core).count('sh_mask80_route = yes')==3,'Budget route leaked into unrelated decisions')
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
    mask_paths(stellar)
    print('Static only. No guarantee of delivery, precedence, effective allocation, release or realized behavior.')


if __name__=='__main__':
    parser=ArgumentParser(description=__doc__)
    parser.add_argument('game',type=Path)
    parser.add_argument('workshop',type=Path)
    args=parser.parse_args()
    audit(args.game,args.workshop)
