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
            for key, body, depth in blocks(code(raw)) if not depth and key.endswith('_event')}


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
    require(not re.search(r'\bon_\w*save_game_load\b', actions), 'Review any new load-time behavior')
    require(len(re.findall(r'\bsihaiwater\.1\b', text)) == 2 and
            re.search(r'on_game_start_country\s*=\s*\{\s*events\s*=\s*\{\s*sihaiwater\.1\b', actions),
            'Registration must only be wired to game start')
    bodies = event_bodies(current)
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
    print('Registration only at game start. Monthly upgrade present:', upgrade is not None)
    gate = code(current['common/scripted_triggers/sihai.txt'])
    require(re.search(r'sh_028_active\s*=\s*\{\s*has_country_flag\s*=\s*sh_campaign_028\s+sh_active\s*=\s*yes\s*\}',gate),
            'Missing active AI requirement')
    print('current', len(current), 'files,', len(events), 'event IDs,', len(defs), 'named definitions')
    old = baseline()
    for label, scripts in [('0.25.0 content', prior_package('SihaiAI-0.25.0-content.zip', '')),
                           ('0.26.0 friends', prior_package('SihaiAI-playtest.zip', PREFIX)),
                           ('0.27.2 main', old),
                           ('0.28.0 preview', prior_package('SihaiAI-0.28.0-preview.zip', None)),
                           ('0.28.1 candidate', baseline('7888e96')),
                           ('0.28.2 candidate', baseline('781cb28')),
                           ('0.28.3 candidate', baseline('4aab121'))]:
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
        if label.startswith('0.28'):
            require(queued <= pending and args <= bindings, label + ' lost delay or argument')
            if label.startswith(('0.28.1', '0.28.2', '0.28.3')):
                require(legacy_reads <= reads, label + ' lost flag use')
        require(names <= defs and markers-flags <= retired and values <= variables,
                label + ' unexpected symbol loss')
        if label.startswith('0.26'):
            require(legacy_reads <= reads and args <= bindings, label + ' lost flag use or argument')
            print('  sh_local_rest retained as a read lock')
            require(re.search(r'has_planet_flag\s*=\s*sh_local_rest\s', text),
                    'Legacy planet lock no longer honored')
        if scripts is old or label.startswith(('0.26', '0.28')):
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
