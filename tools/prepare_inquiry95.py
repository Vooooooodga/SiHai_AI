"""Share one live verification check between EED/CCO and the inquiry menu."""
import re
from check_espionage_stack import BID_SLOTS, STRATEGIES, POLICIES, top, menu
from prepare_dpe46 import block, compact, masked, need
from prepare_owners80 import PREFIX
from prepare_operations92 import ADAPTER

PEACE = {
    '00_base_strategies.txt': ('default_empire', 'agro_empire', 'corp_empire', 'diplo_empire'),
    '01_federation_members.txt': ('federation_empire', 'agro_federation_empire',
                                   'corp_federation_empire', 'diplo_federation_empire'),
}

SPECIAL_INQUIRY = {
    '00_base_strategies.txt': ('crisis_empire',),
    '00_empire_strategies.txt': ('emperor_empire', 'insurrectionist_empire'),
}


def special_inquiry_slots(text, names, live):
    """Prefer an existing staffed nomination in both its network and action menu."""
    for name in names:
        original = block(text, name)
        network = block(original, 'network_weight')
        # These three menus have positive priorities and a proximity bonus.
        # Never append a positive term after an unreviewed upstream veto.
        branches = list(top(masked(network).split('{',1)[1][:-1]))
        expected = {'crisis_empire': ['100'], 'emperor_empire': ['9'],
                    'insurrectionist_empire': ['100', '9']}[name] + ['10', '5']
        awards = ['weight='+n for n in expected]+['factor=2']
        need(compact(network) == 'network_weight={'+''.join(k+'={'+compact(body)+'}' for k,body in branches)+'}'
             and len(branches)==len(awards)
             and all(k=='modifier' and compact(body).endswith(award)
                     and len(re.findall(r'\b(?:weight|factor|add|base|mult|subtract|set)\s*=',body))==1
                     for (k,body),award in zip(branches,awards)),
             'Review special network eligibility '+name)
        # Same ten points as an ordinary live inquiry. Keep the upstream
        # 100-point objectives and do not open a posting or a new mission.
        preference = '\n\t\tmodifier = { '+live+' add = 10 }\n\t'
        revised = original.replace(network,network[:-1]+preference+'}',1)
        for action, old, new in (
            ('operation_gather_information', 'fix_chance_10', 'sh_special_probe'),
            ('operation_steal_technology', 'spy_policy_steal_technology', 'sh118_tech'),
        ):
            slot = block(block(revised, 'operations'), action)
            need(compact(slot) == action+'={operation_policy='+old+'target_value={min=1}}'
                 and slot.count(old) == 1, 'Review existing '+name+' slot '+action)
            revised = revised.replace(slot, slot.replace(old, new), 1)
        need(revised.count(preference)==1 and revised.replace(preference, '', 1)
             .replace('sh_special_probe', 'fix_chance_10')
             .replace('sh118_tech', 'spy_policy_steal_technology') == original,
             'Unexpected changes outside special inquiry slots '+name)
        text = text.replace(original, revised, 1)
    return text


def _staffing_terms(guard):
    # A pending assignment is visible before the leader joins the
    # network. Only the same target's posting is already spoken for.
    return ('OR = { sh_probe28_station = yes AND = { NOT = { exists = leader } '
            'owner = { '+guard+' sh79_post_spare = yes '
            'NOT = { any_envoy = { has_envoy_task = { task = spy_network target = prevprev.target } } } } } }')


def partner_terms(inquiry):
    # An operation score cannot help recruit the envoy it requires.
    # Keep the shared menus aligned with the inquiry's network weight.
    posting=block(block(inquiry,'network_weight'),'modifier')
    partner='sh79_network = yes '+_staffing_terms('has_country_flag = sh79_post')
    need(compact(posting)=='modifier={'+compact(partner)+'weight=20}',
         'Review partner posting and staffed network guards')
    return partner


def _direct_network_terms():
    # A direct bid may keep a growing network or suggest an idle envoy. Only the
    # operation policy tests level and spy power. Check the live pair before
    # funding, and keep these calls inline within the trigger depth budget.
    return ('sh114_context = yes is_running_espionage_operation = no '
             'owner = { sh_observer28_pair = { PEER = prev.target } '
             'NOT = { sh_probe62_pause = { PEER = prev.target } } sh78_funded = yes } '
             + _staffing_terms('sh79_clear = yes'))


def watch_network_terms():
    """The observer locates this exact predicate inside the real network score."""
    return 'sh166_verify = yes ' + _direct_network_terms()


def watch_gather_terms():
    """The two mutually exclusive WATCH bids in the actual gather menu."""
    return {label: 'sh166_blind_bid = yes sh114_can_probe = yes sh114_security = '+flag
            for label, flag in (('security', 'yes'), ('inquiry', 'no'))}


def treaty_gather_terms():
    # Only the operation bid needs an assigned envoy and a usable network.
    # The creation callback cannot replay either the cost or the idle test.
    return ('sh114_can_probe = yes sh114_security = no sh166_blind_bid = no '
            'sh211_pact_bid = yes')


def network_preference(strategy, probe, partner):
    """Score one network once, before a peaceful menu chooses an operation."""
    # Only count hostile bids with an actual operation slot in this menu.
    # Checking a bid does not grant permission to run its operation.
    bids = ['AND = { has_spynetwork_flag = sh86_bid_'+name+' sh78_'+name+' = yes }'
            for name, (_, _, menus) in BID_SLOTS.items() if strategy in menus]
    need(bids, 'Review peaceful espionage menu '+strategy)
    watch = watch_network_terms()
    # Ask for the same missing fleet report before the envoy arrives. A
    # general personality trait alone must not elevate every neighbour.
    security = ('exists = owner exists = target owner = { '
                'OR = { sh_mask121_invader = { PEER = prev.target } '
                'has_country_flag = sh_incoming_claim@prev.target has_country_flag = sh_watch79@prev.target '
                'has_claim = prev.target has_rival = prev.target sh_attribution = { PEER = prev.target } } '
                'NOR = { has_country_flag = sh120_reserved@prev.target has_country_flag = sh120_review@prev.target } } '
                'sh114_security = yes')
    # One score per network. A live inquiry gets the stock rival weight.
    # A concurrent hostile bid cannot add a second score. Direct bids
    # exclude both nomination windows, and share one staffing check.
    def bid(points, *reasons):
        return ('\n\t\tmodifier = {\n'
                '\t\t\texists = owner exists = target owner = { NOT = { is_in_federation_with = prev.target } }\n'
                '\t\t\tOR = {\n'+''.join('\t\t\t\tAND = { '+r+' }\n' for r in reasons)+
                '\t\t\t}\n\t\t\tweight = '+str(points)+'\n\t\t}\n\t')
    hostile = ('has_spynetwork_flag = sh78_nominated sh78_live = yes '
               'NAND = { has_spynetwork_flag = sh86_bid_probe sh78_probe = yes } '
               'OR = { '+' '.join(bids)+' }')
    other = ('OR = { AND = { '+security+' } sh211_pact_interest = yes } '
             'sh166_verify = no '+_direct_network_terms())
    return bid(10, partner, probe, watch) + bid(5, hostile, other)


