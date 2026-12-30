"""Reproduce the complete windows in the 50-year joint trial, without publishing game.log."""
from argparse import ArgumentParser
from collections import Counter, defaultdict
from pathlib import Path
import re
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'tools'))
from review_decisions import read_campaign


def coverage(by_day, bids):
    """Count named gather starts once. An ordered pair alone cannot establish causation."""
    launches, excluded = Counter(), {}
    for day, messages in by_day.items():
        for msg in messages:
            start = re.fullmatch(r'SIHAI122 OP created_probe (.+) / (.+)', msg)
            reason = re.fullmatch(r'SIHAI211 EXCLUDE (\w+) (.+) / (.+)', msg)
            if start:
                launches[(day, *start.groups())] += 1
            elif reason:
                key = (day, reason[2], reason[3])
                if key in excluded:
                    raise ValueError('Ambiguous receipt for one issuer, peer and day')
                excluded[key] = reason[1]
    if any(n != 1 for n in launches.values()) or not set(excluded) <= set(launches):
        raise ValueError('Unpaired exclusion or indistinguishable operation starts')
    who = {a for _,a,_ in bids}
    when = defaultdict(list)
    for day,a,b in bids:
        when[a,b].append(day)
    counts, offsets = Counter(), []
    for day,a,b in launches:
        if a == b or any(' / ' in name or '[' in name or name in ('不明帝国','Unknown Empire')
                         for name in (a,b)):
            raise ValueError('Missing or ambiguous country name')
        overlap = 'other_issuer' if a not in who else 'other_peer'
        if (a,b) in when:
            # Nearest bid, counted once even when the same pair was nominated repeatedly.
            delta = min((day-t for t in when[a,b]), key=lambda dt:(abs(dt),dt<0))
            offsets.append(delta)
            overlap = 'same_direction'
        counts[overlap,excluded.get((day,a,b),'other')] += 1
    return counts,sorted(offsets)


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
    snapshots=Counter()
    surrounding=[]
    for day, owner, target in bids:
        key = re.escape(owner+' / '+target)
        route = one(day, r'SIHAI144 BID (\w+) '+key)
        counts = totals[route]
        counts['bids'] += 1
        for topic in ('fleet', 'treaties'):
            counts[topic] += by_day[day].count(f'SIHAI129 NEED {topic} {owner} / {target}')
        samples=[one(day+age, rf'SIHAI131 PROBE d{age} (\w+) country='+re.escape(owner)) for age in (30,120,225)]
        counts.update(samples)
        outcome=one(day+241, r'SIHAI130 WINDOW (\w+) '+key)
        counts[outcome]+=1
        snapshots[samples.count('eligible'),outcome]+=1
        # These are independent policy reads, explicitly excluded while a
        # nomination is active. The absence of this tag says nothing about
        # other scoring paths. Deduplicate multiple previews of the same day.
        msg=f'SIHAI166 BID security country={owner} target={target}'
        seen=[delta for delta in range(-30,300) if msg in by_day.get(day+delta,())]
        if seen:
            surrounding.append(seen)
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

    print('Eligible samples per nomination vs. day-241 outcome',dict(snapshots))
    if snapshots!={(3,'unmatched'):2,(2,'unmatched'):6,(0,'current'):1}:
        raise ValueError('Recheck the eligibility samples for the same nomination')
    if surrounding!=[list(range(-25,0))+list(range(248,275))]:
        raise ValueError('Recheck the independent bid days across each nomination')
    print('One pair with independent security reads: 25 days before, 0 inside, 27 days after')
    starts, offsets = coverage(by_day,bids)
    expected = {('other_issuer','link'):19, ('other_issuer','war'):6, ('other_issuer','other'):2,
                ('other_peer','link'):2, ('same_direction','war'):2, ('same_direction','other'):1}
    print('Gather starts by issuer, target and first recorded exclusion',dict(starts))
    print('Same direction, creation minus nearest bid in game days',offsets)
    if starts!=expected or offsets!=[-6495,-3004,-1877]:
        raise ValueError('Recheck the historical direction and dates')


if __name__ == '__main__':
    parser = ArgumentParser(description=__doc__)
    parser.add_argument('log', type=Path)
    check(**vars(parser.parse_args()))
