"""Isolated observer only. Price the alternative without executing it.

Apply instrument(src, mod) AFTER market_receipt248.instrument. The only
actual calls are the original purchases. Compare the first two goods of
one invocation. Separately observe regular mineral purchases during an
inquiry. Neither establishes supplier delivery or whole-month cost.
"""
from collections import Counter
from decimal import Decimal
import re
from textwrap import indent

from prepare_dpe46 import block, compact, need, read

FOOD = (1600, 800, 400, 200, 100)
GOODS = (800, 400, 200, 100, 50)
FLOOR = 250


def _check_worker(src, mod):
    """Fail closed if the private collection no longer has these purchase rules."""
    def script(name):
        return compact(read(mod, 'common/inline_scripts/stellarai/market_'+name+'.txt'))
    for good, lots in (('food',FOOD),('consumer_goods',GOODS)):
        buyer = compact(block(src,'sh133_market_'+good))
        bands = ''.join('B%d=%d'%(i,n) for i,n in enumerate(reversed(lots),1))
        need('script=stellarai/market_buy_needRESOURCE='+good+bands+'}' in buyer
             and 'limit={stellarai_'+good+'_critical=yes}inline_script={script=stellarai/market_vital_rescue_buyRESOURCE='
             +good+'LARGE='+str(lots[-2])+'SMALL='+str(lots[-1])+'}' in buyer,
             'Review purchase bands for '+good)
    config = read(mod,'common/scripted_variables/stellarai_vars_market.txt')
    for key, val in [('purchase_limit',3), ('need_trade_floor',FLOOR), ('energy_rescue_trade_floor',0)]:
        need(re.findall(r'(?m)^@stellarai_market_'+key+r'\s*=\s*(\S+)',config)==[str(val)],
             'Review market '+key)
    want, lot, war, rescue, charge = map(script,('buy_need','buy_need_lot','buy_by_war_state',
                                                'vital_rescue_buy','buy_shortage'))
    need(re.findall(r'AMOUNT=\$B(\d)\$',want)==list('54321')
         and re.findall(r'need_wantvalue>=\$B(\d)\$',want)==list('5432')
         and 'PEACE_FLOOR=@stellarai_market_need_trade_floor' in lot
         and 'MARKUP=1TRADE_FLOOR=$PEACE_FLOOR$' in war
         and re.findall(r'AMOUNT=\$(\w+)\$MARKUP=1TRADE_FLOOR=@stellarai_market_energy_rescue_trade_floor',rescue)==['LARGE','SMALL']
         and 'value=value:stellarai_market_buy_cost|RESOURCE|$RESOURCE$|AMOUNT|$AMOUNT$|MARKUP|$MARKUP$|' in charge
         and 'subtract=stellarai_market_trade_valuevalue>=$TRADE_FLOOR$' in charge,
         'Review basic purchase cost, lot selection and rescue floor')


def _need(good):
    # The admitted path is at peace, with noncritical food, critical goods,
    # both resources drawable NOW, no sales, and two open purchase slots.
    return f"""export_resource_income_to_variable = {{ resource = {good} variable = sh274_want }}
multiply_variable = {{ which = sh274_want value = @stellarai_market_need_cover_months }}
multiply_variable = {{ which = sh274_want value = -1 }}
export_resource_stockpile_to_variable = {{ resource = {good} variable = sh274_gap }}
multiply_variable = {{ which = sh274_gap value = -1 }}
change_variable = {{ which = sh274_gap value = stellarai_market_need_level_{good} }}
if = {{
  limit = {{ check_variable = {{ which = sh274_want value > sh274_gap }} }}
  set_variable = {{ which = sh274_want value = sh274_gap }}
}}
if = {{
  limit = {{ check_variable = {{ which = stellarai_market_price_{good} value >= @stellarai_market_dear_price }} }}
  multiply_variable = {{ which = sh274_want value = @stellarai_market_dear_need_mult }}
}}
""".replace('sh274_want','sh274_want_'+good)


