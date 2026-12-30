"""Replay the limited fleet observation against the generated budget terms.

python3 -IB tools/check_deployment289.py PLAYER OBSERVER --before PREVIOUS
Only information multipliers are measured. No inferred game orders or spending.
"""
from argparse import ArgumentParser
from decimal import Decimal
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
from check_collection_log79 import EFFECT
from check_engine_scopes import named, statements, subst
from check_local_threat287 import Route, COMPARE
from prepare_dpe46 import need

# Only a visible formation, not its owner's total power. Distance is in
# ordinary jumps to the observer's borders. 2 covers everything farther out.
AWAY = dict(is_in_sensor_range_of_country='root', is_cloaked='no', is_owned_by='prev',
            is_leased='no', is_alliance_fleet='no', has_ship_owner_type='country',
            is_ship_class='shipclass_military', is_disabled='no', is_in_combat='yes',
            exists='solar_system', distance=2, power=100)


class Deployment(Route):
    def __init__(self, mod):
        super().__init__(mod)
        self.local = named(statements(mod/'common/scripted_triggers','sihai_local.txt'),'sh_local_contact')
        need(self.local,'No border contact test')

    def track(self, term, ship, anchor=None):
        k,v,where = term
        if k in ('AND','OR','NOT','NOR','solar_system'):
            checks = (self.track(x,ship,anchor) for x in v)
            return all(checks) if k in ('AND','solar_system') else any(checks)==(k=='OR')
        if k=='sh_local_contact':
            return all(self.track(x,ship) for x in self.local)==(v=='yes')
        if k=='is_within_borders_of':
            need(v=='root', str(where))
            return ship['distance']==0
        if k=='any_neighbor_system':
            need(len(v)==1 and v[0][0]=='is_within_borders_of' and v[0][1]=='root',str(where))
            return ship['distance']==1
        if k=='any_fleet_in_system':
            # Without a confirmed shared system the second force cannot
            # be added. Do not infer a common system from equal distances.
            return any(all(self.track(row,other,ship) for row in v) for other in self.fleets
                       if ship.get('system') and other.get('system')==ship['system'])
        if k=='is_same_value':
            need(v=='prevprev' and anchor is not None,'Expected the first formation')
            return ship is anchor
        if k in ('is_controlled_by','is_owned_by') and anchor is not None:
            need(v=='prevprevprev','Expected the same assessed neighbour')
            return ship.get(k,'prev')=='prev'
        if k=='check_variable_arithmetic':
            source,term2,goal=v
            need(source[:2]==('which','trigger:fleet_power') and goal[:2]==('value','root.trigger:fleet_power')
                 and self.details=='live' and ship.get('is_in_sensor_range_of_country')=='root'
                 and ship.get('is_cloaked')=='no', 'Unverified formation strength')
            if anchor is None:
                need(term2[:2]==('multiply','2'), 'Expected half-power test')
                amount=ship['power']*2
            else:
                need(term2[:2]==('add','prevprev.trigger:fleet_power') and ship is not anchor
                     and anchor.get('is_in_sensor_range_of_country')=='root' and anchor.get('is_cloaked')=='no',
                     'Invalid second fleet or duplicated strength')
                amount=ship['power']+anchor['power']
            self.measured += 1
            return COMPARE[goal.operator](amount,self.own)
        if k=='fleet_power':
            need(v=='root.trigger:fleet_power' and self.details=='live'
                 and ship.get('is_in_sensor_range_of_country')=='root' and ship.get('is_cloaked')=='no',
                 'Forbidden strength input')
            self.measured += 1
            return COMPARE[term.operator](ship['power'],self.own)
        need(k in ship, 'Unavailable fleet detail '+k+' at '+str(where))
        return ship[k]==v

    def test(self, row, args):
        k,v,where = row
        if k in ('has_intel','has_stale_intel') and subst(named(v,'intel'),args)=='intel_military_fleet_details':
            need(not self.peer and subst(named(v,'who'),args)=='prev',str(where))
            return self.details=='stale' if k=='has_stale_intel' else self.details!='missing'
        if k=='any_controlled_fleet':
            need(self.peer and self.details=='live', 'Scanned fleets without current detailed intelligence')
            return any(all(self.track(x,ship) for x in v) for ship in self.fleets
                       if ship.get('is_controlled_by','prev')=='prev')
        if k=='any_neighbor_country' and self.second:
            # A second equally strong and independently assessed neighbour,
            # with no observed commitment. Do not share the first one's ships.
            shots = self.fleets
            try:
                for self.fleets in (shots, ()):
                    if super().test(row,args):
                        return True
                return False
            finally:
                self.fleets = shots
        if k=='has_resource':
            need(named(v,'type') in ('food','minerals'), str(where))
            op = v[-1]
            return COMPARE[op.operator](self.stock,int(op[1]))
        if k in ('stellarai_alloy_navy','stellarai_mineral_navy','stellarai_food_navy'):
            return (k=='stellarai_'+self.currency+'_navy')==(v=='yes')
        if k in ('sh166_mineral_push','sh166_food_push'):
            return v=='no'
        if k=='stellarai_should_rebuild_fleet':
            return self.rebuild==(v=='yes')
        return super().test(row,args)

    def reset(self):
        super().reset(level=self.difficulty)
        self.own = self.power
        self.measured = self.deployment_reads = 0

    def score(self, *fleets, details='live', tier=-1, prior=None, notice=False,
              pressure='none', quality='fresh', difficulty=5, power=100, second=False, stock=800):
        self.fleets,self.details,self.difficulty,self.power = fleets,details,difficulty,power
        self.second,self.stock = second,stock
        return self.run_case(tier,pressure,quality,notice,False,prior=prior)[-1]


