"""Read a single isolated game.log. No names, no fabricated inputs or decisions."""
import argparse
from collections import Counter
from pathlib import Path
import re

LINE = re.compile(r'\[(\d+\.\d+\.\d+)\] Log effect, .*?\. SIHAI(39|44|40)? (.+)$')
TICKET = re.compile(r'[1-9]\d{2}')
AXIS = {'civic':'home','lab':'lab','site':'edge','claim':'edge','pact':'exchange','firm':'exchange'}

def civil_result(events):
    """One verdict per civil advice ticket, preserving every raw step below."""
    advice = [value for _,tag,value in events if tag == 'ADVICE']
    if len(advice) != 1 or advice[0] not in AXIS.values():
        return None
    outcome = 'unobserved'
    enacted = False
    for _, tag, value in events:
        if tag == 'ENACT':
            enacted = True
            outcome = 'enacted_no_checkpoint'
        elif enacted:
            # A later withdrawal cannot undo an observed vote. Even a
            # positive checkpoint is not evidence of project completion.
            if tag == 'CHECKPOINT':
                if value in ('civic_progress', 'lab_progress'):
                    outcome = 'enacted_progress_observed'
                elif outcome != 'enacted_progress_observed':
                    outcome = 'enacted_no_progress_signal'
        elif tag == 'STEP':
            # A new hearing supersedes the previous delay. Do not count
            # both the deferral and the outcome as separate proposals.
            if value in ('annual', 'reopened', 'feasible', 'submitted'):
                outcome = value + '_outcome_unobserved'
            else:
                outcome = value
        elif tag == 'REVIEW' and outcome in (
            'unobserved', 'annual_outcome_unobserved',
            'reopened_outcome_unobserved', 'feasible_outcome_unobserved',
            'submitted_outcome_unobserved'
        ):
            # Coarse annual reviews are fallback evidence only. Neither
            # REVIEW enacted nor a generic PLAN ENACT links a specific bill.
            outcome = 'review_' + value if value != 'enacted' else 'review_without_linked_vote'
    return outcome

