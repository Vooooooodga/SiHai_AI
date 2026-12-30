"""Audit the installed profile's monthly worker and replay a paid ore decision.

python3 -IB tools/check_purchase282.py NEW_MOD [--before OLD_MOD]
python3 -IB tools/check_purchase282.py OLD_MOD --preview

The balance at the start of purchases is controlled after earlier sales.
Replay the real rare-resource rescue and regular monthly purchasing scripts.
No assumption about native AI orders, future deliveries or actual game RNG.
"""
from argparse import ArgumentParser
from decimal import Decimal as D
from inspect import getclosurevars
from pathlib import Path
from unittest.mock import patch
import sys

sys.path.insert(0,str(Path(__file__).resolve().parent))
from check_engine_scopes import DEFAULT, named, statements
from check_market_priority import check, GOODS
from check_quote265 import Buyer
from prepare_dpe46 import block, compact, need, read
from prepare_market133 import BUY, MARKET


def dispatch(mod, old):
    def rule(file,name):
        return compact(block(read(mod,'common/'+file+'.txt'),name))
    need('stellarai_commitment.898' in rule('on_actions/stellarai_commitment_on_actions','on_monthly_pulse'),
         'Missing monthly dispatch')
    events={named(v,'id'):v for k,v,_ in statements(mod/'events','111_stellarai_commitment_events.txt')
            if k in ('event','country_event')}
    def immediate(i): return named(events['stellarai_commitment.'+str(i)],'immediate')
    country=named(immediate(898),'every_country')
    need(any(named(event,'id')=='stellarai_commitment.904'
             for key,outer,_ in country if key=='if'
             for subkey,inner,_ in outer if subkey=='if'
             for action,event,_ in inner if action=='country_event'),
         'Missing country adapter')
    need(named(immediate(904),'stellarai_queue_monthly_planning')=='yes','Missing slot')
    slot=compact(read(mod,'common/inline_scripts/stellarai/planning_slot_arm.txt'))
    queue=compact(read(mod,'common/inline_scripts/stellarai/queue_planning_slot.txt'))
    need('script=stellarai/queue_planning_slotRESEARCH_DELAY=$DELAY$' in slot
         and 'which=stellarai_research_due_dayvalue=$RESEARCH_DELAY$' in queue
         and 'country_event={id=stellarai_commitment.906days=$RESEARCH_DELAY$}' in queue,
         'Planning and delivery delays diverged')
    due=named(named(immediate(906),'if'),'if')
    need(named(due,'clear_variable')=='stellarai_research_due_day' and
         [k for k,_,_ in named(due,'if')][-2:]==['stellarai_run_monthly_aid','stellarai_run_monthly_market'],
         'Review worker order')
    need(rule('scripted_effects/111_stellarai_aid_effects','stellarai_run_monthly_aid')
         =='stellarai_run_monthly_aid={}','Review aid before market')
    entry=compact(block(read(mod,MARKET),'stellarai_run_monthly_market'))
    need(entry=='stellarai_run_monthly_market={' + ''.join('stellarai_market_'+s+'=yes'
        for s in ('begin','fund_needs','sell_surpluses','cover_deficits','refill_buffers','finish'))+'}',
        'Unexpected competing purchase')
    lot=compact(read(mod,'common/inline_scripts/stellarai/market_buy_need_lot.txt'))
    floor=next(v for k,v,_ in statements(mod/'common/scripted_variables','stellarai_vars_market.txt')
               if k=='@stellarai_market_need_trade_floor')
    need('PEACE_FLOOR=@stellarai_market_need_trade_floor' in lot and floor=='250' and
         'RESOURCE=mineralsB1=100B2=' in compact(block(read(mod,MARKET),'sh133_market_minerals')),
         'Review smallest paid mineral lot')
    if not old:
        need('trigger=market_resource_priceparameters={resource=mineralsamount=100trade_type=market_buy}mode=add'
             in rule('script_values/sihai_forecast','sh282_ore_cost'),'Quote differs from peer-free public lot')
        need('which=value:sh_stock46|GOOD|trade|subtract=value:sh282_ore_costvalue>='+floor
             in rule('scripted_triggers/sihai_market','sh282_payable_ore'),'Reserve mismatch')