def _price(good, lots, field, balance):
    # Use the native price for each applicable band, never a scaled unit price.
    out = f"set_variable = {{ which = sh274_{field} value = 0 }}\n"
    for i,n in enumerate(lots + (lots[-2:] if good=='consumer_goods' else ())):
        threshold = '' if i>=4 else f'check_variable = {{ which = sh274_want_{good} value >= {n} }}'
        floor = '@stellarai_market_need_trade_floor' if i<5 else '@stellarai_market_energy_rescue_trade_floor'
        out += f"""if = {{
  limit = {{ check_variable = {{ which = sh274_{field} value = 0 }} {threshold} }}
  set_variable = {{ which = sh274_cost value = value:stellarai_market_buy_cost|RESOURCE|{good}|AMOUNT|{n}|MARKUP|1| }}
  if = {{
    limit = {{
      check_variable = {{ which = sh274_cost value > 0 }}
      check_variable_arithmetic = {{ which = sh274_{balance} subtract = sh274_cost value >= {floor} }}
    }}
    set_variable = {{ which = sh274_{field} value = {n} }}
    multiply_variable = {{ which = sh274_cost value = -1 }}
    change_variable = {{ which = sh274_{balance} value = sh274_cost }}
  }}
}}
"""
    return out


def instrument(src, mod):
    from prepare_market133 import eligible
    _check_worker(src,mod)
    entry = '      sh133_market_consumer_goods = yes\n      export_resource_stockpile_to_variable = { resource = trade variable = sh248_obs_after }\n'
    middle = '      export_resource_stockpile_to_variable = { resource = consumer_goods variable = sh248_obs_received }\n'
    finish = '      else = { log = "SIHAI133 MARKET unconfirmed consumer_goods" }\n      sh133_market_food = yes\n'
    need('sh274_' not in src and 'SIHAI274 ' not in src and 'SIHAI248 BUY consumer_goods verified ' in src
         and all(src.count(a)==1 for a in (entry,middle,finish)), 'Expected one 248 observer, no earlier control')
    # Quote both orders at the very same balances and prices. A difference
    # can only be attributed if the priority forecast ALSO predicts both
    # receipts and both payments. Never call a real purchase in a forecast.
    forecasts = (_need('food') + _need('consumer_goods') +
                 _price('food', FOOD, 'food', 'cash') +
                 'set_variable = { which = sh274_left value = sh274_cash }\n' +
                 _price('consumer_goods', GOODS, 'goods', 'cash') +
                 _price('consumer_goods', GOODS, 'qgoods', 'qend') +
                 'set_variable = { which = sh274_qpaid value = sh274_qend }\n' +
                 _price('food', FOOD, 'qfood', 'qend'))
    need('add_resource' not in forecasts and 'inline_script' not in forecasts
         and 'sh133_market_' not in forecasts, 'Forecast must never spend')
    # No outside ledger. All scratch values are private to this branch.
    before = """if = {
  limit = {
    is_variable_set = sh248_obs_rescue
    is_variable_set = sh248_obs_before
    is_variable_set = sh248_obs_stock
    check_variable = { which = sh248_obs_count value = 0 }
    stellarai_food_critical = no
    stellarai_market_runs_out = { RESOURCE = consumer_goods }
    is_variable_set = stellarai_market_price_food
    is_variable_set = stellarai_market_price_consumer_goods
  }
  set_variable = { which = sh274_start value = sh248_obs_before }
  set_variable = { which = sh274_stock value = sh248_obs_stock }
  export_resource_stockpile_to_variable = { resource = food variable = sh274_food0 }
  set_variable = { which = sh274_cash value = sh274_start }
  set_variable = { which = sh274_qend value = sh274_start }
""" + indent(forecasts,'  ') + '}\n'
    # Recheck food eligibility *after* the real priority purchase. Losing
    # a slot, a permission or a need is not proof of a budget displacement.
    paid = """if = {
  limit = {
    is_variable_set = sh274_cash
    is_variable_set = sh248_obs_after
    is_variable_set = sh248_obs_received
    check_variable = { which = stellarai_market_purchase_count value = 1 }
    FOOD_ELIGIBLE
  }
  set_variable = { which = sh274_paid value = sh248_obs_after }
  set_variable = { which = sh274_received value = sh248_obs_received }
}
""".replace('FOOD_ELIGIBLE',eligible('food'))
    fields = 'start food left goods cash stock received paid food0 food1 end qgoods qpaid qfood qend'.split()
    values = ' '.join(r'\\[This.sh274_'+f+']' for f in fields)
    after = """if = {
  limit = { is_variable_set = sh274_paid }
  export_resource_stockpile_to_variable = { resource = food variable = sh274_food1 }
  export_resource_stockpile_to_variable = { resource = trade variable = sh274_end }
  if = {
    limit = {
      FIELDS
      OR = {
        AND = {
          check_variable = { which = stellarai_market_bought_food value = 1 }
          check_variable = { which = stellarai_market_purchase_count value = 2 }
          check_variable = { which = sh274_food1 value > sh274_food0 }
          check_variable = { which = sh274_end value < sh274_paid }
        }
        AND = {
          check_variable = { which = stellarai_market_bought_food value = 0 }
          check_variable = { which = stellarai_market_purchase_count value = 1 }
          check_variable = { which = sh274_food1 value = sh274_food0 }
          check_variable = { which = sh274_end value = sh274_paid }
        }
      }
    }
    RECORD
  }
}
""".replace('FIELDS','\n      '.join('is_variable_set = sh274_'+f for f in fields)).replace(
        'RECORD','log = "SIHAI274 PAIR '+values+r' / \\[Root.GetName]"')
    for field in fields + ['cost','gap','want_food','want_consumer_goods']:
        key = 'sh274_'+field
        after += 'if = { limit = { is_variable_set = '+key+' } clear_variable = '+key+' }\n'
    return ordinary(src).replace(entry,indent(before,'      ')+entry).replace(middle,middle+indent(paid,'      ')).replace(
        finish,finish+indent(after,'      '))


