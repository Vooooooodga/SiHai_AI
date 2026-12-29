"""Opt-in RC38 observer experiment. No new pulse, receipt, draw or order."""
from textwrap import dedent, indent

from prepare_dpe46 import block, need, read


def _rules(mod):
    # Lift the actual planet tests, including the pending-work veto. The
    # national summary flag could refer to an entirely different frontier.
    review = block(read(mod, 'common/scripted_effects/sihai_settlement.txt'),
                   'sh_settle_review_worlds')
    clauses = review.split('any_owned_colony = {')
    need(len(clauses) == 3 and 'sh_settle_consolidate' in clauses[1]
         and 'sh_settle_thriving' in clauses[2], 'Review settlement feedback sources')
    rules = """
sh231_control = {
    is_owned_by = root
    is_in_sensor_range_of_country = root
    exists = starbase
    starbase = {
        is_controlled_by = root
        exists = ship
        ship = { is_owned_by = root is_disabled = no is_in_combat = no }
    }
}
sh231_mine = {
    any_neighbor_system = {
        sh231_control = yes
        starbase = { ship = { has_ship_flag = sh_settle_post@root } }
        any_system_planet = {
            is_in_sensor_range_of_country = root
            has_mining_station = yes
            exists = orbital_station
            orbital_station = { is_owned_by = root is_controlled_by = root }
        }
    }
}
"""
    for name, section in zip(('strain', 'stable'), clauses[1:]):
        world = dedent(block(section, 'planet'))
        need('sh_settle_recent_world = yes' in world, 'Missing recent colony check')
        rules += ('sh231_'+name+' = {\n    any_neighbor_system = {\n'
                  '        sh231_control = yes\n'
                  + indent('any_system_'+world, ' '*8)+'\n    }\n}\n')
    return rules


# ROOT evaluates a surveyed, unowned mineral site in PREV. A troubled new
# colony takes precedence over further growth on the same local frontier.
# A mine alone supports the next mineral site if the country needs minerals
# or favours exploration. Even multiple matches supply just one step.
_LOCAL = r'''if = {
    limit = { prev = { has_owner = no } }
    if = {
        limit = { OR = { NOT = { is_variable_set = sh231_post } check_variable = { which = sh229_view value > sh231_post } } }
        set_variable = { which = sh231_post value = sh229_view }
        prev = { save_event_target_as = sh231_original }
    }
    if = {
        limit = {
            check_variable = { which = sh229_cover value = 0 }
            check_variable = { which = sh229_doubt value = 0 }
            prev = { sh229_risk_post = no }
            is_at_war = no
        }
        if = {
            limit = { prev = { sh231_strain = yes } }
            set_variable = { which = sh231_step value = -1 }
        }
        else_if = {
            limit = {
                check_variable = { which = sh229_edges value <= 0 }
                check_variable = { which = sh229_posts value <= 0 }
                NOT = { has_country_flag = sh_recent_defeat }
                OR = {
                    prev = { sh231_stable = yes }
                    AND = {
                        OR = {
                            resource_income_compare = { resource = minerals value < 15 }
                            sh229_tool_post = yes
                            has_country_flag = sh_temper31_enterprising
                        }
                        prev = { sh231_mine = yes }
                    }
                }
            }
            set_variable = { which = sh231_step value = 1 }
        }
        if = {
            limit = { is_variable_set = sh231_step }
            set_variable = { which = sh229_test value = sh229_view }
            change_variable = { which = sh229_view value = sh231_step }
            change_variable = { which = sh229_raw value = sh231_step }
            log = "SIHAI231 SITE @ticket \\[Root.sh229_test] \\[Root.sh229_view] / \\[Root.GetName] / \\[Prev.GetName]"
            clear_variable = sh229_test
            clear_variable = sh231_step
        }
    }
}'''


