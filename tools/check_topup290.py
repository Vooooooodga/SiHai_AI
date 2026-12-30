"""Replay a real generated Stellar market worker with different visible deployments.

python3 -IB tools/check_topup290.py PLAYER [--before OLD_PLAYER]
Hold original eligibility and prices fixed. An accounting change in the replay
is not a live market receipt, a change in combat strength, or an engine order.
"""
from argparse import ArgumentParser
from decimal import Decimal as D
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
from check_deployment289 import AWAY, Deployment
from check_engine_scopes import named
from check_material287 import Market, load, COMPARE
from prepare_dpe46 import need


class Restock(Market):
    def __init__(self, player, local, stock=400, cap=100, trade=10000):
        self.local = local
        self.details,self.level,self.own = 'live',5,100
        self.fleets,self.extra,self.measured = (AWAY,),None,0
        super().__init__(player, stock, cap, trade)
        self.flags.pop('sh_parity@prev')
        self.flags['sh_defend@prev']=730

    track = Deployment.track

    def test(self,row,env):
        k,v,pos=row
        if k=='is_difficulty':
            return COMPARE[row.operator](self.level,int(v))
        if k=='fleet_power':
            return COMPARE[row.operator](self.own,int(v))
        if k=='sh_trend_fresh' and named(v,'INTEL')=='intel_military_fleet_details':
            need(named(v,'PEER')=='prev','Wrong fleet owner')
            return self.details=='live'
        if k=='any_controlled_fleet':
            need(self.details=='live','Missing detailed report')
            return any(all(self.track(r,ship) for r in v) for ship in self.fleets
                       if ship.get('is_controlled_by','prev')=='prev')
        if k=='any_neighbor_country' and self.extra is not None:
            # Both assessed en route. Only the first has a visible clash.
            if super().test(row,env):
                return True
            original = self.fleets,self.strength,self.flags
            self.fleets,self.strength = (),self.extra
            self.flags = dict(self.flags)
            if not self.strength:
                self.flags.pop('sh_defend@prev',None)
                self.flags['sh_parity@prev']=730
            try:
                return super().test(row,env)
            finally:
                self.fleets,self.strength,self.flags = original
        return super().test(row,env)

    def attempt(self,day=20,**kwargs):
        return self.slot(day,strength=kwargs.pop('strength',-1),**kwargs)


def cases(mod, old=False):
    player,local = load(mod),Deployment(mod).local
    need(('sh290_defer' in player[1])!=old,'Wrong arm for '+str(mod))
    def new(*a,**kw):
        return Restock(player,local,*a,**kw)
    first = new(300)
    need(first.attempt()==100 and first.bank['trade']==9480,'Skipped essential defence')
    need(not first.attempt(199),'Early purchase')
    need(first.attempt(200)==(100 if old else 0),'Last batch')
    print('Before' if old else 'Current', 'day 200 with visible engagement:', first.bank)
    if not old:
        need(first.flags['sh142_supply_rest']==200 and first.measured,'Unpaid cooldown or missed fleet')
        first.fleets=(AWAY|dict(is_in_combat='no'),)
        need(first.attempt(230)==100 and first.bank['trade']==8960,'Did not react to disengagement')
        print('Day 230 after disengagement:',first.bank)
    # Preserve the current Stellar lot cap, even across its two size changes.
    n=0
    for cap,target,batch in ((199,500,100),(200,1500,250),(799,1500,250),(800,3000,500)):
        for navy in ('alloy','food','mineral','hybrid','fauna'):
            amount = target*(1 if navy=='alloy' else 2)
            for gap in (batch+1,batch,25,0):
                stock=amount-gap
                s=new(stock,cap,50000)
                s.facts.update(uses_fauna_ship_sizes=navy=='fauna',
                               country_uses_bio_ships=navy in ('food','hybrid'))
                s.crisis=navy in ('hybrid','mineral')
                s.bank.update(food=stock,minerals=stock)
                expected=min(gap,batch) if old or gap>batch else 0
                need(s.attempt()==expected and ('sh142_supply_rest' in s.flags)==bool(expected),
                     str((cap,navy,gap,s.bank,expected)))
                n+=1
    for food,ore in ((1000,899),(899,1000),(1000,900),(900,1000)):
        s=new()
        s.facts['uses_fauna_ship_sizes']=True
        s.bank.update(food=food,minerals=ore)
        need(s.attempt()==(100 if old or min(food,ore)<900 else 0),'Uncovered second input')
    print(n,'scale and lot boundaries, both secondary shortages protected')
    if old:
        return
    for facts in (dict(fleets=()),dict(details='stale'),dict(details='missing'),dict(level=3),
                  dict(fleets=(AWAY|dict(distance=1),)),dict(fleets=(AWAY|dict(power=99),)),
                  dict(fleets=({'is_in_sensor_range_of_country':'none'},)),
                  dict(fleets=(AWAY,AWAY|dict(distance=1,is_in_combat='no'))),
                  dict(extra=-1),dict(extra=0)):
        s=new()
        vars(s).update(facts)
        need(s.attempt()==100,str(facts))
    need(new().attempt(strength=0)==100,'Parity displaced')
    need(new().attempt(upstream=True)==100,'Original Stellar priority displaced')
    for controls in (dict(closed=['alloys']),dict(price='10.41'),dict(already=3),dict(fresh=False)):
        s=new(300)
        need(s.attempt(**controls)==0 and s.bank['trade']==10000 and 'sh142_supply_rest' not in s.flags,
             'Bypassed a transaction condition')
    need(not new(300,trade=1519).attempt(),'Excessive cost')
    for status in ('has_truce', 'has_defensive_pact', 'has_non_aggression_pact'):
        s=new(300)
        s.facts[status]=True
        need(not s.attempt() and not s.measured, 'Non-hostile neighbour '+status)
    print('Tier, other peers, contact, visibility, treaties, cost and upstream guards checked.')


if __name__=='__main__':
    p=ArgumentParser(description=__doc__)
    p.add_argument('player',type=Path)
    p.add_argument('--before',type=Path)
    args=p.parse_args()
    if args.before:
        cases(args.before,True)
    cases(args.player)
