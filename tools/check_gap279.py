"""Day-1 survey to day-400 station and the next hearing, using the player rules.
python3 -IB tools/check_gap279.py [MOD [PRIOR_MOD]]

The new station, an immediate hearing, other funding gates and local map are
fixtures. No actual approval, expenditure or construction order is inferred.
"""
from decimal import Decimal
from pathlib import Path
import sys

sys.path.insert(0,str(Path(__file__).resolve().parent))
from check_engine_scopes import DEFAULT
from check_frontier_action249 import weight_fn
from check_horizon248 import ballot, load, site
from check_passage249 import LEAD, MARK, setup
from prepare_dpe46 import need


def check(mod,prior=None):
    def region(factory,kind,day=400,*,occupied=False,third=False,selected=False,blind=False):
        # H and B are adjacent. Construction in A closes H-A-B into a
        # triangle. The classification of B on day 1 is the only variable.
        f=factory()
        f.graph['H'].append('B')
        f.graph['B'].append('H')
        f.lanes.add(frozenset('HB'))
        if kind!='world':
            f.data['world']['is_colonizable']='no'
        if kind=='mine':
            f.data['world'].update(has_deposit_for='shipclass_mining_station',num_minerals=3)
        if third:
            f.graph['B'].append('C')
            f.graph['C']=['B']
            f.lanes.add(frozenset('BC'))
            f.data['C'].update(has_owner='yes',owner='root',is_owned_by='root',starbase='station_C')
            f.data['station_C']=dict(is_controlled_by='root',solar_system='C')
        f.observe('B',1)
        need(f.eligible('B')==(kind!='empty' or third),'Initial B classification')
        if selected:
            f.observe('B',355)
            f.fund(1000,target='B')
        if occupied:
            f.data['station']['is_controlled_by']='other'
        if blind:
            f.data['B']['is_in_sensor_range_of_country']='none'
        f.built(day)
        return f

    def recheck(directory,old):
        factory=setup(directory)
        rules=load(directory)
        budget=(weight_fn(directory)
                if (directory/'common/ai_budget/01_alloys_budget.txt').exists() else None)
        scores=[]
        for kind in ('empty','mine','world'):
            f=region(factory,kind)
            admitted=f.eligible('B')
            need(admitted==(not old or kind=='empty'),'Unexpected admission '+kind)
            need(f.ends['B',MARK]==f.ends['root',LEAD]==(1000 if admitted else 601),
                 'Hearing did not use the new border date '+kind)
            if admitted:
                target,_,score,project=ballot(rules,[site('B',2,0,retired=2,
                    minerals=kind=='mine',habitat=kind=='world')],militarist=True,seeking=True)
                need((target,score,project)==('B',1000,2),'Gap did not win a supplied hearing')
                f.fund(score,target='B')
                need(f.witness() and f.evaluate()[1],'Bound proposal not recognized')
            else:
                score=0
            if budget:
                weight=budget(score,admitted)
                need(weight==Decimal('0.25' if admitted else '0.20') and
                     budget(score,admitted,age=90)==Decimal('0.20'),'Budget or expiry changed')
                scores.append(str(weight))
        print('Prior' if old else 'Current','empty / mine / world.',
              'Eligible: yes / no / no.' if old else 'All eligible.', 'Conditional weights:',scores)
        return factory

    if prior:
        recheck(prior,True)
    factory=recheck(mod,False)
    for kind in ('mine','world'):
        for day,deadline in ((370,601),(371,971),(600,1200),(601,1201)):
            f=region(factory,kind,day)
            need(f.eligible('B') and f.ends['B',MARK]==deadline,
                 'Unexpected renewal at '+str((kind,day)))
        for case in (dict(occupied=True),dict(third=True),dict(selected=True),dict(blind=True)):
            f=region(factory,kind,**case)
            need(not f.eligible('B') and f.ends['B',MARK]==601 and f.ends['root',LEAD]==601,
                 'Ineligible renewal '+str((kind,case)))
            if case.get('selected'):
                need(f.ends['B','sh232_target@root']==445,'Selection lease changed')
    print('Both prior uses: 8 deadline cases and 8 veto cases passed.')


if __name__=='__main__':
    check(Path(sys.argv[1]) if len(sys.argv)>1 else DEFAULT,Path(sys.argv[2]) if len(sys.argv)>2 else None)
