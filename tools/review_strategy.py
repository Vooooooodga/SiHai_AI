"""Read a single isolated game.log. No names, no fabricated inputs or decisions."""
import argparse
from collections import Counter
from pathlib import Path
import re

LINE = re.compile(r'\[(\d+\.\d+\.\d+)\] Log effect, .*?\. SIHAI(39|44|40)? (.+)$')
TICKET = re.compile(r'[1-9]\d{2}')
AXIS = {'civic':'home','lab':'lab','site':'edge','claim':'edge','pact':'exchange','firm':'exchange'}

def review(log):
    totals = Counter()
    rows = {}
    fronts = {}
    epoch = 0
    previous_ping = None
    issues = []
    with log.open(encoding='utf-8', errors='replace') as stream:
        for line in stream:
            match = LINE.search(line.strip())
            if not match:
                continue
            date, family, body = match.groups()
            cells = body.split()
            tag = cells[0]
            if not family:
                if body.startswith(('MASTER ', 'PLAN ENACT ', 'FRAME ', 'TASK ', 'PRIORITY ')):
                    width = 3 if body.startswith('PLAN ENACT ') else 2
                    totals[' '.join(cells[:width])] += 1
                continue
            if family == '44' and tag=='CARRY':
                totals['CARRY'] += 1
                continue
            if family == '40' and tag == 'PING':
                now = tuple(map(int,date.split('.')))
                if previous_ping and now <= previous_ping:
                    epoch += 1
                previous_ping = now
            if family == '40' or tag in ('BEGIN','END'):
                totals[tag] += 1
                continue
            if family == '39' and tag not in ('ROW','ADVICE','VETO','committed','front_clear','front_advantage','multiple_wars','war','thin','loss','bold','exposed','low','fragile','industry','exhausted'):
                continue
            # The first 0.44 candidate emitted escaped numeric fields in events.
            key = tuple(x.removeprefix('\\') for x in cells[-4:])
            if len(key)!=4 or not all(TICKET.fullmatch(x) for x in key):
                issues.append((date, 'unreadable ticket'))
                continue
            key = (epoch, *key)
            if tag == 'ROW':
                fronts[key] = set()
                if key in rows:
                    raise ValueError('reused ticket; attribution ambiguous')
                rows[key] = []
            if key not in rows:
                issues.append((date, 'unknown ticket'))
                continue
            events = rows[key]
            if family == '39' and tag not in ('ROW','ADVICE','VETO','committed'):
                fronts[key].add(tag)
                continue
            if tag == 'ADVICE' and cells[1] == 'press':
                facts = fronts[key]
                if not {'front_clear','war','industry'} <= facts or not facts.intersection({'front_advantage','bold'}) or facts.intersection({'multiple_wars','thin','loss','low','exposed','fragile','exhausted'}):
                    issues.append((date,'pressure without verified readiness (requires 0.46+)'))
            if family == '44':
                advice = [x[2] for x in events if x[1]=='ADVICE']
                if len(advice)!=1:
                    issues.append((date, 'missing or duplicated advice'))
                elif (tag=='SELECT' and cells[1]!=advice[0]) or (tag=='ENACT' and AXIS.get(cells[1])!=advice[0]):
                    issues.append((date, 'direction mismatch'))
                if tag=='CHECKPOINT' and not any(x[1]=='ENACT' for x in events):
                    issues.append((date, 'checkpoint without enactment'))
            events.append((date, tag, ' '.join(cells[1:-4])))
            totals[' '.join(cells[:-4])] += 1
    for i,(key,events) in enumerate(rows.items(),1):
        print(i, 'epoch', key[0]+1, ','.join(sorted(fronts[key])), ' | '.join(' '.join(e).strip() for e in events))
    for key,count in sorted(totals.items()):
        print(key, count)
    for date,issue in issues:
        print(date,issue)
    if issues or not rows:
        raise SystemExit('Missing or inconsistent evidence')
    print('Only observed records. Unlinked plans and missing follow-up remain unverified.')

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('game_log',type=Path)
    review(p.parse_args().game_log)
