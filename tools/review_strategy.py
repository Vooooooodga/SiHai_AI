"""Review isolated game records. No names, no fabricated inputs or decisions."""
import argparse
from collections import Counter
from pathlib import Path
import re

LINE = re.compile(r'\[(\d+\.\d+\.\d+)\] Log effect, .*?\. SIHAI(39|44|40|43|50|58|65|68|69)? (.+)$')
TICKET = re.compile(r'[1-9]\d{2}')
RETURN_MARKER = re.compile(
    r'\[(\d+)\.(\d+)\.(\d+)\] Log effect, file: sihai39_(\d+)_(\d+)\.txt line: 1\. '
    r'(SIHAI65_HELD|SIHAI68_HELD|SIHAI69_IDLE|SIHAI43_SKIP_OLD_BATCH)$')
AXIS = {'civic':'home','lab':'lab','site':'edge','claim':'edge','pact':'exchange','firm':'exchange'}

POSTURES = {'guard','relief','press','repair','supply','hold','prepare'}
OBSERVATIONS = {
    'guard_yard_queued', 'guard_yard_added',
    'guard_declined', 'guard_battle', 'guard_ship', 'guard_port_module', 'relief_watch',
    'relief_departure', 'relief_unconfirmed', 'relief_arrival', 'relief_battle',
    'prepare_ship', 'repair_ship', 'press_battle',
}
ABSTENTIONS = {'conflicting_context','conflicting_aims','pending_review',
               'unknown_deficit','no_viable_direction'}

def posture_result(events):
    """Report the strongest evidence, not the most optimistic interpretation."""
    seen = {value for _,tag,value in events if tag=='OBS'}
    for stage in ('relief_battle','relief_arrival','relief_unconfirmed','relief_departure',
                  'relief_watch','guard_battle','press_battle','guard_port_module',
                  'guard_yard_added','guard_ship','guard_yard_queued',
                  'prepare_ship','repair_ship','guard_declined'):
        if stage in seen:
            return stage
    return 'withdrawn_without_observation' if any(t=='RETIRE' for _,t,_ in events) else 'unobserved'

# Each completed row authorizes only one family of recommendations.
FRONT_STATUS = {'front_free','front_busy','aid_kept'}
COVERS = {'cover_energy','cover_minerals','cover_food','cover_consumer_goods'}
DIRECTIONS = {
    'civil': set(AXIS.values()) | COVERS, 'war': {'guard', 'press', 'relief'},
    'muster': {'hold', 'prepare'}, 'recover': {'supply', 'repair'},
}

def game_day(stamp):
    year,month,day = map(int,stamp.split('.'))
    if not (1 <= month <= 12 and 1 <= day <= 30):
        raise ValueError('invalid game date')
    return (year*12+month-1)*30+day-1

def civil_result(events):
    """One verdict per civil advice ticket, preserving every raw step below."""
    advice = [value for _,tag,value in events if tag == 'ADVICE']
    if len(advice) == 1 and advice[0] in COVERS:
        return next((v for _,t,v in events if t=='COVER'),advice[0]+'_unobserved')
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
                if value in ('civic_progress', 'lab_progress', 'site_progress', 'firm_progress', 'pact_progress','claim_progress'):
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

# Evidence requests are scenario-specific. A missing battle is not itself
# a parser error or a broken plan. Do not infer actions from aggregate logs.
EVIDENCE = ('civil_progress', 'supply_review', 'production_review', 'production_enacted',
            'staffing_review', 'staffing_enacted', 'question_review', 'question_inquiry',
            'exchange_firm', 'exchange_pact',
            'site_colony', 'site_post', 'site_mega','claim_same_rival',
            'guard_battle', 'press_battle', 'guard_yard_queued', 'guard_yard_added',
            'relief_arrival', 'relief_battle', 'press_reassessment', 'relief_reassessment')

OUTPUTS = {'yield_energy','yield_minerals','yield_food','yield_alloys','yield_consumer_goods'}
VACANCIES = {'vacant_' + tag[6:] for tag in OUTPUTS}
FORUM = {'trade_federation','trade_contract','trade_assembly'}
TRADE = FORUM | {'trade_firm','trade_pact','trade_uncertain','trade_mutual'}
SITES = {'colony','post','mega'}
SITE_INPUTS = {'site_'+v for v in SITES} | {'site_'+v+'_unclear' for v in SITES} | {
    'site_inward','site_small','site_minerals','site_review','site_claim','site_repeat','site_costly'}

def site_record(tag, value, date, events, inputs, line):
    """Correlate one project. An accepted suggestion is not a vote or a build."""
    if (value not in SITES and not (tag=='PROJECT' and value=='claim' and 'site_review' in inputs)
            or [v for _,t,v in events if t=='ADVICE'] != ['edge']):
        return False
    if any(t==tag for _,t,_ in events):
        return False
    source = 'bridge' if tag=='PROJECT' else 'plan'
    if f'] Log effect, common/scripted_effects/sihai_{source}.txt:' not in line.replace('\\','/'):
        return False
    prior = [(t,v) for _,t,v in events if t in ('PROJECT','PURPOSE','WORK')]
    if tag=='PROJECT':
        return (not prior and 'site_'+value in inputs and 'settle' in inputs
                and not inputs & {'bio_hulls','low'} and events[-1]==(date,'ADVICE','edge'))
    enacted = [d for d,t,v in events if t=='ENACT' and v=='site']
    if len(enacted)!=1 or any(t=='CHECKPOINT' for _,t,v in events):
        return False
    if tag=='PURPOSE':
        return (not prior or prior==[('PROJECT',value)]) and enacted[0]==date
    return (prior in ([('PURPOSE',value)],[('PROJECT',value),('PURPOSE',value)])
            and 0<=game_day(date)-game_day(enacted[0])<=150)

def supported_input(facts, axis):
    # Only verify that the reported preference is backed by this country's
    # own observation. Do not reconstruct scores or predict another choice.
    if len(facts & OUTPUTS)!=1 or facts & {'committed','low','fragile'}:
        return False
    if axis=='home':
        return 'yield_minerals' in facts or ('yield_food' in facts and 'bio_hulls' not in facts)
    if axis=='lab':
        return ('research' in facts and 'lab_short' not in facts
                and not {'vacant_consumer_goods','vacant_energy'} & facts
                and ('yield_consumer_goods' in facts or {'yield_energy','surplus'} <= facts))
    if axis=='edge':
        good = 'yield_food' if 'bio_hulls' in facts else 'yield_alloys'
        unavailable = {'vacant_food'} if 'bio_hulls' in facts else {'vacant_minerals','vacant_alloys'}
        return ('settle' in facts and 'edge_short' not in facts and good in facts
                and not (unavailable | {'vacant_energy'}) & facts)
    return False

DATE_SOURCE = re.compile(
    r'\b(?:sihai_runtime\.txt|sh_runtime\w*|sihai(?:39|40)_\d+_\d+\.txt)\b', re.I)
CURRENT_SCOPE = re.compile(r'\s*current scope:\s*([a-z_]{1,48})\s*', re.I)
MISSING_FILE = re.compile(
    r'\b(?:(?:could not|cannot|failed to) (?:open|find|load) file|file not found|no such file)\b', re.I)
MOD_FILE = re.compile(r'\bsihai(?:\w*\.(?:txt|mod|yml)\b|[/\\])', re.I)

