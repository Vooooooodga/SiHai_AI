"""Exercise local feedback through the shipped ranking, project ballot and optional Stellar budget.

python3 -IB tools/check_learning265.py [MOD [PRIOR_MOD]]
Eligible surveyed candidates and their local facts are fixtures. No engine orders are simulated.
"""
from decimal import Decimal
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
from check_colony_weight import holds
from check_engine_scopes import DEFAULT, named, statements
from check_frontier_action249 import weight_fn
from check_horizon248 import ballot, load, site as opening
from prepare_dpe46 import need


class LocalObject(dict):
    # The ballot interpreter compares a supplied fact with its original
    # expression. For nested station/ship blocks evaluate that expression.
    def __eq__(self, expression):
        need(isinstance(expression,list),'Expected a scoped station test')
        return holds(expression,self)


def check(mod, prior=None):
    rules = load(mod)
    before = load(prior) if prior else None
    budget = weight_fn(mod) if (mod/'common/ai_budget/01_alloys_budget.txt').exists() else None
    events = {named(v,'id'):named(v,'immediate')
              for k,v,_ in statements(mod/'events','sihai_settlement.txt') if k.endswith('_event')}
    post = named(named(named(events['sihaiwater.244'],'else'),'from'),'starbase')
    station = named(named(post,'ship'),'set_timed_ship_flag')
    colony = named(events['sihaiwater.351'],'set_timed_planet_flag')
    need((named(station,'flag'),named(colony,'flag'))==
         ('sh_settle_post@root','sh_settle_established@owner'),'Check receipt identity')
    def receipt(definition,age,owner='root'):
        need(named(definition,'days')=='1080','Review local evidence horizon')
        return {named(definition,'flag').split('@')[0]+'@'+owner} if age<1080 else set()

    triggers = {k:v for file in ('sihai_settlement.txt','sihai_development.txt')
                for k,v,_ in statements(mod/'common/scripted_triggers',file)}
    flags = {'sh_settle_check_colonies','sh_settle_check_posts','sh_temper31_enterprising'}

    def site(*args,**kwargs):
        target=opening(*args,**kwargs)
        for system in target['neighbours']:
            if system['is_owned_by']=='root':
                system['has_hyperlane_to']='prev'
        return target

    def source(target,slot=0,*,age=0,mine=False,owner='root',change=None,**changes):
        system = target['neighbours'][slot]
        ship = LocalObject(is_owned_by='root',is_disabled='no',is_in_combat='no',
                    has_ship_flag=receipt(station,age,owner) if mine else set())
        system.update(starbase=dict(is_controlled_by='root',port=True,exists={'ship'},ship=ship),
                      has_hyperlane_to='prev')
        orbit = LocalObject(is_owned_by='root',is_controlled_by='root')
        world = dict(has_planet_flag=set() if mine else receipt(colony,age,owner),
                     is_owned_by='root',is_controlled_by='root',is_colony='no' if mine else 'yes',
                     is_under_colonization='no',is_occupied_flag='no',is_special_colony_type='no',
                     has_orbital_bombardment='no',has_building_construction='no',has_carrier_flag=set(),
                     planet_stability=65,free_housing=2,num_unemployed=0,free_jobs=4,
                     is_surveyed='yes',is_in_sensor_range_of_country='root',has_owner='no' if mine else 'yes',
                     num_minerals=int(mine),has_mining_station='yes' if mine else 'no',orbital_station=orbit)
        world.update(changes)
        world['sh_open_site']='yes' if holds(triggers['sh_open_site'],world) else 'no'
        world['sh_settle_recent_world']='yes' if holds(triggers['sh_settle_recent_world'],world) else 'no'
        system['planets']=[world]
        if change:
            change(system,ship,orbit)
        return target

    # Hold both candidate geographies and all current outcomes fixed.
    # Only change which neighbourhood has our own unexpired settlement history.
    def settled(name,age=0,**kw):
        return source(site(name,2,2,retired=1,habitat=True),age=age,**kw)
    def win(first,second,expected,r=rules):
        for order in ([first,second],[second,first],[second,second,first]):
            actual=ballot(r,order,flags=flags)
            need(actual==(expected[0],expected[1],expected[1],2),f'{actual} vs {expected}')
    for fresh,old in [('east','west'),('west','east')]:
        win(settled(fresh,1079),settled(old,1080),(fresh,500))
    # One valid mineral project and one compact, empty gap. A housing
    # problem on a second approach does not negate a mining success.
    mine=source(site('mine',2,2,retired=1,minerals=True),mine=True)
    source(mine,1,free_housing=-1)
    gap=site('gap',2,1,retired=1)
    if before:
        win(mine,gap,('gap',250),before)
    win(mine,gap,('mine',500))
    mine['neighbours'].reverse()
    win(mine,gap,('mine',500))
    # A real setback still wins on a prospective settlement, even with a
    # thriving second colony. Neither outcome belongs to a bare gap.
    mixed=source(settled('mixed'),1,free_housing=-1)
    win(mixed,gap,('gap',250))
    mixed['neighbours'].reverse()
    win(mixed,gap,('gap',250))
    for housing in (-1,1):
        source(gap,free_housing=housing)
        need(ballot(rules,[gap],flags)==('gap',250,250,2),'Lesson leaked to a bare gap')

    # A marginal legal mining site versus another approved type of project.
    def mining(**kw):
        target=site('ore',1,1,retired=1,minerals=True)
        target['planets'][0]['num_minerals']=1
        return source(target,mine=True,**kw)
    def vote(target,r=rules,active=flags):
        return ballot(r,[target],flags=active,other_score=100700)
    approved,declined=('ore',250,250,2),('ore',0,0,1)
    if before:
        need(vote(mining(num_minerals=0),before)==approved,'Check the non-mineral control')
    need(vote(mining(age=1079))==approved,'Verified mining precedent ignored')
    controls=[dict(age=1080),dict(owner='another'),dict(num_minerals=0),dict(has_mining_station='no'),
              dict(is_in_sensor_range_of_country='unknown'),dict(is_surveyed='no'),dict(has_owner='yes'),
              dict(change=lambda s,h,o: o.update(is_controlled_by='other')),
              dict(change=lambda s,h,o: o.update(is_owned_by='other')),
              dict(change=lambda s,h,o: s.update(has_hyperlane_to='none')),
              dict(change=lambda s,h,o: h.update(is_owned_by='other')),
              dict(change=lambda s,h,o: h.update(is_in_combat='yes'))]
    for control in controls:
        need(vote(mining(**control))==declined,f'False mineral precedent {control}')
    # An unavailable station leaves a second external approach. One
    # other controlled approach keeps the candidate legal as a mine.
    lost=mining(change=lambda s,h,o: s['starbase'].update(is_controlled_by='other'))
    lost['neighbours'].append(site('other',1,0)['neighbours'][0])
    need(vote(lost)==('ore',-500,-500,1),'Occupied approach still discounted exposure')
    for active in (flags-{'sh_settle_check_posts'},flags|{'sh_recent_defeat'}):
        need(vote(mining(),active=active)==declined,'Inactive or defeated')
    risk=mining()
    risk['sh229_risk_post']='yes'
    need(vote(risk)==declined,'Nearby proven risk should block optimistic learning')
    for control in (dict(age=1080),dict(owner='other'),dict(is_owned_by='other'),
                    dict(is_controlled_by='other'),dict(has_building_construction='yes')):
        need(ballot(rules,[settled('cold',**control)],flags)==('cold',250,250,2),
             f'False settlement precedent {control}')
    for target in (site('unknown',2,2,retired=1,hidden=1,minerals=True),
                   site('exposed',1,2,retired=1,minerals=True)):
        current=ballot(rules,[source(target,mine=True)],flags)
        need(current==ballot(rules,[source(target,mine=True,age=1080)],flags),
             'Past success overcame uncertainty or exposure')
    print('Same sites, opposite local histories select east or west. '
          'Mineral-only project ignores settlement pressure. Energy-only precedent rejected.')
    if budget:
        # Lower the competing project's score so either version of the
        # same mine still wins. The lost approach reverses the preference.
        def weight(controller):
            lost['neighbours'][0]['starbase']['is_controlled_by']=controller
            _,_,score,winner=ballot(rules,[lost],other_score=100000)
            need(winner==2,'A different project won the approval')
            return budget(score)
        need((weight('root'),weight('other'),weight('root'))==
             tuple(map(Decimal,('0.25','0.16','0.25'))),'Uncontrolled station improved expansion budget')
        # Here the other project is weaker. Both proposals still win and
        # the accepted site, not the competing project, enters the budget.
        def funded(age,when=1):
            decision=ballot(rules,[mining(age=age)],flags)
            need(decision[3]==2,'No funded outpost project')
            return budget(decision[2],age=when)
        need((funded(1079),funded(1080),funded(0,90))==tuple(map(Decimal,('0.25','0.20','0.20'))),
             'Check generated expansion weights')
        print('Approved budget comparison 0.25 vs 0.20. No ship, payment or construction inferred.')


if __name__=='__main__':
    check(Path(sys.argv[1]) if len(sys.argv)>1 else DEFAULT, Path(sys.argv[2]) if len(sys.argv)>2 else None)
