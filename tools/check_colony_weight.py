"""Compare the ordinary colony weight with Stellar and test both outpost receipts.

Usage: python3 -IB tools/check_colony_weight.py GENERATED_MOD STELLAR
Evaluates priority, the weight and its same-outpost witness. Named economic, plan,
ship, and planet predicates are supplied facts. This does not simulate the AI.
"""
from decimal import Decimal
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
from check_engine_scopes import check_outpost_scope, statements, named
from prepare_dpe46 import block, compact, read, need
from prepare_reserve166 import COLONY_ROW, COLONY_MODIFIER


def row(mod):
    folder = mod / 'common/ai_budget'
    name = '01_alloys_budget.txt'
    text = block(read(folder, name), COLONY_ROW)
    (_, entry, _), = statements(folder, name, extract=lambda t: block(t, COLONY_ROW))
    return text, named(entry, 'weight')


def holds(body, state):
    """No default for unrecognised conditions or operators."""
    def test(item):
        key, value, place = item
        if key in ('is_difficulty','value') and item.operator == '>':
            return state[key] > int(value)
        need(item.operator == '=', str(place))
        if key == 'timed_flag_days_left':
            flag, days = value
            need((flag[0],flag.operator,days[0],days.operator) == ('flag','=','value','>'), str(place))
            return state[key].get(flag[1], 0) > int(days[1])
        if key == 'factor':
            return True
        if key == 'OR':
            return any(map(test, value))
        if key == 'AND':
            return all(map(test, value))
        if key == 'NAND':
            return not all(map(test, value))
        if key == 'NOR':
            return not any(map(test, value))
        if key == 'NOT':
            need(len(value) == 1, str(place))
            return not test(value[0])
        if key.startswith('any_'):
            return any(holds(value, obj) for obj in state[key])
        if isinstance(value, list):
            return holds(value, state[key])
        if ((key == 'exists' and isinstance(state[key], set))
                or (key.startswith('has_') and key.endswith('_flag'))):
            return value in state[key]
        return state[key] == value
    return all(map(test, body))


