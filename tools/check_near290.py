"""Replay first contact pressure through the actual .16601 defence reserve.

python3 -IB tools/check_near290.py [MOD ...] [--before PRIOR]
The visible comparison, national budget eligibility and shipyard are controlled
inputs. No orders, purchases, combat, or actual in-game observations are inferred.
"""
from argparse import ArgumentParser
from itertools import product
from pathlib import Path
import sys

sys.path.insert(0,str(Path(__file__).resolve().parent))
from check_engine_scopes import statements
from check_watch282 import Station, COMPARE, DEFAULT, named, need, subst

NEAR = dict(is_in_sensor_range_of_country='prevprev', is_cloaked='no',
            is_ship_class='shipclass_military', is_owned_by='prev', is_leased='no',
            is_alliance_fleet='no', has_ship_owner_type='country', is_disabled='no',
            is_in_combat='no', exists='solar_system', power=100, jumps=1, lane=True)


class Local(Station):
    def __init__(self, mod):
        super().__init__(mod)
        file='sihai_reserve166.txt'
        self.allocator,=[v for k,v,_ in statements(mod/'events',file)
                         if k=='country_event' and named(v,'id')=='sihaiwater.16601']
        self.triggers.update({k:v for k,v,_ in statements(mod/'common/scripted_triggers',file)
                              if k in ('sh166_still','sh166_save_live')})
        self.effects.update({k:v for k,v,_ in statements(mod/'common/scripted_effects',file)
                             if k in ('sh197_start','sh197_clear_run','sh197_forget')})

    def track(self, term, ship, depth=2):
        k,v,where=term
        if k=='OR':
            return any(self.track(t,ship,depth) for t in v)
        if k in ('solar_system','any_neighbor_system'):
            need(depth==(2 if k=='solar_system' else 3),str(where))
            return all(self.track(t,ship,depth+1) for t in v)
        if k=='is_within_borders_of':
            need(depth in (3,4) and v=='prev'*depth, 'Wrong border owner')
            return ship['jumps']==depth-3
        if k=='has_hyperlane_to':
            need(depth==4 and v=='prev', 'Wrong adjacent system')
            return ship['lane']
        need(depth==2, 'Foreign fleet scope error')
        if k=='fleet_power':
            need(v=='prevprev.trigger:fleet_power' and self.details=='live' and
                 ship.get('is_in_sensor_range_of_country')=='prevprev' and ship.get('is_cloaked')=='no',
                 'Power compared without a current, visible formation')
            self.measured+=1
            return COMPARE[term.operator](ship['power'], self.own)
        need(k in ship,'Missing or forbidden fleet data '+k)
        return ship[k]==v

    def test(self, term, args):
        k,v,where=term
        if k in ('has_intel','has_stale_intel') and subst(named(v,'intel'),args)=='intel_military_fleet_details':
            need(not self.peer and subst(named(v,'who'),args)=='prev', 'Read foreign intelligence')
            return self.details=='stale' if k=='has_stale_intel' else self.details!='missing'
        if k=='any_controlled_fleet':
            need(self.peer and self.details=='live' and not self.stale and self.contact and self.own>0,
                 'Foreign fleet scan without permission')
            return any(all(self.track(t,ship) for t in v) for ship in self.fleets)
        if k=='sh210_alert_open':
            first, otherwise=self.triggers[k]
            need(first[0]=='if' and otherwise[0]=='else','Review alert horizon')
            test=all(self.test(t,args) for t in named(first[1],'limit'))
            body=first[1] if test else otherwise[1]
            return all(self.test(t,args) for t in body if t[0]!='limit')==(v=='yes')
        if k=='resource_expenses_compare':
            # The observer may sample stock after SAVE. No upkeep has yet posted.
            need(named(v,'resource') in ('energy','minerals','food'),str(where))
            return COMPARE[v[-1].operator](0,int(v[-1][1]))
        if k=='has_global_flag':
            need(v=='sh_runtime40_ready',str(where))
            return True
        if k=='is_same_value':
            need(not self.peer and v=='from',str(where))
            return False
        return super().test(term,args)

    def execute(self, body, args):
        # Keep the admission and actual SAVE effects, but do not run its day-359 check now.
        immediate=[]
        for term in body:
            k,v,_=term
            if k=='country_event' and named(v,'id')=='sihaiwater.16607':
                need(named(v,'days')=='359','Unexpected savings deadline')
                self.deadline=True
            else:
                immediate.append(term)
        super().execute(immediate,args)

    def saved(self):
        return all(self.test(t,{}) for t in self.triggers['sh166_save_live'])

    def run_case(self,*ships, ai=True, level=4, details='live', own=100, tier=-1, stale=False,
                 ethic='regular', flags=(), paid=True, **guards):
        self.reset(ai,level)
        self.events,self.measured,self.deadline=[],0,False
        self.fleets,self.own,self.cap,self.tier,self.details,self.stale=ships,own,.60,tier,details,stale
        self.facts.update(has_ethic='ethic_militarist' if ethic=='regular' else 'other',
                          is_militarist=ethic!='none', is_fanatic_pacifist=False, is_fanatic_militarist=ethic=='fanatic',
                          sh166_room=True,sh150_muster_yard=True,sh166_bid_open=True,
                          sh166_ready=False,sh218_buffer_open=False,sh_mode30_civil=True,sh166_food=True)
        self.facts.update(guards)
        # First assessment, with no earlier trend, claim, rivalry or other military cue.
        self.until.update({'sh143_navy@from':240,'sh_read_mid@from':450})
        if tier<0:
            self.until.update({'sh_outmatched@from':730,'sh_defend@from':359})
        else:
            self.until['sh_parity@from']=730
        self.until.update({f+'@from':240 for f in flags})
        if paid:
            self.until['sh189_follow@from']=240
        else:
            self.until.update({'sh166_watch':350,'sh166_a@from':350,
                               'sh192_selected_ai' if ai else 'sh192_selected_player':350})
        self.run('sh166_report')
        if not self.events:
            need(not self.live('sh166_save'),'Savings without referral')
            return False
        need(self.events==['sihaiwater.16601'],'Unexpected second budget')
        need(all(self.test(t,{}) for t in named(self.allocator,'trigger')), 'Referral rejected')
        self.execute(named(self.allocator,'immediate'),{})
        self.until.pop('sh189_follow@from',None)
        need(self.live('sh166_response') and self.live('sh166_alert@from') and self.deadline
             and self.until.get('sh166_deadline')==360 and self.saved(),'No live same-peer defence reserve')
        return True


