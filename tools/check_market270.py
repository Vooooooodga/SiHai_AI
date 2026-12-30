"""Compare the actual reply and payment branches at fixed public prices.

python3 -IB tools/check_market270.py MOD [--before OLD_MOD] [--preview STELLAR] [--observe]
Start at a verified update from the named trading partner. No seller ledger
or forced purchase. This only replays generated scripts, not a live receipt.
"""
from argparse import ArgumentParser
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
from check_market_priority import GOODS, check
from check_engine_scopes import named, statements
from prepare_dpe46 import need


def exercise(mod,replay,slots,effects,watching,old):
    event, = [v for k,v,_ in statements(mod/'events','sihai_quotes.txt')
              if k=='country_event' and named(v,'id')=='sihaiwater.196']
    body = named(event,'immediate')
    delivery, = [row for row in named(body,'else') if row[0]=='sh_quote28_receive']
    def receive(flags,facts,income,run,test):
        # The first response started a 145-day review. The partner's .195
        # check was 84 days later and its update took 8 days to arrive.
        income['minerals'] = 0
        flags.update(sh_seek_goods=65, sh_make_consumer_goods=170, sh_supplier_rest=210,
                     sh_market_review=53, **{'sh_market_review@prev':53})
        facts.update(exists='from', sh_link='yes',sh_player28_supplier='no',has_intel='no',sh_disputed='no')
        # Check the real event trigger and the buyer's need, then execute
        # only its economic effect. No simulation of credit or UI feedback.
        eligible = lambda: all(test(t,{}) for t in named(event,'trigger'))
        need(eligible() and not all(test(t,{}) for t in named(named(body,'if'),'limit')),
             'Named update did not reach the live response arm')
        counted, = [t for t in effects['sh_note_quote'] if t[0]=='set_timed_country_flag']
        run([counted,delivery])
        need(not eligible(),'Same update could count twice')
        need(flags.get('sh_supplier_signal')==flags.get('sh_vendor_fresh')==32 and
             flags.get('sh_supply28_considered')==60 and 'sh_supplier_spot' not in flags,
             'Named verification failed')

    def run(**kwargs):
        return replay(supplier=receive,**kwargs)

    default = (GOODS,[('trade',-260),('food',200),('trade',-130),('consumer_goods',50)],125)
    first = (('consumer_goods','food','energy','minerals'),[('trade',-260),('consumer_goods',100)],255)
    for slot in slots:
        need(run(elapsed=slot,remove=['sh_vendor_fresh'])==default,'Initial offer spent as an update')
        got = run(elapsed=slot)
        need(got==(default if old else first),'Wrong verified purchase '+str(got))
    need(run(changed={'consumer_goods':80})==(default if old else first),'Two-month boundary')
    for case in (dict(changed={'consumer_goods':81}),dict(changed={'food':300}),
                 dict(changed={'trade':350}),dict(price=285),dict(blocked=True),dict(sold=True),
                 dict(remove=['sh_market_review@prev'],add=['sh_market_review@other']),
                 dict(remove=['sh_supplier_signal']),dict(remove=['sh_supply28_considered']),
                 dict(remove=['sh_make_consumer_goods']),dict(add=['sh_funds28_local']),
                 dict(add=['sh_make_food']),dict(urgent=True),dict(connected=False),dict(elapsed=32)):
        need(run(**case)[0]==GOODS,'Unsafe reprioritization '+str(case))
    need(not run(war=True),'War veto lost')
    # Without a competing food option the same payment occurs in the original order.
    need(run(food_unavailable=True)==(GOODS,first[1],first[2]), 'Uncontested payment attributed to the signal')
    if watching and not old:
        for missing in ('trade','consumer_goods'):
            run(omit=missing)
    print('Old' if old else 'Current',len(slots),'slots, 515 trade, verified update:',got,
          'offline with balance probes' if watching else 'offline')


def main():
    p = ArgumentParser(description=__doc__)
    p.add_argument('mod',type=Path)
    p.add_argument('--before',type=Path)
    p.add_argument('--preview',type=Path)
    p.add_argument('--observe',action='store_true')
    args = p.parse_args()
    if args.before:
        check(args.before,supplier_cases=lambda *v: exercise(args.before,*v,old=True))
    check(args.mod,args.preview,args.observe,supplier_cases=lambda *v: exercise(args.mod,*v,old=False))


if __name__=='__main__':
    main()
