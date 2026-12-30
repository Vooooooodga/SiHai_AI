"""Local test profile only. Observe the promoted purchase inside one call."""
from collections import Counter
import re

from prepare_dpe46 import need


def mark_reprice(text):
    """Observer only. Each new quote replaces its own source attribution."""
    opening = 'sh_open_ore_quote = {\n'
    accepted = '            sh_open_ore_quote = yes\n            log = "SIHAI257 PRICE after refusal'
    need(text.count(opening)==text.count(accepted)==1 and 'sh257_obs_price' not in text,
         'Review the monitored local quote')
    regular = '            limit = { sh_spot_first = yes }\n            sh_open_ore_quote = yes\n'
    need(text.count(regular)==1 and 'sh262_obs_search' not in text, 'Review local quote after a search')
    # No request was dispatched. The normal outward cooldown is longer
    # than the search throttle. Record only the local path, never an answer.
    text = text.replace(regular,regular+r'''            if = {
                limit = { has_country_flag = sh_probe NOT = { has_country_flag = sh_out } }
                set_timed_country_flag = { flag = sh262_obs_search days = 55 }
                log = "SIHAI262 PRICE after search \\[Root.GetName]"
            }
''')
    return text.replace(opening,opening+'    remove_country_flag = sh257_obs_price\n    remove_country_flag = sh262_obs_search\n').replace(
        accepted, accepted.replace('            log =',
            '            set_timed_country_flag = { flag = sh257_obs_price days = 55 }\n            log ='))


def instrument(text):
    need('sh248_obs_' not in text and 'SIHAI248 BUY ' not in text,'Market probe already present')
    paid = '          log = "SIHAI133 MARKET settled minerals"\n'
    need(text.count(paid)==1, 'Review the paid local mineral quote')
    # On this path the worker has verified the current quote, both balance
    # changes and the purchase count. The flag never authorizes a transaction.
    text=text.replace(paid,paid+r'''          if = {
            limit = { has_country_flag = sh257_obs_price }
            log = "SIHAI257 PAID refusal \\[Root.GetName]"
            remove_country_flag = sh257_obs_price
          }
          else_if = {
            limit = { has_country_flag = sh262_obs_search }
            log = "SIHAI262 PAID search \\[Root.GetName]"
            remove_country_flag = sh262_obs_search
          }
''')
    for item in ('consumer_goods','energy'):
        anchor='      else = { log = "SIHAI133 MARKET quote '+item+'" }\n'
        buy='      sh133_market_'+item+' = yes\n'
        need(text.count(anchor+buy)==1,'Review the priority purchase for '+item)
        # No projected quantities or counterfactual trades. A critical
        # exception is identified before the purchase can alter its inputs.
        first = '''      export_resource_stockpile_to_variable = { resource = trade variable = sh248_obs_before }
      export_resource_stockpile_to_variable = { resource = GOOD variable = sh248_obs_stock }
      set_variable = { which = sh248_obs_count value = stellarai_market_purchase_count }
'''.replace('GOOD',item)
        if item=='consumer_goods':
            from prepare_market133 import eligible
            first+='''      if = {
        limit = { stellarai_consumer_goods_critical = yes has_country_flag = sh_supplier_spot }
        set_variable = { which = sh248_obs_rescue value = 1 }
      }
      else_if = {
        limit = {
          stellarai_consumer_goods_critical = yes
          has_country_flag = sh_supplier_signal
          has_country_flag = sh_vendor_fresh
          sh_due46 = { GOOD = consumer_goods MONTHS = 2 }
          FOOD_ELIGIBLE
        }
        set_variable = { which = sh248_obs_rescue value = 2 }
      }
'''.replace('FOOD_ELIGIBLE',eligible('food').replace('\n','\n          '))
        def note(what):
            # Effect templates consume the escapes before evaluating scope text.
            return 'log = "SIHAI248 BUY '+item+' '+what+r' / \\[Root.GetName]"'
        receipt=note('paid')
        if item=='consumer_goods':
            receipt=('if = { limit = { is_variable_set = sh248_obs_rescue '
                     'check_variable = { which = sh248_obs_rescue value = 2 } } '+note('verified')+' }\n'
                     '        else_if = { limit = { is_variable_set = sh248_obs_rescue } '+note('rescue')+' }\n'
                     '        else = { '+receipt+' }')
        last='''      export_resource_stockpile_to_variable = { resource = trade variable = sh248_obs_after }
      export_resource_stockpile_to_variable = { resource = GOOD variable = sh248_obs_received }
      if = {
        limit = {
          is_variable_set = sh248_obs_count
          is_variable_set = sh248_obs_before
          is_variable_set = sh248_obs_stock
          is_variable_set = sh248_obs_after
          is_variable_set = sh248_obs_received
          check_variable = { which = stellarai_market_bought_GOOD value = 1 }
          check_variable = { which = stellarai_market_purchase_count value > sh248_obs_count }
          check_variable = { which = sh248_obs_after value < sh248_obs_before }
          check_variable = { which = sh248_obs_received value > sh248_obs_stock }
        }
        SUCCESS
      }
      else = { INCOMPLETE }
'''.replace('GOOD',item).replace('SUCCESS',receipt).replace('INCOMPLETE',note('unconfirmed'))
        for key in ['count','before','stock','after','received']+(['rescue'] if item=='consumer_goods' else []):
            variable='sh248_obs_'+key
            last+='      if = { limit = { is_variable_set = '+variable+' } clear_variable = '+variable+' }\n'
        text=text.replace(anchor+buy,anchor+first+buy+last)
    return text


