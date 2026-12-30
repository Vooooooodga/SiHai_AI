"""Replay the first mineral letter, the seller's update, .6 and the Stellar buyer.

python3 -IB tools/check_reply291.py PLAYER [--before OLD_PLAYER]
python3 -IB tools/check_reply291.py OLD_PLAYER --preview

Controlled prices, income and receipt outcomes. Start settlement at the monthly
worker, after sales and rare goods. No foreign inventory, shipment or engine RNG.
"""
from argparse import ArgumentParser
from decimal import Decimal
from inspect import getclosurevars
from pathlib import Path
import sys
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parent))
from check_engine_scopes import DEFAULT, named
from check_market_priority import check, GOODS
from check_source290 import Pair
from prepare_dpe46 import need


def receipts():
    from market_receipt248 import reply_result
    from check_collection_log79 import EFFECT
    authorized='SIHAI291 ORE authorized 云 1'
    paid='SIHAI291 ORE paid 云 1'
    event='file: events/sihai.txt line: 731'
    caller=('common/scripted_effects/stellarai_market_effects.txt:999 @ scripted effect '
            'stellarai_market_cover_deficits at file: events/111_stellarai_commitment_events.txt line: 215')
    for src,msg,other in ((event,authorized,paid),(caller,paid,authorized)):
        prefix='[2200.1.2] Log effect, '+src+'. '
        need(EFFECT.search(prefix+msg) and not EFFECT.search(prefix+other),'Wrong ore witness source')
    def review(day=28,who=paid,mark='marked',extra=(),expected=0):
        rows=[(0,'SIHAI248 MARKET ready'),(1,authorized),*extra,
              (day,'SIHAI133 MARKET urgent minerals'),(day,who),(day,f'SIHAI133 MARKET {mark} minerals')]
        result,=reply_result(rows,0)
        need(f'采购计数增加 {expected} 次' in result, result)
    review(expected=1)
    review(day=29)
    review(who=paid+'号')
    review(mark='unconfirmed')
    review(extra=[(2,authorized)])
    need(not reply_result([(0,'SIHAI248 MARKET ready')],0),'Old run acquired a new receipt')


