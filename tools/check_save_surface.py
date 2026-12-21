"""Read Mod source and bundled prior packages only. Never read player data or run Stellaris."""
from pathlib import Path
import argparse
import io
import re
import subprocess
import tarfile
import zipfile

ROOT = Path(__file__).resolve().parents[1]
BASELINE = '337e1d056908dc56d090fbc8d3684799e1c96c17'
PREFIX = 'mod/sihai/'
EVENT = re.compile(r'(?m)^(\w+_event|event)\s*=\s*\{\s*id\s*=\s*(sihaiwater\.\d+)\b')
DEFINITION = re.compile(r'(?m)^((?:sh_|sihai_)\w+)\s*=\s*\{')
FLAGS = re.compile(r'\b(set|has|remove)_(?:timed_)?(\w+)_flag\s*=\s*(?:\{\s*flag\s*=\s*)?([\w@$.]+)')
ARG = re.compile(r'\b([A-Z_]+)\s*=\s*([\w@$.]+)')
BLOCK = re.compile(r'(?:\b([\w.]+)\s*=\s*)?\{|\}')


def blocks(text):
    """Yield balanced blocks including nested export parameters and event scopes."""
    stack = []
    for token in BLOCK.finditer(text):
        if token[0] == '}':
            name, start = stack.pop()
            yield name or '', text[start:token.start()], len(stack)
        else:
            stack.append((token[1], token.end()))


def surface(scripts):
    text = '\n'.join(map(code, scripts.values()))
    writes, reads, variables, bindings, delayed = (set() for _ in range(5))
    for op, scope, name in FLAGS.findall(text):
        if scope != 'policy':
            if op == 'set':
                writes.add((scope, name))
            else:
                reads.add((op, scope, name))
    for key, body, depth in blocks(text):
        if key.endswith('_variable'):
            for field, value in re.findall(r'\b(which|variable|value)\s*=\s*([\w@$.]+)', body):
                if field != 'value' or re.search(r'\bsh_|\$', value):
                    variables.add((key, field, value))
        if depth and key.startswith('sh_'):
            bindings.update((key, param, value) for param, value in ARG.findall(body)
                            if value.startswith(('sh_', 'sihai_')) or param == 'STANCE')
        if depth and key.endswith('_event') and re.search(r'\b(?:days|months|years|random)\s*=', body):
            delayed.update(re.findall(r'\bid\s*=\s*(sihaiwater\.\d+)\b', body))
    return writes, reads, variables, bindings, delayed


def event_bodies(scripts):
    return {re.search(r'\bid\s*=\s*(sihaiwater\.\d+)', body)[1]: body
            for path, raw in scripts.items() if path.startswith('events/')
            for key, body, depth in blocks(code(raw)) if not depth and (key.endswith('_event') or key == 'event')}


def require(ok, message):
    if not ok:
        raise ValueError(message)


def code(data):
    return re.sub(r'"[^"\n]*"|#[^\n]*', ' ', data.decode('utf-8-sig'))


def prior_package(filename, prefix):
    with zipfile.ZipFile(ROOT / 'playtest' / filename) as archive:
        if prefix is None:
            roots = {m[1] for n in archive.namelist()
                     if (m := re.match(r'^((?:mod/sihai(?:_\d+){0,3}/)?)(?:common|events)/.+\.txt$', n))}
            require(len(roots) == 1, 'Expected one mod script root, found ' + str(sorted(roots)))
            prefix = roots.pop()
            print('Archive script root:', prefix or '.')
        return {n[len(prefix):]: archive.read(n) for n in archive.namelist()
                if n.startswith(prefix) and n.endswith('.txt') and
                n[len(prefix):].startswith(('events/', 'common/'))}


def baseline(revision=BASELINE):
    result = subprocess.run(['git', 'archive', '--format=tar', revision, PREFIX],
                            cwd=ROOT, check=True, stdout=subprocess.PIPE)
    with tarfile.open(fileobj=io.BytesIO(result.stdout), mode='r:') as archive:
        return {a.name[len(PREFIX):]: archive.extractfile(a).read()
                for a in archive if a.isfile() and a.name.endswith('.txt')}


