"""Replay the generated peacetime fleet-intel contribution, with one neighbour.

python3 -IB tools/check_local_threat287.py MOD [--log game.log]
A public war notice says nothing about fleet location. No order, private
strength, target treasury or truth about other fronts is passed as evidence.
Only the isolated intel multipliers are measured, never total expenditure.
"""
import argparse
from decimal import Decimal
from itertools import product
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
from check_engine_scopes import named, statements, subst
from check_recurrence281 import Border, COMPARE
from prepare_dpe46 import need


class Route(Border):
    def __init__(self, mod):
        super().__init__(mod)
        common = mod/'common'
        for file, keys in (
            ('sihai_mask80_route.txt', ('sh128_pair', 'sh128_disadvantage', 'sh128_weaker',
             'sh_intel123_rearm', 'sh128_alarm', 'sh128_ship_bias', 'sh_mask80_route')),
            ('stellarai_reactive_triggers.txt', ('stellarai_fleet_readiness_focus',)),
        ):
            rules = list(statements(common/'scripted_triggers',file))
            if named(rules,'sh289_tied'):
                self.triggers['sh289_tied'] = named(rules,'sh289_tied')
            for key in keys:
                self.triggers[key] = named(rules,key)
                need(self.triggers[key], 'Missing gate '+key)
        ships = named(statements(common/'ai_budget','01_alloys_budget.txt'),'alloys_expenditure_ships')
        self.focus = '@stellarai_readiness_ship_factor'
        self.factor = Decimal(named(statements(common/'scripted_variables','stellarai_vars_fleet.txt'),self.focus))
        self.mods = [v for k,v,_ in named(ships,'weight') if k=='modifier' and
                     (named(v,'sh128_ship_bias')=='yes' or named(v,'factor')==self.focus)]
        need(len(self.mods)==6, 'Review ordinary and readiness weights')

    def test(self, row, args):
        k,v,where = row
        if self.peer:
            if k == 'is_at_war':
                self.read_notice = True
                return self.notice == (v=='yes')
            need(k in ('prev','is_country_type','is_overlord_to','sh128_pair','sh128_disadvantage','sh289_tied',
                       'AND','NOT','NOR','OR'), 'Unreviewed foreign input at '+str(where))
        if k in ('has_intel','has_stale_intel') and subst(named(v,'intel'),args)=='intel_military_fleet_details':
            need(not self.peer and subst(named(v,'who'),args)=='prev', 'Wrong observer')
            return False  # No fleet details in the public-notice cases.
        if k=='log':
            self.deployment_reads = getattr(self,'deployment_reads',0)+1
            return getattr(self,'log_result',True)
        if k=='always':
            return v=='yes'
        if k == 'used_naval_capacity_percent':
            return COMPARE[row.operator](.6,float(v))
        return super().test(row,args)

    def run_case(self, tier, pressure, quality, notice, domestic, prior=None):
        self.reset()
        self.read_notice = False
        self.tier, self.notice, self.stale = tier, notice, quality=='stale'
        self.facts.update(is_same_value='root', is_militarist=True, sh_mode30_civil=True, sh_mode30_muster=False,
            stellarai_managed_empire=True, stellarai_war_economy_sustainable=True,
            stellarai_alloy_navy=True, stellarai_food_navy=False, stellarai_mineral_navy=False,
            stellarai_opportunity_ready=False, stellarai_science_lead_fleet_conversion=False,
            stellarai_should_rebuild_fleet=False, stellarai_war_fleet_push=False,
            is_at_war=domestic, has_truce=quality=='truce',
            is_imperial_authority=False, is_dictatorial_authority=False, has_valid_civic='other',
            sh132_dispatch=False, sh149_muster=False, sh149_after_truce=False, sh_mask80_stellar=False,
            sh_posture42_hold=False, sh159_patrol=False, sh159_ports=False, sh166_alloy_push=False)
        self.until.update(sh_any_assessment=100, sh_defend=100)
        self.until['sh_read_short@from'] = 120
        self.until['sh143_navy@from'] = 0 if quality=='expired' else 120
        if prior is None:
            prior = tier
        self.until['sh_defend@from' if prior<0 else 'sh_parity@from'] = 120
        if pressure == 'claim':
            self.until['sh_incoming_claim@from'] = 120
        if pressure in ('invasion','relieved'):
            self.until['sh_hurt28_invaded@from'] = 120
        if pressure == 'relieved':
            self.until['sh_hurt28_relief@from'] = 120
        def gate(key):
            return all(self.test(row,{}) for row in self.triggers[key])
        self.peer = True
        pair = gate('sh128_pair')
        self.peer = False
        alarm, bias = gate('sh128_alarm'), gate('sh128_ship_bias')
        weight = Decimal(1)
        for mod in self.mods:
            if all(self.test(row,{}) for row in mod if row[0]!='factor'):
                factor = named(mod,'factor')
                weight *= self.factor if factor==self.focus else Decimal(factor)
        need(not self.read_notice, 'Neighbour war status now consulted. Review legality before replay.')
        return pair, alarm, bias, weight


def check(mod):
    route = Route(mod)
    trials = 0
    for tier, pressure, quality, home_war in product(
            (-1,0,1), ('none','claim','invasion','relieved'), ('fresh','stale','expired','truce'), (False,True)):
        pair = quality=='fresh' and tier<=0
        alarm = pair and not home_war and tier<0 and pressure in ('claim','invasion')
        bias = pair and not home_war and not alarm
        weight = route.factor if alarm else Decimal(1)
        if bias:
            weight *= Decimal('1.10') ** (1 + int(tier<0))
        expected = (pair,alarm,bias,weight)
        for notice in (False,True):
            result = route.run_case(tier, pressure, quality, notice, home_war)
            need(result==expected, str((tier,pressure,quality,notice,home_war,result,expected)))
            trials += 1
    print(trials, 'route checks passed. Public war status alone changed 0 decisions.')
    print('Isolated ship multipliers for a peaceful militarist at parity / behind / behind with claim:',
          *(route.run_case(t,p,'fresh',False,False)[3] for t,p in ((0,'none'),(-1,'none'),(-1,'claim'))))
    # Keep the original assessment constant. Only the currently visible
    # tier changes. An improvement must remove the high alert immediately.
    for old,weights in ((-1,(route.factor,Decimal('1.10'),1)),(0,(Decimal('1.21'),Decimal('1.10'),1))):
        seen = tuple(route.run_case(t,'claim','fresh',False,False,prior=old)[3] for t in (-1,0,1))
        need(seen==weights,'Stale posture after a change in relative power')
    print('Caught up or gained a lead, with the same previous assessment. Actual deployment abroad is unknown.')


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('mod',type=Path)
    parser.add_argument('--log',type=Path)
    args=parser.parse_args()
    check(args.mod)
    if args.log:
        from review_decisions import read_campaign
        from evidence_navy286 import match
        _,rows,_=read_campaign(args.log,require_new_trial=True)
        counts,paid=match(rows)
        print(len(paid),'intel payments,',counts['behind']+counts['parity'],
              'unique reported peer labels. Neither proves where the fleet was.')
