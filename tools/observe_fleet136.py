"""Trace a single AI's actual losses, deliveries and battle entries in an observer copy.

All object marks last 190 days. The closing event is due on day 180 and the
galaxy cannot start another case for 390 days. Even a mark made on the last
day of the owner's eligibility therefore expires before the next sample.
No fleet order, saved event target, recurring pulse or player-facing effect.
"""

import re
from pathlib import Path

from prepare_dpe46 import block, masked, need

_HULLS = ('corvette', 'frigate', 'destroyer', 'cruiser', 'battleship', 'titan')


_HOOKS = """on_ship_destroyed_victim = { events = { sihaiobserve136.1 } }
on_ship_built = { events = { sihaiobserve136.2 } }
on_ship_enter_fleet = { events = { sihaiobserve136.3 } }
on_fleet_combat_joined_attacker = { events = { sihaiobserve136.4 } }
on_fleet_combat_joined_defender = { events = { sihaiobserve136.4 } }
on_country_destroyed = { events = { sihaiobserve136.6 } }
on_new_country_selected = { events = { sihaiobserve136.6 } }
"""


_EVENTS = """namespace = sihaiobserve136

# As in sihaiwater.280, ROOT is the victim and FROMFROM the lost ship.
# Require a second, distinct national hull in the very same fleet.
country_event = {
    id = sihaiobserve136.1
    hide_window = yes
    is_triggered_only = yes
    trigger = {
        NOT = { has_global_flag = sh136_gap }
        sh_028_active = yes
        is_nomadic = no
        exists = from
        is_at_war_with = from
        exists = fromfrom
        fromfrom = {
            sh_warship = yes
            sh_refit28_own = { COUNTRY = root }
            fleet = {
                any_owned_ship = {
                    NOT = { is_same_value = fromfrom }
                    sh_warship = yes
                    sh_refit28_own = { COUNTRY = root }
                }
            }
        }
    }
    immediate = {
        if = {
            limit = { NOT = { has_global_flag = sh136_gap } exists = fromfrom.fleet }
            set_timed_global_flag = { flag = sh136_gap days = 390 }
            set_timed_global_flag = { flag = sh136_live days = 190 }
            set_timed_global_flag = { flag = sh136_for@root days = 190 }
            set_timed_country_flag = { flag = sh136_origin@fromfrom.fleet days = 190 }
            fromfrom.fleet = { set_timed_fleet_flag = { flag = sh136_origin@root days = 190 } }
            # remember class
            log = "SIHAI136 FLEET open"
            country_event = { id = sihaiobserve136.5 days = 180 }
        }
    }
}

# ROOT is a ship. A completion is observable even if its order predated the loss.
ship_event = {
    id = sihaiobserve136.2
    hide_window = yes
    is_triggered_only = yes
    trigger = {
        has_global_flag = sh136_live
        NOT = { has_global_flag = sh136_done }
        exists = owner
        has_global_flag = sh136_for@root.owner
        owner = { NOT = { has_country_flag = sh136_built } sh_028_active = yes }
        sh_warship = yes
        sh_refit28_own = { COUNTRY = root.owner }
    }
    immediate = {
        if = {
            limit = {
                exists = owner
                exists = fleet
                owner = { NOT = { has_country_flag = sh136_built } }
            }
            set_timed_ship_flag = { flag = sh136_hull@root.owner days = 190 }
            owner = {
                set_timed_country_flag = { flag = sh136_hull@root days = 190 }
                set_timed_country_flag = { flag = sh136_built days = 190 }
                log = "SIHAI136 FLEET built"
                # compare class
                # Some ships are assigned before the completion callback.
                if = {
                    limit = {
                        has_country_flag = sh136_origin@root.fleet
                        root.fleet = { has_fleet_flag = sh136_origin@root.owner }
                    }
                    set_timed_country_flag = { flag = sh136_joined days = 190 }
                    log = "SIHAI136 FLEET joined"
                }
            }
        }
    }
}

# ROOT is the receiving fleet, FROM the ship, including transfers and merges.
fleet_event = {
    id = sihaiobserve136.3
    hide_window = yes
    is_triggered_only = yes
    trigger = {
        has_global_flag = sh136_live
        NOT = { has_global_flag = sh136_done }
        exists = owner
        has_global_flag = sh136_for@root.owner
        has_fleet_flag = sh136_origin@root.owner
        exists = from
        owner = {
            has_country_flag = sh136_built
            NOT = { has_country_flag = sh136_joined }
            has_country_flag = sh136_origin@root
            has_country_flag = sh136_hull@from
            sh_028_active = yes
        }
        sh_refit28_national = { COUNTRY = root.owner }
        from = {
            has_ship_flag = sh136_hull@root.owner
            sh_refit28_own = { COUNTRY = root.owner }
            fleet = { is_same_value = root }
        }
    }
    immediate = {
        owner = {
            set_timed_country_flag = { flag = sh136_joined days = 190 }
            log = "SIHAI136 FLEET joined"
        }
    }
}

# Both combat hooks put the joining fleet in ROOT. A battle in another
# national fleet counts for the marked ship only, never for the original fleet.
fleet_event = {
    id = sihaiobserve136.4
    hide_window = yes
    is_triggered_only = yes
    trigger = {
        has_global_flag = sh136_live
        NOT = { has_global_flag = sh136_done }
        exists = owner
        has_global_flag = sh136_for@root.owner
        owner = {
            has_country_flag = sh136_built
            NOT = { has_country_flag = sh136_fought_origin }
            sh_028_active = yes
        }
        sh_refit28_national = { COUNTRY = root.owner }
        any_owned_ship = {
            has_ship_flag = sh136_hull@root.owner
            root.owner = { has_country_flag = sh136_hull@prev }
            sh_refit28_own = { COUNTRY = root.owner }
            fleet = { is_same_value = root }
        }
    }
    immediate = {
        owner = {
            if = {
                limit = {
                    NOT = { has_country_flag = sh136_joined }
                    has_country_flag = sh136_origin@root
                    root = { has_fleet_flag = sh136_origin@root.owner }
                }
                set_timed_country_flag = { flag = sh136_joined days = 190 }
                log = "SIHAI136 FLEET joined"
            }
            if = {
                limit = { NOT = { has_country_flag = sh136_fought } }
                set_timed_country_flag = { flag = sh136_fought days = 190 }
                log = "SIHAI136 FLEET fought"
            }
            if = {
                limit = {
                    has_country_flag = sh136_origin@root
                    root = { has_fleet_flag = sh136_origin@root.owner }
                }
                set_timed_country_flag = { flag = sh136_fought_origin days = 190 }
                log = "SIHAI136 FLEET together"
            }
        }
    }
}

# Close only from the original country. Object identity must still agree in
# both directions. Seeing no eligible launch by day 180 is a valid observation.
country_event = {
    id = sihaiobserve136.5
    hide_window = yes
    is_triggered_only = yes
    trigger = {
        has_global_flag = sh136_live
        has_global_flag = sh136_for@root
        NOT = { has_global_flag = sh136_done }
    }
    immediate = {
        set_timed_global_flag = { flag = sh136_done days = 190 }
        if = {
            limit = {
                sh_028_active = yes
                any_owned_fleet = {
                    has_fleet_flag = sh136_origin@root
                    root = { has_country_flag = sh136_origin@prev }
                    sh_refit28_national = { COUNTRY = root }
                    num_ships > 0
                }
                OR = {
                    NOT = { has_country_flag = sh136_built }
                    any_owned_ship = {
                        has_ship_flag = sh136_hull@root
                        root = { has_country_flag = sh136_hull@prev }
                        sh_refit28_own = { COUNTRY = root }
                    }
                }
            }
            if = {
                limit = {
                    has_country_flag = sh136_built
                    NOT = { has_country_flag = sh136_joined }
                    any_owned_fleet = {
                        has_fleet_flag = sh136_origin@root
                        root = { has_country_flag = sh136_origin@prev }
                        any_owned_ship = {
                            has_ship_flag = sh136_hull@root
                            root = { has_country_flag = sh136_hull@prev }
                            sh_refit28_own = { COUNTRY = root }
                        }
                    }
                }
                set_timed_country_flag = { flag = sh136_joined days = 190 }
                log = "SIHAI136 FLEET joined"
            }
        }
        else = { log = "SIHAI136 FLEET invalid" }
        log = "SIHAI136 FLEET close"
    }
}

# Loss of the country could cancel its delayed callback. A player taking
# control also ends the sample. A later return to AI cannot revive it.
country_event = {
    id = sihaiobserve136.6
    hide_window = yes
    is_triggered_only = yes
    trigger = {
        has_global_flag = sh136_live
        has_global_flag = sh136_for@root
        NOT = { has_global_flag = sh136_done }
    }
    immediate = {
        set_timed_global_flag = { flag = sh136_done days = 190 }
        log = "SIHAI136 FLEET invalid"
        log = "SIHAI136 FLEET close"
    }
}
"""


