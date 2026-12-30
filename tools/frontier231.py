"""RC43 observer. Measure the player's existing feedback without applying it twice."""
from prepare_dpe46 import block, need, read


def _check_rules(mod, civil):
    # Decline reasons refer to existing predicates. Never label a stale
    # influence threshold after a colony or budget patch changes it.
    def trigger(file, key):
        return ' '.join(block(read(mod, 'common/scripted_triggers/sihai_'+file+'.txt'),'^'+key).split())
    cost = trigger('settlement','sh_settle_outpost_cost')
    site = trigger('plan','sh_site63_post_open')
    admission = trigger('adaptation','sh_admission39_edge')
    need(all(t in cost for t in ('has_ai_expansion_plan = yes','has_resource = { type = influence amount > 125 }',
         'has_monthly_income = { resource = influence value > 0 }')) and
         all(t in site for t in ('has_country_flag = sh_chart28_route','has_country_flag = sh_chart28_lead',
         'NOR = { has_country_flag = sh_settle_consolidate has_country_flag = sh_settle_lock }',
         'sh_settle_outpost_cost = yes')) and
         'NOR = { has_country_flag = sh_aim31_home has_country_flag = sh_aim31_lab has_country_flag = sh_aim31_exchange }' in admission and
         'OR = { NOT = { has_country_flag = sh_course48_term } has_country_flag = sh_aim31_edge }' in admission and
         'has_country_flag = sh_c76_build sh_site63_post_open = yes timed_flag_days_left = { flag = sh_chart28_lead value > 230 }' in civil,
         'Review observer eligibility labels')
    # The live vote reuses the planet checks from settlement review. Refuse
    # a comparison if those checks drift apart after either one changes.
    review = block(read(mod, 'common/scripted_effects/sihai_settlement.txt'),
                   'sh_settle_review_worlds')
    clauses = review.split('any_owned_colony = {')
    need(len(clauses) == 3 and 'sh_settle_consolidate' in clauses[1]
         and 'sh_settle_thriving' in clauses[2], 'Review settlement feedback sources')
    rank = ' '.join(block(civil, '^sh229_rank').split())
    # Check the inline branch in the existing owned-neighbour loop. An
    # additional scripted effect here would exceed the engine depth limit.
    start = 'root = { subtract_variable = { which = sh229_edges value = 1 } }'
    end = 'limit = { count_neighbor_system = { count = 1'
    need(rank.count(start) == rank.count(end) == 1 and rank.index(start) < rank.index(end),
         'Review owned neighbour loop')
    observed = 'OR = { is_in_sensor_range_of_country = root root = { intel_level = { level >= low system = prev } } }'
    need(rank.count(observed)==2 and observed in rank.split(start)[0] and observed in rank.split(end)[1],
         'Only known exits can change the boundary or retire a defensive site')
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


