"""Local, reversible 4.6.2 integration. No forced wars or fleet orders."""
from pathlib import Path
import re

from check_espionage_stack import top
from prepare_dpe46 import block, compact, masked, need, read

STOCK='common/war_goals/00_war_goals.txt'
GOALS='common/war_goals/~stellarai_war_goals.txt'
GATE='common/inline_scripts/stellarai/war_goal_strength_gate.txt'
REPLACED={'wg_'+name for name in ('conquest','subjugation','tribute','humiliation',
                                  'force_ideology','megacorp_subjugate','hostile_takeover')}


def _economy(peer, combined, fresh):
    """The conquest veto and the separate economy discount use different intel."""
    tests=['is_at_war = no']
    if combined:
        tests.append('stellarai_knows_fleet_strength = { OTHER = '+peer+' }')
    tests.append('has_intel_level = { who = '+peer+' category = economy level = 1 }')
    if fresh:
        tests.append('sh_trend_fresh = { PEER = '+peer+' INTEL = intel_economy_relative_power }')
        if combined:
            tests.append('sh_trend_fresh = { PEER = '+peer+' INTEL = relative_power }')
    if combined:
        tests.append('relative_power = { who = '+peer+' category = fleet value < superior }')
    axis='all' if combined else 'economy'
    tests.append('relative_power = { who = '+peer+' category = '+axis+' value <= inferior }')
    return tests


def _check_economy(text, fresh):
    modifiers=[compact(body) for key,body in top(masked(text)) if key=='modifier']
    for combined,factor in ((True,'0'), (False,'@stellarai_war_goal_bigger_economy_factor')):
        wanted=compact('factor = '+factor+' '+' '.join(_economy('from',combined,fresh)))
        need(modifiers.count(wanted)==1,'Review conquest economic comparison')
    need(compact(text).count('has_intel_level={who=fromcategory=economylevel=1}')==2,
         'Unexpected number of conquest economic comparisons')


def _gate(stellar):
    gate=read(stellar,GATE,2089)
    _check_economy(gate,False)
    return gate


def _viable_rule():
    # Use the very same country-side test as the zero modifier, not the
    # discount. The collection also makes Stellar's fleet check current.
    tests='\n        '.join(_economy('$PEER$',True,True))
    return 'sh_w145_viable = {\n    NAND = {\n        '+tests+'\n    }\n}'


def check_viable(text):
    need(compact(block(text,'^sh_w145_viable'))==compact(_viable_rule()),
         'Conquest veto not mirrored by target selection')
    need(compact(block(text,'^sh198_no_bloc'))==
         'sh198_no_bloc={NOR={num_defensive_pacts>0has_federation=yesis_overlord=yesis_subject=yes}}',
         'Missing relationship checks shared by muster and conquest')



# Only include the Stellar variant in behaviours shared by both personalities.
# It does not inherit the late conquest or crisis-fighting role.
_CRUSADER = 'has_ai_personality = democratic_crusaders'
_OPENING = ('OR = { '+_CRUSADER+' AND = { years_passed < 41 is_at_war = no '
            'has_ai_personality = expansionists_democratic_crusaders } }')
_CRUSADER_SLOTS = {
    'common/game_rules/expanded_undercoat_rules.txt': ('can_add_claim',),
    'common/scripted_triggers/sihai_mandate.txt': ('sh_claim146_policy',),
    'common/ai_espionage/operations/00_base_policies.txt': ('spy_policy_change_ethics', 'pre_ftl_subtlety_policy'),
}


def opening_crusaders(entries, order):
    """Change four checks in the generated profile. No optional ID in the core."""
    def provider(rel):
        for descriptor in reversed(order):
            path = descriptor[:-4]+'/'+rel
            if path in entries:
                return path
        raise ValueError('Missing crusader integration input '+rel)

    for name,filename in (('democratic_crusaders', '00_personalities.txt'),
                          ('expansionists_democratic_crusaders', 'stellarai_expansionists_personalities.txt')):
        profile = block(entries[provider('common/personalities/'+filename)].decode(), '^'+name)
        shared = compact(block(profile, 'behaviour'))
        need('liberator=yes' in shared and 'infiltrator=yes' in shared,
             'Review shared crusader roles '+name)
        if name.startswith('expansionists_'):
            need('years_passed<41is_at_war=no' in compact(block(profile, 'allow')),
                 'Review Stellar opening personality duration')
    for rel,slots in _CRUSADER_SLOTS.items():
        path = provider(rel)
        source = entries[path].decode()
        for key in slots:
            original = block(source, '^'+key)
            need(original.count(_CRUSADER)==1 and 'expansionists_democratic_crusaders' not in original,
                 'Review democratic crusader rule '+key)
            if len(slots)==1:
                need('has_policy_flag=liberation_wars' in compact(original) and
                     'has_valid_ai_personality=yes'+compact(_CRUSADER) in compact(original),
                     'Review liberation war gate '+key)
            source = source.replace(original,original.replace(_CRUSADER,_OPENING,1),1)
        entries[path] = source.encode()



