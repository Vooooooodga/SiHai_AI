"""Read-only inventory of observed native proposal lifetimes. No game commands."""
import argparse
from collections import Counter, defaultdict
from pathlib import Path
import re

LINE = re.compile(r'\[(\d+\.\d+\.\d+)\] Log effect, .*?\. SIHAI(39|44|50|71|72|73|74|75|76|77|78|79|80)? (.+)$')
SESSION = re.compile(r'(?:START (0\.72\.[01]|0\.7[3456789]\.0|0\.80\.[012345678]) single player|NATIVE RESUME (0\.72\.[01]|0\.7[3456789]\.0|0\.80\.[012345678]))')
PACT = re.compile(r'PACT (?:signed (?:commercial|research|non_aggression|defensive|migration)|ended commercial)')
STEP = set(("annual counting defence deferred direction_ended expired feasible forecast hold "
            "input_lapsed input_ready input_wait invested investment_busy jobs no_direction "
            "no_project noncivil prerequisites prior_lock queue reopened reserve_choice "
            "reserve_lock reserved submitted survival treasury unresolved vote withdrawn").split())
STAFF = re.compile(r'STAFF (?:miner|farmer|technician|artisan|foundry) alternate colony selected')
MINE = {'MINE local balance rose', 'MINE local balance did not rise',
        'MINE more miners without local gain, prefer another site',
        'MINE local trend missing or conflicts with national income'}
LAB_START = {'engineering', 'society', 'combined'}
LAB_REVIEW = {'output_up', 'output_band', 'output_down', 'missing_base',
              'small_base', 'missing_output', 'field_unavailable'}
CIVIC_REVIEW = {'noagenda', 'ready', 'late', 'middle', 'early'}
CIVIC_EVENT = {'agenda', 'tradition'}
SIGNALS = {'LAB': LAB_START | LAB_REVIEW | {'tech_level'}, 'CIVIC': CIVIC_REVIEW | CIVIC_EVENT}
ID = re.compile(r'(?:[1-9]\d{2})(?:\.0+)?')
AXES = dict(civic='home', lab='lab', site='edge', claim='edge', firm='exchange', pact='exchange')
WAR = set('guard relief press repair supply hold prepare'.split())
CIVIL = set(AXES.values()) | set('cover_energy cover_food cover_minerals cover_consumer_goods'.split())
DOCTRINE = set("ward assimilation legion swarm purifier parliament technocracy".split())
AID = ("AID no eligible home reserve", "AID candidate with reserve", "AID watch opened",
       "AID left origin", "AID arrival observed", "AID observed combat",
       "AID reserve, route or capital veto", "INQUIRY frontier address retired")
# A booking, a hire and a change in net production are different observations.
# The game does not give these lines an annual proposal ID. Count separately.
ROLE = r'(?:miner|farmer|technician|artisan|foundry)'
JOB_STAGE = re.compile(r'JOBS (?:booking|300 redirect candidate|302 seek alternate) ' + ROLE)
JOB_FOLLOWUP = re.compile(r'STAFF 90 ' + ROLE + r' (?:employment and local balance higher|'
                          r'employment higher without local balance gain, (?:compare other sites|no redirect)|'
                          r'local balance comparison unavailable)')
JOB_REVIEW = re.compile(r'STAFF ' + ROLE + r' (?:booked day 360|day 360 (?:recovery, release site|'
                        r'balance gain unconfirmed|labour still missing|no additional restraint|'
                        r'changed capacity|capacity unavailable|prior episode unavailable))')
SITE_STAGE = re.compile(r'DEVELOPMENT (?:energy|minerals|food|alloys|consumer_goods|research) '
                        r'(?:start|encourage|caution|mixed|insufficient readings)')
JOB_EVENTS = {'JOBS completion', 'JOBS 60 employment and local balance above booking',
              'JOBS 60 no joint increase over booking', 'JOBS 105 colony confirmed',
              'JOBS 105 capital confirmed', 'JOBS 300 site or capacity unconfirmed',
              'JOBS 302 site or staffing decision unavailable', 'JOBS 302 no suitable local or redirect decision',
              'STAFF unresolved vacancy and deficit', 'STAFF 90 employment not higher',
              'STAFF 90 employment higher', 'STAFF followup day 90'}
SITE76 = re.compile(r'SITE (?:energy|minerals|food|alloys|consumer_goods|research) (?:local reading unavailable|conflicting returns)')
STAFF76 = re.compile(r'STAFF (?:miner|farmer|technician|artisan|foundry) (?:immediate gain lost, release provisional lock|require alternate after failed review)')
NOTICES76 = {'FRONT offensive permission withdrawn', 'FRONT relief permission spent',
             'AID retained original mandate', 'SITE open jobs, top-up withheld'}
