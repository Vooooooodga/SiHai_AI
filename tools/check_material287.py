"""Read generated player scripts. Replay the last naval purchase slot, not ship orders.

python3 -IB tools/check_material287.py PLAYER_MOD [--before OLD_PLAYER_MOD]

One observed neighbour, one clear military assessment, legal peacetime
market. Hold other commitments and higher-level economic eligibility
fixed. Price per unit is a fixture, not an estimate of actual game prices.
"""
from argparse import ArgumentParser
from decimal import Decimal as D
from pathlib import Path
import re
import sys

sys.path.insert(0,str(Path(__file__).resolve().parent))
from check_engine_scopes import named, statements, subst
from check_quote265 import COMPARE
from prepare_dpe46 import need
from prepare_market133 import NAVAL, SHIP_BUY, MATERIALS


def load(mod):
    common = mod/'common'
    def defs(folder,name):
        return {k:v for k,v,_ in statements(common/folder,name+'.txt')}
    defs_trig = defs('scripted_triggers','sihai_mask80_route')
    rules = {k:defs_trig[k] for k in ('sh128_pair','sh128_ship_bias','sh_intel123_rearm','sh_mask80_route')}
    if 'sh290_defer' in defs_trig:
        for name in ('sh290_defer','sh289_tied'):
            rules[name]=defs_trig[name]
    reserve = defs('scripted_triggers','sihai_reserve166')
    for name in ('ready','food','mineral','needs_minerals','alloy'):
        rules['sh166_'+name] = reserve['sh166_'+name]
    navy = defs('scripted_triggers','stellarai_strategy_triggers')
    for name in ('alloy','food','mineral'):
        k = 'stellarai_'+name+'_navy'
        rules[k] = navy[k]
    age = defs('scripted_effects','sihai_age')['sh_date_assessment']
    constants = defs('scripted_variables','stellarai_vars_market')
    def marks(_):
        s = (mod/NAVAL).read_text(encoding='utf-8-sig')
        s = re.sub(r'(?m)#.*','',s)
        return re.sub(r'"SIHAI142 NAVY (\w+) (\w+)[^"]*"',r'\1_\2',s)
    body, = (v for k,v,_ in statements(mod,NAVAL,extract=marks) if k==SHIP_BUY)
    inline = {'stellarai/'+k:list(statements(common/'inline_scripts/stellarai',k+'.txt'))
              for k in ('market_ship_resource','market_buy_strategic')}
    return age, rules, constants, body, inline