def check_renunciation(base):
    """The system owner records a per-claimant veto in the EED rule."""
    deal=block(read(base,'common/tradable_actions/diplo_tradable_actions.txt'),'^trade_action_renounce_claims')
    start=compact(block(deal,'on_traded_effect'))
    end=compact(block(deal,'on_deal_ended_sender_effect'))
    for side in ('from','prev'):
        for action,body in (('set_timed_country_flag={flag=renounced_claims@'+side+'days=3600}',start),
                            ('remove_country_flag=renounced_claims@'+side,end)):
            expected=action if side=='from' else 'FROM={'+action+'}'
            need(body.count(expected)==1,'Review EED renunciation lifetime and parties')
    rule=block(read(base,'common/game_rules/expanded_undercoat_rules.txt'),'^can_add_claim')
    need(compact(rule).count('exists=ownerowner={NOT={has_country_flag=renounced_claims@ROOT}}')==1,
         'Review EED claim veto on system owner')
    for rel,slots in _CRUSADER_SLOTS.items():
        for key in slots:
            actual = compact(block(read(base,rel), '^'+key))
            need(actual.count(compact(_OPENING))==1, 'Missing opening crusader option '+key)


def viable(source, stellar):
    """Patch only the collection's country trigger. The core stays independent."""
    _gate(stellar)
    stub=block(source,'^sh_w145_viable')
    need(compact(stub)=='sh_w145_viable={exists=$PEER$}', 'Unexpected standalone conquest gate')
    result=source.replace(stub,_viable_rule(),1)
    check_viable(result)
    return result


def preference():
    # The monthly check can lag a lapsed rivalry or a withdrawn grievance.
    # Copy the power, motive and cost tests into the score, never the recursive
    # can_declare_war call. The attacking country now sees the peer as FROM.
    plan=read(Path(__file__).resolve().parents[1]/'mod/sihai','common/scripted_triggers/sihai_plan.txt')
    (_,contact),=top(masked(block(plan,'sh_w30_contact')))
    actor,=[b for k,b in top(contact) if k=='root' and 'can_declare_war' in b]
    power,motive,cost=[b for k,b in top(actor) if k=='OR']
    need(compact(power).startswith('has_country_flag=sh_aim31_edge') and
         compact(motive).startswith('has_country_flag=sh_incoming_claim@prev') and
         compact(cost).startswith('NOT={has_country_flag=sh_w30_costly@prev}'),
         'Review current muster target conditions')
    allowed={'OR','AND','NOT','has_country_flag','has_rival','relative_power','who','category','value',
             'is_fanatic_militarist','is_militarist','is_authoritarian','is_xenophobe','has_valid_civic',
             'is_imperial_authority','is_dictatorial_authority','check_variable','which'}
    tests='\n'.join('        OR = {'+body+'}' for body in (power,motive,cost))
    # Only this non-recursive, one-peer predicate can follow the scope
    # translation into the war score. Check its body against the same list.
    arm='sh150_frontier_interest = { PEER = prev }'
    (_,frontier),=top(masked(block(plan,'^sh150_frontier_interest')))
    need(motive.count(arm)==1 and tests.count(arm)==1 and
         set(re.findall(r'\b(\w+)\s*=',frontier)) <= allowed | {'NOR'} and
         not re.search(r'\b(root|from|prev|prevprev|this)\b',frontier),
         'Review frontier motive dependency')
    need(set(re.findall(r'\b(\w+)\s*=',tests.replace(arm,''))) <= allowed and
         not re.search(r'\b(root|from|prevprev|this)\b',tests),'Unexpected muster score dependency')
    current='\n'.join('    '+line.rstrip() for line in re.sub(r'\bprev\b','from',tests).splitlines() if line.strip())
    return """
        modifier = {
            factor = 1.5
            has_country_flag = sh_w30_committed
            exists = from
            has_country_flag = sh_w30_target@from
            has_country_flag = sh_w30_window
            NOT = { has_country_flag = sh_w30_hold }
            sh_mode30_muster = yes
            stellarai_managed_empire = yes
            has_country_flag = sh_stellar79
            is_neighbor_of = from
            has_claim = from
            from = { is_country_type = default has_communications = prev }
            NOR = {
                has_country_flag = sh121_oath@from
                is_guaranteeing = from
                has_truce = from
                has_defensive_pact = from
                has_non_aggression_pact = from
                is_in_federation_with = from
                has_commercial_pact = from
                has_research_agreement = from
            }
            sh_trend_fresh = { PEER = from INTEL = relative_fleet }
            relative_power = { who = from category = fleet value >= equivalent }
"""+current+"""
            sh_posture42_hold = no
            sh_w30_ready = yes
        }
    """