def ordinary(src):
    """Observe the unchanged last lot while a mineral reply or local price is pending.

    No promotion, receipt flag or peer credit. A before/after balance from
    the whole market call would also include the preceding food purchases.
    """
    need('sh286_count' not in src and 'SIHAI286 ORE ' not in src, 'Duplicate ordinary ledger')
    opening = """if = {
  limit = {
    OR = {
      has_country_flag = sh_asking
      AND = { has_country_flag = sh_quote_wait has_country_flag = sh_quote_case }
    }
    check_variable = { which = stellarai_market_bought_minerals value = 0 }
  }
  set_variable = { which = sh286_count value = stellarai_market_purchase_count }
  export_resource_stockpile_to_variable = { resource = trade variable = sh286_cash }
  export_resource_stockpile_to_variable = { resource = minerals variable = sh286_ore }
}
"""
    fields = ('sh286_cash', 'sh286_end', 'sh286_ore', 'sh286_stock', 'sh286_count',
              'stellarai_market_purchase_count', 'stellarai_market_bought_minerals')
    line = ' '.join(r'\\[This.' + v + ']' for v in fields) + r' / \\[Root.GetName]'
    close = """if = {
  limit = { is_variable_set = sh286_count }
  export_resource_stockpile_to_variable = { resource = trade variable = sh286_end }
  export_resource_stockpile_to_variable = { resource = minerals variable = sh286_stock }
  if = {
    limit = {
      FIELDS
      NOT = { AND = { has_country_flag = sh_asking has_country_flag = sh_quote_wait } }
    }
    if = {
      limit = { has_country_flag = sh_asking }
      log = "SIHAI286 ORE asking LEDGER"
    }
    else = { log = "SIHAI286 ORE quote LEDGER" }
  }
  else = { log = "SIHAI286 ORE incomplete" }
""".replace('FIELDS', '\n      '.join('is_variable_set = '+v for v in fields)).replace('LEDGER', line)
    for v in fields[:5]:
        close += f'  if = {{ limit = {{ is_variable_set = {v} }} clear_variable = {v} }}\n'
    close += '}\n'
    # Both normal-order paths, with and without a supply ticket. The paid
    # priority branch and the earlier rare goods/energy rescue are untouched.
    for pad in ('      ', '    '):
        head = ''.join(pad+'sh133_market_'+g+' = yes\n' for g in ('food','consumer_goods','energy'))
        lot = pad+'sh133_market_minerals = yes\n'
        need(src.count('\n'+head+lot)==1, 'Review ordinary mineral position')
        src = src.replace('\n'+head+lot, '\n'+head+indent(opening,pad)+lot+indent(close,pad))
    return src