_RECORD=re.compile(r'SIHAI248 BUY (energy|consumer_goods) (rescue|paid|verified|unconfirmed) / (.+)')
_SOURCE=re.compile(r'SIHAI133 MARKET (quote|signal) (energy|consumer_goods)')


def observe_reply(src, mod):
    """In the private profile only, verify the promoted call, never issue a buy."""
    from prepare_market133 import local_quote_receipt
    from textwrap import indent

    event=mod/'events/sihai.txt'
    need(event.is_file() and not event.is_symlink() and event.stat().st_nlink==1,
         'Expected a private copy of the monthly event')
    pulse=event.read_text(encoding='utf-8')
    site='                sh_inquiry28_screen = yes\n'
    gate='has_country_flag = sh_retry_local\n                            has_country_flag = sh_funds28_local'
    if gate not in pulse:
        return src
    need(pulse.count(site)==pulse.count(gate)==1 and 'SIHAI291 ORE' not in pulse,
         'Review the local approval site')
    condition=('has_country_flag = sh_retry_local has_country_flag = sh_funds28_local '
               'has_country_flag = sh_inquiry28_urgent')
    note=('                if = { limit = { '+condition+' } '
          'log = "SIHAI291 ORE authorized [This.GetName]" }\n')
    start='      else = { log = "SIHAI133 MARKET quote minerals" }\n'
    buy='      sh133_market_minerals = yes\n'
    need(src.count(start)==1 and 'sh291_obs_' not in src,'Review mineral priority')
    i=src.index(buy,src.index(start))
    need('log =' not in src[src.index(start)+len(start):i],'Unrecognized payment site')
    # Reuse the existing receipt predicate, but never close a quote or touch
    # its live variables. Only the private snapshot exists during this call.
    guard='has_country_flag = sh_quote_wait has_country_flag = sh_quote_case'
    settle='    sh_end_quote = yes\n    log = "SIHAI133 MARKET settled minerals"'
    before,after=local_quote_receipt()
    need(before.count(guard)==after.count(guard)==after.count(settle)==1,'Review mineral receipt')
    after=after.replace(settle,r'    log = "SIHAI291 ORE paid \\[Root.GetName]"')
    def probe(fragment):
        return indent(fragment.replace(guard,condition).replace('sh250_spot_','sh291_obs_'),' '*6)+'\n'
    event.write_text(pulse.replace(site,site+note),encoding='utf-8')
    return src[:i]+probe(before)+buy+probe(after)+src[i+len(buy):]


