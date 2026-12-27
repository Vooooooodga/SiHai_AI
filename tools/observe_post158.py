"""Isolated observer only. Sample the 145-day posting preference and the
remaining 300-day mandate. Day 150 is the separate player-side review.
No assignment, operation, budget, check of a foreign network or flag write.
"""
from prepare_dpe46 import need


def trace_postings(mod):
    source = mod/'events/sihai_covert78.txt'
    text = source.read_text(encoding='utf-8')
    post = 'set_timed_country_flag = { flag = sh79_post days = 145 }'
    review = 'country_event = { id = sihaicovert.5 days = 150 scopes = { from = prev } }'
    markers = [
        'set_timed_country_flag = { flag = sh79_partner days = 300 }',
        'set_timed_country_flag = { flag = sh79_peer@prev days = 300 }',
        'log = "SIHAI117 BID post [Root.GetName] / [Prev.GetName]"',
        post, review,
    ]
    need(all(text.count(m) == 1 for m in markers)
         and all(text.index(a) < text.index(b) for a,b in zip(markers,markers[1:]))
         and 'sihaiobserve158.' not in text, 'Review partner posting timing or target')

    # The same relation as the vanilla-facing request is passed as FROM.
    # Store no network or envoy pointer. A rebuilt network can have a
    # different envoy, so each reading applies only to that one day.
    checks = [
        ('inactive', 'NOT = { has_country_flag = sh79_partner }'),
        ('changed', 'NOT = { has_country_flag = sh79_peer@from }'),
        ('war', 'is_at_war = yes'),
        ('busy', 'is_running_espionage_operation = yes'),
        ('deficit', 'OR = { sh_runway_short = yes sh_deficit = yes }'),
        ('influence', 'NOT = { has_resource = { type = influence amount >= 20 } }'),
        ('energy', 'NAND = { has_resource = { type = energy amount >= 400 } has_monthly_income = { resource = energy value >= 4 } }'),
        ('state', 'sh78_funded = no'),
        ('conflict', 'sh79_clear = no'),
        ('resolved_or_changed', 'NOT = { sh79_same = { PEER = from } }'),
    ]
    pair = 'exists = owner owner = { is_same_value = root } exists = target target = { is_same_value = from }'
    def network(test):
        return 'any_spynetwork = { '+pair+' '+test+' }'
    ready = network('sh_probe28_station = yes is_spynetwork_level >= 10 has_available_spy_power >= 10')
    presence = [
        ('ready', ready),
        ('low_power', network('sh_probe28_station = yes is_spynetwork_level >= 10 has_available_spy_power < 10')),
        ('low_level', network('sh_probe28_station = yes is_spynetwork_level < 10')),
        ('staffed', network('sh_probe28_station = yes')),
        ('assigned', 'any_envoy = { has_envoy_task = { task = spy_network target = from } }'),
        ('leader_only', network('exists = leader')),
        ('missing', 'NOT = { '+network('')+' }'),
        ('reserve', 'sh79_post_spare = no'),
    ]
    # The posting preference expires normally on day 145. A staffed network
    # may still mature before the mandate expires on day 300. A consumed or
    # withdrawn mandate must never claim today's shared budget as its own.
    early = [('closed', 'NOT = { has_country_flag = sh79_post }')] + checks
    late = checks + [
        ('not_ready', 'NOT = { '+ready+' }'),
        ('native', 'sh_grant28_native = { SELF = root }'),
        ('supplement', 'has_global_flag = sh_runtime40_ready sh90_inquiry = yes'),
    ]

    def read(kind, tests, fallback):
        def report(status):
            return 'log = "SIHAI158 '+kind+' '+status+' [Root.GetName] / [From.GetName]"'
        parts = [('else_if' if i else 'if')+' = { limit = { '+condition+' } '+report(status)+' }'
                 for i, (status, condition) in enumerate(tests)]
        parts.append('else = { '+report(fallback)+' }')
        return '\n        '.join(parts)

    stamps = []
    for offset in (30, 90, 144):
        stamps.append('country_event = { id = sihaiobserve158.1 days = '+str(offset)+' scopes = { from = prev } }')
    for offset in (240, 299):
        stamps.append('country_event = { id = sihaiobserve158.3 days = '+str(offset)+' scopes = { from = prev } }')
    stamps.append('log = "SIHAI158 POST planned300 [Root.GetName] / [Prev.GetName]"')
    # Count network creation even if the leader is not assigned yet. The
    # on_action's FROM is a network, unlike the five timed snapshots.
    events = '''namespace = sihaiobserve158
country_event = {
    id = sihaiobserve158.1
    hide_window = yes
    is_triggered_only = yes
    trigger = { sh_028_active = yes exists = from }
    immediate = {
        '''+read('POST', presence, 'vacant')+'''
        '''+read('POSTCHECK', early, 'clear')+'''
    }
}
country_event = {
    id = sihaiobserve158.3
    hide_window = yes
    is_triggered_only = yes
    trigger = { sh_028_active = yes exists = from }
    immediate = {
        '''+read('POST', presence, 'vacant')+'''
        '''+read('POSTCHECK', late, 'no_allocation')+'''
    }
}
country_event = {
    id = sihaiobserve158.2
    hide_window = yes
    is_triggered_only = yes
    trigger = {
        has_country_flag = sh79_post
        has_country_flag = sh79_partner
        sh_028_active = yes
        exists = from.owner
        from.owner = { is_same_value = root }
        exists = from.target
        has_country_flag = sh79_peer@from.target
    }
    immediate = {
        if = {
            limit = { from = { sh_probe28_station = yes } }
            log = "SIHAI158 NETWORK staffed [Root.GetName] / [From.Target.GetName]"
        }
        else = { log = "SIHAI158 NETWORK unconfirmed [Root.GetName] / [From.Target.GetName]" }
    }
}
'''
    need(events.count('{') == events.count('}') and 'random_' not in events, 'Invalid posting observer')
    with (mod/'events/sihai_observe158.txt').open('x', encoding='utf-8') as f:
        f.write(events)
    with (mod/'common/on_actions/sihai_observe158.txt').open('x', encoding='utf-8') as f:
        f.write('on_spynetwork_formed = { events = { sihaiobserve158.2 } }\n')
    source.write_text(text.replace(review, '\n                        '.join([review, *stamps])), encoding='utf-8')
