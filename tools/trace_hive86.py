"""Instrument two already-staged 4.6.2 capital requests, diagnostic profiles only."""
from prepare_dpe46 import block, masked, need, read
from prepare_eed80 import event_spans
from prepare_owners80 import PREFIX, spans

COLONY = 'events/on_action_events_1.txt'
ANNEX = 'common/scripted_effects/first_contact_dlc_effects.txt'
ADD = '\t\t\t\tadd_building = building_hive_capital\n'
MARK = 'SIHAI86 HIVE '


def target(text, rel):
    if rel == COLONY:
        hits = [text[i:j] for k, t, i, j in event_spans(text)
                if k == 'action.361' and t == 'colony_event']
        need(len(hits) == 1, 'Review colony callback')
        return hits[0]
    return block(text, 'infiltrate_government_annexation_effect')


def observe(test, label):
    return (f'if = {{ limit = {{ {test} }} log = "{MARK}{label} yes" }}\n'
            f'else = {{ log = "{MARK}{label} no" }}')


def prepare(game, entries, order):
    need(len(order) == 15 and order[-1] == 'mod/sihai_local80.mod',
         'Expected full private hive trace profile')
    updates = {}
    for rel, name, length in [(COLONY, 'colony', 2117), (ANNEX, 'annex', 4038)]:
        key = PREFIX + rel
        need(key in entries, f'Missing existing private overlay: {rel}')
        original = entries[key].decode('utf-8')  # retain BOM, if present
        body = target(original, rel)
        need(len(body) == length and body == target(read(game, rel), rel)
             and original.count(body) == body.count(ADD) == 1 and MARK not in original,
             f'Review hive capital path: {rel}')
        if rel == ANNEX:
            need('set_owner = ROOT' in body.split('remove_all_buildings = yes')[0]
                 and 'remove_all_buildings = yes' in body.split(ADD)[0]
                 and 'district_type = district_hive' in body.split(ADD)[1],
                 'Review annexation sequence')
        # Both sites are already inside the branch performing this exact request.
        # Inspect the actual owner after the transfer, without printing identities.
        owner = [observe('is_country_type = swarm', 'swarm'),
                 observe('is_hive_empire = yes', 'hive authority')]
        if rel == ANNEX:
            owner.append(observe('is_same_value = root', 'owner matches acquirer'))
        before = [f'log = "{MARK}{name} before"', 'if = {', '\tlimit = { exists = owner }',
                  '\towner = {', *['\t\t'+s for item in owner for s in item.splitlines()],
                  '\t}', '}', f'else = {{ log = "{MARK}owner missing" }}',
                  observe('has_district = district_hive', 'hive district'),
                  observe('has_building = building_hive_capital', 'prior capital')]
        after = [observe('has_building = building_hive_capital', name+' immediate capital')]
        def indent(items):
            return ''.join('\t\t\t\t'+s+'\n' for item in items for s in item.splitlines())
        traced = indent(before) + ADD + indent(after)
        revised = original.replace(body, body.replace(ADD, traced))
        need(revised.count(traced) == 1 and revised.replace(traced, ADD) == original
             and [k for k, _, _ in spans(masked(original))] ==
                 [k for k, _, _ in spans(masked(revised))], 'Invalid hive trace')
        updates[key] = revised.encode('utf-8')
    entries.update(updates)


def trace_personality(entries):
    # Read only in the existing country-created and entry checks. Do not set
    # government or personality. The later check may never run if annexed.
    rel = 'events/sihai_plan.txt'
    need(PREFIX+rel not in entries, 'Review duplicate country registration provider')
    text = entries['mod/sihai/'+rel].decode('utf-8')
    checks = ('has_valid_ai_personality', 'is_gestalt', 'is_machine_empire', 'is_hive_empire')
    for anchor, stage in [('set_timed_country_flag = { flag = sh_entry65_pending days = 15 }', 'created'),
                          ('log = "SIHAI ENTRY separatist [Root.GetName]"', 'separatist')]:
        need(text.count(anchor)==(2 if stage=='created' else 1), 'Review creation trace anchor '+stage)
        mark = 'SIHAI86 PERSONALITY '+stage
        lines = [f'log = "{mark} [Root.GetName]"']
        for prop in checks:
            lines.append(f'if = {{ limit = {{ {prop} = yes }} log = "{mark} {prop} yes" }}')
            lines.append(f'else = {{ log = "{mark} {prop} no" }}')
        text = text.replace(anchor, anchor+'\n        '+'\n        '.join(lines),1)
    entries[PREFIX+rel] = text.encode()
