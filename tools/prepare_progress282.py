"""Bound three pre-FTL setbacks in the flattened player collection."""
from prepare_dpe46 import block, compact, masked, need, read
from prepare_eed80 import event_spans


FLIGHT = 'events/first_contact_dlc_events.txt'
COLLAPSE = 'events/diplo_primitive_events.txt'
TARGETS = {
    FLIGHT: {'fircon.2625': 960, 'fircon.2630': 384},
    COLLAPSE: {'primitivesexpanded.224': 480},
}


def guard(loss):
    # A fractional positive remainder is valid. Limit only a wipeout,
    # without crediting a situation which already has one point or less.
    return (f'if = {{ limit = {{ situation_progress > {loss} }} add_situation_progress = -{loss} }} '
            'else_if = { limit = { situation_progress > 1 } set_situation_progress = 1 }')


def event(text, key):
    found = [(kind, text[i:j]) for ident, kind, i, j in event_spans(text) if ident == key]
    need(len(found) == 1 and found[0][0] == 'country_event', 'Review pre-FTL event '+key)
    return found[0][1]


def updates(game, base):
    """Check both effective inputs before writing either. Keep line numbers and encoding."""
    stock = read(game, FLIGHT)
    changes = {}
    for rel, targets in TARGETS.items():
        source = read(base, rel)
        path = base/rel
        need(path.stat().st_nlink == 1, 'Linked pre-FTL file '+rel)
        raw = path.read_bytes()
        for key, loss in targets.items():
            body = event(source, key)
            if rel == FLIGHT:
                need(body == event(stock, key), 'Review changed interplanetary flight '+key)
            before = f'add_situation_progress = -{loss}'
            tail = 'remove_situation_flag=has_ongoing_observation_event_chain' if rel == COLLAPSE else ''
            scope = block(body, 'random_situation')
            need(compact(scope) == 'random_situation={limit={is_situation_type=pre_ftl_tech_progress_situation}'
                 + compact(before) + tail + '}' and masked(scope).count(before) == 1
                 and raw.count(before.encode()) == 1, 'Review pre-FTL setback '+key)
            raw = raw.replace(before.encode(), guard(loss).encode(), 1)
        changes[rel] = raw
    return changes


def prepare(game, base):
    """Apply only to the private, already merged player files."""
    need('SIHAI COLLECTION ' in read(base, 'events/sihai_start.txt'), 'Expected a staged collection')
    for rel, data in updates(game, base).items():
        path = base/rel
        path.write_bytes(data)
        need(path.read_bytes() == data, 'Unexpected pre-FTL output '+rel)
