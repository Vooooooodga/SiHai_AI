"""Read-only source audit. Usage: python3 -B tools/check_vassals80.py GAME SCRIPT_DOCUMENTATION."""
import argparse
import json
from pathlib import Path
import re

from check_save_surface import code, require
from check_espionage_stack import top
from prepare_subject91 import STOCK, ROUTE, ACTION, subject_files
from prepare_dpe46 import block, compact, read

ROOT = Path(__file__).resolve().parents[1]
ADDON = ROOT / 'integrations/vassals/mod/sihai_vassals'
CORE = ROOT / 'mod/sihai'
TOPICS = {'autonomy', 'market', 'shield', 'ballot', 'survey'}


def source(path):
    return code(path.read_bytes())


def definitions(folder):
    return {key for path in folder.glob('*.txt') for key, _ in top(source(path))}


def check_fulfillment(data, fields):
    def compact(body):
        return ' '.join(body.split())

    def contains(body, *clauses):
        flat = compact(body)
        for clause in clauses:
            require(clause in flat, 'Missing safeguard: ' + clause)

    rules = dict(top(data))
    # The restricted-vote clause remains available under Personal Oversight.
    contains(fields['subject_can_do_diplomacy'], 'resolution_bureaucraticsurveillance_personal_oversight')
    contains(fields['subject_can_do_diplomacy_but_not_vote'],
             'set_rule_can_subject_vote = no', 'set_rule_can_subject_do_diplomacy = yes')
    contains(rules['shv80_ballot'], 'shv80_diplomacy_legal = yes')
    require('shv80_diplomacy_legal' not in rules['shv80_market'], 'Commercial access does not require a vote')

    events = {re.search(r'\bid = sihaivassals\.(\d+)', body)[1]: body
              for key, body in top(data) if key == 'agreement_event'}
    contains(events['82'], 'has_agreement_flag = shv80_upheld', 'shv80_matched = no',
             'remove_agreement_flag = shv80_upheld', 'id = sihaivassals.83 days = 90')
    contains(events['82'], 'has_agreement_flag = shv80_checking has_agreement_flag = shv80_upheld',
             'has_agreement_flag = shv80_checking OR = { shv80_matched = no '
             'NOR = { agreement_preset = preset_vassal agreement_preset = preset_subsidiary }',
             'remove_agreement_flag = shv80_checking remove_agreement_flag = shv80_open')
    contains(events['83'], 'has_agreement_flag = shv80_checking shv80_live = yes shv80_matched = yes',
             'flag = shv80_upheld days = 180', 'flag = shv80_verified@overlord days = 180',
             'sh_ratify79_clear = { PEER = overlord } sh_ratify80_evidence = { PEER = overlord }',
             'limit = { is_imperial_authority = yes }',
             'NOR = { has_country_flag = sh_ratify79_record@overlord has_country_flag = sh_ratify80_archive@overlord }',
             'flag = sh_ratify79_record@overlord days = 180', 'else = { sh_ratify79 = { PEER = overlord } }')
    require(not re.search(r'\bflag = sh_ratify80_archive', data), 'Petition must not activate long imperial archive')
    contains(rules['shv80_file'], 'flag = shv80_ask_$CLAUSE$ days = 1080', 'id = sihaivassals.84 days = 720')
    evidence = dict(top(source(CORE/'common/scripted_triggers/sihai_ratify79.txt')))['sh_ratify80_evidence']
    contains(evidence, 'has_country_flag = shv80_verified@$PEER$ has_overlord = $PEER$ any_agreement = {',
             'has_agreement_flag = shv80_upheld', 'target = { is_same_value = prevprev }',
             'owner = { is_same_value = prevprev.overlord }', compact(rules['shv80_matched']))
    require(not re.search(r'\bshv\w+\s*=', evidence), 'Core must not call optional rules')
    contains(source(CORE/'events/sihai_ratify79.txt'),
             'else_if = { limit = { NOT = { sh_ratify80_evidence = { PEER = from } } }',
             'else_if = { limit = { NOT = { sh_ratify79_links = { PEER = from } } }')


