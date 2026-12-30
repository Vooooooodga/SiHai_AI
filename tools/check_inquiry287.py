"""Pair two missed investigations across an AI/player handover.

python3 -IB tools/check_inquiry287.py PLAYER [OBSERVER] --before ORIGINAL
Hold the network and eligibility fixed. Run the actual offer, operation
scores and day-241 handlers. No claim about orders placed or espionage gains.
"""
from argparse import ArgumentParser
from itertools import product
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
from check_engine_scopes import named, statements
from check_espionage265 import replay as menus
from check_inquiry_adapt262 import replay as review
from prepare_dpe46 import need


def offers(body):
    for row in body:
        key, value, _ = row
        if not isinstance(value, list):
            continue
        if key == 'if' and any(k in ('sh224_fleet','sh224_treaties')
                               for k, _, _ in named(value,'limit', [])):
            yield row
        else:
            yield from offers(value)


def check(mod, old=False):
    run, _ = review(mod)
    score = menus(mod)
    annual, = [v for k,v,_ in statements(mod/'events','sihai_covert78.txt')
               if k == 'country_event' and named(v,'id') == 'sihaicovert.1']
    opening = list(offers(annual))
    need(len(opening) == 2, 'Review both nomination snapshots')
    for previous, current, key in product((False,True), (False,True), ('f','t')):
        topic, other = ('fleet','treaties') if key == 'f' else ('treaties','fleet')
        first = run(key, '', human=previous)[3]
        stamp = 'sh130_miss_human_'+topic+'@from'
        miss = 'sh130_miss_'+topic+'@from'
        pause = 'sh130_pause_'+topic+'@from'
        need(miss in first and (stamp in first) == (previous and not old), 'First miss identity')
        untouched = {'sh130_miss_'+other+'@from', 'sh130_miss_'+topic+'@other'}
        repeat = old or previous == current

        def nominate(stock):
            # The other question already has a fresh report.
            flags = run('', '', 't' if key == 'f' else 'f', human=current,
                        flags=first|untouched, offer=opening, country={'influence':stock})
            need(untouched <= flags, 'Another peer or question was reset')
            return flags

        request = 'sh130_need_'+topic+'@from'
        need((request in nominate(250)) != repeat, 'Changed first-offer cost rule')
        pending = nominate(251)
        need(request in pending and (miss in pending) == repeat, 'Old miss crossed controllers')
        need(score(key, key if miss in pending else '', stock=251)[:2] ==
             ((70,52.5) if repeat else (40,30)), 'Wrong menu preference')
        _, value, opened, after = run('', '', human=current, flags=pending)
        need(value == (90 if repeat else 60) and bool(opened) == repeat,
             'Wrong referral after second window')
        need((pause in after) == repeat and (miss in after) != repeat and untouched <= after,
             'Wrong retry pause')
        if not repeat:
            need((stamp in after) == current, 'New first miss inherited old controller')
        answered = run('', '', key, human=current, flags=pending)
        need(not answered[2] and {pause, miss, stamp}.isdisjoint(answered[3]),
             'Answered question retained a debt')
    # The same network can have unanswered fleet and treaty questions from
    # different controllers. Only the repeated topic can activate a source.
    if not old:
        for fleet, pact, current in product((False,True), repeat=3):
            prior = {flag for topic, controller in [('f',fleet),('t',pact)]
                     for flag in run(topic,'',human=controller)[3] if flag.startswith('sh130_miss_')}
            for stock in (250,251):
                chosen = run('', '', human=current, flags=prior, offer=opening,
                             country={'influence':stock})
                _, weight, opened, after = run('', '', human=current, flags=chosen)
                expect = set()
                for topic, controller, source in (('fleet',fleet,'sh222_fleet'),('treaties',pact,'sh222_terms')):
                    retry = current == controller
                    offered = stock>250 or not retry
                    need(('sh130_need_'+topic+'@from' in chosen) == offered,'Mixed question authorization')
                    need(('sh130_pause_'+topic+'@from' in after) == (retry and offered),
                         'Pause crossed a topic or a controller')
                    if retry and offered:
                        expect.add(source)
                    else:
                        need('sh130_miss_'+topic+'@from' in after and
                             ('sh130_miss_human_'+topic+'@from' in after) ==
                             (current if offered else controller), 'Lost unpaid or unselected question')
                need(weight==(90 if expect else 60) and opened & {'sh222_fleet','sh222_terms'} == expect,
                     'Wrong source for a mixed pair')
        observed = (mod/'common/scripted_effects/sihai_covert78.txt').read_text(encoding='utf-8-sig')
        for topic in ('fleet','treaties'):
            for kind in ('miss_', 'miss_human_'):
                need(observed.count('remove_country_flag = sh130_'+kind+topic+'@root.spynetwork.target')==1,
                     'Question not cleared on a matched operation')
        print('16 paired two-topic windows and matched-operation cleanup checked.')
    print('Prior' if old else 'Revised', 'controller changed, second offer weights',
          '70 / 52.5, referral 90, paused' if old else '40 / 30, no referral, first miss',
          '| same controller retains both topic-specific retries')


if __name__ == '__main__':
    parser = ArgumentParser(description=__doc__)
    parser.add_argument('mods', nargs='+', type=Path)
    parser.add_argument('--before', type=Path)
    args = parser.parse_args()
    if args.before:
        check(args.before, True)
    for root in args.mods:
        check(root)
