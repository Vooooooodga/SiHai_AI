"""Private single-game observer preset. Change defaults, never a live galaxy.

Keep the original scenario keys: stock crisis, storm and initializer scripts
test galaxy_size = small. A new key would not exercise the same branches.
"""
from pathlib import Path
import re

from prepare_dpe46 import compact, masked, need, read
from prepare_owners80 import PREFIX, spans


def prepare(game, entries, order):
    need(len(order) == 15 and order[-1] == PREFIX.rstrip('/') + '.mod',
         'Observer preset requires the 15-entry profile with local overlay last')
    trace_indirect_fleets(entries)
    defaults(game, entries)


def defaults(game, entries, advanced=2):
    need(advanced in (0,2), 'Unexpected advanced empire count')
    root = 'map/setup_scenarios/'
    need(not any('/' + root in name for name in entries), 'Review existing map settings')
    scenarios = {}
    for path in sorted((Path(game) / root).glob('*.txt')):
        src = read(game, root + path.name)
        if re.search(r'(?m)^\s*default\s*=\s*yes\b', masked(src)):
            need(path.name == 'medium.txt', 'Review additional default galaxy')
        if path.name in ('small.txt', 'medium.txt'):
            need([key for key, _, _ in spans(src)] == ['setup_scenario'] and
                 src.count('name = "' + path.stem + '"') == 1, 'Review scenario ' + path.name)
            scenarios[path.stem] = src
    need(len(scenarios) == 2, 'Expected stock small and medium galaxy settings')
    small, medium = scenarios['small'], scenarios['medium']
    default = '\tdefault = yes\n'
    need(medium.count(default) == 1 and 'default=yes' not in compact(small),
         'Review default galaxy')
    need('num_empires={min=0max=12}' in compact(small), 'Review small galaxy AI limit')
    for key, old, new in (
        ('num_stars', '400', '400'),
        ('num_empire_default', '6', '12'),
        ('advanced_empire_default', '1', str(advanced)),
        ('fallen_empire_default', '1', '1'),
        ('marauder_empire_default', '1', '1'),
        ('primitive_odds', '1.0', '2.0'),
    ):
        line = '\t' + key + ' = ' + old + '\n'
        need(small.count(line) == 1, 'Review small galaxy field ' + key)
        small = small.replace(line, (default if key == 'num_stars' else '') +
                              '\t' + key + ' = ' + new + '\n')
    entries[PREFIX + root + 'small.txt'] = small.encode('utf-8')
    entries[PREFIX + root + 'medium.txt'] = medium.replace(default, '').encode('utf-8')
    print(f'Observer defaults: small, 400 stars, 12 AI incl. {advanced} advanced, '
          '1 fallen, 1 marauder, pre-FTL 2x. Check the final settings in game.')


def trace_indirect_fleets(entries):
    """Observer only. No extra saved targets, flags, orders or random rolls."""
    from prepare_dpe46 import block
    from prepare_eed80 import event_spans

    def event(name, ident, kind):
        path = PREFIX + 'events/' + name
        text = entries[path].decode()
        hits = [text[i:j] for key, typ, i, j in event_spans(text)
                if key == ident and typ == kind]
        need(len(hits) == 1, 'Review indirect observer event ' + ident)
        return path, hits[0]

    def insert(path, body, anchor, extra, count=1, before=False):
        raw = entries[path].decode()
        need(raw.count(body) == 1 and body.count(anchor) == count and extra not in raw,
             'Review indirect observer site ' + anchor)
        edited = raw.replace(body, body.replace(anchor, extra + anchor if before else anchor + extra))
        need(edited.replace(extra, '') == raw, 'Non-additive fleet trace')
        entries[path] = edited.encode()

    _, launch = event('nemesis_operations_events_2.txt', 'operation.6202', 'espionage_operation_event')
    need('owner={country_event={id=operation.6204}}' in compact(launch), 'Review raid caller')
    path, raid = event('!nemesis_operations_diplo_events.txt', 'operation.6204', 'country_event')
    need(raid.count('sh80_privateer =') == 12 and
         'from={espionage_operation_event={id=operation.6207}}' in compact(raid),
         'Review competing raid branch')
    # FROM is the initiating operation. The other branch dispatches three
    # fleets, so the count of ships/fleets must never count as operations.
    # 6207 can destroy the operation. Inspect its flag before dispatch.
    insert(path, raid, 'espionage_operation_event = { id = operation.6207 }',
                 '\n                if = { limit = { has_espionage_operation_flag = sh109_observed } log = "SIHAI111 RAID blocked" }\n                ', before=True)
    path = PREFIX + 'common/scripted_effects/zz_diplo_vanilla_scripted_effects.txt'
    fleet = block(entries[path].decode(), 'sh80_privateer')
    need(fleet.count('create_fleet =') == 1 and fleet.count('create_privateer_ships_') == 13,
         'Review privateer creation')
    for label, scope in [('RAID', 'from'), ('AID', 'root')]:
        note = '''
                if = {
                    limit = { SCOPE = { has_espionage_operation_flag = sh109_observed } }
                    if = { limit = { num_ships > 0 } log = "SIHAI111 LABEL populated" }
                    else = { log = "SIHAI111 LABEL empty_at_creation" }
                }
'''.replace('LABEL', label).replace('SCOPE', scope)
        if label == 'RAID':
            insert(path, fleet, 'set_location = event_target:privateer_home', note)
        else:
            aid_path, aid = event('covert_support_events.txt', 'cco_support.3', 'espionage_operation_event')
            insert(aid_path, aid, 'set_fleet_flag = cco_covert_support_spawned', note, 3)