def direct_inquiry_funding(entries):
    """Share the one inquiry allocation with the collection's direct bids."""
    path = ADAPTER+'common/scripted_triggers/sihai_inquiry90.txt'
    source = entries[path].decode()
    gate = 'OR = { has_country_flag = sh78_window has_country_flag = sh79_partner }'
    # Neither direct bid can have a nomination (sh114_context). Limit the
    # budget lookup to active watches and frontier planning. The country
    # flag alone never authorizes an allocation.
    active = """OR = {
        has_country_flag = sh78_window
        has_country_flag = sh79_partner
        AND = {
            OR = { has_country_flag = sh166_watch has_country_flag = sh_aim31_edge }
            is_playable = yes
            is_galactic_emperor = no
            is_homicidal = no
            NOT = { has_ascension_perk = ap_become_the_crisis }
        }
    }"""
    # Two networks can independently qualify. Test cardinality instead of
    # assuming that all qualifying networks refer to one nominated target.
    shared = block(block(block(source, 'sh90_inquiry'), 'NOR'), 'any_spynetwork')
    single = """        count_spynetwork = {
            count >= 2
            limit = { owner = { is_same_value = root } exists = leader }
        }"""
    nomination = """        sh90_case = yes
        is_spynetwork_level >= 10
        has_available_spy_power >= 10"""
    need(source.count(gate)==1 and compact(shared)==
         'any_spynetwork={owner={is_same_value=root}exists=leadersh90_case=no}'
         and source.count(nomination)==1, 'Review direct investigation funding')
    # Keep direct bids beside the nomination. Routing them through sh90_case
    # would exceed the trigger depth margin. sh114_can_probe requires the
    # same live posting, idle network, level and available power as the menu.
    eligible = """        OR = {
            AND = { sh90_case = yes is_spynetwork_level >= 10 has_available_spy_power >= 10 }
            AND = {
                sh114_can_probe = yes
                OR = {
                    sh166_blind_bid = yes
                    AND = { owner = { has_country_flag = sh_aim31_edge } sh211_pact_bid = yes }
                }
            }
        }"""
    entries[path] = (source.replace(gate, active, 1).replace(shared, single, 1)
                     .replace(nomination, eligible, 1)).encode()


