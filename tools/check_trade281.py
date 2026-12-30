"""Replay a direct withdrawal through the profile's actual basic market purchases.

python3 -IB tools/check_trade281.py GENERATED_MOD [--before PRIOR_MOD]
python3 -IB tools/check_trade281.py PRIOR_MOD --preview

Preview overlays only two trigger files from the source tree in memory.
Holds the existing pact and initial quote fixed. No game calls or UI actions.
"""
from argparse import ArgumentParser
from inspect import getclosurevars
from pathlib import Path
from unittest.mock import patch
import sys

sys.path.insert(0,str(Path(__file__).resolve().parent))
from check_engine_scopes import DEFAULT, named, statements
from check_market_priority import check, GOODS
from prepare_dpe46 import need


def exercise(mod, replay, slots, effects, watching, old):
    need(not watching,'Use the generated player profile')
    events={named(v,'id'):v for k,v,_ in statements(mod/'events','sihai_quotes.txt')
            if k=='country_event'}
    event,retry=(events['sihaiwater.'+i] for i in ('197','317'))
    update = named(event,'immediate')
    actions = named(update,'else')
    counted, = (t for t in effects['sh_note_quote'] if t[0]=='set_timed_country_flag')
    revoke, = (t for t in actions if t[0]=='remove_country_flag')
    receive, = (t for t in actions if t[0]=='sh_quote28_receive')
    need(named(receive[1],'STATE')=='withdrawn','Unexpected update kind')

    def purchase(days=53, busy=0, peer_days=None, **args):
        def withdraw(flags,facts,income,run,test):
            # .183's day-145 addresses have 53 days left on day 92.
            # A day-78 first signal is still active until the new message.
            income['minerals']=0
            flags.update(sh_seek_goods=65,sh_make_consumer_goods=170,sh_supplier_rest=210,
                         sh_market_review=days,sh_supplier_signal=8,sh_supply28_considered=46,
                         **{'sh_market_review@prev':days})
            facts.update(exists='from',sh_link='yes',sh_player28_supplier='no',
                         has_intel='no',sh_disputed='no')
            if peer_days is not None:
                flags['sh_market_review@prev']=peer_days
            if busy:
                flags['sh_pace']=busy
            eligible=lambda: all(test(t,{}) for t in named(event,'trigger'))
            need(eligible() and not all(test(t,{}) for t in named(named(update,'if'),'limit')),
                 'Addressed withdrawal did not reach the buyer')
            # Execute the economic effects of .197, including its real anti-replay marker.
            run([counted,revoke,receive])
            need(not eligible() and 'sh_supplier_signal' not in flags and
                 'sh_supply28_considered' not in flags and 'sh_vendor_fresh' not in flags,
                 'Old offer survived withdrawal')
            if busy:
                scheduled=getclosurevars(run).nonlocals['delayed']
                need(scheduled==[('sihaiwater.317',16)] and 'sh_supplier_spot' not in flags,
                     'Busy buyer acted immediately or missed the one retry')
                for key,left in list(flags.items()):
                    if left<=16: del flags[key]
                    else: flags[key]=left-16
                need(all(test(t,{}) for t in named(retry,'trigger')),'Lost delayed withdrawal')
                run(named(retry,'immediate'))
                if busy>16:
                    need('sh_supplier_spot' not in flags and 'sh_supplier_signal' not in flags,
                         'Still-busy review reactivated the old offer')
                    return
            need(flags.get('sh_supplier_spot')==(16 if busy else 32) and flags.get('sh_quote28_fallback')==42
                 and flags.get('sh_pace')==90,'Missing local price or ordinary cost')
        return replay(supplier=withdraw,**args)

    usual=(GOODS,[('trade',-260),('food',200),('trade',-130),('consumer_goods',50)],125)
    local=(('consumer_goods','food','energy','minerals'),[('trade',-260),('consumer_goods',100)],255)
    expected=usual if old else local
    for slot in slots:
        got=purchase(elapsed=slot)
        need(got==expected,'Wrong purchases after reprice '+str((slot,got)))
        need(purchase(elapsed=slot,days=19+slot)==usual,'Day 126 deadline missed')
        need(purchase(elapsed=slot,days=20+slot)==expected,'Last eligible day lost')
        need(purchase(elapsed=slot,peer_days=19+slot)==usual,'Stale peer revived by national timer')
    need(purchase(busy=14,elapsed=15)==expected,'Valid delayed price not used')
    need(purchase(busy=14,elapsed=16)==usual,'Retry extended the original budget')
    need(purchase(busy=20,elapsed=1)==usual,'Busy buyer gained emergency priority')
    need(purchase(changed={'consumer_goods':80})==expected,'Two month boundary changed')
    for case in (dict(changed={'consumer_goods':81}),dict(changed={'food':300}),
                 dict(changed={'trade':350}),dict(price=285),dict(blocked=True),dict(sold=True),
                 dict(remove=['sh_market_review@prev'],add=['sh_market_review@other']),
                 dict(remove=['sh_market_review']),dict(remove=['sh_quote28_fallback']),
                 dict(remove=['sh_supplier_spot']),dict(remove=['sh_make_consumer_goods']),
                 dict(add=['sh_make_minerals']),dict(add=['sh_supplier_signal']),
                 dict(add=['sh_make_food']),dict(urgent=True),dict(connected=False),dict(elapsed=32)):
        need(purchase(**case)[0]==GOODS,'Invalid reprice displaced regular order '+str(case))
    need(not purchase(war=True),'War veto lost')
    need(purchase(food_unavailable=True)==(GOODS,local[1],local[2]),'Unopposed payment misattributed')
    print('trade281', 'baseline' if old else 'current',len(slots),'slots. Withdrawal:',got,
          'expiry, price, competing needs, pact, and balances checked offline.')


def run(mod,old=False):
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
        files={args.mod/'common/scripted_triggers'/name:DEFAULT/'common/scripted_triggers'/name
               for name in ('sihai_market.txt','sihai_quotes.txt')}
        read=Path.read_text
        with patch.object(Path,'read_text',lambda p,*a,**kw:read(files.get(p,p),*a,**kw)):
            run(args.mod)
    else:
        run(args.mod)
