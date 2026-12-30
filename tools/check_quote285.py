"""Replay monthly supplier search and paid market order with the same forecast.

python3 -IB tools/check_quote285.py NEW_MOD [--before OLD_MOD]
python3 -IB tools/check_quote285.py OLD_MOD --preview

The monthly worker uses the generated player scripts. A search is not a
delivery. Separately hold one eligible supplier and its reply fixed.
"""
from argparse import ArgumentParser
from decimal import Decimal
from inspect import getclosurevars
from pathlib import Path
from unittest.mock import patch
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
from check_engine_scopes import DEFAULT
from check_market_priority import GOODS, check
from check_purchase282 import dispatch
from check_sources274 import Sources
from prepare_dpe46 import need

RULE = 'common/scripted_triggers/sihai_market.txt'


def source_cases(mod, old):
    buyer = Sources(mod)
    for peer in ('broker', 'root', 'other'):
        for stock, loss in ((300, 30), (400, 10)):
            buyer.reset()
            buyer.stock, buyer.net = stock, -loss
            buyer.break_pact(peer)
            buyer.ask()
            endorsed = peer == 'other'
            search = endorsed or (not old and stock > loss*12)
            need((buyer.orders, buyer.flags.get('sh_quote_wait')) ==
                 ((1, None) if search else (0, 55)), 'Wrong choice after '+peer)
            if search:
                # As in check_sources274, the contact is still legal on its own.
                need(buyer.weight() == (Decimal('1.68') if endorsed else 1), 'Wrong attribution')
                need(buyer.flags['sh_wait@root'] == 45 and buyer.flags['sh_out'] == 360,
                     'Missing addressed request or normal cooldown')
                buyer.spare()
                need(buyer.flags['sh_source@root'] == 180 and 'sh_source@broker' not in buyer.flags,
                     'Reply credited to the broker')


def exercise(replay, slots, watching, old):
    need(not watching and slots == list(range(2, 27, 3)), 'Review player schedule')
    inquiry = getclosurevars(replay).nonlocals['inquiry']
    local = (55, 360, None, ())
    search = (None, None, None, (120,))
    urgent = (None, 360, 28, ())
    order = ('minerals', 'food', 'consumer_goods', 'energy')
    mixed = (order, [('trade', -130), ('minerals', 100), ('trade', -130), ('food', 100)], 255)
    routine = (GOODS, [('trade', -260), ('food', 200)], 255)
    rescue = (order, [('trade', -260), ('minerals', 200)], 255)
    for day in slots:
        def run(stock, loss, choice, cash=515, food=700, remaining=None, busy=False):
            def seed(flags, facts, income, execute, test):
                balance = getclosurevars(test).nonlocals['stock']
                attempts = getclosurevars(execute).nonlocals['approaches']
                balance.update(minerals=stock, food=food, consumer_goods=600, trade=cash)
                income.update(minerals=-loss, consumer_goods=0)
                flags.update(sh_short=44, sh_confirmed_short=44)
                if busy:
                    flags['sh_probe'] = 65
                execute([inquiry])
                actual = (flags.get('sh_quote_wait'), flags.get('sh_quote_lock'),
                          flags.get('sh_inquiry28_urgent'), tuple(attempts))
                need(actual == choice, f'Day {day}, stock {stock}, loss {loss}: {actual} != {choice}')
                if busy:
                    need(flags['sh_probe'] == 65, 'Restarted supplier cooldown')
                if remaining is not None:
                    balance['minerals'] = remaining
            # The supplier callback owns the inputs. Stop at sh_approach and
            # count calls without assuming a respondent exists or answers.
            return replay(elapsed=day, supplier=seed, lead='stop_after_search')

        long = local if old else search
        need(run(300, 30, local) == mixed, 'Affordable ten-month lot lost')
        need(run(360, 30, local, food=1300) == mixed, 'Exactly twelve months rejected')
        need(run(361, 30, long, food=1300) == routine, 'Late quote preempted ordinary market')
        need(run(400, 10, long) == routine, 'Forty-month search changed normal purchase')
        need(run(400, 30, long, remaining=300) == (mixed if old else routine),
             'An earlier long-run quote unexpectedly became a priority')
        need(run(300, 75, urgent) == rescue, 'Emergency ticket lost')
        need(run(300, 30, local, cash=380) == (order, [('trade', -130), ('minerals', 100)], 250),
             'Minimum affordable payment lost')
        need(run(300, 30, search, cash=379) == (GOODS, [], 379), 'Unaffordable priority')
        need(run(400, 10, local if old else (None, None, None, ()), busy=True) == routine,
             'Busy search changed ordinary market')
    print('quote285', 'before' if old else 'current', 'nine slots. Long runway:',
          'local quote' if old else 'one source search', '400 -> 300 stock:',
          (mixed if old else routine)[1], 'offline')


def run(mod, old=False):
    dispatch(mod, old=False)  # Both profiles already contain the affordability check.
    source_cases(mod, old)
    check(mod, supplier_cases=lambda replay, slots, _, watching: exercise(replay, slots, watching, old))


if __name__ == '__main__':
    parser = ArgumentParser(description=__doc__)
    parser.add_argument('mod', type=Path)
    group = parser.add_mutually_exclusive_group()
    group.add_argument('--before', type=Path)
    group.add_argument('--preview', action='store_true')
    args = parser.parse_args()
    if args.preview:
        run(args.mod, True)
        original = Path.read_text
        with patch.object(Path, 'read_text', lambda p, *a, **kw:
                          original(DEFAULT/RULE if p == args.mod/RULE else p, *a, **kw)):
            run(args.mod)
    else:
        if args.before:
            run(args.before, True)
        run(args.mod)
