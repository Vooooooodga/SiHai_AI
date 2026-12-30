"""Read the local 4.6.2 definitions and Sihai's approval paths. No game runtime."""
from argparse import ArgumentParser
from pathlib import Path
import re

from check_game_interfaces import ROOT, blocks, expect, folder, read


def defs(path):
    return {k: ' '.join(b.split()) for k,b,d in blocks(folder(path)) if not d}


def has(body, *tokens):
    for token in tokens:
        expect(token in body, 'Missing condition: '+token)


def check_reconnect(stock, actions, country, gates, effects):
    hook = 'on_post_communications_established_always_fire'
    has(' '.join(read(stock/'on_actions/00_on_actions.txt').split()),
        '# This = Country which established the communications '
        '# From = Country which communications were established with '+hook+' = {')
    has(actions,hook+' = { events = { sihaiwater.121 } }')
    has(country[121],
        'OR = { sh_contact_memory = { PEER = from } from = { sh_contact_memory = { PEER = root } } }',
        'sh_forget_stakes = { PEER = from }',
        'from = { if = { limit = { sh_active = yes }',
        'sh_forget_stakes = { PEER = root }')
    reset = effects['sh_forget_stakes']
    for flag in ('sh151_operator', 'sh151_prior_service', 'sh157_fought', 'sh157_watch'):
        has(gates['sh_contact_memory'], 'has_country_flag = '+flag+'@$PEER$')
        has(reset, 'remove_country_flag = '+flag+'@$PEER$')
    has(reset, 'if = { limit = { has_country_flag = sh151_operator@$PEER$ } '
        'remove_country_flag = sh151_operator@$PEER$ if = { limit = { has_country_flag = sh151_followup } '
        'sh159_close_relief = yes')
    expect(reset.count('sh159_close_relief') == 1 and not any(flag in reset for flag in (
        'sh151_relief_rest', 'sh151_unverified_cost', 'join_war_contract_active', 'hired_nomad_merc')),
        'Reconnecting to an old operator must not release another hire or bypass payment checks')
    # A responder can lose contact with either the requesting ally or
    # the invader. A former invader alone cannot end an unrelated watch.
    has(gates['sh_contact_memory'], 'has_country_flag = sh_aid28_watch@$PEER$',
        'AND = { has_country_flag = sh_aid28_pledged has_country_flag = sh_aid28_against@$PEER$ }')
    has(reset, 'sh_sol_clear_peer = { PEER = $PEER$ } sh_campaign_clear_peer = { PEER = $PEER$ }')
    expect(reset.count('sh_sol_clear_peer') == 1 and 'sh_sol_clear_peer' not in effects['sh_campaign_clear_peer'],
           'Peer aid cleanup must run exactly once before campaign cleanup')
    has(effects['sh_sol_clear_peer'], 'sh_aid28_disconnect = { PEER = $PEER$ }')
    disconnect = effects['sh_aid28_disconnect']
    has(disconnect, 'if = { limit = { has_country_flag = sh_aid28_pledged OR = { '
        'has_country_flag = sh_aid28_watch@$PEER$ has_country_flag = sh_aid28_against@$PEER$ } } '
        'sh_aid58_release = yes } remove_country_flag = sh_aid28_against@$PEER$ '
        'remove_country_flag = sh_aid28_watch@$PEER$')
    expect(disconnect.count('sh_aid58_release') == 1 and not any(flag in disconnect for flag in (
        'remove_country_flag = sh_aid28_pledged', 'remove_country_flag = sh_sortie28_live',
        'remove_country_flag = sh_relief50_bound', 'sh_sortie28_rest', 'sh_aid28_cool')),
        'Review an unscoped release or cooldown change on aid recontact')
    peer_flags = {'sh_ratify79_'+name for name in ('hearing','vote','contract','partner','record')}
    peer_flags.update(('sh_ratify97_pending','sh_ratify97_passed','sh_ratify89_ai','sh_ratify89_human'))
    peer_flags.update(('sh_ratify81_deferred','sh_ratify88_passage','sh_ratify88_rest','sh_ratify89_trade','sh_ratify89_science','sh_ratify80_archive','sh_read79','sh_watch79','sh_pause80'))
    for flag in peer_flags:
        has(gates['sh_contact_memory'],'has_country_flag = '+flag+'@$PEER$')
        has(reset,'remove_country_flag = '+flag+'@$PEER$')
    # No clearing the national ruler's seal, a different partner or an
    # active cancellation guard if the link is restored a second time.
    removed = re.findall(r'remove_country_flag = (sh_(?:ratify|read79|watch79|pause80)\S*)', reset)
    expect(sorted(removed)==sorted(flag+'@$PEER$' for flag in peer_flags),
           'Contact reset must only revoke the named partner')
    has(reset,'if = { limit = { has_country_flag = sh_ratify79_hearing@$PEER$ } '
        'set_timed_country_flag = { flag = sh_ratify80_cancelled@$PEER$ days = 76 } '
        'remove_country_flag = sh_ratify79_hearing@$PEER$ }')
    has(effects['sh_ratify79'],'is_democratic_authority = yes '
        'NOT = { has_country_flag = sh_ratify79_hearing@$PEER$ } '
        'NOT = { has_country_flag = sh_ratify80_cancelled@$PEER$ } } '
        'set_timed_country_flag = { flag = sh_ratify79_hearing@$PEER$ days = 90 } '
        'country_event = { id = sihaiwater.7901 days = 75 scopes = { from = $PEER$ } }')
    has(country[7901],'NOT = { has_country_flag = sh_ratify80_cancelled@from } '
        'has_country_flag = sh_ratify79_hearing@from')


