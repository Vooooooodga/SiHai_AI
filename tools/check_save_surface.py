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


def bound_flag_uses(scripts, writes, reads):
    """Follow direct calls which replaced inline @prev or @root accesses.

    Keep all historical requirements. A different actual argument, absent
    call site, or missing operation in the callee must still fail comparison.
    """
    def body(file, name):
        matches = [b for k,b,d in blocks(code(scripts.get('common/'+file+'.txt', b'')))
                   if d == 0 and k == name]
        return matches[0] if len(matches) == 1 else ''

    def bind(caller, callee, template, arg, peer='prev'):
        calls = [v for k,v,_ in blocks(caller) if k == callee]
        if not any(re.findall(r'\b'+arg+r'\s*=\s*([\w@$.]+)',v)==[peer] for v in calls):
            return
        for op,scope,key in FLAGS.findall(template):
            suffix = '@$'+arg+'$'
            if not key.endswith(suffix):
                continue
            actual = key[:-len(suffix)]+'@'+peer
            if op == 'set':
                writes.add((scope,actual))
            else:
                reads.add((op,scope,actual))

    refit='scripted_triggers/sihai_refit'
    bind(body(refit,'sh156_home'),'sh156_home_for',
         body(refit,'sh156_home_for'),'COUNTRY',peer='root')
    trend='scripted_triggers/sihai_trend'
    choice=body('scripted_effects/sihai_trend','sh_trend_defence')
    if re.search(r'\bsh159_front\s*=\s*\{\s*DAYS\s*=\s*55\s*\}',choice):
        bind(body(trend,'sh159_front'),'sh_trend69_remaining',
             body(trend,'sh_trend69_remaining'),'PEER')
    relief='scripted_effects/sihai_war71'
    if re.search(r'\bsh151_review_relief\s*=\s*yes\b',
                 code(scripts.get('events/sihai_national71.txt',b''))):
        bind(body(relief,'sh151_review_relief'),'sh159_confirm_relief',
             body(relief,'sh159_confirm_relief'),'OPERATOR')

    # The old subject checked @root.overlord in its war and funding
    # predicates. Their shared mandate now scopes into that overlord
    # and back to the subject, where @prev is precisely @root.overlord.
    # Claim the old binding only if BOTH root-scoped paths still use it.
    plan,peace = 'scripted_triggers/sihai_plan','scripted_triggers/sihai_peace'
    mandate = ' '.join(body(plan,'sh201_mandate').split())
    authorized = ' '.join(body(plan,'sh_w81_authorized').split())
    arm = ' '.join(body(peace,'sh_arm43_funds').split())
    binding = ' '.join(body('scripted_effects/sihai_peace','sh_w30_bind').split())
    beginning = ' '.join(event_bodies(scripts).get('sihaiwater.487','').split())
    hooks = ' '.join(code(scripts.get('common/on_actions/sihai_campaign.txt',b'')).split())
    if (('country','sh_w134_liege@root.overlord') in writes
            and ('has','country','sh_w134_liege@prev') in reads
            and mandate.startswith('if = { limit = { is_subject = yes exists = overlord } '
                'if = { limit = { has_country_flag = sh_w30_committed } NOT = { has_country_flag = sh201_independent } '
                'overlord = { prev = { has_country_flag = sh_w134_liege@prev } } } ')
            and 'on_war_beginning = { events = { sihaiwater.487 ' in hooks
            and 'immediate = { remove_country_flag = sh_restore39_due remove_country_flag = sh_restore64_due '
                'sh_w30_bind = yes sh_w30_cancel = yes' in beginning
            and binding.startswith('if = { limit = { sh_028_active = yes sh_w81_authorized = yes ')
            and 'is_same_value = from.attacker' in binding
            and 'OR = { is_subject = no sh_w134_subject_principal = yes }' in binding
            and authorized.endswith('has_country_flag = sh_w30_committed NOT = { has_country_flag = sh_w30_hold } '
                                    'sh201_mandate = yes')
            and 'is_subject = yes is_same_value = root has_country_flag = sh_w30_ship' in arm
            and 'has_country_flag = sh_w30_committed NOR = { has_country_flag = sh_w30_hold '
                'has_country_flag = sh_arm43_ready } exists = overlord' in arm
            and 'AND = { is_same_value = root sh201_mandate = yes any_neighbor_country =' in arm):
        reads.add(('has','country','sh_w134_liege@root.overlord'))


def event_bodies(scripts):
    return {re.search(r'\bid\s*=\s*(sihaiwater\.\d+)', body)[1]: body
            for path, raw in scripts.items() if path.startswith('events/')
            for key, body, depth in blocks(code(raw)) if not depth and (key.endswith('_event') or key == 'event')}


def bind_outpost_owner(events, bodies, actions, text, writes, reads):
    """Map only the historical station survey accesses carried across .243 -> .244."""
    def direct(body, name):
        entries = [' '.join(b.split()) for k,b,d in blocks(body) if not d and k==name]
        return entries[0] if len(entries)==1 else ''

    # Old .243 read and consumed @root.owner on the callback ship's system.
    # The new country ROOT must be precisely that owner, and FROM that system.
    origin = bodies.get('sihaiwater.243','')
    callback = direct(direct(origin,'immediate'),'if')
    require(events.get('sihaiwater.243')=='ship_event' and events.get('sihaiwater.244')=='country_event'
            and direct(actions,'on_building_starbase_outpost')=='events = { sihaiwater.243 }'
            and all(len(re.findall(r'\bsihaiwater\.'+n+r'\b',text))==2 for n in ('243','244'))
            and 'exists = owner owner = { sh_028_active = yes ' in direct(origin,'trigger')
            and direct(callback,'limit')=='exists = solar_system'
            and direct(callback,'owner')=='country_event = { id = sihaiwater.244 days = 1 '
                'scopes = { from = root.solar_system } }',
            'Review outpost owner and system transfer to next-day confirmation')

    # Only count the historical @owner writer if the actual station ship is
    # owned by the same country and resides in this exact system.
    review = direct(bodies.get('sihaiwater.244',''),'immediate')
    guards = [
        'NOT = { exists = from }',
        'OR = { NOT = { has_global_flag = sh_runtime40_ready } sh_028_active = no }',
        'from = { NOT = { exists = starbase } }',
        'from = { NOT = { is_owned_by = root } }',
        'from = { starbase = { NOT = { is_controlled_by = root } } }',
        'from = { starbase = { NOT = { exists = ship } } }',
        'from = { starbase = { ship = { NAND = { is_owned_by = root exists = solar_system '
            'solar_system = { is_same_value = from } } } } }',
        'from = { starbase = { ship = { has_ship_flag = sh_settle_post@root } } }',
    ]
    prefix = ' '.join(('else_if' if i else 'if')+' = { limit = { '+g+' } log = }'
                      for i,g in enumerate(guards))
    require(review.startswith(prefix+' else = { '), 'Review outpost guard sequence before scope mapping')
    success = direct(review,'else')
    station = direct(direct(direct(success,'from'),'starbase'),'ship')
    require(station=='set_timed_ship_flag = { flag = sh_settle_post@root days = 1080 }'
            and ('ship','sh_settle_post@root') in writes,
            'Review confirmed station ship and settlement marker lifetime')
    observed = [b for k,b,d in blocks(success) if not d and k=='if'
                and direct(b,'limit')=='has_country_flag = sh_chart28_lead '
                    'from = { has_star_flag = sh_chart28_mine@root }']
    require(len(observed)==1 and direct(observed[0],'from')=='remove_star_flag = sh_chart28_mine@root'
            and all((op,'star','sh_chart28_mine@root') in reads for op in ('has','remove')),
            'Review same-country survey check and removal on the confirmed outpost system')
    writes.add(('ship','sh_settle_post@owner'))
    reads.update((op,'star','sh_chart28_mine@root.owner') for op in ('has','remove'))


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


def baseline(revision=BASELINE, version=None):
    result = subprocess.run(['git', 'archive', '--format=tar', revision, PREFIX],
                            cwd=ROOT, check=True, stdout=subprocess.PIPE)
    with tarfile.open(fileobj=io.BytesIO(result.stdout), mode='r:') as archive:
        if version:
            descriptor = archive.extractfile(PREFIX + 'descriptor.mod').read().decode('utf-8-sig')
            require(re.findall(r'(?m)^version\s*=\s*"([^"]+)"', descriptor) == [version],
                    'Revision and descriptor version disagree at ' + revision)
        return {a.name[len(PREFIX):]: archive.extractfile(a).read()
                for a in archive if a.isfile() and a.name.endswith('.txt')}


def index(scripts):
    events, defs = {}, set()
    issues, origins = [], {}
    for path, raw in scripts.items():
        text = code(raw)
        depth = 0
        for brace in re.findall('[{}]', text):
            depth += (1 if brace == '{' else -1)
            if depth < 0:
                issues.append(path + ': unexpected closing brace')
                break
        if depth > 0:
            issues.append(f'{path}: {depth} unclosed block(s)')
        if path.startswith('events/'):
            found = EVENT.findall(text)
            require(found and len(found) == len(re.findall(r'(?m)^(?:\w+_event|event)\s*=', text)),
                    'Unrecognized event definition in ' + path)
            for scope, event in found:
                if event in events:
                    issues.append(f'Duplicate {event} in {origins[event]} ({events[event]}) and {path} ({scope})')
                    continue
                events[event] = scope
                origins[event] = path
        for key in DEFINITION.findall(text):
            require(key not in defs, 'Duplicate ' + key)
            defs.add(key)
    require(not issues, ' | '.join(issues))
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
                require(outer in ('sh_vendor_reply', 'sh_sol_record', 'sh_war28_record', 'sh_ratify79'), 'Review delay template ' + outer)
                args = [dict(ARG.findall(b)) for k,b,d in calls if d and k == outer]
                require(args, 'No callers for ' + outer)
                if outer == 'sh_ratify79':
                    study=' '.join(event_bodies(scripts).get('sihaiwater.159','').split())
                    extra='sh_ratify88_passage@from' in study
                    if extra:
                        require(study.count('sh_ratify79 = { PEER = from }')==1 and
                                study.index('flag = sh_ratify88_passage@from days = 360') <
                                study.index('sh_ratify79 = { PEER = from }'),
                                'Review bilateral evidence before ratification')
                    passive=any(k=='sh_ratify89_submit' and not d for k,b,d in calls)
                    require(sorted(a.get('PEER','') for a in args)==['$ALLY$','from']+['from']*(extra+passive),
                            'Review aid, access and reciprocal study ratification bindings')
                    allies=[dict(ARG.findall(b))['ALLY'] for k,b,d in calls if d and k=='sh_aid28_recognise']
                    require(sorted(allies)==['from','root'] and ' '.join(data.split())==
                            'id = sihaiwater.7901 days = 75 scopes = { from = $PEER$ }',
                            'Unexpected parliamentary review timing or peer')
                    args=[{'PEER':value} for value in ['from',*allies]]
                if outer == 'sh_war28_record':
                    peers = {a.get('PEER') for a in args}
                    if peers == {'root','from'}:
                        relay=' '.join(event_bodies(scripts)['sihaiwater.235'].split())
                        require('is_scope_type = war exists = attacker exists = defender' in relay and
                                'attacker = { country_event = { id = sihaiwater.236 scopes = { from = prev.defender } }' in relay and
                                'fromfrom = { is_scope_type = country } fromfromfrom = { is_scope_type = country }' in relay and
                                'fromfrom = { country_event = { id = sihaiwater.236 scopes = { from = fromfromfrom } }' in relay and
                                relay.count('id = sihaiwater.236')==2 and 'sh_war28_record' not in relay,
                                'Review status quo relay')
                    else:
                        require(peers == {'root','from','fromfrom','fromfromfrom'}, 'Review legacy peace bindings')
            for params in args:
                literal = ' '.join(data.split())
                for name, value in params.items():
                    literal = literal.replace('$' + name + '$',value)
                m = re.fullmatch(r'id = (sihaiwater\.\d+) days = (\d+)(?: scopes = \{ (from = [\w.]+(?: fromfrom = [\w.]+(?: fromfromfrom = [\w.]+)?)?) \})?',literal)
                require(m and int(m[2]) > 0 and events.get(m[1]) == kind, 'Review delay: ' + kind + ' ' + literal)
                forms.add((kind,m[1],int(m[2]),m[3] or 'implicit'))
    return forms


