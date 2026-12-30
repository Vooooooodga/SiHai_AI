"""Re-evaluate the player's price, proposal and requested influence on one idle network.
The budget is shared. Its desired amount is not a receipt or a grant.
"""
from argparse import ArgumentParser
from decimal import Decimal as D, ROUND_CEILING
from itertools import product
from operator import ge, gt
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
from check_engine_scopes import named, statements
from prepare_dpe46 import need


def price_formula(mod):
    def rows(folder, stem):
        return {k:v for k,v,_ in statements(mod/'common'/folder, stem+'.txt')}
    estimate = rows('script_values','sihai_forecast').get('sh274_inquiry_price')
    reserve = rows('ai_budget','sihai_funding')['sihai_inquiry_reserve']

    def price(cost):
        value = D(0)
        for k,v,_ in estimate or ():
            if k == 'base':
                value = D(v)
            elif k == 'complex_trigger_modifier':
                need(named(v,'trigger')=='check_modifier_value' and named(v,'mode')=='add'
                     and named(named(v,'parameters'),'modifier')=='operations_cost_mult', 'Price input')
                value += D(str(cost))
            elif k == 'min':
                value = max(value,D(v))
            elif k == 'mult':
                value *= D(v)
            elif k == 'ceiling' and v == 'yes':
                value = value.to_integral_value(rounding=ROUND_CEILING)
            else:
                raise ValueError('Unknown price step '+k)
        return value

    def ask(cost):
        result=[]
        for key in ('desired_min','desired_max'):
            value=0
            for k,v,_ in named(reserve,key):
                if k=='base':
                    value=int(v)
                    continue
                need(k=='modifier' and len(v)==2,'Unexpected request')
                check=named(v,'check_modifier_value')
                test,=[row for row in check if row[0]=='value']
                need(test.operator=='>' and named(check,'modifier')=='operations_cost_mult','Surcharge input')
                if D(str(cost)) > D(test[1]):
                    value+=int(named(v,'add'))
            result.append(value)
        return tuple(result)

    def margin(rows,months,stock,income,cost):
        # Evaluate the two arithmetic comparisons from the actual scripted trigger.
        def test(row):
            k,v,_=row
            if k=='OR':
                return any(test(r) for r in v)
            if k=='AND':
                return all(test(r) for r in v)
            if k=='check_modifier_value':
                cmp,=[op for op in v if op[0]=='value']
                need(cmp.operator=='<=' and named(v,'modifier')=='operations_cost_mult','Wrong cost gate')
                return D(str(cost)) <= D(cmp[1])
            need(k=='check_variable_arithmetic' and len(v)==3,'Unknown recovery gate')
            first,operation,cmp=v
            need(first[0]=='which' and cmp[0]=='value' and cmp[1]=='value:sh274_inquiry_price','Unexpected estimate')
            current=D(str({'value:sh_stock46|GOOD|influence|':stock,'value:sh_net46|GOOD|influence|':income}[first[1]]))
            if operation[0]=='subtract':
                current-=D(operation[1])
            else:
                need(operation[0]=='multiply' and operation[1]=='$MONTHS$','Wrong horizon')
                current*=D(months)
            return {'>':gt,'>=':ge}[cmp.operator](current,price(cost))
        return all(test(r) for r in rows)

    return price,ask,margin


def check(mod,before=None):
    from check_espionage265 import replay
    quote,ask,_=price_formula(mod)
    vote=replay(mod)
    if before:
        older=replay(before)
        need(price_formula(before)[1](.25)==(20,20),'Review old nominal request')
        case=dict(questions='t',miss='t',cost=.25,stock=205,income=5)
        need(older(**case)[:2]==(70,52.5) and vote(**case)[:2]==(10,0),'Underfunded retry still promoted')
        need(vote(**dict(case,stock=206))[:2]==(70,52.5),'Funded retry lost')
    count=0
    for pct in (-25,0,1,5,6,10,11,15,16,20,21,25):
        cost=D(pct)/100
        bill=20+(max(0,pct)+4)//5
        need(quote(cost)==bill and ask(cost)==(bill,bill),'Request and fee diverged at '+str(cost))
        for topic,stock,income in product(('t','ft'),(180+bill,181+bill,250,251),
                         (D('2.99'),3,D('3.5'),D('3.571'),D('3.572'),4,D('4.2'),D('4.999'),5)):
            months=7 if topic=='ft' else 5
            expected=stock>250 or (stock-bill>180 and income*months>=bill and income>=(3 if months==7 else 4))
            actual=vote(questions=topic,stock=stock,income=income,cost=cost)[4]
            need(actual==expected,'Recovery mismatch '+str((cost,topic,stock,income,actual)))
            count+=1
    print(count,'cases. A 25% surcharge requests 25, requires >205 stock and 5 income (single) or 3.572 (dual) below the waiver.')


if __name__=='__main__':
    p=ArgumentParser(description=__doc__)
    p.add_argument('mods',type=Path,nargs='+')
    p.add_argument('--before',type=Path)
    args=p.parse_args()
    for mod in args.mods:
        check(mod,args.before)
