"""python3 -IB tools/check_colony_adapt262.py GENERATED_MOD

Replay the actual ordinary Stellar budget row. Use supplied domestic facts,
not a simulated native plan, its destination, or an inferred ship purchase.
"""
from decimal import Decimal
from pathlib import Path
import sys

sys.path.insert(0,str(Path(__file__).resolve().parent))
from check_engine_scopes import statements, named
from prepare_dpe46 import need
from prepare_reserve166 import COLONY_ROW


def check(mod):
    common = mod/'common'
    rules = {k:v for k,v,_ in statements(common/'scripted_triggers','sihai_settlement.txt')}
    factors = {k:v for k,v,_ in statements(common/'scripted_variables','stellarai_vars_*.txt')
               if k.startswith('@stellarai_') and 'colony' in k}
    entry, = [v for k,v,_ in statements(common/'ai_budget','01_alloys_budget.txt') if k==COLONY_ROW]
    weight = named(entry,'weight')
    world = dict(is_in_sensor_range_of_country='root',is_surveyed='yes',has_owner='no',
                 is_under_colonization='no',can_colonize='yes')
    system = dict(is_in_sensor_range_of_country='root',is_surveyed='yes',is_owned_by='root',
                  is_within_borders_of='root',has_access_fleet='root',hostile_military_power=0,
                  any_system_planet=[world])
    ship = dict(has_ship_flag={'sh_settle_post@root'},is_owned_by='root',is_disabled='no',is_in_combat='no')
    post = dict(exists={'ship','fleet','solar_system'},ship=ship,is_controlled_by='root',has_starbase_size='starbase_outpost',
                has_starbase_module='none',fleet=dict(is_upgrading='no'),solar_system=system)
    yard = dict(exists={'fleet'},is_controlled_by='root',has_starbase_module='shipyard',
                fleet=dict(is_disabled='no',is_in_combat='no'))
    flags = {'sh_settle_check_posts','sh_stellar79'}
    facts = dict(is_ai='yes',is_at_war='no',is_nomadic='no',country_uses_bio_ships='no',is_same_value='root',
                 has_global_flag={'sh_runtime40_ready'},has_country_flag=flags,sh_028_active='yes',
                 stellarai_opening_colonization_push='yes',stellarai_colonization_push='yes',
                 stellarai_managed_empire='yes',stellarai_energy_critical='no',stellarai_economic_crisis='no',
                 stellarai_war_fleet_push='no',ai_colonize_plans=1,is_difficulty=5,sh_route50_pause='no',
                 sh_orbit_room='yes',sh_mode30_build='yes',sh_risk46=False,sh_bid33_sh_settle_colony_alloys='no',
                 is_lithoid_empire='no',is_robot_empire='no',is_infernal_empire='no',is_gestalt='no',is_hive_empire='no',
                 is_guided_sapience_empire='no',is_wilderness_empire='no',has_technology='tech_colonization_1',
                 has_origin='other',sh_settle39_margin='yes',has_resource=dict(food=550,consumer_goods=450,alloys=120),
                 income=dict(food=4,consumer_goods=1,energy=8,alloys=5),any_owned_fleet=[],any_owned_starbase=[yard,post])

    def holds(rows,state):
        def test(row):
            k,v,loc = row
            if k=='factor':
                return True
            if k=='OR' and v and v[0][0]=='log':
                # Only the observer's no-op wrapper is admissible here.
                # statements() masks all quoted log messages as Q.
                need(len(v)==2 and v[0][1]=='Q' and v[1][0:2]==('always','yes')
                    and all(t.operator=='=' for t in v), str(loc))
                return True
            if k in ('OR','AND','NOT','NOR'):
                if k=='NOT':
                    need(len(v)==1,str(loc))
                return all(map(test,v)) if k=='AND' else any(map(test,v))==(k=='OR')
            if k in ('sh262_colony_follow','sh239_post','sh239_world','sh239_funded','sh239_colony_ready',
                     'sh_settle_colony_cost','sh_settle_post_world','sh_col47_machine'):
                return holds(rules[k],state)==(v=='yes')
            if k=='sh_risk46':
                need(named(v,'MONTHS')=='12',str(loc))
                return state[k]
            if k.startswith('any_'):
                return any(holds(v,x) for x in state[k])
            if k in ('resource_income_compare','has_monthly_income','has_resource'):
                key,amount = v
                need(amount.operator=='>',str(loc))
                return state['has_resource' if k=='has_resource' else 'income'][key[1]]>int(amount[1])
            if k in ('is_surveyed','can_colonize'):
                need(named(v,'who')=='root',str(loc))
                return state[k]==named(v,'status')
            if k=='hostile_military_power':
                need(named(v,'who')=='root' and named(v,'safety_buffer')=='yes' and v[-1].operator=='>',str(loc))
                return state[k]>int(named(v,'value'))
            if k=='has_starbase_size':
                need(row.operator=='>=' and v=='starbase_outpost',str(loc))
                return state[k]=='starbase_outpost'
            if row.operator=='>':
                return state[k]>int(v)
            need(row.operator=='=',str(loc))
            if isinstance(v,list):
                return holds(v,state[k])
            return v in state[k] if isinstance(state[k],set) else state[k]==v
        return all(map(test,rows))

    checks = 0
    def case(expected,**kw):
        nonlocal checks
        state = dict(facts,**kw)
        value = Decimal(0)
        if holds(named(entry,'potential'),state):
            value = Decimal(named(weight,'weight'))
            for k,v,_ in weight:
                if k=='modifier' and holds(v,state):
                    factor = named(v,'factor')
                    value *= Decimal(factors.get(factor,factor))
        need(value==Decimal(expected),f'Expected {expected}, got {value} for {kw}')
        checks += 1

    case('0.9625')
    case('0.825',stellarai_opening_colonization_push='no')
    case('0.9625',any_owned_starbase=[yard,post,post])
    case('0',ai_colonize_plans=0)
    case('0.875',any_owned_fleet=[dict(is_ship_class='shipclass_colonizer')])
    case('0.875',any_owned_starbase=[post])
    case('0.875',any_owned_starbase=[dict(yard,fleet=dict(is_disabled='no',is_in_combat='yes')),post])
    case('0.875',sh_risk46=True)
    case('0.875',income=dict(facts['income'],alloys=0))
    case('0.875',has_resource=dict(facts['has_resource'],consumer_goods=400))
    case('0.875',has_country_flag=flags-{'sh_settle_check_posts'})
    for flag in ('sh_settle_funding','sh_settle_consolidate','sh_site63_served','sh_settle_lock',
                 'sh166_save','sh166_push','sh_defend','sh230_advance','sh_military_call','sh_settle_colony'):
        case('0.875',has_country_flag=flags|{flag})
    def at(**changes):
        return dict(post,solar_system=dict(system,any_system_planet=[dict(world,**changes)]))
    old = dict(post,ship=dict(ship,has_ship_flag=set()))
    for invalid in (old,dict(post,is_controlled_by='other'),dict(post,ship=dict(ship,is_owned_by='other')),
                    dict(post,solar_system=dict(system,hostile_military_power=1)),
                    at(is_surveyed='no'),at(has_owner='yes'),at(is_in_sensor_range_of_country='none'),
                    at(is_under_colonization='yes'),at(can_colonize='no')):
        case('0.875',any_owned_starbase=[yard,invalid])
    # A legal world on another station cannot complete this new station's proof.
    case('0.875',any_owned_starbase=[yard,old,at(can_colonize='no')])
    voted = dict(post,ship=dict(ship,has_ship_flag=ship['has_ship_flag']|{'sh239_backed@root'}),
                 solar_system=dict(system,any_system_planet=[dict(world,has_planet_flag={'sh239_bid@root'})]))
    case('1.05',has_country_flag=flags|{'sh_settle_funding','sh_settle_colony'},
         sh_bid33_sh_settle_colony_alloys='yes',any_owned_starbase=[yard,voted])
    print(checks,'ordinary colony budget checks passed. No usable post 0.875, native plan + eligible post '
          '0.9625, voted project 1.05. No destination, order or payment inferred.')


if __name__=='__main__':
    check(Path(sys.argv[1]))