def reply_result(rows, start):
    """One unambiguous same-buyer approval, then one synchronous purchase."""
    approval='SIHAI291 ORE authorized '
    paid='SIHAI291 ORE paid '
    pending={}
    issued=settled=orphan=0
    for i,(day,msg) in enumerate(rows):
        if i<=start or not msg.startswith((approval,paid)):
            continue
        name=msg.split(' ',3)[-1]
        valid=(name and name==name.strip() and name not in ('不明帝国','Unknown Empire','<gone>')
               and not re.search(r'[\[\]\x00-\x1f]',name))
        if msg.startswith(approval):
            issued+=1
            if valid:
                prior=pending.get(name)
                pending[name]=(day,prior is not None and day-prior[0]<28)
            continue
        previous=pending.pop(name,None)
        if (previous and not previous[1] and 0<=day-previous[0]<28 and i-1>start
                and rows[i-1]==(day,'SIHAI133 MARKET urgent minerals')
                and rows[i+1:i+2]==[(day,'SIHAI133 MARKET marked minerals')]):
            settled+=1
        else:
            orphan+=1
    if not issued and not orphan:
        return []
    return [f'询问结束后，本地紧急补矿获准 {issued} 次。28 天内同名买方扣款、到账且采购计数增加 {settled} 次，'
            f'未确认 {issued-settled} 次，孤立付款标记 {orphan} 条。仅核对本地采购，无法区分同名国家。']


def mineral_result(rows, start):
    """The mineral call emits its own payment proof after the buyer's mark."""
    quote, marked, settled = ('SIHAI133 MARKET '+s+' minerals'
                              for s in ('quote','marked','settled'))
    calls = [i for i,(_,s) in enumerate(rows) if s==quote]
    ends = {i for i,(_,s) in enumerate(rows) if s==settled}
    if not calls and not ends:
        return ''
    paid = 0
    for i in calls:
        day = rows[i][0]
        if (i > start and rows[i+1:i+3]==[(day,marked),(day,settled)]
                and (i+3 >= len(rows) or rows[i+3]!=(day,settled))):
            paid += 1
    return (f'本地矿物优先 {len(calls)} 次，连续核对采购标记、实付到账及结束报价 {paid} 次，'
            f'未确认 {len(calls)-paid} 次，无法匹配的结算记录 {len(ends)-paid} 条。'
            '不能据此认定他国履约。')


def source_receipts(rows, start, source, number, label):
    price,paid=f'SIHAI{number} PRICE after {source} ',f'SIHAI{number} PAID {source} '
    chain=['SIHAI133 MARKET '+s+' minerals' for s in ('quote','marked','settled')]
    opened,matched,orphan=0,0,0
    pending={}
    for i,(day,msg) in enumerate(rows):
        if i<=start or not msg.startswith((price,paid)):
            continue
        buyer=msg.partition(price if msg.startswith(price) else paid)[2].strip()
        valid=buyer and not re.search(r'[\[\]\x00-\x1f]',buyer) and buyer not in ('不明帝国','Unknown Empire','<gone>')
        if msg.startswith(price):
            opened+=1
            if valid:
                pending[buyer]=day
            continue
        issued=pending.pop(buyer,None)
        if (issued is not None and 0<=day-issued<55 and i-3>start
                and rows[i-3:i]==[(day,s) for s in chain]
                and (i+1==len(rows) or not rows[i+1][1].startswith(('SIHAI257 PAID ','SIHAI262 PAID ')))):
            matched+=1
        else:
            orphan+=1
    if not opened and not orphan:
        return []
    return [f'{label} {opened} 次，同一买方在有效期内实际买入矿物 {matched} 次，'
            f'未确认 {opened-matched} 次，孤立付款标记 {orphan} 条。按显示国名核对，不能区分重名国家。']