def scope_errors_clean(log):
    """Check error.log even when a failed date command never emitted a PING."""
    if log.name!='game.log':
        raise SystemExit('Expected game.log as the anchor for error.log')
    path=log.with_name('error.log')
    scopes=Counter()
    pending=False
    missing=0
    try:
        if path.parent.is_symlink() or path.is_symlink() or not path.is_file():
            raise SystemExit('Cannot verify date commands: missing or invalid sibling error.log')
        with path.open(encoding='utf-8-sig',errors='replace') as stream:
            for line in stream:
                # Attribute only the immediately following scope line. Nested
                # calls can mention several SiHai files in one engine error.
                if pending:
                    scope=CURRENT_SCOPE.fullmatch(line)
                    scopes[scope[1].lower() if scope else 'unknown']+=1
                pending='wrong scope' in line.lower() and DATE_SOURCE.search(line) is not None
                if MISSING_FILE.search(line) and MOD_FILE.search(line):
                    missing+=1
    except OSError:
        raise SystemExit('Cannot verify date commands: unreadable sibling error.log') from None
    if pending:
        scopes['unknown']+=1
    print('SiHai date-command scope errors',sum(scopes.values()),'missing file records',missing)
    for scope,count in sorted(scopes.items()):
        print('Current scope',scope,count)
    return not scopes and not missing

def read_summary(log):
    if log.name!='game.log' or log.parent.name!='logs':
        raise SystemExit('Expected logs/game.log inside a finished isolated session')
    path=log.parent.parent/'sihai-session.txt'
    if path.is_symlink() or not path.is_file() or path.stat().st_size>16384:
        raise SystemExit('Missing or invalid local coordinator report')
    fields={}
    for line in path.read_text(encoding='utf-8').splitlines():
        key,sep,value=line.partition('=')
        if not sep or not key or key in fields:
            raise SystemExit('Incomplete or duplicate summary field')
        fields[key]=value
    if not re.fullmatch(r'\d+\.\d+\.\d+',fields.get('version','')):
        raise SystemExit('Missing version in session report')
    return fields

def check_summary(fields, expected, windows):
    """Compare one finished coordinator report to its sibling game log."""
    if tuple(map(int,fields['version'].split('.'))) >= (0,69,0):
        expected.update(windows)
        # The log contains no OS read boundaries. Verify bounds only.
        for key,total in [('wait_in_request_read','waiting_on_15'),('miss_in_request_read','unconfirmed_on_21')]:
            value=fields.get(key,'')
            if not re.fullmatch(r'[0-9]{1,10}',value) or int(value)>windows[total]:
                raise SystemExit('Invalid observation count for '+key)
    elif any(windows.values()):
        raise SystemExit('Late confirmation window in an older session')
    if fields.get('plugin') not in ('win64-mt','arm64-six','arm64-distance-only'):
        raise SystemExit('Unverified plugin or exit')
    if fields.get('entry')=='menu':
        expected.update(plugin='win64-mt',menu_saves='detached')
    elif fields.get('entry')=='mac-playtest':
        if (tuple(map(int,fields['version'].split('.'))) < (0,70,0)
                or fields.get('plugin') not in ('arm64-six','arm64-distance-only')):
            raise SystemExit('Unverified Mac playtest entry')
        expected.update(menu_saves='detached')
    elif fields.get('entry') not in ('isolated-new','isolated-resume') or 'menu_saves' in fields:
        raise SystemExit('Unrecognized entry or save mode')
    expected.update(shutdown='game exit verified',planning='ended; check session log for earlier partial batches',
                    unverified_row_counts=0,withheld_frames=0,partial_settlements=0,interrupted_quarters=0,
                    superseded_proposals=0,expired_returns=0)
    bad=sorted(k for k,v in expected.items() if fields.get(k)!=str(v))
    if bad:
        raise SystemExit('Session incomplete or inconsistent: '+', '.join(bad))
    print('Coordinator and game records agree for',fields['version'],fields['entry'],fields['plugin'])