def index(scripts):
    events, defs = {}, set()
    for path, raw in scripts.items():
        text = code(raw)
        depth = 0
        for brace in re.findall('[{}]', text):
            depth += (1 if brace == '{' else -1)
            require(depth >= 0, path)
        require(depth == 0, path)
        if path.startswith('events/'):
            found = EVENT.findall(text)
            require(found and len(found) == len(re.findall(r'(?m)^(?:\w+_event|event)\s*=', text)),
                    'Unrecognized event definition in ' + path)
            for scope, event in found:
                require(event not in events, 'Duplicate ' + event)
                events[event] = scope
        for key in DEFINITION.findall(text):
            require(key not in defs, 'Duplicate ' + key)
            defs.add(key)
    require(events and defs, 'Empty snapshot')
    return events, defs, *surface(scripts)


def delay_forms(scripts, events):
    """Scheduling declarations only. No execution or inference of runtime scopes."""
    text = '\n'.join(map(code, scripts.values()))
    calls = list(blocks(text))
    forms = set()
    for outer, body, level in calls:
        if level or '_event' not in body:
            continue
        for kind, data, _ in blocks(body):
            if not kind.endswith('_event') or not re.search(r'\b(?:days|months|years|random)\s*=', data):
                continue
            args = [{}]
            if '$' in data:
                # Resolve named arguments only in reviewed direct templates.
                require(outer in ('sh_vendor_reply', 'sh_sol_record', 'sh_war28_record'), 'Review delay template ' + outer)
                args = [dict(ARG.findall(b)) for k,b,d in calls if d and k == outer]
                require(args, 'No callers for ' + outer)
                if outer == 'sh_war28_record':
                    require({a.get('PEER') for a in args} == {'root', 'from', 'fromfrom', 'fromfromfrom'},
                            'Review peace counterparty bindings')
            for params in args:
                literal = ' '.join(data.split())
                for name, value in params.items():
                    literal = literal.replace('$' + name + '$',value)
                m = re.fullmatch(r'id = (sihaiwater\.\d+) days = (\d+)(?: scopes = \{ (from = [\w.]+(?: fromfrom = [\w.]+(?: fromfromfrom = [\w.]+)?)?) \})?',literal)
                require(m and int(m[2]) > 0 and events.get(m[1]) == kind, 'Review delay: ' + kind + ' ' + literal)
                forms.add((kind,m[1],int(m[2]),m[3] or 'implicit'))
    return forms


