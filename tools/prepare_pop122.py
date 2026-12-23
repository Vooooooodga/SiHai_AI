"""Guard the growth callback and the optional root of a resolution modifier."""
from textwrap import indent

from prepare_dpe46 import block, compact, masked, need, read
from prepare_eed80 import event_spans
from prepare_owners80 import PREFIX, spans

EVENTS = 'events/assimilation_events.txt'
VALUES = 'common/script_values/09_script_values_forceofwill.txt'
VALUE = 'harmonicism_resolutions_effect_mult_calc'


def growth(game, entries):
    key = PREFIX + EVENTS
    for path, data in entries.items():
        if path == key or '/events/' not in path or not path.endswith('.txt'):
            continue
        need(not path.endswith('/' + EVENTS), 'Review assimilation provider')
        if b'assimilation.40' in data:
            need(all(e[0] != 'assimilation.40' for e in event_spans(data.decode('utf-8-sig'))),
                 'Conflicting growth event in ' + path)
    stock = read(game, EVENTS, 19077)
    matches = [(a, b) for name, kind, a, b in event_spans(stock)
               if (name, kind) == ('assimilation.40', 'carrier_event')]
    need(len(matches) == 1, 'Review growth event')
    i, j = matches[0]
    body = stock[i:j]
    create = block(body, 'create_pop_group')
    transfer = block(create, 'transfer_pop_amount')
    action = transfer + '\n' + '\t' * 5 + 'apply_post_assimilation_effects = yes'
    need(len(body) == 1472 and create.count(action) == 1 and
         compact(transfer) == ('transfer_pop_amount={source=event_target:old_pop_group'
                               'target=thisamount=root.local_pop_amountgrowth_category=}') and
         'growth_category = "GROWTH_CAT_GROWTH"' in transfer, 'Review growth transfer')
    if key in entries:
        # The diagnostic profile already snapshots and rechecks the amount.
        trace = entries[key].decode('utf-8')
        need(trace.startswith(stock[:i]) and trace.endswith(stock[j:]) and
             'SIHAI86 ASSIMILATION insufficient after creation' in trace and
             'amount = root.local_sh86_growth' in trace, 'Review diagnostic growth guard')
        return trace

    # The two stock tests run before create_pop_group. Validate the exact
    # operands inside its effect, keeping the post-effect in the same branch.
    guard = """					if = {
						limit = {
							root = { check_variable = { which = local_pop_amount value > 0 } }
							exists = event_target:old_pop_group
							event_target:old_pop_group = {
								pop_group_size > 0
								pop_group_size >= root.local_pop_amount
							}
						}
ACTION
					}""".replace('ACTION', indent(action, '\t'))
    changed = stock[:i] + body.replace(action, guard, 1) + stock[j:]
    need(changed.replace(guard, action, 1) == stock and
         [e[:2] for e in event_spans(changed)] == [e[:2] for e in event_spans(stock)],
         'Unexpected event changes')
    return changed


def prepare(game, entries):
    keys = [k for k in entries if k.endswith('/' + VALUES)]
    need(len(keys) <= 1, 'Review resolution value provider')
    key = keys[0] if keys else PREFIX + VALUES
    stock = read(game, VALUES)
    text = entries[key].decode('utf-8') if keys else stock
    original = block(text, VALUE)
    addition = 'add = root.modifier:harmonicism_resolutions_effect_mult'
    need(original == block(stock, VALUE) and
         original == VALUE + ' = {\n\tbase = 1\n\t' + addition + '\n}',
         'Review harmonicism multiplier')
    revised = original.replace(addition, 'modifier = {\n\t\texists = root\n\t\t' + addition + '\n\t}')
    result = text.replace(original, revised, 1)
    list(spans(masked(result)))
    events = growth(game, entries)
    list(spans(masked(events)))
    entries[PREFIX + EVENTS] = events.encode('utf-8')
    entries[key] = result.encode('utf-8')
