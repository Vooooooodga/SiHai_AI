"""Private native treaty preferences for the 4.6.2 subject and full profiles."""
import re
from prepare_dpe46 import block, compact, masked, need

FILE='common/scripted_triggers/sihai_treaties97.txt'
# Acceptance points, then proposal factors. Only one row can apply to a pair.
# Harm, caution, constructive motive. A normal case keeps the upstream score.
TREATIES={
    'defensive_pact':        ((-35,0.1), (-20,0.25), (12,1.25)),
    'non_aggression_pact':   ((-8,0.5),(-3,0.8),   (8,1.15)),
    'commercial_pact':       ((-18,0.25),(-8,0.6), (8,1.2)),
    'research_agreement':    ((-22,0.25),(-12,0.5),(10,1.2)),
}

GATES="""# ROOT is the deciding AI. FROM is its diplomatic counterpart.
# Read the same bilateral history on both sides; never inspect a secret role.
sh97_pair = {
    exists = from
    sh_028_active = yes
    is_subject = no
    is_homicidal = no
    is_nomadic = no
    from = { is_country_type = default }
    has_communications = from
    NOR = { is_same_value = from is_at_war_with = from has_country_flag = sh_reset }
}
# Outbound only. The pair marker outlives cancellation, so it must
# never veto a proposal by itself. Do not inspect FROM's private plans.
# Mirror sh_muster_peer in this collection. A funding hold does not
# release the selected neighbour. A lost mandate does.
# A live claim always selects the harm row. No calls to can_declare_war
# or other diplomatic scores inside a diplomatic evaluation.
sh97_muster = {
    has_country_flag = sh_w30_committed
    has_country_flag = sh_w30_window
    exists = from
    has_country_flag = sh_w30_target@from
    is_neighbor_of = from
    has_claim = from
    NOT = { has_truce = from }
    sh201_mandate = yes
}
sh97_harm = {
    OR = {
        sh_hurt28_unresolved = { PEER = from }
        sh_attribution = { PEER = from }
        has_country_flag = sh_reneged@from
        has_country_flag = sh_incoming_claim@from
        has_claim = from
    }
}
sh97_caution = {
    OR = {
        sh_anchor79_limit = { PEER = from }
        sh_sensitive_link = { PEER = from }
        sh_disputed = { PEER = from }
        sh_style79_closed = yes
        AND = { is_democratic_authority = yes has_country_flag = sh_ratify79_hearing@from }
        AND = {
            is_fanatic_materialist = yes
            sh_trend_fresh = { PEER = from INTEL = ethics }
            from = { is_fanatic_spiritualist = yes }
        }
        AND = {
            is_xenophobe = yes
            NOT = { has_country_flag = sh_aid28_proven@from }
            NOT = { has_defensive_pact = from }
        }
    }
}
# Apply only to security commitments. Use the same access dispute as
# transit decisions. A dominant expansionist may also prefer a free hand
# against a weaker neighbour. An ally or actual military help prevents
# this latter inference, while threats and proven harm keep precedence.
sh97_security_caution = {
    OR = {
        sh97_caution = yes
        sh_reserve79 = { PEER = from }
        AND = {
            is_neighbor_of = from
            is_militarist = yes
            OR = {
                sh_style79_hegemony = yes
                has_valid_civic = civic_nationalistic_zeal
                AND = { is_authoritarian = yes OR = { is_imperial_authority = yes is_dictatorial_authority = yes } }
            }
            NOR = {
                has_country_flag = sh_aid28_proven@from
                is_in_federation_with = from
                has_defensive_pact = from
                is_guaranteeing = from
                has_truce = from
            }
            sh_trend_fresh = { PEER = from INTEL = relative_fleet }
            relative_power = { who = from category = fleet value > equivalent }
        }
    }
}
# Only the extra positive preference is restricted to a civil mandate.
# Losing a mandate never revokes an existing agreement.
sh97_constructive = {
    sh_mode30_civil = yes
    sh_ratify79_clear = { PEER = from }
    NOT = { has_country_flag = sh_domestic78_recent }
}
sh97_defensive_pact = {
    sh_anchor79_credit = { PEER = from }
    OR = {
        is_xenophile = yes
        has_valid_civic = civic_diplomatic_corps
        sh_style79_bloc = yes
        AND = {
            is_militarist = yes
            sh_trend_fresh = { PEER = from INTEL = relative_fleet }
            relative_power = { who = from category = fleet value <= equivalent }
        }
        AND = { is_imperial_authority = yes has_country_flag = sh_ratify80_archive@from }
    }
}
sh97_non_aggression_pact = {
    OR = {
        is_pacifist = yes
        AND = { is_xenophile = yes is_neighbor_of = from }
        AND = { has_valid_civic = civic_diplomatic_corps has_embassy = from }
    }
}
# The original agreement is still active. Use the recipient's own vote
# only for a complementary pact with the same partner. The existing
# constructive row already checks sh_ratify79_clear and all prior vetoes.
sh97_ratified = {
    has_country_flag = sh_ratify97_passed@from
    is_democratic_authority = yes
    has_country_flag = sh_ratify79_vote@from
    sh_ratify89_same = { PEER = from }
    sh_ratify89_open = { PEER = from }
    sh_pass37_consent = { PEER = from }
}
sh97_commercial_pact = {
    OR = {
        is_megacorp = yes
        has_valid_civic = civic_merchant_guilds
        sh_style79_trade = yes
        AND = { is_oligarchic_authority = yes has_country_flag = sh_aim31_exchange }
        AND = {
            has_country_flag = sh_ratify89_science@from
            has_research_agreement = from
            OR = { is_xenophile = yes has_valid_civic = civic_diplomatic_corps }
            sh97_ratified = yes
        }
    }
}
sh97_research_agreement = {
    OR = {
        has_valid_civic = civic_technocracy
        sh_style79_science = yes
        AND = { is_materialist = yes has_country_flag = sh_aim31_lab }
        AND = {
            has_country_flag = sh_ratify89_trade@from
            has_commercial_pact = from
            sh_direction34_lab_support = yes
            sh97_ratified = yes
        }
    }
}
"""