def witness(mod, r):
    """Run both observation-only predicates, including their actual peer scopes."""
    from check_collection_log79 import EFFECT
    folder=mod/'common/scripted_effects'
    file='sihai_warning166.txt'
    lines=(folder/file).read_text(encoding='utf-8-sig').splitlines()
    if not (mod/'events/sihaiobserve166.txt').is_file():
        need(not any('SIHAI290 LOCAL' in line for line in lines),'Player logs tactical evidence')
        return

    def find(body, line):
        for k,v,where in body:
            if k=='if' and line==where[-1] and named(v,'log'):
                yield named(v,'limit')
            elif isinstance(v,list):
                yield from find(v,line)

    for route,name in [('report','sh166_report'),('annual','sh202_annual_alert')]:
        label='SIHAI290 LOCAL '+route+' country='
        line,=[n for n,s in enumerate(lines,1) if label in s]
        condition,=find(r.effects[name],line)
        def explains():
            r.peer=route=='annual'
            try:
                return all(r.test(t,{}) for t in condition)
            finally:
                r.peer=False
        need(r.run_case(NEAR) and explains(),route+' lost local cause')
        need(r.run_case(NEAR,flags=['sh_repeated_claim']) and not explains(),route+' conflated claim')
        need(r.run_case(NEAR,has_rival=True) and not explains(),route+' conflated rival')
        need(not r.run_case(NEAR|dict(jumps=2)) and not explains(),route+' distant')
    for src,call,msg in [(file,'sh166_report','LOCAL report country=A target=B'),
                         (file,'sh202_annual_alert','LOCAL annual country=A target=B'),
                         ('stellarai_market_strategy_effects.txt','stellarai_ship_resource_market_purchase',
                          'DEFER topup country=A')]:
        sample=('[2220.03.01] Log effect, common/scripted_effects/'+src+':17 @ scripted effect '+call+
                ' at common/scripted_effects/outer.txt:3 @ scripted effect top at file: events/x.txt line: 7. SIHAI290 '+msg)
        need(EFFECT.search(sample) and not EFFECT.search(sample.replace(src,'wrong.txt'))
             and not EFFECT.search(sample.replace(call,'unrelated'))
             and not EFFECT.search(sample.replace('Log effect','Log trigger')), 'Wrong evidence source')
    print('Both local alert witnesses distinguish first sightings, overlapping claims and rivalries.')


