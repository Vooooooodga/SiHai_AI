"""Replay the monthly mode, emergency interruption and .31 loss handler.

python3 -IB tools/check_mode264.py [GENERATED_MOD ...] [--log game.log]
Inputs are the observer's own stocks, sampled net income and known events.
No AI orders, diplomacy, game tick scheduling or game execution are emulated.
"""
import argparse
from collections import Counter
from itertools import combinations
import operator
from pathlib import Path
import re
import sys

sys.path.insert(0,str(Path(__file__).resolve().parent))
from check_engine_scopes import DEFAULT, named, statements, subst
from prepare_dpe46 import need

GOODS = ('energy','food','minerals','consumer_goods')
COMPARE = {'=':operator.eq, '<':operator.lt, '>':operator.gt, '>=':operator.ge, '<=':operator.le}


class Replay:
    def __init__(self, mod):
        self.effects = dict((k,v) for k,v,_ in statements(
            mod/'common/scripted_effects','sihai_national71.txt'))
        self.triggers = {k:v for f in ('sihai.txt','sihai_plan.txt')
                         for k,v,_ in statements(mod/'common/scripted_triggers',f)
                         if k in ('sh_rationing','sh_deficit','sh_due46','sh_risk46','sh_mode30_alarm','sh_mode30_recent')
                         or k.startswith('sh_tight_')}
        (event,) = [v for k,v,_ in statements(mod/'events','sihai_external.txt')
                    if k=='country_event' and named(v,'id')=='sihaiwater.31']
        self.effects['loss'] = named(event,'immediate')

    def start(self):
        self.day,self.mode = 0,-1
        self.until,self.calls = {},Counter()
        self.facts = dict(sh_active=True, sh_028_active=True, country_uses_food=True,
                          country_uses_consumer_goods=True, sh_domestic78_crisis=False,
                          sh_task290_live=False, is_at_war=False, sh_w30_still=True,
                          sh_w30_target_valid=True, sh201_mandate=True, is_crisis_faction=True,
                          is_ship_class='shipclass_military', is_owned_by='root', is_controlled_by='root',
                          is_leased=False,is_alliance_fleet=False,has_ship_owner_type='country')
        self.contact = True
        self.goods = {}
        self.run('sh_mode30_tick')
        need(self.mode==0,'No initial development')

    def live(self,flag):
        return self.until.get(flag,0)>self.day

    def test(self,term,args):
        k,v,loc = term
        k = subst(k,args)
        if k in ('OR','AND','NOT','NOR','NAND'):
            hits = (self.test(item,args) for item in v)
            return all(hits)==(k=='AND') if k in ('AND','NAND') else any(hits)==(k=='OR')
        if k in self.triggers or k in ('from','fromfrom'):
            if k in ('from','fromfrom'):
                return all(self.test(item,args) for item in v)
            inner = {n:subst(x,args) for n,x,_ in v} if isinstance(v,list) else {}
            return all(self.test(item,inner) for item in self.triggers[k]) == (v!='no')
        if k=='has_country_flag':
            return self.live(subst(v,args))
        if k=='exists':
            return v=='fromfrom'
        if k=='has_communications':
            return self.contact and v=='from'
        if k=='is_variable_set':
            need(v=='sh_input38_stock',str(loc))
            return False
        if k in ('check_variable','timed_flag_days_left','has_resource','resource_income_compare'):
            field,op = v
            key = subst(field[1],args)
            if k=='check_variable':
                need(key=='sh_mode30',str(loc))
                current = self.mode
            elif k=='timed_flag_days_left':
                current = self.until.get(key,0)-self.day
            else:
                current = self.goods.get(key,(2000,10))[k=='resource_income_compare']
            return COMPARE[op.operator](current,int(subst(op[1],args)))
        if k=='check_variable_arithmetic':
            stock,net = self.goods[args['GOOD']]
            which,mul,add,op = v
            need('sh_net46' in which[1] and 'sh_stock46' in add[1],str(loc))
            return COMPARE[op.operator](stock+net*int(subst(mul[1],args)),int(op[1]))
        if k in ('is_difficulty','def_war_exhaustion_sum','used_naval_capacity_percent'):
            return COMPARE[term.operator](5 if k=='is_difficulty' else 0,float(v))
        need(k in self.facts,'Unmodelled condition '+k+' at '+str(loc))
        return self.facts[k]=={'yes':True,'no':False}.get(v,v)

    def run(self,name,**args):
        self.execute(self.effects[name],args)

    def execute(self,body,args):
        taken = False
        for k,v,loc in body:
            if k in ('if','else_if','else'):
                if k=='if':
                    taken = False
                if not taken and all(self.test(term,args) for term in named(v,'limit',[])):
                    self.execute(v,args)
                    taken = True
            elif k=='country_event':
                self.dispatch(v)
            elif k=='set_timed_country_flag':
                self.until[subst(named(v,'flag'),args)] = self.day+int(named(v,'days'))
            elif k=='remove_country_flag':
                self.until.pop(subst(v,args),None)
            elif k=='set_variable':
                need(named(v,'which')=='sh_mode30',str(loc))
                self.mode = int(subst(named(v,'value'),args))
            elif k in self.effects:
                self.run(k,**({n:subst(x,args) for n,x,_ in v} if isinstance(v,list) else {}))
            elif k in ('sh_stage48_clear','sh_bridge42_withdraw','sh_displace','sh_offer_warning',
                       'sh_dispatch28_local_loss','sh_war39_home_loss'):
                self.calls[k] += 1
            else:
                need(k in ('log','limit'), 'Unmodelled effect '+k+' at '+str(loc))

    def dispatch(self,v):
        raise ValueError('Unexpected country event '+named(v,'id'))

    def tick(self,low=(),**goods):
        self.day += 30
        self.goods = {g:(200,-20) for g in low}
        self.goods.update(goods)
        self.run('sh_mode30_tick')
        return self.mode


