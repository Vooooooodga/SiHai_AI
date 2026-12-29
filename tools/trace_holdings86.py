"""Private 4.6.2 collection diagnostics. No periodic sampling or game state writes."""
import re

from prepare_dpe46 import masked, need, read
from prepare_owners80 import PREFIX, spans
from prepare_holding_queue87 import KINDS, ELIGIBLE, peer_tests, queued


NS = 'shholdings86'
EVENTS = 'events/sihai_holdings86.txt'
HOOKS = 'common/on_actions/sihai_holdings86.txt'


def cases(items, fallback):
    parts = []
    for condition, label in items:
        branch = 'else_if' if parts else 'if'
        parts.append(f'{branch} = {{ limit = {{ {condition} }} log = "SIHAI86 HOLDING {label}" }}')
    parts.append(f'else = {{ log = "SIHAI86 HOLDING {fallback}" }}')
    return '\n        '.join(parts)


def term():
    return cases([(f'has_term_value = {{ term = subject_holdings_limit value = subject_holdings_limit_{n} }}',
                   f'term {n}') for n in range(5)], 'term unknown')


def counts(where="local"):
    # 4.6.2 rejects type=any together with in_construction=yes/any.
    # Count built sites only. Observe pending work through queue callbacks,
    # never infer a pending total or a global free slot from these records.
    return cases([(f'num_buildings = {{ type = any owner_type = subject_holding in_construction = no value {op} {n} }}',
                   f'{where} built {tag}')
                  for op, n, tag in [('=', i, i) for i in range(5)] + [('>', 4, 'over4')]],
                 f'{where} built unknown')


def occupied_sites():
    # A country-level num_buildings returned 0 even with two local holdings.
    # One walk, only for actual holding callbacks. Count one site row per
    # qualifying colony between begin/end, never unique names. Unlike a
    # count_owned_colony ladder this also captures co-location and quantity.
    # ROOT is still the original carrier; compare planets, not display names.
    return f'''log = "SIHAI86 HOLDING sites begin"
            every_owned_colony = {{
                limit = {{
                    num_buildings = {{ type = any owner_type = subject_holding in_construction = no value > 0 }}
                }}
                log = "SIHAI86 HOLDING occupied colony [This.GetName]"
                if = {{
                    limit = {{ exists = root.planet exists = planet }}
                    if = {{
                        limit = {{ planet = {{ is_same_value = root.planet }} }}
                        log = "SIHAI86 HOLDING site same planet"
                    }}
                    else = {{ log = "SIHAI86 HOLDING site other planet" }}
                }}
                else = {{ log = "SIHAI86 HOLDING site planet unknown" }}
                {counts('site')}
            }}
            log = "SIHAI86 HOLDING sites end"'''


def snapshot(phase):
    """One carrier callback. No timers, target names or pending-order flags."""
    if phase == 'unqueued':
        return ''
    tests = []
    for key in KINDS:
        if phase == 'queued':
            lines = cases([
                ('OR = { ' + peer_tests(key) + ' }', 'queue peer'),
                (queued(key), 'queue self'),
            ], 'queue neither')
        else:
            # Read only the completed type on this colony. A positive read
            # is not a guarantee that this order placed or retained it.
            lines = cases([('num_buildings = { type = ' + key +
                           ' owner_type = subject_holding in_construction = no value > 0 }',
                            'finish present')], 'finish not_seen')
        branch = 'else_if' if tests else 'if'
        tests.append(f'{branch} = {{ limit = {{ last_building_changed = {key} }} {lines} }}')
    return 'if = { limit = { ' + ELIGIBLE + ' }\n' + '\n'.join(tests) + '\n}'


def prepare(game, entries, order):
    need(len(order) == 15 and order[-1] == 'mod/sihai_local80.mod', 'Expected full holdings profile')
    need(not any(k.endswith(('/'+EVENTS, '/'+HOOKS)) or
                 (k.endswith('.txt') and NS.encode() in data) for k, data in entries.items()),
         'Review holdings trace collision')
    rel = 'common/buildings/15_overlord_holdings.txt'
    need(not any(k.endswith('/'+rel) for k in entries), 'Review holding definitions')
    terms = entries[PREFIX+'common/agreement_term_values/00_agreement_term_values.txt'].decode('utf-8-sig')
    for path, payload in sources(game, terms).items():
        entries[PREFIX+path] = payload


