"""Check effective country surcharges against actual nomination and grant gates.

python3 -IB tools/check_dispatch270.py GAME MOD [--before PRIOR_MOD]
The sampled modifiers are country inputs. No inference about engine spending.
"""
from argparse import ArgumentParser
from itertools import product
from pathlib import Path
import sys

sys.path.insert(0,str(Path(__file__).resolve().parent))
from check_engine_scopes import named, statements
from check_espionage265 import replay as menu
from check_influence268 import replay as funding
from prepare_dpe46 import need, read, compact


def check(game,mod,before):
    price,= [named(body,'resources') for k,body,_ in
            statements(mod/'common/espionage_operation_types','operations.txt')
            if k=='operation_gather_information']
    need((named(named(price,'cost'),'influence'),named(named(price,'upkeep'),'energy'))
         ==('20','4'),'Review base price')
    vanilla=compact(read(game,'common/script_values/00_script_values.txt'))
    need('scripted_modifier_mult_capped={base=1add=modifier:$MODIFIER$min=$CAP$}' in vanilla,
         'Review local percentage syntax')
    policy='common/policies/00_policies.txt'
    for root in (game,mod):
        text=compact(read(root,policy))
        need(text.count('operations_cost_mult=0.25operations_upkeep_mult=0.25')==2,
             'Review cooperative policy modifiers')
    run,_=funding(game,mod)
    grant=menu(mod)
    n=0
    for pct,upkeep,stock,rate in product((-25,0,5,10,15,20,25),(-25,0,25),range(19,27),(3,4,5)):
        quote=run(stock=stock,rate=rate,cost=pct/100,upkeep=upkeep/100,quote=True)
        expected=stock>=20+max(0,pct)//5 and rate>=4+(upkeep>0)
        need(quote==(expected,expected),f'{pct}/{upkeep} at {stock}/{rate}: {quote}')
        n+=1
    for pct,stock,income,topics in product((-25,0,5,10,15,20,25),range(200,207),(2,3,4,5),('f','t','ft')):
        for_budget=grant(topics,stock=stock,income=income,cost=pct/100)[4]
        bill=20+max(0,pct)//5
        expected=stock-bill>180 and income*(7 if topics=='ft' else 5)>=bill
        need(for_budget==expected,f'Budget {pct}% {stock} +{income}, {topics}: {for_budget}')
        n+=1
    if before:
        prior,_=funding(game,before,weight_only=True)
        old=menu(before)
        for stock,rate,expected in ((24,5,False),(25,4,False),(25,5,True)):
            case=dict(stock=stock,rate=rate,cost=.25,upkeep=.25,quote=True)
            need(prior(**case)==(True,True) and run(**case)==(expected,expected),'Probe boundary')
        for stock,income,topics,expected in ((205,5,'t',False),(206,4,'t',False),
                                            (206,5,'t',True),(206,3,'ft',False),(206,4,'ft',True)):
            case=dict(questions=topics,stock=stock,income=income,cost=.25)
            need(old(**case)[4] and grant(**case)[4]==expected,'Buffer or payback boundary')
    print(n,'controlled price checks. +25% requires 25/5 and >205 for the supplementary request.')


if __name__=='__main__':
    parser=ArgumentParser(description=__doc__)
    parser.add_argument('game',type=Path)
    parser.add_argument('mod',type=Path)
    parser.add_argument('--before',type=Path)
    args=parser.parse_args()
    check(args.game,args.mod,args.before)
