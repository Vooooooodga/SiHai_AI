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
    has(country[7901],'has_country_flag = sh_ratify79_hearing@from is_democratic_authority = yes',
        'sh_ratify79_clear = { PEER = from } sh_ratify80_evidence = { PEER = from } sh_ratify79_links = { PEER = from }',
        'flag = sh_ratify79_vote@from days = 1080')
    has(effects['sh_route39_mutual'],'remove_country_flag = sh_route56_endorsed@from',
        'limit = { has_country_flag = sh_route56_endorsed@from NOR = { has_country_flag = sh_gap35@from '
        'has_country_flag = sh_route39_repair@from has_country_flag = sh_route39_repeat@from } } sh_ratify79 = { PEER = from }')
    has(effects['sh_aid28_recognise'],'flag = sh_aid28_proven@$ALLY$ days = 1800 } sh_ratify79 = { PEER = $ALLY$ }')
    source = ' '.join((folder(common/'scripted_effects')+' '+events).split())
    expect(source.count('sh_ratify79 = { PEER = ')==2,'Unexpected basis for approval')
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
          'two approval sources, hearing, eligibility and sampled gift episodes.')


if __name__ == '__main__':
    parser = ArgumentParser(description=__doc__)
    parser.add_argument('game',type=Path)
    check(parser.parse_args().game)