def exercise(mod,replay,slots,effects,watching,old):
    need(not watching and slots==list(range(2,27,3)), 'Use the player profile and nine worker slots')
    rare=effects[BUY][:3]
    names=[named(v,'RESOURCE') for k,v,_ in rare if k=='inline_script' and
           named(v,'script')=='stellarai/market_buy_deficit']
    need(names==['volatile_motes','exotic_gases','rare_crystals'],'Review purchases before ordinary lots')
    begin=effects['stellarai_market_begin']
    resets=[row for row in begin if
            (row[0]=='inline_script' and named(row[1],'script')=='stellarai/market_marks_reset'
             and named(row[1],'RESOURCE') in names) or
            (row[0]=='set_variable' and named(row[1],'which')=='stellarai_market_purchase_count')]
    need(len(resets)==4,'Missing rare reset')
    buyer=Buyer(mod,monthly=True)
    def ask(trade,price=130,loss=33):
        buyer.start(300,-loss,level=5)
        buyer.trade,buyer.price=trade,price
        buyer.ask()
        return buyer.flags.copy()
    for price in (99,130,159):
        for slack in (-1,0,1):
            f=ask(250+price+slack,price)
            payable=old or slack>=0
            need(('sh_quote_wait' in f)==payable and ('sh_quote_lock' in f)==payable
                 and buyer.orders==int(not payable),'Unaffordable inquiry blocked or feasible lot lost')
    need('sh_quote_wait' not in ask(600,160),'Expensive quote admitted')
    need(('sh_inquiry28_urgent' in ask(305,loss=75))==old and buyer.orders==0,
         'Near depletion should not provoke a futile inquiry')
    need('sh_inquiry28_urgent' in ask(380,loss=75),'Affordable emergency rejected')

    def run(day,cash=515,at_buy=None,price=130,rescue=False,food=700):
        sent=ask(cash)
        def start(flags,facts,income,execute,test):
            scope=getclosurevars(execute).nonlocals
            inputs=getclosurevars(test).nonlocals
            stock,unit=inputs['stock'],inputs['unit']
            flags.update(sent)
            income.update(minerals=-33,consumer_goods=0)
            stock.update(minerals=300,consumer_goods=600,trade=cash if at_buy is None else at_buy,food=food)
            unit['minerals']=D(price)/100
            for good in names:
                stock[good]=0 if rescue and good=='rare_crystals' else 100
                income[good]=-1 if stock[good]==0 else 0
                unit[good]=D(13)
            facts['has_deficit']='none'
            scope['scripts']['stellarai/market_buy_deficit']=list(statements(
                mod/'common/inline_scripts/stellarai','market_buy_deficit.txt'))
            execute(resets)
            execute(rare)
            # The game resets the basic purchase counter after these payments.
            # Separate the checked receipt here, leaving the bank untouched.
            ledger=scope['trades']
            expected=[('trade',-130),('rare_crystals',10)] if rescue else []
            need(ledger==expected,'Rare purchase mismatch')
            ledger.clear()
        return replay(supplier=start,elapsed=day)

    ore=('minerals','food','consumer_goods','energy')
    for day in slots:
        need(run(day,cash=380)==(ore,[('trade',-130),('minerals',100)],250),'Exact floor lost')
        need(run(day,cash=510,rescue=True)==(ore,[('trade',-130),('minerals',100)],250),
             'Rare purchase or basic floor ignored')
        for case in (dict(cash=509,rescue=True),dict(at_buy=379),dict(cash=380,price=131)):
            result=run(day,**case)
            paid=[('trade',-130),('food',100)] if 'price' in case else []
            need(result[0]==(ore if old else GOODS) and result[1]==paid,
                 'Unpayable priority '+str((case,result)))
        gained=run(day,cash=305,at_buy=515)
        expected=(ore,[('trade',-130),('minerals',100),('trade',-130),('food',100)],255)
        if not old: expected=(GOODS,[('trade',-260),('food',200)],255)
        need(gained==expected,'A rejected offer revived after a balance change '+str(gained))
        need(run(day,food=300)[0]==GOODS,'Critical food displaced')
    print('purchase282','before' if old else 'current',len(slots),'slots. 305 at inquiry, 515 after sales:',gained,
          'rare first, live price, budget and food checks passed.')


def run(mod,old=False):
    dispatch(mod,old)
    check(mod,supplier_cases=lambda *args:exercise(mod,*args,old=old))


if __name__=='__main__':
    parser=ArgumentParser(description=__doc__)
    parser.add_argument('mod',type=Path)
    parser.add_argument('--before',type=Path)
    parser.add_argument('--preview',action='store_true')
    args=parser.parse_args()
    if args.before: run(args.before,True)
    if args.preview:
        run(args.mod,True)
        files={args.mod/p:DEFAULT/p for p in ('common/scripted_triggers/sihai_market.txt',
                                             'common/script_values/sihai_forecast.txt')}
        original=Path.read_text
        with patch.object(Path,'read_text',lambda p,*a,**kw:original(files.get(p,p),*a,**kw)):
            run(args.mod)
    else:
        run(args.mod)
