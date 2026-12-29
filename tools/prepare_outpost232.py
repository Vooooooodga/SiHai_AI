"""Instrument a private observer copy of the 4.6.2 collection.

The stock rule is a permission check. It can run for a preview or an order
recheck. A hit does not identify the original favourite, a ship or a payment.
Keep the observer arm permissive. Only an explicit treatment may defer one
named alternative, without creating a station, giving orders or editing costs.
"""
from pathlib import Path

from prepare_dpe46 import block, compact, need, read
from prepare_owners80 import spans


RULES = 'common/game_rules/00_rules.txt'
RULE = 'can_build_starbase_around'
BRIDGE = 'common/scripted_effects/sihai_bridge.txt'
EFFECTS = 'common/scripted_effects/sihai_survey.txt'
TRIGGERS = 'common/scripted_triggers/sihai_survey.txt'
ARM = 'set_timed_country_flag = { flag = sh232_live days = 90 }'

# Choose once at acceptance. Both arms use the same local traversal without
# drawing an extra random number. Do not switch targets when either changes.
PAIR = """
sh232_probe_pair = {
    if = {
        limit = {
            is_multiplayer = no is_ironman = no is_ai = yes is_country_type = default
            has_country_flag = sh232_live
            exists = event_target:sh232_site@root
            NOT = { exists = event_target:sh232_other@root }
        }
        event_target:sh232_site@root = {
            every_neighbor_system = {
                limit = { sh232_probe_base = yes }
                every_neighbor_system = {
                    if = {
                        limit = {
                            NOT = { exists = event_target:sh232_other@root }
                            sh232_probe_plain = yes
                        }
                        save_global_event_target_as = sh232_other@root
                        set_timed_star_flag = { flag = sh232_probe@root days = 35 }
                    }
                }
            }
        }
    }
}
"""

CLEAR = """
    if = {
        limit = { exists = event_target:sh232_other@this }
        event_target:sh232_other@this = {
            if = {
                limit = { has_star_flag = sh232_probe@prev }
                remove_star_flag = sh232_probe@prev
            }
        }
        clear_global_event_target = sh232_other@this
    }"""

CHECKS = """
# ROOT = deciding country. Both openings must still share a controlled base.
sh232_probe_base = {
    is_owned_by = root
    exists = starbase
    starbase = { is_controlled_by = root }
}
sh232_probe_plain = {
    NOT = { is_same_value = event_target:sh232_site@root }
    sh_chart28_open = yes
    is_surveyed = { who = root status = yes }
    exists = star
    star = { is_primary_star = yes NOT = { exists = orbital_defence } }
    is_bottleneck_system = no
    NOR = {
        has_star_flag = sh232_target@root
        has_star_flag = sh_chart28_mine@root
        has_star_flag = nomad_settling_in_progress
        has_star_flag = precursor_system
        has_star_flag = enclave
        has_star_flag = guardian
        has_star_flag = hostile_system
        exists = starbase
        exists = astral_rift
        any_fleet_in_system = { is_in_sensor_range_of_country = root is_ship_class = shipclass_constructor }
        any_bypass_in_system = { always = yes }
        any_system_megastructure = { always = yes }
        any_system_planet = {
            OR = {
                is_colony = yes is_colonizable = yes has_anomaly = yes
                exists = archaeological_site has_orbital_station = yes
            }
        }
    }
}

# Never veto work in progress. Require a single ordinary, idle constructor
# under this country's ownership AND control. Any other constructor, lease
# or queued construction signal causes the original rule to stand.
sh232_probe_open = {
    has_country_flag = sh230_advance
    NOT = { has_country_flag = sh230_caution }
    sh232_ready = yes
    is_at_war = no is_nomadic = no is_subject = no
    sh_project_safe = yes
    sh_orbit_room = yes
    has_resource = { type = alloys amount >= 200 }
    NOT = { sh_risk46 = { MONTHS = 12 } }
    from.solar_system = {
        has_star_flag = sh232_probe@root
        sh232_probe_plain = yes
        any_neighbor_system = {
            sh232_probe_base = yes
            has_hyperlane_to = event_target:sh232_site@root
        }
    }
    event_target:sh232_site@root = {
        has_star_flag = sh232_target@root
        NOR = {
            has_star_flag = nomad_settling_in_progress
            any_fleet_in_system = { is_in_sensor_range_of_country = root is_ship_class = shipclass_constructor }
        }
        exists = star
        star = { is_primary_star = yes NOT = { exists = orbital_defence } }
    }
    count_owned_fleet = { count = 1 limit = { is_ship_class = shipclass_constructor } }
    count_controlled_fleet = { count = 1 limit = { is_ship_class = shipclass_constructor } }
    any_owned_fleet = {
        is_ship_class = shipclass_constructor
        is_ship_size = constructor
        is_controlled_by = root
        is_leased = no
        is_disabled = no is_in_combat = no is_fleet_idle = yes
        is_mobile = yes is_system_locked = no
        exists = solar_system
        solar_system = { is_owned_by = root }
        NOR = {
            has_fleet_order = build_orbital_station_order
            has_fleet_order = build_space_station_order
            has_fleet_order = build_megastructure_fleet_order
            is_constructing = starbase
            is_constructing = mining_station
            is_constructing = research_station
            is_constructing = observation_post
            is_constructing = megastructure
        }
    }
}
"""


