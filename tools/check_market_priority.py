"""Replay supply decisions through the generated Stellar basic purchase routines.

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
from market_receipt248 import instrument, mark_reprice


def check(mod, preview=None, observe=False, *, supplier_cases=None):
    root = mod/'common'
    def definitions(folder, *names):
        return {k:v for name in names for k,v,_ in statements(root/folder, name+'.txt')}
    triggers = definitions('scripted_triggers', 'sihai', 'sihai_market', 'sihai_minerals', 'sihai_orders', 'sihai_strategy',
                           'sihai_plan', 'sihai_quotes', 'sihai_prerequisites', 'stellarai_reactive_triggers')
    effects = definitions('scripted_effects', 'sihai_strategy', 'sihai_quotes', 'sihai_plan',
                          'sihai_market','sihai_minerals','sihai_projects','sihai_memory',
                          'sihai_reputation','sihai_peace','sihai_intelligence',
                          'sihai_estimate','sihai_arsenal')
    review, = [v for k,v,_ in statements(mod/'events','sihai_strategy.txt')
               if k=='country_event' and named(v,'id')=='sihaiwater.166']
    events = {named(v,'id'):named(v,'immediate') for k,v,_ in statements(mod/'events','sihai.txt')
              if k=='country_event'}
    monthly = events['sihaiwater.6']
    # The buyer is the first signatory in .2. Execute its actual bilateral
    # cancellations and economic shock, not the other signatory's actions.
    shock, = [row for row in events['sihaiwater.2']
              if row[0]=='if' and named(row[1],'sh_break_contact')]
    inquiry, = [rule for k,v,_ in monthly if k=='if'
                for rule in v if rule[0]=='if' and named(rule[1],'sh_consider_supply')=='yes']
    pivot, = [named(v,'immediate') for k,v,_ in statements(mod/'events','sihai_minerals.txt')
              if k=='country_event' and named(v,'id')=='sihaiwater.440']
    schedule = definitions('scripted_effects','stellarai_scheduling_effects')['stellarai_queue_monthly_planning']
    slots = [int(named(v,'DELAY')) for k,v,_ in schedule if k=='inline_script' and
             named(v,'script')=='stellarai/planning_slot_arm']
    need(slots and min(slots)>0,'Review monthly market timing')
    src = prepare(preview) if preview else (mod/MARKET).read_text(encoding='utf-8-sig')
    if observe:
        src = instrument(src)
        buyer=root/'scripted_effects/sihai_market.txt'
        sample=TEXT.sub(lambda m:' ' if m[0].startswith('#') else 'Q',mark_reprice(buyer.read_text()))
        effects.update({k:v for k,v,_ in statements(buyer.parent,buyer.name,extract=lambda _:sample)})
    watching = 'SIHAI248 BUY ' in src
    if watching:
        receipts = [s for s in src.splitlines() if 'SIHAI248 BUY ' in s]
        need(len(receipts)==(6 if 'SIHAI248 BUY consumer_goods verified ' in src else 5) and all(r' / \\[Root.GetName]"' in s for s in receipts),
             'Malformed domestic receipt subject')
    # The normal parser hides all strings. Keep the upstream quoted inline script.
    clean = TEXT.sub(lambda m: ' ' if m[0].startswith('#') else
                     'repaid' if m[0].startswith('"SIHAI291 ORE paid ') else
                     'search' if m[0].startswith('"SIHAI262 PAID search ') else
                     'refusal' if m[0].startswith('"SIHAI257 PAID refusal ') else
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
               ore=None, difficulty=5, loss=False, pending=(), tight=False,
               price=260, blocked=False, sold=False, war=False, urgent=False, omit=None,
               spot_settled=None, pact_break=None, connected=True, reply=None, lead=None, early=None,
               supplier=None, food_unavailable=False):
        # Mild mineral shortfall (20 months). Food lasts six months, goods 1.5.
        stock = dict(food=600, consumer_goods=60, minerals=600, energy=900, trade=515)
        income = dict(food=-100, consumer_goods=-40, minerals=-30, energy=10, trade=25)
        unit = dict(food=D('1.3'), consumer_goods=D('2.6'), minerals=D('1.3'), energy=D('1.3'))
        flags = dict.fromkeys(('sh_start','sh_campaign_028','sh_mode30_valid'),360)
        if not permit:
            flags['sh_supplier_rest' if ore is None else 'sh_quote_lock'] = 330
        facts = dict(is_same_value='root',has_global_flag='sh_runtime40_ready',
                     is_at_war='no', is_nomadic='no', is_multiplayer='no', is_ai='yes',
                     country_uses_consumer_goods='yes', country_uses_food='yes',
                     is_country_type='default', stellarai_managed_empire='yes',
                     has_actual_deficit='no', is_gestalt='no', is_wilderness_empire='no',
                     is_subject='no',is_homicidal='no',has_valid_civic='none',sh_early='no',
                     sh_special_danger='no', sh_unmanaged36='no')
        variables = dict(sh_mode30=D(3),stellarai_energy_critical_level=0)
        for good in GOODS:
            variables['stellarai_market_price_'+good] = 1
        order, trades, closed, delayed = [], [], set(), []
        witnesses = []
        approaches = []
        def params(body,env):
            return {k:subst(v,env) if isinstance(v,str) else v for k,v,_ in body} if isinstance(body,list) else {}
        sender = 'prev'  # FROM at .440 and PREV at the market.
        def address(key):
            return key.replace('@from','@'+sender)
        def num(x):
            if x=='value:sh282_ore_cost':
                return unit['minerals']*100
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
                return compare[row.operator](difficulty,int(v))
            need(row.operator=='=', str(at))
            if supplier and k in ('has_communications','has_commercial_pact'):
                need(v in ('root','from'), 'Review named public supplier')
                return connected_now if k=='has_commercial_pact' else True
            if k in facts:
                return facts[k]==(v if isinstance(v,str) else 'yes')
            if k=='has_country_flag':
                return address(subst(v,env)) in flags
            if k=='timed_flag_days_left':
                flag,remaining = v
                return compare[remaining.operator](flags.get(address(subst(flag[1],env)),0),
                                                   int(subst(remaining[1],env)))
            if k in ('root','from','any_relation'):
                need(tight or lead in ('withdrawn','ignored','valid') or supplier, 'Unexpected partner lookup')
                return all(test(t,env) for t in v)
            if k=='sh_contact':
                need(tight and v=='yes','Unexpected contact')
                return connected_now  # eligibility of the one public trading contact
            if k=='is_variable_set':
                return subst(v,env) in variables
            if k=='can_buy_on_market':
                return subst(v,env) not in closed
            args = params(v,env)
            if k in ('resource_income_compare','has_monthly_income','resource_stockpile_compare','has_resource',
                     'market_resource_price','check_variable','check_variable_arithmetic'):
                if k.startswith('check_'):
                    lhs = num(args['which'])
                    for op,x,_ in v[1:-1]:
                        lhs = {'multiply':operator.mul,'add':operator.add,
                               'subtract':operator.sub}[op](lhs,num(subst(x,env)))
                elif k=='market_resource_price':
                    need(args['trade_type']=='market_buy','Wrong side')
                    lhs = unit[args['resource']]*num(args['amount'])
                elif k in ('resource_income_compare','has_monthly_income'):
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
                if k=='log' and v in ('rescue','verified','paid','unconfirmed','refusal','search','repaid'):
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
                elif k=='sh_approach' and (spot_settled is not None or lead):
                    # Stop at the request to choose a source. No guarantee
                    # that an eligible trading contact exists or replies.
                    approaches.append(flags.get('sh_probe'))
                elif k=='set_timed_country_flag':
                    flags[address(args['flag'])] = int(args['days'])
                elif k=='remove_country_flag':
                    flags.pop(address(subst(v,env)),None)
                elif k=='export_trigger_value_to_variable':
                    need(args['trigger']=='resource_income_compare','Unexpected projection')
                    variables[args['variable']] = income[subst(named(named(v,'parameters'),'resource'),env)]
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

        def lose_pact(stage):
            nonlocal sender
            if not pact_break or pact_break[0]!=stage:
                return
            sender = pact_break[1]
            run([shock])
            need(flags.get('sh_former@'+sender)==720 and flags.get('sh_loss')==720 and
                 flags.get('sh_acute')==360 and ('sihaiwater.3',1) in delayed,
                 'Pact shock or review was suppressed')
            sender = 'prev'

        connected_now = True
        if supplier:
            supplier(flags,facts,income,run,test)
        elif early is not None:
            # A 65-day wait costs two full monthly settlements. Start the
            # SAME worker before settlement 1, with or without an urgent quote.
            flags['sh_d35_ready']=360
            if early=='price':
                unit['consumer_goods']=D('2.85')
            if early=='food':
                stock['food']=300
            if early=='longer':
                stock['consumer_goods']=81
            if early=='limit':
                stock['consumer_goods']=80
            if early=='no_mineral_loss':
                income['minerals']=0
            if early=='control':
                flags['sh_supplier_rest']=330
            if early=='busy':
                flags['sh_pace']=50
            if early=='other':
                flags['sh_seek_power']=100
            if early=='competing':
                flags['sh_quote_case']=50
            if early=='war':
                facts['is_at_war']='yes'
            if early=='gestalt':
                facts['is_gestalt']='yes'
            if early=='focus':
                run(effects['sh_focus34_set_minerals'])
            else:
                run(effects['sh_focus34_set_consumer_goods'])
            if early=='open':
                flags.update(sh_supplier_spot=12,sh_seek_power=12,sh_supplier_rest=230)
            run(effects['sh_d35_arbitrate' if early=='arbiter' else 'sh_watch_shortfall'])
            if early=='open':
                need(not delayed and flags['sh_supplier_spot']==flags['sh_seek_power']==12
                     and flags['sh_supplier_rest']==230 and 'sh_seek_goods' not in flags
                     and 'sh_strategy_rest' not in flags,'Existing quote was displaced or renewed')
                return
            if early in ('now','limit','no_mineral_loss','arbiter'):
                need(not delayed and flags.get('sh_supplier_spot')==32 and flags.get('sh_seek_goods')==32,
                     'Local emergency must be decided before the second monthly settlement '+early)
                need(flags['sh_supplier_rest']==330 and flags['sh_strategy_rest']==320 and flags['sh_pace']==90,
                     'Emergency bypassed the ordinary action cost')
                need('sh_quote_to@prev' not in flags and not approaches, 'Local price triggered diplomacy')
            else:
                need(delayed==[('sihaiwater.166',65)] and 'sh_supplier_spot' not in flags
                     and 'sh_seek_goods' not in flags and 'sh_strategy_rest' not in flags,
                     'Early issue outside eligible price or role '+early)
                if early!='control':
                    return None
        elif ore is None:
            # Start with an admitted focus, two months of losses before .166.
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
        else:
            # One country's two readings. The second one changes only its
            # own net drain. A TIGHT review has no near-depletion alarm.
            stock.update(minerals=300,consumer_goods=600)
            income.update(minerals=-ore[0],consumer_goods=0)
            flags.update(sh_short=44,sh_confirmed_short=44)
            flags.update(dict.fromkeys(pending,120 if reply else 60))
            if loss:
                flags['sh_loss'] = 720
            if reply is not None:
                # Actual buyer effect at a valid refusal, compared to silence.
                # The public price initially prevented a local quote. The
                # market later charges 130 per 100 units in both arms.
                need(not tight and ore==(30,30), 'Review refusal scenario')
                stock['minerals'] = 390
                unit['minerals'] = D('1.8')
                need(not all(test(t,{}) for t in triggers['sh_spot_first']), 'A local quote would have preceded the question')
                unit['minerals'] = D('1.3')
                flags.update(sh_out=330,sh_pace=60,sh_asking=15)
                flags['sh_wait@root'] = 15
                stock['minerals'] = 360
                if reply!='silent':
                    run(named(effects['sh_mineral28_decline'],'from'))
                    need(flags.get('sh_decline@root')==720 and flags.get('sh_ore28_retry')==180 and
                         'sh_asking' not in flags, 'Refusal lost or extended')
                for days in (30,60):
                    flags = {k:n-30 for k,n in flags.items() if n>30}
                    stock['minerals'] -= 30
                    flags.update(sh_short=44,sh_confirmed_short=44)
                    if reply=='recovered' and days==30:
                        stock['minerals'] = 1000
                    if days==60:
                        stock['minerals'] = 300
                    if reply=='expired':
                        flags.pop('sh_ore28_retry',None)
                    if reply=='costly':
                        unit['minerals'] = D('1.8')
                    if reply=='interrupted':
                        facts['is_at_war']='yes' if days==30 else 'no'
                    run(effects['sh_review_quote'])
                    if days==30:
                        need('sh_quote_wait' not in flags,'Preempted outgoing cooldown')
                unit['minerals'] = D('1.3')
                expected=reply=='declined' and not pending and permit and not loss
                need(('sh_quote_wait' in flags)==expected and flags.get('sh_out')==270,
                     'Unexpected local quote after '+reply+' '+str(flags))
                if expected:
                    need('sh_ore28_retry' not in flags and flags.get('sh_quote_lock')==360 and
                         flags.get('sh_decline@root')==660, 'Reopened refusal or changed cooldown')
            elif tight:
                flags.update(sh_funds28_local=359,sh_retry_local=359)
                flags['sh_source@prev'] = 89
                flags.update({'sh_pivot28_due':4,'sh_pivot28_peer@prev':4,'sh_pivot28_lock':359})
                choice = pivot[0][1]
                lose_pact('hearing')
                if pact_break==('hearing','prev'):
                    need('sh_pivot28_due' not in flags and 'sh_source@prev' not in flags,
                         'Respondent still addressed after cancellation')
                else:
                    need('sh_pivot28_due' in flags and all(test(t,{}) for t in named(choice,'limit')),
                         'Ineligible TIGHT')
                    # Select just the offer arm of the existing random draw.
                    run([t for t in named(named(choice,'random_list'),'25') if t[0]!='modifier'])
                    run(pivot[1:])
                    need('sh_tight140_market' in flags,'TIGHT not authorized')
                    lose_pact('market')
                    need(flags.get('sh_quote_lock')==360 and flags.get('sh_pace')==90,
                         'Changing a supplier reset a spending cooldown')
                    if pact_break==('market','prev'):
                        need(not any(key in flags for key in ('sh_tight140_market','sh_tight140_peer@prev',
                                                               'sh_source@prev','sh_funds28_local')),
                             'Cancelled respondent retained a market instruction')
                    else:
                        need(flags.get('sh_tight140_market')==flags.get('sh_tight140_peer@prev')==32
                             and flags.get('sh_source@prev')==89 and flags.get('sh_funds28_local')==359,
                             'Lost or renewed another supplier’s market instruction')
                need(flags.get('sh_pivot28_lock')==359 and flags.get('sh_retry_local')==359,
                     'Changing a supplier reset an inquiry cooldown')
                connected_now = connected
            else:
                if lead:
                    if lead in ('withdrawn','ignored','valid'):
                        # Supply public eligibility only, with no access to the seller's ledger.
                        flags.update(sh_hint=500)
                        flags['sh_via@prev']=500
                        facts.update(sh_valid_referrer='yes',sh_valid_pick='no' if lead=='withdrawn' else 'yes')
                        if lead=='ignored':
                            flags['sh_tip45_unproductive@prev']=300
                    else:
                        # At 180/lot an earlier search found no eligible contact. No mail sent.
                        unit['minerals']=D('1.8')
                        stock['minerals']=330
                        run([inquiry])
                        need(approaches==[120] and 'sh_out' not in flags, 'Empty source search fixture')
                        flags={k:n-30 for k,n in flags.items() if n>30}
                        flags.update(sh_short=44,sh_confirmed_short=44)
                        stock['minerals']=300
                        if lead!='unaffordable':
                            unit['minerals']=D('1.3')
                run([inquiry])
                if lead:
                    if lead in ('valid','unaffordable'):
                        need(approaches==[120] and 'sh_quote_case' not in flags, 'Repeat query or premature quote '+lead)
                        if lead=='valid':
                            need(flags.get('sh_tip_valid')==1, 'Use a verified lead before market')
                    else:
                        need(flags.get('sh_quote_wait')==55, 'Missed fresh local price after '+lead)
                        need(approaches==([120] if lead=='no_contact' else []), 'Unnecessary supplier search '+lead)
                    if lead in ('unaffordable','no_contact'):
                        need(flags.get('sh_probe')==90, 'Supplier scan cooldown changed')
                horizon = 5 if difficulty>4 and not loss else 2
                alarm = ore[0]*horizon>=stock['minerals']
                need(('sh_inquiry28_urgent' in flags)==(permit and alarm and not pending),
                     'Wrong alarm at issue')
                need(not any(k.startswith('sh_inquiry28_') for k in variables),'Stale projection')
                if not alarm and not pending and not lead:
                    need('sh_quote_wait' in flags,'No ordinary market quote')
                need(all(flags.get(key)==60 for key in pending),'Pending reply modified')
            income['minerals'] = -ore[1]
        flags = {k:n-elapsed for k,n in flags.items() if n>elapsed and k not in remove}
        flags.update(dict.fromkeys(add,30))
        stock.update(changed or {})
        unit['consumer_goods'] = D(price)/100
        if blocked:
            closed.add('consumer_goods')
        if food_unavailable:
            closed.add('food')
        if urgent:
            stock['energy'], income['energy'], variables['stellarai_energy_critical_level'] = 20,-30,90
        run(levels)
        if sold:
            variables['stellarai_market_sold_consumer_goods'] = 1
        if supplier:
            connected_now = connected
        if war:
            # Only check authorization. The upstream war purchase tree is out of scope.
            facts['is_at_war'] = 'yes'
            return all(test(t,{}) for t in named(cover[end-2][1],'limit'))
        before = flags.copy()
        run(cover[start:end+1])
        need(not any(k.startswith('sh250_spot_') for k in variables),'Local mineral receipt leaked')
        need('sh_tight140_market' not in flags,'An addressed one-shot ticket survived the worker')
        if watching:
            need(not any(k.startswith('sh248_obs_') for k in variables),'Purchase probe leaked')
            receipt = 'rescue'
            if supplier:
                receipt = 'verified' if not food_unavailable and 'SIHAI248 BUY consumer_goods verified ' in src else 'paid'
            expected = (['unconfirmed' if omit else receipt] if order[0]=='consumer_goods' else [])
            if reply=='declined' and order[0]=='minerals' and not omit:
                expected=['refusal']
                need('sh257_obs_price' not in flags,'Unconsumed receipt origin')
            if lead=='no_contact' and order[0]=='minerals' and not omit:
                expected=['search']
                need('sh262_obs_search' not in flags,'Unconsumed search receipt')
            local = {'sh_inquiry28_urgent','sh_retry_local','sh_funds28_local'}
            if ('SIHAI291 ORE paid ' in src and local.issubset(before) and order[0]=='minerals'
                    and not omit and any(g=='minerals' and a>0 for g,a in trades)):
                expected=['repaid']
            need(not any(k.startswith('sh291_obs_') for k in variables),'Local receipt leaked')
            need(witnesses==expected, 'Unexpected receipts '+str((witnesses,expected,order)))
        need(sorted(order)==sorted(GOODS),'Missing or repeated purchase routine')
        need(stock['trade']>=0 and variables['stellarai_market_purchase_count']*2==len(trades),
             'Invalid purchase count or trade balance')
        first = tuple(order), list(trades), stock['trade']
        if spot_settled is not None:
            need('sh_quote_wait' in before and 'sh_quote_case' in before and not approaches,
                 'Expected one outstanding local mineral quote')
            if spot_settled:
                del before['sh_quote_wait'], before['sh_quote_case']
            need(flags==before,'Quote settlement changed a cooldown, peer history or wrong ticket '+str(flags))
            # Next monthly reading. Both shortage flags still have time left.
            flags = {k:n-(30-elapsed) for k,n in flags.items() if n>30-elapsed}
            for item in stock:
                stock[item] += income[item]
            lost_liquidity = ('sh282_payable_ore' in triggers and
                              stock['trade']-unit['minerals']*100 < D(constants['@stellarai_market_need_trade_floor']))
            run(effects['sh_review_quote'])
            run([inquiry])
            need(approaches==([120] if spot_settled or lost_liquidity else []) and flags.get('sh_quote_lock')==330,
                 'Purchase did not release the next source search correctly '+str(flags))
            if spot_settled:
                need(stock['minerals']==367 and elapsed in slots,'Review second market fixture')
                flags = {k:n-elapsed for k,n in flags.items() if n>elapsed}
                order.clear()
                trades.clear()
                run(levels)
                run(cover[start:end+1])
                need(tuple(order)==GOODS and trades==[('trade',-130),('food',100)],
                     'A paid local quote preempted food in the second month '+str((order,trades)))
        return first

    if supplier_cases:
        return supplier_cases(replay,slots,effects,watching)
    normal = replay(permit=False)
    urgent = replay()
    need(normal==(GOODS,[('trade',-260),('food',200),('trade',-130),('consumer_goods',50)],125),
         'Review upstream order or lot pricing '+str(normal))
    need(urgent==(('consumer_goods','food','energy','minerals'),
                  [('trade',-260),('consumer_goods',100)],255),
         'The named urgent quote did not change spending '+str(urgent))
    for slot in slots:
        need(replay(early='control',elapsed=slot)==normal, 'No-quote purchase order changed')
        for case in ('now','limit','no_mineral_loss','arbiter'):
            need(replay(early=case,elapsed=slot)==urgent, 'Emergency quote did not reach worker '+case)
    need(replay(early='now',elapsed=32)==normal,'Early quote survived deadline')
    for case in ('price','food','longer','busy','other','competing','war','gestalt','focus','open'):
        replay(early=case)
    for change in (dict(changed={'food':300}),dict(changed={'consumer_goods':100}),
                   dict(price=285),dict(urgent=True),dict(blocked=True),dict(sold=True)):
        need(replay(early='now',elapsed=8,**change)==replay(early='control',elapsed=8,**change),
             'Late market or competing need was ignored '+str(change))
    print('Two-month consumer shortfall: ordinary trade debited in all nine slots, no second review.')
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
    # The monthly worker must not spend stale urgency on a now ten-month
    # stock at the expense of six-month food. No new ticket is manufactured.
    food_first = (GOODS,[('trade',-260),('food',200)],255)
    ore_first = (('minerals','food','consumer_goods','energy'),[('trade',-260),('minerals',200)],255)
    for tier,loss,threshold in ((3,False,150),(4,False,150),(5,True,150),(5,False,60),(6,False,60)):
        scenario = dict(difficulty=tier,loss=loss)
        need(replay(ore=(threshold,threshold),elapsed=max(slots),**scenario)==ore_first,
             'Current alarm ignored at the boundary')
        need(replay(ore=(threshold,threshold-1),elapsed=min(slots),**scenario)==food_first,
             'Priority survived beyond its issue horizon')
    for slot in slots:
        need(replay(ore=(75,30),elapsed=slot)==food_first,'Ten-month mineral inventory preempted food')
        need(replay(ore=(75,75),elapsed=slot)==ore_first,'No priority while mineral urgency persisted')
    need(replay(ore=(75,75),elapsed=8,permit=False)==food_first,'Mineral quote lock ignored')
    need(replay(ore=(75,75),elapsed=28)==food_first,'Expired alarm')
    for flag in ('sh_report','sh_asking','sh_market_review'):
        need(replay(ore=(75,75),elapsed=8,pending=[flag])==food_first,'Pending '+flag)
        need(replay(ore=(75,75),elapsed=8,add=[flag])==food_first,'Late '+flag)
    # Both paths below can legitimately prioritize a ten-month inventory.
    # Neither received the urgent ticket. They have separate guards.
    small = (ore_first[0],[('trade',-130),('minerals',100),('trade',-130),('food',100)],255)
    need(replay(ore=(30,30),elapsed=8,changed={'food':700})==small,'Ordinary quote lost')
    for lead in ('no_contact','withdrawn','ignored','valid','unaffordable'):
        result = replay(ore=(30,30),elapsed=8,lead=lead,changed={'food':700})
        need(result==(food_first if lead in ('valid','unaffordable') else small), 'Local quote decision '+lead+str(result))
    print('Empty source search and unusable leads allow a local purchase. A confirmed lead keeps priority.')
    def after(reply, **extras):
        return replay(ore=(30,30),reply=reply,elapsed=8,changed={'food':700},**extras)
    need(after('declined')==small, 'Refusal should cause local repricing after the cooldown')
    for other in ('silent','expired','recovered','interrupted','costly'):
        need(after(other)==food_first,'Stale or absent evidence overrode normal order: '+other)
    for blocked in (dict(loss=True),dict(permit=False),dict(pending=['sh_supplier_signal']),
                    dict(pending=['sh_market_review']),dict(pending=['sh_hint'])):
        need(after('declined',**blocked)==food_first,'Conflict after refusal '+str(blocked))
    for missing in ('trade','minerals'):
        after('declined',omit=missing)
        replay(ore=(30,30),elapsed=8,lead='no_contact',changed={'food':700},omit=missing)
    print('Same public price and 515 trade: refusal repriced 100 minerals + 100 food, silence bought 200 food.')
    # A quote lasts 55 days. Paying for one promoted lot closes it even if
    # the monthly drain continues. Unfilled or unrelated orders do not.
    def quote(trade,food=700,settled=False,omit=None):
        return replay(ore=(33,33),elapsed=8,changed={'food':food,'trade':trade},
                      add=['sh_followed@prev','sh_decline@other'],spot_settled=settled,omit=omit)
    need(quote(800,settled=True)==(ore_first[0],[('trade',-130),('minerals',100),
                                               ('trade',-260),('food',200)],410),'Review paid spot lot')
    for missing in ('trade','minerals'):
        quote(800,omit=missing)
    # Balance fell from 515 to 305. A 130 lot must leave at least 250.
    dry_order=GOODS if 'sh282_payable_ore' in triggers else ore_first[0]
    need(quote(305)==(dry_order,[],305),'Unfilled quote fixture changed')
    need(quote(1600,food=600)==(GOODS,[('trade',-520),('food',400),('trade',-130),('minerals',100)],950),
         'Unrelated ordinary mineral purchase fixture changed')
    print('Paid or newly unaffordable quotes release the search. Incomplete and unrelated buys do not.')
    need(replay(ore=(30,30),elapsed=30,tight=True)==small,'Addressed TIGHT lost')
    for stage in ('hearing','market'):
        for peer,expected in (('other',small),('prev',food_first)):
            got = replay(ore=(30,30),tight=True,pact_break=(stage,peer))
            need(got==expected,'Pact break changed wrong ticket '+str((stage,peer,got)))
    for case in (dict(connected=False),dict(elapsed=31),dict(remove=['sh_source@prev'])):
        need(replay(ore=(30,30),tight=True,pact_break=('market','other'),**case)==food_first,
             'Pact shock revived an invalid TIGHT '+str(case))
    for changed in ({'trade':260},{'minerals':1000},{'food':300}):
        control = replay(ore=(30,30),tight=True,changed=changed,connected=False)
        need(control[0]==GOODS and replay(ore=(30,30),tight=True,changed=changed,
                                        pact_break=('market','other'))==control,
             'Unrelated cancellation bypassed market safeguards '+str(changed))
    print('TIGHT with 515 trade after a pact break: unrelated supplier 100 minerals + 100 food, respondent 200 food.')
    for case in (dict(elapsed=31),dict(remove=['sh_source@prev']),dict(add=['sh_decline@prev']),
                 dict(remove=['sh_tight140_peer@prev'],add=['sh_tight140_peer@other'])):
        need(replay(ore=(30,30),tight=True,**case)==food_first,'Invalid TIGHT '+str(case))
    print(f'Mineral alarm rechecked at 2/5 months across {len(slots)} slots. Local quote and TIGHT retained.')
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