def run(mod, old=False):
    samples = {}
    for reply in ('confirm','correction','miss','decline'):
        pair = Pair(mod)
        b = pair.buyer
        b.level = pair.seller.level = 5
        b.trade = 120  # Enough to ask. Below the local purchase floor.
        pair.contact(reply)
        pair.advance(120)
        need(b.orders == 1 and b.flags.get('sh_out') == 240, 'First dispatch or clock changed')
        if reply == 'decline':
            need(b.flags.get('sh_ore28_retry') == 90 and 'sh_scored@root' not in b.flags,
                 'Refusal treated as a credit event')
        else:
            need(b.stock == 480 and b.flags.get('sh_funds28_local') ==
                 b.flags.get('sh_retry_local') == (155 if reply=='correction' else 360),
                 'Outstanding local decision missing')
            need(b.scores() == (1 if reply=='miss' else Decimal('1.2')),
                 'One ambiguous miss must not hurt credit or certify an update')
        samples[reply] = b

    pulse = named(b.events['sihaiwater.6'],'immediate')
    retire, = [item for k,v,_ in pulse if k in ('if','else_if') for item in v
               if item[0]=='if' and named(item[1],'sh_funds28_end')=='yes']
    start, = [i for i,(k,v,_) in enumerate(pulse) if k=='if' and
              any(a=='if' and named(b,'sh_consider_supply')=='yes' for a,b,_ in v)]
    need(pulse[start+1][0]=='else_if' and named(pulse[start+1][1],'sh_forget')=='yes',
         'Review the monthly recovery path')
    monthly = pulse[start:start+2]

    def exercise(replay,slots,effects,watching):
        need(slots == list(range(2,27,3)), 'Review player schedule')
        effects['sh_forget'] = b.effects['sh_forget']
        food = (GOODS,[('trade',-260),('food',200)],255)
        ore = (('minerals','food','consumer_goods','energy'),[('trade',-260),('minerals',200)],255)

        def trial(day, reply, *, stock=480, net=-100, amount=515, later=0,
                  pending=None, alarm=True, lost=False, reprice=False, role=None, switch=None, **worker):
            def hear(flags,facts,income,execute,test):
                if role: facts.update(role)
                state = getclosurevars(execute).nonlocals
                facts_now = getclosurevars(test).nonlocals
                balance = facts_now['stock']
                balance.update(minerals=stock,food=600,consumer_goods=600,trade=amount)
                income.update(minerals=net,consumer_goods=0)
                flags.update({k:v-later for k,v in samples[reply].flags.items() if v>later})
                flags.update(sh_short=14,sh_confirmed_short=14)
                if lost:
                    flags.pop('sh_funds28_local')
                if pending:
                    flags[pending] = 30
                history = {k:v for k,v in flags.items() if '@' in k}
                execute([retire])
                execute(effects['sh_review_quote'])
                execute(monthly)
                need(flags.get('sh_out')==240-later and not state['approaches'] and not state['delayed'],
                     'Reopened foreign correspondence')
                need({k:v for k,v in flags.items() if '@' in k}==history,
                     'A local decision rewrote the partner history')
                need(('sh_inquiry28_urgent' in flags) == (alarm and not old),
                     f'{reply} unexpected urgency at {stock}/{net}: {flags}')
                if stock>=1000 or net>=-1:
                    need('sh_funds28_local' not in flags, 'Local authority outlived the shortage')
                if switch: facts.update(switch)
                if reprice:
                    facts_now['unit']['minerals'] = Decimal('1.60')
            return replay(supplier=hear,elapsed=day,difficulty=5,lead='stop',**worker)

        for day in slots:
            for reply in ('confirm','correction','miss'):
                result = food if old else ore
                need(trial(day,reply)==result,'Wrong settlement after '+reply)
                if watching:
                    for missing in ('trade','minerals'):
                        trial(day,reply,omit=missing)
                # .5 and .6 can run in either order on day 120. If this
                # month's review ran first, use the next monthly reading.
                need(trial(day,reply,stock=380,later=30)==result,'Next pulse lost '+reply)
                for control in (dict(stock=1000),dict(net=-1),dict(net=0),dict(net=-95),
                                dict(lost=True),dict(pending='sh_pivot28_due'),
                                dict(pending='sh_pivot28_lock'),dict(pending='sh_quote_lock')):
                    need(trial(day,reply,alarm=False,**control)==food,'Unqualified award '+str(control))
                need(trial(day,reply,net=-96)==result,'Five-month boundary changed')
                need(trial(day,reply,amount=120,alarm=False)==(GOODS,[],120),'Unfunded approval')
                need(trial(day,reply,changed={'trade':120})==(GOODS,[],120),'Unfunded payment')
                need(trial(day,reply,reprice=True)==food,'New price ignored')
                # Invoke the same worker to check only SiHai's priority.
                # This fixture makes no inference about native human automation.
                for role in ({'is_subject':'yes'},{'is_ai':'no'}):
                    need(trial(day,reply,role=role,alarm=False)==food,'Ineligible local decision')
                    need(trial(day,reply,switch=role)==food,'Retained priority after control change')
                for update in ({'minerals':1000},{'food':300}):
                    need(trial(day,reply,changed=update)==food, 'Live priority ignored '+str(update))
                need(trial(day,reply,urgent=True)==(GOODS,[('trade',-260),('energy',200)],255),
                     'Emergency energy displaced')
                need(not trial(day,reply,war=True),'Peace decision survived war entry')
            # A loss of 100 a month precludes a normal quote. Check the
            # buyer at day 120 after its outreach cooldown has elapsed.
            need(trial(day,'decline')==(food if old else ore),'Lost urgent response after refusal')
            need(trial(day,'decline',net=-95,alarm=False)==food,'Refusal alone raised urgency')
        # Neither the new domestic decision nor its expiry allows a second
        # letter during this year's contact lock, even once eligibility returns.
        for reply,buyer in samples.items():
            buyer.stock,buyer.net = 600,-30
            for _ in range(7):
                buyer.age(30)
                buyer.flags.update(sh_short=44,sh_confirmed_short=44)
                buyer.ask()
            buyer.age(29)
            buyer.ask()
            need(buyer.orders==1 and buyer.flags.get('sh_out')==1,'Repeated request: '+reply)
        print('reply291',mod,'before' if old else 'current','nine worker slots:',
              '200 food' if old else '200 minerals', 'for 260 trade. Credit, refusal, expiry and urgent needs protected.')

    check(mod,supplier_cases=exercise)


if __name__=='__main__':
    p = ArgumentParser(description=__doc__)
    p.add_argument('mod',type=Path)
    g = p.add_mutually_exclusive_group()
    g.add_argument('--before',type=Path)
    g.add_argument('--preview',action='store_true')
    args=p.parse_args()
    receipts()
    if args.preview:
        run(args.mod,True)
        read = Path.read_text
        events=Path('events/sihai.txt')
        with patch.object(Path,'read_text',lambda path,*a,**kw:
                          read(DEFAULT/events if path==args.mod/events else path,*a,**kw)):
            run(args.mod)
    else:
        if args.before:
            run(args.before,True)
        run(args.mod)