LEVEL77 = re.compile(r'PROFILE [0-6] (?:match|mismatch)')
ACCOUNT77 = re.compile(r'ACCOUNT (?:energy|minerals|food|consumer_goods) (?:improving but due before review|repeated shortfall)')
IDEOLOGY77 = {'IDEOLOGY zero','IDEOLOGY nonzero','IDEOLOGY unavailable'}
ALERTS = {'CONTAINMENT '+stage for stage in (
    'independent confirmation', 'uncertain, refer to attention', 'contrary or ineligible',
    'pressure deferred without roll', 'partner review', 'pending independent review',
    'no eligible partner', 'invitation deferred', 'defensive review', 'pressure alert only', 'declined')}
# Legacy account lines end with the name of the observer. Never copy it.
BALANCE = re.compile(r'(ACCOUNT (?:observe|compare) (?:energy|food|minerals|consumer_goods)|'
                     r'RESOURCE (?:baseline|stalled|improving|nonnegative)) .+')
TRACK = {('75','DOCTRINE'),('71','PROPOSAL'),('71','CIVIL'),('39','ADVICE'),('39','VETO'),
         ('44','STEP'),('44','SELECT'),('44','ENACT'),('44','CHECKPOINT'),('72','HEARING'),
         ('72','INQUIRY'),('50','OBS'),('73','LAB'),('73','CIVIC')}


# 4.6.2 can render "LABEL $PARAM$" as "LABELvalue$". Accept only the
# first parameter of these five templates, with the emitting effect and
# literal arguments checked. In particular, CIVIC review labels are literals.
PARAMETERS = {
    ('77','PROFILE'): ('sihai_plan','sh_d77_profile',set('0123456')),
    ('77','ACCOUNT'): ('sihai_plan','sh_d35_compare',{'energy','food','minerals','consumer_goods'}),
    ('73','CIVIC'): ('sihai_civic73','sh_civic73_observe',CIVIC_EVENT),
    ('73','CIVIC_LATE'): ('sihai_civic73','sh_civic73_observe',CIVIC_EVENT),
    ('73','LAB'): ('sihai_lab73','sh_lab73_note',SIGNALS['LAB']),
}
EMITTER = re.compile(r'Log effect, common/scripted_effects/(\w+)\.txt:\d+ @ scripted effect (\w+) at ')
COMPACT = re.compile(r'(PROFILE|ACCOUNT|CIVIC_LATE|CIVIC|LAB)([a-z_]+|[0-6])\$(?= |$)')


def native_label(version, text, raw):
    if version not in ('73','77') or '$' not in text:
        return text
    compact = COMPACT.match(text)
    if not compact or (version, compact[1]) not in PARAMETERS:
        return text
    script, effect, allowed = PARAMETERS[version, compact[1]]
    emitter = EMITTER.search(raw)
    if not emitter or emitter.groups() != (script,effect) or compact[2] not in allowed:
        return text
    # Preserve the entire suffix for normal message and ticket validation.
    return compact[1] + ' ' + compact[2] + text[compact.end():]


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
        if inquiry[1][1] == 'purpose expired':
            return 'purpose_withdrawal' if len(rows)==4 else 'action_after_expiry'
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


def signal_context(core, when, tag, detail):
    # The day-150 snapshot may be logged on either side of CHECKPOINT.
    # A load can split a bill across epochs. Never join those automatically.
    starts = [(d,v) for d,t,v in core if t == 'ENACT']
    reviews = [d for d,t,v in core if t == 'CHECKPOINT']
    if not starts:
        return 'unpaired'
    if len(starts) != 1 or len(reviews) > 1 or starts[0][1] != tag.lower():
        return 'check_binding'
    elapsed = when - starts[0][0]
    if detail in LAB_REVIEW | CIVIC_REVIEW:
        if elapsed != 150 or reviews != [when]:
            return 'check_review'
    elif not 0 <= elapsed <= 150 or (detail in LAB_START and elapsed != 0):
        return 'check_window'
    return 'observed'