class Market:
    def __init__(self, player, stock=300, cap=100, trade=10000):
        self.age,self.rules,self.constants,self.body,self.inline = player
        self.cap = cap
        self.bank = dict(alloys=stock,food=0,minerals=0,trade=trade)
        self.flags = {'sh_parity@prev':730, 'sh_stellar79':730}
        self.food_income, self.crisis = 0, False
        self.vars = {}
        self.facts = dict.fromkeys(('is_militarist','sh_028_active','stellarai_managed_empire',
                                    'sh_mode30_civil','sh150_muster_yard',
                                    'stellarai_foundation_ready','stellarai_war_economy_sustainable',
                                    'is_neighbor_of'),True)
        self.facts.update(dict.fromkeys((
            'is_at_war','stellarai_opportunity_ready','stellarai_war_fleet_push','stellarai_long_war_refit',
            'sh135_build_alloys','sh135_build_food','sh149_muster','sh132_dispatch','sh149_after_truce',
            'sh_mask80_stellar','sh128_alarm','sh_posture42_hold','has_truce','has_non_aggression_pact',
            'has_commercial_pact','has_defensive_pact','is_in_federation_with','is_overlord_to','has_overlord',
            'stellarai_basic_econ_recovery_needed','country_uses_bio_ships','uses_fauna_ship_sizes'),False))
        self.run(self.age)

    def number(self,x):
        if x.startswith('@'): return D(self.constants[x])
        if x.startswith('value:'):
            cost,item,good,key,lot,markup,rate,_ = x.split('|')
            need((cost,item,key,markup,rate)==('value:stellarai_market_buy_cost','RESOURCE','AMOUNT','MARKUP','1'),'Cost changed')
            return D(lot)*self.prices[good]
        return self.vars[x] if x in self.vars else D(x)

    def test(self,row,env):
        k,v,at = row
        if k in ('OR','AND','NOT','NOR','NAND','any_neighbor_country','prev'):
            hits = (self.test(r,env) for r in v)
            return any(hits)==(k=='OR') if k in ('OR','NOT','NOR') else all(hits)==(k!='NAND')
        if k in self.rules:
            return all(self.test(r,{}) for r in self.rules[k])==(v=='yes')
        if k=='has_country_flag': return self.flags.get(v.replace('@from','@prev'),0)>self.day
        if k=='is_variable_set': return v in self.vars
        if k=='is_same_value': return v=='root'
        if k=='is_country_type': return v=='default'
        if k=='has_deficit': return False
        if k=='has_resource':
            return COMPARE[v[-1].operator](self.bank[named(v,'type')],self.number(named(v,'amount')))
        if k=='relative_power':
            need(named(v,'who')=='prev' and named(v,'category')=='fleet' and
                 named(v,'value')=='equivalent','Wrong pair or comparison')
            return COMPARE[v[-1].operator](self.strength,0)
        if k=='has_ascension_perk':
            need(v=='ap_become_the_crisis','Review perk')
            return self.crisis
        if k=='has_crisis_level':
            need(v=='crisis_level_2','Review level')
            return self.crisis
        if k=='resource_income_compare':
            need(named(v,'resource')=='food','Wrong stability measure')
            return COMPARE[v[-1].operator](self.food_income,self.number(named(v,'value')))
        if k=='is_difficulty': return COMPARE[row.operator](5,int(v))
        if k=='fleet_power':
            need(v=='0' and row.operator=='>','Unexpected strength read')
            return True
        if k=='sh_trend_fresh':
            return self.fresh and named(v,'INTEL')=='relative_fleet'
        if k=='can_buy_on_market': return subst(v,env) not in self.closed
        if k in ('used_naval_capacity_percent','max_naval_capacity'):
            return COMPARE[row.operator](D('0.6') if k.startswith('used') else self.cap,self.number(v))
        if k in ('check_variable','check_variable_arithmetic'):
            x = self.number(subst(v[0][1],env))
            for action,term,_ in v[1:-1]:
                need(action=='subtract','Unsupported arithmetic')
                x -= self.number(subst(term,env))
            return COMPARE[v[-1].operator](x,self.number(subst(v[-1][1],env)))
        need(k in self.facts and v in ('yes','no','prev','from'),f'Unknown test {k} at {at}')
        return self.facts[k]==(v!='no')

    def run(self,rows,env=None):
        taken = False
        env = env or {}
        for k,v,at in rows:
            if k in ('if','else_if','else'):
                if k=='if': taken=False
                if not taken and all(self.test(row,env) for row in named(v,'limit',[])):
                    self.run(v,env)
                    taken=True
                continue
            if k=='limit': continue
            if k=='log':
                self.records.append(v)
                continue
            if k=='clear_variable':
                self.vars.pop(v,None)
                continue
            if k=='remove_country_flag':
                self.flags.pop(v.replace('@from','@prev'),None)
                continue
            args={key:subst(val,env) for key,val,_ in v}
            if k=='inline_script': self.run(self.inline[args['script']],args)
            elif k=='export_resource_stockpile_to_variable': self.vars[args['variable']]=self.bank[args['resource']]
            elif k=='set_timed_country_flag': self.flags[args['flag'].replace('@from','@prev')]=self.day+int(args['days'])
            elif k=='add_resource':
                self.bank[subst(v[0][0],env)] += self.number(args[v[0][0]])*self.number(args.get('mult','1'))
            elif k in ('set_variable','change_variable','multiply_variable','subtract_variable'):
                var,val=args['which'],self.number(args['value'])
                if k=='set_variable': self.vars[var]=val
                elif k=='change_variable': self.vars[var]+=val
                elif k=='subtract_variable': self.vars[var]-=val
                else: self.vars[var]*=val
            else: raise ValueError(f'Unknown effect {k} at {at}')

    day = 0

    def ready(self):
        return all(self.test(row,{}) for row in self.rules['sh166_ready'])

    def slot(self,day,*,upstream=False,fresh=True,closed=(),price='5.2',already=0,mineral_price='1.3',strength=0):
        self.strength=strength
        self.day,self.records,self.fresh,self.closed=day,[],fresh,closed
        self.facts['stellarai_opportunity_ready']=upstream
        self.prices=dict(alloys=D(price),minerals=D(mineral_price),food=D('1.3'))
        self.vars={'stellarai_market_purchase_count':already,'stellarai_market_strategic_done':0}
        for g in MATERIALS:
            for mark in ('bought','sold'): self.vars['stellarai_market_'+mark+'_'+g]=0
        before = self.bank.copy()
        self.run(self.body)
        need(not any(v.startswith('sh142_') for v in self.vars),'Stale authorization')
        lots = [(g,self.bank[g]-before[g]) for g in MATERIALS if self.bank[g]!=before[g]]
        paid = before['trade']-self.bank['trade']
        need(len(lots)<=1 and self.vars['stellarai_market_purchase_count']==already+len(lots)
             and self.vars['stellarai_market_strategic_done']==len(lots)
             and paid==sum(self.prices[g]*n for g,n in lots),'Unbalanced payments')
        need(self.records==([] if upstream or not lots else ['reason_intel','paid_'+lots[0][0]]),
             'Unexpected attribution '+str(self.records))
        return sum(n for g,n in lots)