def outposts(mod):
    """Replay .243 and its one-day .244 against independent ship and station fixtures."""
    events = {named(v,'id'):(k,v) for k,v,_ in statements(mod/'events','sihai_settlement.txt')
              if k in ('ship_event','country_event')}
    kind, start = events['sihaiwater.243']
    review_kind, review = events['sihaiwater.244']
    need((kind,review_kind)==('ship_event','country_event'),'Unexpected receipt scopes')
    check_outpost_scope(start)
    issue = named(named(start,'immediate'),'if')
    call = named(named(issue,'owner'),'country_event')
    need(named(call,'days')=='1' and named(named(call,'scopes'),'from')=='root.solar_system',
         'Original ship may move or disappear before confirmation')
    select = named(issue,'if')
    saved = named(named(select,'solar_system'),'set_timed_star_flag')
    need(named(saved,'flag')=='sh244_selected@root.owner' and named(saved,'days')=='2',
         'Ticket snapshot must outlive day one only')
    # Only the final success branch may mark a station or spend a survey.
    *steps, cleanup = named(review,'immediate')
    need(cleanup[0]=='if' and named(named(cleanup[1],'from'),'remove_star_flag')=='sh244_selected@root'
         and holds(named(cleanup[1],'limit'),{'exists':{'from'},'from':{'has_star_flag':{'sh244_selected@root'}}})
         and not holds(named(cleanup[1],'limit'),{'exists':set()}),
         'Finish the exception once, including on a rejected station')
    reasons = ('no_system','inactive','no_base','system','control','no_ship','owner','duplicate')
    need(len(steps)==len(reasons)+1 and steps[-1][0]=='else' and
         all([k for k,_,_ in branch]==['limit','log'] for _,branch,_ in steps[:-1]),
         'Failure branch modifies the ticket or station')
    success = named(steps,'else')
    chart = named(success,'if')
    chosen = named(chart,'if')
    clear, = [v for k,v,_ in chart if k=='if' and named(v,'sh232_clear')=='yes']
    marked = named(named(named(named(success,'from'),'starbase'),'ship'),'set_timed_ship_flag')
    need(named(marked,'flag')=='sh_settle_post@root' and named(marked,'days')=='1080',
         'Expected only the original builder’s actual station to carry the evidence')
    target = 'event_target:sh232_site@this'
    owner = dict(sh_028_active='yes', is_nomadic='no', is_difficulty=5,
                 has_country_flag={'sh_chart28_lead','sh232_selected','sh_aim31_edge'},
                 sh232_ticket='yes', sh_direction41_single='yes', exists={target})
    owner[target] = dict(is_same_value='root.solar_system')
    post = dict(has_ship_flag=set(), is_owned_by='root', exists={'solar_system'},
                solar_system=dict(is_same_value='from'))
    base = dict(exists={'ship'}, ship=post, is_controlled_by='root')
    system = dict(has_star_flag={'sh_chart28_mine@root'}, is_owned_by='root',
                  exists={'starbase'},starbase=base, is_in_sensor_range_of_country='root',
                  is_surveyed=dict(who='root', status='yes'))
    def receipts(initial=None, start_owner=owner, later=None, place=system):
        # No station on day zero. The initial ownership read is diagnostic.
        trigger = {'has_global_flag':{'sh_runtime40_ready'}, 'exists':{'owner','solar_system'},
                   'solar_system':{'is_owned_by':'other'}, 'owner':start_owner, **(initial or {})}
        if not holds(named(start,'trigger'),trigger) or not holds(named(issue,'limit'),trigger):
            return 'unscheduled'
        snapshot = holds(named(select,'limit'),trigger)
        site = dict(place)
        if snapshot:
            site['has_star_flag'] = site['has_star_flag'] | {'sh244_selected@root'}
        # Day one has no callback ship, no owner chain and no original FROM.
        country = {**owner, target:dict(is_same_value='from'), 'exists':{target,'from'},
                   'has_global_flag':{'sh_runtime40_ready'}, 'from':site, **(later or {})}
        for reason, (_,branch,_) in zip(reasons,steps):
            if holds(named(branch,'limit'),country):
                return reason
        evidence = holds(named(chart,'limit'),country)
        return ('post', evidence and holds(named(chosen,'limit'),country),
                evidence and holds(named(clear,'limit'),country))

    for origin in ('planet','country',None):
        context = {'from':origin, 'exists':{'owner','solar_system','from'}} if origin else {}
        need(receipts(initial=context)==('post',True,True),'Builder or system taken from unreliable caller')
    need(receipts(initial={'solar_system':{'is_owned_by':'root'}})==('post',True,True),
         'A ready callback still requires confirmation')
    for invalid in ({'owner'},{'solar_system'}):
        need(receipts(initial={'exists':invalid})=='unscheduled','Unbound country/system')
    for why, changes in (
        ('no_system',dict(later={'exists':{target}})),
        ('inactive',dict(later={'sh_028_active':'no'})),
        ('inactive',dict(later={'has_global_flag':set()})),
        ('no_base',dict(place=dict(system,exists=set()))),
        ('system',dict(place=dict(system,is_owned_by='other'))),
        ('control',dict(place=dict(system,starbase=dict(base,is_controlled_by='other')))),
        ('no_ship',dict(place=dict(system,starbase=dict(base,exists=set())))),
    ):
        need(receipts(**changes)==why,'Outpost incorrectly credited: '+why)
    for ship, reason in ((dict(post,is_owned_by='other'),'owner'), (dict(post,exists=set()),'owner'),
                         (dict(post,solar_system=dict(is_same_value='other')),'owner'),
                         (dict(post,has_ship_flag={'sh_settle_post@root'}),'duplicate')):
        need(receipts(place=dict(system,starbase=dict(base,ship=ship)))==reason,
             'Incorrect station or duplicate callback')
    for change in (dict(start_owner=dict(owner,sh232_ticket='no')),
                   dict(start_owner={**owner,target:dict(is_same_value='other')}),
                   dict(later={'sh232_ticket':'no'}),dict(later={'sh_direction41_single':'no'}),
                   dict(place=dict(system,is_surveyed=dict(who='root',status='no'))),
                   dict(place=dict(system,is_in_sensor_range_of_country='other'))):
        need(receipts(**change)==('post',False,True),'Ordinary and selected outposts conflated')
    need(receipts(later={target:dict(is_same_value='other')})==('post',False,False) and
         receipts(place=dict(system,has_star_flag=set()))==('post',False,False),
         'Unrelated station consumed pending evidence')
    print('25 two-stage outpost comparisons passed, including delayed ownership and mismatched tickets.')
    month_boundary(mod)


