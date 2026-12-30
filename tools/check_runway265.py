"""Replay a real naval admission and the attached Stellar budget modifiers.

Inputs held fixed include shipyard, external priorities, governing mode and
verified threat. No simulated order, payment, completion or fleet-strength claim.
python3 -IB tools/check_runway265.py [--before OLD_PROFILE] GENERATED_MOD ...
"""
import argparse
from pathlib import Path
import sys

sys.path.insert(0,str(Path(__file__).resolve().parent))
from check_mode264 import Replay, COMPARE
from check_engine_scopes import statements, named
from prepare_dpe46 import need

NAVIES = {'alloy':'alloys','mineral':'minerals','food':'food'}
BUDGETS = ('01_alloys_budget.txt','00_minerals_budget.txt','00_food_budget.txt')


class Naval(Replay):
    def __init__(self, mod):
        super().__init__(mod)
        folder = mod/'common'
        for f in ('sihai_reserve166','sihai_mask80_route'):
            for k,v,_ in statements(folder/'scripted_triggers', f+'.txt'):
                if k in ('sh190_safety','sh190_income','sh203_same_input','sh218_buffer_open') or (
                        k.startswith('sh166_') and k not in ('sh166_frontier','sh166_edge_gap')):
                    self.triggers[k]=v
        self.triggers.update({k:v for k,v,_ in statements(folder/'scripted_triggers',
                                                         'stellarai_reactive_triggers.txt')
                              if k=='stellarai_economic_crisis'})
        need('stellarai_economic_crisis' in self.triggers,'No Stellar crisis rule')
        self.effects.update({k:v for k,v,_ in statements(folder/'scripted_effects','sihai_reserve166.txt')
                             if k=='sh166_release'})
        # Entry after the information review, .16601. Admission precedes
        # purpose and release. Use the script's own limits and timed flags.
        event,=[named(v,'immediate') for k,v,_ in statements(mod/'events','sihai_reserve166.txt')
                if k=='country_event' and named(v,'id')=='sihaiwater.16601']
        self.admit,=[v for k,v,_ in event if k=='if' and named(named(v,'limit',[]),'sh166_room')=='yes']
        self.defend,=[v for k,v,_ in self.admit if k=='else_if'
                      and named(named(v,'limit',[]),'sh210_alert_open')=='yes']
        self.commit,=[v for k,v,_ in self.admit if k=='if'
                      and named(named(v,'limit',[]),'sh166_still')=='yes']
        self.budget={}
        for navy,f in zip(NAVIES,BUDGETS):
            for stage,field in [('save','add'),('push','factor')]:
                def walk(body):
                    for k,v,_ in body:
                        if isinstance(v,list):
                            if k=='modifier' and named(v,'sh166_'+navy+'_'+stage)=='yes' and named(v,field):
                                yield float(named(v,field)),[t for t in v if t[0]!=field]
                            yield from walk(v)
                entry,=[item for item in walk(statements(folder/'ai_budget',f))
                        if stage!='push' or item[0]==1.45]
                self.budget[navy,stage]=entry
        self.constants={k:float(v) for k,v,_ in statements(folder/'scripted_variables')
                        if k=='@stellarai_baseline_fleet_target' or
                        k.startswith('@stellarai_crisis_') and k.endswith('_stock')}
        need(self.constants.get('@stellarai_crisis_goods_stock')==300,'Review upstream goods floor')

    def reset(self, kind, stock, flow=-10, *, saving=False, **conditions):
        self.day=0
        self.until={'sh_stellar79':720}
        self.capacity=0.70
        self.deficits=set()
        self.goods={'consumer_goods':(stock,flow)}
        if saving:
            self.goods[NAVIES.get(kind,'food')]=(340 if kind=='alloy' else 880,12)
        self.facts=dict(sh_028_active=True,sh_active=True,is_at_war=False,recently_lost_war=False,
                        is_nomadic=False,is_subject=False,is_ai=True,sh_special_danger=False,
                        country_uses_food=True,country_uses_consumer_goods=True,
                        country_uses_bio_ships=kind=='food',uses_fauna_ship_sizes=kind=='mixed',
                        has_ascension_perk=kind=='mineral',sh_mode30_civil=True,sh166_edge_gap=False,
                        sh150_muster_yard=True,sh128_alarm=False,stellarai_managed_empire=True,
                        stellarai_food_navy=kind in ('mixed','food'),stellarai_alloy_navy=kind=='alloy',
                        stellarai_mineral_navy=kind in ('mixed','mineral'),stellarai_energy_critical=False,
                        stellarai_war_fleet_push=False,
                        stellarai_fleet_readiness_focus=False,sh166_alert_live=True,
                        sh210_alert_open=True,always=True)
        self.facts.update(conditions)

    def test(self,t,args):
        k,v,loc=t
        if k=='check_variable_arithmetic':
            need(v[0][1]=='value:sh_net46|GOOD|consumer_goods|' and
                 v[2][1]=='value:sh_stock46|GOOD|consumer_goods|',str(loc))
            return super().test(t,{'GOOD':'consumer_goods'})
        if k=='has_deficit':
            return v in self.deficits
        if k=='resource_stockpile_compare':
            resource,amount=v
            stock,_=self.goods.get(resource[1],(2000,10))
            return COMPARE[amount.operator](stock,self.constants[amount[1]])
        if k=='used_naval_capacity_percent':
            return COMPARE[t.operator](self.capacity,self.constants[v] if v.startswith('@') else float(v))
        if k=='calc_true_if':
            return COMPARE[v[0].operator](sum(self.test(term,args) for term in v[1:]),int(v[0][1]))
        if k in ('has_ascension_perk','has_crisis_level'):
            return self.facts['stellarai_mineral_navy'] and self.facts['has_ascension_perk']
        if k=='log':
            return False  # observer OR has an unconditional success term
        return super().test(t,args)

    def valid(self,body):
        return all(self.test(t,{}) for t in body)

    def enter(self):
        if not self.valid(named(self.admit,'limit')) or not self.valid(self.triggers['sh166_bid_open']):
            return
        if not self.valid(named(self.defend,'limit')):
            return
        self.execute(self.defend,{})
        need(self.valid(named(self.commit,'limit')),'Approved motive lost')
        release = named(self.commit,'if')
        if self.valid(named(release,'limit')):
            need(named(release,'sh166_release')=='yes','Missing actual release')
            action = self.effects['sh166_release']
            callback = named(action,'country_event')
            need(named(callback,'id')=='sihaiwater.16606' and named(callback,'days')=='1','Lost refresh')
            self.execute([t for t in action if t[0]!='country_event'],{})
            return 'push'
        self.execute([t for t in named(self.commit,'else') if t[0]=='set_timed_country_flag'],{})
        return 'save'

    def reads(self):
        return {(navy,stage):amount for (navy,stage),(amount,rules) in self.budget.items()
                if self.valid(rules)}