# These are spy-network weights. Do not zero a country's strategy, block
# another target, touch a running operation or alter any action's cost.
# Copy the policy conditions at generation time. Wrapping sh79_network
# in one more trigger would exceed our eight-level budget including stock.
def prepare(entries, order):
    need(order[-1]=='mod/sihai_local80.mod', 'Review final network provider')
    inquiry=entries[ADAPTER+STRATEGIES+'/sihai_partner79.txt'].decode()
    need(list(menu(top(masked(inquiry))))==[
        ('sh79_partner_inquiry','operation_gather_information','sh79_policy_partner')],
        'Verification must only gather information')
    triggers=ADAPTER+'common/scripted_triggers/sihai_partner79.txt'
    gates=entries[triggers].decode()
    need(compact(block(gates,'sh79_network'))==
         'sh79_network={exists=ownerexists=targetowner={has_country_flag=sh79_partner'
         'sh79_clear=yessh78_funded=yessh79_same={PEER=prev.target}}is_running_espionage_operation=no}',
         'Review funding, target and cancellation guards')
    path=ADAPTER+POLICIES+'/sihai_partner79.txt'
    policy=entries[path].decode()
    check=block(policy,'modifier')
    need(compact(check)=='modifier={sh79_network=yessh_probe28_station=yesis_spynetwork_level>=10'
         'has_available_spy_power>=10weight=15}', 'Review gather eligibility')
    conditions=check.split('{',1)[1].split('weight = 15')[0].strip()
    need(compact(conditions)+'weight=15}'==compact(check).split('{',1)[1],
         'Unexpected inquiry policy layout')
    # Short-circuit unrelated networks before the full funding checks.
    pair='exists = owner exists = target owner = { has_country_flag = sh79_partner has_country_flag = sh79_peer@prev.target } '
    ready=pair+conditions
    partner=partner_terms(inquiry)
    # Only inspect the selected network, after the observer and subject
    # identities have been recorded. No new monthly scan or country flags.
    event=ADAPTER+'events/sihai_covert78.txt'
    source=entries[event].decode()
    staff='else = { log = "SIHAI79 PARTNER proposed staffed" }\n                    }'
    need(source.count(staff)==1,'Review staffed nomination scope')
    note='\n                    if = { limit = { '+ready+' } log = "SIHAI95 VERIFY ready [Root.GetName] / [This.Target.GetName]" }'
    entries[event]=source.replace(staff,staff+note).encode()
    # A probe and a hostile operation can be nominated on the same network.
    # The other slot may be absent, blocked or scored zero in this menu.
    # Recheck the original question independently, as in the six-action menu.
    # A current question outranks the fallback on this same network.
    probe = entries[ADAPTER+POLICIES+'/sihai_covert78.txt'].decode()
    gate = block(probe, 'sh78_policy_probe')
    need('modifier={sh78_live=yeshas_spynetwork_flag=sh86_bid_probesh78_probe=yesweight=30}' in compact(gate),
         'Review live probe selector')
    live = 'has_spynetwork_flag = sh86_bid_probe sh78_live = yes sh78_probe = yes'
    # An unresolved first window earns a single higher-priority second
    # attempt for the original question. Only score a real nomination.
    # In a regular menu this takes 40 to 70, just above recruitment's 60.
    retry = 'modifier = { sh234_retry = yes '+live+' factor = 1.75 }'
    need(compact(gate).count(compact(retry)) == 1, 'Review second inquiry preference')
    score = 'sh106_gather'
    output = ADAPTER+POLICIES+'/sihai_gather106.txt'
    need(output not in entries, 'Duplicate investigation policy')
    # Copy only the current gather price and upkeep checks. An existing
    # network can be used without a new allocation or an annual nomination.
    # Keep sh114_context usable after payment, when stock has changed.
    covert = entries[ADAPTER+'common/scripted_triggers/sihai_covert78.txt'].decode()
    funded = masked(block(covert,'sh78_funded')).split('{',1)[1][:-1]
    price = [(key, ' '.join(body.split())) for key,body in top(funded)
             if key in ('has_resource','has_monthly_income','check_variable_arithmetic')]
    need([key for key,_ in price] == ['has_resource','has_resource','has_monthly_income',
                                      'check_variable_arithmetic','check_variable_arithmetic'],
         'Review live gather charges')
    charges = '\n        '.join(key+' = { '+body+' }' for key,body in price)
    direct = """
# Network scope. Also readable at creation, after the operation is running.
sh114_context = {
    exists = owner
    exists = target
    NOT = { has_spynetwork_flag = sh78_nominated }
    owner = {
        sh_028_active = yes
        has_communications = prev.target
        is_at_war = no
        OR = {
            is_neighbor_of = prev.target
            has_rival = prev.target
            has_country_flag = sh_incoming_claim@prev.target
        }
        sh78_focus = { PEER = prev.target }
        NOR = {
            has_country_flag = sh78_window
            has_country_flag = sh79_partner
            has_country_flag = sh79_defer@prev.target
            has_country_flag = sh_cancel@prev.target
            has_country_flag = sh_empty@prev.target
            has_country_flag = sh78_rest
            has_country_flag = sh_probe_spacing
            sh_no_reentry = { PEER = prev.target }
        }
    }
}
# These boosts can outlive a nomination. Respect the owner's pause for
# this question only, including in the lower-priority fallback below.
sh114_security = {
    owner = {
        NOT = { has_country_flag = sh130_pause_fleet@prev.target }
        NOT = { sh_trend_fresh = { PEER = prev.target INTEL = relative_fleet } }
        OR = {
            has_country_flag = sh_incoming_claim@prev.target
            has_country_flag = sh_watch79@prev.target
            sh_attribution = { PEER = prev.target }
            AND = {
                is_militarist = yes
                OR = { has_rival = prev.target has_claim = prev.target has_country_flag = sh_aim31_edge }
            }
            is_xenophobe = yes
            has_valid_civic = civic_shadow_council
            has_valid_civic = civic_criminal_heritage
            sh_mask80_hidden = yes
            sh_mask121_invader = { PEER = prev.target }
        }
    }
}
# The next annual vote can use treaties to weigh an existing claim. A
# cautious voter needs parity. An enterprising voter can also assess a
# weaker opponent. Compare only after checking our current fleet intel.
# Do not ask for foreign alliances to decide whether they are unknown.
sh211_pact_interest = {
    exists = owner
    exists = target
    owner = {
        is_difficulty > 2
        is_pacifist = no
        is_homicidal = no
        is_nomadic = no
        is_neighbor_of = prev.target
        has_claim = prev.target
        NOR = {
            has_country_flag = sh130_pause_treaties@prev.target
            has_country_flag = sh188_reserved@prev.target
            has_country_flag = sh130_review@prev.target
            has_country_flag = sh130_review_fleet@prev.target
            has_country_flag = sh_w30_committed
            has_country_flag = sh_w98_wait
            has_country_flag = sh121_oath@prev.target
            has_truce = prev.target
            is_guaranteeing = prev.target
            has_defensive_pact = prev.target
            has_non_aggression_pact = prev.target
            is_in_federation_with = prev.target
            has_commercial_pact = prev.target
            has_research_agreement = prev.target
            has_overlord = prev.target
            is_overlord_to = prev.target
        }
        sh_w89_mandate = yes
        sh201_mandate = yes
        NOT = { sh_trend_fresh = { PEER = prev.target INTEL = diplomatic_pacts } }
        sh_trend_fresh = { PEER = prev.target INTEL = relative_fleet }
        OR = {
            AND = {
                has_country_flag = sh_aim31_edge
                relative_power = { who = prev.target category = fleet value = equivalent }
                OR = {
                    is_democratic_authority = yes
                    has_country_flag = sh_temper31_careful
                    is_militarist = yes
                    has_country_flag = sh_temper31_enterprising
                }
            }
            AND = {
                relative_power = { who = prev.target category = fleet value > equivalent }
                OR = { is_militarist = yes has_country_flag = sh_temper31_enterprising }
            }
        }
    }
}
sh211_pact_bid = {
    sh211_pact_interest = yes
    owner = {
        sh_observer28_pair = { PEER = prev.target }
        NOT = { sh_probe62_pause = { PEER = prev.target } }
        sh78_funded = yes
    }
}
sh114_market = {
    owner = {
        NOT = { has_country_flag = sh130_pause_treaties@prev.target }
        NOT = { sh_trend_fresh = { PEER = prev.target INTEL = diplomatic_pacts } }
        OR = { has_authority = auth_corporate has_valid_civic = civic_merchant_guilds }
        OR = {
            has_commercial_pact = prev.target
            has_country_flag = sh_quote_counted@prev.target
            has_country_flag = sh_aim31_exchange
        }
    }
}
# A known neighbour need not already be a rival to merit basic reconnaissance.
sh124_gap = {
    sh114_security = no
    sh114_market = no
    owner = {
        OR = {
            AND = {
                NOT = { has_country_flag = sh130_pause_fleet@prev.target }
                NOT = { sh_trend_fresh = { PEER = prev.target INTEL = relative_fleet } }
            }
            AND = {
                NOT = { has_country_flag = sh130_pause_treaties@prev.target }
                NOT = { sh_trend_fresh = { PEER = prev.target INTEL = diplomatic_pacts } }
            }
        }
    }
}
sh114_current = {
    owner = {
        sh_trend_fresh = { PEER = prev.target INTEL = relative_fleet }
        sh_trend_fresh = { PEER = prev.target INTEL = diplomatic_pacts }
        NOR = {
            has_rival = prev.target
            has_claim = prev.target
            has_country_flag = sh_incoming_claim@prev.target
            has_country_flag = sh_watch79@prev.target
            sh_attribution = { PEER = prev.target }
        }
    }
}
# A paid gather just ended with both reports current on THIS network.
# Even a distant contact can repeat. Do not require the neighbour gate.
sh268_repeat = {
    exists = target
    OR = {
        AND = { has_spynetwork_flag = sh268_ai target = { sh_active = yes } }
        AND = { has_spynetwork_flag = sh268_player target = { sh_player28 = yes } }
    }
    sh_probe28_station = yes
    is_running_espionage_operation = no
    NOT = { has_spynetwork_flag = sh78_nominated }
    owner = {
        sh_028_active = yes
        is_at_war = no
        sh_observer28_pair = { PEER = prev.target }
        NOR = {
            has_country_flag = sh78_window
            has_country_flag = sh79_partner
            has_country_flag = sh_defend
            sh_joint_alert = yes
        }
    }
    # A fresh report already covered our standing claim or rivalry for
    # 30 days. No waiver for a new signal of either kind, incoming claims,
    # a watch or attributed interference. Keep the ordinary neutral score
    # (sh114_current) independent so a claim alone never incurs its x0.5.
    OR = { has_spynetwork_flag = sh285_claim owner = { NOT = { has_claim = prev.target } } }
    OR = { has_spynetwork_flag = sh285_rival owner = { NOT = { has_rival = prev.target } } }
    owner = {
        sh_trend_fresh = { PEER = prev.target INTEL = relative_fleet }
        sh_trend_fresh = { PEER = prev.target INTEL = diplomatic_pacts }
        NOR = {
            has_country_flag = sh_incoming_claim@prev.target
            has_country_flag = sh_watch79@prev.target
            sh_attribution = { PEER = prev.target }
        }
    }
    sh166_verify = no
}
sh114_can_probe = {
    sh114_context = yes
    sh_probe28_station = yes
    is_running_espionage_operation = no
    is_spynetwork_level >= 10
    has_available_spy_power >= 10
    owner = {
        sh_deficit = no
        sh_mode30_alarm = no
        """+charges+"""
    }
}
# Verify only this network's WATCH. A rotating pair protects against a
# former neighbour carrying an older, still unexpired target mark.
sh166_verify = {
    exists = owner
    exists = target
    owner = {
        NOT = { has_country_flag = sh130_pause_fleet@prev.target }
        sh166_watch_live = { PEER = prev.target }
    }
}
# A failed or pending question cannot lower the score for a different
# open question on the same network. Never suppress a committed nomination.
sh223_repeat = {
    sh_probe28_station = yes
    is_running_espionage_operation = no
    owner = {
        sh_028_active = yes
        is_at_war = no
        has_communications = prev.target
        NOR = {
            has_country_flag = sh78_window
            has_country_flag = sh79_partner
        }
        NAND = {
            sh_trend_fresh = { PEER = prev.target INTEL = relative_fleet }
            sh_trend_fresh = { PEER = prev.target INTEL = diplomatic_pacts }
        }
        OR = {
            has_country_flag = sh130_review_fleet@prev.target
            has_country_flag = sh120_review@prev.target
            has_country_flag = sh130_pause_fleet@prev.target
            sh_trend_fresh = { PEER = prev.target INTEL = relative_fleet }
        }
        OR = {
            has_country_flag = sh130_review@prev.target
            has_country_flag = sh130_pause_treaties@prev.target
            sh_trend_fresh = { PEER = prev.target INTEL = diplomatic_pacts }
        }
    }
}
sh223_same = {
    exists = owner
    exists = target
    owner = { sh_028_active = yes sh_observer28_pair = { PEER = prev.target } }
    OR = {
        AND = { has_spynetwork_flag = sh223_human target = { sh_player28 = yes } }
        AND = { NOT = { has_spynetwork_flag = sh223_human } target = { sh_active = yes } }
    }
}
# One bounded preference, even if two assets match. Read the actual network
# at selection, after payment for recruitment, never the mere finish signal.
sh223_fit = {
    OR = { has_spynetwork_flag = sh223_fleet has_spynetwork_flag = sh223_terms }
    sh223_same = yes
    num_espionage_assets > 0
    OR = {
        AND = {
            has_spynetwork_flag = sh223_fleet
            OR = { has_espionage_asset = asset_junior_officer has_espionage_asset = asset_warrior_drone has_espionage_asset = asset_war_algorithm }
            owner = {
                NOR = {
                    has_country_flag = sh130_review_fleet@prev.target
                    has_country_flag = sh120_review@prev.target
                    has_country_flag = sh130_pause_fleet@prev.target
                    sh_trend_fresh = { PEER = prev.target INTEL = relative_fleet }
                }
            }
        }
        AND = {
            has_spynetwork_flag = sh223_terms
            OR = { has_espionage_asset = asset_clerk has_espionage_asset = asset_ephapse_relay has_espionage_asset = asset_engagement_protocol }
            owner = {
                NOR = {
                    has_country_flag = sh130_review@prev.target
                    has_country_flag = sh130_pause_treaties@prev.target
                    sh_trend_fresh = { PEER = prev.target INTEL = diplomatic_pacts }
                }
            }
        }
    }
}
# Operation score only. Do not use after creation, when the network is
# busy and this operation already owns the reservation.
sh166_blind_bid = {
    exists = owner
    exists = target
    owner = {
        has_country_flag = sh166_blind@prev.target
        NOR = {
            has_country_flag = sh120_reserved@prev.target
            has_country_flag = sh120_review@prev.target
        }
        sh_observer28_pair = { PEER = prev.target }
        NOT = { sh_probe62_pause = { PEER = prev.target } }
        sh78_funded = yes
    }
    sh166_verify = yes
}
"""
    need('sh114_' not in gates, 'Duplicate network context')
    entries[triggers] += direct.encode()
    direct_inquiry_funding(entries)
    # Missing fleet intelligence already qualifies as security, market or
    # a generic gap. Replace that one factor when the named question is live.
    bids = watch_gather_terms()
    entries[output] = (score+' = {\n    weight = {\n        base = 10\n'
                       '        modifier = { '+live+' factor = 4 }\n'
                       '        '+retry+'\n'
                       '        modifier = { '+ready+' factor = 4 }\n'
                       '        modifier = { '+bids['security']+' factor = 4 }\n'
                       '        modifier = { '+bids['inquiry']+' factor = 2.5 }\n'
                       '        modifier = { sh114_can_probe = yes sh114_security = yes sh166_blind_bid = no factor = 3 }\n'
                       '        modifier = { '+treaty_gather_terms()+' factor = 3 }\n'
                       '        modifier = { sh114_can_probe = yes sh114_security = no sh114_market = yes sh166_blind_bid = no sh211_pact_bid = no factor = 2 }\n'
                       '        modifier = { sh114_can_probe = yes sh124_gap = yes sh166_blind_bid = no sh211_pact_bid = no factor = 1.5 }\n'
                       '        modifier = { sh114_can_probe = yes sh114_security = no sh114_market = no sh124_gap = no sh166_verify = yes sh166_blind_bid = no factor = 1.5 }\n'
                       '        modifier = { sh223_repeat = yes sh166_blind_bid = no sh211_pact_bid = no factor = 0.25 }\n'
                       '        modifier = { sh223_fit = yes sh114_can_probe = yes sh166_blind_bid = no sh211_pact_bid = no factor = 1.25 }\n'
                       '        modifier = { sh114_context = yes sh114_current = yes sh166_verify = no sh268_repeat = no factor = 0.5 }\n'
                       '        modifier = { sh268_repeat = yes factor = 0.25 }\n    }\n}\n').encode()
    # Gather multipliers leave the operation's eligibility intact. No change to the
    # separate partner selector, budgets, operation costs or target_value.
    for filename,names in PEACE.items():
        path=PREFIX+STRATEGIES+'/'+filename
        before=after=entries[path].decode()
        edits=[]
        for name in names:
            strategy=block(after,name)
            need('is_at_war=no' in compact(block(strategy,'strategy_weight')),
                 'Unexpected wartime strategy '+name)
            network=block(strategy,'network_weight')
            adjustment=network_preference(name,live,pair+partner)
            new=strategy.replace(network,network[:-1]+adjustment+'}',1)
            gather = block(strategy, 'operation_gather_information')
            need(compact(gather) == 'operation_gather_information={operation_policy=fix_chance_10target_value={min=1}}',
                 'Review existing gather slot: '+name)
            new = new.replace(gather, gather.replace('fix_chance_10',score), 1)
            need(new.count(adjustment)==1 and new.replace(adjustment,'').replace(score,'fix_chance_10')==strategy,
                 'Unexpected network or gather changes in '+name)
            after=after.replace(strategy,new,1)
            edits.append((new,strategy))
        restored=after
        for new,strategy in edits:
            restored=restored.replace(new,strategy,1)
        need(after.count('sh166_verify = yes')==len(names) and after.count(score)==len(names) and restored==before,
             'Only the specified network scores and gather policies may change')
        entries[path]=after.encode()
    paid_recruitment(entries)
    live_upstream_bids(entries, order)
    indirect_pressure(entries)
    # Crisis and imperial menus don't inherit the regular eight menus.
    # sh78_live requires a peacetime owner even in the insurrectionist
    # strategy (which may also run during war). No unrequested bonuses.
    entries[output] += ('\nsh_special_probe = {\n    weight = {\n        base = 10\n'
                        '        modifier = { '+live+' factor = 3 }\n'
                        '        '+retry+'\n'
                        '        modifier = { sh268_repeat = yes factor = 0.25 }\n    }\n}\n').encode()
    for filename, names in SPECIAL_INQUIRY.items():
        paths = [descriptor[:-4]+'/'+STRATEGIES+'/'+filename for descriptor in order]
        provider = next((path for path in reversed(paths) if path in entries), None)
        need(provider is not None, 'Missing special inquiry strategy provider '+filename)
        entries[provider] = special_inquiry_slots(entries[provider].decode(), names, live).encode()
    public_crisis_priority(entries, order)
    from prepare_war94 import opening_crusaders
    opening_crusaders(entries, order)
    print('Eight peaceful menus retain partner networks and prefer live bids in existing slots.')