def check_monthly_handoff(monthly, actions, local):
    """Check the monthly fallback and pre-retirement cleanup shared with .389."""
    require(re.search(r'\bon_monthly_pulse_country\s*=\s*\{\s*events\s*=\s*\{\s*sihaiwater\.6\b', actions)
            and len(re.findall(r'\bsihaiwater\.6\b', actions)) == 1,
            'Review monthly handoff hook')
    machine = ('is_multiplayer = no is_ai = yes is_country_type = default NOR = { '
               'has_country_flag = sihai_l3_initial_ai has_country_flag = sihai_l4_initial '
               'has_country_flag = sh_retired }')
    require(local['sh_machine'] == machine
            and local['sh_active'] == 'has_global_flag = sh_runtime40_ready has_country_flag = sh_start ' + machine
            and local['sh_028_active'] == 'has_country_flag = sh_campaign_028 sh_active = yes'
            and local['sh_mask121_actor'] == 'has_country_flag = sh_mask80_cast sh_028_active = yes '
            'is_subject = no is_nomadic = no is_gestalt = no is_homicidal = no',
            'Review monthly AI and reserve eligibility')
    require(' '.join(monthly.split()).startswith(
            'id = sihaiwater.6 hide_window = yes is_triggered_only = yes '
            'trigger = { is_multiplayer = no has_country_flag = sh_start OR = { has_global_flag = sh_runtime40_ready '
            'sh_machine = no } } immediate = { if = { limit = { has_country_flag = sh_mask80_cast } '
            'if = { limit = { sh_active = yes } sh_mask121_tick = yes } else = { sh_fund121_tick = yes } } '
            'if = { limit = { sh_machine = no } sh_retire28 = yes sh_reopen = yes } '
            'else_if = { limit = { sh_active = yes } '), 'Lost monthly fallback')
    # For an inactive country sh_mask121_actor is false. Match all reachable
    # operations, including both helpers. Only the guarded AI branch may vary.
    fund = local['sh_fund121_tick']
    growth = [body for key,body,depth in blocks(fund) if not depth and key == 'else_if']
    require(len(growth) == 1 and growth[0].startswith(' limit = { sh260_story_aid = yes sh_mask80_hidden = yes has_country_flag = sh_fund121_open } ')
            and fund == 'sh260_secret_cleanup = yes sh_secret129_capacity_sync = yes if = { limit = { sh_mask121_actor = no } '
            'if = { limit = { sh_028_active = yes NOT = { has_country_flag = sh_mask80_exposed } } '
            'if = { limit = { has_country_flag = sh_fund121_open } remove_country_flag = sh_fund121_open '
            'remove_country_flag = sh_fund121_wait remove_modifier = sh_secret121_growth log = } } '
            'else_if = { limit = { OR = { has_country_flag = sh_fund121_open is_variable_set = sh_fund121_pool } } '
            'sh_fund121_close = yes } '
            'if = { limit = { has_modifier = sh_secret121_active } remove_modifier = sh_secret121_active } '
            'if = { limit = { has_modifier = sh_secret121_forced } remove_modifier = sh_secret121_forced } } '
            'else_if = {' + growth[0] + '}', 'Review inactive reserve cleanup before handoff')
    # Only an unpaid legacy closure can be repaired. The permanent
    # disclosure flag prevents a post-payment return to the hidden role.
    require('NOT = { has_country_flag = sh_mask80_exposed }' in local['sh_mask80_hidden']
            and not any('remove_country_flag = sh_mask80_exposed' in b for b in local.values())
            and 'limit = { sh260_story_aid = yes sh_mask80_hidden = yes has_country_flag = sh_fund121_closed } '
            'remove_country_flag = sh_fund121_closed' in local['sh_fund121_begin']
            and 'if = { limit = { is_variable_set = sh_fund121_pool } log = } '
            'else = { set_variable = { which = sh_fund121_pool value = 0 } } '
            'set_timed_country_flag = { flag = sh_fund121_wait days = 1800 }' in local['sh_fund121_begin']
            and 'has_country_flag = sh_fund121_open has_country_flag = sh_mask80_exposed '
            'NOT = { has_country_flag = sh_fund121_closed }' in local['sh_fund121_release']
            and local['sh_fund121_release'].endswith('sh_fund121_close = yes }'),
            'Review suspended reserve, legacy reopening or single payout guard')
    require(local['sh_fund121_close'] ==
            'set_country_flag = sh_fund121_closed remove_country_flag = sh_fund121_open '
            'remove_country_flag = sh_fund121_wait clear_variable = sh_fund121_pool remove_modifier = sh_secret121_growth'
            and local['sh_secret129_capacity_sync'] ==
            'if = { limit = { sh260_story_aid = yes sh_mask121_actor = yes } if = { limit = { NOT = { has_modifier = sh_secret129_capacity } } '
            'add_modifier = { modifier = sh_secret129_capacity days = -1 } '
            'if = { limit = { has_modifier = sh_secret129_capacity } log = } } } '
            'else_if = { limit = { has_modifier = sh_secret129_capacity } remove_modifier = sh_secret129_capacity log = }',
            'Review reserve or capacity cleanup helpers')


