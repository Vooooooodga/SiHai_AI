"""Replay two monthly purchasing windows and the buyer's intervening review.

python3 -IB tools/check_offer288.py PLAYER [--before OLD_PLAYER]
python3 -IB tools/check_offer288.py OLD_PLAYER --preview

Only the buyer's net flow and one later mineral expense are controlled.
Use both actual purchase calls. Stop any search before selecting a supplier.
"""
from argparse import ArgumentParser
from inspect import getclosurevars
from pathlib import Path
import sys
from unittest.mock import patch

sys.path.insert(0,str(Path(__file__).resolve().parent))
from check_engine_scopes import DEFAULT, named, statements
from check_market_priority import GOODS, check
from prepare_dpe46 import need

RULE = 'common/scripted_triggers/sihai_market.txt'


def exercise(replay,slots,effects,watching,old):
    need(not watching and slots==list(range(2,27,3)), 'Check the nine player market slots')
    ctx = getclosurevars(replay).nonlocals
    inquiry = ctx['inquiry']
    market = ctx['cover'][ctx['start']:ctx['end']+1]
    plain = (GOODS, [('trade',-260),('food',200)],255)
    earlier = (('minerals','food','consumer_goods','energy'),
               [('trade',-130),('minerals',100),('trade',-130),('food',100)],255)

    for day in slots:
        def run(stock=270, net=-22, busy=False, war=False, subject=False, bank=260, spend=True):
            keep = (not (war or subject) and bank>=125 and net < -1 and (old or stock+12*net<=0))
            search = not (keep or war or subject or busy) and net < -1

            def buyer(flags,facts,income,execute,test):
                state = getclosurevars(execute).nonlocals
                balance = getclosurevars(test).nonlocals['stock']
                balance.update(minerals=300,food=600,consumer_goods=600,trade=515)
                income.update(minerals=-30,consumer_goods=0,trade=bank)
                flags.update(sh_short=44,sh_confirmed_short=44)
                execute([inquiry])
                need(flags.get('sh_quote_wait')==55 and flags.get('sh_quote_lock')==360,
                     'Initial short-run quote missing')

                def advance(days):
                    for flag,left in list(flags.items()):
                        if left<=days: del flags[flag]
                        else: flags[flag]=left-days
                advance(day)
                execute(ctx['levels'])
                execute(market)
                need((tuple(state['order']),state['trades'],balance['trade'])==plain,
                     'First purchase must leave the quote unfilled')
                state['order'].clear()
                state['trades'].clear()

                advance(30-day)
                for good in balance:
                    balance[good]+=income[good]
                need(balance['minerals']==270 and balance['food']==700,'Unexpected first settlement')
                balance['minerals']=stock
                income['minerals']=net
                if busy: flags['sh_probe']=71
                if war: facts['is_at_war']='yes'
                if subject: facts['is_subject']='yes'
                execute(effects['sh_review_quote'])
                if net < -1:
                    flags.update(sh_short=44,sh_confirmed_short=44)
                    execute([inquiry])
                case = tuple(flags.get(name) for name in ('sh_quote_wait','sh_quote_case','sh_quote_lock'))
                need(case==((25,70,330) if keep else (None,None,330)),f'Review at {stock}/{net}: {case}')
                need(state['approaches']==([120] if search else []) and 'sh_out' not in flags,
                     'Search suppressed, repeated, or treated as dispatch')
                if busy:
                    need(flags['sh_probe']==71,'Search cooldown changed')
                # A later expense can make the original commodity urgent again.
                # Restore eligibility after the intervention, not the old quote.
                if spend: balance['minerals']=260
                income['minerals']=-22
                facts.update(is_at_war='no',is_subject='no')
            return replay(elapsed=day, supplier=buyer, lead='stop_after_search')

        valid = earlier if day<25 else plain
        need(run(stock=264)==valid,'Exactly 12 months should keep the original expiry')
        for stock in (265,270):
            need(run(stock)==(valid if old else plain),'Invalidated quote regained priority')
        need(run(busy=True)==(valid if old else plain),'Quiet search granted a new quote')
        need(run(spend=False)==plain,'Long supply reprioritized')
        for case in (dict(war=True),dict(subject=True),dict(net=0)):
            need(run(**case)==plain,'Interrupted quote revived')
        need(run(bank=124)==(GOODS,[],379),'Unaffordable purchase')
    print('offer288', 'before' if old else 'current', '9 slots. Stock 270, net -22, then expense 10.',
          'Before day 25:',(earlier if old else plain)[1], 'At 264 the original quote still holds. Offline.')


def run(mod,old=False):
    pulse, = [named(v,'immediate') for k,v,_ in statements(mod/'events','sihai.txt')
              if k=='country_event' and named(v,'id')=='sihaiwater.6']
    review, = [i for i,(k,v,_) in enumerate(pulse) if k=='else_if' and named(v,'sh_review_quote')=='yes']
    issue, = [i for i,(k,v,_) in enumerate(pulse) if k=='if' and any(
        a=='if' and named(b,'sh_consider_supply')=='yes' for a,b,_ in v)]
    need(review<issue,'The monthly review no longer precedes the next inquiry')
    check(mod,supplier_cases=lambda *args:exercise(*args,old))


if __name__=='__main__':
    p=ArgumentParser(description=__doc__)
    p.add_argument('mod',type=Path)
    group=p.add_mutually_exclusive_group()
    group.add_argument('--before',type=Path)
    group.add_argument('--preview',action='store_true')
    args=p.parse_args()
    if args.preview:
        run(args.mod,True)
        read=Path.read_text
        with patch.object(Path,'read_text',lambda path,*a,**kw:
                          read(DEFAULT/RULE if path==args.mod/RULE else path,*a,**kw)):
            run(args.mod)
    else:
        if args.before: run(args.before,True)
        run(args.mod)