def review(log):
    totals = Counter()
    rows = {}
    fronts = {}
    epoch = 0
    previous_ping = None
    challenge = {}
    receipts = set()
    batches = {}
    imported = set()
    batch_rows = Counter()
    last_observed = None
    issues = []
    with log.open(encoding='utf-8', errors='replace') as stream:
        for line in stream:
            # Only final-format receipts include a nonce. Never count a
            # generic import line as an observed decision for a country.
            finish = re.search(r'\[(\d+)\.(\d+)\.28\] Log effect, file: sihai39_(\d+)_(\d+)\.txt line: \d+\. SIHAI39_IMPORTED (.+)$',line.strip())
            if finish:
                slot = (epoch,int(finish[1]),int(finish[2]))
                if (slot in imported or batches.get(slot) != 'END'
                        or slot[1:] != (int(finish[3]),int(finish[4]))
                        or challenge.get(slot) != tuple(finish[5].split())):
                    issues.append((str(slot),'ambiguous import receipt'))
                else:
                    imported.add(slot)
                    last_observed = slot
            match = LINE.search(line.strip())
            if not match:
                continue
            date, family, body = match.groups()
            cells = body.split()
            tag = cells[0]
            if family == '40' and tag == 'PING':
                now = tuple(map(int,date.split('.')))
                if previous_ping and now <= previous_ping:
                    epoch += 1
                previous_ping = now
            year,month,day = map(int,date.split('.'))
            slot = (epoch,year,month)
            last_observed = slot
            if not family:
                if body.startswith(('MASTER ', 'PLAN ENACT ', 'FRAME ', 'TASK ', 'PRIORITY ')):
                    width = 3 if body.startswith('PLAN ENACT ') else 2
                    totals[' '.join(cells[:width])] += 1
                continue
            if family == '44' and tag=='CARRY':
                totals['CARRY'] += 1
                continue
            if family == '40' or tag in ('BEGIN','END'):
                nonce = tuple(cells[1:])
                if tag == 'PING':
                    if day != 2 or slot in challenge or len(nonce)!=4:
                        issues.append((date,'invalid challenge'))
                    challenge[slot] = nonce
                elif tag == 'ACK':
                    if day != 14 or slot in receipts or challenge.get(slot)!=nonce:
                        issues.append((date,'unmatched monthly receipt'))
                    else:
                        receipts.add(slot)
                elif nonce:
                    expected = None if tag=='BEGIN' else 'BEGIN'
                    if day!=14 or slot not in receipts or challenge.get(slot)!=nonce or batches.get(slot)!=expected:
                        issues.append((date,'invalid quarterly sequence'))
                    else:
                        batches[slot]=tag
                else:
                    issues.append((date,'untagged export boundary'))
                totals[tag] += 1
                continue
            if family == '39' and tag not in ('ADVICE','VETO'):
                if day != 14 or batches.get(slot) != 'BEGIN':
                    issues.append((date,'observation outside export'))
                if tag == 'ROW':
                    batch_rows[slot] += 1
                elif not batch_rows[slot]:
                    issues.append((date,'observation without row'))
            if family == '39' and tag not in ('ROW','ADVICE','VETO','committed','repair_review','lab_short','edge_short','front_clear','front_advantage','multiple_wars','war','thin','loss','bold','exposed','low','fragile','industry','exhausted'):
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
            if tag in ('ADVICE', 'VETO') and any(e[1] in ('ADVICE','VETO') for e in events):
                issues.append((date, 'multiple decisions for one ticket'))
            if tag in ('ADVICE','VETO') and 'repair_review' in fronts[key] and any(e[1]=='committed' for e in events):
                issues.append((date,'proposal sent during outstanding input review'))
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
                if tag == 'CHECKPOINT':
                    bills = [x[2] for x in events if x[1] == 'ENACT']
                    if not bills:
                        issues.append((date, 'checkpoint without enactment'))
                    elif cells[1] != 'no_tracked_signal' and cells[1] != bills[-1] + '_progress':
                        issues.append((date, 'checkpoint does not match enacted bill'))
            events.append((date, tag, ' '.join(cells[1:-4])))
            totals[' '.join(cells[:-4])] += 1
    outcomes = Counter()
    for i,(key,events) in enumerate(rows.items(),1):
        result = civil_result(events)
        if result:
            outcomes[result] += 1
        timeline = ' | '.join(' '.join(e).strip() for e in events)
        print(i, 'epoch', key[0]+1, ','.join(sorted(fronts[key])), timeline + (' | CIVIL ' + result if result else ''))
    for result,count in sorted(outcomes.items()):
        print('CIVIL',result,count)
    print('unconfirmed months',len(challenge.keys()-receipts))
    print('matched tagged imports',len(imported))
    print('tagged batches awaiting import',len(batches.keys()-imported))
    # An exported row is a request, not proof that Rust published an
    # order. The last observed month does not establish a clean game exit.
    for slot in sorted(batches.keys()-imported):
        phase = 'tail' if slot == last_observed else 'interior'
        if batches[slot] != 'END':
            reason = 'unfinished_export'
        elif batch_rows[slot]:
            reason = 'nonempty_export_unconfirmed'
        else:
            reason = 'empty_export_unconfirmed'
        print('BATCH', phase, reason, 'epoch',slot[0]+1,
              f'{slot[1]}.{slot[2]:02}', 'rows',batch_rows[slot])
    print('accepted civil without observed enactment',sum(
        any(e[1]=='ADVICE' and e[2] in AXIS.values() for e in ev)
        and not any(e[1]=='ENACT' for e in ev) for ev in rows.values()))
    for key,count in sorted(totals.items()):
        print(key, count)
    for date,issue in issues:
        print(date,issue)
    if issues:
        raise SystemExit('Missing or inconsistent evidence')
    if batches.keys()-imported or challenge.keys()-receipts:
        raise SystemExit('Incomplete receipts. No inference about game exit or command execution.')
    if not rows:
        raise SystemExit('Missing or inconsistent evidence')
    print('Only observed records. Unlinked plans and missing follow-up remain unverified.')

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('game_log',type=Path)
    review(p.parse_args().game_log)
