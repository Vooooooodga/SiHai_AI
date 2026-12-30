"""Replay the ordinary mineral lot between the .6 request and the .4 reply.

python3 -IB tools/check_trade286.py OBSERVER --player PLAYER [--preview] [--history game.log]

The flags come from the buyer's code with one legal supplier. The delay
and one month's net loss are controlled, not an observed seller response.
Use --preview to instrument a prior 274 observer in memory only.
"""
from argparse import ArgumentParser
from inspect import getclosurevars
from pathlib import Path
import re
import sys
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parent))
from check_market_priority import GOODS, check
from check_sources274 import Sources
from market_control274 import ordinary, report
from prepare_dpe46 import need
from prepare_market133 import MARKET
from review_decisions import read_campaign


def observe(src):
    # Keep the actual log operands in the offline evaluator. The generated
    # probe itself may neither write live flags nor add market calls.
    def capture(match):
        kind = match[1]
        keys = re.findall(r'\\\\\[This\.(\w+)\]',match[2])
        need(len(keys)==7 and match[2].endswith(r' / \\[Root.GetName]'), 'Malformed balance line')
        return (f'set_variable = {{ which = copy286_{kind} value = 1 }}\n' +
                '\n'.join(f'set_variable = {{ which = copy286_{i} value = {key} }}'
                          for i,key in enumerate(keys)))
    text,n = re.subn(r'log = "SIHAI286 ORE (asking|quote) ([^"]+)"',capture,src)
    need(n==4, 'Missing ordinary purchase observation')
    return text


def outcomes(mod, watching):
    buyer = Sources(mod)
    results = {}
    def compare(replay, slots, _, monitored):
        need(monitored==watching and slots==list(range(2,27,3)), 'Unexpected profile or timing')
        for day in slots:
            def run(stock=936, loss=22, cash=1600, food=1300, omit=None, bare=False):
                buyer.reset()
                buyer.flags.pop('sh_hint')
                buyer.stock, buyer.net, buyer.trade, buyer.level = stock, -loss, cash, 5
                if not bare:
                    buyer.ask()
                    if buyer.orders:
                        need(buyer.weight()==1 and buyer.flags['sh_wait@root']==45, 'Unexpected address')
                state = {}
                def start(flags,facts,income,execute,test):
                    state.update(getclosurevars(execute).nonlocals)
                    balance = getclosurevars(test).nonlocals['stock']
                    balance.update(food=food, consumer_goods=600, minerals=stock, trade=cash)
                    income.update(consumer_goods=0, minerals=-loss)
                    flags.update(buyer.flags)
                result = replay(elapsed=day, supplier=start, omit=omit)
                bank = state['variables']
                need(not any(k.startswith('sh286_') for k in bank), 'Scratch balances leaked')
                results[day,stock,loss,cash,food,omit,bare] = result
                if not watching or bare:
                    need(not any(k.startswith('copy286_') for k in bank),'Unrelated purchase attributed')
                else:
                    kind = 'asking' if buyer.orders else 'quote'
                    need(bank.get('copy286_'+kind)==1 and sum(k.startswith('copy286_') for k in bank)==8,
                         'Inconsistent source')
                    amounts = ' '.join(str(bank['copy286_'+str(i)]) for i in range(7))
                    line = f'SIHAI286 ORE {kind} {amounts} / A'
                    summary = report([(0, 'SIHAI248 MARKET ready'),(day, line)])
                    if omit:
                        need(len(summary)==1 and '未确认 1 次' in summary[0], 'One-sided payment counted')
                    elif result[1][-1][0]=='minerals':
                        need(len(summary)==2 and '实付 1 次' in summary[0] and '支出 130' in summary[1]
                             and ('撤回线' in summary[1])==(stock+100>=1000),'Wrong lot or receipt '+line)
                    else:
                        need(len(summary)==1 and '未买 1 次' in summary[0], 'Food counted as ore')
                if buyer.orders and not omit:
                    buyer.stock = stock + sum(v for k,v in result[1] if k=='minerals') - loss
                    buyer.trade = result[2]
                    buyer.answer()
                    need(buyer.rolls==int(buyer.stock<1000), 'Unexpected response eligibility')
                return result
            food_only = [('trade',-520), ('food',400)]
            both = food_only + [('trade',-130), ('minerals',100)]
            need(run()==run(bare=True)==run(stock=899)==(GOODS,both,950), 'Changed ordinary spending')
            need(run(food=600)==(GOODS,food_only,1080), 'Did not preserve food')
            need(run(cash=899)==(GOODS,food_only,379), 'Invaded the trade floor')
            need(run(stock=300, loss=33, food=600)==(GOODS,both,950), 'Local quote changed ordinary order')
            for missing in ('trade','minerals'):
                run(omit=missing)
    check(mod,supplier_cases=compare)
    return results


def samples():
    record = 'SIHAI286 ORE asking 1080 950 936 1036 1 2 1 / A'
    start = [(0,'SIHAI248 MARKET ready')]
    need('不归因' in report([(1,record)])[0], 'No start marker')
    for broken in (record.replace('1 2 1','1 3 1'), record.replace('1 2 1','1 2 0'),
                   record.replace('1 2 1','3 4 1'), record.replace('1036','936'),
                   record.replace('950','1080'),record.replace('936','[unknown]'),
                   record.replace(' / A',' / [Root.GetName]'), 'SIHAI286 ORE incomplete'):
        need('未确认 1 次' in report(start+[(1,broken)])[0], 'Invalid receipt '+broken)
    need('未确认 2 次' in report(start+[(1,record)]*2)[0], 'Ambiguous duplicate')


def main():
    parser = ArgumentParser(description=__doc__)
    parser.add_argument('observer',type=Path)
    parser.add_argument('--player',required=True,type=Path)
    parser.add_argument('--history',type=Path)
    parser.add_argument('--preview',action='store_true')
    args = parser.parse_args()
    samples()
    expected = outcomes(args.player,False)
    src = (args.observer/MARKET).read_text(encoding='utf-8-sig')
    text = observe(ordinary(src) if args.preview else src)
    read = Path.read_text
    with patch.object(Path,'read_text',lambda p,*a,**kw: text if p==args.observer/MARKET else read(p,*a,**kw)):
        need(outcomes(args.observer,True)==expected,'Observation changed market execution')
    print('Nine slots,',len(expected),'paired offline cases. Ordinary ore 936 -> 1036, next month 1014: withdraw.'
          ' With urgent food: no ore, answer eligible. No added purchases.')
    if args.history:
        _,rows,_ = read_campaign(args.history)
        print('Historical log:', *report(rows) or ['no observed ordinary ledger or pair'], sep='\n')


if __name__=='__main__':
    main()
