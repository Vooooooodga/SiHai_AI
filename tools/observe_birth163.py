"""Observe country setup on isolated 4.6.2 profiles only.

The callbacks can run after temporary designs were examined by the engine.
They report prerequisites, never the actual cause of a rejected component.
"""
from prepare_dpe46 import need


_CALLBACKS = (
    ('on_game_start_country', 'start'),
    ('on_country_created', 'created'),
    ('on_country_type_changed', 'changed'),
)


def _log(phase, field, value):
    return f'log = "SIHAI163 BIRTH {phase} {field} {value} country=[Root.GetName]"'


def _probe(phase, field, test, yes='', no=''):
    return (f'if = {{ limit = {{ {test} }} {_log(phase, field, "yes")} {yes} }}\n'
            f'else = {{ {_log(phase, field, "no")} {no} }}')


def _event(index, body):
    lines = '\n'.join('        ' + line for line in body.splitlines())
    return f'''country_event = {{
    id = sihaiobserve163.{index}
    hide_window = yes
    is_triggered_only = yes
    trigger = {{ is_multiplayer = no is_country_type = default }}
    immediate = {{
{lines}
    }}
}}
'''


def ftl_snapshot(phase):
    """Check design presence, not component validity or ship delivery."""
    from prepare_eed80 import FTL_HULLS
    rows = []
    for hull, tech in FTL_HULLS:
        def record(status):
            return f'log = "SIHAI122 DESIGN {phase} {hull} {status} country=[This.GetName]"'
        rows.append('if = { limit = { any_owned_design = { is_ship_size = '+hull+' } } '+record('present')+' }')
        rows.append('else_if = { limit = { has_technology = '+tech+' } '+record('missing')+' }')
        rows.append('else = { '+record('no_tech')+' }')
    return ('if = { limit = { is_country_type = default is_ai = yes '
            'has_country_flag = primitives_can_into_space uses_standard_ship_sizes = yes }\n'
            + '\n'.join(rows) + '\n}')


def _snapshot(phase, test_id=None):
    # Both mechanical and biological starter components require the base
    # technology keys. Their category predicates choose different templates.
    def engines(power):
        def follow(thrust):
            if test_id is None:
                return ''
            target = 10 * test_id + 2 * power + thrust
            return f'country_event = {{ id = sihaiobserve163.{target} days = 14 }}'

        return _probe(phase, 'thrusters', 'has_technology = tech_thrusters_1',
                      follow(1), follow(0))

    if test_id is None:
        thrust = _probe(phase, 'thrusters', 'has_technology = tech_thrusters_1')
        power = _probe(phase, 'fission', 'has_technology = tech_fission_power')
    else:
        thrust = ''
        power = _probe(phase, 'fission', 'has_technology = tech_fission_power',
                       engines(1), engines(0))
    return '\n'.join(filter(None, (
        power, thrust,
        _probe(phase, 'bio', 'uses_ship_category = bio_ship'),
        _probe(phase, 'ai', 'is_ai = yes'),
        _probe(phase, 'separatist', 'has_origin = origin_separatists'),
        ftl_snapshot('d14') if phase == 'changed_d14' else '',
    )))


def sources():
    """Return UTF-8 script text for the isolated profile and its source check."""
    hooks = []
    events = ['namespace = sihaiobserve163\n']
    for index, (hook, phase) in enumerate(_CALLBACKS, 1):
        hooks.append(f'{hook} = {{ events = {{ sihaiobserve163.{index} }} }}\n')
        events.append(_event(index, _snapshot(phase, index)))
        # Encode the original pair of tech bits in the scheduled event itself.
        # Never resolve a saved country by name, dereference FROM, change
        # country flags or poll the galaxy. A missing callback is inconclusive.
        later = phase + '_d14'
        for bits in range(4):
            initial = _log(later, 'initial', format(bits, '02b'))
            events.append(_event(index * 10 + bits, initial + '\n' + _snapshot(later)))
    return {
        'events/sihai_observe163.txt': '\n'.join(events),
        'common/on_actions/sihai_observe163.txt': ''.join(hooks),
    }


def instrument(mod):
    """Add two separate diagnostics to an already staged fleet observer."""
    need((mod / 'events/sihai_fleet136.txt').is_file(), 'Require isolated observer')
    files = sources()
    for relative in files:
        path = mod / relative
        need(path.parent.resolve().is_relative_to(mod.resolve()) and
             not path.is_symlink() and not path.exists(), 'Unsafe observer path ' + relative)
    for relative, text in files.items():
        with (mod / relative).open('x', encoding='utf-8', newline='') as output:
            output.write(text)
