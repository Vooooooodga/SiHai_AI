"""Private 4.6.2 growth callback only. No edits to assembly or species rules."""
from textwrap import indent

from prepare_dpe46 import block, compact, masked, need, read
from prepare_eed80 import event_spans
from prepare_owners80 import PREFIX, spans

PATH = 'events/assimilation_events.txt'


def prepare(game, entries, order):
    need(len(order) == 15 and order[-1] == 'mod/sihai_local80.mod', 'Expected full private profile')
    need(not any(path.endswith('/'+PATH) for path in entries), 'Review assimilation event ownership')
    for path, data in entries.items():
        if '/events/' in path and path.endswith('.txt') and b'assimilation.40' in data:
            need(not any(k == 'assimilation.40' for k, _, _, _ in event_spans(data.decode('utf-8-sig'))),
                 'Conflicting assimilation.40 in '+path)
    src = read(game, PATH, 19077)
    events = list(event_spans(src))
    matches = [(i,j) for key, kind, i, j in events if key == 'assimilation.40' and kind == 'carrier_event']
    need(len(matches)==1, 'Review growth callback')
    i,j = matches[0]
    body = src[i:j]
    create = block(body, 'create_pop_group')
    transfer = block(create, 'transfer_pop_amount')
    need(len(body)==1472 and compact(body).count('check_variable={which=local_pop_amountvalue>0}')==2
         and compact(body).count('pop_group_size>0')==2
         and compact(create)==('create_pop_group={pop_group=event_target:old_pop_group'
                               'species=event_target:target_speciessize=0effect={transfer_pop_amount={'
                               'source=event_target:old_pop_grouptarget=thisamount=root.local_pop_amount'
                               'growth_category=}apply_post_assimilation_effects=yes}}')
         and 'growth_category = "GROWTH_CAT_GROWTH"' in transfer,
         'Review stock assimilation.40 amount, source, target or follow-up')

    # Capture the exact positive growth once before create_pop_group can
    # reclassify pops. Never infer a quantity from group size, round up,
    # or pay the post-assimilation effects if no valid source remains.
    action = transfer+'\n'+'\t'*5+'apply_post_assimilation_effects = yes'
    need(create.count(action)==1, 'Review post-assimilation placement')
    guarded = '''					if = {
						limit = {
							root = { check_variable = { which = local_sh86_growth value > 0 } }
							exists = event_target:old_pop_group
							event_target:old_pop_group = {
								pop_group_size > 0
								pop_group_size >= root.local_sh86_growth
							}
						}
ACTION
					}
					else = { log = "SIHAI86 ASSIMILATION insufficient after creation" }'''
    guarded = guarded.replace('ACTION', indent(action.replace(
        'amount = root.local_pop_amount','amount = root.local_sh86_growth'), '\t'))
    staged = create.replace(action, guarded)
    wrapper = '''			set_variable = { which = local_sh86_growth value = local_pop_amount }
			if = {
				limit = {
					check_variable = { which = local_sh86_growth value > 0 }
					event_target:old_pop_group = { pop_group_size >= root.local_sh86_growth }
				}
				if = {
					limit = { check_variable = { which = local_sh86_growth value < 1 } }
					log = "SIHAI86 ASSIMILATION positive growth below one"
				}
CREATE
			}
			else = { log = "SIHAI86 ASSIMILATION insufficient before creation" }
			clear_variable = local_sh86_growth'''
    wrapper = wrapper.replace('CREATE', indent(staged, '\t'))
    changed = src[:i]+body.replace(create,wrapper)+src[j:]
    need(changed.replace(wrapper,create,1)==src and
         [(k,t) for k,t,_,_ in event_spans(changed)]==[(k,t) for k,t,_,_ in events],
         'Unexpected assimilation callback changes')
    list(spans(masked(changed)))
    entries[PREFIX+PATH] = changed.encode('utf-8')