def review(log, require_planner=False, required=(), require_readiness=False, require_commitment=False,
           check_session=False, receipts_only=False):
    require_readiness |= require_commitment
    require_planner |= require_readiness or check_session
    require_sizes = check_session
    sizes,expired,bookends={},{},[]
    scope_ok = not check_session or scope_errors_clean(log)
    summary = read_summary(log) if check_session else None
    # One file is read on two dates from 0.70 onward. All decisions,
    # annotations and the final import must still be from a single read.
    delivery_days = {}
    placeholders = {}
    # A resumed campaign may lack a START. Use the paired report if
    # present. Later version records must also agree on the protocol.
    protocols = set()
    if summary:
        protocols.add(tuple(map(int,summary['version'].split('.'))) >= (0,70,0))
    ack_days, reset_days, wait_slots, missed_slots = {}, {}, set(), set()
    announced_version=None
    totals = Counter()
    rows = {}
    fronts = {}
    epoch = 0
    previous_ping = None
    last_confirmed = None
    challenge = {}
    receipts = set()
    probes, returns, reanchors, restored = set(), set(), set(), set()
    paused = False
    last_request = None
    return_for_request = None
    batches = {}
    imported = set()
    batch_rows = Counter()
    plans = {}
    passed = Counter()
    answered = Counter()
    follow = {}
    supported = {}
    linked_inputs = set()
    open_rows = {}
    modes = {}
    completed_rows = set()
    last_observed = None
    issues = []
    if not scope_ok:
        issues.append(('error.log','date-command scope errors or missing SiHai files'))

    def in_delivery(slot, day):
        if (day not in (28,29) or slot != last_request or slot in expired
                or slot in placeholders or slot not in receipts):
            return False
        if day == 29:
            protocols.add(True)
            if slot not in sizes:
                return False
        return delivery_days.setdefault(slot,day)==day

    with log.open(encoding='utf-8', errors='replace') as stream:
        for line in stream:
            line = line.replace('common\\scripted_effects\\','common/scripted_effects/',1)
            marker = RETURN_MARKER.search(line.rstrip())
            if marker:
                y,m,d,fy,fm = map(int,marker.groups()[:5])
                slot = (epoch,y,m)
                label = marker[6]
                if (d not in (28,29) or m not in (2,5,8,11) or (y,m)!=(fy,fm)
                        or slot in delivery_days or slot in returns):
                    issues.append((str(slot),'invalid return placeholder'))
                    continue
                if d==29:
                    protocols.add(True)
                if slot in placeholders:
                    if placeholders[slot]!=(label,28) or d!=29:
                        issues.append((str(slot),'inconsistent return placeholder'))
                elif label=='SIHAI68_HELD':
                    issues.append((str(slot),'country count not verified, delivery withheld'))
                else:
                    totals[{'SIHAI65_HELD':'activation unconfirmed, frame withheld',
                            'SIHAI69_IDLE':'no activation, idle quarter',
                            'SIHAI43_SKIP_OLD_BATCH':'load superseded a previous quarter'}[label]] += 1
                placeholders[slot]=(label,d)
                continue
            # Only final-format receipts include a nonce. Never count a
            # generic import line as an observed decision for a country.
            finish = re.search(r'\[(\d+)\.(\d+)\.(\d+)\] Log effect, file: sihai39_(\d+)_(\d+)\.txt line: \d+\. SIHAI39_IMPORTED (.+)$',line.strip())
            if finish:
                slot = (epoch,int(finish[1]),int(finish[2]))
                if (slot in imported or slot in expired or batches.get(slot) != 'END'
                        or (slot in sizes and slot not in plans)
                        or slot[1:] != (int(finish[4]),int(finish[5]))
                        or challenge.get(slot) != tuple(finish[6].split())
                        or not in_delivery(slot,int(finish[3]))):
                    issues.append((str(slot),'ambiguous import receipt'))
                else:
                    imported.add(slot)
                    last_observed = slot
            match = LINE.search(line.strip())
            if not match:
                if not finish and re.search(r'\] Log effect, .*?\. SIHAI(?:50|58|65|68|69|65_HELD|68_HELD|69_IDLE|43_SKIP_OLD_BATCH|39_IMPORTED|39 (?:ADVICE|VETO|trade_\w+|site_\w+)|44 (?:EXCHANGE|QUESTION|PROJECT|PURPOSE|WORK|CLAIM))(?:\s|$)', line):
                    issues.append(('?', 'incomplete observation or receipt'))
                continue
            date, family, body = match.groups()
            cells = body.split()
            tag = cells[0]
            if family in ('39','50') and '] Log effect, common/scripted_effects/sihai_bridge.txt:' not in line.replace('\\','/'):
                issues.append((date,'unexpected bridge source'))
                continue
            if family == '43':
                if body == 'DISCARD_TRACE':
                    totals['saved trace discarded'] += 1
                if body == 'REANCHOR':
                    totals['fresh handshake requested'] += 1
                    y,m,d = map(int,date.split('.'))
                    at=(epoch,y,m)
                    if (d not in (14,20) or at not in challenge or at!=last_request or at in reanchors
                            or at in receipts or at in probes or at in missed_slots or (d==14 and at in wait_slots)
                            or '] Log effect, common/scripted_effects/sihai_runtime.txt:' not in line
                            or f'file: sihai40_{y}_{m}.txt line: 1. SIHAI43 REANCHOR' not in line):
                        issues.append((date,'re-anchor outside a fresh challenge'))
                    reset_days[at]=d
                    reanchors.add((epoch,y,m))
                # A forward load also invalidates prior military tickets.
                if body == 'RESUME' and 'sihai_start.txt line:' in line:
                    if previous_ping is not None:
                        epoch += 1
                    previous_ping = None
                    last_request = return_for_request = None
                    last_confirmed = None
                    last_observed = None
                continue
            if family == '50' and (tag != 'OBS' or len(cells) != 6 or cells[1] not in OBSERVATIONS):
                issues.append((date,'invalid posture observation'))
                continue
            if family == '44' and tag in ('ADVICE', 'VETO', 'OBS', 'ROW', 'PASS', 'RETIRE', 'PLAN', 'SUPPORT'):
                issues.append((date,'wrong record family'))
                continue
            if family == '40' and tag == 'PING':
                now = tuple(map(int,date.split('.')))
                month_id = now[0]*12 + now[1]
                if previous_ping and now <= previous_ping:
                    epoch += 1
                    last_confirmed = None
                elif last_confirmed is not None and month_id > last_confirmed + 2:
                    print('Forward gap before',date,'months since last ACK',month_id-last_confirmed)
                    epoch += 1
                    last_confirmed = None
                previous_ping = now
            year,month,day = map(int,date.split('.'))
            slot = (epoch,year,month)
            last_observed = slot
            if family is None and tag=='START' and len(cells)==4:
                announced_version=cells[1]
            if family=='69':
                if (len(cells)!=5 or slot!=last_request or challenge.get(slot)!=tuple(cells[1:])
                        or slot in receipts or slot in probes or slot in missed_slots or slot in reanchors
                        or '] Log effect, common/scripted_effects/sihai_runtime.txt:' not in line
                        or 'file:  line: 1. SIHAI69 ' not in line):
                    issues.append((date,'invalid pending request or source'))
                elif tag=='WAIT' and day==15 and slot not in wait_slots:
                    wait_slots.add(slot)
                elif tag=='MISS' and day==21:
                    missed_slots.add(slot)
                else:
                    issues.append((date,'duplicate or mistimed pending request'))
                continue
            if family=='68':
                require_sizes = require_planner = True
                if (month not in (2,5,8,11) or slot not in challenge or slot in expired
                        or tuple(cells[-4:])!=challenge[slot]):
                    issues.append((date,'wrong return authorization'))
                    continue
                if tag=='SIZE':
                    if (len(cells)!=6 or day!=ack_days.get(slot) or slot in sizes or slot in open_rows
                            or batches.get(slot)!='BEGIN'
                            or '] Log effect, common/scripted_effects/sihai_bridge.txt:' not in line
                            or f'file: sihai40_{year}_{month}.txt line: 1. SIHAI68 SIZE ' not in line
                            or not re.fullmatch(r'[0-9]{1,3}(?:\.0+)?',cells[1])
                            or int(cells[1].split('.')[0])!=batch_rows[slot] or batch_rows[slot]>512):
                        issues.append((date,'mismatched country count or source'))
                    else:
                        sizes[slot]=batch_rows[slot]
                elif (tag=='OVERDUE' and len(cells)==5 and day in (29,30) and slot not in imported
                      and slot==last_request and slot not in probes and slot not in missed_slots
                      and slot not in delivery_days and slot not in plans and not answered[slot]
                      and '] Log effect, common/scripted_effects/sihai_runtime.txt:' in line
                      and 'file:  line: 1. SIHAI68 OVERDUE ' in line):
                    expired[slot]=day
                    protocols.add(day==30)
                else:
                    issues.append((date,'invalid return deadline or sequence'))
                continue
            if family=='65':
                if (tag not in ('PROBE','RETURN') or len(cells)!=5 or slot != last_request
                        or slot in receipts or challenge.get(slot)!=tuple(cells[1:])):
                    issues.append((date,'unmatched diagnostic receipt'))
                    continue
                if tag=='PROBE':
                    if (day not in (14,20) or slot in missed_slots or (day==14 and slot in wait_slots)
                            or slot in probes or slot in reanchors or '] Log effect, common/scripted_effects/sihai_runtime.txt:' not in line
                            or f'file: sihai40_{year}_{month}.txt line: 1. SIHAI65 PROBE ' not in line):
                        issues.append((date,'unexpected or duplicate diagnostic echo'))
                        continue
                    probes.add(slot)
                    paused = True
                else:
                    if (day not in (28,29) or month not in (2,5,8,11) or slot not in probes or slot in returns
                            or slot in placeholders or slot in expired
                            or f'] Log effect, file: sihai39_{year}_{month}.txt line: 1. SIHAI65 RETURN ' not in line):
                        issues.append((date,'invalid or repeated diagnostic return'))
                        continue
                    returns.add(slot)
                    if day==29:
                        protocols.add(True)
                totals['diagnostic '+tag] += 1
                continue
            if not family:
                start = re.match(r'^(?:START|REGISTER|UPGRADE) (\d+)\.(\d+)\.',body)
                if start:
                    protocols.add(tuple(map(int,start.groups())) >= (0,70))
                if start and tuple(map(int,start.groups())) >= (0,58):
                    require_planner = True
                if start and tuple(map(int,start.groups())) >= (0,61):
                    require_readiness = True
                if start and tuple(map(int,start.groups())) >= (0,64):
                    require_commitment = True
                if start and tuple(map(int,start.groups())) >= (0,68):
                    require_sizes = True
                # Report only counts for observations that have no unique
                # proposal ID. Do not associate different countries by name.
                source=line.replace('\\','/')
                if (body=='WATCH local experience without attack'
                        and '] Log effect, file: events/sihai_response.txt line:' in source):
                    totals[body]+=1
                if (body=='OUTLOOK prior colony exposure'
                        and '] Log effect, common/scripted_effects/sihai_outlook.txt:' in source):
                    totals[body]+=1
                if tag=='REFIT':
                    if ('] Log effect, common/scripted_effects/sihai_refit.txt:' in source
                            and re.fullmatch(r'REFIT observing [a-z_]+ for \d{3,4} days',body)):
                        totals[body]+=1
                    if '] Log effect, file: events/sihai_refit.txt line:' in source:
                        kind=body.partition(' country=')[0]
                        if kind in ('REFIT same family launched during war','REFIT postwar replacement priority',
                                    'REFIT same family launched during handoff','REFIT postwar upgrade priority',
                                    'REFIT current launch still in service','REFIT no current launch in service',
                                    'REFIT same family launched in priority','REFIT hull launched before review',
                                    'REFIT same family launched after priority without order attribution',
                                    'REFIT no national hull remains after earlier launch'):
                            totals[kind]+=1
                if (tag=='STAFF' and '] Log effect, common/scripted_effects/sihai_orders.txt:' in source
                        and re.fullmatch(r'STAFF 90 (technician|miner|farmer|artisan|foundry) '
                            r'(employment and local balance higher|local balance comparison unavailable|'
                            r'employment higher without local balance gain, (compare other sites|no redirect))',body)):
                    totals[body]+=1
                if body in ('JOURNAL visit selected', 'JOURNAL visit considered', 'JOURNAL inconclusive'):
                    totals[body] += 1
                # Local samples are anonymous counts, never proof that two
                # orders belonged to the same empire or caused production.
                if tag=='JOBS':
                    source = line.replace('\\','/')
                    if '] Log effect, common/scripted_effects/sihai_orders.txt:' in source:
                        sample = re.fullmatch(r'JOBS (capital|colony) assigned (\d+(?:\.\d+)?) free (\d+(?:\.\d+)?) balance -?\d+(?:\.\d+)? / .+', body)
                        if sample:
                            totals['JOBS '+sample[1]+' samples'] += 1
                            if float(sample[2])==0 and float(sample[3])>0:
                                totals['JOBS '+sample[1]+' vacant without workers'] += 1
                        elif body in ('JOBS assigned no increase','JOBS assigned increased',
                                     'JOBS 60 employment and local balance above booking',
                                     'JOBS 60 no joint increase over booking','JOBS incomplete measurement'):
                            totals[body] += 1
                    if ('] Log effect, file: events/sihai_projects.txt line:' in source
                            and body in ('JOBS 105 capital confirmed','JOBS 105 colony confirmed')):
                        totals[body] += 1
                if body.startswith(('MASTER ', 'PLAN ENACT ', 'FRAME ', 'TASK ', 'PRIORITY ', 'EMERGENCY first clear ')):
                    width = 3 if body.startswith(('PLAN ENACT ', 'EMERGENCY first clear ')) else 2
                    totals[' '.join(cells[:width])] += 1
                continue
            if family == '58':
                require_planner = True
                if tag in ('PLAN','PASS','SUPPORT'):
                    source = rf'\[{re.escape(date)}\] Log effect, file: sihai39_{year}_{month}\.txt line: \d+\. SIHAI58 '
                    if (not re.search(source, line) or slot in plans or slot in imported
                            or batches.get(slot)!='END' or answered[slot] or not in_delivery(slot,day)):
                        issues.append((date,'invalid planner report source, sequence or date'))
                        continue
                    if tag=='PLAN':
                        if (len(cells)!=7 or not all(re.fullmatch(r'[0-9]{1,3}',v) for v in cells[1:3])
                                or challenge.get(slot)!=tuple(cells[3:])
                                or int(cells[2])!=passed[slot]
                                or int(cells[1])+int(cells[2])!=batch_rows[slot]):
                            issues.append((date,'planner count or nonce mismatch'))
                        else:
                            plans[slot]=int(cells[1])
                        continue
                    if len(cells)!=6 or (tag=='PASS' and cells[1] not in ABSTENTIONS):
                        issues.append((date,'invalid proposal annotation'))
                        continue
                elif '] Log effect, common/scripted_effects/sihai_bridge.txt:' not in line.replace('\\','/'):
                    issues.append((date,'unexpected military feedback source'))
                    continue
                elif tag=='FOLLOW':
                    if (len(cells)!=10 or cells[1] not in ('press','relief') or day!=ack_days.get(slot)
                            or batches.get(slot)!='BEGIN' or not all(TICKET.fullmatch(c) for c in cells[2:])):
                        issues.append((date,'invalid military follow-up'))
                        continue
                    old = (epoch,*cells[2:6])
                    new = (epoch,*cells[6:])
                    prior = rows.get(old,())
                    accepted = [when for when,t,v in prior if t=='ADVICE' and v==cells[1]]
                    signal = 'press_battle' if cells[1]=='press' else 'relief_arrival'
                    if (old==new or new in follow or open_rows.get(slot)!=new or modes.get(new)!='war'
                            or len(accepted)!=1 or not 0<game_day(date)-game_day(accepted[0])<100
                            or any(t=='RETIRE' for _,t,_ in prior)
                            or not any(t=='OBS' and v==signal and game_day(when)<=game_day(date)
                                       for when,t,v in prior)):
                        issues.append((date,'unsubstantiated military follow-up'))
                        continue
                    follow[new] = cells[1]
                    totals['FOLLOW '+cells[1]] += 1
                    continue
                elif tag!='RETIRE' or len(cells)!=6 or cells[1]!='war_change':
                    issues.append((date,'unexpected withdrawal record'))
                    continue
            if family == '44' and tag=='CARRY':
                totals['CARRY'] += 1
                continue
            if family == '40' and tag not in ('PING','ACK'):
                issues.append((date,'invalid heartbeat record'))
                continue
            if family == '40' or (family=='39' and tag in ('BEGIN','END')):
                nonce = tuple(cells[1:])
                if family=='40' and ('] Log effect, common/scripted_effects/sihai_runtime.txt:' not in line
                        or (tag=='PING' and 'file:  line: 1. SIHAI40 PING ' not in line)
                        or (tag=='ACK' and f'file: sihai40_{year}_{month}.txt line: 1. SIHAI40 ACK ' not in line)):
                    issues.append((date,'unexpected activation source'))
                    continue
                if len(nonce)!=4 or not all(TICKET.fullmatch(v) for v in nonce):
                    issues.append((date,'invalid challenge fields'))
                    continue
                if tag == 'PING':
                    if day != 2 or slot in challenge:
                        issues.append((date,'invalid challenge'))
                    return_for_request = (last_request if last_request in returns
                        and last_request[0]==epoch and last_request[1]*12+last_request[2]+1==year*12+month else None)
                    last_request = slot
                    challenge[slot] = nonce
                elif tag == 'ACK':
                    if (day not in (14,20) or slot in missed_slots or (day==14 and slot in wait_slots)
                            or reset_days.get(slot,day)!=day or last_request!=slot
                            or slot in receipts or slot in probes or challenge.get(slot)!=nonce):
                        issues.append((date,'unmatched monthly receipt'))
                    elif paused and (not return_for_request or slot not in reanchors or last_request!=slot):
                        issues.append((date,'planning resumed without an observed return and fresh re-anchor'))
                    else:
                        if paused:
                            restored.add(return_for_request)
                            paused = False
                        receipts.add(slot)
                        ack_days[slot]=day
                        bookends.append(f'{year}.{month:02} '+' '.join(nonce))
                        last_confirmed = year*12 + month
                else:
                    expected = None if tag=='BEGIN' else 'BEGIN'
                    if month not in (2,5,8,11) or day!=ack_days.get(slot) or slot not in receipts or challenge.get(slot)!=nonce or batches.get(slot)!=expected:
                        issues.append((date,'invalid quarterly sequence'))
                    else:
                        batches[slot]=tag
                totals[tag] += 1
                continue
            if family == '39' and tag not in ('ADVICE','VETO'):
                if day != ack_days.get(slot) or batches.get(slot) != 'BEGIN' or slot in sizes:
                    issues.append((date,'observation outside export'))
                if tag == 'ROW':
                    batch_rows[slot] += 1
                elif not batch_rows[slot]:
                    issues.append((date,'observation without row'))
            # The first 0.44 candidate emitted escaped numeric fields in events.
            key = tuple(x.removeprefix('\\') for x in cells[-4:])
            if len(key)!=4 or not all(TICKET.fullmatch(x) for x in key):
                issues.append((date, 'unreadable ticket'))
                continue
            key = (epoch, *key)
            if family == '39' and tag not in ('ADVICE','VETO'):
                if len(cells)!=5:
                    issues.append((date,'invalid row fields'))
                    continue
                if tag=='ROW':
                    if slot in open_rows:
                        issues.append((date,'nested country row'))
                    open_rows[slot] = key
                elif open_rows.get(slot) != key:
                    issues.append((date,'observation outside its own row'))
                    continue
                elif tag in DIRECTIONS:
                    if key in modes or (tag=='civil') != (int(key[1])<550) or (tag=='civil' and month!=11):
                        issues.append((date,'ambiguous row class'))
                    modes[key] = tag
                elif tag=='DONE':
                    del open_rows[slot]
                    facts = fronts[key]
                    if (facts & {'site_repeat','site_costly'} and 'site_claim' not in facts
                            or 'site_claim' in facts and 'site_review' not in facts
                            or 'site_review' in facts and (modes.get(key) != 'civil' or 'settle' not in facts or 'bio_hulls' in facts)):
                        issues.append((date,'inconsistent counterclaim opportunity'))
                    if facts & TRADE:
                        if ('connected' not in facts or not facts & {'trade_firm','trade_pact'}
                                or ('trade_pact' in facts) != bool(facts & FORUM)
                                or ('trade_firm' in facts and 'auth_corporate' not in facts)
                                or ({'trade_uncertain','trade_mutual'} & facts and 'trade_firm' not in facts)
                                or {'trade_uncertain','trade_mutual'} <= facts):
                            issues.append((date,'inconsistent exchange opportunity'))
                    if (any('yield_' + t[7:] in facts for t in facts & VACANCIES)
                            or {'surplus','vacant_energy'} <= facts):
                        issues.append((date,'staffing and income evidence disagree'))
                    if require_commitment and modes.get(key)=='war' and len(facts & FRONT_STATUS)!=1:
                        issues.append((date,'missing or conflicting wartime commitment'))
                    if 'aid_kept' in facts and 'ally_call' not in facts:
                        issues.append((date,'pledge lacks a live call'))
                    if (('contested' in facts and 'mixed' not in facts)
                            or ('revised' in facts and ('mixed' in facts or len({'risk','open'} & facts)!=1))):
                        issues.append((date,'conflicting outlook evidence'))
                    if key not in modes:
                        issues.append((date,'missing row class'))
                    else:
                        completed_rows.add(key)
                elif tag in ('prior_press','prior_relief') and require_planner:
                    if follow.get(key)!=tag[6:] or key in linked_inputs:
                        issues.append((date,'prior preference without matching observation'))
                    else:
                        linked_inputs.add(key)
                if tag.startswith('vacant_'):
                    if tag not in VACANCIES or modes.get(key)!='civil' or tag in fronts[key]:
                        issues.append((date,'misplaced, unknown or repeated staffing evidence'))
                    else:
                        fronts[key].add(tag)
                    continue
                if tag.startswith('yield_'):
                    if tag not in OUTPUTS or modes.get(key)!='civil' or fronts[key] & OUTPUTS:
                        issues.append((date,'ambiguous or unexpected production evidence'))
                    else:
                        fronts[key].add(tag)
                    continue
                if tag in FRONT_STATUS:
                    require_commitment = require_readiness = True
                    if modes.get(key)!='war' or fronts[key] & FRONT_STATUS:
                        issues.append((date,'misplaced or duplicate wartime commitment'))
                    fronts[key].add(tag)
                    continue
                if tag in ('yard_open','line_ready'):
                    require_readiness = True
                    if (tag in fronts[key] or modes.get(key) not in ('recover','war','muster')
                            or (tag=='line_ready' and modes.get(key)!='war')):
                        issues.append((date,'misplaced or duplicate readiness observation'))
                    fronts[key].add(tag)
                    continue
                if tag.startswith('trade_') or tag=='connected':
                    if ((tag not in TRADE and tag!='connected') or modes.get(key)!='civil'
                            or tag in fronts[key]):
                        issues.append((date,'misplaced, unknown or repeated exchange observation'))
                    fronts[key].add(tag)
                    continue
                if tag.startswith('site_'):
                    if tag not in SITE_INPUTS or modes.get(key)!='civil' or tag in fronts[key]:
                        issues.append((date,'misplaced, unknown or repeated frontier observation'))
                    fronts[key].add(tag)
                    continue
                if tag in ('contested','revised','risk','open','mixed','stalled'):
                    if modes.get(key)!='civil' or tag in fronts[key]:
                        issues.append((date,'misplaced or repeated civil observation'))
                    fronts[key].add(tag)
                    continue
                if tag in ('bio_hulls','research','settle','surplus'):
                    fronts[key].add(tag)
                    continue
                if not tag.startswith(('first_', 'keep_', 'auth_', 'ethic_', 'fanatic_', 'civic_')) and tag not in ('gestalt','turnover','ally_call','ROW','committed','repair_review','lab_short','edge_short','war_attacker','war_defender','war_leader','war_partner','war_subject','home_contact','front_clear','front_advantage','multiple_wars','war','thin','loss','bold','exposed','low','fragile','industry','exhausted'):
                    continue
            if tag == 'ROW':
                fronts[key] = set()
                if key in rows:
                    raise ValueError('reused ticket; attribution ambiguous')
                rows[key] = []
            if key not in rows:
                issues.append((date, 'unknown ticket'))
                continue
            events = rows[key]
            if family=='58' and tag in ('PASS','SUPPORT'):
                if (key not in completed_rows or modes[key]!='civil'
                        or events[0][0].split('.')[:2]!=date.split('.')[:2]
                        or any(t in ('PASS','SUPPORT','VETO','ADVICE') for _,t,_ in events)):
                    issues.append((date,'annotation outside a unique civil request'))
                    continue
                if tag=='PASS':
                    passed[slot] += 1
                elif supported_input(fronts[key],cells[1]):
                    supported[key] = cells[1]
                else:
                    issues.append((date,'production preference without matching input'))
                    continue
            if family=='58' and tag=='RETIRE':
                decisions = [(when,axis) for when,t,axis in events if t=='ADVICE']
                if (len(decisions)!=1 or decisions[0][1] not in POSTURES
                        or any(t=='RETIRE' for _,t,_ in events)
                        or not 0<=game_day(date)-game_day(decisions[0][0])<100):
                    issues.append((date,'withdrawal outside a live military recommendation'))
                    continue
            if family == '39' and tag not in ('ROW','ADVICE','VETO','committed'):
                fronts[key].add(tag)
                continue
            if family == '50':
                decisions = [(when,action,axis) for when,action,axis in events if action in ('ADVICE','VETO')]
                if len(decisions)!=1 or decisions[0][1:] != ('ADVICE',cells[1].split('_',1)[0]):
                    issues.append((date,'observation without matching accepted posture'))
                    continue
                seen = {value for _,action,value in events if action=='OBS'}
                ports = {'guard_yard_queued','guard_yard_added','guard_port_module'}
                if cells[1] in ports and (seen & ports or game_day(date)-game_day(decisions[0][0])!=76):
                    issues.append((date,'ambiguous or mistimed station follow-up'))
                    continue
                if cells[1] in seen:
                    issues.append((date,'duplicate outcome on one ticket'))
                    continue
                if any(t=='RETIRE' for _,t,_ in events):
                    issues.append((date,'observation after military recommendation withdrawn'))
                    continue
                if cells[1].startswith('relief_') and cells[1]!='relief_watch' and 'relief_watch' not in seen:
                    issues.append((date,'relief outcome without watch'))
                    continue
                if ('relief_unconfirmed' in seen
                        or (cells[1] in ('relief_unconfirmed','relief_departure') and 'relief_arrival' in seen)
                        or (require_planner and cells[1]=='relief_arrival' and 'relief_departure' not in seen)
                        or (cells[1]=='relief_battle' and 'relief_arrival' not in seen)):
                    issues.append((date,'out-of-order relief outcome'))
                    continue
                if game_day(date)<game_day(events[-1][0]):
                    issues.append((date,'observation chronology reversed'))
                    continue
                # A 100-day flag covers the day of acceptance through day +99.
                if not 0 <= game_day(date)-game_day(decisions[0][0]) < 100:
                    issues.append((date,'observation outside posture window'))
                    continue
            if tag in ('ADVICE','VETO') and (len(cells)!=6 or batches.get(slot)!='END'
                    or slot in expired or (slot in sizes and slot not in plans)
                    or key not in completed_rows or cells[1] not in DIRECTIONS[modes[key]]
                    or f'file: sihai39_{year}_{month}.txt line: ' not in line
                    or slot in imported or events[0][0].split('.')[:2] != date.split('.')[:2]
                    or not in_delivery(slot,day)):
                issues.append((date,'decision outside originating batch'))
                continue
            if tag in ('ADVICE', 'VETO'):
                if require_readiness and cells[1] in ('press','repair','prepare'):
                    if 'yard_open' not in fronts[key]:
                        issues.append((date,'proposal missing an operational shipyard'))
                    if cells[1]=='press' and 'line_ready' not in fronts[key]:
                        issues.append((date,'pressure without an operational formation'))
                if key in supported and supported[key]!=cells[1]:
                    issues.append((date,'production preference and returned direction differ'))
                if any(e[1] in ('ADVICE','VETO','PASS') for e in events):
                    issues.append((date, 'multiple decisions for one ticket'))
                    continue
                answered[slot] += 1
            if tag in ('ADVICE','VETO') and 'repair_review' in fronts[key] and any(e[1]=='committed' for e in events):
                issues.append((date,'proposal sent during outstanding input review'))
            if tag in ('ADVICE','VETO') and 'home_contact' in fronts[key] and 'war' in fronts[key] and cells[1] != 'guard':
                issues.append((date,'non-guard war recommendation after verified home combat'))
            if tag in ('ADVICE','VETO') and cells[1] in COVERS:
                good = cells[1][6:]
                facts = fronts[key]
                if 'low' not in facts or 'first_'+good not in facts:
                    issues.append((date,'supply focus outside earliest deficit band'))
                if any(f.startswith('keep_') for f in facts) and 'keep_'+good not in facts:
                    issues.append((date,'supply focus replaced within same urgency band'))
            if tag in ('ADVICE','VETO') and cells[1] in POSTURES:
                facts = fronts[key]
                action = cells[1]
                if {'war_attacker','war_defender'} <= facts or {'war_partner','war_leader'} <= facts:
                    issues.append((date,'contradictory roles in war snapshot'))
                if action in ('press','relief') and facts.intersection({'multiple_wars','low','exposed','exhausted','thin'}):
                    issues.append((date,'outward posture despite unsafe snapshot'))
                if action == 'relief' and ('ally_call' not in facts or facts.intersection({'civic_purifier','civic_swarm','civic_terminator'})):
                    issues.append((date,'relief without eligible request'))
                if require_commitment and action in ('press','relief'):
                    if ('front_busy' in facts or (action=='press' and 'front_free' not in facts)
                            or ('aid_kept' in facts and 'loss' in facts)):
                        issues.append((date,'wartime proposal contradicts an existing commitment'))
                if action == 'prepare' and 'loss' in facts:
                    issues.append((date,'mobilization during replacement review'))
                if action == 'repair' and 'loss' not in facts:
                    issues.append((date,'repair without loss or refit'))
                if action == 'press' and 'front_advantage' not in facts and 'turnover' in facts and facts.intersection({'auth_democratic','auth_oligarchic'}):
                    issues.append((date,'parity exception during leadership review'))
            if tag == 'ADVICE' and cells[1] == 'press':
                facts = fronts[key]
                if not {'front_clear','war','industry'} <= facts or not facts.intersection({'front_advantage','bold'}) or facts.intersection({'multiple_wars','thin','loss','low','exposed','fragile','exhausted'}):
                    issues.append((date,'pressure without verified readiness (requires 0.46+)'))
            if family == '44':
                advice = [x[2] for x in events if x[1]=='ADVICE']
                if tag=='EXCHANGE':
                    if (len(cells)!=6 or cells[1] not in ('firm','pact')
                            or 'trade_'+cells[1] not in fronts[key] or advice!=['exchange']
                            or not any(t=='ADVICE' and d==date for d,t,_ in events)
                            or any(t in ('EXCHANGE','ENACT','SELECT') for _,t,_ in events)
                            or '] Log effect, common/scripted_effects/sihai_bridge.txt:' not in line.replace('\\','/')):
                        issues.append((date,'unlinked, inconsistent or repeated exchange choice'))
                        continue
                if tag in ('PROJECT','PURPOSE','WORK'):
                    if len(cells)!=6 or not site_record(tag,cells[1],date,events,fronts[key],line):
                        issues.append((date,'unlinked, inconsistent or repeated expansion record'))
                        continue
                if tag=='CLAIM':
                    enactments=[d for d,t,v in events if (t,v)==('ENACT','claim')]
                    if (len(cells)!=6 or cells[1] not in ('same_rival','unverified')
                            or '] Log effect, file: events/sihai_plan.txt line: ' not in line.replace('\\','/')
                            or [v for _,t,v in events if t=='PROJECT']!=['claim']
                            or len(enactments)!=1 or not 0<=game_day(date)-game_day(enactments[0])<=150
                            or any(t in ('CLAIM','CHECKPOINT') for _,t,_ in events)):
                        issues.append((date,'missing or inconsistent counterclaim record'))
                        continue
                if tag == 'QUESTION':
                    # A vote can be followed by no selection, and a
                    # selection by no hearing. Count only the actual draw.
                    steps = [(d,v) for d,t,v in events if t=='QUESTION']
                    stage = cells[1] if len(cells)==6 else ''
                    source = {'authorised':'bridge','observed':'attention',
                              'investigate':'field','defer':'field'}.get(stage)
                    start = next((d for d,t,_ in events if t=='ADVICE'),None)
                    prior = [v for d,v in steps]
                    if (not source or f'] Log effect, common/scripted_effects/sihai_{source}.txt:' not in line.replace('\\','/')
                            or len(advice)!=1 or advice[0] not in AXIS.values()
                            or not {'contested','mixed'} <= fronts[key]
                            or {'fragile','low','repair_review','stalled','revised'} & fronts[key]
                            or any(t=='committed' for _,t,_ in events)
                            or not start or not 0 <= game_day(date)-game_day(start) < 230
                            or (stage=='authorised' and (prior or start!=date))
                            or (stage=='observed' and (prior!=['authorised'] or game_day(date)<=game_day(start)))
                            or (stage in ('investigate','defer') and
                                (prior!=['authorised','observed'] or not 60 <= game_day(date)-game_day(steps[-1][0]) < 165))):
                        issues.append((date,'unlinked or mistimed frontier question'))
                        continue
                if tag in ('ENACT','CHECKPOINT'):
                    source = ('] Log effect, common/scripted_effects/sihai_plan.txt:' if tag=='ENACT'
                              else '] Log effect, file: events/sihai_plan.txt line: ')
                    origin = next((d for d,t,_ in events if t==('ADVICE' if tag=='ENACT' else 'ENACT')),None)
                    if (source not in line.replace('\\','/') or len(cells)!=6 or not origin
                            or any(t==tag for _,t,_ in events)
                            or game_day(date)<game_day(origin)
                            or (tag=='CHECKPOINT' and game_day(date)-game_day(origin)!=150)):
                        issues.append((date,'unlinked, repeated or mistimed civil result'))
                        continue
                if len(advice)!=1:
                    issues.append((date, 'missing or duplicated advice'))
                elif (tag=='SELECT' and cells[1]!=advice[0]) or (tag=='ENACT' and AXIS.get(cells[1])!=advice[0]):
                    issues.append((date, 'direction mismatch'))
                if tag == 'COVER':
                    start = next((d for d,t,_ in events if t=='ADVICE'),None)
                    if (len(cells)!=6 or len(advice)!=1 or advice[0] not in COVERS
                            or cells[1] not in {advice[0][6:]+'_'+x for x in ('balanced','short','buffered','redirected','unused','interrupted','unknown','improving')}
                            or 'file: events/sihai_outcome.txt line:' not in line.replace('\\','/')
                            or any(t=='COVER' for _,t,_ in events)
                            or not start or game_day(date)-game_day(start)!=90):
                        issues.append((date,'inconsistent supply checkpoint'))
                        continue
                if tag == 'CHECKPOINT':
                    bills = [x[2] for x in events if x[1] == 'ENACT']
                    if not bills:
                        issues.append((date, 'checkpoint without enactment'))
                    elif cells[1] != 'no_tracked_signal' and cells[1] != bills[-1] + '_progress':
                        issues.append((date, 'checkpoint does not match enacted bill'))
                    if (cells[1]=='site_progress') != any(t=='WORK' for _,t,v in events):
                        issues.append((date, 'expansion checkpoint without corresponding observation or vice versa'))
                    if (cells[1]=='claim_progress') != any(t=='CLAIM' and v=='same_rival' for _,t,v in events):
                        issues.append((date,'counterclaim checkpoint and owner observation disagree'))
            events.append((date, tag, ' '.join(cells[1:-4])))
            totals[' '.join(cells[:-4])] += 1
    for slot in sorted(open_rows):
        issues.append((str(slot),'missing country row terminator'))
    if follow.keys()!=linked_inputs:
        issues.append(('?', 'linked observation missing from planner inputs'))
    # Never convert an old log's silence into an intentional abstention.
    for slot in sorted(imported):
        if require_planner and slot not in plans:
            issues.append((str(slot),'missing planner report on imported batch'))
        if slot in plans and plans[slot]!=answered[slot]:
            issues.append((str(slot),'unmatched proposal receipts'))
    print('planner-reported abstentions',sum(passed.values()))
    print('rows without explicit decision or abstention',sum(
        not any(tag in ('ADVICE','VETO','PASS') for _,tag,_ in events) for events in rows.values()))
    outcomes = Counter()
    military = Counter()
    evidence = Counter()
    for i,(key,events) in enumerate(rows.items(),1):
        if fronts[key] & TRADE and any(t=='ADVICE' and v=='exchange' for _,t,v in events):
            purposes=[v for _,t,v in events if t=='EXCHANGE']
            enacted=[v for _,t,v in events if t=='ENACT']
            if len(purposes)!=1 or (enacted and enacted!=purposes):
                issues.append((events[0][0],'missing or changed exchange purpose'))
            elif enacted and any(t=='CHECKPOINT' and v==purposes[0]+'_progress' for _,t,v in events):
                evidence['exchange_'+purposes[0]] += 1
        if 'site_review' in fronts[key] and any(t=='ADVICE' and v=='edge' for _,t,v in events):
            projects=[v for _,t,v in events if t=='PROJECT']
            enacted=[v for _,t,v in events if t=='ENACT']
            if len(projects)!=1 or (enacted and enacted!=['claim' if projects==['claim'] else 'site']):
                issues.append((events[0][0],'missing or changed frontier purpose'))
            elif projects==['claim'] and [(t,v) for _,t,v in events if t in ('CLAIM','CHECKPOINT')]==[
                    ('CLAIM','same_rival'),('CHECKPOINT','claim_progress')]:
                evidence['claim_same_rival']+=1
        result = civil_result(events)
        if result:
            outcomes[result] += 1
        if result == 'enacted_progress_observed':
            evidence['civil_progress'] += 1
        # Counts coexistence only. It cannot establish causation or a hire.
        if fronts[key] & VACANCIES and any(t in ('ADVICE','VETO') for _,t,_ in events):
            evidence['staffing_review'] += 1
            if any(t=='ENACT' for _,t,_ in events):
                evidence['staffing_enacted'] += 1
        if key in supported and any(t in ('ADVICE','VETO') for _,t,_ in events):
            evidence['production_review'] += 1
            if any(t=='ENACT' for _,t,_ in events):
                evidence['production_enacted'] += 1
        if any(t=='COVER' and v.endswith(('_balanced','_improving','_short','_buffered'))
               for _,t,v in events):
            evidence['supply_review'] += 1
        observed = {v for _,t,v in events if t=='OBS'}
        draw = {v for _,t,v in events if t=='QUESTION'}
        if draw & {'investigate','defer'}:
            evidence['question_review'] += 1
        if 'investigate' in draw:
            evidence['question_inquiry'] += 1
        # Legislative selection alone may belong to a carried project.
        # Require the Rust preference as well for the end-to-end count.
        if any(t=='CHECKPOINT' and v=='site_progress' for _,t,v in events):
            for kind in SITES:
                if [t for _,t,v in events if v==kind and t in ('PROJECT','PURPOSE','WORK')] == ['PROJECT','PURPOSE','WORK']:
                    evidence['site_'+kind] += 1
        for label in ('guard_battle','guard_yard_queued','guard_yard_added',
                      'press_battle','relief_arrival','relief_battle'):
            if label in observed:
                evidence[label] += 1
        if key in linked_inputs and any(t in ('ADVICE','VETO') for _,t,_ in events):
            evidence[follow[key]+'_reassessment'] += 1
        timeline = ' | '.join(' '.join(e).strip() for e in events)
        decisions = [(tag,value) for _,tag,value in events if tag in ('ADVICE','VETO')]
        if len(decisions)==1 and decisions[0][0]=='ADVICE' and decisions[0][1] in POSTURES:
            posture = decisions[0][1]
            verdict = posture_result(events)
            military[posture,verdict] += 1
            timeline += ' | POSTURE ' + verdict
        print(i, 'epoch', key[0]+1, ','.join(sorted(fronts[key])), timeline + (' | CIVIL ' + result if result else ''))
    for (posture,verdict),count in sorted(military.items()):
        print('POSTURE',posture,verdict,count)
    if military:
        print('One count per accepted posture. Observations show coincidence, not causation. Missing observations do not imply inaction.')
    for result,count in sorted(outcomes.items()):
        print('CIVIL',result,count)
    lost_months = challenge.keys()-receipts-probes
    missing_checks = {slot for slot in probes if slot[2] in (2,5,8,11)}-returns
    print('unconfirmed months',len(lost_months))
    print('connection checks',len(probes),'missing quarterly proofs',len(missing_checks),
          'complete proof + fresh re-anchor + ACK',len(restored))
    missing_exports = {slot for slot in receipts if slot[2] in (2,5,8,11)} - batches.keys()
    print('quarterly receipts missing export',len(missing_exports))
    print('matched tagged imports',len(imported))
    late_imports = sum(delivery_days[slot]==29 for slot in imported)
    if len(protocols)>1:
        issues.append(('?', 'quarterly return date incompatible with package version or prior evidence'))
    if True in protocols:
        print('of which imported on day 29',late_imports)
    if summary and tuple(map(int,summary['version'].split('.'))) >= (0,70,0):
        # A bounded cross-check, even on a run with missing receipts.
        # The game log cannot tell which bytes arrived in a single read.
        upper = sum(d==30 and batches.get(s)=='END' and s in sizes and s in receipts
                    and s not in placeholders for s,d in expired.items())
        count = summary.get('export_in_overdue_read','')
        if not re.fullmatch(r'[0-9]{1,10}',count) or int(count)>upper:
            issues.append(('?', 'invalid export_in_overdue_read count'))
        if summary.get('imported_on_29')!=str(late_imports):
            issues.append(('?', 'imported_on_29 count mismatch'))
    if require_sizes:
        print('verified country counts',len(sizes),'empty',sum(n==0 for n in sizes.values()),
              'overdue returns',len(expired))
        for slot in batches.keys()-sizes.keys():
            issues.append((str(slot),'missing country count'))
    print('tagged batches awaiting import',len(batches.keys()-imported))
    # An exported row is a request, not proof that Rust published an
    # order. The last observed month does not establish a clean game exit.
    for slot in sorted(missing_exports | (batches.keys()-imported)):
        phase = 'tail' if slot == last_observed else 'interior'
        if slot in missing_exports:
            print('BATCH',phase,'missing_export_after_ack','epoch',slot[0]+1,
                  f'{slot[1]}.{slot[2]:02}', 'rows unknown')
            continue
        if slot in expired:
            reason = f'return_expired_on_day_{expired[slot]}'
        elif slot in plans:
            reason = 'plan_seen_without_import'
        elif batches[slot] != 'END':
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
    if expired or missing_exports or batches.keys()-imported or lost_months or paused or missing_checks or returns-restored:
        raise SystemExit('Incomplete receipts. No inference about game exit or command execution.')
    if check_session:
        if not bookends or not imported:
            raise SystemExit('Need at least one full quarterly delivery to validate this session')
        expected=dict(first_ack=bookends[0],last_ack=bookends[-1],activation_requests=len(challenge)-len(probes),
                      activation_acks=len(receipts),verified_row_counts=len(sizes),matched_plans=len(plans),
                      proposals=sum(plans.values()),accepted_receipts=sum(tag=='ADVICE' for r in rows.values() for _,tag,_ in r),
                      veto_receipts=sum(tag=='VETO' for r in rows.values() for _,tag,_ in r),import_receipts=len(imported),
                      probe_echoes=len(probes),probe_returns=len(returns),recovery_acks=len(restored))
        if announced_version:
            expected['version']=announced_version
        else:
            print('No campaign START version in game.log. Package version from report only.')
        check_summary(summary,expected,dict(waiting_on_15=len(wait_slots),
                      confirmed_on_20=sum(day==20 for day in ack_days.values()),unconfirmed_on_21=len(missed_slots)))
    if receipts_only:
        print('Delivery only. No conclusion about empire actions or outcomes.')
        return
    if not rows:
        raise SystemExit('Missing or inconsistent evidence')
    for label in EVIDENCE:
        print('Linked evidence',label,evidence[label])
    missing = sorted(set(required)-evidence.keys())
    if missing:
        raise SystemExit('Requested observations absent. No conclusion about gameplay: '+', '.join(missing))
    print('Only observed records. Unlinked plans and missing follow-up remain unverified.')

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('game_log',type=Path)
    p.add_argument('--require-readiness',action='store_true',help='Check 0.61 military inputs even on a resumed game without a version line')
    p.add_argument('--require-commitment',action='store_true',help='Require exactly one wartime commitment for every 0.64 war row, including resumed games')
    p.add_argument('--require-planner',action='store_true',help='Require 0.58 planner counts for every imported batch, including resumed games')
    p.add_argument('--check-session',action='store_true',help='Require paired 0.68+ report, date-command error check, game row counts, complete imports, and confirmed exit')
    p.add_argument('--check-scope-errors',action='store_true',help='Only inspect error.log next to the specified game.log for date-command scope errors and missing SiHai files')
    p.add_argument('--receipts-only',action='store_true',help='Check a paired session even if all observed quarters were empty. No gameplay claim.')
    p.add_argument('--require-evidence',action='append',choices=EVIDENCE,default=[],
                   help='Require a linked gameplay observation in this log. Repeat for multiple scenarios.')
    args=p.parse_args()
    if args.check_scope_errors:
        if (args.check_session or args.receipts_only or args.require_planner
                or args.require_evidence or args.require_readiness or args.require_commitment):
            p.error('--check-scope-errors is a standalone check')
        if not scope_errors_clean(args.game_log):
            raise SystemExit('Date-command scope errors or missing SiHai files')
        raise SystemExit(0)
    if args.receipts_only and (args.require_evidence or args.require_readiness or args.require_commitment):
        p.error('--receipts-only cannot establish gameplay evidence')
    review(args.game_log,args.require_planner,args.require_evidence,args.require_readiness,args.require_commitment,
           args.check_session or args.receipts_only,args.receipts_only)
