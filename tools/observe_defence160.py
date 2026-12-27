"""Isolated observation of annual defence choices, never a production order.

The decision, eligibility at that instant, budget evaluation (SIHAI155) and
later outcomes are distinct observations. Both upgrades and ship deliveries
can stem from orders already in progress. A missing outcome is inconclusive.
"""
from prepare_dpe46 import block, compact, need


# Primary starbase ship sizes in 4.6.2. Do not compare special stations by
# their position in the game's complete size table.
_TIERS = ('outpost', 'starport', 'starhold', 'starfortress', 'citadel')
_CHOICES = {'ports': 'prefer starbases', 'patrol': 'prefer mobile defence',
            'keep': 'keep current defence'}


def _first_reason(cases, prefix, fallback, pair=False):
    # Use the scopes already in the observer's annual hearing or fresh
    # assessment. Do not select another neighbour for diagnostic purposes.
    who = '[This.GetName]' + (' / [From.GetName]' if pair else '')
    def output(label):
        return f'log = "SIHAI160 {prefix} {label} {who}"'
    lines = [('else_if' if i else 'if')+' = { limit = { '+condition+' } '+output(label)+' }'
             for i, (label,condition) in enumerate(cases)]
    return '\n        '.join(lines+['else = { '+output(fallback)+' }']).replace('[',r'\\[')


def _before_choice(text):
    # See why a choice was absent. An observer cannot infer a missing
    # hearing from just an empty list of orders.
    assessment = 'sh_trend_sample = { AXIS = fleet INTEL = relative_fleet }'
    gate = 'sh_trend_defence = {'
    need(text.count(assessment) == text.count(gate) == 1, 'Review annual defence gates')
    signal = _first_reason([
        ('unknown', 'NOT = { sh_trend_fresh = { PEER = from INTEL = relative_fleet } }'),
        ('rest', 'has_country_flag = sh_trend_rest@from'),
        ('not_behind', 'relative_power = { who = from category = fleet value >= equivalent }'),
        ('lead', 'has_country_flag = sh_trend_fleet_lead@from'),
        ('even', 'has_country_flag = sh_trend_fleet_even@from')
    ],'SIGNAL','no_baseline',True)
    hearing = _first_reason([
        ('means','sh_trend_means = no'),
        ('busy','sh_free = no'),
        ('commitment','OR = { sh161_defence_open = no sh_posture42_hold = yes }'),
        ('no_site','NOR = { sh161_patrol_room = yes sh159_port_room = yes }'),
        ('peer','NOT = { any_neighbor_country = { sh159_front = { DAYS = 0 } } }'),
        ('expires','NOT = { any_neighbor_country = { sh159_front = { DAYS = 55 } } }')
    ],'HEARING','eligible')
    text = text.replace(assessment, signal+'\n        '+assessment)
    return text.replace(gate, gate+'\n    if = {\n        limit = { has_country_flag = sh_trend_fleet_pending }\n        '+hearing+'\n    }')


def _plan(mode):
    # ROOT is the decision maker and PREV the original random neighbour.
    # These are the player predicates. Do not invoke a budget formula or
    # any instrumented ship-data read to determine eligibility.
    def line(status):
        def log(personality):
            return (f'log = "SIHAI160 PLAN {mode} {personality} {status} '
                    '[Root.GetName] / [Prev.GetName]"')
        return ('if = { limit = { is_militarist = yes } '+log('military')+
                ' } else = { '+log('other')+' }')
    if mode == 'keep':
        return line('no_bid')
    eligible = line('eligible')
    if mode == 'ports':
        # One record per decision. At cap and failure of the naval spending
        # test may coincide, so give capacity precedence in the label.
        eligible = f'''if = {{ limit = {{ used_naval_capacity_percent >= 1 }} {line('at_cap')} }}
                        else_if = {{ limit = {{ sh_mask80_route = no }} {line('port_only')} }}
                        else = {{ {eligible} }}'''
    return f'''if = {{ limit = {{ sh159_{mode} = yes }} {eligible} }}
                        else_if = {{ limit = {{ sh128_alarm = yes }} {line('alarm')} }}
                        else_if = {{
                            limit = {{ OR = {{ has_country_flag = sh_w30_hold sh_posture42_hold = yes }} }}
                            {line('hold')}
                        }}
                        else = {{ {line('blocked')} }}'''


def _port_sample():
    # Apply the very same site filter as the annual choice, once per
    # decision. The flag is attached to the individual station and issuer.
    marks = []
    for tier in _TIERS[:-1]:
        branch = 'else_if' if marks else 'if'
        marks.append(f'''{branch} = {{
                                limit = {{ has_starbase_size = starbase_{tier} }}
                                set_timed_starbase_flag = {{ flag = sh160_{tier}@root days = 302 }}
                            }}''')
    return '''every_owned_starbase = {
                            limit = {
                                can_be_upgraded = yes
                                OR = {
                                    has_starbase_size >= starbase_starport
                                    root = { used_starbase_capacity_percent < 1 }
                                }
                                exists = solar_system
                                solar_system = { sh_refit141_system = yes }
                            }
                            '''+'\n                            '.join(marks)+'''
                        }'''