def _gates(before, ticket):
    """One outcome per existing civil ballot. Never repeat a witness/planet scan."""
    def note(reason):
        kind = 'GATE '+reason if reason else 'HEARING'
        gate = 'log = "SIHAI247 '+kind+' '+ticket+r' / \\[Root.GetName]"'
        if reason != 'direction':
            return gate
        # Measure what would still block a fresh post if the current aim
        # expired today. Never reset a term, visit a star or draw again.
        cases = [
            ('OR = { is_difficulty < 3 country_uses_bio_ships = yes }', 'type'),
            ('NOT = { has_country_flag = sh_chart28_lead }', 'absent'),
            ('NOT = { timed_flag_days_left = { flag = sh_chart28_lead value > 230 } }', 'stale'),
            ('has_ai_expansion_plan = no', 'plan'),
            ('OR = { has_country_flag = sh_settle_consolidate has_country_flag = sh_settle_lock }', 'settle'),
            ('sh_settle_outpost_cost = no', 'influence'),
            ('NOT = { has_country_flag = sh_chart28_route }', 'route'),
            ('has_country_flag = sh_repeat41_edge', 'repeat'),
            ('NOT = { has_country_flag = sh_scout }', 'scout'),
            ('OR = { sh_orbital_margin = no sh_project_safe = no sh_deficit = yes '
             'NOT = { has_monthly_income = { resource = energy value > 0 } } }', 'safety'),
            ('has_country_flag = sh_c71_fragile', 'risk'),
        ]
        def marker(tag):
            return gate.replace('SIHAI247 GATE direction', 'SIHAI288 FOCUS '+tag)
        lines = [('if' if i==0 else 'else_if')+' = { limit = { '+test+' } '+marker(tag)+' }'
                 for i,(test,tag) in enumerate(cases)]
        return '\n        '.join([gate, *lines, 'else = { '+marker('screened')+' }'])

    def reasons(cases, last):
        return '\n    '.join(['else_if = { limit = { '+test+' } '+note(tag)+' }'
                             for test,tag in cases]+['else = { '+note(last)+' }'])

    def splice(anchor, new):
        nonlocal before
        need(before.count(anchor) == 1, 'Review civil hearing at '+anchor[:80])
        before = before.replace(anchor, new)

    draw = 'sh_ticket42_draw = { MIN = 100 MAX = 549 }'
    splice(draw,draw+'\n    '+note(''))
    for line,tag in [('SIHAI71 CIVIL inconsistent context','context'),
                     ('SIHAI71 CIVIL incumbent review pending','incumbent'),
                     (r'SIHAI226 CIVIL defer \\[This.GetName]','repeat_bill')]:
        anchor = 'log = "'+line+'"'
        splice(anchor,anchor+'\n        '+note(tag))
    splice('sh_c71_shortage = yes',note('shortage')+' sh_c71_shortage = yes')

    # Only diagnose a declined branch, in priority order. Later thresholds
    # may also fail. The residual case is intentionally not a diagnosis.
    exchange = '    if = {\n        limit = {\n            NOT = { has_country_flag = sh_skip32_exchange }'
    splice(exchange,'    '+reasons([
        ('has_country_flag = sh_c75_settle NAND = { is_difficulty > 2 has_ai_expansion_plan = yes country_uses_bio_ships = no }','placement'),
        ('has_country_flag = sh_skip32_edge','skip'),
        ('NOT = { has_country_flag = sh_course48_term } has_country_flag = sh_repeat41_edge','repeat_edge'),
        ('OR = { has_country_flag = sh_aim31_home has_country_flag = sh_aim31_lab has_country_flag = sh_aim31_exchange '
         'AND = { has_country_flag = sh_course48_term NOT = { has_country_flag = sh_aim31_edge } } }','direction')
    ],'admission')+'\n'+exchange)
    ranked = '        if = {\n            limit = { is_difficulty > 2 country_uses_bio_ships = no }\n            if = {'
    splice(ranked,'        if = { limit = { is_difficulty < 3 } '+note('low')+' }\n'
                  '        else_if = { limit = { country_uses_bio_ships = yes } '+note('bio')+' }\n'+ranked)
    sites = 'sh_c71_sites = yes\n            }'
    splice(sites,sites+'\n            else = { '+note('no_plan')+' }')

    submit = 'sh_c71_submit = { ID = 2 DRAW = ticket39_b }\n        }'
    splice(submit,note('scored')+'\n            '+submit+'\n        else = { '+note('no_site')+' }')
    large = '    if = {\n        limit = { has_country_flag = sh_c76_build sh_large_project = yes }'
    splice(large,'    '+reasons([
        ('has_ai_expansion_plan = no','no_plan'),
        ('NOT = { has_country_flag = sh_c76_build }','no_mandate'),
        ('NOT = { has_country_flag = sh_chart28_route }','no_route'),
        ('NOT = { has_country_flag = sh_chart28_lead }','no_lead'),
        ('NOT = { timed_flag_days_left = { flag = sh_chart28_lead value > 230 } }','stale'),
        ('OR = { has_country_flag = sh_settle_consolidate has_country_flag = sh_settle_lock }','settle'),
        ('NOT = { has_resource = { type = influence amount > 125 } }','influence'),
        ('NOT = { has_monthly_income = { resource = influence value > 0 } }','income')
    ],'other_gate')+'\n'+large)
    return before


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

    # Print one row for both branches, adjacent to its scored approach.
    # Never evaluate the scoring condition a second time.
    start = 'check_variable = { which = sh257_exits value > 2 }'
    finish = 'subtract_variable = { which = sh229_view value = 1 }'
    need(before.count(start)==1 and before.count('# A garrison-minded polity')==1,
         'Review concentration cost in frontier rank')
    segment = before.split(start,1)[1].split('# A garrison-minded polity',1)[0]
    need(segment.count(finish)==1 and segment.split(finish)[1].strip()=='}',
         'Unexpected concentration score')
    marker = r'log = "SIHAI257 WIDTH @ticket \\[Root.sh257_exits] PAID / \\[Root.GetName] / \\[Prev.GetName]"'
    tail = segment.replace(finish,finish+'\n                        '+marker.replace('PAID','yes'))
    tail += ('else_if = {\n                        limit = { prev = { has_owner = no } }\n'
             '                        '+marker.replace('PAID','no')+'\n                    }\n                    ')
    before = before.replace(start+segment,start+tail.replace('@ticket',ticket),1)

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
    log = "SIHAI231 SCORES @ticket N=\\[Root.sh231_rows] \\[Root.sh231_geo] \\[Root.sh229_test] \\[Root.sh229_raw] \\[Root.sh229_view] / \\[Root.GetName] / \\[Prev.GetName]"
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
    return _gates(before,ticket)