def check(mod,old):
    test=Naval(mod)
    for kind in (*NAVIES,'mixed'):
        for saving in (True,False):
            goods = 'food' if kind=='mixed' else kind
            stage = 'save' if saving else 'push'
            expected = {(goods,stage):(350 if goods=='alloy' else 900) if saving else 1.45}
            if kind=='mixed' and not saving:
                expected['mineral','push']=1.45
            for loss in (1,10,37):
                for margin in (-1,0,1):
                    stock=300+20*loss+margin
                    test.reset(kind,stock,-loss,saving=saving)
                    if old:
                        old.reset(kind,stock,-loss,saving=saving)
                        need(not old.enter() and not old.reads(),'Baseline accepted a consumer deficit')
                    result=test.enter()
                    need(result==(stage if margin>0 else None),'Bad opening threshold '+str((kind,stock,loss)))
                    need(test.reads()==(expected if margin>0 else {}),'Budget '+str((kind,result,test.reads())))
            for field in ('sh150_muster_yard','sh_mode30_civil','sh166_alert_live','sh210_alert_open',
                          'sh_028_active','stellarai_managed_empire','is_subject','is_at_war',
                          'recently_lost_war','sh128_alarm'):
                test.reset(kind,1200,saving=saving)
                test.facts[field]=not test.facts[field]
                need(not test.enter() and not test.reads(),'Veto lost '+field)
            for good in ('energy','consumer_goods','minerals','food'):
                test.reset(kind,1200,saving=saving)
                test.deficits.add(good)
                need(not test.enter() and not test.reads(),'Ignored Stellar deficit '+good)
                test.reset(kind,1200,saving=saving)
                need(test.enter()==stage,'Missing baseline for crisis after approval')
                test.deficits.add(good)
                need(not test.reads(),'Still spending after deficit '+good)
            test.reset(kind,1200,saving=saving)
            test.capacity=0.95
            need(not test.enter() and not test.reads(),'Capacity limit ignored')
            for item in ('minerals','food','energy',NAVIES[goods]):
                test.reset(kind,1200,saving=saving)
                test.goods[item]=(2000,-1)
                need(not test.enter() and not test.reads(),'Relaxed protected input '+item)
            test.reset(kind,1200,saving=saving)
            need(test.enter()==stage,'Expected decision')
            test.day=1
            threshold=500 if saving else 380
            test.goods['consumer_goods']=(threshold+1,-10)
            need(test.reads()==expected,'Budget did not survive safe losses')
            test.goods['consumer_goods']=(threshold,-10)
            need(not test.reads(),'Did not stop at projected floor')
            test.goods['consumer_goods']=(1200,-10)
            test.facts['sh166_alert_live']=False
            need(not test.reads(),'Ended alert still authorized spending')
            test.facts['sh166_alert_live']=True
            if not saving:
                identity='sh203_'+kind
                need(test.live(identity),'No matching material at release')
                test.until[identity]=1
                need(not test.reads(),'Expired material authorized spending')
                test.until[identity]=150
                conflict='sh203_food' if kind=='alloy' else 'sh203_alloy'
                test.until[conflict]=150
                need(not test.reads(),'Ambiguous material authorized spending')
                del test.until[conflict]
                need(test.reads()==expected,'Material restoration')
            test.day=360 if saving else 150
            need(not test.reads(),'Expired budget')
            for stock,flow,uses in ((10,0,True),(10,-80,False),(100,1,True)):
                test.reset(kind,stock,flow,saving=saving,country_uses_consumer_goods=uses)
                need(test.enter()==stage and test.reads()==expected,'Unaffected case changed')
    print('4 material combinations, 2 routes. Verified decision and budget gates, not orders or fees.')