_ORE = re.compile('SIHAI286 ORE (asking|quote)' + r' ([0-9]{1,10}(?:\.[0-9]{1,8})?)'*7 + r' / (.+)')


def ordinary_report(rows):
    indexes = [i for i,(_,s) in enumerate(rows) if s.startswith('SIHAI286 ORE ')]
    if not indexes:
        return []
    starts = [i for i,(_,s) in enumerate(rows) if s == 'SIHAI248 MARKET ready']
    if len(starts)!=1 or starts[0]>=indexes[0]:
        return ['普通矿物采购观察起点不明，本局不归因。']
    unique = Counter((rows[i][0],rows[i][1].partition(' / ')[2]) for i in indexes)
    details = []
    empty = 0
    for i in indexes:
        day,msg = rows[i]
        row = _ORE.fullmatch(msg)
        if not row:
            continue
        label = '等待答复' if row[1]=='asking' else '本地询价'
        name = row[9]
        if (unique[day,name]!=1 or name!=name.strip() or ' / ' in name
                or re.search(r'[\[\]\x00-\x1f]',name) or name in ('不明帝国','Unknown Empire','<gone>')):
            continue
        cash,end,ore,stock,count,total,bought = map(Decimal,row.groups()[1:-1])
        if count not in (0,1,2,3):
            continue
        if not bought and count==total and cash==end and ore==stock:
            empty += 1
            continue
        if not (bought==1 and count+1==total<=3 and cash>end and stock>ore):
            continue
        year,offset = divmod(day,360)
        month,d = divmod(offset,30)
        reached = '，本次越过库存撤回线' if ore<1000<=stock else ''
        details.append(f'{year}.{month+1:02}.{d+1:02}　{label}　{name}　普通顺序支出 {cash-end:g} 贸易，'
                       f'矿物 {ore:g} → {stock:g}{reached}。')
    return [f'普通矿物采购实付 {len(details)} 次，未买 {empty} 次，未确认 {len(indexes)-len(details)-empty} 次。'
            '仅记录询价期间的本地成交，不计为四海改变次序或对方履约。', *details]


_PAIR = re.compile('SIHAI274 PAIR' + r' ([0-9]{1,10}(?:\.[0-9]{1,8})?)'*15 + r' / (.+)')
_BUY = re.compile(r'SIHAI248 BUY consumer_goods (verified|rescue) / (.+)')