def month_boundary(mod):
    """Exercise the actual .6 cleanup independently of AI budget eligibility."""
    pulse, = [body for k,body,_ in statements(mod/'events','sihai.txt')
              if k=='country_event' and named(body,'id')=='sihaiwater.6']
    active, = [v for k,v,_ in named(pulse,'immediate') if k=='else_if' and named(v,'sh_role65_review')=='yes']
    clear, = [v for k,v,_ in active if k=='if' and named(v,'sh232_clear')=='yes']
    need([k for k,_,_ in clear]==['limit','sh232_clear'],'Month-end cannot extend the original bid')
    site = 'event_target:sh232_site@root'
    flags = {'sh232_selected','sh_aim31_edge'}
    country = dict(is_variable_set='sh232_a',sh232_witness='no',sh232_ticket='yes',
                   exists={site},has_country_flag=flags,sh_direction41_single='yes')
    neighbor = dict(is_owned_by='root',exists={'starbase'},starbase=dict(is_controlled_by='root'))
    danger = dict(who='root',safety_buffer='yes',value=0)
    star = dict(has_star_flag={'sh244_selected@root','sh_chart28_mine@root'},
                is_owned_by='root',is_in_sensor_range_of_country='root',is_surveyed=dict(who='root',status='yes'),
                has_access_fleet='root',hostile_military_power=danger,any_neighbor_system=[neighbor])
    def revoked(place=star, **changes):
        return holds(named(clear,'limit'),{**country,site:place,**changes})
    need(not revoked() and not revoked(place={},sh232_witness='yes'),
         'Crossing month-end lost a valid new post or an ordinary unowned prospect')
    bad_country = [dict(sh232_ticket='no'),dict(exists=set()),dict(sh_direction41_single='no'),
                   dict(has_country_flag={'sh232_selected'}),dict(has_country_flag={'sh_aim31_edge','sh_n71_hearing'})]
    bad_site = [dict(has_star_flag={'sh_chart28_mine@root'}),dict(has_star_flag={'sh244_selected@root'}),
                dict(has_star_flag={'sh244_selected@other','sh_chart28_mine@root'}),dict(is_owned_by='other'),
                dict(is_in_sensor_range_of_country='other'),dict(is_surveyed=dict(who='root',status='no')),
                dict(has_access_fleet='other'),dict(hostile_military_power=dict(danger,value=1)),
                dict(any_neighbor_system=[]),dict(any_neighbor_system=[dict(neighbor,starbase=dict(is_controlled_by='other'))])]
    need(all(revoked(**bad) for bad in bad_country) and all(revoked(dict(star,**bad)) for bad in bad_site),
         'Expired, unrelated, inaccessible or invalid ticket survived month-end')
    print(f'{2+len(bad_country)+len(bad_site)} monthly outpost cleanup checks passed.')


def check(generated, stellar):
    upstream, original = row(stellar)
    text, local = row(generated)
    need(text.count(COLONY_MODIFIER) == 1 and
         compact(text.replace(COLONY_MODIFIER, '')) == compact(upstream),
         'Unexpected edits to the Stellar colony row')
    (extra,) = [v for k,v,_ in local if k == 'modifier' and named(v,'sh239_funded')]
    factors = {k:v for k,v,_ in statements(stellar/'common/scripted_variables','stellarai_vars_*.txt')
               if k.startswith('@stellarai_') and 'colony' in k}
    (_, witness, _), = statements(generated/'common/scripted_triggers','sihai_settlement.txt',
                                   extract=lambda t: block(t,'sh239_funded'))

    def weight(script, state):
        value = Decimal(named(script, 'weight'))
        for key, rule, _ in script:
            if key == 'modifier' and holds(rule, state):
                x = named(rule, 'factor')
                value *= Decimal(factors.get(x, x))
        return value

    def station(backed=True, bid=True, valid=True):
        world = {'has_planet_flag':{'sh239_bid@root'} if bid else set(),
                 'sh239_world':'yes' if valid else 'no'}
        return {'sh239_post':'yes',
                'ship':{'has_ship_flag':{'sh239_backed@root'} if backed else set()},
                'solar_system':{'any_system_planet':[world]}}

    facts = dict(is_ai='yes', is_same_value='root', is_at_war='no', country_uses_bio_ships='no',
                 has_global_flag={'sh_runtime40_ready'},
                 has_country_flag={'sh_stellar79','sh_settle_funding','sh_settle_colony','sh_settle_check_posts'},
                 stellarai_managed_empire='yes', stellarai_energy_critical='no', stellarai_economic_crisis='no',
                 stellarai_colonization_push='yes', stellarai_opening_colonization_push='yes',
                 stellarai_war_fleet_push='no', sh_bid33_sh_settle_colony_alloys='yes',
                 any_owned_starbase=[station()], any_owned_fleet=[])
    count = 0

    def case(eligible, base=None, **changes):
        nonlocal count
        data = dict(facts, **changes)
        data['sh239_funded'] = 'yes' if holds(witness, data) else 'no'
        before, after = weight(original, data), weight(local, data)
        need(base is None or before == Decimal(base), f'Upstream weight changed: {before}')
        need(after == before * (Decimal('1.2') if eligible else 1),
             f'Wrong colony weight in {changes}: {before} -> {after}')
        count += 1

    case(True, '0.875')
    case(True, '0.75', stellarai_opening_colonization_push='no')
    case(True, '0.875', any_owned_starbase=[station(), station()])
    case(False, '0.125', stellarai_opening_colonization_push='no', stellarai_colonization_push='no',
         is_at_war='yes', stellarai_war_fleet_push='yes')
    case(False, any_owned_fleet=[{'is_ship_class':'shipclass_colonizer'}])
    case(False, any_owned_starbase=[])
    case(False, any_owned_starbase=[station(valid=False)])
    case(False, any_owned_starbase=[station(bid=False),station(backed=False)])
    # Change each individual guard without disabling any other guard.
    for key, value, _ in extra:
        if key in ('factor','sh239_funded'):
            continue
        if key == 'NAND':
            return not all(map(test, value))
        if key == 'NOR':
            for kind, flag, _ in value:
                case(False, **{kind:facts[kind] | {flag}})
        elif key.endswith('_flag'):
            case(False, **{key:facts[key] - {value}})
        else:
            case(False, **{key:'yes' if value=='no' else 'no'})
    print(f'{count} offline checks passed. 0.875 -> 1.05, 0.75 -> 0.90. No engine orders asserted.')