def check_receipts():
    from evidence_coverage import _reconsiderations
    for stage,other in [('save','push'),('push','save')]:
        opening = [(1,'SIHAI166 MOTIVE response country=A'),
                   (1,'SIHAI166 '+stage.upper()+' country=A'),
                   (1,'SIHAI265 COVER '+stage+' country=A')]
        marker = 'SIHAI166 READ '+stage+' country='
        read = (32,marker+'A')
        def report(events):
            return ''.join(_reconsiderations(events))
        valid = report(opening+[(1,marker+'B'),read,read])
        need('其中读到预算 1 次' in valid and '预算 2 次' not in valid,'Count one matched plan')
        for seq in [opening[1:]+[read],opening[:1]+opening[2:]+[read],
                    opening+[(33,read[1])],opening+[(2,marker+'B')],
                    opening+[(2,'SIHAI166 READ '+other+' country=A')],
                    opening+[opening[-1],read],opening+[opening[0],read],
                    [read]+opening,
                    *[opening+[(2,'SIHAI166 '+reason+' country=A'),read] for reason in
                      ('END','WAIT income','CLEAR','STOP floor','MOTIVE hidden',other.upper())]]:
            need('其中读到预算 1 次' not in report(seq),'Detached or ambiguous budget evidence')
    buyer=report([(1,'SIHAI265 ASK defer_floor buyer=A'),(30,'SIHAI265 WITHDRAW mild buyer=B'),
                  (31,'SIHAI265 WITHDRAW channel buyer=C'),(32,'SIHAI265 WITHDRAW known buyer=[Root]')])
    need(all(text in buyer for text in ('暂缓 1 次','撤回 2 次','缺口缩小 1','未归因 1 条')),
         'Mixed withdrawal and refusal')
    print('Checked markers, stage, duplicated reads, interruption, late or wrong-country evidence.')


def count_blocks(log):
    """Use only complete, adjacent diagnostics from one recorded campaign."""
    from collections import Counter
    from review_decisions import read_campaign
    _,rows,_=read_campaign(log,require_new_trial=True)
    total=0
    present,solo=Counter(),Counter()
    for i,(day,msg) in enumerate(rows):
        if not msg.startswith('SIHAI166 DEFER blocked country='):
            continue
        who=msg.partition('country=')[2]
        suffix=' country='+who
        j=i+1
        reasons=[]
        while j<len(rows) and rows[j][0]==day:
            text=rows[j][1]
            if not text.startswith('SIHAI170 BLOCK ') or not text.endswith(suffix):
                break
            reasons.append(text.split()[2])
            j+=1
        need(reasons and len(reasons)==len(set(reasons)) and j<len(rows)
             and rows[j]==(day,'SIHAI170 DONE'+suffix),'Incomplete diagnostic')
        total+=1
        present.update(reasons)
        if len(reasons)==1:
            solo.update(reasons)
    for name in ('consumer_goods_income','consumer_goods_runway'):
        if name in present:
            print(name,'annual blocks',total,'included',present[name],'alone',solo[name])


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('mods',type=Path,nargs='+')
    p.add_argument('--before',type=Path)
    p.add_argument('--log',type=Path)
    args=p.parse_args()
    check_receipts()
    if args.log:
        count_blocks(args.log)
    old=Naval(args.before) if args.before else None
    for mod in args.mods:
        check(mod,old)