def check(mod):
    r = Replay(mod)
    sets = [set(c) for n in range(5) for c in combinations(GOODS,n)]
    for a in sets:
        for b in sets:
            r.start()
            need(r.tick(a)==0, 'First weak reading changed mode')
            need(r.tick(b)==(3 if a&b else 0),f'Persistent shortage: {a} then {b}')
    for good in GOODS:
        r.start()
        need(r.tick(**{good:(1200,-200)})==0 and r.tick([good])==3,'Six-month risk lost '+good)
        need([r.tick() for _ in range(3)]==[3,3,0], 'Shortage recovery hold '+good)
        r.tick(set(GOODS)-{good})
        need(r.tick(**{good:(1200,-600)})==6,'Emergency blocked by input switch '+good)
    r.start()
    r.facts.update(country_uses_food=False,country_uses_consumer_goods=False)
    for _ in range(2):
        need(r.tick(food=(0,-20),consumer_goods=(0,-30),energy=(200,-2))==0,'Unused inputs')
    need(not r.live('sh270_risk_food') and not r.live('sh270_risk_consumer_goods'),'Phantom warning')
    r.start()
    legacy = ('sh_mode30_low', 'sh264_low_energy', 'sh264_low_minerals', 'sh264_low_food',
              'sh264_low_consumer_goods')
    r.until.update(dict.fromkeys(legacy,45))
    need(r.tick(['energy'])==0,'Old save supplied an unknown resource')
    need(not any(k in r.until for k in legacy),'Obsolete observations left on the country')
    r.day+=30
    need(r.tick(['energy'])==0,'Expired observation counted twice')
    r.start()
    r.until['sh_w30_committed']=300
    need(r.tick(['energy'])==4,'Mobilization blocked')
    r.facts.update(sh_w30_target_valid=False,sh_w30_still=False)
    need(r.tick(['food'])==0 and not r.live('sh_w30_committed'),'Illegal target retained')
    r.start()
    r.facts['sh_domestic78_crisis']=True
    need(r.tick()==3,'Domestic shock ignored')
    r.facts.update(sh_domestic78_crisis=False,sh_task290_live=True)
    need(r.tick()==3,'Existing project bypassed first clear month')
    r.facts['is_at_war']=True
    need(r.tick()==5,'War delayed')
    r.until['sh_ground_alert']=r.day+1
    r.run('sh_basic34_tick')
    need(r.mode==6 and r.tick()==6 and r.tick()==5,'Off-cycle alarm or war resumption')
    r.start()
    r.run('loss')
    for _ in range(11):
        need(r.tick()==6,'Initial alarm cut short')
    r.day=359
    r.run('loss')
    need(r.until['sh_hit_crisis']==419,'Last-day crisis loss ignored or full year restarted')
    need(r.calls['sh_displace']==r.calls['sh_offer_warning']==1,'Double cancellation or dispatch')
    r.day=360
    r.run('sh_mode30_tick')
    need(r.mode==6 and not r.live('sh_mode30_calm'),'Last loss counted as first calm')
    r.day=389
    r.contact=False
    r.run('loss')
    need(r.until['sh_hit_crisis']==419,'Unknown attacker extended identified crisis')
    r.day=390
    r.run('sh_mode30_tick')
    need(r.mode==6 and [r.tick() for _ in range(2)]==[6,3],'A loss blocked recovery indefinitely')
    need([r.tick() for _ in range(4)]==[3,3,3,0],'Recovery deadline renewed')
    print('PASS: 256 monthly input pairs, emergencies, target cancellation, war, recovery, late crisis loss')


