"""One local opportunity, real site ballot, budget switches and Stellar factors.

Run on a generated player mod directory. A valid annual hearing and approval
are supplied, as are the Stellar potential and all other empire conditions.
No queue, debit or order is simulated. The inactive arm withdraws survey B.
"""
from decimal import Decimal
from pathlib import Path
import operator
import sys

sys.path.insert(0,str(Path(__file__).resolve().parent))
from check_colony_weight import holds
from check_engine_scopes import named, statements
from check_horizon248 import ballot, load, site
from check_passage249 import compare, setup
from prepare_dpe46 import need


def descendants(rows):
    for k,v,_ in rows:
        if isinstance(v,list):
            yield k,v
            yield from descendants(v)


def weight_fn(mod):
    effects=mod/'common/scripted_effects'
    civil={k:v for k,v,_ in statements(effects,'sihai_civil71.txt')}
    reviewed,=[v for k,v,_ in civil['sh_c71_sites'] if k=='if'
               and named(named(v,'sh229_rank'),'KIND')=='post']
    # No flat mineral relief for a competing non-mining site.
    need(not any(k=='resource_income_compare' and named(v,'resource')=='minerals'
                 for k,v in descendants(reviewed)), 'Mineral shortage applied to all site bids')
    offer,=[v for k,v in descendants(reviewed) if k=='set_variable' and named(v,'which')=='sh230_post_score']
    need(named(offer,'value')=='sh229_self','Ballot selection not used for the authorization')
    bridge=list(statements(effects,'sihai_bridge.txt'))
    switches=[]
    for k,v in descendants(bridge):
        if k not in ('if','else_if'):
            continue
        gate=named(v,'limit')
        if not gate or len(gate)!=1 or gate[0][0]!='check_variable':
            continue
        test=gate[0][1]
        if named(test,'which')!='sh230_post_score':
            continue
        assign=named(v,'set_timed_country_flag')
        if named(assign,'flag')=='sh249_via':
            continue  # secondary qualification is executed by compare(mod)
        need(named(assign,'days')=='90' and len(test)==2,'Unexpected authorization')
        switches.append((test[1].operator,int(named(test,'value')),named(assign,'flag')))
    need(len(switches)==2,'Missing authorization directions')
    row,=[v for k,v,_ in statements(mod/'common/ai_budget','01_alloys_budget.txt')
          if k=='alloys_expenditure_starbases_expand']
    w=named(row,'weight')
    need(named(row,'resource')=='alloys' and named(row,'category')=='starbases'
         and named(row,'potential') and len(w)==4,'Reassess upstream budget')
    def evaluate(score, ready=True, age=20, danger=None, **overrides):
        flags={'sh_stellar79','sh_site63_guide_post','sh_aim31_edge','sh_chart28_lead',
               'sh_chart28_route','sh_mode30_valid'}
        if age<90:
            flags.update(key for op,x,key in switches if {'>':operator.gt,'<':operator.lt}[op](score,x))
        if danger:
            flags.add(danger)
        state=dict(has_country_flag=flags, has_global_flag={'sh_runtime40_ready'},
                   is_ai='yes', is_same_value='root', stellarai_managed_empire='yes',
                   is_at_war='no', country_uses_bio_ships='no',
                   check_variable=dict(which='sh_mode30',value='0'),
                   sh232_ready='yes' if ready else 'no', stellarai_energy_critical='no',
                   stellarai_economic_crisis='no')
        state.update(overrides)
        value=Decimal(named(w,'weight'))
        for k,v,_ in w:
            if k!='modifier':
                continue
            # In the observer a read marker has an unconditional true arm.
            # Ignore exactly these annotations, retaining all real guards.
            rules=[t for t in v if not (t[0]=='OR' and len(t[1])==2 and named(t[1],'log')
                                         and named(t[1],'always')=='yes')]
            if holds(rules,state):
                value*=Decimal(named(v,'factor'))
        return value
    return evaluate