def _ballot(before):
    """Carry one no-feedback comparison through the original synchronous ballot."""
    ticket = ' '.join(r'\\[Root.sh_ticket39_'+c+']' for c in 'abcd')

    def insert(anchor, extra, after=False):
        nonlocal before
        need(before.count(anchor) == 1, 'Review frontier ballot at '+anchor[:80])
        pad = before.split(anchor)[0].rsplit('\n', 1)[-1]
        need(not pad.strip(), 'Expected a whole ballot line')
        body = extra.replace('@ticket', ticket).replace('\n', '\n'+pad)
        before = before.replace(anchor, (anchor+'\n'+pad+body if after else body+'\n'+pad+anchor))

    # Observe before the two maxima, after every existing personality term.
    insert('if = {\n                        limit = { OR = { NOT = { is_variable_set = sh229_plain }', _LOCAL)
    # Apply the same cap *after* selecting each maximum. The leading site
    # without feedback can be different from the actual winner.
    rank = block(before, '^sh229_rank')
    cap = [line.strip() for line in rank.splitlines()
           if 'which = sh229_self ' in line and ('limit = { check_variable' in line or 'multiply_variable' in line)]
    need(len(cap) == 3 and 'value = 250' in cap[-1], 'Review quarter-vote cap')
    insert(cap[-1], 'if = {\n    limit = { is_variable_set = sh231_post }\n    '+
           '\n    '.join(cap).replace('sh229_self', 'sh231_post')+
           r'''
    log = "SIHAI231 POST @ticket \\[Root.sh231_post] \\[Root.sh229_self] / \\[Root.GetName] / \\[event_target:sh231_original.GetName] / \\[event_target:sh230_post.GetName]"
}''', after=True)

    # Borrow the temporary neutral accumulator before its usual reset. All
    # non-post bids retain their actual score, including the claim adjustment.
    first = 'set_variable = { which = sh229_test value = sh_c71_cost }'
    insert(first, first+'''
if = {
    limit = { is_variable_set = sh231_post }
    change_variable = { which = sh229_test value = sh231_post }
    clear_variable = sh231_post
}
else_if = {
    limit = { is_variable_set = sh229_self }
    change_variable = { which = sh229_test value = sh229_self }
}
if = {
    limit = { check_variable = { which = sh229_test value > sh231_best } }
    set_variable = { which = sh231_best value = sh229_test }
    set_variable = { which = sh231_pick value = $ID$ }
}''')
    insert('set_variable = { which = sh229_best value = 0 }',
           'set_variable = { which = sh231_best value = 0 }\nset_variable = { which = sh231_pick value = 0 }')
    insert('clear_variable = sh229_best', r'''if = {
    limit = { is_variable_set = sh230_post_score }
    subtract_variable = { which = sh231_best value = sh229_best }
    log = "SIHAI231 PROJECT @ticket \\[Root.sh231_pick] \\[Root.sh_c71_pick] \\[Root.sh231_best] \\[Root.sh230_delta] / \\[Root.GetName]"
}
else = { clear_variable = sh231_best }
clear_variable = sh231_pick''')
    # Reuse the real comparison and hold the selected project's other
    # national bonuses fixed. No effect on the actual score or admission.
    insert('change_variable = { which = sh_c71_edge value = sh230_delta }', '''if = {
    limit = { is_variable_set = sh231_best }
    change_variable = { which = sh_c71_edge value = sh231_best }
    sh_c71_compare = yes
    set_variable = { which = sh231_pick value = sh_c71_pick }
    subtract_variable = { which = sh_c71_edge value = sh231_best }
}''')
    insert('clear_variable = sh230_post_score', 'clear_variable = sh231_best\nclear_variable = sh231_pick')
    insert('log = "SIHAI230 AXIS ', r'''if = {
    limit = { is_variable_set = sh231_pick }
    log = "SIHAI231 AXIS @ticket \\[Root.sh231_pick] \\[Root.sh_c71_choice] / \\[Root.GetName]"
}''')
    return before


def stage(mod):
    civil = 'common/scripted_effects/sihai_civil71.txt'
    survey = 'common/scripted_triggers/sihai_survey.txt'
    start = 'events/sihai_start.txt'
    sources = {p: read(mod, p) for p in (civil, survey, start)}
    receipts = read(mod, 'events/sihai_settlement.txt')
    ready = 'log = "SIHAI147 OBS ready"'
    need(mod.name == 'sihai_collection_462' and not mod.is_symlink()
         and sources[start].count('SIHAI COLLECTION 1.1.0 RC38"') == 2
         and sources[start].count(ready) == 2
         and 'SIHAI85 ROSTER ' in read(mod, 'events/sihai_cast80.txt')
         and all('flag = '+flag+'@owner days = 1080' in receipts
                 for flag in ('sh_settle_post', 'sh_settle_established'))
         and all((mod/p).stat().st_nlink == 1 and 'sh231_' not in s and 'SIHAI231 ' not in s
                 for p,s in sources.items()),
         'Local feedback requires a fresh RC38 observer and active receipts')
    sources[civil] = _ballot(sources[civil])
    sources[survey] += _rules(mod)
    sources[start] = sources[start].replace(ready, ready+'\n        log = "SIHAI231 OBS ready"')
    need(all(s.count('{') == s.count('}') for s in sources.values()), 'Unbalanced local feedback')
    for file, text in sources.items():
        (mod/file).write_text(text, encoding='utf-8')
    print('Experimental local frontier feedback enabled in observer only.')
