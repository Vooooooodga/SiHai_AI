"""Replay the buyer's monthly inquiry followed by all nine Stellar purchase slots.

python3 -IB tools/check_supplier289.py PLAYER [--before OLD_PLAYER]
python3 -IB tools/check_supplier289.py OLD_PLAYER --preview

Choose an eligible contact who never replies. Earlier monthly stocks are
controlled inputs, not a simulated economy. Run the packaged purchase script
on the final month's actual public prices and funds in the replay.
"""
from argparse import ArgumentParser
from decimal import Decimal
from inspect import getclosurevars
from pathlib import Path
import sys
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parent))
from check_engine_scopes import DEFAULT, named, statements
from check_market_priority import check, GOODS
from check_quote265 import Buyer
from prepare_dpe46 import need

EVENTS = 'events/sihai.txt'


def run(mod, old=False):
    # The request was affordable, with eight months of minerals remaining.
    letter = Buyer(mod, monthly=True)
    letter.start(600, -75, level=5)
    letter.ask()
    need(letter.orders == 1 and letter.flags.get('sh_out') == 360 and
         letter.flags.get('sh_probe') == 120, 'Expected one publicly eligible contact')
    pulse = named(letter.events['sihaiwater.6'], 'immediate')
    issue, = [v for k,v,_ in pulse if k == 'if' and any(
        a == 'if' and named(b,'sh_consider_supply') == 'yes' for a,b,_ in v)]
    begin, = [i for i,(k,v,_) in enumerate(issue) if k == 'if' and named(v,'sh_consider_supply') == 'yes']
    end = next(i for i in range(begin+1,len(issue)) if issue[i][0] == 'if')
    need(end - begin == (1 if old else 2), 'Review monthly correspondence arms')

    def exercise(replay, slots, effects, _watching):
        need(slots == list(range(2,27,3)), 'Review market scheduling')
        base = (GOODS, [('trade',-260),('food',200)], 255)
        ore = (('minerals','food','consumer_goods','energy'), [('trade',-260),('minerals',200)], 255)

        def case(day, *, silence=True, count=300, level=5, alarm=True, pending=None,
                 subject=False, available=515, reprice=False, **worker):
            expected = alarm and (not old or (not silence and count > 100))

            def buyer(flags, facts, income, execute, test):
                stock = getclosurevars(test).nonlocals['stock']
                state = getclosurevars(execute).nonlocals
                stock.update(food=600, consumer_goods=600, trade=available)
                income.update(minerals=-75, consumer_goods=0)
                if silence:
                    flags.update(letter.flags)
                    for month in (1,2,3,4):
                        for key, left in list(flags.items()):
                            if left <= 30:
                                del flags[key]
                            else:
                                flags[key] -= 30
                        if month == 4:
                            break
                        stock['minerals'] = 600 - 75*month
                        execute(effects['sh_review_quote'])
                        execute(issue[:end])
                        need('sh_quote_lock' not in flags and flags.get('sh_probe') == 120-30*month,
                             'Active search replaced by a local commitment')
                    need(flags.get('sh_out') == 240 and 'sh_probe' not in flags,
                         'The address should have expired before the annual cooldown')
                else:
                    flags['sh_short'] = 14  # Last month also showed a mineral loss.
                stock['minerals'] = count
                if subject:
                    facts['is_subject'] = 'yes'
                if pending:
                    flags[pending] = 44
                execute(effects['sh_review_quote'])
                need(all(test(t,{}) for t in named(issue,'limit')), 'Not a current shortage')
                execute(issue[:end])
                need(not state['approaches'] and not state['delayed'] and
                     flags.get('sh_out') == (240 if silence else None), 'Issued or renewed external mail')
                need(('sh_inquiry28_urgent' in flags) == expected,
                     f'Unexpected local decision at {count}/{level} pending={pending}: {flags}')
                if expected:
                    need(flags['sh_inquiry28_urgent'] == 28 and flags.get('sh_quote_lock') == 360,
                         'Emergency terms changed')
                elif pending:
                    need(flags.get(pending) == 44, 'Pending case changed: '+pending)
                if reprice:
                    getclosurevars(test).nonlocals['unit']['minerals'] = Decimal('1.60')

            return replay(supplier=buyer, elapsed=day, difficulty=level, lead='stop', **worker)

        for day in slots:
            for scenario in ({}, dict(silence=False,count=100), dict(count=375), dict(count=150,level=4)):
                need(case(day,**scenario) == (base if old else ore), 'No paid difference: '+str(scenario))
            need(case(day,silence=False,count=101) == ore, 'Normal emergency changed')
            for scenario in (dict(count=376),dict(count=151,level=4),dict(subject=True)):
                need(case(day,alarm=False,**scenario) == base, 'Ineligible priority')
            for flag in ('sh_probe','sh_asking','sh_queue','sh_quote_lock','sh_inquiry28_pause','sh_pivot28_due',
                         'sh_retry_local','sh_market_review','sh_strategy_rest'):
                need(case(day,pending=flag,alarm=False) == base, 'Overrode '+flag)
            need(case(day,available=120,alarm=False) == (GOODS,[],120), 'Unfunded approval')
            need(case(day,changed={'trade':120}) == (GOODS,[],120), 'Unfunded payment')
            need(case(day,reprice=True) == base, 'Higher price ignored at payment')
            need(case(day,changed={'minerals':1000}) == base, 'Recovered minerals still first')
            need(case(day,changed={'food':300}) == base, 'Urgent food displaced')
            need(case(day,urgent=True) == (GOODS,[('trade',-260),('energy',200)],255),
                 'Urgent energy displaced')
            need(not case(day,war=True), 'Peacetime instruction carried into war')
        need(case(28) == base, 'Expired emergency authorization used')
        print(('Before: paid for 200 food.' if old else 'Now: paid for 200 minerals.') +
              ' All nine slots, no repeat mail. Urgent food and energy protected.')

    check(mod, supplier_cases=exercise)


if __name__ == '__main__':
    p = ArgumentParser(description=__doc__)
    p.add_argument('mod',type=Path)
    g = p.add_mutually_exclusive_group()
    g.add_argument('--before',type=Path)
    g.add_argument('--preview',action='store_true')
    args = p.parse_args()
    if args.preview:
        run(args.mod,True)
        read = Path.read_text
        with patch.object(Path,'read_text',lambda path,*a,**kw:
                          read(DEFAULT/EVENTS if path==args.mod/EVENTS else path,*a,**kw)):
            run(args.mod)
    else:
        if args.before:
            run(args.before,True)
        run(args.mod)
