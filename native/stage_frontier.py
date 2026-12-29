"""One session, no saved credentials. A slot belongs to one proposal forever."""
from prepare_dpe46 import read, need

SLOTS = "0123456789abcdefghijklmnopqrstuv"
START = 'events/sihai_start.txt'
PLAN = 'events/sihai_plan.txt'
BRIDGE = 'common/scripted_effects/sihai_bridge.txt'
CLEAR = 'common/scripted_effects/sihai_survey.txt'


ARMS = ('control','once','claim-control','claim-once','survey-control','survey-once')

# Observe the chosen fleet's neighbourhood once, while the proposal is
# made. Only this observer and this unused slot can give a star a bonus.
# Ship availability, the candidate list and travel costs still come from
# the normal scheduler. Never query unsurveyed yields or other empires.
SURVEY_VIEW = """
sh241_place = {
    if = {
        limit = {
            sh234_unknown = yes
            event_target:sh234_chosen = { can_access_system = prev }
        }
        set_timed_star_flag = { flag = shlo$PAIR$ days = 360 }
        if = {
            limit = { count_neighbor_system = { count >= 2 limit = { is_owned_by = root } } }
            set_timed_star_flag = { flag = shlg$PAIR$ days = 360 }
        }
        if = {
            limit = {
                any_neighbor_system = {
                    is_in_sensor_range_of_country = root
                    NOT = { is_owned_by = root }
                }
            }
            set_timed_star_flag = { flag = shlx$PAIR$ days = 360 }
        }
    }
}
sh241_sample = {
    if = {
        limit = { OR = { is_pacifist = yes is_xenophobe = yes } }
        set_timed_country_flag = { flag = shps$PAIR$ days = 360 }
    }
    if = {
        limit = { OR = { sh229_tool_post = yes is_militarist = yes } }
        set_timed_country_flag = { flag = shpe$PAIR$ days = 360 }
    }
    if = {
        limit = { has_country_flag = sh_recent_defeat }
        set_timed_country_flag = { flag = shpd$PAIR$ days = 360 }
    }
    event_target:sh234_chosen = {
        solar_system = {
            sh241_place = { PAIR = $PAIR$ }
            every_neighbor_system = {
                limit = { has_hyperlane_to = prev is_in_sensor_range_of_country = root }
                sh241_place = { PAIR = $PAIR$ }
            }
        }
    }
    if = {
        limit = { event_target:sh234_prospect = { has_star_flag = shlo$PAIR$ } }
        set_timed_country_flag = { flag = shlo$PAIR$ days = 360 }
    }
}
"""


def survey_overlay(start, clear, load, run, arm):
    start_bid = "set_timed_country_flag = { flag = sh234_search days = 360 }"
    stop_bid = "    remove_country_flag = sh234_search"
    need(clear.count(start_bid) == clear.count(stop_bid) == 1 and
         clear.count("save_global_event_target_as = sh234_fleet@root") == 1 and
         clear.count("save_global_event_target_as = sh234_site@root") == 1,
         "Expected one scientist and system binding")
    entries, revoke = [], []
    # A legacy (fixed 75%) reader must not consume the new shortlist.
    label = 'shut' if arm.endswith('once') else 'shuc'
    for i, letter in enumerate(SLOTS):
        tag = label + letter + '_' + run
        need(len(tag) == 22 and tag not in clear, 'Unexpected survey key')
        suffix = tag[4:]
        revoke.append(f'    remove_country_flag = {tag}')
        entries.append(rf"""
                {'if' if i == 0 else 'else_if'} = {{
                    limit = {{ NOT = {{ has_global_flag = sh233_used_{letter} }} }}
                    set_global_flag = sh233_used_{letter}
                    set_timed_country_flag = {{ flag = {tag} days = 360 }}
                    event_target:sh234_chosen = {{ set_timed_fleet_flag = {{ flag = {tag} days = 360 }} }}
                    event_target:sh234_prospect = {{ set_timed_star_flag = {{ flag = {tag} days = 360 }} }}
                    sh241_sample = {{ PAIR = {suffix} }}
                    if = {{
                        limit = {{
                            has_country_flag = {tag}
                            has_country_flag = shlo{suffix}
                            event_target:sh234_fleet@root = {{ has_fleet_flag = {tag} }}
                            event_target:sh234_site@root = {{ has_star_flag = {tag} }}
                        }}
                        log = "SIHAI237 PAIR {run} {letter} \\[Root.GetName] / \\[event_target:sh234_prospect.GetName]"
                    }}
                    else = {{
                        remove_country_flag = {tag}
                        log = "SIHAI237 UNPAIRED {run} {letter}"
                    }}
                }}""")
    # The common cancellation path revokes the actor. Old fleet and star
    # tags and evidence expire on their own. No proposal reuses the old bit.
    removal = '\n'.join(revoke)
    bind = """
            if = {
                limit = {
                    has_global_flag = sh233_trial is_multiplayer = no is_ironman = no
                    is_ai = yes is_country_type = default is_same_value = root
                    is_at_war = no has_country_flag = sh_stellar79
                    exists = event_target:sh234_fleet@root exists = event_target:sh234_site@root
                }""" + ''.join(entries) + """
                else_if = {
                    limit = { NOT = { has_global_flag = sh233_full } }
                    set_global_flag = sh233_full
                    log = "SIHAI237 FULL"
                }
            }"""
    start = start.replace(load, load + '\n        remove_global_flag = sh233_trial'
                          '\n        every_country = {\n' + removal + '\n        }')
    clear = clear.replace(stop_bid, stop_bid + '\n' + removal).replace(start_bid, start_bid + bind)
    return {START:start, CLEAR:clear + '\n' + SURVEY_VIEW}


