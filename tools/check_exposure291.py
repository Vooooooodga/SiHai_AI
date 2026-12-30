"""Replay disputed attribution at both nomination and operation scoring.

python3 -IB tools/check_exposure291.py PLAYER [OBSERVER] --before PRIOR
Fix one funded, staffed neighbour and a live campaign. Score only Sihai's
extra bids. The upstream menu can still select its own legal operations.
"""
from argparse import ArgumentParser
from itertools import product
from pathlib import Path
import sys

sys.path.insert(0,str(Path(__file__).resolve().parent))
from check_engine_scopes import named,statements
from check_espionage_stack import STRATEGIES,menu,read,rows
from prepare_dpe46 import compact,need

TOPICS = ('tech','muster','industry','infiltrate','envoy')
DISPUTE = 'opinion_smear_campaign_espionage'
CAUGHT = 'opinion_smear_campaign_caught'
PEER = 'prev.target'


def replay(mod):
    def load(folder,*files):
        return {k:v for file in files for k,v,_ in statements(mod/'common'/folder,file+'.txt')}
    rules = load('scripted_triggers','sihai_security','sihai_covert78')
    menus = load('ai_espionage/operations','sihai_covert78','sihai_bids118')
    routes = set(menu(rows(read(mod,STRATEGIES))))
    upstream = compact((mod/'events/!nemesis_operations_diplo_events.txt').read_text(encoding='utf-8-sig'))
    need('who=event_target:smear_campaign_targetmodifier='+DISPUTE in upstream and
         'who=event_target:smear_campaign_instigatormodifier='+CAUGHT in upstream,
         'Review the two subjects of a smear')
    opening = compact((mod/'events/sihai_covert78.txt').read_text(encoding='utf-8-sig'))
    for topic,operation in zip(TOPICS,('steal_technology','sabotage_starbase','industrial_sabotage',
                                      'infiltrate_fleet_command_ai','discredit_envoy_ai')):
        for strategy,prefix in (('agro_empire','sh118_'),('sh78_cold_rivalry','sh78_policy_')):
            need((strategy,'operation_'+operation,prefix+topic) in routes,'Missing menu '+strategy+topic)
        need('if={limit={sh78_'+topic+'=yes}set_timed_spynetwork_flag={flag=sh86_bid_'+topic+
             'days=120}' in opening,'Changed bid lifetime '+topic)

    def run(opinions,player,*,rival=False,claim=False,exposed=False,burned=False,
            stale='',stamp=True,reserve=300):
        flags = {'sh_w30_target@'+PEER,'sh_w30_committed','sh_w30_window','sh_aim31_edge',
                 'sh78_window','sh86_peer@'+PEER}
        if claim:
            flags.add('sh_incoming_claim@'+PEER)
        if burned:
            flags.add('sh_burned@'+PEER)
        evidence = set(opinions)
        if exposed:
            evidence.add('opinion_exposed_espionage')
        network = {'sh78_nominated'}
        if stamp:
            network.update('sh86_bid_'+t for t in TOPICS)
        facts = dict(sh_mode30_muster=True,sh_task290_live=False,sh201_mandate=True,
                     is_subject=False,is_running_espionage_operation=False,is_pacifist=False,
                     is_galactic_community_member=True,is_militarist=True,is_materialist=False,
                     sh_active=not player,sh_player28=player,sh78_funded=True,always=True)

        def test(row,scope='network'):
            k,v,where = row
            if k in ('AND','OR','NOR','NOT'):
                parts = (test(r,scope) for r in v)
                return all(parts) if k=='AND' else any(parts)==(k=='OR')
            if k in ('owner','target','leader'):
                need(scope=='network','Wrong scope '+str(where))
                return all(test(r,k) for r in v)
            if k=='exists':
                return v in ('owner','target','leader')
            if k=='is_owned_by':
                return scope=='leader' and v=='prev.owner'
            if k=='has_envoy_task':
                return scope=='leader' and named(v,'task')=='spy_network' and named(v,'target')==PEER
            if k in ('has_country_flag','has_spynetwork_flag'):
                need(scope==('owner' if k=='has_country_flag' else 'network'),'Foreign marker')
                return v.replace('$PEER$',PEER) in (flags if scope=='owner' else network)
            if k=='has_opinion_modifier':
                need(scope=='owner' and named(v,'who')=='$PEER$','Wrong witness')
                return named(v,'modifier') in evidence
            if k in ('has_intel','has_stale_intel'):
                need(scope=='owner' and named(v,'who')==PEER,'Wrong intelligence')
                return k=='has_intel' or named(v,'intel')==stale
            if k in ('has_communications','is_neighbor_of','has_claim','has_rival','has_truce',
                     'has_overlord','is_in_federation_with','has_defensive_pact',
                     'has_non_aggression_pact','has_commercial_pact','has_research_agreement'):
                need(scope=='owner' and v in ('$PEER$',PEER),'Wrong relation')
                return k in ('has_communications','is_neighbor_of','has_claim') or (k=='has_rival' and rival)
            if k in ('is_spynetwork_level','has_available_spy_power'):
                return row.operator=='>=' and 60>=int(v)
            if k in ('has_resource','has_monthly_income'):
                cmp, = [r for r in v if r[0] in ('amount','value')]
                amount = {'energy':800,'influence':reserve,'monthly':12}[named(v,'type','monthly')]
                return cmp.operator=='>=' and amount>=int(cmp[1])
            if k=='is_country_type':
                return scope=='target' and v=='default'
            if k=='has_valid_civic':
                return v=='civic_shadow_council'
            if k=='log':
                return False
            if k in facts:
                return facts[k]==(v=='yes')
            if isinstance(v,list):
                need(scope=='owner' and named(v,'PEER') in (PEER,'$PEER$'),'Wrong subject')
            need(k in rules,'Unknown trigger '+str(where))
            return all(test(item,scope) for item in rules[k])==(v!='no')

        def passes(body):
            return all(test(r) for r in body if r[0] not in ('weight','factor','add'))

        def score(topic):
            b = named(menus['sh78_policy_'+topic],'weight')
            amount = float(named(b,'base'))
            for k,v,_ in b:
                if k=='modifier' and passes(v):
                    amount = float(named(v,'weight',amount))*float(named(v,'factor',1))
            # Read the common uplift in the EED/CCO menu independently.
            # The technology-only catch-up additive has its own extra gate.
            mods = named(menus['sh118_'+topic],'weight')
            uplift, = [v for k,v,_ in mods if k=='modifier' and
                       named(v,'has_spynetwork_flag')=='sh86_bid_'+topic and not named(v,'owner')]
            return amount, passes(uplift)

        eligible = passes(rules['sh78_pair'])
        return tuple((eligible and passes(rules['sh78_'+t]),*score(t)) for t in TOPICS)

    return run


