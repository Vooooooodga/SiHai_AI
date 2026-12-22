"""Guard two 4.6.2 Imperial Fiefdom grants in the private 15-entry profile.

Generate local variants of just the two tier effects. No changes to the
shared effects, their other callers, technology definitions or policies.
"""
import json
import re

from prepare_dpe46 import block, compact, masked, need, read
from prepare_owners80 import PREFIX, spans

INIT = 'common/solar_system_initializers/overlord_initializers.txt'
EFFECTS = 'common/scripted_effects/00_scripted_effects.txt'
PATCH = 'common/scripted_effects/sihai_fiefdom86.txt'
TECH = 'common/technology/00_soc_tech.txt'
RULES = 'common/scripted_triggers/00_scripted_triggers.txt'
TIERS = ('give_society_tech_tier_1_effect', 'give_society_tech_tier_2_effect')
LOCAL = ('sh_fiefdom86_society_1', 'sh_fiefdom86_society_2')
IMPLANTS, COLONIES = 'tech_neural_implants', 'tech_slave_colonies'


def check_providers(game, entries):
    keys = {
        INIT: ('overlord_system_init',),
        EFFECTS: TIERS + LOCAL,
        TECH: (IMPLANTS, COLONIES),
        RULES: ('allows_slavery', 'is_regular_empire', 'is_gestalt', 'is_nomadic'),
    }
    for name, data in entries.items():
        if not name.endswith('.txt'):
            continue
        need(not name.endswith(('/'+INIT, '/'+EFFECTS, '/'+PATCH)), 'Review Fiefdom provider '+name)
        for rel, protected in keys.items():
            if '/'+rel.rsplit('/',1)[0]+'/' not in name:
                continue
            text = data.decode('utf-8-sig')
            if not any(key in text for key in protected):
                continue
            for key, _, _ in spans(masked(text)):
                if key in protected:
                    need(name == PREFIX+rel and rel in (TECH, RULES)
                         and block(text, key) == block(read(game, rel), key),
                         'Review Fiefdom definition '+key+' in '+name)
    for rel in (TECH, RULES):
        text = entries[PREFIX+rel].decode('utf-8-sig')
        original = read(game, rel)
        for key in keys[rel]:
            if key != 'is_nomadic':  # native trigger
                need(block(text, key) == block(original, key), 'Changed Fiefdom input '+key)


def prepare(game, entries, order):
    need(len(order) == 15 and order[-1] == 'mod/sihai_local80.mod', 'Expected full private profile')
    info = json.loads(read(game, 'launcher-settings.json'))
    need(info.get('gameId') == 'stellaris' and info.get('rawVersion') == 'v4.6.2'
         and '(9281)' in info['version'], 'Review Fiefdom version')
    check_providers(game, entries)
    tech = read(game, TECH)
    first, second = (block(tech, key) for key in (IMPLANTS, COLONIES))
    need(compact(block(first, 'potential')) == 'potential={is_regular_empire=yesallows_slavery=yes}'
         and 'prerequisites' not in masked(first)
         and compact(block(second, 'potential')) == 'potential={is_gestalt=nois_nomadic=no}'
         and block(second, 'prerequisites').strip() == 'prerequisites = { "tech_neural_implants" }',
         'Review Fiefdom technology eligibility')
    source = read(game, INIT, 71394)
    capital = block(source, 'overlord_system_init')
    calls = '\n'.join('\t'*5+key+' = yes' for key in TIERS)
    need(len(capital) == 9733 and capital.count(calls) == 1
         and calls in block(capital, 'create_country')
         and 'origin = "origin_imperial_vassal_overlord"' in capital,
         'Review Imperial Fiefdom capital scope')
    effects = read(game, EFFECTS, 201126)
    variants = []
    for index, (target, old, extra, size, count) in enumerate((
        (IMPLANTS, 'is_regular_empire = yes', 'allows_slavery = yes', 1504, 18),
        (COLONIES, 'is_gestalt = no', 'is_nomadic = no\n\t\t\thas_technology = '+IMPLANTS, 3757, 36),
    )):
        effect = block(effects, TIERS[index])
        anchor = ('\tif = {\n\t\tlimit = {\n\t\t\t'+old+'\n\t\t}\n'
                  '\t\tgive_technology = { tech = '+target+' }\n\t}')
        need(len(effect) == size and effect.count('give_technology') == count
             and effect.count(anchor) == 1 and not re.search('[@$]', masked(effect)),
             'Review Fiefdom tier '+target)
        # Use potential + prerequisites, not random-research weights.
        limit = old+'\n\t\t\t'+extra+'\n\t\t\tNOT = { has_technology = '+target+' }'
        variant = effect.replace(anchor, anchor.replace(old, limit)).replace(TIERS[index], LOCAL[index], 1)
        need(variant.replace(LOCAL[index], TIERS[index], 1).replace(limit, old, 1) == effect,
             'Unrelated change to Fiefdom tech grants')
        variants.append(variant)
    replacement = '\n'.join('\t'*5+key+' = yes' for key in LOCAL)
    revised = source.replace(capital, capital.replace(calls, replacement), 1)
    private = '\n\n'.join(variants)+'\n'
    need(revised.replace(replacement, calls, 1) == source
         and [key for key, _, _ in spans(private)] == list(LOCAL),
         'Review generated Fiefdom effects')
    entries[PREFIX+INIT] = revised.encode('utf-8')
    entries[PREFIX+PATCH] = private.encode('utf-8')


