"""Compare a refusal with silence through the following monthly mineral decisions.

python3 -IB tools/check_enterprise293.py PLAYER OBSERVER --before PRIOR_PLAYER
python3 -IB tools/check_enterprise293.py PRIOR_PLAYER --preview

Replay the actual reply and expense logic, with controlled contact, monthly
balances, prices and reply draw. The exporter, economy and RNG are not emulated.
"""
from argparse import ArgumentParser
from decimal import Decimal
from inspect import getclosurevars
from pathlib import Path
import sys
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parent))
from check_engine_scopes import DEFAULT, named
from check_market_priority import GOODS, check
from check_source290 import Pair
from prepare_dpe46 import need


def ask(mod, refusal, trusted):
    pair=Pair(mod)
    b,s=pair.buyer,pair.seller
    b.level=s.level=5
    if trusted:
        b.flags.update({'sh_two_prompt@root':600,'sh_prompt@root':800,'sh_followed@root':710})
    # Replay the actual random_relation filter and modifiers with THIS as
    # the seller and ROOT as the buyer before fixing the selected address.
    for stock,net in ((10,-100),(5000,500)):
        s.stock,s.net=stock,net
        for busy in (True,False):
            if busy: s.flags['sh_pace']=80
            else: s.flags.pop('sh_pace',None)
            need(s.weight()==(Decimal('1.5') if trusted else 1),'Nonpublic supplier input')
    if refusal:
        need(pair.contact('decline')==[30],'Expected one explicit refusal')
        need(b.flags.get('sh_ore28_retry')==180 and b.flags.get('sh_decline@root')==720,
             'Refusal did not open repricing or respect this supplier')
    else:
        # Same contact. Only the seller can see that its action slot is occupied.
        s.flags['sh_pace']=80
        b.stock,b.net,b.price=600,-30,180
        b.flags.update(sh_short=44,sh_confirmed_short=44)
        b.ask()
        relation=named(b.effects['sh_approach'],'random_relation')
        need(not all(map(s.test,named(named(relation,'else_if'),'limit'))),'Seller unexpectedly available')
        s.apply(named(relation,'else'))
        pair.advance(30)
    need(b.orders==1 and b.flags.get('sh_out')==330 and 'sh_scored@root' not in b.flags,
         'Wrong initial contact or unexpected credit change')
    return b


def run(mod,old=False):
    samples={(r,t):ask(mod,r,t) for r in (True,False) for t in (True,False)}
    b=samples[True,True]
    pulse=named(b.events['sihaiwater.6'],'immediate')
    review,=[i for i,(k,v,_) in enumerate(pulse) if k=='else_if' and named(v,'sh_review_quote')=='yes']
    start,=[i for i,(k,v,_) in enumerate(pulse) if k=='if' and
            any(a=='if' and named(c,'sh_consider_supply')=='yes' for a,c,_ in v)]
    need(review<start,'Ordinary quote must be checked before urgent review')

    def exercise(replay,slots,effects,watching):
        need(slots==list(range(2,27,3)), 'Unexpected market timing')
        food=(GOODS,[('trade',-260),('food',200)],255)
        minerals=(('minerals','food','consumer_goods','energy'),[('trade',-260),('minerals',200)],255)

        def trial(day,refusal=True,trusted=False,*,stock=345,ordinary=False,
                  level=5,permit=True,urgent=True,delay=None,**worker):
            def hear(flags,facts,income,execute,test):
                state=getclosurevars(execute).nonlocals
                account=getclosurevars(test).nonlocals
                balance=account['stock']
                balance.update(food=600,consumer_goods=600,trade=515)
                income.update(minerals=-75,consumer_goods=0)
                flags.update(samples[refusal,trusted].flags)
                for turn in (60,90,120):
                    for key,days in list(flags.items()):
                        if days<=30: del flags[key]
                        else: flags[key]-=30
                    balance['minerals']={60:495,90:420,120:stock}[turn]
                    if turn==90 and ordinary:
                        # One ordinary quote already owns the next review.
                        balance['minerals'],income['minerals']=340,-30
                    if turn==120:
                        income['minerals']=-75
                        if delay: flags[delay]=30
                        if not permit: account['unit']['minerals']=Decimal('1.8')
                    execute(effects['sh_review_quote'])
                    execute([pulse[start]])
                    need(not state['approaches'] and not state['delayed'],'Sent a second request')
                    need(('sh_inquiry28_urgent' in flags)==(turn==120 and urgent),
                         f'Unexpected emergency at day {turn}: {flags}')
                need(flags.get('sh_out')==240 and 'sh_scored@root' not in flags,
                     'Wrong cooldown or credited supplier')
                need(flags.get('sh_decline@root')==(630 if refusal else None),
                     'Silence became refusal or refusal clock changed')
                for key,left in (('sh_two_prompt',480),('sh_prompt',680),('sh_followed',590)):
                    need(flags.get(key+'@root')==(left if trusted else None),'Supplier history changed')
                if ordinary:
                    need(flags.get('sh_quote_lock')==330 and 'sh_ore28_retry' not in flags,
                         'Already reserved quote was bypassed')
                elif urgent:
                    need(flags.get('sh_quote_lock')==360,'Unprotected order')
            return replay(supplier=hear,elapsed=day,difficulty=level,lead='stop',**worker)

        for day in slots:
            for trusted in (False,True):
                need(trial(day,False,trusted)==minerals,'Silence blocked relief')
                need(trial(day,True,trusted,urgent=not old)==(food if old else minerals),
                     'Wrong mineral purchase following refusal')
            need(trial(day,stock=375,urgent=not old)==(food if old else minerals),'Boundary')
            for control in (dict(stock=376),dict(ordinary=True),dict(level=4),
                            dict(permit=False),dict(delay='sh_probe'),dict(delay='sh_strategy_rest')):
                need(trial(day,urgent=False,**control)==food,'Other veto lost '+str(control))
            need(trial(day,urgent=not old,changed={'trade':120})==(GOODS,[],120),'Overspent')
            need(trial(day,urgent=not old,changed={'minerals':1000})==food,'Already recovered')
            need(not trial(day,urgent=not old,war=True),'Carried emergency into war')
        print('Prior' if old else 'Current','nine slots after refusal:',
              '200 food' if old else '200 minerals','for 260 trade. Silence: 200 minerals.')

    check(mod,supplier_cases=exercise)


if __name__=='__main__':
    cli=ArgumentParser(description=__doc__)
    cli.add_argument('mods',nargs='+',type=Path)
    group=cli.add_mutually_exclusive_group()
    group.add_argument('--before',type=Path)
    group.add_argument('--preview',action='store_true')
    args=cli.parse_args()
    if args.before: run(args.before,True)
    for mod in args.mods:
        if args.preview:
            run(mod,True)
            read=Path.read_text
            relative=Path('events/sihai.txt')
            with patch.object(Path,'read_text',lambda p,*a,**kw:
                              read(DEFAULT/relative if p==mod/relative else p,*a,**kw)):
                run(mod)
        else: run(mod)
