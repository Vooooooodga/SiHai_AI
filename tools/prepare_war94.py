"""Local, reversible 4.6.2 integration. No forced wars or fleet orders."""
from check_espionage_stack import top
from prepare_dpe46 import block, compact, masked, need, read

STOCK='common/war_goals/00_war_goals.txt'
GOALS='common/war_goals/~stellarai_war_goals.txt'
GATE='common/inline_scripts/stellarai/war_goal_strength_gate.txt'
REPLACED={'wg_'+name for name in ('conquest','subjugation','tribute','humiliation',
                                  'force_ideology','megacorp_subjugate','hostile_takeover')}

# The goal evaluator already supplies the opponent as FROM. Never enter
# sh_w30_contact / can_declare_war again from inside that evaluator.
# The shorter ship request can expire before the war objective does.
PREFERENCE="""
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
            from = { is_country_type = default }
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
            OR = {
                has_country_flag = sh_aim31_edge
                relative_power = { who = from category = fleet value > equivalent }
            }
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
    gate=read(stellar,GATE,2089)
    hard='factor = 0\n\tis_at_war = no\n\tstellarai_knows_fleet_strength = { OTHER = from }\n\tstellarai_allies_too_strong = { OTHER = from }'
    need(gate.count(hard)==1 and compact(gate).count('factor=0')==3,'Review strength modifiers')
    soft=gate.replace(hard,hard.replace('factor = 0','factor = 0.40'),1)
    # Do not penalise or inspect an unobserved coalition. The solo
    # opportunity bonus must likewise not reveal classified treaty data.
    ally = 'factor = @stellarai_war_goal_allied_target_factor'
    easy = 'factor = @stellarai_war_goal_easy_target_factor'
    known = 'sh_trend_fresh = { PEER = from INTEL = diplomatic_pacts }'
    need(soft.count(ally)==1 and soft.count(easy)==1,'Review alliance weighting')
    soft = soft.replace(ally, ally+'\n\t'+known)
    solo = block(soft.split(easy,1)[1], 'from')
    need(compact(solo)=='from={NOR={has_federation=yesnum_defensive_pacts>0is_overlord=yes}}',
         'Review isolated target branch')
    soft = soft.replace(solo, '\t\t\tOR = {\n\t\t\t\tNOT = { '+known+' }\n'
                        '\t\t\t\tAND = { '+known+'\n'+solo+'\n\t\t\t\t}\n\t\t\t}', 1)
    line,=[line for line in weight.splitlines() if 'inline_script' in line]
    adjusted=weight.replace(line,soft.rstrip())[:-1]+PREFERENCE+'}'
    patched=raw.replace(action,action.replace(weight,adjusted,1),1)
    need(patched.count(PREFERENCE)==1 and patched.replace(adjusted,weight,1)==raw,
         'Only conquest scoring may change')
    return {GOALS:patched}


def check_war_files(files):
    """One effective definition for each offensive goal in either playset."""
    names=[k for rel,text in files.items() if rel.startswith('common/war_goals/')
           for k,_ in top(masked(text)) if k]
    need(all(names.count(k)==1 for k in REPLACED | {'wg_independence'}),
         'Ambiguous war goal providers')
    weight=block(block(files[GOALS],'wg_conquest'),'ai_weight')
    # Pact changes between the monthly muster check and scoring apply
    # immediately to SiHai's preference, without vetoing the base goal.
    obligations=compact(block(PREFERENCE,'NOR'))
    need(all(check in obligations for check in (
         'has_country_flag=sh121_oath@from','is_guaranteeing=from','has_truce=from',
         'has_defensive_pact=from','has_non_aggression_pact=from','is_in_federation_with=from',
         'has_commercial_pact=from','has_research_agreement=from')),
         'Missing current obligations in the target preference')
    need(weight.count(PREFERENCE)==1 and
         weight.count('factor = 0.40')==1 and compact(weight).count('factor=0is_at_war=no')==2 and
         weight.index('stellarai_allies_too_strong')<weight.index(PREFERENCE),'Review effective score and veto order')
    need(not any(word in weight for word in ('can_declare_war','sh_w30_still','sh_w30_contact',
         'sh_w30_target_valid','declare_war =','queue_actions','sh_w30_ship')),
         'Unsafe war evaluation dependency')