def paid_recruitment(entries):
    """One paid follow-up opportunity per understaffed network, not a new budget."""
    policy='until_max_network_cap_policy'
    for filename,names in PEACE.items():
        path=PREFIX+STRATEGIES+'/'+filename
        original=text=entries[path].decode()
        for name in names:
            strategy=block(text,name)
            slot=block(strategy,'operation_acquire_asset')
            need(compact(slot)=='operation_acquire_asset={operation_policy='+policy+'target_value={min=1}}',
                 'Review asset slot '+name)
            patched=strategy.replace(slot,slot.replace(policy,'sh146_hire'),1)
            text=text.replace(strategy,patched,1)
        need(text.count('sh146_hire')==len(names) and text.replace('sh146_hire',policy)==original,
             'Review unchanged recruitment target values')
        entries[path]=text.encode()
    recruitment = """
sh146_hire = {
    weight = {
        modifier = { is_spynetwork_max_level < 100 weight = 60 }
        modifier = {
            has_spynetwork_flag = sh146_vacancy
            is_spynetwork_max_level < 100
            num_espionage_assets = 0
            has_nemesis = yes
            sh114_can_probe = yes
            is_spynetwork_level >= 30
            has_available_spy_power >= 30
            target = { is_primitive = no is_wilderness_empire = no }
            owner = {
                has_resource = { type = influence amount >= 45 }
                has_resource = { type = energy amount >= 400 }
                has_monthly_income = { resource = energy value >= 6 }
                check_variable_arithmetic = {
                    which = value:sh_stock46|GOOD|influence|
                    value >= value:sh_operation_units|MODIFIER|operations_cost_mult|UNITS|45|
                }
                check_variable_arithmetic = {
                    which = value:sh_net46|GOOD|energy|
                    value >= value:sh_operation_units|MODIFIER|operations_upkeep_mult|UNITS|6|
                }
                # Wait for the day-one and day-two readings. Question pauses
                # apply to another gather, not to the alternative of hiring.
                NOR = {
                    has_country_flag = sh120_review@prev.target
                    has_country_flag = sh130_review_fleet@prev.target
                    has_country_flag = sh130_review@prev.target
                }
            }
            OR = {
                AND = { has_spynetwork_flag = sh222_human target = { sh_player28 = yes } }
                AND = { NOT = { has_spynetwork_flag = sh222_human } target = { sh_active = yes } }
            }
            OR = {
                AND = {
                    has_spynetwork_flag = sh222_fleet
                    owner = { NOT = { sh_trend_fresh = { PEER = prev.target INTEL = relative_fleet } } }
                }
                AND = {
                    has_spynetwork_flag = sh222_terms
                    owner = { NOT = { sh_trend_fresh = { PEER = prev.target INTEL = diplomatic_pacts } } }
                }
            }
            factor = 1.5
        }
    }
}
"""
    entries[ADAPTER+POLICIES+'/sihai_gather106.txt'] += recruitment.encode()
    # The network in the budget must pass the same checks as the menu.
    # Keep the actual operation selector at its original trigger depth.
    start = 'has_spynetwork_flag = sh146_vacancy'
    test = recruitment[recruitment.index(start):recruitment.index('factor = 1.5')].rstrip()
    need(compact(block(recruitment,'weight')).endswith('modifier={'+compact(test)+'factor=1.5}}'),
         'Review paid recruitment eligibility')
    entries[ADAPTER+'common/scripted_triggers/sihai_inquiry90.txt'] += ("""
sh282_hire_network = {
    owner = { is_same_value = root }
    """+test.replace('\n        ','\n')+"""
}
""").encode()


