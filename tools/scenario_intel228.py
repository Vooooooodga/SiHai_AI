"""One isolated, in-engine check of WATCH and dated evidence, never a spy order.

These are local prerequisites, not proof that a network exists or a ship was
built. No contacts, visibility, diplomacy or resources are created. All fixture
inputs live inside one synchronous event on previously empty directed pairs.
"""
from textwrap import indent


_A = 'event_target:sh228_intel_actor'
_B = 'event_target:sh228_intel_peer'
_C = 'event_target:sh228_intel_other'
_GUARD = 'is_multiplayer = no is_ironman = no'
_SESSION = _GUARD + ' years_passed < 1 has_global_flag = sh228_trial'
_FLEET = 'sh130_pause_fleet'
_PACTS = 'sh130_pause_treaties'
_GAP = 'sh_trend_fleet_gap'
_INPUTS = (_FLEET, _PACTS, 'sh_defend', 'sh143_navy', _GAP)
_EXCLUDE = ('sh_cancel', 'sh_empty', 'sh_burned', 'sh79_defer', 'sh_trend_fleet_slip')


def _against(peer, body):
    # Same scope order as production: observing country, PREV = candidate.
    return f'{peer} = {{ {_A} = {{ {body} }} }}'


def _put(peer, key, days):
    return _against(peer, f'set_timed_country_flag = {{ flag = {key}@prev days = {days} }}')


def _remove(peer, key):
    return _against(peer, f'remove_country_flag = {key}@prev')


def _expect(label, *conditions):
    # A failed predicate never interrupts cleanup. The event target is local
    # to this event chain and is never written to country or global state.
    return f'''if = {{
    limit = {{ {' '.join(conditions)} }}
    log = "SIHAI228 INTEL check {label}"
}}
else = {{
    save_event_target_as = sh228_intel_failure
    log = "SIHAI228 INTEL FAIL {label}"
}}'''


def _checks(clean):
    opened = 'sh189_window = yes'
    dated = 'sh224_dated_change = { PEER = prev DAYS = 30 }'
    short = 'sh224_dated_change = { PEER = prev DAYS = 0 }'
    absent = 'NOT = { '+dated+' }'
    return '\n'.join((
        _expect('initial', _against(_B, opened), _against(_C, opened)),
        # Treaty follow-up alone must not occupy the fleet inquiry window.
        _put(_B, _PACTS, 540),
        _expect('different_question', _against(_B, f'has_country_flag = {_PACTS}@prev '
                f'timed_flag_days_left = {{ flag = {_PACTS}@prev value > 384 }} '+opened)),
        _put(_B, _FLEET, 540),
        _expect('same_target_only',
                _against(_B, f'has_country_flag = {_FLEET}@prev sh189_window = no'),
                _against(_C, clean+' '+opened)),
        _remove(_B, _FLEET),
        _put(_B, _FLEET, 120),
        _expect('short_hold', _against(_B, f'has_country_flag = {_FLEET}@prev '+opened)),
        _remove(_B, _FLEET),
        _remove(_B, _PACTS),
        _expect('withdrawn', _against(_B, clean+' '+opened)),
        # Positive control: B's warning and assessment are long enough.
        # C's recorded decline cannot complete the missing evidence on B.
        _put(_B, 'sh_defend', 359),
        _put(_B, 'sh143_navy', 240),
        _put(_C, _GAP, 120),
        _expect('no_cross_peer',
                _against(_C, f'has_country_flag = {_GAP}@prev '
                         f'timed_flag_days_left = {{ flag = {_GAP}@prev value > 30 }} '+absent),
                _against(_B, 'timed_flag_days_left = { flag = sh_defend@prev value > 30 } '
                         'timed_flag_days_left = { flag = sh143_navy@prev value > 30 } '
                         f'NOT = {{ has_country_flag = {_GAP}@prev }} '+absent)),
        _put(_B, _GAP, 120),
        _expect('same_peer', _against(_B, dated)),
        _remove(_B, _GAP),
        _put(_B, _GAP, 10),
        _expect('too_short_for_30', _against(_B, short+' '+absent)),
        _remove(_B, _GAP),
        _expect('evidence_withdrawn', _against(_B, 'NOT = { '+short+' }')),
        _remove(_C, _GAP),
        _remove(_B, 'sh143_navy'),
        _remove(_B, 'sh_defend'),
        _expect('cleanup', _against(_B, clean+' '+opened), _against(_C, clean+' '+opened)),
        'if = { limit = { NOT = { exists = event_target:sh228_intel_failure } } '
        'log = "SIHAI228 INTEL PASS" }',
    ))


def scripts() -> dict[str, str]:
    clean = 'NOR = { '+' '.join('has_country_flag = '+flag+'@prev'
                                for flag in _INPUTS+_EXCLUDE)+' }'
    # Both iterators enter a potential peer directly from the actor. Skip
    # an actor with too few empty pairs instead of borrowing a live record.
    candidate = f'''sh_028_active = yes
                        NOR = {{ is_same_value = root is_same_value = prev }}
                        prev = {{ {clean} }}'''
    # Use the same new-game human hook as sihaiwater.221. The original
    # country can be AI-controlled by day 45 after switching to observe.
    events = f'''namespace = sihaiscenariointel228

country_event = {{
    id = sihaiscenariointel228.1
    hide_window = yes
    is_triggered_only = yes
    trigger = {{ {_GUARD} is_ai = no is_country_type = default }}
    immediate = {{ country_event = {{ id = sihaiscenariointel228.2 days = 45 }} }}
}}

country_event = {{
    id = sihaiscenariointel228.2
    hide_window = yes
    is_triggered_only = yes
    trigger = {{ {_SESSION} }}
    immediate = {{
        every_country = {{
            limit = {{ sh_028_active = yes NOT = {{ is_same_value = root }} }}
            if = {{
                limit = {{
                    NOT = {{ exists = {_A} }}
                    count_country = {{ count >= 2 limit = {{ {candidate} }} }}
                }}
                save_event_target_as = sh228_intel_actor
            }}
        }}
        if = {{
            limit = {{ exists = {_A} }}
            {_A} = {{
                every_country = {{
                    limit = {{ {candidate} }}
                    if = {{
                        limit = {{ NOT = {{ exists = {_B} }} }}
                        save_event_target_as = sh228_intel_peer
                    }}
                    else_if = {{
                        limit = {{ NOT = {{ exists = {_C} }} }}
                        save_event_target_as = sh228_intel_other
                    }}
                }}
            }}
        }}
        if = {{
            limit = {{
                exists = {_A} exists = {_B} exists = {_C}
                {_B} = {{ NOT = {{ is_same_value = {_C} }} }}
                {_against(_B, clean)}
                {_against(_C, clean)}
            }}
            log = "SIHAI228 INTEL begin [{_A}.GetName] / [{_B}.GetName] / [{_C}.GetName]"
{indent(_checks(clean), '            ')}
            log = "SIHAI228 INTEL end"
        }}
        else = {{ log = "SIHAI228 INTEL SKIP need_three_clean_ai" }}
    }}
}}
'''
    return {
        'events/sihai_scenario_intel.txt': events,
        'common/on_actions/sihai_scenario_intel.txt':
            'on_game_start_country = { events = { sihaiscenariointel228.1 } }\n',
    }
