"""Private new-game probe of sh200_contest, not a fleet order or an intel grant.

The initial single-player empire only schedules the test. Two real AI countries
must already match a third AI's fleet bracket. Only the parity report and repeated claim are seeded,
synchronously and only on empty pairs. No diplomacy, action, budget, mandate,
or other event runs between applying the inputs and verifying their removal.
"""


def scripts(*, muster=False, baseline=False) -> dict[str, str]:
    session = ('is_multiplayer = no is_ironman = no years_passed < 1 '
               'has_global_flag = sh228_trial')
    omit = ''
    if muster:
        omit = ('NOR = { has_country_flag = sh220_funded has_country_flag = sh222_alarm '
                'has_country_flag = sh222_reviewed ' + ('has_country_flag = sh220_base ' if baseline else '') + '}')
    flags = ('sh_parity', 'sh_repeated_claim')
    conflicts = flags + ('sh_incoming_claim', 'sh_outmatched', 'sh_defend',
                         'sh_hurt28_relief', 'sh_aid28_proven')
    actors = ('militarist', 'pacifist')
    peer = 'sh_028_active = yes is_at_war = no fleet_power > 0'

    def empty(target):
        return 'NOR = { ' + ' '.join('has_country_flag = '+f+'@'+target for f in conflicts) + ' }'

    def equivalent(target):
        return 'fleet_power > 0 relative_power = { who = '+target+' category = fleet value = equivalent }'

    def eligible(ethic, opposite, target, initial):
        return f"""NOR = {{ is_same_value = {initial} is_same_value = {target} }}
                    sh_028_active = yes is_at_war = no
                    {omit}
                    OR = {{ has_ethic = ethic_{ethic} is_fanatic_{ethic} = yes }}
                    NOR = {{ has_ethic = ethic_{opposite} is_fanatic_{opposite} = yes }}
                    {equivalent(target)}
                    {empty(target)}"""

    def select(ethic, opposite):
        return f"""every_country = {{
                limit = {{ {eligible(ethic, opposite, 'root', 'from')} }}
                if = {{
                    limit = {{ NOT = {{ exists = event_target:sh228_{ethic} }} }}
                    save_event_target_as = sh228_{ethic}
                }}
            }}"""

    def both(body):
        return '\n                '.join('event_target:sh228_'+role+' = { '+body+' }'
                                         for role in actors)

    # Enter the peer's scope from each actor, matching the production PREV.
    live = 'root = { sh200_contest = { DAYS = 0 } }'
    reject = 'NOT = { '+live+' }'
    clean = both(empty('root')+' '+reject)
    seed = both(' '.join('set_timed_country_flag = { flag = '+f+'@root days = 3 }' for f in flags))
    remove = both(' '.join('remove_country_flag = '+f+'@root' for f in flags))
    # Read the two exact flags back using the production dynamic scope.
    ready = both(equivalent('root')+' root = { prev = { '+' '.join(
        'has_country_flag = '+f+'@prev timed_flag_days_left = { flag = '+f+'@prev value > 0 } '
        'timed_flag_days_left = { flag = '+f+'@prev value < 4 }' for f in flags)+' } }')
    stale = both('NOT = { root = { sh200_contest = { DAYS = 4 } } }')

    return {
        'common/on_actions/sihai_scenario_persona.txt':
            'on_game_start_country = { events = { shpersona228.1 } }\n',
        'events/sihai_scenario_persona.txt': f"""namespace = shpersona228

country_event = {{
    id = shpersona228.1
    hide_window = yes
    is_triggered_only = yes
    trigger = {{ is_multiplayer = no is_ironman = no is_ai = no is_country_type = default }}
    immediate = {{
        log = "SIHAI228 PERSONA scheduled"
        country_event = {{ id = shpersona228.2 days = 17 }}
    }}
}}

country_event = {{
    id = shpersona228.2
    hide_window = yes
    is_triggered_only = yes
    trigger = {{ {session} }}
    immediate = {{
        every_country = {{
            limit = {{ {peer} NOT = {{ is_same_value = root }} }}
            if = {{
                limit = {{
                    NOT = {{ exists = event_target:sh228_persona_peer }}
                    any_country = {{ {eligible(*actors, 'prev', 'root')} }}
                    any_country = {{ {eligible(*reversed(actors), 'prev', 'root')} }}
                }}
                save_event_target_as = sh228_persona_peer
            }}
        }}
        if = {{
            limit = {{ exists = event_target:sh228_persona_peer }}
            event_target:sh228_persona_peer = {{
                country_event = {{ id = shpersona228.3 scopes = {{ from = root }} }}
            }}
        }}
        else = {{ log = "SIHAI228 PERSONA skip no_private_roster_or_peer" }}
    }}
}}

country_event = {{
    id = shpersona228.3
    hide_window = yes
    is_triggered_only = yes
    trigger = {{ {session} }}
    immediate = {{
        log = "SIHAI228 PERSONA begin gate=sh200_contest peer=[Root.GetName]"
        if = {{
            limit = {{
                exists = from NOT = {{ is_same_value = from }}
                {peer}
            }}
            {select(*actors)}
            {select(*reversed(actors))}
            if = {{
                limit = {{ NOT = {{ exists = event_target:sh228_militarist }} }}
                log = "SIHAI228 PERSONA skip no_clean_equal_militarist"
            }}
            else_if = {{
                limit = {{ NOT = {{ exists = event_target:sh228_pacifist }} }}
                log = "SIHAI228 PERSONA skip no_clean_equal_pacifist"
            }}
            else_if = {{
                limit = {{
                    event_target:sh228_militarist = {{ NOT = {{ is_same_value = event_target:sh228_pacifist }} }}
                    {clean}
                }}
                log = "SIHAI228 PERSONA step baseline both_reject"
                {seed}
                if = {{
                    limit = {{ {ready} }}
                    if = {{
                        limit = {{ event_target:sh228_militarist = {{ {live} }} }}
                        log = "SIHAI228 PERSONA step militarist_accept [event_target:sh228_militarist.GetName]"
                        save_event_target_as = sh228_mil_ok
                    }}
                    else = {{ log = "SIHAI228 PERSONA fail militarist_rejected" }}
                    if = {{
                        limit = {{ event_target:sh228_pacifist = {{ {reject} }} }}
                        log = "SIHAI228 PERSONA step pacifist_reject [event_target:sh228_pacifist.GetName]"
                        save_event_target_as = sh228_pac_ok
                    }}
                    else = {{ log = "SIHAI228 PERSONA fail pacifist_accepted" }}
                    if = {{
                        limit = {{ {stale} }}
                        log = "SIHAI228 PERSONA step insufficient_lifetime both_reject"
                        save_event_target_as = sh228_age_ok
                    }}
                    else = {{ log = "SIHAI228 PERSONA fail insufficient_lifetime" }}
                }}
                else = {{ log = "SIHAI228 PERSONA fail input_readback" }}
                {remove}
                if = {{
                    limit = {{ {clean} }}
                    log = "SIHAI228 PERSONA step cleanup both_reject"
                    if = {{
                        limit = {{
                            exists = event_target:sh228_mil_ok
                            exists = event_target:sh228_pac_ok
                            exists = event_target:sh228_age_ok
                        }}
                        log = "SIHAI228 PERSONA pass"
                    }}
                }}
                else = {{ log = "SIHAI228 PERSONA fail cleanup" }}
            }}
            else = {{ log = "SIHAI228 PERSONA fail baseline" }}
        }}
        else = {{ log = "SIHAI228 PERSONA skip no_private_roster_or_peer" }}
        log = "SIHAI228 PERSONA end"
    }}
}}
"""}
