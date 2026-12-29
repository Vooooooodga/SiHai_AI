"""RC43 observer. Measure the player's existing feedback without applying it twice."""
from prepare_dpe46 import block, need, read


def _check_rules(mod, civil):
    # The live vote reuses the planet checks from settlement review. Refuse
    # a comparison if those checks drift apart after either one changes.
    review = block(read(mod, 'common/scripted_effects/sihai_settlement.txt'),
                   'sh_settle_review_worlds')
    clauses = review.split('any_owned_colony = {')
    need(len(clauses) == 3 and 'sh_settle_consolidate' in clauses[1]
         and 'sh_settle_thriving' in clauses[2], 'Review settlement feedback sources')
    rank = block(civil, '^sh229_rank')
    # Check the inline branch in the existing owned-neighbour loop. An
    # additional scripted effect here would exceed the engine depth limit.
    start = 'root = { subtract_variable = { which = sh229_edges value = 1 } }'
    end = 'limit = { count_neighbor_system = { count = 1'
    need(rank.count(start) == rank.count(end) == 1 and rank.index(start) < rank.index(end),
         'Review owned neighbour loop')
    neighbour = ' '.join(rank.split(start)[1].split(end)[0].split())
    for section in clauses[1:]:
        world = ' '.join(block(section, 'planet').split())
        need('sh_settle_recent_world = yes' in world and 'any_system_'+world in neighbour,
             'Review local colony feedback')
    need(all(term in neighbour for term in ('prev = { has_owner = no }',
             'is_in_sensor_range_of_country = root', 'has_ship_flag = sh_settle_post@root',
             'orbital_station = { is_owned_by = root is_controlled_by = root }',
             'prev = { sh_chart28_mine = yes }', 'which = sh231_step value = -1',
             'which = sh231_step value = 1')), 'Review frontier feedback scope')
    need(rank.count('set_variable = { which = sh231_step value = 0 }') == 1 and
         all(rank.count('change_variable = { which = sh229_'+key+' value = sh231_step }') == 1
             for key in ('view', 'raw')), 'Expected one local update per scale')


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

    # Preserve both pre-learning scores. The original feedback and its
    # eligibility checks stay in place, with no additional draw or order.
    insert('if = {\n                        limit = {\n                            NOT = { check_variable = { which = sh231_step value = 0 } }',
           '''if = {
    limit = { prev = { has_owner = no } }
    set_variable = { which = sh231_geo value = sh229_raw }
    set_variable = { which = sh229_test value = sh229_view }
    if = {
        limit = { NOT = { is_variable_set = sh231_post } }
        set_variable = { which = sh231_rows value = 0 }
    }
    change_variable = { which = sh231_rows value = 1 }
    if = {
        limit = { OR = { NOT = { is_variable_set = sh231_post } check_variable = { which = sh229_view value > sh231_post } } }
        set_variable = { which = sh231_post value = sh229_view }
        prev = { save_event_target_as = sh231_original }
    }
}''')
    insert('if = {\n                        limit = { OR = { NOT = { is_variable_set = sh229_plain }',
           r'''if = {
    limit = { is_variable_set = sh231_geo }
    log = "SIHAI231 SCORES @ticket \\[Root.sh231_geo] \\[Root.sh229_test] \\[Root.sh229_raw] \\[Root.sh229_view] / \\[Root.GetName] / \\[Prev.GetName]"
    clear_variable = sh231_geo
    clear_variable = sh229_test
}''')
    # Apply the same cap *after* selecting each maximum. The leading site
    # without feedback can be different from the actual winner.
    rank = block(before, '^sh229_rank')
    cap = [line.strip() for line in rank.splitlines()
           if 'which = sh229_self ' in line and ('limit = { check_variable' in line or 'multiply_variable' in line)]
    need(len(cap) == 3 and 'value = 250' in cap[-1], 'Review quarter-vote cap')
    insert(cap[-1], 'if = {\n    limit = { is_variable_set = sh231_post }\n    '+
           '\n    '.join(cap).replace('sh229_self', 'sh231_post')+
           r'''
    log = "SIHAI231 POST @ticket \\[Root.sh231_post] \\[Root.sh229_self] \\[Root.sh231_rows] / \\[Root.GetName] / \\[event_target:sh231_original.GetName] / \\[event_target:sh230_post.GetName]"
    clear_variable = sh231_rows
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
    start = 'events/sihai_start.txt'
    sources = {p: read(mod, p) for p in (civil, start)}
    receipts = read(mod, 'events/sihai_settlement.txt')
    ready = 'log = "SIHAI147 OBS ready"'
    need(mod.name == 'sihai_collection_462' and not mod.is_symlink()
         and sources[start].count('SIHAI COLLECTION 1.1.0 RC43"') == 2
         and sources[start].count(ready) == 2
         and 'SIHAI85 ROSTER ' in read(mod, 'events/sihai_cast80.txt')
         and all(receipts.count(part)==1 for part in (
             'flag = sh_settle_established@owner days = 1080',
             'id = sihaiwater.244 days = 1 scopes = { from = root.solar_system }',
             'ship = { set_timed_ship_flag = { flag = sh_settle_post@root days = 1080 } }',
             'SIHAI239 POST [Root.GetName] / [From.GetName]'))
         and all((mod/p).stat().st_nlink == 1 and 'sh231_geo' not in s and 'SIHAI231 ' not in s
                 for p,s in sources.items()),
         'Local feedback requires a fresh RC43 observer and active receipts')
    _check_rules(mod, sources[civil])
    observer = _ballot(sources[civil])
    need(observer.count('value = sh231_step') == sources[civil].count('value = sh231_step'),
         'Observer must not replay local learning')
    sources[civil] = observer
    sources[start] = sources[start].replace(ready, ready+'\n        log = "SIHAI231 OBS ready"')
    need(all(s.count('{') == s.count('}') for s in sources.values()), 'Unbalanced local feedback')
    for file, text in sources.items():
        (mod/file).write_text(text, encoding='utf-8')
    print('Tracing geography, personality and existing local feedback on the same candidates.')