def trace_fleet136(mod: Path):
    """Require an already instrumented observer roster. Never rewrite the player mod."""
    start = mod / 'events/sihai_start.txt'
    cast = mod / 'events/sihai_cast80.txt'
    hooks = mod / 'common/on_actions/sihai_fleet136.txt'
    events = mod / 'events/sihai_fleet136.txt'
    need(start.is_file() and not start.is_symlink() and start.stat().st_nlink == 1 and
         'SIHAI85 ROSTER' in cast.read_text(encoding='utf-8-sig') and
         not hooks.exists() and not events.exists(), 'Require a fresh observer copy for fleet observations')
    arsenal = (mod / 'common/scripted_triggers/sihai_arsenal.txt').read_text(encoding='utf-8-sig')
    warship = masked(block(arsenal, 'sh_warship'))
    sizes = re.findall(r'\bis_ship_size\s*=\s*(\w+)', warship)
    need(sorted(sizes) == sorted(_HULLS), 'Recheck observer hull classes against sh_warship')
    data = start.read_bytes()
    need(b'SIHAI136 FLEET' not in data, 'Fleet observation already present')
    for marker in (b'log = "SIHAI START 1.1.0 single player"', b'log = "SIHAI NATIVE RESUME 1.1.0"'):
        need(data.count(marker) == 1, 'Review start and resume observations')
        data = data.replace(marker, marker + b'\n        log = "SIHAI136 FLEET ready"')
    # Track the first delivery regardless of class. Waiting for the right
    # class would bias the measurement toward apparently successful cases.
    remember = '\n            '.join(
        f'if = {{ limit = {{ fromfrom = {{ is_ship_size = {size} }} }} '
        f'set_timed_country_flag = {{ flag = sh136_size_{size} days = 190 }} }}'
        for size in _HULLS)
    matches = '\n                    '.join(
        f'AND = {{ has_country_flag = sh136_size_{size} root = {{ is_ship_size = {size} }} }}'
        for size in _HULLS)
    compare = ('if = { limit = { OR = {\n                    '+matches+
               '\n                } } log = "SIHAI136 FLEET sameclass" }')
    script = _EVENTS.replace('# remember class',remember).replace('# compare class',compare)
    for target, content in ((events, script), (hooks, _HOOKS)):
        with target.open('x', encoding='utf-8') as stream:
            stream.write(content)
    start.write_bytes(data)