def check(game):
    stock = game/'common'
    common = ROOT/'common'
    gates = defs(common/'scripted_triggers')
    effects = defs(common/'scripted_effects')
    original = defs(stock/'scripted_triggers')
    traits = defs(stock/'traits')
    events = folder(ROOT/'events')
    actions = ' '.join(folder(common/'on_actions').split())
    country = {int(m[1]): ' '.join(body.split()) for key,body,d in blocks(events)
               if key=='country_event' and not d
               and (m:=re.search(r'\bid\s*=\s*sihaiwater\.(\d+)\b',body))}
    for kind in ('democratic','oligarchic','dictatorial','imperial','corporate'):
        name = 'is_megacorp' if kind=='corporate' else 'is_'+kind+'_authority'
        has(original[name],'has_authority = auth_'+kind)
        has(gates['sh_ratified79'],name+' = yes')
    personal = gates['sh_ratify79_personal']
    has(traits['leader_trait_cautious'],'leader_class = { commander }')
    top_or = [body.strip() for name,body,depth in blocks(personal) if name=='OR' and depth==0]
    expect('ruler = { NOT = { has_trait = leader_trait_cautious } } '
           'has_defensive_pact = $PEER$ is_in_federation_with = $PEER$' in top_or,
           'Other traits cannot waive a cautious ruler’s security requirement')
    has(personal,'AND = { ruler = { has_trait = leader_trait_cautious } '
        'OR = { has_defensive_pact = $PEER$ is_in_federation_with = $PEER$ } }')
    check_reconnect(stock,actions,country,gates,effects)
    # New discretionary decisions must agree. Pending commitments have
    # their own review rules and must not inherit a new veto on upgrade.
    # The target remains reserved during a funding hold, but an orphaned
    # marker cannot block a new agreement after withdrawal or expiry.
    expect(gates['sh_muster_peer'] == (
        'has_country_flag = sh_w30_committed has_country_flag = sh_w30_window exists = $PEER$ '
        'has_country_flag = sh_w30_target@$PEER$ is_neighbor_of = $PEER$ has_claim = $PEER$ '
        'NOT = { has_truce = $PEER$ } sh201_mandate = yes'), 'Review bilateral commitment')
    has(effects['sh_w30_cancel'], 'remove_country_flag = sh_w30_window', 'remove_country_flag = sh_w30_committed')
    has(gates['sh_ratify79_clear'], 'NOR = { sh_muster_peer = { PEER = $PEER$ }')
    has(gates['sh_transit83_veto'], 'OR = { sh_muster_peer = { PEER = $PEER$ } sh_anchor79_limit = { PEER = $PEER$ } sh_reserve79 = { PEER = $PEER$ } }')
    veto = 'sh_transit83_veto = { PEER = from }'
    has(gates['sh_access_candidate'], 'root = { NOT = { sh_transit83_veto = { PEER = prev } } }')
    has(gates['sh_appeal48_open'], 'NOT = { '+veto+' }')
    stop = 'modifier = { factor = 0 '+veto+' }'
    for rule in ('sh_gate_decide','sh_arm43_border'):
        has(effects[rule],stop)
    has(country[7420],stop)
    for weight in ('48','8'):
        has(country[144], weight+' = { '+stop)
    expect(country[144].count(stop)==2 and all('sh_transit83_veto' not in country[key]
           for key in (146,147)), 'Review new promises and pending pledges separately')
    starter = {'leader_trait_'+s for s in ('principled','spycraft','spark_of_genius','fleet_organizer')}
    starter.update('trait_ruler_'+s for s in ('industrialist','eye_for_talent','logistic_understanding','warlike','charismatic'))
    for name in starter:
        has(traits[name],'starting_ruler_trait = yes')
        has(traits[name+'_2'],'replace_traits = {')
        has(personal,'has_trait = '+name+' ','has_trait = '+name+'_2 ')
    for _,body,d in blocks(personal):
        if not d:
            expect(not re.search(r'\bruler = \{[^}]*\$PEER\$',body),'Relative partner inside leader scope')
    has(' '.join(read(stock/'on_actions/00_on_actions.txt').split()),
        '# From = Previous Ruler # This = Country on_ruler_removed = {')
    has(actions,'on_ruler_removed = { events = { sihaiwater.8001 } }')
    has(country[8001],'has_country_flag = sh_ratify79_seal','flag = sh_ratify80_vacant days = 365',
        'exists = from } remove_country_flag = sh_ratify79_sponsor@from')
    has(gates['sh_ratified79'],'NOT = { has_country_flag = sh_ratify80_vacant }',
        'has_country_flag = sh_ratify79_partner@$PEER$ has_country_flag = sh_ratify79_sponsor@ruler',
        'sh_ratify79_interest = { PEER = $PEER$ }','sh_ratify79_personal = { PEER = $PEER$ }')
    submit = effects['sh_ratify79']
    has(submit,'sh_ratify79_clear = { PEER = $PEER$ } sh_ratify80_evidence = { PEER = $PEER$ }',
        'id = sihaiwater.7901 days = 75 scopes = { from = $PEER$ }',
        'OR = { NOT = { has_country_flag = sh_ratify79_seal } has_country_flag = sh_ratify79_partner@$PEER$ }',
        'remove_country_flag = sh_ratify80_vacant','flag = sh_ratify80_archive@$PEER$ days = 5400')
    for term in ('seal','sponsor@ruler','partner@$PEER$'):
        has(submit,'flag = sh_ratify79_'+term+' days = 360')
    hearing = country[7901]
    steps = ['remove_country_flag = sh_ratify79_hearing@from',
             'if = { limit = { NOT = { is_democratic_authority = yes } }',
             *['else_if = { limit = { NOT = { '+name+' = { PEER = from } } }'
               for name in ('sh_ratify79_clear','sh_ratify80_evidence','sh_ratify79_links')],
             'else_if = { limit = { NOR = { has_country_flag = sh_vote_open has_country_flag = sh_counting } } set_timed_country_flag = { flag = sh_ratify79_vote@from days = 1080 }',
             'if = { limit = { has_country_flag = sh_ratify97_pending@from '
             'NAND = { has_commercial_pact = from has_research_agreement = from } '
             'NAND = { has_country_flag = sh_ratify89_trade@from has_country_flag = sh_ratify89_science@from } OR = { '
             'AND = { has_country_flag = sh_ratify89_trade@from has_commercial_pact = from } '
             'AND = { has_country_flag = sh_ratify89_science@from has_research_agreement = from } } '
             'sh_ratify89_open = { PEER = from } sh_pass37_consent = { PEER = from } } '
             'set_timed_country_flag = { flag = sh_ratify97_passed@from days = 285 }',
             'else_if = { limit = { NOT = { has_country_flag = sh_ratify81_deferred@from } } '
             'set_timed_country_flag = { flag = sh_ratify81_deferred@from days = 90 } '
             'set_timed_country_flag = { flag = sh_ratify79_hearing@from days = 90 } '
             'country_event = { id = sihaiwater.7901 days = 75 scopes = { from = from } }',
             'if = { limit = { NOT = { has_country_flag = sh_ratify79_hearing@from } } '
             'remove_country_flag = sh_ratify81_deferred@from remove_country_flag = sh_ratify97_pending@from']
    has(hearing,*steps)
    expect([hearing.index(x) for x in steps] == sorted(hearing.index(x) for x in steps)
           and hearing.count('country_event =') == 1 and hearing.count('set_timed_country_flag =') == 4,
           'Only an election may defer an otherwise eligible pair, once without renewing evidence')
    for number, hook, source_kind, original in (
            (9701,'on_sign_commercial_pact','science','research_agreement'),
            (9702,'on_sign_research_pact','trade','commercial_pact'),
            (9703,'on_commercial_pact_broken',None,None)):
        has(actions, hook+' = { events = { sihaiwater.'+str(number)+' } }')
        has(country[number], 'trigger = { sh_ratify97_pair = yes }', 'sh_ratify97_close = yes }')
        if source_kind:
            for peer in ('from','root'):
                has(country[number], 'sh_ratify97_follow = { PEER = '+peer+' SOURCE = '
                    +source_kind+' } has_'+original+' = '+peer)
    for peer in ('from','root'):
        has(effects['sh_ratify97_close'], 'remove_country_flag = sh_ratify97_pending@'+peer,
            'remove_country_flag = sh_ratify97_passed@'+peer)
    has(gates['sh_ratify97_follow'], 'has_country_flag = sh_ratify97_passed@$PEER$',
        'has_country_flag = sh_ratify89_$SOURCE$@$PEER$')
    mutual=effects['sh_route39_mutual']
    actual='set_timed_country_flag = { flag = sh_access_both@from days = 1440 }'
    expect(mutual.index('sh_route39_endorse = yes') < mutual.index(actual) < mutual.index('sh_ratify79 =')
           and mutual.count(actual)==2 and 'else = { '+actual+' }' in mutual
           and actual not in effects['sh_access_result'], 'Access must be observed before executive approval')
    has(effects['sh_route39_mutual'],'remove_country_flag = sh_route56_endorsed@from',
        'limit = { has_country_flag = sh_route56_endorsed@from NOR = { has_country_flag = sh_gap35@from '
        'has_country_flag = sh_route39_repair@from has_country_flag = sh_route39_repeat@from } } sh_ratify79 = { PEER = from }')
    has(effects['sh_aid28_recognise'],'flag = sh_aid28_proven@$ALLY$ days = 1800 } sh_ratify79 = { PEER = $ALLY$ }')
    source = ' '.join((folder(common/'scripted_effects')+' '+events).split())
    review = country[159]
    has(review, 'has_country_flag = sh_study_peer@from',
        'is_difficulty > 2 has_country_flag = sh_study_seen sh_ratify79_clear = { PEER = from } '
        'sh_rep70_renew = { PEER = from } NOT = { sh_transit83_veto = { PEER = from } } '
        'NOR = { has_country_flag = sh_ratify88_rest@from has_country_flag = sh_gap35@from '
        'has_country_flag = sh_route39_repair@from has_country_flag = sh_route39_repeat@from',
        'any_owned_fleet = { is_controlled_by = root is_cloaked = no is_disabled = no is_in_combat = no '
        'OR = { is_ship_class = shipclass_science_ship is_ship_class = shipclass_constructor } '
        'exists = solar_system solar_system = { is_within_borders_of = from } } } '
        'set_timed_country_flag = { flag = sh_ratify88_passage@from days = 360 } '
        'set_timed_country_flag = { flag = sh_ratify88_rest@from days = 1800 }',
        'sh_ratify79 = { PEER = from }')
    expect(review.index('from = { sh_open_science_peer = yes }') < review.index('flag = sh_ratify88_passage@from')
           < review.index('sh_ratify79 = { PEER = from }'), 'Require actual study and use before approval')
    has(gates['sh_ratify80_evidence'], 'has_country_flag = sh_ratify88_passage@$PEER$ '
        'has_research_agreement = $PEER$ NOT = { has_closed_borders = $PEER$ } '
        '$PEER$ = { NOT = { has_closed_borders = prev } }')
    has(gates['sh_ratify89_intake'], 'is_democratic_authority = yes', 'sh_ratify89_open = { PEER = from }',
        'sh_pass37_consent = { PEER = from }','has_country_flag = sh_ratify88_rest@from')
    has(country[8901], 'sh_ratify89_intake = yes','is_in_sensor_range_of_country = root',
        'is_within_borders_of = from','sh_ratify89_submit = yes')
    has(country[147], 'has_country_flag = sh_access89_closed', 'has_country_flag = sh_granted@from',
        'sh_ratify89_intake = yes')
    has(submit, 'remove_country_flag = sh_ratify97_pending@$PEER$')
    has(effects['sh_ratify89_submit'], 'remove_country_flag = sh_ratify97_passed@from',
        'flag = sh_ratify88_rest@from days = 1800','sh_ratify79 = { PEER = from } '
        'if = { limit = { has_country_flag = sh_ratify79_hearing@from } '
        'set_timed_country_flag = { flag = sh_ratify97_pending@from days = 165 } }')
    expect(source.count('sh_ratify79 = { PEER = ')==4,'Unexpected basis for approval')
    for credit in ('sh_credit35','sh_aid35_credit'):
        has(gates[credit],'sh_anchor79_credit = { PEER = $PEER$ }','has_country_flag = sh_d35_ready')
    has(source,'factor = 1.2 root = { NOT = { has_country_flag = sh_d35_ready } OR = { has_country_flag = sh_aid28_proven@from')
    has(gates['sh_anchor79_interest'],'has_country_flag = sh_ratify80_archive@$PEER$ sh_ratified79 = { PEER = $PEER$ }')
    gift = defs(stock/'opinion_modifiers')['opinion_trade_gift']
    has(gift,'accumulative = yes','max = 100','decay = { base = 2 }')
    has(country[30],'sh_anchor79_review = yes')
    review = effects['sh_anchor79_review']
    expect(review.count('random_relation =')==1 and 'every_country' not in review,'Review gift observation bound')
    has(review,'has_country_flag = sh_read79@prev NOT = { has_opinion_modifier = { who = prev modifier = opinion_trade_gift } }',
        'NOT = { has_country_flag = sh_read79@prev } has_opinion_modifier = { who = prev modifier = opinion_trade_gift } sh_ratify80_evidence = { PEER = prev }',
        'remove_country_flag = sh_read79@prev set_timed_country_flag = { flag = sh_pause80@prev days = 1800 }',
        'flag = sh_read79@prev days = 18000','factor = 1.4 has_country_flag = sh_pause80@prev',
        'remove_country_flag = sh_pause80@prev')
    expect(set(re.findall(r'flag = (sh_\w+)@prev days',review))=={'sh_watch79','sh_read79','sh_pause80'}
           and 'sh_ratify79 =' not in review and 'add_opinion_modifier' not in review,
           'Gift evidence may not grant approval')
    print('Static checks only: five authorities, nine two-tier starting traits, ruler withdrawal, '
          'cautious veto, pair-specific reconnect, delayed vote cancellation, '
          'four approval entry points, hearing, eligibility and sampled gift episodes.')


if __name__ == '__main__':
    parser = ArgumentParser(description=__doc__)
    parser.add_argument('game',type=Path)
    check(parser.parse_args().game)