def overlay(mod, start, run, arm):
    need(arm in ARMS and len(run) == 16
         and run.isdecimal(), 'Frontier trial parameters')
    claim = arm.startswith('claim-')
    need('SIHAI232 RULE' not in read(mod, 'common/game_rules/00_rules.txt'),
         'Do not combine site selection with a game-rule experiment')
    begin = 'log = "SIHAI START 1.1.0 single player"'
    load = 'log = "SIHAI NATIVE RESUME 1.1.0"'
    need(start.count(begin) == start.count(load) == 1 and 'sh233_' not in start,
         'Expected a fresh single-player trial')
    plan, clear = read(mod, PLAN), read(mod, CLEAR)
    select = 'log = "SIHAI232 SELECT '
    anchor = '    remove_country_flag = sh232_selected'
    need(plan.count(select) == clear.count(anchor) == 1 and
         'sh233_' not in plan+clear and 'sh232_candidate = yes' in plan and
         'set_timed_country_flag = { flag = sh232_selected days = 359 }' in plan,
         'Expected one national selection and one common cancellation path')
    start = start.replace(begin, begin + f"""
        if = {{
            limit = {{ is_multiplayer = no is_ironman = no NOT = {{ has_global_flag = sh233_started }} }}
            set_global_flag = sh233_started
            set_timed_global_flag = {{ flag = sh233_trial days = 18000 }}
            log = "SIHAI233 RUN {run} {arm}"
        }}""")
    # C++ accepts a short tag only if present on the same country AND
    # one of the systems still offered to its fleet. Do not trust display
    # names or parse the game's undocumented dynamic flag suffix.
    if arm.startswith('survey-'):
        return survey_overlay(start,clear,load,run,arm)
    entries, revoke = [], []
    label = ('shx' if claim else 'shf')+('t' if arm.endswith('once') else 'c')
    for i, letter in enumerate(SLOTS):
        tag = label + letter + '_' + run
        need(len(tag) == 22, 'Short key length')
        peer = 'shxp'+letter+'_'+run
        bind = f'owner = {{ set_timed_country_flag = {{ flag = {peer} days = 90 }} }}' if claim else ''
        peer_read = f'owner = {{ has_country_flag = {peer} }}' if claim else ''
        entries.append(f"""
                        {'if' if i==0 else 'else_if'} = {{
                            limit = {{ NOT = {{ has_global_flag = sh233_used_{letter} }} }}
                            set_global_flag = sh233_used_{letter}
                            set_timed_star_flag = {{ flag = {tag} days = 90 }}
                            root = {{ set_timed_country_flag = {{ flag = {tag} days = 90 }} }}
                            {bind}
                            if = {{
                                limit = {{ has_star_flag = {tag} root = {{ has_country_flag = {tag} }} {peer_read} }}
                                log = "SIHAI233 SITE {run} {letter} [Root.sh_trace44_a] [Root.sh_trace44_b] [Root.sh_trace44_c] [Root.sh_trace44_d] / [Root.GetName] / [This.GetName]"
                            }}
                            else = {{ log = "SIHAI233 UNPAIRED {letter}" }}
                        }}""")
        revoke.append(f"    remove_country_flag = {tag}")
    removal = '\n'.join(revoke)
    # A slot is never recycled. Orphan star tags cannot authorize anyone
    # and expire on their own. No global search except at single-player load.
    clear = clear.replace(anchor, anchor + '\n' + removal)
    start = start.replace(load, load + '\n        remove_global_flag = sh233_trial'
                          '\n        every_country = {\n' + removal + '\n        }')
    if claim:
        bridge = read(mod, BRIDGE)
        guide = 'set_timed_country_flag = { flag = sh_site63_guide_claim days = 359 }'
        need(bridge.count(guide)==1 and 'sh_claim70_peer@prev' in bridge, 'Review peer acceptance')
        # No global target search and no effect on a human owner. Pair
        # only a visible candidate of the peer actually approved in .7110.
        attach = """
                if = {
                    limit = {
                        has_global_flag = sh233_trial
                        is_ai = yes is_country_type = default is_same_value = root
                        is_at_war = no has_country_flag = sh_stellar79
                        exists = event_target:sh230_claim exists = event_target:sh229_peer
                        event_target:sh230_claim = {
                            sh229_site_claim = yes
                            owner = {
                                is_ai = yes has_communications = root
                                root = { has_country_flag = sh_claim70_peer@prev }
                            }
                        }
                    }
                    event_target:sh230_claim = {""" + ''.join(entries) + """
                        else = { log = "SIHAI233 FULL" }
                    }
                }"""
        # This effect contains macros and needs literal log substitutions.
        attach = attach.replace('[', chr(92)*2+'[')
        return {START:start, BRIDGE:bridge.replace(guide,guide+attach), CLEAR:clear}
    end = plan.index('\n', plan.index(select))
    plan = plan[:end] + """
                    if = {
                        limit = {
                            has_global_flag = sh233_trial
                            root = { is_ai = yes is_country_type = default has_country_flag = sh_stellar79 }
                        }""" + ''.join(entries) + """
                        else = { log = "SIHAI233 FULL" }
                    }""" + plan[end:]
    return {START: start, PLAN: plan, CLEAR: clear}