def mixed(p,old=False):
    def case(food=950, ore=675, income=0, navy='fauna', **options):
        s = Market(p)
        s.facts.update(uses_fauna_ship_sizes=navy=='fauna',country_uses_bio_ships=navy in ('bio','hybrid'))
        s.crisis = navy in ('hybrid','mineral')
        s.bank.update(food=food,minerals=ore)
        s.food_income = income
        amount = s.slot(20,**options)
        kind = (s.records[-1].split('_')[-1] if s.records else None)
        return amount, kind, tuple(s.bank.values())

    count = 0
    for navy in ('fauna','hybrid'):
        for food in (899,900,950,974,975,976,1000):
            for ore in (650,651,675,800,801,850,899,900):
                for income in (-1,0,1):
                    n,kind,_ = case(food,ore,income,navy)
                    changed = not old and food>=900 and ore<900 and food-ore>=100 and income>=0
                    if ore<=650:
                        want = (0,None)
                    elif changed or food>975:
                        want = (100,'minerals')
                    else:
                        want = (100 if food<=900 else 50 if food<=950 else 25,'food')
                    need((n,kind)==want, str((navy,food,ore,income,n,kind,want)))
                    count+=1
        for opts in (dict(closed=('minerals',)),dict(mineral_price='3.00')):
            need(case(navy=navy,**opts)[:2]==(50,'food'),'Mineral refusal blocked food')
        need(case(navy=navy,closed=('food','minerals'))[:2]==(0,None),'Both markets closed')
        need(case(navy=navy,upstream=True)==(50,None,(300,1000,675,D('9935'))),'Upstream override')
        need(case(navy=navy,fresh=False)[:2]==(0,None),'Stale signal')
    need(case(navy='bio')[:2]==(50,'food') and case(navy='mineral')[:2]==(100,'minerals'),
         'Single input suppressed')
    print('Old' if old else 'New',count,'dual-input slots. 950 food / 675 minerals ->',case())


def main():
    parser=ArgumentParser(description=__doc__)
    parser.add_argument('player',type=Path)
    parser.add_argument('--before',type=Path)
    args=parser.parse_args()
    p=load(args.player)
    if args.before:
        mixed(load(args.before),old=True)
    mixed(p)
    for cap,goal,batch in ((199,500,100),(200,1500,250),(799,1500,250),(800,3000,500)):
        for gap in (-1,0,1,24,25,49,50,99,100,250,500):
            sim=Market(p,goal-gap,cap,50000)
            n=sim.slot(20)
            want=max(x for x in (0,25,50,100,250,500) if x<=min(batch,max(gap,0)))
            need(n==want and (n>0)==('sh142_supply_rest' in sim.flags),'Wrong gap or cooldown')
            if gap<=batch and gap==want:
                need(not sim.slot(200),'Charged at full stock')
    s=Market(p)
    need(not s.ready() and s.slot(20)==100 and s.ready(),'Review opening material threshold')
    need([s.slot(d) for d in (50,80,110,140,170,200,230)]==[0,0,0,0,0,100,0],
         'Unexpected double fill')
    need(s.bank['trade']==8960 and s.bank['alloys']==500,'Wrong full reserve')
    print('Offline intelligence, 300 -> 400 day 20 -> 500 day 200, paid 1040. At target no charge.')
    s=Market(p)
    need(s.slot(20)==100 and s.slot(50,upstream=True)==100 and s.flags['sh142_supply_rest']==200
         and not s.slot(200),'Upstream did not retain its own slot')
    for args in (dict(fresh=False),dict(closed=['alloys']),dict(price='10.41'),dict(already=3)):
        s=Market(p)
        need(not s.slot(20,**args) and 'sh142_supply_rest' not in s.flags,'Charge without grounds')
    s=Market(p)
    need(not s.slot(240) and s.slot(270,upstream=True)==100,'Expired assessment or independent purchase')
    s=Market(p)
    need(s.slot(20)==100 and not s.slot(200,fresh=False),'Old intel overcame a lost comparison')
    for status in ('has_truce','has_defensive_pact','has_non_aggression_pact',
                   'has_commercial_pact','is_in_federation_with'):
        s=Market(p)
        need(s.slot(20)==100,'Initial purchase not observed')
        s.facts[status]=True
        need(not s.slot(200),'Bilateral change ignored '+status)
    for tier in (-1,0,1):
        s=Market(p)
        need(s.slot(20)==100 and s.slot(200,strength=tier)==(100 if tier<=0 else 0),
             'Market ignored the current fleet comparison')
    s=Market(p,trade=1519)
    need(not s.slot(20) and not s.slot(50,upstream=True),'Exceeded 25% of the trade surplus')
    s=Market(p,trade=1520)
    need(s.slot(20)==25 and s.bank['trade']==1390,'Smallest affordable lot lost')
    s=Market(p,400)
    need(s.slot(20)==100 and not s.slot(200),'Second charge without gap')
    s=Market(p,400)
    need(s.slot(20)==100,'No first charge')
    s.cap=200
    need(s.slot(200)==250,'Changed capacity not considered')
    print('Four size boundaries, 25 minimum, 180-day Sihai rest, 240-day permission, upstream precedence OK.')


if __name__=='__main__':
    main()