def check_owners(bodies, actions, text):
    callback = 'sihaiwater.389'
    require(re.search(r'\bon_new_country_selected\s*=\s*\{\s*events\s*=\s*\{\s*sihaiwater\.389\s*\}',actions),
            'Missing country selection hook')
    require(' '.join(bodies[callback].split()).endswith(
        'trigger = { is_multiplayer = no is_ai = no OR = { has_country_flag = sh_start '
        'has_country_flag = sh_entry65_pending has_country_flag = sh_orbit39_transition } } '
        'immediate = { if = { limit = { has_country_flag = sh_start } '
        'if = { limit = { has_country_flag = sh_mask80_cast } sh_fund121_tick = yes } '
        'sh_retire28 = yes sh_reopen = yes } '
        'else = { set_country_flag = sh_retired } remove_country_flag = sh_entry65_pending '
        'remove_country_flag = sh_orbit39_transition }'),
        'Review control change guard')
    local = {k:' '.join(b.split()) for k,b,d in blocks(text)
             if not d and (k.startswith('sh_') or k in ('sh232_clear','sh245_clear'))}
    check_monthly_handoff(bodies['sihaiwater.6'], actions, local)
    retire = [' '.join(b.split()) for k,b,d in blocks(text) if not d and k == 'sh_retire28']
    require(retire == ['remove_country_flag = sh_n71_pending remove_country_flag = sh_n71_quarter '
                       'remove_country_flag = sh_n71_hearing remove_country_flag = sh_i72_wait remove_country_flag = sh_w98_wait '
                       'remove_country_flag = sh_mask99_wait remove_country_flag = sh_mask80_orders '
                       'remove_country_flag = sh_mask88_bound remove_country_flag = sh_mask99_standby remove_country_flag = sh_n71_committed '
                       'remove_country_flag = sh_n71_callback clear_variable = sh_n71_slot '
                       'remove_country_flag = sh_start remove_country_flag = sh_campaign_028 '
                       'set_country_flag = sh_retired '
                       'remove_country_flag = sh_temper31_set remove_country_flag = sh_temper31_careful '
                       'remove_country_flag = sh_temper31_measured remove_country_flag = sh_temper31_enterprising '
                       'remove_country_flag = sh_temper31_local remove_country_flag = sh_temper31_balanced '
                       'remove_country_flag = sh_temper31_outward sh_cancel_campaign = yes'],
            'Review retirement cleanup')
    # Traverse literal local cleanup calls. Any additional operation needs review.
    port_ops = {'sh_bridge39_forget': 'every_owned_starbase',
                'sh_port51_sample': 'has_starbase_flag', 'sh_port51_drop': 'remove_starbase_flag'}
    require(' '.join(local['sh_port51_sample'].split()) ==
            'OR = { has_starbase_flag = sh_port51_shipyard has_starbase_flag = sh_port51_anchorage has_starbase_flag = sh_port61_empty }'
            and ' '.join(local['sh_port51_drop'].split()) ==
            'remove_starbase_flag = sh_port61_empty remove_starbase_flag = sh_port51_shipyard remove_starbase_flag = sh_port51_anchorage'
            and 'OR = { has_country_flag = sh_port51_watch has_country_flag = sh_port61_track }'
            in ' '.join(local['sh_bridge39_forget'].split())
            and 'remove_country_flag = sh_port61_track' in ' '.join(local['sh_posture42_clear'].split())
            and 'every_owned_starbase = { limit = { sh_port51_sample = yes } sh_port51_drop = yes }'
            in ' '.join(local['sh_bridge39_forget'].split()), 'Review starbase observation cleanup')
    seen, pending = set(), ['sh_retire28','sh_reopen']
    allowed = set(('if limit OR NOT root every_relation log is_variable_set clear_variable '
                   'remove_country_flag set_country_flag set_timed_country_flag has_country_flag '
                   'days flag AXIS PARTY PEER sh_028_active').split())
    while pending:
        key = pending.pop()
        if key in seen:
            continue
        seen.add(key)
        if key == 'sh245_clear':
            # Do not allow a generic target lookup or mutation on handoff.
            # Only discard this country's pending observation and its timer.
            require(local[key] ==
                    'if = { limit = { exists = event_target:sh245_post@this } '
                    'clear_global_event_target = sh245_post@this } '
                    'remove_country_flag = sh245_open remove_country_flag = sh245_risk',
                    'Review the exact per-country late outpost cleanup on handoff')
            continue
        if key == 'sh232_clear':
            require(local[key] ==
                    'if = { limit = { exists = event_target:sh232_site@this } '
                    'event_target:sh232_site@this = { remove_star_flag = sh232_target@prev } '
                    'clear_global_event_target = sh232_site@this } '
                    'remove_country_flag = sh230_advance remove_country_flag = sh230_caution '
                    'remove_country_flag = sh249_via remove_country_flag = sh251_ore '
                    'remove_country_flag = sh232_live remove_country_flag = sh232_selected '
                    'clear_variable = sh232_a clear_variable = sh232_b '
                    'clear_variable = sh232_c clear_variable = sh232_d',
                    'Review the exact per-country survey pointer revoked on handoff')
            continue
        for op in re.findall(r'(?<![\w.$])(\w+)\s*=',local[key]):
            # An inquiry can outlive all ordinary fleet estimates. During
            # handoff only the observer's own pending flag may be read.
            if key == 'sh_forget_fleet_views' and op == 'any_relation':
                require([(depth, body.strip()) for name,body,depth in blocks(local[key])
                         if name == 'any_relation'] == [(3, 'root = { has_country_flag = sh189_follow@prev }')]
                        and 'any_relation = { root = { has_country_flag = sh189_follow@prev } } } } '
                        'every_relation = { limit = { root = { OR = {' in local[key]
                        and 'remove_country_flag = sh189_follow@$PARTY$' in local['sh_erase_assessment'],
                        'Review pending fleet inquiry cleanup on handoff')
                continue
            # Stop preparing against this particular peer after loss of
            # contact or a new treaty. Only allow these predicates here.
            # From a relation PREV restores the original sponsor. Do
            # not authorize PREV for arbitrary handoff operations.
            if key == 'sh_bilateral85_clear' and op == 'prev':
                require(' '.join(local[key].split()) ==
                        'if = { limit = { has_country_flag = sh_bilateral85_bound } '
                        'remove_country_flag = sh_bilateral85_bound every_relation = { '
                        'limit = { prev = { has_country_flag = sh_bilateral85_peer@prev } } '
                        'prev = { remove_country_flag = sh_bilateral85_peer@prev } } }',
                        'Review bilateral peer cleanup on handoff')
                continue
            if key == 'sh_trend_clear_axis' and op in {
                    'NOR','INTEL','is_neighbor_of','has_truce','has_commercial_pact',
                    'has_defensive_pact','has_non_aggression_pact','has_research_agreement',
                    'is_in_federation_with'}:
                continue
            if key == 'sh_trend_fresh' and op in {
                    'has_communications','has_intel','who','intel','has_stale_intel'}:
                continue
            if op in allowed or port_ops.get(key) == op:
                continue
            require(op in local,'Review operation during control change: ' + op)
            pending.append(op)
    require({'sh_recall_access','sh_cap28_close','sh_cancel_session','sh_cancel_campaign','sh_service28_stop','sh_dispatch28_cancel','sh_aid28_stop'} <= seen, 'Missing handoff cleanup')
    require(port_ops.keys() <= seen, 'Missing starbase handoff cleanup')
    require('sh245_clear' in seen and local['sh_adapt39_retire'].startswith('sh245_clear = yes '),
            'Missing unconditional late outpost cleanup on handoff')
    print('Selection and monthly handoff revoke AI registration even while disconnected. Local cleanup blocks:',len(seen))
    print('Player letter declarations (no live option or timeout test):')
    for number, stamp, days, check, neutral in (
        (451,'aid28_letter',15,'aid28_offer','AID_PASS'),
        (442,'aid28_letter',15,'aid28_player','AID_SKIP'),
        (408,'dispatch28_letter',24,'dispatch28_offer','DISPATCH_SKIP'),
        (238,'kin28_letter',90,'kin28_letter','KIN_DECLINE'),
        (303,'route28_letter',105,'player28_letter','ROUTE_DECLINE'),
        (13002,'border130_letter',90,'border130_live','BORDER130_SILENT'),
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
        for opt in options[0 if number in (303,13002) else 1:]:
            guard = 'limit = { sh_' + check + ' = yes has_country_flag = ' + token + ' }'
            require(guard + ' remove_country_flag = ' + token in opt, 'Review option for ' + stamp)
        guards = [' '.join(b.split()) for k,b,d in blocks(msg) if not d and k == 'abort_trigger']
        cancels = [' '.join(b.split()) for k,b,d in blocks(msg) if not d and k == 'abort_effect']
        shown = {451:'aid28_mail',442:'aid28_mail',408:'dispatch28_mail',238:'kin28_mail_recent',303:'route28_mail',
                 13002:'route28_mail',304:'trade28_mail',311:'trade28_mail'}.get(number,'review28_shown@from')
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


RETIRED_TRANSPORT = set((
    'sh_runtime40_ping sh_runtime40_ack sh_runtime65_check sh_runtime69_wait sh_runtime69_close '
    'sh_runtime68_expire sh_runtime68_match sh_status45_offline sh_bridge39_export '
    'sh_posture42_observe sh_posture42_export sh_posture42_rows sh_exchange67_traits sh_epoch53_reset'
).split())
OLD_HUMAN_FLAGS = {'sh_runtime40_announced', 'sh_runtime40_wait', 'sh_probe70_check', 'sh_return68_open'}
OLD_HUMAN_VARS = {'sh_return68_rows'} | {'sh_runtime40_' + letter for letter in 'abcd'}


def check_load_activation(bodies, events, actions, text):
    """Keep the unscoped load callback and review the RC43 migration in place."""
    hooks = [(k,' '.join(b.split())) for k,b,d in blocks(actions)
             if not d and k.endswith('save_game_load')]
    require(hooks == [('on_single_player_save_game_load','events = { sihaiwater.550 }')]
            and events.get('sihaiwater.550') == 'event'
            and len(re.findall(r'\bsihaiwater\.550\b',text)) == 2,
            'Review unique single-player session load hook')
    # The event has no country ROOT. Inside a saved fleet or system, PREV
    # is the enrolled observer. Neither a transferred fleet nor another
    # country's site markers may be touched. A live pointer is required.
    migration = (
        'if = { limit = { has_country_flag = sh_start has_country_flag = sh_campaign_028 '
        'OR = { exists = event_target:sh234_fleet@this exists = event_target:sh234_site@this } } '
        'if = { limit = { exists = event_target:sh234_fleet@this } '
        'event_target:sh234_fleet@this = { if = { limit = { is_owned_by = prev is_controlled_by = prev } '
        'remove_fleet_flag = sh234_scout remove_fleet_flag = sh234_seen } } '
        'clear_global_event_target = sh234_fleet@this } '
        'if = { limit = { exists = event_target:sh234_site@this } '
        'event_target:sh234_site@this = { remove_star_flag = sh234_scout@prev '
        'remove_star_flag = sh234_later@prev remove_star_flag = sh242_idle@prev '
        'remove_star_flag = sh242_stall@prev } clear_global_event_target = sh234_site@this } '
        'remove_country_flag = sh234_search remove_country_flag = sh234_hold remove_country_flag = sh234_notice } '
    )
    require(' '.join(bodies.get('sihaiwater.550','').split()) ==
            'id = sihaiwater.550 hide_window = yes is_triggered_only = yes trigger = { is_multiplayer = no } '
            'immediate = { log = sh_runtime71_begin = yes if = { limit = { has_global_flag = sh260_story_selected } '
            'log = } else = { log = } every_country = { sh260_secret_cleanup = yes '
            'if = { limit = { has_country_flag = sh260_offer } remove_country_flag = sh260_offer } '
            'if = { limit = { is_country_type = default } '
            + migration +
            'if = { limit = { is_ai = no } sh_runtime40_reset = yes country_event = { id = sihaiwater.389 } '
            'country_event = { id = sihaiwater.222 days = 1 } } '
            'else_if = { limit = { sh_active = yes } sh_bridge39_clear = yes '
            'if = { limit = { has_country_flag = sh_campaign_028 } country_event = { id = sihaiwater.553 } } '
            'else = { country_event = { id = sihaiwater.307 } } } } } }',
            'Review loaded session activation, retired survey cleanup, control transfer or enrolled AI cleanup')
    # Exact body above plus no outside reference makes cleanup single-use.
    # sh234_charted and local hearing candidates remain active.
    retired = re.compile(r'\b(?:sh234_(?:fleet|site|scout|seen|later|search|hold|notice|best|score)|sh242_(?:idle|stall))\b')
    require(retired.findall(text) == retired.findall(migration),
            'Retired survey nomination data used outside the guarded load cleanup')


def check_reload_cleanup(local):
    """Allow only cleanup of obsolete transport data, never a reset of plans or promises."""
    allowed = set(('if limit is_multiplayer is_ai has_modifier remove_country_flag '
                   'clear_variable remove_modifier').split())
    sets = [
        ('sh_runtime40_reset', OLD_HUMAN_FLAGS | OLD_HUMAN_VARS |
         {'sh_runtime40_first', 'sihai45_online', 'sihai45_offline'}),
        ('sh_bridge39_clear', {'sh_role65_subject', 'sh_role65_independent', 'sh_posture42_pending',
                               'sh_revoke41_ticket', 'sh_ticket39'} | {'sh_ticket39_' + a for a in 'abcd'}),
    ]
    for root, transient in sets:
        pending, seen, removed = [root], set(), set()
        while pending:
            key = pending.pop()
            require(key not in seen, 'Recursive or repeated reload helper ' + key)
            seen.add(key)
            for op, value in re.findall(r'(?<![\w.$])(\w+)\s*=\s*([\w@$.]*)', local[key]):
                if op in local:
                    require(value == 'yes', 'Review reload helper parameters ' + op)
                    pending.append(op)
                    continue
                require(op in allowed, 'Unreviewed reload operation ' + key + ' ' + op)
                if op.startswith('remove_') or op == 'clear_variable':
                    removed.add(value)
        require(removed == transient, 'Review reload cleanup: ' + root + ' ' + str(removed ^ transient))


def reviewed_retirements(version, scripts, markers, local, bodies, actions, text):
    """Validate known temporary flags and their replacements before retiring individual operations."""
    old = ' '.join(' '.join(map(code, scripts.values())).split())
    retired, dropped = set(), set()
    release = tuple(map(int, version.split('.')))

    def timed(name, days, latest, operations):
        require(release <= latest and name not in text, 'Unexpected re-use of ' + name)
        writers = re.findall(r'\bset_(?:timed_)?country_flag = (?:\{ flag = )?' + re.escape(name) +
                             r'(?![\w@$.])([^}]*)', old)
        require(writers and all(x.strip() == 'days = ' + str(days) for x in writers),
                'Review lifetime of ' + name)
        retired.add(('country', name))
        dropped.update((op, 'country', name) for op in operations)

    if ('country', 'sh_mode30_low') in markers:
        # A generic old warning has no reliable resource or depletion horizon.
        # Keep the old reader/removal checks. Retire only the old timed writer.
        writers = re.findall(r'\bset_(?:timed_)?country_flag = (?:\{ flag = )?sh_mode30_low\b([^}]*)', old)
        tick = local['sh_mode30_tick']
        require(writers and all(x.strip() == 'days = 45' for x in writers)
                and len(re.findall(r'\bsh_mode30_low\b', text)) == 2
                and 'if = { limit = { has_country_flag = sh_mode30_low } remove_country_flag = sh_mode30_low ' in tick
                and 'remove_country_flag = sh_mode30_sustained sh264_shortage = { GOOD = energy }' in tick
                and 'flag = sh270_risk_$GOOD$ days = 45' in local['sh264_shortage']
                and all('sh264_shortage = { GOOD = '+good+' }' in tick and
                        'has_country_flag = sh270_risk_'+good in local['sh_mode30_recent']
                        for good in ('energy','minerals','food','consumer_goods')),
                'Review retirement of the untyped shortage warning')
        retired.add(('country','sh_mode30_low'))
    if ('country', 'sh_open_check') in markers:
        timed('sh_open_check', 1, (0, 39, 0), ('has', 'remove'))
        require('if = { limit = { has_closed_borders = from } remove_country_flag = sh_appeal48_owned@from '
                'set_closed_borders = { who = from status = no } if = { limit = { NOT = { has_closed_borders = from } } '
                'set_timed_country_flag = { flag = sh_granted@from days = 1800 }' in local['sh_open_own_side'],
                'Review immediate access verification')
    if ('country', 'sh_progress_civic') in markers:
        timed('sh_progress_civic', 165, (0, 49, 0), ('has', 'remove'))
        require('trigger = { always = no } immediate = { }' in ' '.join(bodies['sihaiwater.133'].split())
                and 'sihaiwater.133' not in actions
                and all('sh_civic44_observe = yes' in bodies['sihaiwater.' + n] for n in ('131', '134'))
                and 'flag = sh_reform49_seen days = 165' in local['sh_civic44_observe']
                and 'has_country_flag = sh_reform49_seen' in local['sh_learn_plan']
                and 'remove_country_flag = sh_reform49_seen' in local['sh_end_plan'],
                'Review civic replacement and retired leader callback')
    if ('country', 'sh_mask80_scan') in markers:
        # Only .8020's old yearly sampling lock was retired. It was neither
        # evidence of exposure nor an address for a pending callback.
        timed('sh_mask80_scan', 350, (0, 80, 17), ('has',))
        common = ('id = sihaiwater.8020 is_triggered_only = yes hide_window = yes '
                  'trigger = { has_global_flag = sh_mask80_drawn OR = { sh_player28 = yes sh_028_active = yes } '
                  'has_spynetwork = yes ')
        contact = ('sh_probe28_station = yes owner = { is_same_value = root has_communications = prev.target } '
                   'target = { is_country_type = default has_communications = root NOT = { is_same_value = root } } ')
        previous = ' '.join(event_bodies(scripts)['sihaiwater.8020'].split())
        require(old.count('sh_mask80_scan') == 2 and old.count('sihaiwater.8020') == 2
                and 'on_yearly_pulse_country = { events = { sihaiwater.8020 } }' in old
                and previous == common + 'NOT = { has_country_flag = sh_mask80_scan } } immediate = { '
                'set_timed_country_flag = { flag = sh_mask80_scan days = 350 } random_spynetwork = { limit = { '
                + contact + 'is_spynetwork_level >= 60 } target = { sh_mask80_reveal = yes } log = } }',
                'Review retired yearly network sampling lock')
        require(text.count('sihaiwater.8020') == 2
                and 'on_monthly_pulse_country = { events = { sihaiwater.8020 } }' in ' '.join(actions.split())
                and ' '.join(bodies['sihaiwater.8020'].split()) == common + '} immediate = { every_spynetwork = { '
                'limit = { is_spynetwork_level >= 50 ' + contact + 'OR = { is_spynetwork_level >= 80 '
                'target = { is_variable_set = sh_mask121_finished check_variable = { which = sh_mask121_finished '
                'value >= 5 } } } } target = { if = { limit = { sh_mask80_hidden = yes } '
                'set_timed_country_flag = { flag = sh_mask121_detected days = 1 } sh_mask80_reveal = yes } } } }',
                'Review replacement monthly network checks')
    if ('country', 'sh_call42_recent') in markers:
        timed('sh_call42_recent', 110, (0, 47, 0), ('has',))
        if ('country', 'sh_call44_source@from') in markers:
            timed('sh_call44_source@from', 110, (0, 47, 0), ('has',))
        require('has_country_flag = sh_aid28_delivery has_country_flag = sh_call44_wait' in
                local['sh_posture42_can_relief'] and 'flag = sh_aid28_ticket@root days = 24' in text
                and 'flag = sh_call44_wait days = 20' in bodies['sihaiwater.443']
                and 'has_country_flag = sh_aid28_ticket@from has_country_flag = sh_call44_sampled'
                in bodies['sihaiwater.443'], 'Review replacement aid ticket and wait window')
    if version == '0.39.0':
        # Three stale reads had no binding in the revision that introduced them.
        for source in (old, ' '.join(text.split())):
            require(set(re.findall(r'sh_account28_revise = \{ TOPIC = ([^ ]+) ', source)) ==
                    {'lab', 'civic', 'firm'}, 'Unexpected revision topic')
        for topic in ('pact', 'claim', 'site'):
            name = 'sh_account28_soft_' + topic
            require(('country', name) not in markers and
                    'sh_adapt39_avoid = { KIND = ' + topic + ' } NOT = { has_country_flag = sh_strain_' +
                    topic + ' }' in local['sh_propose'], 'Review unbound account topic ' + topic)
            dropped.add(('has', 'country', name))
    if retired:
        print('  reviewed retired temporary flags (old values ignored)', sorted(retired))
    return retired, dropped



# 0.80.15 removed these bids, industry selectors and envoy recalls. Never
# infer retirement from a missing definition or from a name prefix.
RETIRED_BIDS = set("""
sh_cap28_crystals sh_cap28_gas sh_cap28_motes sh_office28_planets sh_refit28_build_alloys
sh_refit28_build_food sh_refit28_upgrade_alloys sh_refit28_upgrade_food sh_settle_colony_alloys
sh_settle_colony_consumer_goods sh_settle_colony_energy sh_settle_colony_food
sh_settle_colony_minerals sh_settle_habitat_alloys sh_settle_habitat_influence
sh_settle_nexus_alloys sh_settle_outpost_alloys sh_settle_outpost_influence sihai_bio_armies
sihai_bio_port_reserve sihai_bio_ready sihai_bio_station sihai_buffer sihai_dispatch_alloys
sihai_dispatch_food sihai_drawdown_bio_mine sihai_drawdown_mine sihai_frontier_food
sihai_frontier_minerals sihai_home_armies sihai_local sihai_local45_alloys sihai_local45_buffer
sihai_local45_customs sihai_local45_food sihai_mask_alloy_buffer sihai_mask_alloy_ships
sihai_mask_food_buffer sihai_mask_food_ships sihai_mat_industry sihai_mat_market
sihai_muster30_alloys sihai_muster30_food sihai_nonmineral_trade sihai_plan_aid_alloys
sihai_plan_aid_food sihai_plan_commercial sihai_plan_customs sihai_plan_mega sihai_plan_restore
sihai_plan_settle sihai_plan_sponsor sihai_plan_staff sihai_port_reserve sihai_ready
sihai_reanimated_armies sihai_relay_reserve sihai_retrofit sihai_science_reserve sihai_station
""".split())
RETIRED_RULES = set("""
sh_choose_industry sh_collective_industry sh_envoy28_authorized sh_envoy28_bond_reason
sh_envoy28_candidate sh_envoy28_consider sh_envoy28_demand sh_envoy28_incident sh_envoy28_kin
sh_envoy28_peer sh_envoy28_request sh_envoy28_room sh_envoy28_same sh_envoy62_priority
sh_envoy_recall_allowed sh_flank40_candidate sh_flank40_consider sh_flank40_peer sh_flank40_request
sh_flank40_same sh_flank40_threat sh_stellar_owner89
""".split())
RETIRED_BINDINGS = {
    ('sh_redirect_world', 'FIELD', 'sh_industry_goods'),
    ('sh_redirect_world', 'PEOPLE', 'sh_artisan_people'),
    ('sh_redirect_world', 'SITE', 'sh_factory_site'),
    ('sh_specialise_world', 'FIELD', 'sh_field_food'),
    ('sh_specialise_world', 'FIELD', 'sh_field_ore'),
    ('sh_specialise_world', 'FIELD', 'sh_field_power'),
}
RETIRED_RULES |= {'sh_local45_'+key for key in ('gate','short','buffer','danger','defend','alloys','food','customs')}
RETIRED_WRITES = {
    ('global', 'sh_runtime45_session'),
    ('country', 'sh_civic73_done'),
    ('country', 'sh_envoy28_idle'),
    ('country', 'sh_envoy28_ai@prev'),
    ('country', 'sh_envoy28_bond@prev'),
    ('country', 'sh_envoy28_case@prev'),
    ('country', 'sh_envoy28_human@prev'),
    ('country', 'sh_envoy28_need@from'),
    ('country', 'sh_envoy28_open'),
    ('country', 'sh_envoy28_peer_rest@from'),
    ('country', 'sh_envoy28_pledge@prev'),
    ('country', 'sh_envoy28_rest'),
    ('country', 'sh_envoy28_spy@prev'),
    ('country', 'sh_envoy28_verify@from'),
    ('country', 'sh_envoy67_cause@from'),
    ('country', 'sh_envoy67_sponsor@ruler'),
    ('country', 'sh_envoy67_window'),
    ('country', 'sh_flank40_case@prev'),
    ('country', 'sh_flank40_mutual@from'),
    ('country', 'sh_flank40_verify@from'),
    ('leader', 'sh_envoy28_requested@root'),
    ('leader', 'sh_envoy28_review@root'),
    ('leader', 'sh_flank40_request@root'),
    ('leader', 'sh_flank40_review@root'),
}
RETIRED_USES = {
    ('has', 'global', 'sh_runtime45_session'),
    ('has', 'country', 'sh_acute'),
    ('has', 'country', 'sh_awakened_war'),
    ('has', 'country', 'sh_civic73_done'),
    ('has', 'country', 'sh_cost_energy'),
    ('has', 'country', 'sh_cost_food'),
    ('has', 'country', 'sh_edge39_watch'),
    ('has', 'country', 'sh_envoy28_bond@from'),
    ('has', 'country', 'sh_envoy28_idle'),
    ('has', 'country', 'sh_envoy28_peer_rest@prev'),
    ('has', 'country', 'sh_envoy28_pledge@from'),
    ('has', 'country', 'sh_envoy28_rest'),
    ('has', 'country', 'sh_envoy28_return@from'),
    ('has', 'country', 'sh_envoy28_spy@from'),
    ('has', 'country', 'sh_fallen_war'),
    ('has', 'country', 'sh_gain_consumer_goods'),
    ('has', 'country', 'sh_gain_energy'),
    ('has', 'country', 'sh_gain_food'),
    ('has', 'country', 'sh_local_energy'),
    ('has', 'country', 'sh_local_food'),
    ('has', 'country', 'sh_local_ore'),
    ('has', 'leader', 'sh_envoy28_review@root'),
    ('has', 'leader', 'sh_flank40_review@root'),
    ('remove', 'country', 'sh_envoy28_ai@prev'),
    ('remove', 'country', 'sh_envoy28_bond@from'),
    ('remove', 'country', 'sh_envoy28_bond@prev'),
    ('remove', 'country', 'sh_envoy28_human@prev'),
    ('remove', 'country', 'sh_envoy28_pledge@from'),
    ('remove', 'country', 'sh_envoy28_pledge@prev'),
    ('remove', 'country', 'sh_envoy28_spy@from'),
    ('remove', 'country', 'sh_envoy28_spy@prev'),
    ('remove', 'country', 'sh_local_energy'),
    ('remove', 'country', 'sh_local_food'),
    ('remove', 'country', 'sh_local_ore'),
}
RETIRED_DELAYS = {
    ('country_event', 'sihaiwater.' + n, days, 'from = prev fromfrom = prevprev')
    for n in ('396', '484') for days in (35, 75)
} | {
    ('country_event', 'sihaiwater.' + n, 5, 'from = from fromfrom = fromfrom')
    for n in ('397', '485')
}


# These historical targets retain their original event types. A queued
# callback may clear only its own observation, never start or score a job.
SITE_DELAYS = {(kind+'_event','sihaiwater.'+str(n),days,source)
               for kind,n,days,source in (
    ('country',44,45,'implicit'), ('country',45,60,'implicit'), ('country',261,175,'implicit'),
    ('country',512,2,'from = root'), ('planet',167,180,'from = root'), ('planet',194,240,'from = root'),
    ('planet',232,540,'from = root'), ('planet',332,180,'from = root'), ('planet',431,504,'from = root'),
    ('planet',439,16,'from = from'), ('planet',495,60,'from = root.owner'), ('planet',496,300,'from = root.owner'),
    ('planet',513,90,'from = root'), ('planet',513,90,'from = from'), ('planet',7237,270,'from = from'))}
SITE_UNUSED = {'sihaiwater.'+str(n) for n in (46,47,60,61,62,260,262,394,395)}
SITE_IDS = SITE_UNUSED | {key for _,key,_,_ in SITE_DELAYS}
SITE_GOODS = ('energy','minerals','food','alloys','consumer_goods')
SITE_WRITES = {
    ('carrier','sh_cap28_site@root'), ('carrier','sh_ore28_built@owner'),
    ('carrier','sh_ore28_queued@owner'), ('carrier','sh_site_busy'),
    ('planet','sh_j31_final'), ('planet','sh_jobs60_due@from'),
    ('planet','sh_meter58_observe'), ('planet','sh_staff28_late@from')
} | {('country','sh_'+flag) for flag in (
    'cap28_factory_window','cap28_foundry_window','cap28_lab_window','green','red',
    'lab46_staff_loss','process_strain','product78_cost','review_earned')
} | {('country','sh_yield60_'+good) for good in SITE_GOODS}
SITE_BINDINGS = {('sh_'+step+'_step',key,'sh_'+where+'_'+key.lower())
    for step in ('cost','fit') for where in ('home','frontier') for key in ('FIT','POOR','AGAIN')
} | {('sh_order_close','CHECK','sh_kind_'+kind) for kind in ('building','district')}


def check_site_cleanup(bodies, text, local):
    allowed = set(('id hide_window is_triggered_only trigger immediate always is_multiplayer is_ai '
                   'exists from is_owned_by has_carrier_flag has_planet_flag remove_country_flag '
                   'remove_carrier_flag remove_planet_flag clear_variable if limit is_variable_set WHO '
                   'sh_dev_clear_site sh_dev_stop sh_cap28_close sh_drop_project').split())
    for key in SITE_IDS:
        body = ' '.join(bodies[key].split())
        require(len(re.findall(r'\b'+re.escape(key)+r'\b', text)) == 1
                and body.startswith('id = '+key+' hide_window = yes is_triggered_only = yes ')
                and not set(re.findall(r'\b(\w+)\s*=', body))-allowed, 'Review retired site '+key)
        if key in SITE_UNUSED:
            require(body.endswith('trigger = { always = no } immediate = { }'), 'Review legacy listener '+key)
        else:
            require('remove_' in body or 'sh_dev_clear_site = { WHO = from }' in body
                    or 'sh_cap28_close = yes' in body, 'Missing site cleanup '+key)
    for key in ('sh_dev_clear_site','sh_dev_stop','sh_cap28_close','sh_drop_project'):
        require(not set(re.findall(r'\b(\w+)\s*=',local[key]))-{
            'remove_country_flag','remove_planet_flag','remove_carrier_flag','if','limit',
            'is_variable_set','clear_variable'}, 'Review cleanup helper '+key)


MINE_RULES = {'sh_mine134_'+key for key in ('clear','read','begin','review','recheck','site','same')} | {
    'sh_inquiry28_local','sh_inquiry28_compare'}
MINE_DELAYS = {('country_event','sihaiwater.330',64,'implicit'),
               ('country_event','sihaiwater.331',96,'implicit')}
MINE_TIMERS = {
    ('country','sh_ore28_watch'):170, ('country','sh_ore55_now'):1, ('country','sh_ore55_deferred'):100,
    ('country','sh_mine134_due'):75, ('country','sh_mine134_rest'):110, ('country','sh_mine134_recovering'):35,
    ('planet','sh_mine134_home@root'):105, ('planet','sh_mine134_other@root'):105,
}
MINE_READS = {('has',scope,key) for scope,key in MINE_TIMERS if key!='sh_ore28_watch'} | {
    (op,'planet','sh_mine134_'+site+'@$WHO$') for op in ('has','remove') for site in ('home','other')}
MINE_VALUES = {('export_trigger_value_to_variable','variable','sh_mine134_'+name)
               for name in ('flow','balance','employed','after')} | {
    ('check_variable','which','sh_mine134_'+name) for name in ('balance','after','workers','local')} | {
    ('set_variable','which','sh_mine134_'+name) for name in ('workers','local')} | {
    ('set_variable','value','prev.sh_mine134_'+name) for name in ('balance','employed')}

CREW_RULES = {'sh_chart28_'+key for key in (
    'queue','choose','assign','boat','staff','explorer','window','can_fund','pair')}
CREW_FLAGS = {('country','sh_chart28_'+key) for key in (
    'pending','check','observe','staff_budget','rest','completed','idle')} | {
    ('fleet','sh_chart28_boat@root'), ('fleet','sh_chart39_idle@root'),
    ('leader','sh_chart28_team@root'), ('leader','sh_chart28_nominee@root'),
    ('leader','sh_chart39_idle@root'), ('leader','sh_chart39_success@root')}
CREW_DELAYS = {('country_event','sihaiwater.383',42,'implicit'),
               ('country_event','sihaiwater.386',360,'from = prev')}


def check_retired_callbacks(bodies, text, pending, defs, flags):
    """Keep old request cleanup and already-issued verification without new recalls."""
    prior = event_bodies(baseline('7c6bed5', '0.80.14'))
    require(not (defs & MINE_RULES or flags & MINE_TIMERS.keys()
                 or re.search(r'\b(?:set_colony_type|check_planet_employment)\s*=', text)),
            'Review retired local industry controls')
    for _,key,_,_ in MINE_DELAYS:
        require(key not in pending and ' '.join(bodies[key].split()) ==
                'id = '+key+' hide_window = yes is_triggered_only = yes '
                'trigger = { is_multiplayer = no is_ai = yes has_country_flag = sh_ore28_watch } '
                'immediate = { sh_mine134_close = yes remove_country_flag = sh_ore55_now '
                'remove_country_flag = sh_ore55_deferred remove_country_flag = sh_ore28_watch }',
                'Review old mineral cleanup '+key)
    require(not (defs & CREW_RULES or flags & CREW_FLAGS or re.search(r'\bassign_leader\s*=', text)),
            'Review retired science vessel staffing')
    for n in (380,381,382,383,385,386):
        key = 'sihaiwater.'+str(n)
        cleanup = {383:'pending',386:'observe'}.get(n)
        tail = ('trigger = { is_multiplayer = no is_ai = yes is_country_type = default } '
                'immediate = { remove_country_flag = sh_chart28_'+cleanup+' }'
                if cleanup else 'trigger = { always = no } immediate = { }')
        require(len(re.findall(r'\b'+re.escape(key)+r'\b', text))==1
                and ' '.join(bodies[key].split()) ==
                'id = '+key+' hide_window = yes is_triggered_only = yes '+tail,
                'Review retired survey callback '+key)
    require(not (defs & (RETIRED_RULES | RETIRED_BIDS)) and not (flags & RETIRED_WRITES)
            and not re.search(r'\bunassign_leader\s*=', text), 'Review revived economy or recall controls')
    for n, group in [('396','sh_envoy28'), ('484','sh_flank40')]:
        key = 'sihaiwater.' + n
        verify = 'sihaiwater.' + str(int(n)+1)
        before = ' '.join(prior[key].split()).split(' immediate = ',1)[0]
        cleanup = ' immediate = { remove_country_flag = sh_envoy28_open remove_country_flag = '+group+'_case@from }'
        require(key not in pending and verify not in pending
                and ' '.join(bodies[key].split()) == before + cleanup
                and ' '.join(bodies[verify].split()) == ' '.join(prior[verify].split()),
                'Review old envoy callbacks '+key+' and '+verify)


def check(require_upgrade=False, candidate=None, baseline_version=None):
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
    local = {k:' '.join(b.split()) for k,b,d in blocks(text)
             if not d and (k.startswith('sh_') or k=='sh264_shortage')}
    check_reload_cleanup(local)
    # A permanent single-player flag replaces even a pending old timed flag.
    require(not RETIRED_TRANSPORT & defs
            and local['sh_runtime71_begin'] ==
            'remove_global_flag = sh_status721_adopted remove_global_flag = sh_runtime40_ready remove_global_flag = sh_runtime45_session '
            'set_global_flag = sh_runtime40_ready'
            and len(re.findall(r'\bsh_runtime71_begin\s*=\s*yes\b', text)) == 2
            and re.findall(r'\b((?:set|remove)_(?:timed_)?global_flag)\s*=\s*(?:\{\s*flag\s*=\s*)?sh_runtime40_ready\b',
                           text) == ['remove_global_flag', 'set_global_flag'],
            'Review native session authority')
    require('on_game_start_country = { events = { sihaiwater.1 sihaiwater.221 } }' in ' '.join(actions.split())
            and ' '.join(bodies['sihaiwater.221'].split()) ==
            'id = sihaiwater.221 hide_window = yes is_triggered_only = yes '
            'trigger = { is_multiplayer = no is_ai = no is_country_type = default } '
            'immediate = { sh_runtime71_begin = yes sh_runtime40_reset = yes '
            'set_timed_country_flag = { flag = sh_runtime40_first days = 3 } '
            'set_timed_country_flag = { flag = sh260_offer days = 30 } log = log = log = '
            'country_event = { id = sihaiwater.222 days = 1 } }'
            and 'sh_runtime40_ready' not in bodies['sihaiwater.1'] + local['sh_machine']
            and 'set_country_flag = sh_campaign_028 sh_d35_init = yes' in ' '.join(bodies['sihaiwater.1'].split()),
            'Registration and AI difficulty setup must not depend on human enumeration order')
    check_load_activation(bodies, events, actions, text)
    require(local['sh_active'].startswith('has_global_flag = sh_runtime40_ready has_country_flag = sh_start '
            'is_multiplayer = no is_ai = yes is_country_type = default ') and
            'has_country_flag = sh_retired' in local['sh_active'] and
            local['sh_player28'] == 'has_global_flag = sh_runtime40_ready is_multiplayer = no '
            'is_country_type = default is_ai = no', 'Review AI and player eligibility')
    require(events['sihaiwater.552'] == 'country_event' and len(re.findall(r'\bsihaiwater\.552\b', text)) == 1
            and ' '.join(bodies['sihaiwater.552'].split()) ==
            'id = sihaiwater.552 hide_window = yes is_triggered_only = yes '
            'trigger = { is_multiplayer = no is_ai = no is_country_type = default } '
            'immediate = { remove_country_flag = sh_runtime40_announced }',
            'Old expiry callback must remain a silent cleanup only')
    for key in OLD_HUMAN_FLAGS:
        require(('remove', 'country', key) in reads and ('has', 'country', key) not in reads
                and ('country', key) not in flags, 'Review retired session flag ' + key)
    for key in OLD_HUMAN_VARS:
        require('clear_variable = ' + key in local['sh_runtime40_clear'] and
                not any(v == key for _, _, v in variables), 'Review retired session variable ' + key)
    require(events.get('sihaiwater.553') == 'country_event'
            and len(re.findall(r'\bsihaiwater\.553\b', text)) == 2
            and ' '.join(bodies['sihaiwater.553'].split()) ==
            'id = sihaiwater.553 hide_window = yes is_triggered_only = yes trigger = { sh_028_active = yes } '
            'immediate = { sh_d35_init = yes if = { limit = { has_country_flag = sh_mode30_valid '
            'NOT = { is_variable_set = sh_mode30 } } remove_country_flag = sh_mode30_valid } }',
            'Only refresh enrolled AI profile and clear an invalid mode marker')
    require(len(re.findall(r'\bsh_mode30_tick\s*=\s*yes\b',text)) == 1 and
            'sh_mode30_tick = yes' in ' '.join(bodies['sihaiwater.6'].split()),
            'Only the real monthly pulse may advance strategic observations')
    profile, = [b for k,b,d in blocks(text) if not d and k == 'sh_d35_init']
    # The only new calls allowed during recalibration are numeric checks
    # and fixed logs. Validate their entire implementation before removing
    # exactly the seven calls from the existing state-mutation inventory.
    fields = ('trust_gain_mult','grudge_mult','memory_years','opportunism_prob','arbitrator_cd')
    labels = ('TRUST','GRUDGE','MEMORY','CHANCE','MONTHS')
    comparisons = ' '.join('check_variable = { which = sihai_'+k+' value = $'+a+'$ }'
                           for k,a in zip(fields,labels))
    require(local['sh_d77_profile'] == 'if = { limit = { is_difficulty = $LEVEL$ '
            'is_variable_set = sihai_opportunism_prob '+comparisons+' } log = } else = { log = }',
            'Tier observation must only compare the five current values and log')
    for tier in range(7):
        pattern = r'\bsh_d77_profile = \{ LEVEL = '+str(tier)+' '
        pattern += ' '.join(name+r' = \d+(?:\.\d+)?' for name in labels)+r' \}'
        profile, found = re.subn(pattern,'',profile)
        require(found == 1, 'Expected one numeric tier readback for '+str(tier))
    wipe='if = { limit = { is_variable_set = sh_d77_ideology } clear_variable = sh_d77_ideology }'
    require(' '.join(bodies['sihaiwater.222'].split()) ==
            'id = sihaiwater.222 hide_window = yes is_triggered_only = yes trigger = { sh_player28 = yes NOT = { has_modifier = sihai45_online } } '
            'immediate = { sh_status45_online = yes if = { limit = { is_difficulty < 2 } '+wipe+
            ' set_variable = { which = sh_d77_ideology value = value:ideological_strength_difficulty_bonus } '
            'if = { limit = { NOT = { is_variable_set = sh_d77_ideology } } log = } '
            'else_if = { limit = { check_variable = { which = sh_d77_ideology value = 0 } } log = } '
            'else = { log = } '+wipe+' } if = { limit = { has_country_flag = sh_runtime40_first } '
            'remove_country_flag = sh_runtime40_first country_event = { id = sihaiwater.551 } } }',
            'Player readback must clear its own temporary and preserve existing status behavior')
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
                    'id = sihaiwater.483 days = 14' in bodies[key] and
                    'flag = sh_entry65_pending days = 15' in bodies[key], 'Unexpected entry hook '+key)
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
                len(re.findall(r'\bsihaiwater\.307\b', text)) == 3 and
                any(re.search(r'\bevents\s*=\s*\{[^{}]*\bsihaiwater\.307\b', b) for b in monthly),
                'Upgrade must only be wired to monthly pulse and single-player load')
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
    bound_flag_uses(current,flags,reads)
    bind_outpost_owner(events,bodies,actions,text,flags,reads)
    # In 0.80 one inline read moved to a country trigger with a bound PEER.
    # Resolve that call only if both pieces exist in the candidate itself.
    evidence = {key: body for key,body,depth in blocks(code(current.get('common/scripted_triggers/sihai_ratify79.txt', ''))) if not depth}
    if (re.search(r'\bsh_ratify80_evidence\s*=\s*\{\s*PEER\s*=\s*prev\s*\}',
                  code(current.get('common/scripted_effects/sihai_anchor79.txt', '')))
            and re.search(r'\bhas_country_flag\s*=\s*sh_route39_kept@\$PEER\$',
                          evidence.get('sh_ratify80_evidence', ''))):
        reads.add(('has','country','sh_route39_kept@prev'))
    check_retired_callbacks(bodies, text, pending, defs, flags)
    check_site_cleanup(bodies,text,local)

    def compare(label, scripts):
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
        if missing & SITE_DELAYS:
            # Limit retired operations to the exact callbacks from this
            # archived release. Keep comparing all unrelated fields.
            prior_sites = {key: ('event = {'+body+'}').encode()
                           for key,body in event_bodies(scripts).items() if key in SITE_IDS}
            site_writes, site_reads, _, site_bindings, _ = surface(prior_sites)
            markers -= SITE_WRITES & site_writes
            legacy_reads -= site_reads
            legacy_reads -= {('has','country',key) for scope,key in site_writes & SITE_WRITES if scope=='country'}
            args -= SITE_BINDINGS & site_bindings
            old_sites = ' '.join(code(scripts.get('common/scripted_effects/sihai_'+part+'.txt',b''))
                                 for part in ('strategy','collective','market'))
            for kind in ('cost','gain'):
                for good in ('minerals','energy','food','consumer_goods'):
                    if kind=='cost' and good=='consumer_goods':
                        continue
                    key = 'sh_'+kind+'_'+good
                    if ('has','country',key) in legacy_reads-reads and 'has_country_flag = '+key in old_sites:
                        legacy_reads.discard(('has','country',key))
            if ('has','country','sh_cost_consumer_goods') in legacy_reads-reads:
                require('has_resource = { type = consumer_goods amount < 300 } '
                        'resource_income_compare = { resource = consumer_goods value < 0 }' in local['sh_cab39_objection'],
                        'Review national consumer goods threshold')
                legacy_reads.discard(('has','country','sh_cost_consumer_goods'))
            queued -= {key for _,key,_,_ in missing & SITE_DELAYS}
            missing -= SITE_DELAYS
            # Previously these five timers were created in named wrappers
            # outside the event bodies. Check both their writer and expiry.
            for wrapper,path,flag,days in (
                ('sh_start_project','projects','$CASE$',135),
                ('sh_start_project','projects','sh_match_plan',135),
                ('sh_start_project','projects','sh_project_lock',360),
                ('sh_reconsider_project','context','sh_carry_home',1),
                ('sh_reconsider_project','context','sh_carry_scout',1)):
                if ('country',flag) not in markers-flags:
                    continue
                old_file = code(scripts.get('common/scripted_effects/sihai_'+path+'.txt',b''))
                prior = [' '.join(b.split()) for k,b,d in blocks(old_file) if not d and k==wrapper]
                require(len(prior)==1 and 'set_timed_country_flag = { flag = '+flag+' days = '+str(days)+' }' in prior[0],
                        'Review project timer '+flag)
                markers.discard(('country',flag))
                legacy_reads.discard(('has','country',flag))
            # These scratch variables are set and cleared inside the old
            # national decision, independent of the site's event scope.
            old_plan = code(scripts.get('common/scripted_effects/sihai_civil71.txt',b''))
            if 'sh_c71_yield' in old_plan and not any(k=='sh_c71_yield' for _,_,k in variables):
                require('clear_variable = sh_c71_yield' in old_plan, 'Check old national scratch variable')
                values -= {(op,'which','sh_c71_yield') for op in ('set_variable','check_variable')}
                if 'check_variable = { which = sh_c71_yield value = $ID$ }' in old_plan:
                    values.discard(('check_variable','value','$ID$'))
            for good in SITE_GOODS:
                key = 'sh_c71_vacant_'+good
                if ('country',key) in markers and ('country',key) not in flags:
                    require('set_country_flag = '+key in old_plan and 'remove_country_flag = '+key in old_plan
                            and ('has','country',key) not in reads, 'Review retired local receipt '+key)
                    markers.discard(('country',key))
                    legacy_reads -= {(op,'country',key) for op in ('has','remove')}
        if markers & MINE_TIMERS.keys():
            old_mines = ' '.join(' '.join(code(scripts.get(path,b'')) for path in (
                'common/scripted_effects/sihai_strategy.txt', 'common/scripted_effects/sihai_mine134.txt',
                'events/sihai_extraction.txt')).split())
            for scope,name in markers & MINE_TIMERS.keys():
                days = MINE_TIMERS[scope,name]
                require('set_timed_'+scope+'_flag = { flag = '+name+' days = '+str(days)+' }' in old_mines
                        and 'set_'+scope+'_flag = '+name not in old_mines,
                        'Unexpected retired mine timer '+name)
            names -= MINE_RULES
            markers -= MINE_TIMERS.keys()
            legacy_reads -= MINE_READS
            values -= MINE_VALUES
            queued -= {key for _,key,_,_ in missing & MINE_DELAYS}
            missing -= MINE_DELAYS
        # Remove only the two historical schedules whose country callbacks
        # remain above. Do not excuse new timers or changes of event type.
        if markers & CREW_FLAGS:
            old = ' '.join(' '.join(map(code, scripts.values())).split())
            for kind,name in markers & CREW_FLAGS:
                require('set_timed_'+kind+'_flag = { flag = '+name+' days = ' in old
                        and 'set_'+kind+'_flag = '+name not in old, 'Review old crew marker '+name)
            names -= CREW_RULES
            markers -= CREW_FLAGS
            legacy_reads -= {(op,kind,name) for op in ('has','remove')
                             for kind,name in CREW_FLAGS | {('leader','sh_chart28_team@owner')}}
            queued -= {key for _,key,_,_ in missing & CREW_DELAYS}
            missing -= CREW_DELAYS
        print('  delayed forms',len(then),'including template destinations',len({x[1] for x in then}),
              'old forms not scheduled today',sorted(missing))
        merged = {('country_event','sihaiwater.312',62,'from = from'),
                  ('country_event','sihaiwater.313',65,'from = from')}
        old_route = ('country_event','sihaiwater.192',360,'from = from')
        if old_route in missing:
            require(('country_event','sihaiwater.192',260,'from = from') in forms and
                    'sh_late_return = yes' in bodies['sihaiwater.192'], 'Review old route receipt')
            missing.remove(old_route)
        release = tuple(map(int, version.split('.')))
        # A queued legacy review keeps its 389-day date and country. Only
        # a new .286 may arm the single follow-up. Both calls fit the
        # unchanged receipt and lock; cancellations leave no live ticket.
        old_refit = ('country_event', 'sihaiwater.282', 389, 'implicit')
        if old_refit in missing:
            review = ' '.join(bodies['sihaiwater.282'].split())
            handoff = ' '.join(bodies['sihaiwater.286'].split())
            require({('country_event','sihaiwater.282',day,'implicit') for day in (361,30)} <= forms
                    and 'flag = sh_refit28_due days = 405' in handoff
                    and 'flag = sh_refit139_first days = 380' in handoff
                    and 'id = sihaiwater.282 days = 361' in handoff
                    and len(re.findall(r'\bflag\s*=\s*sh_refit139_first\b', text)) == 1
                    and 'has_country_flag = sh_refit28_due sh_028_active = yes' in review
                    and 'limit = { has_country_flag = sh_refit139_first ' in review
                    and review.count('id = sihaiwater.282 days = 30') == 1
                    and review.index('has_country_flag = sh_refit139_first') <
                        review.index('id = sihaiwater.282 days = 30') <
                        review.index('remove_country_flag = sh_refit139_first')
                    and 'sh_refit139_interrupt = yes' in bodies['sihaiwater.285']
                    and 'sh_refit139_interrupt = yes' in code(current['common/scripted_effects/sihai_plan.txt']),
                    'Review legacy refit callback or repeated retry')
            missing.remove(old_refit)
        # A launch inside the 90-day budget window cannot identify who
        # placed the order. Only retire that exact timed country memory.
        # Require the old review handlers, legacy receipt path and verified
        # upgrade outcome in the replacement. No event/scope exceptions.
        receipt = ('country','sh_refit39_delivered')
        if receipt in markers and receipt not in flags:
            old_refit = code(scripts['events/sihai_refit.txt'])
            require(len(re.findall(r'\bset_timed_country_flag\s*=\s*\{\s*flag\s*=\s*sh_refit39_delivered\s+days\s*=\s*4320\s*\}',old_refit))==1
                    and not re.search(r'\bset_country_flag\s*=\s*sh_refit39_delivered\b',old_refit)
                    and 'sh_refit39_delivered' not in text
                    and ('country','sh_refit39_completed') in flags
                    and 'sh_refit137_serving = yes' in bodies['sihaiwater.282']
                    and 'sh_refit68_serving = no' in bodies['sihaiwater.282']
                    and 'sh_refit137_mark = yes' in bodies['sihaiwater.283'],
                    label+' unrecognized refit history migration')
            markers.remove(receipt)
            legacy_reads -= {('has',*receipt),('remove',*receipt)}
            print('  Retired timed launch memory only. Live upgrades and pre-existing reviews retained.')
        if release == (0, 80, 15):
            # No new delayed callback exceptions. Only the unused fallback
            # and receipts retired after 0.80.15 may disappear.
            names -= {'sh_local45_'+v for v in ('gate','short','buffer','danger','defend','alloys','food','customs')}
            markers -= {('country','sh_envoy28_idle'),('country','sh_civic73_done'),('global','sh_runtime45_session')}
            legacy_reads.discard(('has','global','sh_runtime45_session'))
        if release <= (0, 80, 14):
            # Discount only reviewed forms. Other timing or scope changes
            # remain in missing, even if they target the same handler.
            removed = missing & RETIRED_DELAYS
            missing -= removed
            queued -= {key for _,key,_,_ in removed}
            old_bids = {k for path,raw in scripts.items() if path.startswith('common/ai_budget/')
                        for k in DEFINITION.findall(code(raw))}
            names -= (old_bids & RETIRED_BIDS) | RETIRED_RULES
            args -= RETIRED_BINDINGS
            legacy_reads -= RETIRED_USES
            markers -= RETIRED_WRITES
        if 'sihaiwater.552' in queued:
            require((0, 43, 0) <= release <= (0, 70, 0), 'Unexpected legacy expiry source')
            expiry = ('country_event', 'sihaiwater.552', 41 if release < (0, 45, 0) else 76, 'implicit')
            require(expiry in missing and 'sihaiwater.552' not in pending, 'Review old expiry notice')
            missing.remove(expiry)
            queued -= {'sihaiwater.552'}
        # Previously scheduled .497 keeps its already-resolved country.
        # The new synchronous relay only shortens the path to that same peer.
        for old_peer,peer in [('fromfrom','root'),('fromfromfrom','from')]:
            old=('country_event','sihaiwater.497',2880,'from = '+old_peer)
            if old in missing:
                require((*old[:3],'from = '+peer) in forms and
                        'PEER = '+peer+' RESULT = settled ATTACKER = root DEFENDER = from' in
                        ' '.join(bodies['sihaiwater.236'].split()),'Review settlement handoff')
                missing.remove(old)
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
        reviewed, ignored = reviewed_retirements(version, scripts, markers, local, bodies, actions, text)
        if release <= (0, 70, 0):
            names -= RETIRED_TRANSPORT
            retired.update(('country', key) for key in OLD_HUMAN_FLAGS)
            legacy_reads -= {('has', 'country', key) for key in OLD_HUMAN_FLAGS}
            values -= {('check_variable', 'which', key) for key in OLD_HUMAN_VARS}
            values -= {(op, 'which', 'sh_return68_rows') for op in ('change_variable', 'set_variable')}
            values -= {('check_variable', 'value', '$' + letter + '$') for letter in ('A','B','C','D','ROWS')}
            # Previous explicit export checks became parameterized local planner reads.
            # Require the exact four argument bindings before mapping historical reads.
            axes = {'home', 'lab', 'edge', 'exchange'}
            require(set(re.findall(r'\bsh_c71_identity\s*=\s*\{\s*AXIS\s*=\s*(\w+)', local['sh_c71_regular']))
                    == axes, 'Review native planner memory inputs')
            for prefix in ('sh_miss41_', 'sh_path34_'):
                require('has_country_flag = ' + prefix + '$AXIS$' in local['sh_c71_identity'],
                        'Missing legacy plan evidence ' + prefix)
                legacy_reads -= {('has', 'country', prefix + axis) for axis in axes}
        retired.update(reviewed)
        legacy_reads -= ignored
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
            retired.add(('country', 'sh_hurt28_humiliated@$PEER$'))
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
        # Core no longer cancels the add-on's retired, timed shortlist.
        # No core writer ever issued it. Pending add-on event .95 cleans it.
        for key in ('shv91_window', 'shv100_review'):
            if ('country',key) not in markers | flags and ('has','country',key) not in reads:
                legacy_reads = legacy_reads - {(action,'country',key) for action in ('has','remove')}
        if version not in ('0.25.0', '0.26.0', '0.27.2'):
            require(queued <= pending and args <= bindings, label + ' lost delay or argument')
            if version != '0.28.0':
                require(legacy_reads <= reads, label + ' lost flag use '+str(sorted(legacy_reads-reads)))
        require(names <= defs and markers-flags <= retired and values <= variables,
                label + ' unexpected symbol loss '+str((sorted(names-defs),sorted(markers-flags-retired),sorted(values-variables))))
        if label.startswith('0.26'):
            require(legacy_reads <= reads and args <= bindings, label + ' lost flag use or argument')
            print('  sh_local_rest retained as a read lock')
            require(re.search(r'has_planet_flag\s*=\s*sh_local_rest\s', text),
                    'Legacy planet lock no longer honored')
        if version != '0.25.0':
            keys = ('common/static_modifiers/sihai_difficulty.txt', 'common/script_values/sihai_difficulty.txt')
            for key in keys:
                require(key in current and current[key] == scripts[key], label + ' difficulty content changed: ' + key)
                print('  byte-identical', key, len(current[key]), 'bytes')

    # Stream the historical packages. Keep each distinct script revision, even
    # when two commits have the same descriptor version. A broken historical
    # source must not hide later results or turn the complete check green.
    sources = [
        ('0.25.0 content', ('SihaiAI-0.25.0-content.zip', '')),
        ('0.26.0 friends', ('SihaiAI-0.26.0-legacy.zip', PREFIX)),
        ('0.27.2 main', BASELINE),
        ('0.28.0 preview', ('SihaiAI-0.28.0-preview.zip', None)),
        ('0.28.1 candidate', '7888e96'),
        ('0.28.2 candidate', '781cb28'),
        ('0.28.3 candidate', '4aab121'),
        ('0.28.4 candidate', '6d22b00'),
        ('0.28.5 candidate', '02fcc4d'),
        ('0.28.6 candidate', 'c79b349'),
        ('0.28.7 candidate', 'ac153de'),
        ('0.28.8 candidate', '08ba999'),
        ('0.28.9 candidate', '9623239'),
        ('0.28.10 candidate', '53ee6f7'),
        ('0.28.11 candidate', '24ffadc'),
        ('0.28.12 candidate', '4c46aa3'),
        ('0.28.13 candidate', '7591928'),
        ('0.28.14 candidate', '46a86ed'),
        ('0.28.15 candidate', '61a8071'),
        ('0.28.16 candidate', 'de352a1'),
        ('0.28.17 candidate', '8874a09'),
        ('0.28.18 candidate', '06e910d'),
        ('0.28.19 candidate', '6e4cf34'),
        ('0.28.20 candidate', 'e088296'),
        ('0.28.21 candidate', '9ca81ea'),
        ('0.28.22 candidate', '5dd1331'),
        ('0.28.23 candidate', '35023bb'),
        ('0.28.24 candidate', '4b6e4f0'),
        ('0.28.25 candidate', '44fd5c3'),
        ('0.28.26 candidate', 'eec1838'),
        ('0.28.27 candidate', '44ce083'),
        ('0.28.28 candidate', 'fbc7089'),
        ('0.28.29 candidate', '235c07d'),
        ('0.28.30 candidate', '92f3031'),
        ('0.28.31 candidate', '6ce2d4b'),
        ('0.28.32 candidate', '85d4f4e'),
        ('0.28.33 candidate', '1be39f8'),
        ('0.28.34 candidate', '65c9893'),
        ('0.28.35 candidate', 'e167eaa'),
        ('0.28.36 candidate', '2327b13'),
        ('0.28.37 candidate', 'd92c3ff'),
        ('0.28.38 candidate', '2b4afe0'),
        ('0.28.39 candidate', '9b5396b'),
        ('0.28.40 candidate', '88ba851'),
        ('0.28.41 candidate', '6574694'),
        ('0.28.42 candidate', '662b8fc'),
        ('0.28.43 candidate', '8568f7e'),
        ('0.28.44 candidate', '01854db'),
        ('0.28.45 candidate', '5ddacc3'),
        ('0.28.46 candidate', '91543db'),
        ('0.28.47 candidate', '5864056'),
        ('0.28.48 candidate', 'ff4ba18'),
        ('0.28.49 candidate', '3dcfbe1'),
        ('0.28.50 candidate', '01e4c45'),
        ('0.29.0 candidate', 'd7add71'),
        ('0.30.0 candidate', '7f0749c'),
        ('0.31.0 candidate', 'ce4da53'),
        ('0.32.0 candidate', '9558f5c'),
        ('0.33.0 candidate', '404d17c'),
        ('0.34.0 candidate', '70124b4'),
        ('0.35.0 candidate', '0706b87'),
        ('0.36.0 candidate', '5062bc9'),
        ('0.37.0 candidate', '184a300'),
        ('0.38.0 candidate', '4e87866'),
        ('0.39.0 candidate', '92dce06'),
        ('0.39.0 candidate', 'dc117c5'),
        ('0.40.0 candidate', '2e13b5d'),
        ('0.41.0 candidate', 'ce0ce7d'),
        ('0.42.0 candidate', '3121264'),
        ('0.43.0 candidate', '09c4b12'),
        ('0.44.0 candidate', 'f7f81ff'),
        ('0.45.0 candidate', 'e79d8a7'),
        ('0.45.0 candidate', '7019c75'),
        ('0.46.0 candidate', '01ffa23'),
        ('0.47.0 candidate', '15bc9a7'),
        ('0.48.0 candidate', 'ce61e12'),
        ('0.49.0 candidate', '89bf9cf'),
        ('0.49.1 candidate', '1bac897'),
        ('0.49.2 candidate', 'f9c9c7a'),
        ('0.50.0 candidate', '54c6d1c'),
        ('0.51.0 candidate', '9668e24'),
        ('0.52.0 candidate', '32cd187'),
        ('0.52.1 candidate', '497f73f'),
        ('0.53.0 candidate', 'ddf9b84'),
        ('0.54.0 candidate', '1671754'),
        ('0.55.0 candidate', 'eac55fa'),
        ('0.56.0 candidate', 'd6793b4'),
        ('0.57.0 candidate', '7879cbd'),
        ('0.58.0 candidate', '321576e'),
        ('0.59.0 candidate', 'b075e3e'),
        ('0.60.0 candidate', '0ceba39'),
        ('0.61.0 candidate', '81baec2'),
        ('0.61.1 candidate', '8a99a70'),
        ('0.62.0 candidate', '652f8d5'),
        ('0.63.0 candidate', 'd4494d1'),
        ('0.64.0 candidate', '5ba79db'),
        ('0.65.0 candidate', 'bd5bc41'),
        ('0.66.0 candidate', 'c9870d0'),
        ('0.67.0 candidate', 'ce34641'),
        ('0.68.0 candidate', '24ed827'),
        ('0.69.0 candidate', '179b6f2'),
        ('0.70.0 candidate', 'd4f6b8f'),
        ('0.71.0 candidate', '0512968'),
        ('0.72.0 candidate', '2c92a08'),
        ('0.72.1 candidate', '7377e6f'),
        ('0.73.0 candidate', '7241954'),
        ('0.74.0 candidate', '727ad0a'),
        ('0.75.0 candidate', '7a0e7ec'),
        ('0.76.0 candidate', '16e576c'),
        ('0.77.0 candidate', 'ffa01bb'),
        ('0.78.0 candidate', '1325a54'),
        ('0.79.0 candidate', 'cff67ab'),
        ('0.80.0 candidate', '03d04e6'),
        ('0.80.1 candidate', '4d4145c'),
        ('0.80.4 candidate', 'e115f12'),
        ('0.80.5 candidate', 'd4b7853'),
        ('0.80.6 candidate', '3b41c70'),
        ('0.80.7 candidate', 'f16cfea'),
        ('0.80.8 candidate', '7061ff9'),
        ('0.80.9 candidate', 'd586780'),
        ('0.80.10 candidate', '83f665e'),
        ('0.80.11 candidate', '9d74565'),
        ('0.80.12 candidate', '38fa156'),
        ('0.80.13 candidate', 'a7b1955'),
        ('0.80.14 candidate', '7c6bed5'),
        ('0.80.15 candidate', '3428908'),
        ('0.80.16 candidate', 'cbd113e'),
        ('0.80.17 candidate', '127af65'),
        ('1.0.0 published', 'b1209c9'),
        ('1.1.0 RC5', '8731078'),
        ('1.1.0 RC7', 'fec36b8'),
        ('1.1.0 RC8', '95b21bc'),
        ('1.1.0 RC9', 'c711884'),
        ('1.1.0 RC10', 'd06c097'),
        ('1.1.0 RC11', 'acc901e'),
        ('1.1.0 RC12', '773275b'),
        ('1.1.0 RC13', 'e715ea5'),
        ('1.1.0 RC14', '482760b'),
        ('1.1.0 RC15', 'adf8d55'),
        ('1.1.0 RC16', '791dca2'),
        ('1.1.0 RC17', '2d194d8'),
        ('1.1.0 RC18', '99c12ed'),
        ('1.1.0 RC19', 'f10bf32'),
        ('1.1.0 RC20', 'bb6527a'),
        ('1.1.0 RC21', '801c6a0'),
        ('1.1.0 RC22', '34d1f08'),
        ('1.1.0 RC23', '5c12fa3'),
        ('1.1.0 RC24', 'd8557df'),
        ('1.1.0 RC25', 'fae77a1'),
    ]
    failed = []
    checked = 0
    for label, source in sources:
        if baseline_version and label.split()[0] != baseline_version:
            continue
        checked += 1
        ref = source if isinstance(source, str) else source[0]
        print('Checking baseline', label, ref)
        try:
            if isinstance(source, str):
                version = label.split()[0]
                # Older preview snapshots predate consistent descriptors.
                expected = version if tuple(map(int, version.split('.'))) >= (0, 38, 0) else None
                scripts = baseline(source, expected)
            else:
                scripts = prior_package(*source)
            compare(label, scripts)
        except (ValueError, OSError, KeyError, subprocess.CalledProcessError, zipfile.BadZipFile) as error:
            failed.append((label, ref, str(error)))
            print('FAILED', label, ref, error)
    require(checked, 'Unknown baseline version ' + str(baseline_version))
    print('Historical snapshots checked', checked, 'passed', checked-len(failed), 'failed', len(failed))
    print('Static compatibility checks only. No deserialization, event execution or save guarantees.')
    require(not failed, 'Historical checks failed for ' + str(len(failed)) + ' snapshots, see FAILED above')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--require-upgrade', action='store_true', help='Require monthly upgrade .307')
    parser.add_argument('--candidate', type=Path, help='Check a full or content-only mod zip')
    parser.add_argument('--baseline-version', help='Limit the report to one historical version, e.g. 0.26.0')
    options = parser.parse_args()
    try:
        check(options.require_upgrade, options.candidate, options.baseline_version)
    except ValueError as error:
        parser.exit(1, str(error) + '\n')