def public_crisis_priority(entries, order):
    """Network preference requires a public declaration or our own disclosure."""
    # A stage number can change before the mask is exposed. Do not use it
    # as a free early warning. Keep each menu's own weights and ordering.
    visible = """owner = {
                has_communications = root.target
                OR = {
                    root.target = { has_country_flag = declared_crisis }
                    has_opinion_modifier = { who = root.target modifier = sihai_opinion_secret121_partner }
                    has_opinion_modifier = { who = root.target modifier = sihai_opinion_secret121_alarm }
                }
            }"""
    for filename,count in (('00_base_strategies.txt',4), ('01_federation_members.txt',4),
                           ('00_war_strategies.txt',2), ('00_empire_strategies.txt',2)):
        paths = [d[:-4]+'/'+STRATEGIES+'/'+filename for d in reversed(order)]
        src = next((path for path in paths if path in entries), None)
        need(src is not None, 'Missing crisis network provider '+filename)
        source = entries[src].decode()
        pattern = r'\btarget\s*=\s*\{\s*has_crisis_level\s*=\s*crisis_level_2\s*\}'
        hits = list(re.finditer(pattern, masked(source)))
        need(len(hits)==count, 'Review network crisis policy '+filename)
        for hit in reversed(hits):
            source = source[:hit.start()]+visible+source[hit.end():]
        entries[PREFIX+STRATEGIES+'/'+filename] = source.encode()