def _watch(mode):
    # The normal hearing rest exceeds this window, but delayed hearings
    # can come closer together. Preserve the first window in that case.
    event = 2 if mode == 'ports' else 3
    start = (_port_sample() if mode == 'ports' else
             '''remove_country_flag = sh160_delivered
                        set_timed_country_flag = { flag = sh160_wait days = 300 }''')
    return f'''if = {{
                        limit = {{ has_country_flag = sh160_window }}
                        log = "SIHAI160 END {mode} overlap [Root.GetName] / [Prev.GetName]"
                    }}
                    else = {{
                        set_timed_country_flag = {{ flag = sh160_window days = 302 }}
                        {start}
                        country_event = {{ id = sihaiobserve160.{event} days = 300 scopes = {{ from = prev }} }}
                    }}'''


def _review(mode):
    # Follow only original domestic candidates. A new station in the same
    # system, an orbital ring or a transferred station cannot substitute.
    if mode == 'ports':
        checks = []
        for i, tier in enumerate(_TIERS[:-1]):
            higher = ' '.join('has_starbase_size = starbase_'+s for s in _TIERS[i+1:])
            checks.append('AND = { has_starbase_flag = sh160_'+tier+
                          '@root OR = { '+higher+' } }')
        passed = ('any_owned_starbase = { is_controlled_by = root OR = { '+
                  ' '.join(checks)+' } }')
        result, ident = 'raised', 2
    else:
        passed = 'has_country_flag = sh160_delivered'
        result, ident = 'delivered', 3
    return f'''country_event = {{
    id = sihaiobserve160.{ident}
    hide_window = yes
    is_triggered_only = yes
    immediate = {{
        if = {{
            limit = {{ NOT = {{ exists = from }} }}
            log = "SIHAI160 END {mode} lost [Root.GetName] / <gone>"
        }}
        else_if = {{
            limit = {{ OR = {{ sh_028_active = no NOT = {{ has_country_flag = sh160_window }} }} }}
            log = "SIHAI160 END {mode} lost [Root.GetName] / [From.GetName]"
        }}
        else_if = {{
            limit = {{ {passed} }}
            log = "SIHAI160 END {mode} {result} [Root.GetName] / [From.GetName]"
        }}
        else = {{ log = "SIHAI160 END {mode} unseen [Root.GetName] / [From.GetName]" }}
    }}
}}
'''


_BUILT = '''namespace = sihaiobserve160
ship_event = {
    id = sihaiobserve160.1
    hide_window = yes
    is_triggered_only = yes
    trigger = {
        exists = owner
        owner = { has_country_flag = sh160_wait sh_028_active = yes }
        # sh_refit28_own includes sh_refit28_hull and the national fleet check.
        sh_refit28_own = { COUNTRY = root.owner }
        sh_refit68_new_hull = yes
    }
    immediate = {
        owner = {
            remove_country_flag = sh160_wait
            set_timed_country_flag = { flag = sh160_delivered days = 301 }
            log = "SIHAI160 BUILT patrol country=[This.GetName]"
        }
    }
}
'''


def instrument(mod):
    source = mod/'common/scripted_effects/sihai_trend.txt'
    text = source.read_text(encoding='utf-8')
    choice = block(text, 'sh_trend_defence')
    original = choice
    triggers = (mod/'common/scripted_triggers/sihai_trend.txt').read_text(encoding='utf-8-sig')
    room = block(block(triggers, 'sh159_port_room'), 'any_owned_starbase')
    sample = block(_port_sample(), r'limit(?=\s*=\s*\{\s*can_be_upgraded\b)')
    need(compact(room).replace('any_owned_starbase=', 'limit=', 1) == compact(sample),
         'Defence observer must track the original starbase candidates')
    need('SIHAI160 ' not in text and 'root={random_list={' in compact(choice)
         and choice.count('flag = sh_trend_posture@prev days = 55') == 2,
         'Review the observer and neighbour scopes of annual defence')
    for mode, label in _CHOICES.items():
        marker = f'log = "SIHAI TREND {label}"'
        need(choice.count(marker) == 1, 'Review annual choice '+mode)
        extra = _plan(mode)
        if mode != 'keep':
            extra += '\n                    '+_watch(mode)
        need(extra.count('{') == extra.count('}') and 'random_' not in extra,
             'Invalid defence observation '+mode)
        # Only the scripted effect expands its log text twice.
        choice = choice.replace(marker, marker+'\n                    '+extra.replace('[',r'\\['))
    events = _BUILT+_review('ports')+_review('patrol')
    need(events.count('{') == events.count('}') and 'random_' not in events,
         'Invalid defence review')
    with (mod/'events/sihai_observe160.txt').open('x', encoding='utf-8') as f:
        f.write(events)
    with (mod/'common/on_actions/sihai_observe160.txt').open('x', encoding='utf-8') as f:
        f.write('on_ship_built = { events = { sihaiobserve160.1 } }\n')
    source.write_text(_before_choice(text.replace(original, choice)), encoding='utf-8')
