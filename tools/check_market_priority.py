"""Replay one domestic quote through the generated Stellar basic purchase routines.

python3 -IB tools/check_market_priority.py GENERATED_MOD [--preview STELLAR]
Preview replaces just the market fragment in memory for a pre-build check.
Stocks, monthly losses, legal access and market quotes are controlled inputs.
Start after earlier sales and rare purchases. No engine execution or claim of
real transactions. Unsupported instructions in the exercised paths fail.
"""
import argparse
from decimal import Decimal as D
import operator
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
from check_engine_scopes import check_market_order, named, statements, subst
from check_loading import TEXT
from prepare_dpe46 import need
from prepare_market133 import BUY, GOODS, MARKET, prepare
from market_receipt248 import instrument


def check(mod, preview=None, observe=False):
    root = mod/'common'
    def definitions(folder, *names):
        return {k:v for name in names for k,v,_ in statements(root/folder, name+'.txt')}
    triggers = definitions('scripted_triggers', 'sihai', 'sihai_market', 'sihai_minerals', 'sihai_strategy',
                           'sihai_plan', 'sihai_quotes', 'stellarai_reactive_triggers')
    effects = definitions('scripted_effects', 'sihai_strategy', 'sihai_quotes', 'sihai_plan')
    review, = [v for k,v,_ in statements(mod/'events','sihai_strategy.txt')
               if k=='country_event' and named(v,'id')=='sihaiwater.166']
    src = prepare(preview) if preview else (mod/MARKET).read_text(encoding='utf-8-sig')
    if observe:
        src = instrument(src)
    watching = 'SIHAI248 BUY ' in src
    if watching:
        receipts = [s for s in src.splitlines() if 'SIHAI248 BUY ' in s]
        need(len(receipts)==5 and all(r' / \\[Root.GetName]"' in s for s in receipts),
             'Malformed domestic receipt subject')
    # The normal parser hides all strings. Keep the upstream quoted inline script.
    clean = TEXT.sub(lambda m: ' ' if m[0].startswith('#') else
                     m[0].split()[3] if m[0].startswith('"SIHAI248 BUY ') else
                     m[0][1:-1] if m[0].startswith('"stellarai/') else 'Q',src)
    effects.update({k:v for k,v,_ in statements(mod,MARKET,extract=lambda _: clean)})
    constants = definitions('scripted_variables', 'stellarai_vars_market', 'stellarai_vars_economy')
    scripts = {f'stellarai/market_{name}':list(statements(root/'inline_scripts/stellarai','market_'+name+'.txt'))
               for name in ('marks_reset','level','runout_level','buy_need','buy_need_lot',
                            'buy_by_war_state','buy_shortage','vital_rescue_buy','energy_rescue_buy')}
    cover = effects[BUY]
    check_market_order(cover)
    start, = [i for i,row in enumerate(cover) if row[0]=='set_variable' and
              named(row[1],'which')=='stellarai_market_purchase_count']
    end, = [i for i,row in enumerate(cover) if row[0]=='sh_tight140_consume']
    # Only the initialized variables used for purchasing the four basic goods.
    levels = [row for row in effects['stellarai_market_begin'] if row[0]=='inline_script'
              and isinstance(row[1],list) and named(row[1],'RESOURCE') in GOODS and
              named(row[1],'script') in scripts]
    compare = {'>':operator.gt, '<':operator.lt, '=':operator.eq, '>=':operator.ge, '<=':operator.le}

    def replay(*, permit=True, elapsed=30, changed=None, remove=(), add=(),
               price=260, blocked=False, sold=False, war=False, urgent=False, omit=None):
        # Mild mineral shortfall (20 months). Food lasts six months, goods 1.5.
        stock = dict(food=600, consumer_goods=60, minerals=600, energy=900, trade=515)
        income = dict(food=-100, consumer_goods=-40, minerals=-30, energy=10)
        unit = dict(food=D('1.3'), consumer_goods=D('2.6'), minerals=D('1.3'), energy=D('1.3'))
        flags = dict.fromkeys(('sh_start','sh_campaign_028','sh_mode30_valid'),360)
        if not permit:
            flags['sh_supplier_rest'] = 330
        facts = dict(is_same_value='root',has_global_flag='sh_runtime40_ready',
                     is_at_war='no', is_nomadic='no', is_multiplayer='no', is_ai='yes',
                     country_uses_consumer_goods='yes', country_uses_food='yes',
                     is_country_type='default', stellarai_managed_empire='yes',
                     has_actual_deficit='no', is_gestalt='no', is_wilderness_empire='no',
                     sh_special_danger='no', sh_unmanaged36='no')
        variables = dict(sh_mode30=D(3),stellarai_energy_critical_level=0)
        for good in GOODS:
            variables['stellarai_market_price_'+good] = 1
        order, trades, closed, delayed = [], [], set(), []
        witnesses = []
        def params(body,env):
            return {k:subst(v,env) for k,v,_ in body} if isinstance(body,list) else {}
        def num(x):
            if x.startswith('value:'):
                func,_,good,*args = x.split('|')
                if func=='value:sh_net46':
                    return income[good]
                if func=='value:sh_stock46':
                    return stock[good]
                if func=='value:stellarai_resource_expenses':
                    return D(150)
                need(func=='value:stellarai_market_buy_cost' and args[0]=='AMOUNT'
                     and args[2:]==['MARKUP','1',''], 'Unexpected market formula '+x)
                return unit[good]*D(args[1])
            if x.startswith('@'):
                return D(constants[x])
            return variables[x] if x in variables else D(x)

        def test(row,env):
            k,v,at = row
            if k in ('AND','OR','NOR','NAND','NOT'):
                checks = (test(rule,env) for rule in v)
                return all(checks)==(k=='AND') if k in ('AND','NAND') else any(checks)==(k=='OR')
            if k=='is_difficulty':
                return compare[row.operator](5,int(v))
            need(row.operator=='=', str(at))
            if k in facts:
                return facts[k]==(v if isinstance(v,str) else 'yes')
            if k=='has_country_flag':
                return subst(v,env) in flags
            if k=='is_variable_set':
                return subst(v,env) in variables
            if k=='can_buy_on_market':
                return subst(v,env) not in closed
            args = params(v,env)
            if k in ('resource_income_compare','resource_stockpile_compare','has_resource',
                     'market_resource_price','check_variable','check_variable_arithmetic'):
                if k.startswith('check_'):
                    lhs = num(args['which'])
                    for op,x,_ in v[1:-1]:
                        lhs = {'multiply':operator.mul,'add':operator.add,
                               'subtract':operator.sub}[op](lhs,num(subst(x,env)))
                elif k=='market_resource_price':
                    need(args['trade_type']=='market_buy','Wrong side')
                    lhs = unit[args['resource']]*num(args['amount'])
                elif k=='resource_income_compare':
                    lhs = income[args['resource']]
                else:
                    lhs = stock[args.get('resource',args.get('type'))]
                amount, = [t for t in v if t[0] in ('value','amount') and
                            (t[0]=='value' or k=='has_resource')]
                return compare[amount.operator](lhs,num(subst(amount[1],env))*num(args.get('mult','1')))
            return all(test(t,args) for t in triggers[k]) == (v!='no')

        def run(body,env=None):
            env = env or {}
            taken = False
            for k,v,at in body:
                if k=='log' and v in ('rescue','paid','unconfirmed'):
                    witnesses.append(v)
                if k in ('limit','log'):
                    continue
                if k in ('if','else_if','else'):
                    if k=='if':
                        taken = False
                    if not taken and all(test(rule,env) for rule in named(v,'limit',[])):
                        run(v,env)
                        taken = True
                    continue
                args = params(v,env)
                if k=='country_event':
                    delayed.append((args['id'],int(args['days'])))
                elif k=='set_timed_country_flag':
                    flags[args['flag']] = int(args['days'])
                elif k=='remove_country_flag':
                    flags.pop(v,None)
                elif k=='inline_script':
                    run(scripts[args.get('script',v)],args)
                elif k=='clear_variable':
                    variables.pop(subst(v,env),None)
                elif k in ('set_variable','change_variable','multiply_variable'):
                    key, val = args['which'], num(args['value'])
                    variables[key] = val if k=='set_variable' else (
                        variables[key]+val if k=='change_variable' else variables[key]*val)
                elif k in ('export_resource_income_to_variable','export_resource_stockpile_to_variable'):
                    variables[args['variable']] = (income if 'income' in k else stock)[args['resource']]
                elif k=='add_resource':
                    item = subst(v[0][0],env)
                    amount = num(args[v[0][0]])*num(args.get('mult','1'))
                    if item != omit:
                        stock[item] += amount
                    trades.append((item,amount))
                else:
                    if k.startswith('sh133_market_'):
                        order.append(k.removeprefix('sh133_market_'))
                    run(effects[k],args)

        # Start with an admitted focus, two months of losses before .166.
        # The later price and market snapshots are independently controlled.
        current = stock.copy()
        for good in GOODS:
            stock[good] -= 2*income[good]
        need(all(test(t,{'GOOD':'consumer_goods'}) for t in triggers['sh_first46']),
             'Consumer goods could not have been the initial focus')
        run(effects['sh_focus34_set_consumer_goods'])
        run(effects['sh_watch_shortfall'])
        need(delayed==[('sihaiwater.166',65)],'Unexpected review schedule')
        flags = {k:n-65 for k,n in flags.items() if n>65}
        stock.update(current)
        need(all(test(t,{}) for t in named(review,'trigger')),'Review was ineligible')
        run(named(review,'immediate'))
        need(('sh_supplier_spot' in flags)==permit,'Wrong domestic decision')
        flags = {k:n-elapsed for k,n in flags.items() if n>elapsed and k not in remove}
        flags.update(dict.fromkeys(add,30))
        stock.update(changed or {})
        unit['consumer_goods'] = D(price)/100
        if blocked:
            closed.add('consumer_goods')
        if urgent:
            stock['energy'], income['energy'], variables['stellarai_energy_critical_level'] = 20,-30,90
        run(levels)
        if sold:
            variables['stellarai_market_sold_consumer_goods'] = 1
        if war:
            # Only check authorization. The upstream war purchase tree is out of scope.
            facts['is_at_war'] = 'yes'
            return all(test(t,{}) for t in named(cover[end-2][1],'limit'))
        run(cover[start:end])
        if watching:
            need(not any(k.startswith('sh248_obs_') for k in variables),'Purchase probe leaked')
            expected = (['unconfirmed' if omit else 'rescue'] if order[0]=='consumer_goods' else [])
            need(witnesses==expected, 'Unexpected receipts '+str((witnesses,expected,order)))
        need(sorted(order)==sorted(GOODS),'Missing or repeated purchase routine')
        need(stock['trade']>=0 and variables['stellarai_market_purchase_count']*2==len(trades),
             'Invalid purchase count or trade balance')
        return tuple(order), trades, stock['trade']

    normal = replay(permit=False)
    urgent = replay()
    need(normal==(GOODS,[('trade',-260),('food',200),('trade',-130),('consumer_goods',50)],125),
         'Review upstream order or lot pricing '+str(normal))
    need(urgent==(('consumer_goods','food','energy','minerals'),
                  [('trade',-260),('consumer_goods',100)],255),
         'The named urgent quote did not change spending '+str(urgent))
    need(replay(elapsed=74)==urgent and replay(elapsed=75)==normal,'Spot expiry')
    need(replay(changed={'consumer_goods':80})==urgent,'Two-month boundary')
    for case in (dict(changed={'consumer_goods':81}),dict(changed={'food':300}),
                 dict(changed={'minerals':60}),dict(changed={'trade':350}),
                 dict(changed={'consumer_goods':500}),dict(urgent=True),
                 dict(add=['sh_supplier_signal']),dict(add=['sh_seek_power']),
                 dict(add=['sh_make_minerals']),dict(add=['sh_quote28_fallback']),
                 dict(remove=['sh_make_consumer_goods']),dict(remove=['sh_supplier_spot']),
                 dict(remove=['sh_campaign_028']),dict(price=285),dict(blocked=True),dict(sold=True)):
        expected = replay(permit=False,**case)
        need(replay(**case)==expected and expected[0]==GOODS,'Unexpected priority '+str(case))
    need(not replay(war=True),'War admitted a peacetime quote')
    if watching:
        for missing in ('trade','consumer_goods'):
            replay(omit=missing)
        print('Both stock movements required. Purchase evidence cleared after the call.')
    print('Offline, 515 trade: ordinary 200 food + 50 goods (125 left); valid urgent quote 100 goods (255 left).')
    print('Expiry, cancellation, critical competing needs, market and role restrictions preserved upstream order.')


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('mod',type=Path)
    parser.add_argument('--preview',type=Path)
    parser.add_argument('--observe',action='store_true')
    options=parser.parse_args()
    check(options.mod,options.preview,options.observe)
