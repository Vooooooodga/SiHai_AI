"""Replay incomplete and competing information about a stronger neighbour.

python3 -IB tools/check_capacity292.py PLAYER [--observer OBSERVER] [--before OLD_PLAYER] [--separate BEFORE_SPLIT]
Budget multipliers come from the installed scripts. Prices, knowledge and
visible ships are supplied inputs. Replay payments are not live game receipts.
"""
from argparse import ArgumentParser
from decimal import Decimal
from pathlib import Path
import sys

sys.path.insert(0,str(Path(__file__).resolve().parent))
from check_deployment289 import AWAY, Deployment
from check_material287 import load
from check_topup290 import Restock
from prepare_dpe46 import need

FREE = AWAY | dict(is_in_combat='no')
FULL, EASED = Decimal('1.21'), Decimal('1.10')
ROUTE = 'common/scripted_triggers/sihai_mask80_route.txt'


class TwoBorders(Restock):
    """Vary the observations and treaty independently on the second front."""
    def test(self,row,env):
        if row[0]!='any_neighbor_country':
            return super().test(row,env)
        saved=self.fleets,self.facts,self.fresh
        try:
            for ships,pact,fresh in self.fronts:
                self.fleets,self.facts,self.fresh=ships,saved[1]|dict(has_defensive_pact=pact),fresh
                if super().test(row,env):
                    return True
            return False
        finally:
            self.fleets,self.facts,self.fresh=saved