def early_goods(rows, start, rescues):
    """Cohort within the quote lifetime. A matching purchase alone cannot prove causality."""
    prefix = 'SIHAI264 SUPPLY urgent goods '
    windows = {}
    opened = matched = ambiguous = 0
    for i,(day,msg) in enumerate(rows):
        if i<=start:
            continue
        if msg.startswith(prefix):
            opened+=1
            name=msg[len(prefix):]
            if (not name or name!=name.strip() or ' / ' in name or re.search(r'[\[\]\x00-\x1f]',name)
                    or name in ('不明帝国','Unknown Empire','<gone>')):
                ambiguous+=1
                continue
            prev=windows.get(name)
            overlap=prev is not None and day-prev[0]<32
            if not overlap and prev is not None and prev[1] is True:
                matched+=1
            if overlap:
                ambiguous+=1+int(prev[1] is not None)
            windows[name]=(day,None if overlap else False)
        elif i in rescues:
            name=rescues[i]
            if name in windows:
                issued,used=windows[name]
                if used is False and 0<=day-issued<32:
                    windows[name]=(issued,True)
    if not opened:
        return []
    # Count at most one confirmed purchase window per buyer and quote.
    return [f'提前询价 {opened} 次，同名买方 32 日内见紧急消费品实付 {matched+sum(v is True for _,v in windows.values())} 次，'
            f'重叠或身份不明 {ambiguous} 次。只核对先后，不推断新增消费。']


def report(rows):
    # Require the synchronous source -> receipt -> result triple, never
    # join two purchases by matching the day alone.
    markers=[i for i,(_,msg) in enumerate(rows) if msg=='SIHAI248 MARKET ready']
    tickets=[i for i,(_,msg) in enumerate(rows) if _SOURCE.fullmatch(msg)]
    receipts={i for i,(_,msg) in enumerate(rows) if msg.startswith('SIHAI248 BUY ')}
    if not markers and not receipts:
        return []
    if len(markers)!=1 or (tickets and markers[0]>=tickets[0]):
        return ['采购观测起点无效，本局不归因。']
    counts=Counter()
    rescues={}
    for i in tickets:
        day,source=rows[i]
        mode,item=_SOURCE.fullmatch(source).groups()
        if i+2>=len(rows) or rows[i+1][0]!=day or rows[i+2][0]!=day:
            continue
        hit=_RECORD.fullmatch(rows[i+1][1])
        if not hit or hit[1]!=item or hit[3].strip()!=hit[3] or not hit[3] or ' / ' in hit[3] or (
                re.search(r'[\[\]\x00-\x1f]',hit[3]) or hit[3] in ('不明帝国','Unknown Empire','<gone>')):
            continue
        if hit[2]=='rescue' and (mode!='quote' or item!='consumer_goods'):
            continue
        if hit[2]=='verified' and (mode!='signal' or item!='consumer_goods'):
            continue
        flag=rows[i+2][1]
        valid=flag=='SIHAI133 MARKET marked '+item
        if not valid and (hit[2]!='unconfirmed' or flag!='SIHAI133 MARKET unconfirmed '+item):
            continue
        receipts.discard(i+1)
        if hit[2]=='unconfirmed':
            counts['incomplete']+=1
        else:
            counts[mode]+=1
            if hit[2]=='verified':
                counts['verified']+=1
            if hit[2]=='rescue':
                counts['rescue']+=1
                rescues[i+1]=hit[3]
    matched=counts['quote']+counts['signal']+counts['incomplete']
    minerals = mineral_result(rows,markers[0])
    updates = (f"同一来源复核后，粮食仍符合采购条件时优先实付紧急消费品 {counts['verified']} 次。"
               if counts['verified'] else '')
    return [f"消费品及能源优先采购 {len(tickets)} 次。同一调用内采购计数增加、贸易库存减少且目标库存增加，"
            f"其中本地报价 {counts['quote']} 次（含紧急消费品 {counts['rescue']} 次），供应信号 {counts['signal']} 次。"
            f"余额或标记不足 {counts['incomplete']} 次，来源未配对 {len(tickets)-matched} 次，另有孤立记录 {len(receipts)} 条。"
            + updates + "只确认该国市场采购，不能据此认定他国履约。"] + reply_result(rows,markers[0]) + early_goods(rows,markers[0],rescues) + ([minerals] if minerals else []) + source_receipts(
                rows, markers[0], 'refusal', 257, '明确拒绝后本地重询') + source_receipts(
                rows, markers[0], 'search', 262, '查无可询对象后本地询价')
