"""Private new-game probe of sh200_contest, not a fleet order or an intel grant.

ROOT is the initial single-player empire. Two real AI countries must already
match its fleet bracket. Only the parity report and repeated claim are seeded,
synchronously and only on empty pairs. No diplomacy, action, budget, mandate,
or other event runs between applying the inputs and verifying their removal.
"""


def scripts() -> dict[str, str]:
    flags = ('sh_parity', 'sh_repeated_claim')
    conflicts = flags + ('sh_incoming_claim', 'sh_outmatched', 'sh_defend',
                         'sh_hurt28_relief', 'sh_aid28_proven')
    empty = 'NOR = { ' + ' '.join('has_country_flag = '+f+'@root' for f in conflicts) + ' }'
    equivalent = 'fleet_power > 0 relative_power = { who = root category = fleet value = equivalent }'
    actors = ('militarist', 'pacifist')

    def select(ethic, opposite):
        return f"""every_country = {{
                limit = {{
                    NOT = {{ exists = event_target:sh228_{ethic} }}
                    NOT = {{ is_same_value = root }}
                    sh_028_active = yes is_at_war = no
                    NOR = {{ has_country_flag = sh220_funded has_country_flag = sh220_base
                            has_country_flag = sh222_alarm has_country_flag = sh222_reviewed }}
                    OR = {{ has_ethic = ethic_{ethic} is_fanatic_{ethic} = yes }}
                    NOR = {{ has_ethic = ethic_{opposite} is_fanatic_{opposite} = yes }}
                    {equivalent}
                    {empty}
                }}
                save_event_target_as = sh228_{ethic}
            }}"""

    def both(body):
        return '\n                '.join('event_target:sh228_'+role+' = { '+body+' }'
                                         for role in actors)

    # Enter the peer's scope from each actor, matching the production PREV.
    live = 'root = { sh200_contest = { DAYS = 0 } }'
    reject = 'NOT = { '+live+' }'
    clean = both(empty+' '+reject)
    seed = both(' '.join('set_timed_country_flag = { flag = '+f+'@root days = 3 }' for f in flags))
    remove = both(' '.join('remove_country_flag = '+f+'@root' for f in flags))
    # Read the two exact flags back using the production dynamic scope.
    ready = both(equivalent+' root = { prev = { '+' '.join(
        'timed_flag_days_left = { flag = '+f+'@prev value > 0 }' for f in flags)+' } }')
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
    trigger = {{ is_multiplayer = no is_ironman = no years_passed < 1 }}
    immediate = {{
        log = "SIHAI228 PERSONA begin gate=sh200_contest peer=[Root.GetName]"
        if = {{
            limit = {{
                any_country = {{
                    OR = {{ has_country_flag = sh_seen85_tzynn has_country_flag = sh_seen85_glebsig }}
                }}
                is_country_type = default is_at_war = no fleet_power > 0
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