def check(mod, old=False, observer=None, *, separate=False):
    player=load(mod)
    budget=Deployment(mod)
    budgets=[budget]
    if observer:
        need((mod/ROUTE).read_bytes()==(observer/ROUTE).read_bytes(),'Observer changed eligibility')
        budgets.append(Deployment(observer))
    for route in budgets:
        route.currency,route.rebuild='alloy',False

    def attempt(*ships, keep, own=100, details='live', reads=None):
        for route in budgets:
            value=route.score(*ships,power=own,details=details)
            need(value==(FULL if keep else EASED),f'Unexpected budget {value}: {ships}')
            if reads is not None:
                need(route.measured==reads,'Unexpected strength read')
        worker=Restock(player,budget.local)
        worker.fleets,worker.own,worker.details=ships,own,details
        bought=worker.attempt()
        need(bought==(100 if keep else 0) and worker.bank['alloys']==400+bought
             and worker.bank['trade']==10000-Decimal('5.2')*bought
             and bool(worker.flags.get('sh142_supply_rest'))==keep,
             f'Wrong last-lot payment: {ships} {worker.bank}')
        if reads is not None:
            need(worker.measured==reads,'Unexpected market strength read')
        return value,bought,worker.bank['trade']

    alone=attempt(AWAY,keep=False)
    two=attempt(AWAY,FREE,keep=not old)
    need(attempt(FREE,AWAY,keep=not old)==two,'Fleet order changed the result')
    print('Prior' if old else 'Current','alloy weight, replay purchase, trade left:',
          'engaged only',alone,'also free',two)
    # Nearby available contact remains urgent regardless of its size or
    # origin. A second formation far away requires its own positive evidence.
    attempt(AWAY,FREE|dict(distance=1,power=1),keep=True)
    attempt(AWAY,AWAY|dict(distance=0,power=1),keep=True)
    attempt(AWAY,AWAY|dict(distance=1),keep=False)
    attempt(AWAY,AWAY,keep=False)
    attempt(AWAY,FREE|dict(power=55),FREE|dict(power=55),keep=False)
    # Hold the observer, market, remote battle and aggregate power fixed.
    # Two verified forces together can match us, even if neither can alone.
    group=not (old or separate)
    for own in (99,100,101):
        for left in (2,30,49,50,70,97):
            for total in (own-1,own,own+1):
                a=FREE|dict(system='relay',power=left)
                b=FREE|dict(system='relay',power=total-left)
                battle=AWAY|dict(power=own)
                keep=group and total>=own
                result=attempt(battle,a,b,keep=keep,own=own)
                need(attempt(b,a,battle,keep=keep,own=own)==result,'Order of reserve groups')
                attempt(battle,a,b|dict(system='elsewhere'),keep=False,own=own)
    a,b=(FREE|dict(system='relay',power=x) for x in (60,40))
    attempt(AWAY,a,keep=False)
    attempt(AWAY,a,b|dict(is_controlled_by='other'),keep=False)
    attempt(AWAY,a,b|dict(is_owned_by='other',is_controlled_by='other'),keep=False)
    for change in (dict(is_owned_by='other'),dict(is_leased='yes'),dict(is_alliance_fleet='yes'),
                   dict(is_ship_class='shipclass_science_ship'),dict(is_disabled='yes'),
                   dict(is_in_combat='yes'),dict(has_ship_owner_type='federation')):
        attempt(AWAY,a,b|change,keep=False)
    for hidden in (dict(is_in_sensor_range_of_country='none'),
                   dict(is_in_sensor_range_of_country='root',is_cloaked='yes')):
        attempt(AWAY,a,hidden|dict(system='relay'),keep=False)
    attempt(AWAY,a,b,keep=True,details='stale',reads=0)
    print('Paired 60+40, own 100:',attempt(AWAY,a,b,keep=group))
    for own in (50,100,1000):
        for delta in (-1,0,1):
            attempt(AWAY|dict(power=2*own),FREE|dict(power=own+delta),
                    own=own,keep=not old and delta>=0)
    # Supply no foreign data beyond the visibility cutoff. Any attempt
    # to read the hidden formation's strength, class or location fails.
    for hidden in ({'is_in_sensor_range_of_country':'none'},
                   {'is_in_sensor_range_of_country':'root','is_cloaked':'yes'}):
        attempt(AWAY,hidden,keep=False,reads=1)
        attempt(hidden,AWAY,keep=False,reads=1)
    for details in ('stale','missing'):
        attempt(AWAY,FREE,keep=True,details=details,reads=0)
    for change in (dict(is_owned_by='other'),dict(is_leased='yes'),dict(exists='none'),
                   dict(is_alliance_fleet='yes'),dict(has_ship_owner_type='federation'),
                   dict(is_ship_class='shipclass_science_ship'),dict(is_disabled='yes')):
        attempt(AWAY,FREE|change,keep=False,reads=1)
    # Another peer's fresh assessment is not a licence to combine forces.
    # The other fleet only matters if its own assessment remains eligible.
    for pact,fresh in ((True,True),(False,False),(False,True)):
        for distance in (1,2):
            fronts=(((AWAY,),False,True),((AWAY, FREE|dict(distance=distance)),pact,fresh))
            buy=fresh and not pact and (distance==1 or not old)
            for order in (fronts,fronts[::-1]):
                worker=TwoBorders(player,budget.local)
                worker.fronts=order
                need(worker.attempt()==100*buy,'Another front mixed into this one')
    if old:
        return
    # A confirmed reserve abroad removes only the discretionary deferral.
    # It cannot force a purchase or remove a treaty or a prior cooldown.
    for status in ('has_truce','has_defensive_pact','has_non_aggression_pact','has_commercial_pact',
                   'is_in_federation_with'):
        worker=Restock(player,budget.local)
        worker.fleets=(AWAY,FREE)
        worker.facts[status]=True
        need(not worker.attempt() and not worker.measured,'Treaty ignored '+status)
    for opts in (dict(closed=['alloys']),dict(already=3),dict(price='10.41'),dict(fresh=False)):
        worker=Restock(player,budget.local)
        worker.fleets=(AWAY,FREE)
        need(not worker.attempt(**opts) and 'sh142_supply_rest' not in worker.flags,
             'Purchase guard lost: '+str(opts))
    worker=Restock(player,budget.local)
    need(not worker.attempt(20),'Premature top-up')
    worker.fleets=(AWAY,FREE)
    need(worker.attempt(50)==100,'Newly observed reserve did not change the purchase')
    worker.bank['alloys']=400
    need(not worker.attempt(80) and worker.flags['sh142_supply_rest']==230,'Repeated payment')
    print('Contact, independent strength, visibility, price, treaties and payment cooldown checked.')


if __name__=='__main__':
    cli=ArgumentParser(description=__doc__)
    cli.add_argument('player',type=Path)
    cli.add_argument('--observer',type=Path)
    cli.add_argument('--before',type=Path)
    cli.add_argument('--separate',type=Path,help='Prior package with single-formation checks only')
    args=cli.parse_args()
    if args.separate: check(args.separate,separate=True)
    if args.before:
        check(args.before,old=True)
    check(args.player,observer=args.observer)