def check(mod, old=False):
    r=Local(mod)
    case=r.run_case
    need(case(NEAR)==(not old), 'First exposure '+str(mod))
    if old:
        print('Earlier rule: no reserve for first local observation.')
        return
    need(r.measured and case(NEAR,paid=False),'A receipt must not be the threat')
    for level,ai,ethic in product(range(7),(True,False),('none','regular','fanatic')):
        need(case(NEAR,level=level,ai=ai,ethic=ethic)==(level>=4 and ethic!='none'),'Profile gate')
    for key in ('is_democratic_authority','has_truce','has_non_aggression_pact','has_defensive_pact',
                'has_commercial_pact','has_research_agreement','is_in_federation_with',
                'is_overlord_to','has_overlord','is_at_war','is_subject'):
        need(not case(NEAR,**{key:True}),key)
    for key in ('sh_hurt28_relief','sh_aid28_proven','sh_trend69_cut'):
        need(not case(NEAR,flags=[key]),key)
    for key in ('sh166_room','sh150_muster_yard','sh166_bid_open'):
        need(not case(NEAR,**{key:False}),key)
    for bad in (dict(own=0), dict(stale=True), dict(details='missing'), dict(details='stale'),
                dict(tier=0),dict(tier=1)):
        need(not case(NEAR,**bad) and not r.measured,str(bad))
    for blind in (dict(is_in_sensor_range_of_country='other'),
                  dict(is_in_sensor_range_of_country='prevprev',is_cloaked='yes')):
        need(not case(blind) and not r.measured,'Invisible naval force')
        need(case(blind,NEAR),'Ignored visible second fleet')
    for bad in (dict(power=99),dict(jumps=2),dict(lane=False),dict(is_leased='yes'),
                dict(is_owned_by='other'),dict(has_ship_owner_type='galactic_community'),
                dict(has_ship_owner_type='federation'),dict(is_alliance_fleet='yes'),
                dict(is_ship_class='shipclass_constructor'),dict(exists='none'),
                dict(is_disabled='yes'),dict(is_in_combat='yes')):
        need(not case(NEAR|bad),str(bad))
    need(not case() and not case(NEAR,own=101) and case(NEAR|dict(jumps=0)),'Power or position')
    need(not case(NEAR|dict(power=60),NEAR|dict(power=60)), 'Combined separate sightings')
    need(case(NEAR|dict(power=110)), 'Higher single formation')
    for change in ('shift','transfer','age','detail','hidden'):
        need(case(NEAR),'Lost control case')
        if change=='shift': r.fleets=[NEAR|dict(jumps=2)]
        if change=='transfer': r.ai=False
        if change=='age': r.day=240
        if change=='detail': r.details='stale'
        if change=='hidden': r.fleets=[dict(is_in_sensor_range_of_country='other')]
        need(not r.saved(),'Reserve retained after '+change)
    need(case(flags=['sh_repeated_claim'],details='missing'),'Original independent alarm suppressed')
    witness(mod,r)
    print('Local visible formation -> .16601 response SAVE. Profile, identity, scope, visibility, fiscal and exit checks passed.')


if __name__=='__main__':
    parser=ArgumentParser(description=__doc__)
    parser.add_argument('mods',type=Path,nargs='*',default=[DEFAULT])
    parser.add_argument('--before',type=Path)
    args=parser.parse_args()
    if args.before:
        check(args.before,True)
    for path in args.mods:
        check(path)