def check_owners(bodies, actions, text):
    callback = 'sihaiwater.389'
    require(re.search(r'\bon_new_country_selected\s*=\s*\{\s*events\s*=\s*\{\s*sihaiwater\.389\s*\}',actions),
            'Missing country selection hook')
    require(' '.join(bodies[callback].split()).endswith(
        'trigger = { is_multiplayer = no is_ai = no has_country_flag = sh_start } immediate = { sh_retire28 = yes sh_reopen = yes }'),
        'Review control change guard')
    require('limit = { sh_machine = no } sh_retire28 = yes sh_reopen = yes' in ' '.join(bodies['sihaiwater.6'].split()),
            'Lost monthly fallback')
    retire = [' '.join(b.split()) for k,b,d in blocks(text) if not d and k == 'sh_retire28']
    require(retire == ['remove_country_flag = sh_start remove_country_flag = sh_campaign_028 '
                       'set_country_flag = sh_retired '
                       'remove_country_flag = sh_temper31_set remove_country_flag = sh_temper31_careful '
                       'remove_country_flag = sh_temper31_measured remove_country_flag = sh_temper31_enterprising '
                       'remove_country_flag = sh_temper31_local remove_country_flag = sh_temper31_balanced '
                       'remove_country_flag = sh_temper31_outward sh_cancel_campaign = yes'],
            'Review retirement cleanup')
    # Traverse literal local cleanup calls. Any additional operation needs review.
    local = {k:b for k,b,d in blocks(text) if not d and k.startswith('sh_')}
    seen, pending = set(), ['sh_retire28','sh_reopen']
    allowed = set(('if limit OR NOT root every_relation log is_variable_set clear_variable '
                   'remove_country_flag set_country_flag set_timed_country_flag has_country_flag '
                   'days flag AXIS PARTY PEER sh_028_active').split())
    while pending:
        key = pending.pop()
        if key in seen:
            continue
        seen.add(key)
        for op in re.findall(r'(?<![\w.$])(\w+)\s*=',local[key]):
            if op in allowed:
                continue
            require(op in local,'Review operation during control change: ' + op)
            pending.append(op)
    require({'sh_recall_access','sh_cap28_close','sh_cancel_session','sh_cancel_campaign','sh_service28_stop','sh_dispatch28_cancel','sh_aid28_stop'} <= seen, 'Missing handoff cleanup')
    print('Country selection and monthly fallback both revoke AI registration. Local cleanup blocks:',len(seen))
    print('Player letter declarations (no live option or timeout test):')
    for number, stamp, days, check, neutral in (
        (451,'aid28_letter',15,'aid28_offer','AID_PASS'),
        (442,'aid28_letter',15,'aid28_player','AID_SKIP'),
        (408,'dispatch28_letter',24,'dispatch28_offer','DISPATCH_SKIP'),
        (238,'kin28_letter',90,'kin28_letter','KIN_DECLINE'),
        (303,'route28_letter',105,'player28_letter','ROUTE_DECLINE'),
        (304,'trade28_letter',36,'trade28_inquiry','TRADE_SILENT'),
        (305,'trade28_check',46,'trade28_review','TRADE_SKIP'),
        (311,'mineral28_letter',15,'mineral28_pending','TRADE_SILENT'),
        (313,'mineral28_check',25,'mineral28_update','TRADE_SKIP')):
        msg = bodies['sihaiwater.' + str(number)]
        options = [' '.join(b.split()) for k,b,d in blocks(msg) if not d and k == 'option']
        token = 'sh_' + stamp + '@from'
        initial = [' '.join(b.split()) for k,b,d in blocks(msg) if not d and k == 'immediate']
        require(len(initial)==1 and ('flag = %s days = %d }' % (token,days)) in initial[0],
                'Review lifetime ' + stamp)
        require(len(options) >= 3 and options[0].startswith('name = SIHAI_' + neutral + ' default_hide_option = yes')
                and msg.count('default_hide_option') == 1, 'Review default for ' + stamp)
        for opt in options[0 if number == 303 else 1:]:
            guard = 'limit = { sh_' + check + ' = yes has_country_flag = ' + token + ' }'
            require(guard + ' remove_country_flag = ' + token in opt, 'Review option for ' + stamp)
        guards = [' '.join(b.split()) for k,b,d in blocks(msg) if not d and k == 'abort_trigger']
        cancels = [' '.join(b.split()) for k,b,d in blocks(msg) if not d and k == 'abort_effect']
        shown = {451:'aid28_mail',442:'aid28_mail',408:'dispatch28_mail',238:'kin28_mail_recent',303:'route28_mail',
                 304:'trade28_mail',311:'trade28_mail'}.get(number,'review28_shown@from')
        gone = 'AND = { has_country_flag = sh_' + shown + ' NOT = { has_country_flag = ' + token + ' } }'
        require(len(guards)==1 and gone in guards[0] and 'NOT = { exists = from }' in guards[0]
                and 'NOT = { has_communications = from }' in guards[0], 'Review abort conditions '+stamp)
        if number in (304,305,311,313):
            address={304:'sh_quote_to',305:'sh_market_review',311:'sh_wait',313:'sh_source'}[number]
            require('has_country_flag = '+address+'@root' in guards[0]
                    and 'has_resource =' not in guards[0] and 'has_monthly_income =' not in guards[0],
                    'Review withdrawal address '+stamp)
            require('sh_trade28_status' not in options[0] and all(
                    'sh_trade28_status = { PARTNER = from STATUS = LAPSED }' in opt for opt in options[1:]),
                    'Review invalid player choices '+stamp)
        if number in (305,313):
            require('flag = sh_review28_shown@from days = 280' in initial[0], 'Review follow-up')
        require(cancels == ['if = { limit = { exists = from } remove_country_flag = ' + token + ' } log ='],
                'Review withdrawal side effects '+stamp)
        handoff = 'sh_dispatch28_owner' if number == 408 else 'sh_' + stamp + '@prev'
        require('remove_country_flag = ' + handoff in bodies['sihaiwater.413'], 'Review transfer '+stamp)
        print(' ',number,len(options),'options,',days,'days, default',neutral)


