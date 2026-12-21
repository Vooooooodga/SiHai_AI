"""Read-only inventory of observed native proposal lifetimes. No game commands."""
import argparse
from collections import Counter, defaultdict
from pathlib import Path
import re

LINE = re.compile(r'\[(\d+\.\d+\.\d+)\] Log effect, .*?\. SIHAI(39|44|50|71|72)? (.+)$')
ID = re.compile(r'(?:[1-9]\d{2})(?:\.0+)?')
AXES = dict(civic='home', lab='lab', site='edge', claim='edge', firm='exchange', pact='exchange')
WAR = set('guard relief press repair supply hold prepare'.split())
CIVIL = set(AXES.values()) | set('cover_energy cover_food cover_minerals cover_consumer_goods'.split())
TRACK = {('71','PROPOSAL'),('71','CIVIL'),('39','ADVICE'),('39','VETO'),
         ('44','SELECT'),('44','ENACT'),('44','CHECKPOINT'),('72','HEARING'),
         ('72','INQUIRY'),('50','OBS')}


def day(stamp):
    year, month, date = map(int, stamp.split('.'))
    if not (1 <= month <= 12 and 1 <= date <= 30):
        raise ValueError('Invalid log date')
    return (year*12 + month - 1)*30 + date - 1


def classify(rows):
    kinds = defaultdict(list)
    for when, tag, detail in rows:
        kinds[tag].append((when, detail))
    if not kinds['PROPOSAL']:
        return 'unpaired_after_load_or_missing_start'
    if len(kinds['PROPOSAL']) != 1 or rows[0][1] != 'PROPOSAL':
        return 'ambiguous_identifier'
    start = rows[0][0]
    decision = kinds['ADVICE'] + kinds['VETO'] + kinds['CIVIL']
    if not decision:
        return 'decision_not_observed'
    if len(decision) != 1 or decision[0][0] != start or len(rows) < 2 or rows[1][1] not in ('ADVICE','VETO','CIVIL'):
        return 'inconsistent_decision'
    if not kinds['ADVICE']:
        if len(rows) > 2:
            return 'activity_after_veto_or_deferral'
        return 'veto' if kinds['VETO'] else 'defer'
    axis = decision[0][1]
    if axis in WAR:
        if any(t != 'OBS' or not 0 <= d-start < 100 for d,t,_ in rows[2:]):
            return 'check_wartime_window'
        return 'posture_with_observations' if kinds['OBS'] else 'posture_only'
    if axis not in CIVIL or kinds['OBS']:
        return 'unexpected_advice'
    if axis.startswith('cover_'):
        return 'temporary_supply_advice' if len(rows) == 2 else 'unexpected_supply_followup'
    if any(len(kinds[k]) > 1 for k in ('SELECT','HEARING','ENACT','CHECKPOINT')):
        return 'multiple_civil_actions'
    if any(d != start+1 and d != start+80 for d,_ in kinds['HEARING']):
        return 'check_hearing_day'
    inquiry = kinds['INQUIRY']
    if inquiry:
        if inquiry[0] != (start,'wait') or len(inquiry) > 2:
            return 'check_inquiry_order'
        if len(inquiry) == 1:
            return 'wait_unresolved' if len(rows)==3 else 'early_action_during_wait'
        if inquiry[1][0] != start+80 or rows[3][1] != 'INQUIRY':
            return 'check_inquiry_window'
        if inquiry[1][1] in ('direct caution','partner caution'):
            return 'caution_withdrawal' if len(rows)==4 else 'action_after_caution'
        if inquiry[1][1] not in ('direct resume','unknown resume'):
            return 'unknown_inquiry_result'
    if not kinds['HEARING']:
        return 'no_hearing_observed' if not (kinds['ENACT'] or kinds['SELECT'] or kinds['CHECKPOINT']) else 'missing_hearing'
    hearing, state = kinds['HEARING'][0]
    if hearing-start != (80 if inquiry else 1):
        return 'check_hearing_day'
    if state == 'stopped':
        return 'hearing_stopped' if len(rows)==3+len(inquiry) else 'activity_after_stop'
    if state != 'permitted' or any(x != (hearing,axis) for x in kinds['SELECT']):
        return 'check_direction'
    if not kinds['ENACT']:
        return 'hearing_only' if not kinds['CHECKPOINT'] else 'unpaired_review'
    enact, purpose = kinds['ENACT'][0]
    if enact < hearing or AXES.get(purpose) != axis:
        return 'check_project_authority'
    if not kinds['CHECKPOINT']:
        return 'enacted_no_review_observed'
    review, result = kinds['CHECKPOINT'][0]
    if review-enact != 150 or result not in (purpose+'_progress','no_tracked_signal'):
        return 'check_project_review'
    return result


def review(path):
    if path.name != 'game.log' or path.is_symlink() or not path.is_file():
        raise ValueError('Provide one regular game.log')
    epoch = 0
    previous = None
    rows = defaultdict(list)
    counts = Counter()
    with path.open(encoding='utf-8-sig') as stream:
        for num, raw in enumerate(stream,1):
            match = LINE.search(raw.rstrip())
            if not match:
                continue
            stamp, version, text = match.groups()
            if not version and re.fullmatch(r'(?:START 0\.72\.[01] single player|NATIVE RESUME 0\.72\.[01])', text):
                epoch += 1
                previous = None
                continue
            if not epoch:
                continue
            when = day(stamp)
            if previous is not None and when < previous:
                epoch += 1
                counts['date_rollback_without_load_marker'] += 1
            previous = when
            cells = text.split()
            if not cells or (version,cells[0]) not in TRACK:
                continue
            if text in ('INQUIRY concurrent','INQUIRY authority lost','CIVIL missing purpose','HEARING election',
                        'CIVIL incumbent review pending','CIVIL inconsistent context'):
                counts['unkeyed_'+text.replace(' ','_')] += 1
                continue
            if len(cells) < 5 or not all(ID.fullmatch(c) for c in cells[-4:]):
                counts['malformed_line'] += 1
                print('Malformed native record at line',num)
                continue
            key = tuple(int(c.split('.')[0]) for c in cells[-4:])
            rows[epoch,key].append((when,cells[0],' '.join(cells[1:-4])))
    if not epoch or not rows:
        raise ValueError('Missing 0.72.x session marker or native records')
    for (epoch_id,key), batch in rows.items():
        result = classify(batch)
        counts[result] += 1
        print(epoch_id, *key, result, ' | '.join(f'{d-batch[0][0]:+d} {t} {v}'.rstrip() for d,t,v in batch))
    print('Observed records only. Missing evidence is not a failed order. No engine result inferred.')
    for name, count in sorted(counts.items()):
        print(name,count)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('game_log',type=Path)
    review(parser.parse_args().game_log)