def treaty_scores(source, merged):
    need('sh97_' not in source,'Duplicate treaty adapter')
    for kind,scores in TREATIES.items():
        name='action_form_'+kind
        action=block(source,name)
        clean=masked(action)
        existing=merged and kind=='commercial_pact'
        need(source.count(action)==1 and 'AI_acceptance_base_value=-50' in compact(action)
             and len(re.findall(r'\bai_acceptance\s*=',clean,re.I))==int(existing)
             and not re.search(r'\bshould_ai_propose\s*=',clean,re.I),'Review native terms '+name)
        caution=('sh97_security_caution' if kind in ('defensive_pact','non_aggression_pact')
                 else 'sh97_caution')
        tests=('sh97_harm = yes',f'sh97_harm = no {caution} = yes',
               f'sh97_harm = no {caution} = no sh97_constructive = yes sh97_{kind} = yes')
        accept=propose=''
        # Reduce new offers toward an active military target, never veto.
        # Split the other harm rows without changing any acceptance score.
        split=kind!="defensive_pact"
        if split:
            propose+='\n        modifier = { factor = 0.1 sh97_pair = yes sh97_muster = yes }'
        for (points,factor),test in zip(scores,tests):
            gate='sh97_pair = yes '+test
            # Expanded Mods Base already rewards a corporate recipient.
            # Its acceptance bonus does not cover an outbound proposal.
            recipient=gate+(' is_megacorp = no' if existing and test==tests[2] else '')
            accept+='\n        modifier = { desc = SIHAI_PACT97_REASON add = '+str(points)+' '+recipient+' }'
            if split:
                gate+=' sh97_muster = no'
            propose+='\n        modifier = { factor = '+str(factor)+' '+gate+' }'
        # No explicit base: use the same modifier-only form as the native
        # subject proposal. Preserve upstream acceptance and every legal test.
        if existing:
            prior=block(action,'ai_acceptance')
            need('add=100is_megacorp=yes' in compact(prior),'Recheck corporate acceptance')
            updated=action.replace(prior,prior[:-1]+accept+'\n    }',1)
            addition=''
        else:
            updated=action
            addition='\n    ai_acceptance = {'+accept+'\n    }'
        tail=addition+'\n    should_ai_propose = {'+propose+'\n    }\n'
        updated=updated[:-1]+tail+'}'
        restored=updated.replace(tail,'',1)
        if existing:
            restored=restored.replace(accept+'\n    ','',1)
        need(restored==action and updated.count('sh97_pair = yes')==6+int(split),'Unexpected change '+name)
        source=source.replace(action,updated,1)
    return source