def check(mod,old=False):
    run = replay(mod)
    off = ((False,0,False),)*5
    on = tuple((True,n,True) for n in (24,42,26,78.75,36))
    for player, proof in product((False,True),(CAUGHT,'opinion_caught_spying')):
        both = {proof,DISPUTE}
        need(run({proof},player)==on,'Uncontested evidence did not recover')
        need(run(both,player)==(on if old else off),'Disputed accusation')
        need(run({DISPUTE},player)==run(set(),player)==off,'Expired evidence reused')
        for threat in ({'claim':True},{'rival':True}):
            need(run({DISPUTE},player,**threat)==run(both,player,**threat)==on,'Independent threat lost')
            need(run(both,player,exposed=True,**threat)==run(both,player,burned=True,**threat)==off,
                 'Own exposure failed to stop the preference')
        need(run({proof},player,stamp=False)==((True,0,False),)*5,'Invented a bid')
        need(run({proof},player,reserve=299)==off,'Hostile reserve ignored')
        need(run({proof},player,stale='relative_fleet')==(on[0],*off[1:4],on[4]),'Stale fleet')
        need(run({proof},player,stale='intel_tech_relative_power')==(off[0],*on[1:]),'Stale technology')
    print('Prior' if old else 'Updated',mod,'disputed / independent claim / undisputed:',
          *(sum(r[2] for r in rows) for rows in (run(both,False),run(both,False,claim=True),run({proof},False))))


if __name__=='__main__':
    parser=ArgumentParser(description=__doc__)
    parser.add_argument('mods',nargs='+',type=Path)
    parser.add_argument('--before',type=Path)
    args=parser.parse_args()
    if args.before:
        check(args.before,True)
    for mod in args.mods:
        check(mod)
