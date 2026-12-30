"""A confirmed new post can make an old survey a genuine two-sided gap.

python3 -IB tools/check_frontier270.py [MOD [PRIOR_MOD]]
Replay the survey, next-day border handoff and a supplied approved ticket
for the next site. No engine orders, spending or build timing are inferred.
"""
from decimal import Decimal
from pathlib import Path
import sys

sys.path.insert(0,str(Path(__file__).resolve().parent))
from check_engine_scopes import DEFAULT
from check_frontier_action249 import weight_fn
from check_horizon248 import ballot, load, site
from check_passage249 import MARK, setup
from prepare_dpe46 import need


def check(mod,prior=None):
    def triangle(factory,*,controlled=True,surveyed=True,linked=True,mine=False,world=False):
        # H is ours. B, next to H, has no independent use in the base case.
        # Completing A creates its second approach without a new survey.
        f=factory()
        f.graph['H'].append('B')
        f.graph['B'].append('H')
        if linked:
            f.lanes.add(frozenset(('H','B')))
        if not controlled:
            f.data['station']['is_controlled_by']='other'
        if not world:
            f.data['world']['is_colonizable']='no'
        if mine:
            f.data['world'].update(has_deposit_for='shipclass_mining_station',num_minerals=1)
        f.observe('B',1,complete=surveyed)
        if not (world or mine):
            need(('B',MARK) not in f.ends,'Single empty approach earned a chart')
        f.built(15)
        return f

    rules=load(mod)
    # Both owned stations have one remaining outward lane, to B.
    target,_,score,project=ballot(rules,[site('B',2,0,retired=2)])
    need((target,score,project)==('B',1000,2),'Review compact gap score')
    def draw(f):
        return f.eligible('B'),f.witness(),f.evaluate()[1]
    valid,invalid=(True,True,True),(False,False,False)
    if prior:
        old=triangle(setup(prior))
        old.fund(score,target='B')
        old.data['station_A']['is_controlled_by']='other'
        need(draw(old)==valid,'Review former gap behaviour')

    factory=setup(mod)
    f=triangle(factory)
    need(f.ends['B',MARK]==615 and f.eligible('B'),'Confirmed A did not expose the gap')
    f.fund(score,target='B')
    deadlines=f.ends.copy()
    need(draw(f)==valid,'No two-sided gap')
    f.data['station_A']['is_controlled_by']='other'
    need(draw(f)==invalid,'Losing control of the new approach left its bonus active')
    f.data['station_A']['is_controlled_by']='root'
    need(draw(f)==valid and deadlines==f.ends,'Recovery altered an existing deadline')
    if (mod/'common/ai_budget/01_alloys_budget.txt').exists():
        budget=weight_fn(mod)
        def weight(owner,age=20):
            f.data['station_A']['is_controlled_by']=owner
            return budget(score,draw(f)[2],age=age)
        need((weight('root'),weight('other'),weight('root'),weight('root',90))
             ==tuple(map(Decimal,('0.25','0.20','0.25','0.20'))),'Stellar budget did not withdraw')
        print('Approved expansion weight 0.25 -> 0.20 -> 0.25, then 0.20 at the original expiry.')
    del f.data['H']['starbase']
    need(draw(f)==invalid,'Missing original station counted')
    for case in (dict(controlled=False),dict(linked=False),dict(surveyed=False)):
        blocked=triangle(factory,**case)
        need(('B',MARK) not in blocked.ends and not blocked.eligible('B'),str(case))
    for case in (dict(mine=True),dict(world=True)):
        independent=triangle(factory,**case)
        independent.fund(250,target='B')
        independent.data['station_A']['is_controlled_by']='other'
        need(draw(independent)==valid,'Lost an independent reason '+str(case))
        independent.data['B']['is_in_sensor_range_of_country']='none'
        need(draw(independent)==invalid,'Invisible survey funded')
    print('Two controlled approaches required only for the empty gap. Separate mine/world reasons retained.')


if __name__=='__main__':
    check(Path(sys.argv[1]) if len(sys.argv)>1 else DEFAULT,Path(sys.argv[2]) if len(sys.argv)>2 else None)