def _compare(match):
    (start,food,left,goods,cash,stock,received,paid,food0,food1,end,
     qgoods,qpaid,qfood,qend) = map(Decimal,match.groups()[:-1])
    new_goods, new_food = received-stock, food1-food0
    if (new_goods,paid,new_food,end) != (qgoods,qpaid,qfood,qend):
        return
    if (food not in (*FOOD,0) or goods not in (*GOODS,0) or new_food not in (*FOOD,0) or new_goods not in GOODS
            or not start>=left>=FLOOR or (start==left)!=(food==0) or left<cash or (left==cash)!=(goods==0)
            or start<=paid or paid<end or (paid==end)!=(new_food==0)
            or (new_food and end<FLOOR) or new_food>food
            or (goods>100 and cash<FLOOR) or (new_goods>100 and paid<FLOOR)
            or (new_goods==goods and start-paid!=left-cash)
            or (new_food==food and paid-end!=start-left)):
        return
    if new_food==food and new_goods==goods:
        return '两项相同',None
    # A smaller opening balance can trigger a *larger* rescue. Once the
    # ordinary 50 no longer fits above the floor, rescue tries 100 first.
    if new_goods<goods and not (new_goods==50 and goods==100 and paid>=FLOOR
                                and left-(start-paid)<FLOOR and start-(left-cash)<FLOOR):
        return
    # The exact original food lot must have become unaffordable. Avoid
    # attributing changes at the limit if the formatted amounts are rounded.
    if new_food>=food or paid-(start-left)>=FLOOR-1:
        return
    result = '总额相同' if cash==end else '总额改变'
    detail = (f'原顺序按当时报价可先买粮食 {food:g}，需 {start-left:g} 贸易，再买消费品 {goods:g}，预计支出 {start-cash:g}。'
              f'实购消费品 {new_goods:g}，扣款 {start-paid:g}，随后购粮 {new_food:g}，两项实付 {start-end:g}。')
    return result,detail


def report(rows):
    return _pairs(rows) + ordinary_report(rows)


def _pairs(rows):
    """Do not join by day or country alone. Keep the original 248 triple intact."""
    pairs = [i for i,(_,s) in enumerate(rows) if s.startswith('SIHAI274 PAIR')]
    if not pairs:
        return []
    starts = [i for i,(_,s) in enumerate(rows) if s=='SIHAI248 MARKET ready']
    if len(starts)!=1 or starts[0]>=pairs[0]-3:
        return ['采购对照起点不明，本局不归因。']
    unique = Counter((rows[i][0],rows[i][1].partition(' / ')[2]) for i in pairs)
    received = Counter((day,m[2]) for day,s in rows if (m:=_BUY.fullmatch(s)))
    counts,details = Counter(),[]
    for i in pairs:
        day,s = rows[i]
        pair = _PAIR.fullmatch(s)
        purchase = _BUY.fullmatch(rows[i-2][1])
        if not pair or not purchase:
            continue
        kind,buyer = purchase.groups()
        source = 'signal' if kind=='verified' else 'quote'
        if (buyer!=pair[16] or unique[day,buyer]!=1 or received[day,buyer]!=1 or buyer!=buyer.strip() or ' / ' in buyer
                or re.search(r'[\[\]\x00-\x1f]',buyer) or buyer in ('不明帝国','Unknown Empire','<gone>')
                or rows[i-3]!=(day,'SIHAI133 MARKET '+source+' consumer_goods')
                or rows[i-2][0]!=day or rows[i-1]!=(day,'SIHAI133 MARKET marked consumer_goods')):
            continue
        result = _compare(pair)
        if result:
            label = '同源复核' if kind=='verified' else '本地询价'
            counts[label,result[0]] += 1
            if result[1]:
                year,offset = divmod(day,360)
                month,d = divmod(offset,30)
                details.append(f'{year}.{month+1:02}.{d+1:02}　{label}　{buyer}　{result[1]}')
    return ['仅比较同次调用的粮食和消费品。两种顺序都按购买前的资格与报价估算，只执行实际顺序。两笔数量与两段余额均吻合才计入。'
            + ''.join(f'{label}，{status} {n} 次。' for (label,status),n in sorted(counts.items()))
            + f'证据不足或冲突，未归因 {len(pairs)-sum(counts.values())} 次。'] + details