def check(mod):
    rules=load(mod)
    budget=weight_fn(mod)
    check_frontage(rules,budget)
    (enabled, funded),(lost, withdrawn)=compare(mod)
    need((enabled,funded,lost,withdrawn)==(True,True,False,False),'Approach evidence')
    a=site('A',1,1,retired=1)
    a['sh249_passage']='yes' if enabled else 'no'
    choice=ballot(rules,[a],militarist=True,seeking=True)
    need(choice==('A',0,250,2),'A must get only one opportunity quarter '+str(choice))
    _,neutral,actual,_=choice
    ordinary=budget(neutral)
    promoted=budget(actual,funded)
    need((ordinary,promoted,budget(actual,withdrawn))==
         tuple(map(Decimal,('0.20','0.25','0.20'))),'Published expenditure factors not responding')
    for blocked in [dict(age=90),dict(is_ai='no'),dict(is_at_war='yes'),
                    dict(stellarai_energy_critical='yes'),dict(stellarai_economic_crisis='yes'),
                    *(dict(danger=x) for x in ('sh166_save','sh166_push','sh_military_call',
                                               'sh_stage48_recover','sh_defend'))]:
        need(budget(actual,**blocked)==ordinary,'Guard did not win '+str(blocked))
    need(budget(actual,age=89)==promoted and budget(-250)==Decimal('0.16'),'Duration or caution')
    # Eligible sites and identical draw. A confirmed immediate world is never
    # credited again for its onward route. Withdraw only the outlook.
    near=site('near',1,1,habitat=True)
    def settle(**inputs):
        return ballot(rules,[near],seeking=True,other_score=100700,**inputs)
    need(settle()==('near',0,0,1) and settle(militarist=True)==('near',0,250,2),
         'Role did not affect the choice between projects')
    need(settle(flags={'sh_temper31_outward'})==settle(tool=True)==settle(pacifist=True),
         'Safe settlement gateway')
    need(settle(tool=True)[-1]==2 and settle(militarist=True,flags={'sh_c71_fragile'})[-1]==1,
         'Fragility must not receive the expansion point')
    near['sh249_passage']='yes'
    need(settle(militarist=True)[2]==250,'Immediate and remote opportunities stacked')
    # One indirect scoring candidate and a directly habitable alternative.
    # A remains eligible on its own merits. It must get no route premium,
    # even if it is evaluated before the second candidate.
    for order in ([a,near],[near,a]):
        pick=ballot(rules,order,militarist=True,seeking=True)
        need(pick[0]=='near' and pick[2]==250,'A passage competed with immediate settlement')
        near['sh229_site_post']='no'
        need(ballot(rules,order,militarist=True,seeking=True)==choice,
             'An ineligible direct settlement blocked the approach')
        near['sh229_site_post']='yes'
    # Swap two strictly ordered legal sites by changing only the mineral outlook.
    mine=site('mine',1,1,minerals=True)
    mine['planets'][0]['num_minerals']=1
    gap=site('gap',2,2,retired=1)
    for order in ([gap,mine],[mine,gap]):
        need(ballot(rules,order,income=15)==('gap',0,0,2),'Normal yield')
        need(ballot(rules,order,income=14)==('mine',250,250,2),'Shortage did not change preference')
    # Keep the same ticket, improve domestic mineral income before spending.
    # A remains legal. Releasing the incentive must not cancel the project.
    fixture=setup(mod)
    for retired,deposit in ((0,1),(1,1),(1,3)):
        a=site('A',1,1,retired=retired,minerals=True)
        a['planets'][0]['num_minerals']=deposit
        score=ballot(rules,[a],income=14)[2]
        still_positive=ballot(rules,[a],income=15)[2]>0
        f=fixture()
        f.data['root']['mineral_flow']=14
        f.data['mine']=dict(a['planets'][0],surveyed=False,has_owner='no',is_colony='no',
                            is_under_colonization='no',is_terraforming='no',is_colonizable='no')
        f.planets['A'].append('mine')
        f.observe('A',1)
        f.fund(score)
        need(score>0 and budget(score,f.evaluate()[1])==promoted,'Missed legitimate mineral project')
        f.data['root']['mineral_flow']=15
        after=budget(score,f.evaluate()[1])
        need(f.witness() and after==(promoted if still_positive else ordinary),
             f'Recovered mineral income, A score {score}: weight {after}, independent={still_positive}')
        if not still_positive:
            need(f.ends['root','sh251_ore']==91,'Different deadline for the same site')
            f.data['root']['mineral_flow']=14
            f.observe('B',10)
            f.data['mine']['num_minerals']=0
            need(f.witness() and budget(score,f.evaluate()[1])==ordinary,
                 'A valid onward passage cannot stand in for lost minerals')
        else:
            need(('root','sh251_ore') not in f.ends,'Independent approval tied to mineral income')
    mine['sh_chart28_mine']='no'
    need(ballot(rules,[gap,mine],income=-5)==('gap',0,0,2),'No mineral, no mining premium')
    print('Offline: authorized A with surveyed B, base',ordinary,'->',promoted,'->',budget(actual,withdrawn),
          'after B lost. Same gate, 89/90 days and emergency guards checked.')
    print('Fixed competitors: outward settlement changes project. Income 15 -> 14 changes gap to mine.')
    print('No measured budget allocation, ship orders, expenditure or colony completion.')


