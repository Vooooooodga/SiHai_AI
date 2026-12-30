"""Replay .3 and monthly .6 screens and .4 pre-reply logic on buyer snapshots.

python3 -IB tools/check_quote265.py [GENERATED_MOD ...]
A legal contact and referral eligibility are fixtures. Stop at the seller's
weighted choice. No seller inventory, roll, payment or trade is simulated.
"""
import operator
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
from check_engine_scopes import DEFAULT, named, statements
from prepare_dpe46 import need

COMPARE = {'=':operator.eq, '<':operator.lt, '>':operator.gt, '>=':operator.ge, '<=':operator.le}


class Buyer:
    def __init__(self, mod, monthly=False):
        self.effects = {k:v for f in ('sihai','sihai_market','sihai_minerals','sihai_memory')
                        for k,v,_ in statements(mod/'common/scripted_effects', f+'.txt')}
        self.triggers = {k:v for f in ('sihai','sihai_market','sihai_source')
                         for k,v,_ in statements(mod/'common/scripted_triggers', f+'.txt')
                         if k in ('sh_can_ask','sh_ask29_inbox','sh_wait_possible','sh_need',
                                  'sh_deficit','sh282_payable_ore','sh_spot_first','sh_spot_terms','sh_inquiry28_liquid')}
        self.events = {named(v,'id'):v for k,v,_ in statements(mod/'events','sihai.txt')
                       if k=='country_event'}
        self.monthly = monthly
        if monthly:
            # Start once the monthly deficit pulse has recorded sh_short.
            self.check, = (item for k,v,_ in named(self.events['sihaiwater.6'],'immediate')
                           if k=='if' for item in v if item[0]=='if'
                           and named(item[1],'sh_consider_supply')=='yes')
        # Only the dispatch flags on the selected buyer are in the test.
        root = named(named(self.effects['sh_approach'],'random_relation'),'root')
        self.dispatch = [s for s in root if s[0]=='set_timed_country_flag']

    def start(self, stock=110, net=-10, *flags, level=4):
        self.stock,self.net,self.level = stock,net,level
        self.flags = {'sh_short':44,'sh_confirmed_short':90,'sh_queue':1,**dict.fromkeys(flags,90)}
        self.facts = dict(sh_active=True,sh_028_active=True,sh_speaker=True,sh_mode30_supply=True,
                          sh_special_danger=False,sh_committed_build=False,is_at_war=False,
                          sh_free=True,sh_early=False,sh_sensitive_link=False,sh_disputed=False,
                          is_hostile=False,has_rival=False,has_communications=True,
                          sh_valid_referrer=True,sh_valid_pick=True)
        self.variables,self.orders,self.rolls = {},0,0
        self.price,self.trade,self.direct,self.missing = 100,515,False,False

    def test(self, s):
        k,v,loc = s
        if k in ('OR','AND','NOT','NOR','from','root','any_relation'):
            hits = (self.test(item) for item in v)
            return any(hits)==(k=='OR') if k in ('OR','NOT','NOR') else all(hits)
        if k in self.triggers:
            return all(map(self.test,self.triggers[k]))==(v=='yes')
        if k=='has_country_flag': return v in self.flags
        if k=='has_global_flag': return v=='sh_runtime40_ready'
        if k=='is_variable_set': return v in self.variables
        if k=='is_difficulty': return COMPARE[s.operator](self.level,int(v))
        if k=='sh_due46':
            need(named(v,'GOOD')=='minerals','Unexpected early supply check')
            return self.net<0 and self.stock+self.net*int(named(v,'MONTHS'))<=0
        if k=='can_buy_on_market': return v=='minerals'
        if k=='check_variable_arithmetic':
            need(named(v,'which')=='value:sh_stock46|GOOD|trade|' and
                 named(v,'subtract')=='value:sh282_ore_cost','Unmodelled quote comparison')
            return COMPARE[v[-1].operator](self.trade-self.price,int(named(v,'value')))
        if k=='has_intel':
            need(named(v,'who')=='root' and named(v,'intel')=='resource_production','unexpected intel')
            return self.direct
        if k in ('has_resource','check_variable','resource_income_compare','has_monthly_income','market_resource_price'):
            field,op = v[0][1],v[-1]
            if k=='check_variable': current = self.variables[field]
            elif k=='has_resource': current = {'minerals':self.stock,'trade':self.trade,'energy':0}[field]
            elif k=='market_resource_price': current = self.price
            else: current = {'minerals':self.net,'trade':10,'energy':0}[field]
            return COMPARE[op.operator](current,int(op[1]))
        need(k in self.facts,'Unmodelled input '+k+' at '+str(loc))
        return self.facts[k]==(v!='no')

    def execute(self, body, seller=False):
        taken = False
        for k,v,loc in body:
            if k in ('if','else_if','else'):
                if k=='if': taken = False
                if not taken and all(map(self.test,named(v,'limit',[]))):
                    self.execute(v,seller)
                    taken = True
            elif k in ('limit','log'): pass
            elif k=='from' and seller: self.execute(v)
            elif k=='random_list' and seller:
                need([key for key,_,_ in v]==['55','40','5'],'seller weights changed')
                self.rolls += 1
            elif seller: raise ValueError('Unexpected seller effect '+k)
            elif k=='sh_approach':
                self.orders += 1
                self.execute(self.dispatch)
            elif k in self.effects: self.execute(self.effects[k])
            elif k=='set_timed_country_flag':
                self.flags[named(v,'flag').replace('@prev','@root')] = int(named(v,'days'))
            elif k=='remove_country_flag': self.flags.pop(v,None)
            elif k=='export_resource_stockpile_to_variable':
                self.variables[named(v,'variable')] = self.stock
            elif k=='export_trigger_value_to_variable':
                if not self.missing: self.variables[named(v,'variable')] = self.net
            elif k=='multiply_variable': self.variables[named(v,'which')] *= int(named(v,'value'))
            elif k=='change_variable': self.variables[named(v,'which')] += self.variables[named(v,'value')]
            elif k=='clear_variable': self.variables.pop(v)
            else: raise ValueError('Unmodelled action '+k+' at '+str(loc))

    def ask(self):
        event = self.events['sihaiwater.3']
        if self.monthly:
            self.flags.pop('sh_queue',None)
            self.execute([self.check])
        elif all(map(self.test,named(event,'trigger'))):
            self.execute(named(event,'immediate'))
        need(not self.variables,'Projection leaked')

    def answer(self):
        # .4 already passed sh_ready unless deliberately testing a stale address.
        self.flags = {k:d-30 for k,d in self.flags.items() if d>30}
        self.execute(named(self.events['sihaiwater.4'],'immediate'),seller=True)


