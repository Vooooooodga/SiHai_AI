"""Private 4.6.2 Imperial Fiefdom colony fix, after prepare_fiefdom86."""
import re

from prepare_dpe46 import block, compact, masked, need, read
from prepare_owners80 import PREFIX, spans


def prepare(game, entries, order):
    rel = 'common/solar_system_initializers/overlord_initializers.txt'
    key = PREFIX + rel
    name = 'overlord_system_8_init'
    need(len(order) == 15 and order[-1] == 'mod/sihai_local80.mod' and key in entries,
         'Prepare the full private fiefdom profile before the colony lab')
    for path, data in entries.items():
        if path != key and '/common/solar_system_initializers/' in path and path.endswith('.txt'):
            need(not path.endswith('/' + rel) and not re.search(
                r'\boverlord_system_8_init\s*=\s*\{', masked(data.decode('utf-8-sig'))),
                'Review competing initializer ' + path)

    source = entries[key].decode('utf-8')
    hits = [(i, j) for k, i, j in spans(source) if k == name]
    need(len(hits) == 1, 'Expected one Overlord Colonies initializer')
    i, j = hits[0]
    old = source[i:j]
    need(old == block(read(game, rel), name), 'Review changed Overlord Colonies initializer')
    lab = 'add_building = building_research_lab_1'
    validate = 'validate_planet_buildings_and_districts = yes'
    active = masked(old)
    need(active.count(lab) == active.count(validate) == 1
         and 'set_owner = event_target:origin_imperial_homeland_country' in active
         and compact('remove_all_buildings = yes add_building = building_capital '
                     'add_building = building_bureaucratic_1 ' + lab + ' ' + validate) in compact(old),
         'Review the imperial colony building sequence')
    # Match an active line, not the commented-out lab grants in other systems.
    at = active.index(lab)
    end = active.index(validate, at) + len(validate)
    # The stock colony has no research zone. Never remove or refresh a
    # caller's exception. Our own loan lasts for the single grant, with a
    # one-day upper bound in case initialization is interrupted.
    before = """if = {
                    limit = { has_carrier_flag = sh_lab86_loan }
                    remove_carrier_flag = sh_lab86_loan
                }
                if = {
                    limit = {
                        exists = owner
                        owner = { is_ai = yes is_nomadic = no }
                        NOT = { has_carrier_flag = ignore_ai_building_limitations }
                        has_any_research_zone = no
                    }
                    set_timed_carrier_flag = { flag = sh_lab86_loan days = 1 }
                    set_timed_carrier_flag = { flag = ignore_ai_building_limitations days = 1 }
                }
                """
    after = """
                if = {
                    limit = { has_carrier_flag = sh_lab86_loan }
                    remove_carrier_flag = ignore_ai_building_limitations
                    remove_carrier_flag = sh_lab86_loan
                }"""
    check = """
                if = {
                    limit = { has_building = building_research_lab_1 }
                    log = "SIHAI86 IMPERIAL colony lab present after validation"
                }
                else = { log = "SIHAI86 IMPERIAL colony lab missing after validation" }"""
    new = old[:at] + before + lab + after + old[at+len(lab):end] + check + old[end:]
    need(masked(new).count(lab) == 1 and new.replace(before, '').replace(after, '').replace(check, '') == old,
         'Unexpected change to imperial colony setup')
    revised = source[:i] + new + source[j:]
    list(spans(revised))
    entries[key] = revised.encode('utf-8')