def _clock(survey):
    # Both a newly finished survey and a prior survey recovered at a new
    # border call this one effect. This measurement must not refresh either.
    marker = r'log = "SIHAI234 CHART \\[Root.GetName] / \\[This.GetName]"'
    need(survey.count(marker)==1 and marker in block(survey,'^sh247_classify'),
         'Missing chart clock anchor')
    return survey.replace(marker,marker+r'''
    if = {
        limit = {
            root = {
                has_country_flag = sh_consult39_rest
                timed_flag_days_left = { flag = sh_consult39_rest value > 369 }
            }
        }
        log = "SIHAI247 CLOCK blocked \\[Root.GetName] / \\[This.GetName]"
    }
    else_if = {
        limit = {
            root = {
                has_country_flag = sh_consult39_rest
                timed_flag_days_left = { flag = sh_consult39_rest value > 279 }
            }
        }
        log = "SIHAI247 CLOCK shifted \\[Root.GetName] / \\[This.GetName]"
    }
    else = { log = "SIHAI247 CLOCK other \\[Root.GetName] / \\[This.GetName]" }''')


def stage(mod):
    civil = 'common/scripted_effects/sihai_civil71.txt'
    survey = 'common/scripted_effects/sihai_survey.txt'
    start = 'events/sihai_start.txt'
    bridge = 'common/scripted_effects/sihai_bridge.txt'
    sources = {p: read(mod, p) for p in (civil, start, survey, bridge)}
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
    need('flag = sh_consult39_rest days = 353' in sources[civil]
         and all(text.count('flag = '+flag+' days = 600 }') == text.count('flag = '+flag+' days = ') == expected
                 for text,expected in ((sources[survey],1),(read(mod,'events/sihai_survey.txt'),2))
                 for flag in ('sh_chart28_mine@root','sh_chart28_lead'))
         and sources[start].count('log = "SIHAI248 CHART_DAYS 600"') == 1
         and 'flag = sh_chart28_mine@root value > 230' in read(mod,'common/scripted_triggers/sihai_survey.txt'),
         'Review chart expiry versus hearing cooldown')
    sources[survey] = _clock(sources[survey])
    # Log only the branch that actually registered the contingent preference.
    via = 'set_timed_country_flag = { flag = sh249_via days = 90 }'
    bids = [line.strip() for line in sources[bridge].splitlines() if 'log = "SIHAI230 BID ' in line]
    score = r' \\[This.sh230_post_score]'
    need(len(bids)==1 and bids[0].count(score)==1 and sources[bridge].count(via)==1
         and sources[bridge].index(via) < sources[bridge].index(bids[0])
         and 'SIHAI249 VIA' not in sources[bridge], 'Review conditional frontier preference')
    mark = bids[0].replace('SIHAI230 BID ', 'SIHAI249 VIA ').replace(score, '')
    sources[bridge] = sources[bridge].replace(via,via+'\n                    '+mark)
    sources[start] = sources[start].replace(ready, ready+'\n        log = "SIHAI231 OBS ready"\n        log = "SIHAI247 OBS ready"\n        log = "SIHAI249 OBS ready"\n        log = "SIHAI257 OBS ready"')
    need(all(s.count('{') == s.count('}') for s in sources.values()), 'Unbalanced local feedback')
    for file, text in sources.items():
        (mod/file).write_text(text, encoding='utf-8')
    print('Tracing geography, personality and existing local feedback on the same candidates.')