def informed_scores(entries, winners):
    """Apply intel rules to the winning local policies before copying live bids.

    These source policies also serve menus without a Sihai nomination, including
    wartime technology theft. Never change the operation's legal conditions,
    cooldowns or action costs. Preserve upstream exclusions and owner checks.
    """
    from prepare_owners80 import spans

    # Only decision scores change. Never replace a private stat with a guess
    # of zero. Assess known relative strength once, not once per proxy for it.
    def relative(category, comparison, points):
        intel = 'relative_fleet' if category == 'fleet' else 'intel_tech_relative_power'
        return ('modifier = { owner = { sh_trend_fresh = { PEER = root.target INTEL = '+intel+
                ' } relative_power = { who = root.target category = '+category+
                ' value '+comparison+' equivalent } } add = '+str(points)+' }')

    def score(policy, mod):
        rule = compact(mod)
        if 'add=-9999' in rule:
            return mod  # CCO duplicate-operation and unavailable-target exclusions
        if policy == 'infiltrate_fleet_command_policy':
            if 'fleet_power>15000' in rule:
                return relative('fleet','<',50)
            if 'fleet_power<2000' in rule:
                return relative('fleet','>',-10)
            if 'tech_unlocked_ratio=' in rule:
                return relative('technology','<',5)
            if any(key in rule for key in ('num_fleets','num_ships','has_modifier=')):
                return ''
        if 'has_country_flag=predator_operation_active' in rule:
            return ''  # private activity of another sponsor
        if 'relative_power=' in rule:
            intel = {'spy_policy_steal_technology':'intel_tech_relative_power',
                     'fractured_chains_policy':'relative_power'}[policy]
            # Guard the comparison in the same country scope as relative_power.
            need('owner={relative_power={who=root.target' in rule, 'Review power score '+policy)
            start = masked(mod).index('relative_power')
            return mod[:start]+'sh_trend_fresh = { PEER = root.target INTEL = '+intel+' } '+mod[start:]
        if 'target={' not in rule:
            return mod
        intel = None
        if any(k in rule for k in ('num_owned_planets','planet_stability','planet_crime')):
            intel = 'intel_economy_colonies_full'
        elif 'is_subject=' in rule or 'is_at_war=' in rule:
            intel = 'diplomatic_pacts'
        elif 'is_friendly_to=root.owner' in rule:
            intel = 'opinion_breakdown'
        elif 'is_gestalt=' in rule:
            intel = 'ethics'
        if intel:
            start = mod.index('{')+1
            return mod[:start]+' owner = { sh_trend_fresh = { PEER = root.target INTEL = '+intel+' } } '+mod[start:]
        return mod

    names = ['infiltrate_fleet_command_policy', 'discredit_envoy_policy',
             'fractured_chains_policy', 'covert_indoctrination_policy',
             'undermine_central_control_policy', 'covert_shield_protocol_policy',
             'shifting_allegiance_policy', 'suppress_insurgency_policy', 'smuggle_predators_policy']
    for policy in names+['spy_policy_steal_technology']:
        filename = '00_base_policies.txt' if policy == 'spy_policy_steal_technology' else policy+'.txt'
        need(filename in winners, 'Missing local operation policy '+filename)
        source = entries[winners[filename]].decode()
        old = block(source, policy)
        weight = block(old, 'weight')
        head,body = weight[:-1].split('{',1)
        for kind,i,j in reversed(list(spans(body))):
            need(kind=='modifier', 'Review scoring structure '+policy)
            body = body[:i]+score(policy,body[i:j])+body[j:]
        if policy == 'spy_policy_steal_technology':
            # No report is neither evidence of parity nor a ban on theft.
            body += ('    modifier = { owner = { has_communications = root.target '
                     'NOT = { sh_trend_fresh = { PEER = root.target INTEL = intel_tech_relative_power } } '
                     '} add = 10 }\n    ')
        edited = old.replace(weight,head+'{'+body+'}',1)
        need(edited!=old, 'No reviewed information terms in '+policy)
        dest = PREFIX+POLICIES+'/'+filename
        entries[dest] = source.replace(old,edited,1).encode()
        winners[filename] = dest


def live_upstream_bids(entries, order):
    # A separate strategy may not win before the 120-day mandate expires.
    # Clone only existing slots into private, per-operation policies.
    winners={}
    for descriptor in order:
        folder=descriptor[:-4]+'/'+POLICIES+'/'
        for path in entries:
            if path.startswith(folder) and path.endswith('.txt'):
                winners[path[len(folder):]]=path
    output=ADAPTER+POLICIES+'/sihai_bids118.txt'
    need(output not in entries, 'Duplicate live bid overlay')
    informed_scores(entries, winners)
    sources={}
    for path in winners.values():
        source=entries[path].decode('utf-8')
        for key,_ in top(masked(source)):
            sources.setdefault(key,[]).append(source)
    generated=[]
    for name,(action,policy,strategies) in BID_SLOTS.items():
        need(len(sources.get(policy,()))==1,'Review policy provider '+policy)
        body=block(sources[policy][0],policy)
        original=block(body,'weight')
        need(compact(body)==policy+'={'+compact(original)+'}', 'Unexpected policy structure '+policy)
        if name=='envoy':
            # Two negative factors could compound into a bonus. Use point
            # deductions, as CCO does for friendly targets and low resources.
            for condition,points in (('galactic_community_rank >= 8',5),
                                     ('is_galactic_community_member = no',100),
                                     ('is_subject = yes',6)):
                pattern=(r'(target\s*=\s*\{\s*'
                         +r'\s+'.join(map(re.escape,condition.split()))
                         +r'\s*\}\s*)factor(\s*=\s*-'+str(points)+r'\s*\})')
                hits=list(re.finditer(pattern,masked(original)))
                need(len(hits)==1,'Review CCO penalty '+condition)
                start=hits[0].end(1)
                need(original[start:start+6]=='factor','Review CCO weight layout')
                original=original[:start]+'add'+original[start+6:]
            need(not re.search(r'\bfactor\s*=\s*-',masked(original)), 'Review CCO negative factors')
        clone='sh118_'+name
        # Rivalry and being at war are scoring preferences, not prerequisites
        # of the EED operations. A verified dispute can be neither. Add a
        # single 20-point bid (0 -> 20, 20 -> 40) in these two menus only.
        # Stealing technology can also have a zero base despite a live bid.
        # Retain the higher score when the observer knows it is behind.
        adjustment = 'add = 20' if name in ('industry','muster') else 'factor = 2'
        gate = 'has_spynetwork_flag = sh86_bid_'+name+' sh78_live = yes sh78_'+name+' = yes '
        extra='modifier = { '+gate+adjustment+' }'
        if name=='tech':
            extra=('modifier = { '+gate+'owner = { sh_trend_fresh = { PEER = root.target INTEL = intel_tech_relative_power } '
                   'relative_power = { who = root.target '
                   'category = technology value > equivalent } } add = 10 }\n    '+extra)
        generated.append(clone+' = {\n'+original[:-1]+'    '+extra+'\n    }\n}\n')
        for filename,group in PEACE.items():
            path=PREFIX+STRATEGIES+'/'+filename
            text=entries[path].decode()
            for strategy in group:
                body=block(text,strategy)
                slots=dict(top(masked(block(body,'operations')).split('{',1)[1][:-1]))
                need((action in slots)==(strategy in strategies), 'Review '+strategy+'/'+action)
                if strategy not in strategies:
                    continue
                slot=block(body,action)
                needle='operation_policy = '+policy
                need(slot.count(needle)==1, 'Review slot '+strategy+'/'+action)
                changed=body.replace(slot,slot.replace(needle,'operation_policy = '+clone),1)
                text=text.replace(body,changed,1)
            entries[path]=text.encode()
    entries[output]=''.join(generated).encode()



