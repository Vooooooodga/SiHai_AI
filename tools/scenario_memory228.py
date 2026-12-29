"""Private in-engine test. Exercise real access memory, never open a border."""
from textwrap import indent


def scripts():
    # Each private overlay clears its own session flag on load. Neither
    # a saved callback nor a public installation can start these checks.
    session = ('is_multiplayer = no is_ironman = no years_passed < 1 '
               'has_global_flag = sh228_trial')
    # Include everything cleared by sh_rep28_clear_credit and the two
    # prerequisites for recording actual civilian exposure.
    flags = ('sh_conf39_repair', 'sh_conf39_private', 'sh_rep46_exposed',
             'sh_rep28_cooperation', 'sh_rep28_repeat', 'sh_rep28_gap',
             'sh_rep28_second_gap', 'sh_route28_round', 'sh_granted')
    def clean(peer):
        return 'NOR = { '+' '.join('has_country_flag = '+k+'@'+peer for k in flags)+' }'

    def actor(peer):
        # Exclude every override of the second-gap refusal. Repeat the
        # same check in the actual ROOT/FROM frame before the first write.
        return f"""sh_028_active = yes is_difficulty > 3 sh_role44_outreach = no
                NOR = {{
                    is_same_value = {peer}
                    has_defensive_pact = {peer} has_non_aggression_pact = {peer}
                    has_research_agreement = {peer} has_commercial_pact = {peer}
                }}
                {clean(peer)}"""

    checks = [
        ('sh_rep28_unreturned', 'first', 'yes', 'no', 'yes'),
        ('sh_rep28_unreturned', 'second', 'yes', 'yes', 'no'),
        ('sh_rep28_repair', 'partial', 'yes', 'no', 'yes'),
        ('sh_rep28_repair', 'restored', 'no', 'no', 'yes'),
    ]
    def verify(key, expected):
        test = key+' = { PEER = from }'
        return test if expected == 'yes' else 'NOT = { '+test+' }'
    stage = (f'if = {{ limit = {{ {clean("from")} }} save_event_target_as = sh228_memory_restored }}'
             ' else = { log = "SIHAI228 MEMORY fail cleanup" }')
    for effect, label, gap, repeated, consent in reversed(checks):
        stage = f"""{effect} = yes
if = {{
    limit = {{
        {verify('sh_rep28_cautious',gap)}
        {verify('sh_rep28_repeated_gap',repeated)}
        {verify('sh_rep70_renew',consent)}
    }}
    log = "SIHAI228 MEMORY step {label}"
{indent(stage,'    ')}
}}
else = {{ log = "SIHAI228 MEMORY fail {label}" }}"""
    # No external effects. The normal producer and consumer run in one
    # immediate block with the same ROOT/FROM. Explicit cleanup even on fail.
    restore = '\n            '.join('remove_country_flag = '+k+'@from' for k in
                                 ('sh_rep28_gap','sh_rep28_second_gap','sh_rep46_exposed'))
    return {
        'common/on_actions/sihai_scenario_memory.txt':
            'on_game_start_country = { events = { shmemory228.1 } }\n',
        'events/sihai_scenario_memory.txt': f"""namespace = shmemory228
country_event = {{
    id = shmemory228.1
    hide_window = yes
    is_triggered_only = yes
    trigger = {{
        is_multiplayer = no is_ironman = no is_country_type = default is_ai = no
    }}
    immediate = {{
        log = "SIHAI228 MEMORY scheduled"
        country_event = {{ id = shmemory228.2 days = 49 }}
    }}
}}
country_event = {{
    id = shmemory228.2
    hide_window = yes
    is_triggered_only = yes
    trigger = {{ {session} }}
    immediate = {{
        every_country = {{
            limit = {{ sh_028_active = yes NOT = {{ is_same_value = root }} }}
            if = {{
                limit = {{ NOT = {{ exists = event_target:sh228_memory_actor }} }}
                every_country = {{
                    limit = {{
                        NOT = {{ is_same_value = root }}
                        {actor('prev')}
                    }}
                    if = {{
                        limit = {{ NOT = {{ exists = event_target:sh228_memory_actor }} }}
                        save_event_target_as = sh228_memory_actor
                        prev = {{ save_event_target_as = sh228_memory_peer }}
                    }}
                }}
            }}
        }}
        if = {{
            limit = {{ exists = event_target:sh228_memory_actor exists = event_target:sh228_memory_peer }}
            event_target:sh228_memory_peer = {{
                event_target:sh228_memory_actor = {{
                    country_event = {{ id = shmemory228.3 scopes = {{ from = prev }} }}
                }}
            }}
        }}
        else = {{ log = "SIHAI228 MEMORY skip no_clean_pair" }}
    }}
}}
country_event = {{
    id = shmemory228.3
    hide_window = yes
    is_triggered_only = yes
    trigger = {{ {session} }}
    immediate = {{
        if = {{
            limit = {{
                exists = from
                from = {{ sh_028_active = yes }}
                {actor('from')}
                sh_rep70_renew = {{ PEER = from }}
            }}
            log = "SIHAI228 MEMORY begin [Root.GetName] / [From.GetName]"
{indent(stage,'            ')}
            {restore}
            if = {{
                limit = {{ exists = event_target:sh228_memory_restored }}
                if = {{ limit = {{ {clean('from')} }} log = "SIHAI228 MEMORY pass" }}
                else = {{ log = "SIHAI228 MEMORY fail cleanup" }}
            }}
            log = "SIHAI228 MEMORY end"
        }}
        else = {{ log = "SIHAI228 MEMORY skip unsuitable_pair" }}
    }}
}}
"""}