def check(require_upgrade=False, candidate=None):
    folder = ROOT / PREFIX
    if candidate:
        path = candidate.resolve()
        current = prior_package(path, None)
        print('Checking', path)
    else:
        current = {p.relative_to(folder).as_posix(): p.read_bytes() for p in folder.rglob('*.txt')}
    events, defs, flags, reads, variables, bindings, pending = index(current)
    text = '\n'.join(map(code, current.values()))
    refs = set(re.findall(r'\bsihaiwater\.\d+\b', text))
    calls = set(re.findall(r'\b(sh_\w+)\s*=', text))
    require(refs == set(events), 'Unknown event references ' + str(refs-set(events)))
    require(calls <= defs, 'Unknown SiHai calls ' + str(calls-defs))
    actions = '\n'.join(code(v) for k, v in current.items() if k.startswith('common/on_actions/'))
    bodies = event_bodies(current)
    load_hooks = [(k,' '.join(b.split())) for k,b,d in blocks(actions)
                  if not d and k.endswith('save_game_load')]
    require(load_hooks == [('on_single_player_save_game_load','events = { sihaiwater.550 }')]
            and events['sihaiwater.550'] == 'event'
            and ' '.join(bodies['sihaiwater.550'].split()) ==
            'id = sihaiwater.550 hide_window = yes is_triggered_only = yes immediate = { every_country = { limit = { sh_028_active = yes } sh_d35_init = yes } }',
            'Reload may only refresh parameters for enrolled AI')
    profile, = [b for k,b,d in blocks(text) if not d and k == 'sh_d35_init']
    require(set(re.findall(r'\b(\w+)\s*=',profile)) <= {
            'if','else_if','else','limit','is_difficulty','set_variable','which','value',
            'set_country_flag','remove_country_flag','log'} and
            set(re.findall(r'\bwhich\s*=\s*(\w+)',profile)) == {
            'sihai_trust_gain_mult','sihai_grudge_mult','sihai_memory_years',
            'sihai_opportunism_prob','sihai_arbitrator_cd'} and
            set(re.findall(r'country_flag\s*=\s*(\w+)',profile)) == {'sh_d35_ready'},
            'Reload must not reset campaign memory, policy or cooldowns')
    late = 'sihaiwater.483' in bodies
    if late:
        for number, hook in [(481, 'on_country_created'), (482, 'on_country_type_changed')]:
            key = f'sihaiwater.{number}'
            require(hook + ' = { events = { ' + key + ' } }' in actions and
                    'id = sihaiwater.483 days = 14' in bodies[key], 'Unexpected entry hook '+key)
        for guard in ('sh_machine = yes', 'NOT = { has_country_flag = sh_start }',
                      'exists = capital_scope', 'any_country = { sh_028_active = yes }',
                      'has_origin = origin_separatists', 'is_subject = yes',
                      'has_country_flag = sh_orbit39_transition', 'country_event = { id = sihaiwater.1 }'):
            require(guard in bodies['sihaiwater.483'], 'Missing late guard '+guard)
        require(len(re.findall(r'\bsihaiwater\.483\b',text)) == 3, 'Unexpected late registration call')
    require(len(re.findall(r'\bsihaiwater\.1\b', text)) == 2 + int(late) and
            re.search(r'on_game_start_country\s*=\s*\{\s*events\s*=\s*\{\s*sihaiwater\.1\b', actions),
            'Unexpected registration caller')
    registration = r'\bset_(?:timed_)?country_flag\s*=\s*(?:\{\s*flag\s*=\s*)?sh_start\b'
    campaign = registration.replace('sh_start', 'sh_campaign_028')
    require(len(re.findall(registration, text)) == 1 and re.search(registration, bodies['sihaiwater.1']),
            'Only .1 may enrol countries')
    require(re.search(campaign, bodies['sihaiwater.1']), 'Missing new game gate')
    upgrade = bodies.get('sihaiwater.307')
    require(not require_upgrade or upgrade is not None, 'Missing monthly upgrade .307')
    if upgrade is not None:
        require(all(re.search(r'\b' + attr + r'\s*=\s*yes\b', upgrade)
                    for attr in ('hide_window', 'is_triggered_only')), 'Upgrade must be hidden and triggered')
        monthly = [body for name, body, depth in blocks(actions)
                   if not depth and name == 'on_monthly_pulse_country']
        require(events['sihaiwater.307'] == 'country_event' and
                len(re.findall(r'\bsihaiwater\.307\b', text)) == 2 and
                any(re.search(r'\bevents\s*=\s*\{[^{}]*\bsihaiwater\.307\b', b) for b in monthly),
                'Upgrade must only be wired to monthly country pulse')
        triggers = [body for name, body, depth in blocks(upgrade) if not depth and name == 'trigger']
        require(len(triggers) == 1, 'Expected one upgrade trigger')
        conditions = triggers[0]
        for condition in (r'\bsh_active\s*=\s*yes\b', r'\bhas_country_flag\s*=\s*sh_start\b',
                          r'\bNOT\s*=\s*\{\s*has_country_flag\s*=\s*sh_campaign_028\s*\}'):
            conditions, count = re.subn(condition, '', conditions)
            require(count == 1, 'Missing or repeated upgrade condition: ' + condition)
        require(not conditions.strip() and any(name == 'immediate' and not depth and re.search(campaign, body)
                                               for name, body, depth in blocks(upgrade)),
                'Review upgrade conditions or campaign flag assignment')
        recipients = [body for name, body, _ in blocks(upgrade) if name == 'every_country']
        require(len(recipients) == 1, 'Expected a single player notification loop in .307')
        children = [(name, body) for name, body, depth in blocks(recipients[0]) if not depth]
        limits = [body for name, body in children if name == 'limit']
        require(len(limits) == 1 and re.fullmatch(r'\s*sh_player28\s*=\s*yes\s*', limits[0]),
                'Upgrade notification must be limited to sh_player28')
        require(events.get('sihaiwater.308') == 'country_event' and
                len(re.findall(r'\bsihaiwater\.308\b', text)) == 2 and
                any(name == 'country_event' and re.search(r'\bid\s*=\s*sihaiwater\.308\b', body)
                    for name, body in children), 'Only the player loop in .307 may send .308')
        print('Monthly upgrade notification .308 limited to sh_player28')
    require(len(re.findall(campaign, text)) == 1 + int(upgrade is not None), 'Unexpected campaign gate writer')
    print('Registration at start or guarded creation/transition. Monthly upgrade present:', upgrade is not None)
    gate = code(current['common/scripted_triggers/sihai.txt'])
    require(re.search(r'sh_028_active\s*=\s*\{\s*has_country_flag\s*=\s*sh_campaign_028\s+sh_active\s*=\s*yes\s*\}',gate),
            'Missing active AI requirement')
    print('current', len(current), 'files,', len(events), 'event IDs,', len(defs), 'named definitions')
    forms = delay_forms(current,events)
    print('current delayed forms',len(forms),'unique IDs including template targets',len({x[1] for x in forms}))
    check_owners(bodies,actions,text)
    old = baseline()
    for label, scripts in [('0.25.0 content', prior_package('SihaiAI-0.25.0-content.zip', '')),
                           ('0.26.0 friends', prior_package('SihaiAI-0.26.0-legacy.zip', PREFIX)),
                           ('0.27.2 main', old),
                           ('0.28.0 preview', prior_package('SihaiAI-0.28.0-preview.zip', None)),
                           ('0.28.1 candidate', baseline('7888e96')),
                           ('0.28.2 candidate', baseline('781cb28')),
                           ('0.28.3 candidate', baseline('4aab121')),
                           ('0.28.4 candidate', baseline('6d22b00')),
                           ('0.28.5 candidate', baseline('02fcc4d')),
                           ('0.28.6 candidate', baseline('c79b349')),
                           ('0.28.7 candidate', baseline('ac153de')),
                           ('0.28.8 candidate', baseline('08ba999')),
                           ('0.28.9 candidate', baseline('9623239')),
                           ('0.28.10 candidate', baseline('53ee6f7')),
                           ('0.28.11 candidate', baseline('24ffadc')),
                           ('0.28.12 candidate', baseline('4c46aa3')),
                           ('0.28.13 candidate', baseline('7591928')),
                           ('0.28.14 candidate', baseline('46a86ed')),
                           ('0.28.15 candidate', baseline('61a8071')),
                           ('0.28.16 candidate', baseline('de352a1')),
                           ('0.28.17 candidate', baseline('8874a09')),
                           ('0.28.18 candidate', baseline('06e910d')),
                           ('0.28.19 candidate', baseline('6e4cf34')),
                           ('0.28.20 candidate', baseline('e088296')),
                           ('0.28.21 candidate', baseline('9ca81ea')),
                           ('0.28.22 candidate', baseline('5dd1331')),
                           ('0.28.23 candidate', baseline('35023bb')),
                           ('0.28.24 candidate', baseline('4b6e4f0')),
                           ('0.28.25 candidate', baseline('44fd5c3')),
                           ('0.28.26 candidate', baseline('eec1838')),
                           ('0.28.27 candidate', baseline('44ce083')),
                           ('0.28.28 candidate', baseline('fbc7089')),
                           ('0.28.29 candidate', baseline('235c07d')),
                           ('0.28.30 candidate', baseline('92f3031')),
                           ('0.28.31 candidate', baseline('6ce2d4b')),
                           ('0.28.32 candidate', baseline('85d4f4e')),
                           ('0.28.33 candidate', baseline('1be39f8')),
                           ('0.28.34 candidate', baseline('65c9893')),
                           ('0.28.35 candidate', baseline('e167eaa')),
                           ('0.28.36 candidate', baseline('2327b13')),
                           ('0.28.37 candidate', baseline('d92c3ff')),
                           ('0.28.38 candidate', baseline('2b4afe0')),
                           ('0.28.39 candidate', baseline('9b5396b')),
                           ('0.28.40 candidate', baseline('88ba851')),
                           ('0.28.41 candidate', baseline('6574694')),
                           ('0.28.42 candidate', baseline('662b8fc')),
                           ('0.28.43 candidate', baseline('8568f7e')),
                           ('0.28.44 candidate', baseline('01854db')),
                           ('0.28.45 candidate', baseline('5ddacc3')),
                           ('0.28.46 candidate', baseline('91543db')),
                           ('0.28.47 candidate', baseline('5864056')),
                           ('0.28.48 candidate', baseline('ff4ba18')),
                           ('0.28.49 candidate', baseline('3dcfbe1')),
                           ('0.28.50 candidate', baseline('01e4c45')),
                           ('0.29.0 candidate', baseline('d7add71')),
                           ('0.30.0 candidate', baseline('7f0749c')),
                           ('0.31.0 candidate', baseline('ce4da53')),
                           ('0.32.0 candidate', baseline('9558f5c')),
                           ('0.33.0 candidate', baseline('404d17c')),
                           ('0.34.0 candidate', baseline('70124b4')),
                           ('0.35.0 candidate', baseline('0706b87')),
                           ('0.36.0 candidate', baseline('5062bc9')),
                           ('0.37.0 candidate', baseline('184a300'))]:
        version = label.split()[0]
        past, names, markers, legacy_reads, values, args, queued = index(scripts)
        changed = {k: (past[k], events.get(k)) for k in sorted(past) if events.get(k) != past[k]}
        print(label, len(past), 'event IDs, missing or changed event types', changed,
              'delayed IDs', len(queued), 'lost delayed handlers', sorted(queued-events.keys()),
              'no longer scheduled with delay', sorted(queued-pending))
        print('  missing definitions', sorted(names-defs), 'flag writers', len(markers),
              'missing writers', sorted(markers-flags), 'missing reads/removals', sorted(legacy_reads-reads))
        print('  variable names', len({v for _, _, v in values}), 'missing operations', sorted(values-variables),
              'missing script arguments', sorted(args-bindings))
        require(not changed and queued <= events.keys(), label + ' pending event types need review')
        then = delay_forms(scripts,past)
        missing = then - forms
        print('  delayed forms',len(then),'including template destinations',len({x[1] for x in then}),
              'old forms not scheduled today',sorted(missing))
        merged = {('country_event','sihaiwater.312',62,'from = from'),
                  ('country_event','sihaiwater.313',65,'from = from')}
        old_route = ('country_event','sihaiwater.192',360,'from = from')
        if old_route in missing:
            require(('country_event','sihaiwater.192',260,'from = from') in forms and
                    'sh_late_return = yes' in bodies['sihaiwater.192'], 'Review old route receipt')
            missing.remove(old_route)
        if missing & merged:
            require(('country_event','sihaiwater.313',62,'from = from') in forms and
                    all('sh_first_review@root' in bodies['sihaiwater.'+i] for i in ('312','313')),
                    'Review consolidated reply')
            missing -= merged
            queued = queued - {'sihaiwater.312'}
        legacy_reads = legacy_reads - {('has','country','sh_missed@'+who) for who in ('prev','root','$PEER$')}
        # .195 stays on the vendor. Earlier versions queued it at send time.
        # 0.28.3+ queues on the vendor after receipt by the buyer 12 days later.
        old195 = ('country_event','sihaiwater.195',96,'from = from')
        new195 = ('country_event','sihaiwater.195',84,'from = root')
        if version in ('0.26.0','0.27.2','0.28.0','0.28.1','0.28.2'):
            require(missing == {old195} and new195 in forms and
                    'sh_update_allowed = yes' in bodies['sihaiwater.195'], 'Review supplier callback transition')
        else:
            require(not missing, 'Review changed delayed forms ' + label)
        retired = {
            '0.25.0 content': {('country', 'sh_unmet@from'), ('country', 'sh_useful@prev')},
            '0.26.0 friends': {('planet', 'sh_local_rest')},
        }.get(label, set())
        if label.startswith('0.28.0'):
            # In .175 only, PEER=from. 0.28.1 made the writer literal.
            # Check both the call and the read before mapping the prior template.
            losses = re.findall(r'\bsh_war28_record\s*=\s*\{([^{}]*\bRESULT\s*=\s*lost\b[^{}]*)\}', text)
            require(len(losses) == 1 and losses[0] in bodies['sihaiwater.175'] and
                    re.search(r'\bPEER\s*=\s*from\b', losses[0]), 'Review the defeat counterpart')
            require(('country', 'sh_hurt28_humiliated@from') in flags and
                    ('remove', 'country', 'sh_hurt28_humiliated@from') in reads and
                    ('has', 'country', 'sh_hurt28_humiliated@$PEER$') in reads,
                    'Review old prestige-memory readers and writers')
            retired = {('country', 'sh_hurt28_humiliated@$PEER$')}
            require(legacy_reads-reads <= {('remove', 'country', 'sh_hurt28_humiliated@$PEER$')},
                    label + ' unexpected change in old reads')
            print('  defeat memory now uses explicit FROM from .175')
        if version in ('0.28.0','0.28.1','0.28.2','0.28.3','0.28.4'):
            # Calls on the planet owner (kin) and the original sponsor (route)
            # now write in the receiving country's event. Preserve the peer.
            previous = event_bodies(scripts)
            for flag, sender, receiver, target, direction, ttl in (
                ('sh_kin28_contact',237,238,'owner','from = root fromfrom = prev','years = 15'),
                ('sh_route28_reply',303,390,'from','from = root','days = 295')):
                key, dest = 'sihaiwater.' + str(sender), 'sihaiwater.' + str(receiver)
                old_writes = [b for k,b,d in blocks(previous[key]) if k == target and
                              ('flag = ' + flag + '@root ' + ttl) in ' '.join(b.split())]
                addressed = 'id = ' + dest + ' scopes = { ' + direction + ' }'
                sends = [b for k,b,d in blocks(bodies[key]) if k == target and addressed in ' '.join(b.split())]
                require(len(old_writes) == len(sends) == 1 and ('country',flag + '@from') in flags and
                        ('flag = ' + flag + '@from ' + ttl) in ' '.join(bodies[dest].split()) and
                        ('has','country',flag + '@from') in reads,
                        'Review change in event scope: ' + flag)
                retired.add(('country',flag + '@root'))
                print('  writer moved from',key,target,'to',dest,'peer now FROM:',flag,ttl)
        if version in ('0.28.10','0.28.11','0.28.12','0.28.13','0.28.14'):
            # Old .412 arrived at the observer with FROM = human. In the
            # loss callback FROM is the attacker. PREV must be the very
            # same addressed human, never the country causing the loss.
            prior = event_bodies(scripts)
            key = 'sh_dispatch28_backed'
            old = key + '@from'
            new = key + '@prev'
            require(('country',old) in markers and
                    ('flag = '+old+' days = 1800') in ' '.join(prior['sihaiwater.412'].split()) and
                    'sh_dispatch28_open = yes' in prior['sihaiwater.412'] and
                    ('country_event','sihaiwater.412',95,'from = from') in forms and
                    'sh_dispatch28_cancel = yes' in bodies['sihaiwater.412'] and
                    'sh_dispatch28_local_loss = yes' in bodies['sihaiwater.31'],
                    'Review change of dispatch memory callback')
            loss = [b for k,b,d in blocks(text) if not d and k == 'sh_dispatch28_local_loss']
            require(len(loss) == 1, 'Expected one local-loss effect')
            peers = [b for k,b,_ in blocks(loss[0]) if k == 'random_relation']
            require(len(peers) == 1, 'Expected one dispatch correspondent')
            parts = {k:' '.join(b.split()) for k,b,d in blocks(peers[0]) if not d}
            require(all(v in parts['limit'] for v in ('is_ai = no','sh_dispatch28_owner',
                        'root = { has_country_flag = sh_dispatch28_peer@prev sh_dispatch28_ally = { HUMAN = prev }'))
                    and ('flag = '+new+' days = 1800') in parts['root']
                    and ('remove_country_flag = '+new) in parts['root']
                    and ('country',new) in flags
                    and ('remove','country',new) in reads
                    and ('has','country',old) in reads and ('has','country',new) in reads
                    and ('remove','country',key+'@$PEER$') in reads,
                    'Review dispatch observer, player binding and memory readers')
            retired.add(('country',old))
            legacy_reads = legacy_reads - {('remove','country',old)}
            print('  conditionally mapped .412 FROM to .31 selected human PREV, 1800 days. Live identity unverified.')
        if label.startswith(('0.28', '0.29', '0.30', '0.31', '0.32', '0.33', '0.34', '0.35', '0.36', '0.37')):
            require(queued <= pending and args <= bindings, label + ' lost delay or argument')
            if version != '0.28.0':
                require(legacy_reads <= reads, label + ' lost flag use')
        require(names <= defs and markers-flags <= retired and values <= variables,
                label + ' unexpected symbol loss')
        if label.startswith('0.26'):
            require(legacy_reads <= reads and args <= bindings, label + ' lost flag use or argument')
            print('  sh_local_rest retained as a read lock')
            require(re.search(r'has_planet_flag\s*=\s*sh_local_rest\s', text),
                    'Legacy planet lock no longer honored')
        if scripts is old or label.startswith(('0.26', '0.28', '0.29', '0.30', '0.31', '0.32', '0.33', '0.34', '0.35', '0.36', '0.37')):
            keys = ('common/static_modifiers/sihai_difficulty.txt', 'common/script_values/sihai_difficulty.txt')
            for key in keys:
                require(key in current and current[key] == scripts[key], label + ' difficulty content changed: ' + key)
                print('  byte-identical', key, len(current[key]), 'bytes')
    print('Static compatibility checks only. No deserialization, event execution or save guarantees.')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--require-upgrade', action='store_true', help='Require monthly upgrade .307')
    parser.add_argument('--candidate', type=Path, help='Check a full or content-only mod zip')
    options = parser.parse_args()
    check(options.require_upgrade, options.candidate)