def instrument(game, mod):
    """Restore the same holding receipts for the single-mod observer profile."""
    terms = read(mod, 'common/agreement_term_values/00_agreement_term_values.txt')
    additions = sources(game, terms)
    need(not any((mod/path).exists() for path in additions) and
         not any(NS.encode() in p.read_bytes() for p in mod.rglob('*.txt')),
         'Holding trace already present')
    for path, payload in additions.items():
        with (mod/path).open('xb') as output:
            output.write(payload)


def sources(game, terms):
    text = masked(read(game, 'common/buildings/15_overlord_holdings.txt'))
    holdings = [k for k, i, j in spans(text) if k.startswith('holding_')
                and 'owner_type = subject_holding' in text[i:j]]
    need(len(set(holdings)) == len(holdings) == 30 and set(KINDS) <= set(holdings),
         'Review 4.6.2 holdings')
    need({f'subject_holdings_limit_{n}' for n in range(5)} <= {k for k, _, _ in spans(terms)},
         'Review holding term values')
    callbacks = ['on_building_queued', 'on_building_unqueued', 'on_building_complete',
                 'on_agreement_change_accepted']
    stock = masked(read(game, 'common/on_actions/00_on_actions.txt'))
    need(all(len(re.findall(r'(?m)^'+cb+r'\s*=\s*\{', stock)) == 1 for cb in callbacks),
         'Review stock holding callbacks')
    hooks = ''.join(f'{cb} = {{ events = {{ {NS}.{idx} }} }}\n' for idx, cb in enumerate(callbacks, 1))
    # Use independent callbacks. The normal Sihai project checks can skip
    # unbooked jobs, and .62 also runs for unrelated district cancellations.
    tests = '\n            '.join('last_building_changed = '+key for key in holdings)
    label = cases([('last_building_changed = '+key, key) for key in holdings], 'unknown')
    events = f'namespace = {NS}\n'
    for idx, phase in enumerate(('queued', 'unqueued', 'complete_callback'), 1):
        events += f"""
carrier_event = {{
    id = {NS}.{idx}
    hide_window = yes
    is_triggered_only = yes
    trigger = {{
        exists = owner
        owner = {{ is_subject = yes }}
        OR = {{
            {tests}
        }}
    }}
    immediate = {{
        log = "SIHAI86 HOLDING {phase} [Owner.GetName] / [This.GetName]"
        {label}
        {snapshot(phase)}
        if = {{ limit = {{ exists = planet planet = {{ is_capital = yes }} }} log = "SIHAI86 HOLDING capital" }}
        else = {{ log = "SIHAI86 HOLDING not capital or unknown" }}
        {counts()}
        owner = {{
            {occupied_sites()}
            every_agreement = {{
                limit = {{ exists = target target = {{ is_same_value = root.owner }} }}
                {term()}
            }}
        }}
        log = "SIHAI86 HOLDING end"
    }}
}}
"""
    # Only the term visible at acceptance is known. Do not label it a
    # change in limit. A renegotiation may concern unrelated clauses.
    events += f"""
agreement_event = {{
    id = {NS}.4
    hide_window = yes
    is_triggered_only = yes
    trigger = {{ exists = target target = {{ is_subject = yes }} }}
    immediate = {{
        log = "SIHAI86 HOLDING agreement accepted"
        target = {{ log = "SIHAI86 HOLDING subject [This.GetName]" }}
        {term()}
        log = "SIHAI86 HOLDING end"
    }}
}}
"""
    need([k for k, _, _ in spans(events)] == ['carrier_event']*3+['agreement_event']
         and [k for k, _, _ in spans(hooks)] == callbacks, 'Review holding trace balance')
    return {EVENTS: events.encode('utf-8'), HOOKS: hooks.encode('utf-8')}