def review(mod):
    """Exercise the real first branch of .142, including the alternative."""
    (event,) = (body for k,body,_ in statements(mod/'events', 'sihai_accord.txt')
                if k == 'country_event' and named(body, 'id') == 'sihaiwater.142')
    first, second = named(event, 'immediate')[1:3]
    need((first[0], second[0]) == ('if', 'else_if') and named(first[1], 'sh_home_choice') == 'yes'
         and named(named(second[1], 'limit'), 'sh_access_start') == 'yes', 'Check review order')
    rules = {k:v for k,v,_ in statements(mod/'common/scripted_triggers', 'sihai_settlement.txt')}
    flags = {'sh_settle_check_posts','sh_bill_site','sh_site63_colony'}
    system = {'any_system_planet':[{'sh239_world':'yes'}]}
    station = dict(is_controlled_by='root',has_starbase_module='shipyard',exists='fleet',
                   fleet={'is_disabled':'no'},sh239_post='yes',solar_system=system)
    base = dict(has_country_flag=flags,sh_follow_plan='yes',sh_mode30_build='yes',
                sh_settle_room='yes',sh_settle_colony_cost='yes',any_owned_fleet=[],
                any_owned_starbase=[station],sh_access_start='yes')

    def chosen(**changes):
        facts = dict(base, **changes)
        for gate in ('sh239_colony_ready','sh_settle_post_world'):
            facts[gate] = 'yes' if holds(rules[gate],facts) else 'no'
        return next(k for k,body,_ in (first,second) if holds(named(body,'limit'),facts))

    # A shipyard and the surveyed planet need not be at the same station.
    yard = dict(station,sh239_post='no')
    site = dict(station,has_starbase_module='other')
    need(chosen() == chosen(any_owned_starbase=[yard,site]) == 'if', 'Review missed')
    controls = [dict(has_country_flag=flags-{x}) for x in flags]
    controls += [dict(has_country_flag=flags|{x}) for x in
                 ('sh_settle_lock','sh_site63_served','sh_settle_consolidate')]
    controls += [{key:'no'} for key in ('sh_follow_plan','sh_mode30_build',
                                        'sh_settle_room','sh_settle_colony_cost')]
    controls += [dict(any_owned_fleet=[dict(is_ship_class='shipclass_colonizer')])]
    controls += [dict(any_owned_starbase=[obj]) for obj in (
        yard,site,dict(station, fleet={'is_disabled':'yes'}),
        dict(station,solar_system={'any_system_planet':[{'sh239_world':'no'}]}))]
    for change in controls:
        need(chosen(**change) == 'else_if', f'Unrelated review blocked by {change}')
    print(f'{len(controls)+2} priority comparisons passed. Deferral remains possible.')


if __name__ == '__main__':
    outposts(Path(sys.argv[1]))
    check(*map(Path, sys.argv[1:]))
    review(Path(sys.argv[1]))