def stock_fallback(game):
    # Full collection supplies its own merged stock file (FunEFork). The
    # small playset also needs exactly one provider per offensive war goal.
    src=read(game,STOCK,52390)
    names=[k for k,_ in top(masked(src))]
    for name in sorted(REPLACED):
        need(names.count(name)==1,'Review stock goal '+name)
        src=src.replace(block(src,name),'',1)
    need([k for k,_ in top(masked(src))]==[k for k in names if k not in REPLACED],
         'Unexpected stock war goal change')
    return src


def conquest(stellar):
    raw=read(stellar,GOALS,21797)
    goals=[k for k,_ in top(masked(raw))]
    need(len(goals)==7 and set(goals)==REPLACED,'Review offensive war goals')
    action=block(raw,'wg_conquest')
    weight=block(action,'ai_weight')
    need(compact(weight)=='ai_weight={weight=2inline_script=}' and
         weight.count('"stellarai/war_goal_strength_gate"')==1 and
         'casus_belli=cb_claim' in compact(action),'Review conquest score')
    # Expand only the conquest call in the local build. Keep the shared
    # provider and the six other callers byte-for-byte unchanged.
    gate=_gate(stellar)
    hard='factor = 0\n\tis_at_war = no\n\tstellarai_knows_fleet_strength = { OTHER = from }\n\tstellarai_allies_too_strong = { OTHER = from }'
    need(gate.count(hard)==1 and compact(gate).count('factor=0')==3,'Review strength modifiers')
    soft=gate.replace(hard,hard.replace('factor = 0','factor = 0.40'),1)
    for combined in (True,False):
        old='\n\t'.join(_economy('from',combined,False))
        new='\n\t'.join(_economy('from',combined,True))
        need(soft.count(old)==1,'Unexpected conquest economy layout')
        soft=soft.replace(old,new,1)
    _check_economy(soft,True)
    # Unknown pacts still get Stellar's ordinary solo assumption. With
    # current evidence both stages use the same four relationship checks.
    ally = 'factor = @stellarai_war_goal_allied_target_factor'
    easy = 'factor = @stellarai_war_goal_easy_target_factor'
    known = 'sh_trend_fresh = { PEER = from INTEL = diplomatic_pacts }'
    need(soft.count(ally)==1 and soft.count(easy)==1,'Review alliance weighting')
    soft = soft.replace(ally, ally+'\n\t'+known)
    solo = block(soft.split(easy,1)[1], 'from')
    need(compact(solo)=='from={NOR={has_federation=yesnum_defensive_pacts>0is_overlord=yes}}',
         'Review isolated target branch')
    need(soft.count(solo)==1, 'Ambiguous isolated target branch')
    indent=solo[:len(solo)-len(solo.lstrip())]
    soft = soft.replace(solo, indent+'if = { limit = { '+known+' } from = { sh198_no_bloc = yes } }\n'
                        +indent+'else = { always = yes }', 1)
    line,=[line for line in weight.splitlines() if 'inline_script' in line]
    extra=preference()
    adjusted=weight.replace(line,soft.rstrip())[:-1]+extra+'}'
    patched=raw.replace(action,action.replace(weight,adjusted,1),1)
    need(patched.count(extra)==1 and patched.replace(adjusted,weight,1)==raw,
         'Only conquest scoring may change')
    return {GOALS:patched}


def check_war_files(files):
    """One effective definition for each offensive goal in either playset."""
    names=[k for rel,text in files.items() if rel.startswith('common/war_goals/')
           for k,_ in top(masked(text)) if k]
    need(all(names.count(k)==1 for k in REPLACED | {'wg_independence'}),
         'Ambiguous war goal providers')
    weight=block(block(files[GOALS],'wg_conquest'),'ai_weight')
    (_,body),=top(masked(weight))
    _check_economy(body,True)
    need(compact(weight).count('if={limit={sh_trend_fresh={PEER=fromINTEL=diplomatic_pacts}}'
                               'from={sh198_no_bloc=yes}}else={always=yes}')==1
         and 'sh198_caution' not in weight and 'sh198_opening' not in weight,
         'Review treaty visibility or repeated muster modifiers in conquest scoring')
    # Pact changes between the monthly muster check and scoring apply
    # immediately to SiHai's preference, without vetoing the base goal.
    extra=preference()
    obligations=compact(block(extra,'NOR'))
    need(all(check in obligations for check in (
         'has_country_flag=sh121_oath@from','is_guaranteeing=from','has_truce=from',
         'has_defensive_pact=from','has_non_aggression_pact=from','is_in_federation_with=from',
         'has_commercial_pact=from','has_research_agreement=from')),
         'Missing current obligations in the target preference')
    need(weight.count(extra)==1 and compact(extra).count('sh150_frontier_interest={PEER=from}')==1 and
         weight.count('factor = 0.40')==1 and compact(weight).count('factor=0is_at_war=no')==2 and
         weight.index('stellarai_allies_too_strong')<weight.index(extra),'Review effective score and veto order')
    need(not any(word in weight for word in ('can_declare_war','sh_w30_still','sh_w30_contact',
         'sh_w30_target_valid','declare_war =','queue_actions','sh_w30_ship')),
         'Unsafe war evaluation dependency')
