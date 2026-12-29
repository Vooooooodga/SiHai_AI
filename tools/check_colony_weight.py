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
        if key == 'is_difficulty' and item.operator == '>':
            return state[key] > int(value)
        need(item.operator == '=', str(place))
        if key == 'factor':
            return True
        if key == 'OR':
            return any(map(test, value))
        if key == 'AND':
            return all(map(test, value))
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
    """Run the actual .243 guards with only a station and its own country."""
    event, = [body for key,body,_ in statements(mod/'events','sihai_settlement.txt')
              if key == 'ship_event' and named(body,'id') == 'sihaiwater.243']
    check_outpost_scope(event)
    chart, post = [value for key,value,_ in named(event,'immediate') if key == 'if']
    chosen = named(chart,'if')
    target = 'event_target:sh232_site@this'
    owner = dict(sh_028_active='yes', is_nomadic='no', is_difficulty=5,
                 has_country_flag={'sh_chart28_lead','sh232_selected','sh_aim31_edge'},
                 sh232_ticket='yes', sh_direction41_single='yes', exists={target})
    owner[target] = dict(is_same_value='root.solar_system')
    system = dict(has_star_flag={'sh_chart28_mine@root.owner'}, is_owned_by='root.owner',
                  is_in_sensor_range_of_country='root.owner',
                  is_surveyed=dict(who='root.owner', status='yes'))
    def receipts(**changes):
        ship = dict(has_global_flag={'sh_runtime40_ready'}, exists={'owner','solar_system'},
                    owner=owner, solar_system=system)
        ship.update(changes)
        active = holds(named(event,'trigger'),ship)
        return (active and holds(named(post,'limit'),ship),
                active and holds(named(chart,'limit'),ship) and holds(named(chosen,'limit'),ship))

    for origin in ('planet','country',None):
        context = {'from':origin, 'exists':{'owner','solar_system','from'}} if origin else {}
        need(receipts(**context) == (True,True), 'Outpost used the caller as its owner')
    for bad in (dict(exists={'owner'}), dict(exists={'solar_system'}),
                dict(solar_system=dict(system,is_owned_by='other'))):
        need(receipts(**bad) == (False,False), 'Invalid outpost credited')
    for mismatch in (dict(owner=dict(owner,sh232_ticket='no')),
                     dict(owner={**owner,target:dict(is_same_value='other')}),
                     dict(solar_system=dict(system,is_surveyed=dict(who='root.owner',status='no')))):
        need(receipts(**mismatch) == (True,False), 'Ordinary and selected outposts conflated')
    print('9 outpost receipt comparisons passed, including planet FROM.')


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
