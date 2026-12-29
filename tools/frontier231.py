"""Optional RC37 field experiment. Use only in a fresh observer copy.

Recent activity is a local proxy, not measured traffic. Reuse the existing
1080-day ownership-bound receipts. No extra pulse or new persistent state.
"""
from prepare_dpe46 import need, read


NEARBY = """any_neighbor_system = {
    is_owned_by = root
    is_in_sensor_range_of_country = root
    exists = starbase
    starbase = {
        is_controlled_by = root
        exists = ship
        ship = { is_owned_by = root is_disabled = no is_in_combat = no }
    }
    OR = {
        any_system_planet = {
            has_planet_flag = sh_settle_established@root
            is_owned_by = root is_controlled_by = root
            is_colony = yes is_under_colonization = no
            is_occupied_flag = no has_orbital_bombardment = no
        }
        AND = {
            starbase = { ship = { has_ship_flag = sh_settle_post@root } }
            any_system_planet = {
                is_in_sensor_range_of_country = root
                has_mining_station = yes
                exists = orbital_station
                orbital_station = { is_owned_by = root is_controlled_by = root }
            }
        }
    }
}"""


def stage(mod):
    effect = 'common/scripted_effects/sihai_civil71.txt'
    survey = 'common/scripted_triggers/sihai_survey.txt'
    before = read(mod, effect)
    existing = read(mod, survey)
    receipts = read(mod, 'events/sihai_settlement.txt')
    anchor = 'set_variable = { which = sh229_view value = sh229_raw }'
    need('SIHAI COLLECTION 1.1.0 RC37"' in read(mod, 'events/sihai_start.txt')
         and 'SIHAI85 ROSTER ' in read(mod, 'events/sihai_cast80.txt')
         and all('flag = '+flag+'@owner days = 1080' in receipts
                 for flag in ('sh_settle_post','sh_settle_established'))
         and before.count(anchor) == 1 and 'sh231_' not in existing+before,
         'Local reinforcement requires an unmodified RC37 observer and active receipts')
    # ROOT is the evaluating country. PREV is the surveyed candidate.
    # Only a fresh use in an adjacent system can offset one quarter vote.
    # Apply the common evidence to both comparisons, leaving the personality
    # contrast unchanged. No extension of stale evidence through a new bid.
    note = r'''if = {
    limit = {
        prev = { sh231_used_$KIND$ = yes }
        check_variable = { which = sh229_cover value = 0 }
        check_variable = { which = sh229_doubt value = 0 }
        check_variable = { which = sh229_edges value <= 0 }
        check_variable = { which = sh229_posts value <= 0 }
        NOT = { has_country_flag = sh_recent_defeat }
        is_at_war = no
    }
    change_variable = { which = sh229_raw value = 1 }
    log = "SIHAI231 LOCAL \\[Root.GetName] / \\[Prev.GetName]"
}'''
    from textwrap import indent
    revised = before.replace(anchor, note.replace('\n','\n'+' '*20)+'\n'+' '*20+anchor)
    rules = existing + '\nsh231_used_claim = { always = no }\nsh231_used_post = {\n'
    rules += '    sh229_risk_post = no\n'+indent(NEARBY,'    ')+'\n}\n'
    for file, text in ((effect,revised), (survey,rules)):
        need(text.count('{') == text.count('}'), 'Unbalanced local frontier experiment')
        (mod/file).write_text(text, encoding='utf-8')
    print('Experimental local frontier reinforcement enabled in observer only.')