def check_witness(mod, route, filename, label, watching):
    text=(mod/'common/ai_budget'/filename).read_text(encoding='utf-8-sig')
    tag='SIHAI289 READ '+label+' country='
    need(text.count('SIHAI289 ')==text.count(tag)==int(watching),'Unexpected diagnostic '+label)
    line='[2205.02.01] Log trigger, file: common/ai_budget/'+filename+' line: 3. '+tag+'A'
    need(EFFECT.search(line) and not EFFECT.search(line.replace('trigger,','effect,'))
         and not EFFECT.search(line.replace(filename,'other.txt')), 'False budget attribution')
    for route.log_result in (True,False):
        for fleets,second,qty,score in [((AWAY,),False,1,'1.10'),((),False,0,'1.21'),
                                       ((AWAY,),True,0,'1.21')]:
            need(route.score(*fleets,second=second)==Decimal(score)
                 and route.deployment_reads==qty*watching, 'Read and weight disagree in '+filename)


def check(mod, before=False):
    r = Deployment(mod)
    r.currency,r.rebuild = 'alloy',False
    full,eased = Decimal('1.21'),Decimal('1.10')
    need(r.score()==full and r.score(AWAY)==(full if before else eased),str(mod))
    if before:
        print('Before: visible engagement and no observation both give',full)
        return
    need('sh289_tied' in r.triggers and r.measured>0, 'New comparison not reached')
    for change in (dict(power=99),dict(distance=0),dict(distance=1),dict(exists='none'),
                   dict(is_disabled='yes'),dict(is_in_combat='no'),dict(is_owned_by='other'),
                   dict(is_leased='yes'),dict(is_alliance_fleet='yes'),
                   dict(has_ship_owner_type='federation'),dict(is_ship_class='shipclass_science_ship')):
        need(r.score(AWAY|change)==full,str(change))
    for blind in (dict(is_in_sensor_range_of_country='none'),
                  dict(is_in_sensor_range_of_country='root',is_cloaked='yes')):
        need(r.score(blind)==full and not r.measured,'Hidden fleet changed a bid')
        need(r.score(AWAY,blind)==eased,'Invisible second fleet changed a bid')
    for case in (dict(details='missing'),dict(details='stale'),dict(power=0),dict(difficulty=3)):
        need(r.score(AWAY,**case)==full and not r.measured,str(case))
    need(r.score(AWAY,difficulty=4)==eased and r.score(AWAY,power=101)==full,'Own fleet threshold')
    need(r.score(AWAY,second=True)==full,'Another strong neighbour was forgotten')
    for pressure in ('claim','invasion'):
        need(r.score(AWAY,pressure=pressure)==r.factor,'Concrete alarm diluted')
        need(r.score(AWAY,prior=0,pressure=pressure)==full,'New threat after parity')
    for quality in ('expired','stale','truce'):
        need(r.score(AWAY,quality=quality)==1 and not r.measured,quality)
    need(r.score(AWAY,tier=0)==eased and not r.measured,'Parity')
    need(r.score(AWAY,tier=1)==1,'Already stronger')
    for concurrent, expected in ((dict(distance=0),full),
                                 (dict(distance=1,is_in_combat='no'),full),
                                 (dict(distance=1),eased),
                                 (dict(distance=1,is_disabled='yes',is_in_combat='no'),eased)):
        need(r.score(AWAY,AWAY|concurrent)==expected,str(concurrent))
    need(r.score(notice=True)==full and r.score(AWAY,notice=True)==eased,'War notice')
    print('Alloy: unknown / visible clash away / second strong neighbour / claim:',
          r.score(),r.score(AWAY),r.score(AWAY,second=True),r.score(AWAY,pressure='claim'))
    watching='SIHAI155 READ ' in (mod/'common/ai_budget/01_alloys_budget.txt').read_text(encoding='utf-8-sig')
    check_witness(mod,r,'01_alloys_budget.txt','alloys',watching)
    for currency,filename,key,rebuild in (
        ('mineral','00_minerals_budget.txt','minerals_expenditure_ships',False),
        ('food','00_food_budget.txt','food_expenditure_ships',False),
        ('food','stellarai_strategy_budgets.txt','stellarai_food_routine_ships',True)):
        terms = named(statements(mod/'common/ai_budget',filename),key)
        r.currency,r.rebuild = currency,rebuild
        r.mods = [v for k,v,_ in named(terms,'weight') if k=='modifier' and named(v,'sh128_ship_bias')=='yes']
        need(len(r.mods)==5 and r.score()==full and r.score(AWAY)==eased,key)
        label = 'minerals' if currency=='mineral' else 'food' if rebuild else 'food_base'
        check_witness(mod,r,filename,label,watching)
        need(r.score(AWAY,stock=650)==1 and r.score(AWAY,stock=651)==eased,key+' fiscal gate')
    print('Checked four sets of intelligence modifiers, including both food routes. No engine orders measured.')


if __name__=='__main__':
    p=ArgumentParser(description=__doc__)
    p.add_argument('mod',type=Path,nargs='+')
    p.add_argument('--before',type=Path)
    args=p.parse_args()
    if args.before:
        check(args.before,True)
    for path in args.mod:
        check(path)