def succession(game, entries):
    """Visit each eligible system once. Never use a previous system's recipient."""
    from prepare_eed80 import event_spans
    rel = 'events/origin_events_3.txt'
    need(not any(k.endswith('/'+rel) for k in entries), 'Review Fiefdom event provider')
    src = read(game, rel)
    index = list(event_spans(src))
    hits = [(i,j) for k,t,i,j in index if k == 'origin.5730' and t == 'country_event']
    need(len(hits) == 1, 'Review Fiefdom succession receiver')
    i,j = hits[0]
    event = src[i:j]
    loop = block(event, r'while(?=\s*=\s*\{\s*limit\s*=)')
    system = block(loop, 'random_system_within_border')
    planet = block(system, 'random_system_planet')
    creation = block(planet, 'create_country')
    transfer = block(system, 'every_system_planet')
    need(compact(loop.replace(system,'')) == 'while={limit={any_owned_planet={is_capital=no}}}'
         and compact(system.replace(planet,'').replace(transfer,'')) ==
             'random_system_within_border={limit={is_capital_system=no}starbase={set_owner=event_target:current_splinter}}'
         and compact(planet.replace(creation,'')) ==
             'random_system_planet={limit={is_colony=yes}set_owner=event_target:current_splinter}'
         and compact(transfer) == 'every_system_planet={limit={is_colony=yes}set_owner=event_target:current_splinter}'
         and creation.count('save_event_target_as = current_splinter') == 1,
         'Review Fiefdom splinter selection and transfer')
    # Reset the local recipient to ROOT for each iteration. If creation fails,
    # no planet or starbase may be handed to a different, earlier splinter.
    # Preserve the original nested scope of create_country, including its fleet
    # and war setup. Transfer the founding colony before its neighbours.
    replacement = """        every_system_within_border = {
            limit = {
                is_capital_system = no
                exists = starbase
                starbase = { is_owned_by = root }
                any_system_planet = { is_colony = yes is_owned_by = root }
            }
            root = { save_event_target_as = current_splinter }
            random_system_planet = {
                limit = { is_colony = yes is_owned_by = root }
                """ + creation.lstrip() + """
                if = {
                    limit = { exists = event_target:current_splinter event_target:current_splinter = { NOT = { is_same_value = root } } }
                    set_owner = event_target:current_splinter
                }
            }
            if = {
                limit = {
                    exists = event_target:current_splinter
                    event_target:current_splinter = { NOT = { is_same_value = root } }
                }
                every_system_planet = {
                    limit = { is_colony = yes is_owned_by = root }
                    set_owner = event_target:current_splinter
                }
                starbase = { set_owner = event_target:current_splinter }
            }
        }"""
    updated = src[:i] + event.replace(loop, replacement, 1) + src[j:]
    need(updated.replace(replacement, loop, 1) == src
         and [(k,t) for k,t,_,_ in index] == [(k,t) for k,t,_,_ in event_spans(updated)],
         'Fiefdom event boundaries changed')
    entries[PREFIX+rel] = updated.encode('utf-8')