def input_path(batch):
    """Require the ordered evidence from a single epoch, including signoff."""
    events = [(d,v) for d,k,v in batch if k == 'STEP']
    names = [v for d,v in events]
    if not any(v == 'prerequisites' or v.startswith('input_') for v in names):
        return None
    if sum(k == 'PROPOSAL' for d,k,v in batch) != 1:
        return 'no_unique_origin'
    if names.count('prerequisites') != 1 or names.count('annual') != 1:
        return 'check_first_hearing'
    if 'input_wait' not in names:
        return 'no_wait_recorded'
    if (names.count('input_wait') != 1 or names[:3] != ['annual','prerequisites','input_wait']
            or len({d for d,v in events[:3]}) != 1):
        return 'check_wait_order'
    state = [v for v in names if v in ('input_ready','input_lapsed')]
    if len(state) > 1 or names.count('reopened') > 1 or names.count('submitted') > 1:
        return 'check_repeated_vote'
    votes = sum(k == 'ENACT' for d,k,v in batch)
    if state != ['input_ready']:
        if votes or any(v in names for v in ('reopened','submitted')):
            return 'check_unexpected_activity'
        if state:
            return 'mandate_lapsed'
        return 'withdrawn' if {'withdrawn','direction_ended'}.intersection(names) else 'no_resume_seen'
    i = names.index('input_ready')
    if i != 3 or not 0 <= events[i][0] - events[2][0] < 280:
        return 'check_resume_window'
    if 'reopened' not in names:
        if 'submitted' in names or votes:
            return 'check_unpaired_submission'
        return 'still_blocked' if {'expired','investment_busy'}.intersection(names) else 'no_slot_result'
    if names[i+1] != 'reopened' or events[i+1][0] != events[i][0]:
        return 'check_reopening'
    if 'submitted' not in names:
        return 'check_unpaired_enactment' if votes else 'no_submission_seen'
    if events[names.index('submitted')][0] != events[i][0]:
        return 'check_submission_day'
    if not votes:
        return 'submitted_no_enactment_seen'
    if votes != 1 or any(d < events[i][0] for d,k,v in batch if k == 'ENACT'):
        return 'check_enactment'
    return 'enactment_observed'


class SiteReadings:
    """Only adjacent in-game measurements. A repeated label is not a project ID."""
    start = re.compile(r'JOBS (booking|completion|60|300)(?: (.+))?')
    who = re.compile(r'JOBS (' + ROLE + r') (energy|minerals|food|consumer_goods|alloys) (.+)')
    values = re.compile(r'JOBS (capital|colony) assigned (\d+(?:\.\d+)?) free (\d+(?:\.\d+)?) '
                        r'balance (-?\d+(?:\.\d+)?) / (.+)')
    products = dict(technician='energy', miner='minerals', farmer='food',
                    artisan='consumer_goods', foundry='alloys')
    # A live .495 may log both the specific and the general comparison.
    comparisons = {(None,'JOBS 60 employment and local balance above booking'),
                   (None,'JOBS 60 no joint increase over booking'),
                   ('78','JOBS 60 neither measure higher')}

    def __init__(self):
        self.pending = None
        self.labels = {}
        self.rows = []
        self.gaps = 0

    def observe(self, epoch, stamp, number, raw, version, text):
        start = self.start.fullmatch(text) if not version else None
        if start:
            phase, expected = start.groups()
            if ((phase == 'booking' and expected in self.products and 'effect sh_meter47_queue at ' in raw)
                or (phase == 'completion' and expected is None and 'effect sh_jobs42_start at ' in raw)
                or (phase in ('60','300') and expected and 'Log effect, file: events/sihai_orders.txt line:' in raw)):
                self.gaps += int(self.pending is not None)
                self.pending = (epoch,stamp,number,phase,expected,None)
                return
        if not self.pending:
            return
        group, date, last, phase, expected, key = self.pending
        self.pending = None
        if (group != epoch or stamp != date or number != last+1 or
                'Log effect, common/scripted_effects/sihai_orders.txt:' not in raw or
                'effect sh_meter47_sample at ' not in raw):
            self.gaps += 1
            return
        if key is None:
            who = self.who.fullmatch(text)
            if who and not version:
                job, resource, pair = who.groups()
                if (self.products[job] == resource and pair.count(' / ') == 1 and
                        all(piece.strip() for piece in pair.split(' / ')) and
                        expected == (job if phase == 'booking' else None if phase == 'completion' else pair)):
                    self.pending = (epoch,stamp,number,phase,expected,(epoch,pair,job))
                    return
        elif phase == '60' and (version,text) in self.comparisons:
            self.pending = (epoch,stamp,number,phase,expected,key)
            return
        elif not version:
            sample = self.values.fullmatch(text)
            if sample and sample[5] == key[1].split(' / ')[1]:
                label = self.labels.setdefault(key,len(self.labels)+1)
                self.rows.append((epoch,stamp,label,key[2],phase,*sample.groups()[:4]))
                return
        self.gaps += 1

    def report(self):
        gaps = self.gaps + int(self.pending is not None)
        if self.rows or gaps:
            print('Adjacent readings only. Same label = matching names and job in one session, not a unique order.')
            print('session date label job phase site assigned open net')
            for row in self.rows:
                print(*row)
            print('Incomplete or interrupted samples',gaps)