def gate(arm):
    need(arm in ('observe', 'control', 'treatment'), 'Unknown outpost experiment arm')

    def receipt(kind):
        ticket = ' '.join('[Root.sh_trace44_'+k+']' for k in 'abcd')
        return ('OR = { log = "SIHAI232 RULE '+kind+' '+ticket+
                ' / [Root.GetName] / [From.Solar_System.GetName]" always = yes }')

    verdict = receipt('defer')+'\n                    always = no' if arm == 'treatment' else receipt('eligible')
    return """
    hidden_trigger = {
        if = {
            limit = {
                has_country_flag = sh232_live
                is_same_value = root
                is_ai = yes is_country_type = default is_multiplayer = no is_ironman = no
                sh232_ticket = yes
                exists = from
                from = {
                    is_scope_type = planet is_primary_star = yes exists = solar_system
                    is_in_sensor_range_of_country = root is_surveyed = { who = root status = yes }
                    NOT = { exists = orbital_defence }
                    solar_system = {
                        has_owner = no
                        NOT = { has_star_flag = nomad_settling_in_progress }
                    }
                }
                exists = event_target:sh232_site@root
            }
            if = {
                limit = {
                    from.solar_system = {
                        is_same_value = event_target:sh232_site@root
                        has_star_flag = sh232_target@root
                    }
                }
                """+receipt('target')+"""
            }
            else_if = {
                limit = {
                    exists = event_target:sh232_other@root
                    from.solar_system = {
                        is_same_value = event_target:sh232_other@root
                        has_star_flag = sh232_probe@root
                    }
                }
                """+receipt('alternate')+"""
                if = {
                    limit = { sh232_probe_open = yes }
                    """+verdict+"""
                }
            }
        }
    }
"""


def _transform(stock, rules, bridge, effects, tests, arm):
    extra = gate(arm)
    need(compact(stock) == 'can_build_starbase_around={exists=rootcustom_tooltip={'
         'fail_text=NOMAD_SETTLING_IN_PROGRESS_FAILfrom={NOT={solar_system={'
         'has_star_flag=nomad_settling_in_progress}}}}}', 'Review 4.6.2 starbase rule')
    need(block(rules, RULE) == stock and 'sh232_probe' not in rules+bridge+effects+tests,
         'Outpost rule changed or already instrumented')
    clear = block(effects, 'sh232_clear')
    need(bridge.count(ARM) == 1 and ARM in block(bridge, '^sh_bridge39_accept')
         and 'save_global_event_target_as = sh232_site@root' in bridge
         and 'sh232_candidate = yes' in block(tests, 'sh232_ready')
         and 'sh_settle_outpost_cost = yes' in block(tests, 'sh232_ready')
         and 'sh232_site@root' in block(tests, 'sh232_candidate')
         and 'clear_global_event_target = sh232_site@this' in clear, 'Review outpost ticket lifetime')
    changed = {
        RULES: rules.replace(stock, stock[:-1]+extra+'}', 1),
        BRIDGE: bridge.replace(ARM, ARM+'\n                sh232_probe_pair = yes', 1),
        EFFECTS: effects.replace(clear, clear[:-1]+CLEAR+'\n}', 1)+PAIR,
        TRIGGERS: tests+CHECKS,
    }
    for script in changed.values():
        list(spans(script))  # Validate all braces before the first write.
    return changed


def stage(mod, game, *, arm='observe'):
    """Call after observer_collection118.prepare, with its staged mod directory."""
    mod, game = Path(mod), Path(game)
    need(mod.name == 'sihai_collection_462' and not mod.is_symlink()
         and not mod.resolve().is_relative_to(game.resolve())
         and 'SIHAI85 ROSTER ' in read(mod, 'events/sihai_cast80.txt')
         and 'SIHAI147 OBS ready' in read(mod, 'events/sihai_start.txt'),
         'Require an isolated instrumented collection')
    providers = [p.name for p in sorted((mod/'common/game_rules').glob('*.txt'))
                 for k, _, _ in spans(read(mod, p.relative_to(mod))) if k == RULE]
    need(providers == ['00_rules.txt'], 'Review outpost rule providers')
    paths = (RULES, BRIDGE, EFFECTS, TRIGGERS)
    need(all((mod/p).stat().st_nlink == 1 for p in paths), 'Linked outpost experiment input')
    stock = block(read(game, RULES), RULE)
    changed = _transform(stock, *(read(mod, p) for p in paths), arm)
    for path, script in changed.items():
        (mod/path).write_text(script, encoding='utf-8')
