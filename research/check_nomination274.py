"""Reproduce the complete windows in the 50-year joint trial, without publishing game.log."""
from argparse import ArgumentParser
from collections import Counter, defaultdict
from pathlib import Path
import re
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'tools'))
from review_decisions import read_campaign


def check(log):
    _, rows, _ = read_campaign(log, require_new_trial=True)
    by_day = defaultdict(list)
    for day, message in rows:
        if 2200*360 <= day < 2250*360:
            by_day[day].append(message)
    if not by_day or max(by_day) < 2250*360-5:
        raise ValueError('Expected the complete 50-year joint observation')
    bids = [(t, *match.groups()) for t, messages in by_day.items() for s in messages
            if (match := re.fullmatch(r'SIHAI117 BID operation (.+) / (.+)', s))]
    # Probes name only the issuer, so reject any ambiguous origin.
    if len({(t, a) for t, a, _ in bids}) != len(bids):
        raise ValueError('Ambiguous same-day nomination by one issuer')

    def one(day, pattern):
        values = [m[1] for s in by_day.get(day, ()) if (m := re.fullmatch(pattern, s))]
        if len(values) != 1:
            raise ValueError(f'Expected one receipt on day {day}, got {len(values)}')
        return values[0]

    totals = defaultdict(Counter)
    for day, owner, target in bids:
        key = re.escape(owner+' / '+target)
        route = one(day, r'SIHAI144 BID (\w+) '+key)
        counts = totals[route]
        counts['bids'] += 1
        for topic in ('fleet', 'treaties'):
            counts[topic] += by_day[day].count(f'SIHAI129 NEED {topic} {owner} / {target}')
        for age in (30, 120, 225):
            counts[one(day+age, rf'SIHAI131 PROBE d{age} (\w+) country='+re.escape(owner))] += 1
        counts[one(day+241, r'SIHAI130 WINDOW (\w+) '+key)] += 1
        counts['created'] += sum(s == f'SIHAI92 CREATE nominated {owner} / {target}'
                                 for t in range(day, day+240) for s in by_day.get(t, ()))
    # Columns follow the published table. No country or target names leave the machine.
    fields = 'bids treaties fleet eligible country_gate resolved unmatched current created'.split()
    print('route', *fields)
    actual = {r: tuple(v[k] for k in fields) for r,v in totals.items()}
    for key, values in sorted(actual.items()):
        print(key, *values)
    if actual != {'native': (5,5,0,9,4,2,4,1,0), 'growing': (1,1,0,2,1,0,1,0,0),
                  'reserve': (3,3,2,7,2,0,3,0,0)}:
        raise ValueError('This log does not reproduce the archived joint trial')


if __name__ == '__main__':
    parser = ArgumentParser(description=__doc__)
    parser.add_argument('log', type=Path)
    check(**vars(parser.parse_args()))