def review(path):
    if path.name != 'game.log' or path.is_symlink() or not path.is_file():
        raise ValueError('Provide one regular game.log')
    readings = SiteReadings()
    epoch = 0
    previous = None
    rows = defaultdict(list)
    counts = Counter()
    pacts = Counter()
    late = Counter()
    signals = Counter()
    decisions = Counter()
    inputs = Counter()
    steps = Counter()
    with path.open(encoding='utf-8-sig') as stream:
        for num, raw in enumerate(stream,1):
            match = LINE.search(raw.rstrip())
            if not match:
                continue
            stamp, version, text = match.groups()
            if not version and SESSION.fullmatch(text):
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
            readings.observe(epoch,stamp,num,raw,version,text)
            text = native_label(version,text,raw)
            cells = text.split()
            if version == '80' or (not version and text.startswith(('MASK80 ', 'VASSALS80 '))):
                decisions[epoch,text] += 1
                continue
            if version == '79':
                if text.startswith('STELLAR planning active '):
                    decisions[epoch,'STELLAR planning active'] += 1
                elif text.startswith('DPE domestic shock '):
                    decisions[epoch,'DPE domestic shock'] += 1
                elif text in ('SUPPLY reduced margin withdrawal','SUPPLY guarded commodity refusal',
                              'SUPPLY guarded mineral refusal','STANCE eligible','STANCE retained',
                              'PARTNER proposed','PARTNER proposed staffed','PARTNER watched player proposed','PARTNER watched player proposed staffed',
                              'ANCHOR verify','ANCHOR unchanged','PARTNER staffed at review','PARTNER no posting observed deferred',
                              'PARTNER observed matching chapter','PARTNER observed matching finished',
                              'PARTNER observed matching cancelled','COUNCIL denouncement passed',
                              'COUNCIL denouncement failed','COUNCIL sanctions vote passed','COUNCIL sanctions vote failed'):
                    decisions[epoch,text] += 1
                else:
                    counts['unrecognised_79_record'] += 1
                continue
            if version == '78':
                if text in ('JOBS 60 neither measure higher', 'JOBS 105 local gain only',
                            'JOBS 105 neither measure higher twice', 'JOBS 105 mixed or incomplete',
                            'STATUS no registered AI'):
                    decisions[epoch,text] += 1
                else:
                    counts['unrecognised_78_record'] += 1
                continue
            if not version and text in ('JOURNAL return selected','JOURNAL return unlocked'):
                decisions[epoch,text] += 1
                continue
            if version == '77':
                if LEVEL77.fullmatch(text) or ACCOUNT77.fullmatch(text) or text in IDEOLOGY77:
                    decisions[epoch,text] += 1
                else:
                    counts['unrecognised_77_record'] += 1
                continue
            if version == '76':
                if SITE76.fullmatch(text) or STAFF76.fullmatch(text) or text in NOTICES76:
                    decisions[epoch,text] += 1
                else:
                    counts['unrecognised_76_record'] += 1
                continue
            if version == '75' and text in ('FRONT capital contact','FRONT renewed contact'):
                decisions[epoch,text] += 1
                continue
            if version == '72' and (JOB_REVIEW.fullmatch(text) or text == 'STAFF day 360 observation invalidated'):
                decisions[epoch,text] += 1
                continue
            if not version:
                balance = BALANCE.fullmatch(text)
                if balance:
                    decisions[epoch,balance[1]] += 1
                    continue
                if text in ALERTS or text == 'RESOURCE missing':
                    decisions[epoch,text] += 1
                    continue
                if text in JOB_EVENTS or JOB_STAGE.fullmatch(text) or JOB_FOLLOWUP.fullmatch(text) or SITE_STAGE.fullmatch(text):
                    decisions[epoch,text] += 1
                    continue
                # These callbacks can contain names. Report only the fixed label.
                for label in AID:
                    if text == label or text.startswith(label + ' '):
                        decisions[epoch,label] += 1
                        break
                continue
            if version == '74':
                if STAFF.fullmatch(text) or text in MINE:
                    decisions[epoch,text] += 1
                else:
                    counts['unrecognised_74_record'] += 1
                continue
            if version == '73' and cells and cells[0] in ('PACT','CIVIC_LATE'):
                # Only allow fixed callback labels. Never echo country details
                # or pair anonymous events with a previous bill.
                if PACT.fullmatch(text):
                    pacts[epoch,text] += 1
                elif len(cells) == 2 and cells[0] == 'CIVIC_LATE' and cells[1] in CIVIC_EVENT:
                    late[epoch,cells[1]] += 1
                else:
                    counts['malformed_line'] += 1
                    print('Malformed native record at line',num)
                continue
            if version == '73' and text.startswith(('LAB','CIVIC')) and cells[0] not in SIGNALS:
                counts['malformed_line'] += 1
                print('Malformed native record at line',num)
                continue
            if not cells or (version,cells[0]) not in TRACK:
                continue
            if text in ('INQUIRY concurrent','INQUIRY authority lost','CIVIL missing purpose','HEARING election',
                        'CIVIL incumbent review pending','CIVIL inconsistent context'):
                counts['unkeyed_'+text.replace(' ','_')] += 1
                continue
            if (len(cells) < 5 or not all(ID.fullmatch(c) for c in cells[-4:])
                    or (version == '75' and (len(cells) != 6 or cells[1] not in DOCTRINE))
                    or (cells[0] == 'STEP' and (len(cells) != 6 or cells[1] not in STEP))
                    or (version == '73' and (len(cells) != 6 or cells[1] not in SIGNALS[cells[0]]))):
                counts['malformed_line'] += 1
                print('Malformed native record at line',num)
                continue
            key = tuple(int(c.split('.')[0]) for c in cells[-4:])
            rows[epoch,key].append((when,cells[0],' '.join(cells[1:-4])))
    if not epoch or not (rows or pacts or late or decisions):
        raise ValueError('Missing supported 0.72.x/0.73.0/0.74.0/0.75.0/0.76.0/0.77.0/0.78.0/0.79.0/0.80.x session marker or native records')
    for (epoch_id,key), batch in rows.items():
        # Diagnostic observations cannot authorize, promote or rescind a bill.
        core = [row for row in batch if row[1] not in SIGNALS and row[1] not in ('STEP','DOCTRINE')]
        doctrine = [(d,v) for d,k,v in batch if k == 'DOCTRINE']
        if doctrine:
            origins = [d for d,k,v in core if k == 'PROPOSAL']
            if len(doctrine) == 1 and origins == [doctrine[0][0]]:
                signals[epoch_id,'DOCTRINE',doctrine[0][1],'proposal context only'] += 1
            else:
                counts['unmatched_or_duplicate_doctrine'] += 1
            if not core:
                continue
        for step in set(v for d,k,v in batch if k == 'STEP'):
            steps[epoch_id,step] += 1
        path_result = input_path(batch)
        if path_result:
            inputs[epoch_id,path_result] += 1
        if not core and all(k == 'STEP' for d,k,v in batch):
            counts['steps_without_origin'] += 1
            continue
        result = classify(core)
        counts[result] += 1
        print(epoch_id, *key, result, ' | '.join(f'{d-batch[0][0]:+d} {t} {v}'.rstrip() for d,t,v in batch))
        seen = set()
        for when,tag,detail in batch:
            if tag not in SIGNALS:
                continue
            if (tag,detail) in seen:
                counts['duplicate_signal'] += 1
                continue
            seen.add((tag,detail))
            context = signal_context(core,when,tag,detail)
            signals[epoch_id,tag,detail,context] += 1
    print('Observed records only. Missing evidence is not a failed order. No engine result inferred.')
    for name, count in sorted(counts.items()):
        print(name,count)
    for (segment,step), count in sorted(steps.items()):
        print('epoch',segment,'STEP',step,'distinct tickets',count)
    for (segment,status), count in sorted(inputs.items()):
        print('epoch',segment,'INPUT path',status,count)
    for (segment,decision), count in sorted(decisions.items()):
        print('epoch',segment,decision,'unkeyed observations',count)
    if signals:
        print('Distinct ticket observations per epoch and signal. Not project outcomes.')
        for (segment,tag,detail,context), count in sorted(signals.items()):
            print('epoch',segment,tag,detail,context,count)
    for (segment,detail), count in sorted(late.items()):
        print('epoch',segment,'CIVIC_LATE',detail,'unkeyed',count)
    if pacts:
        print('AI pair callbacks only. No UI counts, causal attribution or inferred terminations.')
        for (segment,description), count in sorted(pacts.items()):
            print('epoch',segment,description,count)

    readings.report()


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('game_log',type=Path)
    review(parser.parse_args().game_log)