def check_reports():
    from review_decisions import stability, invitations
    report = ' '.join(stability([(1,'SIHAI MASTER develop A'),
        (31,'SIHAI264 SHORTAGE repeat=energy$ country=A'),(31,'SIHAI MASTER recover A'),
        (31,'SIHAI264 SHORTAGE repeat=food country=B'),(91,'SIHAI MASTER develop A'),
        (92,'SIHAI264 CRISIS renewed country=C')]))
    need('能量币连续告警' in report and '食物连续告警' not in report and '补足至 60 天 1 次' in report,
         'Valid reason lost or another empire attributed')
    asks = [(1,'SIHAI CONTAINMENT no eligible partner')]
    need(not invitations(asks),'Missing recipient counted as silence')
    need('未获响应 1 次' in invitations(asks+[(2,'SIHAI264 INVITATION unanswered')])[0],
         'Unanswered invitation lost')


def sample(path):
    # Measure duration in the middle state. The old log identifies an
    # aggregate shortage or crisis, not a resource or a second loss.
    history,reason,counts = {},{},Counter()
    pattern = re.compile(r'\[(\d+)\.(\d+)\.(\d+)\] Log effect, .* (SIHAI MASTER \w+|SIHAI RECOVERY sustained shortage|SIHAI118 FSM crisis) (.+)$')
    with path.open(encoding='utf-8-sig') as log:
        for line in log:
            match = pattern.search(line)
            if not match:
                continue
            year,month,day,kind,who = match.groups()
            date = int(year)*360+int(month)*30+int(day)
            if 'MASTER' not in kind:
                reason[who,date] = kind.split()[-1]
                continue
            mode = kind.split()[-1]
            rows = history.setdefault(who,[])
            if len(rows)>=2 and rows[-2][0]==mode and date-rows[-1][1]<=90:
                counts[mode,rows[-1][0],reason.get((who,rows[-1][1]),reason.get((who,date),'unknown'))]+=1
            rows.append((mode,date))
    need(history,'No master transitions')
    print('A -> B -> A, B <=90 days:',dict(counts))


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('generated',nargs='*',type=Path)
    parser.add_argument('--log',type=Path)
    args=parser.parse_args()
    check_reports()
    if args.log:
        sample(args.log)
    for root in [DEFAULT]+args.generated:
        check(root)