def replay(mod, monthly=False):
    b = Buyer(mod,monthly)
    b.start(110,-10,'sh_hint')
    b.ask()
    need(b.flags.get('sh_inquiry28_pause')==28 and b.orders==0 and 'sh_hint' in b.flags and
         not set(b.flags)&{'sh_out','sh_pace','sh_probe','sh_quote_lock'},'>=100 floor not protected')
    b.start(111,-10)
    b.ask()
    need(b.orders==1 and b.flags.get('sh_probe')==120,'101 projected should permit one search')
    b.stock = 101
    b.answer()
    need(b.rolls==1 and b.flags['sh_wait@root']==15,'valid response suppressed')
    for action in ('balance','stock','mild','floor','alarm','intel','dispute','wrong'):
        b.start(111,-10)
        b.ask()
        if action=='balance': b.net = 0
        elif action=='stock': b.stock = 1000
        elif action=='mild': b.net = -1
        elif action=='floor': b.stock = 100
        elif action=='alarm': del b.flags['sh_short']
        elif action=='intel': b.direct = True
        elif action=='dispute': b.facts['sh_disputed'] = True
        else: b.flags['sh_wait@other'] = b.flags.pop('sh_wait@root')
        b.answer()
        need(b.orders==1 and b.rolls==0 and ('sh_asking' in b.flags)==(action=='wrong') and
             'sh_wait@root' not in b.flags and ('sh_wait@other' in b.flags)==(action=='wrong'), action)
        need((b.flags['sh_out'],b.flags['sh_pace'],b.flags['sh_probe'])==(330,60,90),'clocks reset')
        b.net,b.stock = -10,111
        b.flags['sh_queue'] = 1
        b.ask()
        need(b.orders==1,'repeat request after '+action)
    for hint in ('none','valid','invalid'):
        b.start(300,-30,*(['sh_hint'] if hint!='none' else []))
        b.facts['sh_valid_pick'] = hint=='valid'
        b.ask()
        need(b.orders==(hint=='valid') and ('sh_quote_wait' in b.flags)==(hint!='valid'),hint)
    for stock,level,flags,price,urgent in ((500,5,(),100,True),(500,5,('sh_loss',),100,False),
                                          (500,4,(),100,False),(200,4,(),100,True),
                                          (200,4,('sh_quote_lock',),100,False),(200,4,(),160,False)):
        b.start(stock,-100,*flags,level=level)
        b.price = price
        b.ask()
        need(('sh_inquiry28_urgent' in b.flags)==urgent and b.orders==(stock==500 and not urgent),
             'urgency changed '+str((stock,level,flags,price)))
    b.start()
    b.missing = True
    b.ask()
    need(b.orders==0 and b.flags.get('sh_inquiry28_pause')==28,'unreadable projection')
    b.start(level=2)
    b.ask()
    need(b.orders==1,'novice gate changed')
    print('quote265 OK',mod,'.6' if monthly else '.3',
          'floor 100/101, withdrawal, consent, referral, quote, 2/5 month urgency')


if __name__=='__main__':
    for root in (DEFAULT,*map(Path,sys.argv[1:])):
        replay(root)
        replay(root,monthly=True)