def check_frontage(rules,budget):
    # Both sites have zero net border change. Holding all facts, ethics and
    # draw constant, add only Citizen Service. No dependence on tie order or
    # on encountering the same hub through a second owned neighbour.
    hub=site('hub',3,3,retired=1,minerals=True,habitat=True)
    gap=site('gap',2,2,retired=2)
    guard={'civic_citizen_service'}
    for order in ([hub,gap],[gap,hub],[hub,hub,gap]):
        regular=ballot(rules,order,militarist=True)
        defended=ballot(rules,order,militarist=True,civics=guard)
        need(regular==('hub',500,500,2) and defended==('gap',500,500,2),
             'Concentrated approaches must distinguish two otherwise equal border deltas')
    # At the project threshold, a cautious voter can instead keep the
    # already eligible competing project. With a weaker competitor the
    # same station still wins but receives the actual cautious budget.
    hub=site('hub',3,3,retired=1)
    base=ballot(rules,[hub])
    delayed=ballot(rules,[hub],xenophobe=True)
    planned=ballot(rules,[hub],xenophobe=True,other_score=100250)
    need(base==('hub',0,0,2) and delayed==('hub',0,-250,1)
         and planned==('hub',0,-250,2),'No change in competing project or outpost priority')
    need((budget(base[2]),budget(planned[2]),budget(planned[2],age=90))==
         tuple(map(Decimal,('0.20','0.16','0.20'))),'Stellar did not consume the limited preference')
    need(ballot(rules,[hub],militarist=True,civics=guard,xenophobe=True)==delayed,
         'The same exposed station paid twice')
    for exempt in (site('shrinking',4,3,retired=1),site('freed',3,3,retired=2),
                   site('rumour',2,2,hidden=1,retired=1),
                   site('corridor',1,1,retired=1),site('narrow',2,2,retired=1)):
        need(ballot(rules,[exempt])==ballot(rules,[exempt],xenophobe=True),
             'A narrow or consolidating outpost was penalized')
    hub['neighbours'][-1]['has_hyperlane_to']='none'
    need(ballot(rules,[hub],xenophobe=True)==base,'Non-lane counted as a third approach')
    print('Same border delta, Citizen Service switches hub to gap. Single-site vote 2 -> 1; '
          'if still selected, budget 0.20 -> 0.16 -> 0.20 at 90 days.')


if __name__=='__main__':
    check(Path(sys.argv[1]))