def indirect_pressure(entries):
    """Keep upstream scores in three slots. New slots require a ready mask."""
    cco='mod/local_3496262792/'
    privateer=block(entries[PREFIX+POLICIES+'/00_base_policies.txt'].decode(),'war_or_rival')
    aid=block(entries[cco+POLICIES+'/covert_fleet_support_policy.txt'].decode(),'covert_fleet_support_policy')
    need(compact(privateer)=='war_or_rival={weight={base=0modifier={owner={OR={has_rival=root.targetis_at_war_with=root.target}}weight=20}}}',
         'Review upstream privateer policy')
    need(compact(aid)=='covert_fleet_support_policy={weight={base=150modifier={owner={is_neighbor_of=root.target}add=50}}}',
         'Review upstream covert fleet policy')
    # The network targets a beneficiary for CCO, but a victim for EED.
    # Score this network. The operation owns its cost and eligibility.
    common="""
            sh_mask80_ready = yes
            has_communications = root.target
            sh_deficit = no
            NOT = { has_valid_civic = civic_inwards_perfection }
"""
    raid="""
            is_pacifist = no
            has_rival = root.target
            NOT = { has_truce = root.target }
"""
    relief="""
            NOR = {
                has_rival = root.target
                is_hostile = root.target
                sh_attribution = { PEER = root.target }
                has_country_flag = sh_incoming_claim@root.target
            }
            has_intel = { who = root.target intel = diplomatic_pacts }
            NOT = { has_stale_intel = { who = root.target intel = diplomatic_pacts } }
            any_rival_country = {
                has_communications = prev
                prev = {
                    has_intel = { who = prev intel = diplomatic_pacts }
                    NOT = { has_stale_intel = { who = prev intel = diplomatic_pacts } }
                }
                is_at_war_with = root.target
            }
"""
    output=PREFIX+POLICIES+'/sihai_indirect109.txt'
    need(output not in entries, 'Duplicate indirect policies')
    # The two operations have different upstream scales (20 and 150).
    # Keep the former x3 for a favoured method, x2 otherwise. Two
    # exclusive modifiers prevent stacking for mixed civic/ethic builds.
    methods = [
        ('raid', 'operation_arm_privateers', privateer, 'war_or_rival', raid, 20, 10,
         'OR = { has_valid_civic = civic_criminal_heritage is_fanatic_xenophobe = yes }',
         {'agro_empire', 'agro_federation_empire'}),
        ('aid', 'operation_covert_fleet_support_ai', aid, 'covert_fleet_support_policy', relief, 150, 1,
         'has_valid_civic = civic_shadow_council', {'agro_empire'}),
    ]
    policies=[]
    for method,_,src,_,guard,base,_,preferred,_ in methods:
        for fresh in (False, True):
            key = ('sh109_mask_' if fresh else 'sh109_') + method
            weight = 'weight = {\n        base = 0\n' if fresh else block(src,'weight').strip()[:-1]
            for mult, preference in ((2, 'NOT = { '+preferred+' }'), (3, preferred)):
                score = 'weight = '+str(base*mult) if fresh else 'factor = '+str(mult)
                weight += ('    modifier = {\n        owner = {'+common+guard+
                           '            '+preference+'\n        }\n        '+score+'\n    }\n')
            policies.append(key+' = {\n    '+weight+'    }\n}\n')
    entries[output]=''.join(policies).encode()
    for filename, names in PEACE.items():
        path=PREFIX+STRATEGIES+'/'+filename
        before=entries[path].decode()
        for name in names:
            old=block(before,name)
            actions=block(old,'operations')
            revised=actions
            present={op for op,_ in top(masked(actions).split("{",1)[1][:-1])}
            for method,op,_,base,_,_,minimum,_,existing in methods:
                need((op in present)==(name in existing), 'Review policy slot for '+name+'/'+op)
                if name in existing:
                    slot=block(revised,op)
                    need(slot.count(base)==1, 'Review policy for '+name+'/'+op)
                    revised=revised.replace(slot,slot.replace(base,'sh109_'+method),1)
                else:
                    revised=(revised[:-1]+'    '+op+' = {\n            operation_policy = sh109_mask_'+method+
                             '\n            target_value = { min = '+str(minimum)+' }\n        }\n    }')
            before=before.replace(old,old.replace(actions,revised,1),1)
        entries[path]=before.encode()
    # A saved date already acts as a scope flag in 4.6.2. Do not overwrite
    # its expiration/localisation metadata with a second timed flag.
    rel='events/covert_support_events.txt'
    key=PREFIX+rel
    source=entries.get(key,entries[cco+rel]).decode()
    date='set_saved_date = { key = cco_covert_fleet_support_recently_active days_from_present = 3600 expires = 3600 }'
    flag='set_timed_spynetwork_flag = { flag = cco_covert_fleet_support_recently_active days = 3600 }'
    import re
    need(source.count(date)==2 and len(re.findall(r'root\.spynetwork\s*=\s*\{\s*'+re.escape(date),source))==2
         and flag not in source, 'Review CCO support cooldown')
    entries[key]=aid_war_review(source).encode()
    indirect_receipts(entries)