def check(game, docs):
    game_info = json.loads((game/'launcher-settings.json').read_text(encoding='utf-8-sig'))
    require(game_info.get('rawVersion') == 'v4.6.2' and '(9281)' in game_info['version'], 'Review stock version')
    common = game/'common'
    content = []
    for path in sorted(ADDON.rglob('*.txt')):
        text = source(path)
        require(text.count('{') == text.count('}'), str(path))
        require(list(top(text)), 'Empty script: ' + str(path))
        content.append(text)
    data = '\n'.join(content)
    # The optional local proposal selector is the only external consumer.
    overlay=subject_files(game)
    action=block(overlay[STOCK],ACTION)
    require(overlay[ROUTE]=='shv91_route = { always = yes }\n' and
            compact(read(ADDON,ROUTE))=='shv91_route={always=no}', 'Review proposal activation')
    bid=compact(block(action,'should_ai_propose'))
    require(bid.endswith('modifier={factor=2shv91_bid=yes}}') and
            overlay[STOCK].count('shv91_bid')==1,'Review demand proposal consumer')
    from prepare_treaties97 import TREATIES, FILE
    treaties=overlay[FILE]
    require('is_megacorp=yes' in compact(block(treaties,'sh97_commercial_pact')),
            'Missing standalone corporate preference')
    security=compact(block(treaties,'sh97_security_caution'))
    require('OR={sh97_caution=yessh_reserve79={PEER=from}AND={is_neighbor_of=fromis_militarist=yes' in security
            and 'OR={sh_style79_hegemony=yeshas_valid_civic=civic_nationalistic_zeal' in security
            and 'AND={is_authoritarian=yesOR={is_imperial_authority=yesis_dictatorial_authority=yes}}' in security
            and 'NOR={has_country_flag=sh_aid28_proven@fromis_in_federation_with=fromhas_defensive_pact=fromis_guaranteeing=fromhas_truce=from}' in security
            and 'sh_trend_fresh={PEER=fromINTEL=relative_fleet}relative_power={who=fromcategory=fleetvalue>equivalent}' in security,
            'Security caution must be contextual and depend on current fleet knowledge')
    native=read(game,STOCK)
    require('root is recipient, from is actor' in native,'Review diplomatic roles')
    muster=compact(block(treaties,'sh97_muster'))
    require(muster==('sh97_muster={has_country_flag=sh_w30_committedhas_country_flag=sh_w30_window'
                     'NOT={has_country_flag=sh_w30_hold}sh_mode30_muster=yesexists=from'
                     'has_country_flag=sh_w30_target@fromis_neighbor_of=fromhas_claim=fromNOT={has_truce=from}}')
            and 'has_claim=from' in compact(block(treaties,'sh97_harm')), 'Review bilateral mobilization scope')
    for kind in TREATIES:
        name='action_form_'+kind
        caution='sh97_security_caution' if kind in ('defensive_pact','non_aggression_pact') else 'sh97_caution'
        new=block(overlay[STOCK],name)
        require(block(new,'possible')==block(block(native,name),'possible'),'Changed treaty requirements')
        for field in ('should_ai_propose','ai_acceptance'):
            scoreset=compact(block(new,field))
            split=field=='should_ai_propose' and kind!='defensive_pact'
            if split:
                require('modifier={factor=0sh97_pair=yessh97_muster=yes}' in scoreset
                        and 'sh97_harm=yessh97_muster=no' in scoreset and scoreset.count('sh97_muster=')==2,
                        'Missing exclusive proposal veto '+kind)
            else:
                require('sh97_muster' not in scoreset,'Unexpected disclosure or redundant veto')
                if field=='should_ai_propose':
                    require('modifier={factor=0sh97_pair=yessh97_harm=yes}' in scoreset,'Defensive proposal veto')
            require(scoreset.count('sh97_pair=yes')==3+int(split) and scoreset.count('sh97_harm=yes')==1
                    and scoreset.count('sh97_harm=no'+caution+'=yes')==1
                    and scoreset.count('sh97_harm=no'+caution+'=nosh97_constructive=yessh97_'+kind+'=yes')==1,
                    'Review treaty priority '+kind)
        require(new.count('desc = SIHAI_PACT97_REASON')==3,'Missing acceptance reason')
    require(not re.search(r'\b(?:set_|remove_|add_resource|log\s*=)',treaties),'Treaty scoring must be read only')
    require(not set(re.findall(r'\b(sh_\w+)\s*=',treaties))-definitions(CORE/'common/scripted_triggers'),
            'Unknown core treaty trigger')
    labels=list((CORE/'localisation').glob('*/*.yml'))
    require(len(labels)==10 and all(read(CORE,path.relative_to(CORE)).count('SIHAI_PACT97_REASON:0 "')==1
                                    for path in labels),'Missing or duplicate treaty translation')
    print('Verified four proposal and acceptance branches and ten neutral labels.')
    checks=dict(top(data))
    def ordered(name, *tokens):
        text=compact(checks[name])
        pos=0
        for token in tokens:
            ix=text.find(token,pos)
            require(ix>=0,'Review '+name+' at '+token)
            pos=ix+len(token)
    ordered('shv91_free','shv91_route=yes','shv79_voice=yes','sh_speaker=yes','sh_mode30_civil=yes',
            'sh_urgent_front=no','sh_risk46={MONTHS=12}','sh_mask80_orders','sh_style79_closed=yes')
    ordered('shv91_pair','has_truce=$PEER$','sh_sensitive_link={PEER=$PEER$}',
            'sh_hurt28_unresolved={PEER=$PEER$}','shv91_patron=yes','shv91_market={PEER=$PEER$}',
            'INTEL=relative_fleet','INTEL=diplomatic_pacts','sh_trend_fresh={PEER=$PEER$INTEL=opinion_breakdown}',
            '$PEER$={trust={who=prevvalue>=50}}','relative_power={who=$PEER$category=fleetvalue>equivalent}')
    ordered('shv91_bid','has_country_flag=shv91_window','has_country_flag=shv91_target@from',
            'shv91_free=yes','shv91_pair={PEER=from}')
    annual=compact(block(read(ADDON,'events/sihai_vassals91.txt').split('id = sihaivassals.92')[0],'immediate'))
    require(annual.count('random_neighbor_country=')==1 and 'shv91_pair={PEER=prev}' in annual
            and 'flag=shv91_target@prevdays=195' in annual and 'flag=shv91_windowdays=180' in annual and 'flag=shv91_restdays=720' in annual,
            'Review shortlist lifetime or scope')
    require('from = { has_country_flag = shv91_window has_country_flag = shv91_target@root }' in ' '.join(data.split()),
            'Do not treat unrelated new subjects as matches')
    diplomacy=read(game,'common/intel_categories/01_intel_diplomacy.txt')
    require('from={trust={who=rootvalue<50}}' in bid and
            'trust - Checks the country' in read(docs,'triggers.log'),
            'Review native trust direction or threshold')
    require('opinion_breakdown' in diplomacy and 'diplomatic_pacts' in diplomacy and
            'relative_fleet' in read(game,'common/intel_categories/04_intel_military.txt'),'Review intel categories')
    fields = {k: v for k, v in top(source(common/'agreement_term_values/00_agreement_term_values.txt'))}
    term_refs = re.findall(r'has_term_value\s*=\s*\{\s*term\s*=\s*(\w+)\s+value\s*=\s*(\w+)',data)
    require(len(term_refs) == len(re.findall(r'\bhas_term_value\s*=',data)), 'Term reference not understood')
    pairs = set(term_refs)
    for key, value in pairs:
        require(value in fields and re.search(r'\bterm\s*=\s*'+key+r'\b', fields[value]), value)
    for pattern, folder in [('agreement_preset','agreement_presets'),('has_valid_civic','governments/civics'),
                            ('has_authority','governments/authorities'),('RESOLUTION','resolutions')]:
        missing = set(re.findall(r'\b'+pattern+r'\s*=\s*(\w+)',data)) - definitions(common/folder)
        require(not missing, f'Missing {folder}: {missing}')
    for group in ('scripted_triggers','scripted_effects'):
        local = definitions(ADDON/'common'/group)
        core = definitions(CORE/'common'/group)
        require(not local & core, 'Core collision')
        for key in local:
            require(len(re.findall(r'\b'+key+r'\s*=',data + ' ' + block(action,'should_ai_propose'))) > 1, 'Unused '+key)
    refs = set(re.findall(r'\b(sh_\w+)\s*=',data))
    missing = refs - definitions(CORE/'common/scripted_triggers') - definitions(CORE/'common/scripted_effects')
    require(not missing, f'Missing core calls: {missing}')
    hooks = source(common/'on_actions/00_on_actions.txt')
    receipts={re.search(r'\bid = sihaivassals\.(\d+)',body)[1]: compact(body)
              for k,body in top(data) if k=='country_event'}
    require('flag=shv81_observeddays=195' in annual and
            'trigger={has_country_flag=shv81_observed}' in receipts['96'] and
            'every_relation={limit={has_country_flag=shv100_reviewhas_country_flag=shv91_target@root'
            'shv79_voice=yessh_trend_fresh={PEER=rootINTEL=diplomatic_pacts}'
            'NOT={root={has_overlord=prev}}}remove_country_flag=shv91_window'
            'remove_country_flag=shv100_reviewremove_country_flag=shv91_target@root' in receipts['96']
            and not any(k in receipts['96'] for k in ('shv91_rest','shv100_tried','random_','set_timed_')),
            'Only withdraw a current same-peer bid visible to its owner')
    require('on_war_beginning={events={sihaivassals.93sihaivassals.96}}' in compact(data)
            and 'on_war_entered={events={sihaivassals.93sihaivassals.96}}' in compact(data)
            and 'on_becoming_subject={events={sihaivassals.92sihaivassals.94sihaivassals.96}}' in compact(data),
            'Review proposer interruption hooks')
    for n in ('93','94'):
        require('trigger={OR={has_country_flag=shv91_windowhas_country_flag=shv100_review}}'
                'immediate={remove_country_flag=shv91_windowremove_country_flag=shv100_review' in receipts[n]
                and 'shv91_rest' not in receipts[n] and 'set_timed_country_flag' not in receipts[n],
                'Interruption must revoke the preference without a new draw')
    require('remove_country_flag=shv91_target@rootremove_country_flag=shv100_review' in receipts['92']
            and 'flag=shv100_reviewdays=195}country_event={id=sihaivassals.95days=181scopes={from=prev}}' in annual
            and 'modifier={factor=0.5root={has_country_flag=shv100_tried@prev}}' in annual,
            'Review terminal receipt and next-draw weight')
    follow=receipts['95']
    require('trigger={has_country_flag=shv100_review}immediate={remove_country_flag=shv100_reviewremove_country_flag=shv91_window' in follow
            and 'exists=fromfrom={has_overlord=root}' in follow
            and 'else_if={limit={exists=fromshv91_free=yesshv91_pair={PEER=from}}' in follow
            and 'flag=shv100_tried@fromdays=1080' in follow
            and not any(x in follow for x in ('random_', 'country_event=', 'shv91_rest', 'add_opinion','add_loyalty')),
            'Review bounded observation without attribution')
    for name in ('on_war_beginning','on_war_entered','on_yearly_pulse_country','on_agreement_change_accepted','on_becoming_subject'):
        require(name+' = {' in hooks and name+' = {' in data, name)
    events = re.findall(r'(?m)^(?:country|agreement)_event = \{\s*id = (sihaivassals\.\d+)',data)
    require(len(events) == len(set(events)) == 11 and
            set(events) == set(re.findall(r'\bsihaivassals\.\d+',data)), 'Event references')
    for name in ('shv80_file','shv80_topic'):
        calls = re.findall(name+r' = \{ CLAUSE = (\w+)',data)
        require(len(calls) == len(TOPICS) and set(calls) == TOPICS, name)
    for name in ('shv80_hearing','shv80_matched','shv80_still_wanted'):
        body = dict(top(data))[name]
        require(set(re.findall(r'shv80_ask_(\w+)',body)) == TOPICS, name)
    require(not re.search(r'\b(?:add_resource|declare_war|set_agreement_terms|set_agreement_preset|set_subject_of|set_rule_\w+)\s*=',data), 'Unexpected direct control')
    require(data.count('sh_ratify79 =') == 1 and 'shv80_matched = yes' in data, 'Review fulfillment')
    check_fulfillment(data, fields)
    for file, keys in {
        'effects': ('country_event','agreement_event','add_loyalty','add_opinion_modifier','set_timed_country_flag',
                    'set_timed_agreement_flag','remove_agreement_flag'),
        'triggers': ('is_war_participant','has_term_value','has_agreement_flag','has_loyalty','has_monthly_loyalty',
                     'has_opinion_modifier','agreement_preset','any_agreement','has_overlord'),
        'scopes': ('owner','target','overlord')
    }.items():
        docs_text = (docs/(file+'.log')).read_text(encoding='utf-8-sig')
        for key in keys:
            require(re.search(r'(?m)^'+key+' -',docs_text), key)
    loc = set(re.findall(r'\bSHV80_\w+',data)) | {'shv79_defence'}
    for lang in ('simp_chinese','english'):
        file, = (ADDON/'localisation'/lang).glob('*.yml')
        raw = file.read_bytes()
        require(raw.startswith(b'\xef\xbb\xbf'), str(file))
        keys = re.findall(r'(?m)^\s*(\w+):0 ',raw.decode('utf-8-sig'))
        require(len(keys)==len(loc) and set(keys)==loc, str(file))
    desc = (ADDON/'descriptor.mod').read_text()
    require(ADDON.with_suffix('.mod').read_text() == desc+'path="mod/sihai_vassals"\n', 'Descriptor mismatch')
    core_name, = re.findall(r'(?m)^name=(".+")$',(CORE/'descriptor.mod').read_text())
    require(core_name in desc, 'Core dependency')
    print(f'4.6.2: {len(pairs)} term/value pairs, {len(events)} events, 5 callback types, {len(refs)} core calls, 5 petitions, {len(loc)} bilingual keys.')
    print('Static references only. No claim of live delivery or accepted renegotiation.')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('game',type=Path)
    parser.add_argument('docs',type=Path)
    args = parser.parse_args()
    check(args.game, args.docs)