def aid_war_review(source):
    """An AI operation can outlive its war. Stop before the final debit."""
    from prepare_eed80 import event_spans
    hits=[(i,j) for key,kind,i,j in event_spans(source)
          if key=='cco_support.3' and kind=='espionage_operation_event']
    need(len(hits)==1, 'Review CCO support conclusion')
    start,end=hits[0]
    event=source[start:end]
    immediate=block(event,'immediate')
    marker='cco_support_revalidate_tier = yes'
    cleanup='\n'.join('                        remove_country_flag = cco_support_tier_'+tier+
                      '@event_target:cco_support_sponsor' for tier in ('low','mid','high','unfunded'))
    check=compact(immediate)
    need(immediate.count(marker)==1 and check.count(compact(cleanup))==2
         and 'event_target:cco_support_sponsor={cco_support_revalidate_tier=yes}' in check
         and 'owner={save_event_target_as=cco_support_sponsor}' in check
         and 'root.target={save_event_target_as=cco_support_target}' in check
         and all(check.index('cco_support_revalidate_tier=yes') < check.index(command)
                 for command in ('add_resource=', 'create_military_fleet='))
         and 'root.spynetwork={set_saved_date={key=cco_covert_fleet_support_recently_active' in compact(block(event,'after')),
         'Review CCO tier cleanup, targets or charge order')
    # Retain upstream reentry protection and after-cooldown. Never refund
    # the initiation fee, force a new operation or change player orders.
    review="""
        if = {
            limit = {
                has_espionage_type = operation_covert_fleet_support_ai
                NOT = {
                    AND = {
                        exists = event_target:cco_support_sponsor
                        exists = event_target:cco_support_target
                        event_target:cco_support_target = {
                            is_at_war = yes
                            NOT = { is_at_war_with = event_target:cco_support_sponsor }
                        }
                    }
                }
            }
            if = {
                limit = {
                    exists = event_target:cco_support_sponsor
                    exists = event_target:cco_support_target
                }
                event_target:cco_support_target = {
CLEANUP
                }
            }
            if = { limit = { has_espionage_operation_flag = sh109_observed } log = "SIHAI109 AID war invalidated" }
            break = yes
        }
""".replace('CLEANUP',cleanup)
    # Insert at operation scope, not inside the sponsor's country scope.
    idx=immediate.rfind('if = {',0,immediate.index('has_country_flag = cco_support_stage3_resolved@'))
    need(idx>=0 and compact(immediate[:idx]).endswith('root.target={save_event_target_as=cco_support_target}}')
         and compact(immediate[idx:]).startswith('if={limit={event_target:cco_support_target={has_country_flag=cco_support_stage3_resolved@'),
         'Review CCO reentry scope')
    changed=event.replace(immediate,immediate[:idx]+review+immediate[idx:],1)
    need(changed.count(review)==1 and changed.replace(review,'')==event, 'Unexpected CCO edits')
    return source[:start]+changed+source[end:]


def indirect_receipts(entries):
    """Observe actual operations by a ready mask at creation, regardless of selector."""
    from prepare_eed80 import event_spans
    from prepare_operations92 import FOLDER
    actions = (
        ('RAID','operations.txt','operation_arm_privateers','operation.6202',60,180,12),
        ('AID','cco_covert_fleet_support_operations.txt','operation_covert_fleet_support_ai',
         'cco_support.3',25,150,5),
    )
    # An operation-local flag survives changes to the sponsor's role. It
    # neither authorizes a mission nor consumes a six-action nomination.
    for label,filename,name,terminal,spy,influence,energy in actions:
        path=PREFIX+FOLDER+filename
        source=entries[path].decode()
        op=block(source,name)
        create=block(op,'on_create')
        body=compact(op)
        need(all(x in body for x in ('stages=3', 'event='+terminal+'}',
             f'spy_power_cost={spy}', f'cost={{influence={influence}}}', f'upkeep={{energy={energy}}}'))
             and 'sh109_observed' not in body, 'Review operation contract '+name)
        if label=='AID':
            # The collection equalizes AI and player initiation fees at 150.
            # Keep the imminent 75-influence minimum tier affordable too.
            allow=block(op,'allow')
            need('owner={is_ai=yes}' in body and
                 'root.owner={resource_stockpile_compare={resource=alloysvalue>=2000}resource_stockpile_compare={resource=influencevalue>=225}}' in compact(allow),
                 'Review AI support affordability')
        note='''
        if = {
            limit = { exists = owner owner = { sh_mask80_ready = yes } }
            set_espionage_operation_flag = sh109_observed
            log = "SIHAI109 LABEL created"
        }
    '''.replace('LABEL',label)
        revised=source.replace(op,op.replace(create,create[:-1]+note+'}',1),1)
        need(revised.count(note)==1 and revised.replace(note,'')==source,'Review creation '+name)
        entries[path]=revised.encode()

    def observe(filename,ident,markers):
        path=PREFIX+'events/'+filename
        source=entries[path].decode()
        start,end=next((i,j) for key,kind,i,j in event_spans(source)
                       if key==ident and kind=='espionage_operation_event')
        before=after=source[start:end]
        for anchor,label,count in markers:
            need(masked(before).count(anchor)==count, 'Review '+ident+' '+label)
            note='\n            if = { limit = { root = { has_espionage_operation_flag = sh109_observed } } log = "SIHAI109 '+label+'" }'
            if label.startswith('AID funded '):
                # Country scope of the actual debit. Check both the operation's
                # original role and today's eligibility. No payment on cancellation.
                note += '''
                if = {
                    limit = {
                        root = { has_espionage_operation_flag = sh109_observed }
                        sh260_story_aid = yes
                        exists = root.owner
                        is_same_value = root.owner
                        sh_mask80_ready = yes
                        NOT = { has_country_flag = sh_network112_aid_rest }
                    }
                    set_timed_country_flag = { flag = sh_network112_aid_rest days = 1800 }
                    add_resource = { alloys = 1000 }
                    log = "SIHAI112 AID reimbursement"
                }
'''
            revised=after.replace(anchor,anchor+note)
            need(revised.count(note)==count and revised.replace(note,'')==after,'Review receipt '+label)
            after=revised
        entries[path]=(source[:start]+after+source[end:]).encode()

    # The EED launch dispatch can still lose a race in operation.6204.
    observe('nemesis_operations_events_2.txt','operation.6202',[
        ('spynetwork = { add_spy_network_level_on_success_effect = { VALUE = -60 } }','RAID launched',1)])
    support='covert_support_events.txt'
    observe(support,'cco_support.1',[
        ('owner = { country_event = { id = cco_support.120 } }','AID unfunded early',1)])
    # Only the debit branch records funding. Fleet evidence is inside the
    # created fleet effect, not the tier choice or success notification.
    charges=[('add_resource = { alloys = -%s  influence = -%s }' % (alloys,cost),'AID funded '+tier,1)
             for tier,alloys,cost in [('low',2000,75),('mid',4000,125),('high',7000,200)]]
    observe(support,'cco_support.3',charges+[
        ('country_event = { id = cco_support.120 }','AID unfunded late',1),
        ('set_fleet_flag = cco_covert_support_spawned','AID fleet',3)])

    # Terminal callbacks alone prove neither payment nor fleet creation.
    hooks=''
    events='namespace = sihaiindirect109\n'
    for index,phase in enumerate(('finished','cancelled'),1):
        ident='sihaiindirect109.'+str(index)
        hooks+='on_operation_'+phase+' = { events = { '+ident+' } }\n'
        events+='''
espionage_operation_event = {
    id = IDENT
    hide_window = yes
    is_triggered_only = yes
    trigger = { has_espionage_operation_flag = sh109_observed }
    immediate = {
        if = { limit = { has_espionage_type = operation_arm_privateers } log = "SIHAI109 RAID PHASE" }
        else_if = { limit = { has_espionage_type = operation_covert_fleet_support_ai } log = "SIHAI109 AID PHASE" }
    }
}
'''.replace('IDENT',ident).replace('PHASE',phase)
    for folder,script in [('common/on_actions/',hooks),('events/',events)]:
        path=PREFIX+folder+'sihai_indirect109.txt'
        need(path not in entries, 'Duplicate indirect receipt '+path)
        entries[path]=script.encode()
