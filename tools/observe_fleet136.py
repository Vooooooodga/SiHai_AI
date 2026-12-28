"""Trace a single AI's actual losses, deliveries and battle entries in an observer copy.

Sample object marks last 190 days. The closing event is due on day 180 and the
galaxy cannot start another case for 390 days. Even a mark made on the last
day of the owner's eligibility therefore expires before the next sample.
Separate country/fleet links keep the loss origin through the delayed review.
No fleet order, saved event target, recurring pulse or player-facing effect.
"""

import re
from pathlib import Path

from prepare_dpe46 import block, compact, masked, need


def _family_tests(triggers: Path):
    """Use the refit taxonomy without reading a concurrent refit case's flags."""
    arsenal = (triggers / 'sihai_arsenal.txt').read_text(encoding='utf-8-sig')
    refit = (triggers / 'sihai_refit.txt').read_text(encoding='utf-8-sig')
    standard = masked(block(arsenal, 'sh_warship'))
    hull = masked(block(refit, 'sh_refit28_hull'))
    bio = masked(block(refit, 'sh_refit64_bio_hull'))
    direct = re.findall(r'\bis_ship_size\s*=\s*(\w+)', standard + hull + bio)
    growing = re.findall(r'\bsh_refit64_bio\s*=\s*\{\s*FAMILY\s*=\s*(\w+)\s*\}', bio)
    tests = {size: f'is_ship_size = {size}' for size in direct}
    tests.update({family: f'sh_refit64_bio = {{ FAMILY = {family} }}' for family in growing})
    # Separate ordinary, living and Cosmogenesis hulls even for similar names.
    # A grown living hull and a new stage-one hull share just their own family.
    # Anchor the definition at column zero to skip indented calls in this file.
    match = compact(block(refit, '^sh_refit64_match'))
    need(len(direct) == 14 and len(growing) == 4 and len(tests) == 18 and
         'sh_warship=yes' in compact(hull) and 'sh_refit64_bio_hull=yes' in compact(hull) and
         match.count('sh_refit64_lost_') == len(tests) and
         all(compact(f'AND = {{ {test} $COUNTRY$ = {{ has_country_flag = sh_refit64_lost_{key} }} }}')
             in match for key, test in tests.items()), 'Recheck observer families against refit triggers')
    return tests


_HOOKS = """on_ship_destroyed_victim = { events = { sihaiobserve136.1 sihaiobserve136.7 sihaiobserve136.11 } }
on_ship_built = { events = { sihaiobserve136.2 } }
on_ship_order = { events = { sihaiobserve136.8 sihaiobserve136.13 } }
on_ship_enter_fleet = { events = { sihaiobserve136.3 sihaiobserve136.10 } }
on_fleet_combat_joined_attacker = { events = { sihaiobserve136.4 } }
on_fleet_combat_joined_defender = { events = { sihaiobserve136.4 } }
on_country_destroyed = { events = { sihaiobserve136.6 } }
on_new_country_selected = { events = { sihaiobserve136.6 } }
"""


# Spending is an economic category, not the price of an order. The parent
# ships category also covers upkeep and civilian traffic. Don't difference
# parent and child categories or treat a zero as evidence of an empty queue.
_VALUES = """sh138_expenses = {
    base = 0
    complex_trigger_modifier = {
        trigger = resource_expenses_compare
        parameters = { resource = $GOOD$ category = $GROUP$ }
        mode = add
    }
}
sh138_yard_modules = {
    base = 0
    complex_trigger_modifier = {
        trigger = count_starbase_modules
        parameters = { type = shipyard include_being_constructed = no }
        mode = add
    }
}
"""


def _navy(stage):
    """Immediate country scope. An unavailable original fleet is never zero ships."""
    country = 'root.owner' if stage == 'build' else 'root'
    fields = {
        'a': 'value:sh_stock46|GOOD|alloys|',
        'f': 'value:sh_stock46|GOOD|food|',
        'sa': 'value:sh138_expenses|GOOD|alloys|GROUP|ships|',
        'sf': 'value:sh138_expenses|GOOD|food|GROUP|ships|',
        'ua': 'value:sh138_expenses|GOOD|alloys|GROUP|ship_upgrades|',
        'uf': 'value:sh138_expenses|GOOD|food|GROUP|ship_upgrades|',
        'cap': 'trigger:used_naval_capacity_integer',
        'yards': 'value:sh138_yard_modules',
        'n': '-1',
    }
    free = ' '.join(f'is_variable_set = sh138_{k}' for k in fields)
    assignments = '\n                '.join(
        f'set_variable = {{ which = sh138_{k} value = {value} }}' for k,value in fields.items())
    valid = '\n                        '.join(
        f'is_variable_set = sh138_{k} check_variable = {{ which = sh138_{k} value >= {(-1 if k=="n" else 0)} }}'
        for k in fields)
    clear = '\n                '.join(
        f'if = {{ limit = {{ is_variable_set = sh138_{k} }} clear_variable = sh138_{k} }}' for k in fields)
    row = ' '.join(f'{k}=[This.sh138_{k}]' for k in fields)
    origin = f"""
                        has_fleet_flag = sh136_sample_origin
                        has_fleet_flag = sh136_origin@{country}
                        owner = {{ has_country_flag = sh136_origin@prev }}
                        sh_refit28_national = {{ COUNTRY = {country} }}
                        is_designable = yes
                        num_ships > 0"""
    return f"""if = {{
                limit = {{
                    sh_028_active = yes
                    has_country_flag = sh136_sample_owner
                    has_global_flag = sh136_for@{country}
                    NOR = {{ {free} }}
                    # The country economy can be uninitialized, e.g. at game start.
                    OR = {{
                        resource_expenses_compare = {{ resource = energy value > 0 }}
                        resource_expenses_compare = {{ resource = minerals value > 0 }}
                        resource_expenses_compare = {{ resource = food value > 0 }}
                    }}
                }}
                {assignments}
                if = {{
                    limit = {{ count_owned_fleet = {{ count = 1 limit = {{ {origin} }} }} }}
                    every_owned_fleet = {{
                        limit = {{ {origin} }}
                        owner = {{ set_variable = {{ which = sh138_n value = prev.trigger:num_ships }} }}
                    }}
                }}
                if = {{
                    limit = {{
                        {valid}
                    }}
                    log = "SIHAI138 NAVY {stage} {row}"
                }}
                else = {{ log = "SIHAI138 NAVY {stage} unavailable" }}
                {clear}
            }}
            else = {{ log = "SIHAI138 NAVY {stage} unavailable" }}"""


# A merge order does not identify its destination or prove arrival. Observe
# only the tracked national hull and never label an already joined hull.
_MERGING = """if = {
                limit = {
                    has_global_flag = sh136_live
                    NOT = { has_global_flag = sh136_done }
                    has_ship_flag = sh136_sample_hull
                    NOT = { has_ship_flag = sh138_merging }
                    exists = owner
                    exists = fleet
                    has_global_flag = sh136_for@root.owner
                    has_ship_flag = sh136_hull@root.owner
                    owner = {
                        sh_028_active = yes
                        has_country_flag = sh136_sample_owner
                        has_country_flag = sh136_built
                        has_country_flag = sh136_hull@root
                        NOR = {
                            has_country_flag = sh136_joined
                            has_country_flag = sh136_lost
                            has_country_flag = sh136_origin@root.fleet
                        }
                    }
                    sh_refit28_own = { COUNTRY = root.owner }
                    fleet = {
                        NOT = { has_fleet_flag = sh136_sample_origin }
                        has_fleet_order = merge_fleet_order
                    }
                }
                set_timed_ship_flag = { flag = sh138_merging days = 190 }
                log = "SIHAI136 FLEET merging"
            }"""


def _end_record():
    """Read back country flags independently of which callback lines were logged."""
    marks = dict(built='sh136_built', same='sh139_same', joined='sh136_joined',
                 fought='sh136_fought', together='sh136_fought_origin', lost='sh136_lost',
                 later='sh139_later', returned='sh139_returned', sunk='sh139_sunk')
    checks = ' '.join(f'is_variable_set = sh139_end_{k}' for k in marks)
    readback = '\n            '.join(
        f'if = {{ limit = {{ has_country_flag = {flag} }} '
        f'set_variable = {{ which = sh139_end_{k} value = 1 }} }} '
        f'else = {{ set_variable = {{ which = sh139_end_{k} value = 0 }} }}'
        for k,flag in marks.items())
    row = ' '.join(f'{k}=[This.sh139_end_{k}]' for k in marks)
    cleanup = '\n            '.join(
        f'if = {{ limit = {{ is_variable_set = sh139_end_{k} }} clear_variable = sh139_end_{k} }}'
        for k in marks)
    return f"""if = {{
            limit = {{
                sh_028_active = yes
                has_country_flag = sh136_sample_owner
                has_global_flag = sh136_for@root
                NOR = {{ {checks} }}
            }}
            {readback}
            if = {{
                limit = {{ {checks} }}
                log = "SIHAI139 TRACK end {row}"
            }}
            else = {{ log = "SIHAI139 TRACK end unavailable" }}
            {cleanup}
        }}
        else = {{ log = "SIHAI139 TRACK end unavailable" }}"""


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
            sh_refit28_own = { COUNTRY = root }
            fleet = {
                is_designable = yes
                any_owned_ship = {
                    NOT = { is_same_value = fromfrom }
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
            # Constant sample marks are only for independent inspection.
            # Event matching still requires both directions of object identity.
            set_timed_country_flag = { flag = sh136_sample_owner days = 190 }
            set_timed_country_flag = { flag = sh136_origin@fromfrom.fleet days = 190 }
            fromfrom.fleet = {
                set_timed_fleet_flag = { flag = sh136_sample_origin days = 190 }
                set_timed_fleet_flag = { flag = sh136_origin@root days = 190 }
            }
            # remember class
            log = "SIHAI136 FLEET open"
            # navy loss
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
        owner = {
            sh_028_active = yes
            has_country_flag = sh136_sample_owner
            OR = {
                NOT = { has_country_flag = sh136_built }
                AND = {
                    NOR = {
                        has_country_flag = sh139_same
                        has_country_flag = sh139_later
                        has_country_flag = sh136_hull@root
                    }
                    OR = { # match later
                    }
                }
            }
        }
        sh_refit28_own = { COUNTRY = root.owner }
        sh_refit68_new_hull = yes
    }
    immediate = {
        if = {
            limit = {
                exists = owner
                exists = fleet
                owner = { NOT = { has_country_flag = sh136_built } }
            }
            set_timed_ship_flag = { flag = sh136_sample_hull days = 190 }
            set_timed_ship_flag = { flag = sh136_hull@root.owner days = 190 }
            owner = {
                set_timed_country_flag = { flag = sh136_hull@root days = 190 }
                set_timed_country_flag = { flag = sh136_built days = 190 }
                log = "SIHAI136 FLEET built"
                # navy build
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
            # observe merge
        }
        # Keep the original first delivery. Only sample a second hull if the
        # first was a different family, even if it was lost or joined already.
        else_if = {
            limit = {
                exists = owner
                exists = fleet
                NOT = { has_ship_flag = sh136_sample_hull }
                owner = {
                    has_country_flag = sh136_built
                    NOR = {
                        has_country_flag = sh139_same
                        has_country_flag = sh139_later
                        has_country_flag = sh136_hull@root
                    }
                    OR = { # match later
                    }
                }
            }
            set_timed_ship_flag = { flag = sh139_sample_hull days = 190 }
            set_timed_ship_flag = { flag = sh139_hull@root.owner days = 190 }
            owner = {
                set_timed_country_flag = { flag = sh139_hull@root days = 190 }
                set_timed_country_flag = { flag = sh139_later days = 190 }
                log = "SIHAI139 TRACK later"
                if = {
                    limit = {
                        has_country_flag = sh136_origin@root.fleet
                        root.fleet = {
                            has_fleet_flag = sh136_sample_origin
                            has_fleet_flag = sh136_origin@root.owner
                        }
                    }
                    set_timed_country_flag = { flag = sh139_returned days = 190 }
                    log = "SIHAI139 TRACK returned"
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
            NOT = { has_country_flag = sh136_lost }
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
            NOT = { has_country_flag = sh136_lost }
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
        set_timed_country_flag = { flag = sh136_sample_closed days = 190 }
        if = {
            limit = {
                sh_028_active = yes
                has_country_flag = sh136_sample_owner
                has_country_flag = sh136_sample_closed
                any_owned_fleet = {
                    has_fleet_flag = sh136_sample_origin
                    has_fleet_flag = sh136_origin@root
                    root = { has_country_flag = sh136_origin@prev }
                    sh_refit28_national = { COUNTRY = root }
                    num_ships > 0
                }
                OR = {
                    NOT = { has_country_flag = sh136_built }
                    has_country_flag = sh136_lost
                    any_owned_ship = {
                        has_ship_flag = sh136_sample_hull
                        has_ship_flag = sh136_hull@root
                        root = { has_country_flag = sh136_hull@prev }
                        sh_refit28_own = { COUNTRY = root }
                    }
                }
                OR = {
                    NOT = { has_country_flag = sh139_later }
                    has_country_flag = sh139_sunk
                    any_owned_ship = {
                        has_ship_flag = sh139_sample_hull
                        has_ship_flag = sh139_hull@root
                        root = { has_country_flag = sh139_hull@prev }
                        sh_refit28_own = { COUNTRY = root }
                    }
                }
            }
            # navy close
            if = {
                limit = {
                    has_country_flag = sh136_built
                    NOT = { has_country_flag = sh136_lost }
                    NOT = { has_country_flag = sh136_joined }
                    any_owned_fleet = {
                        has_fleet_flag = sh136_origin@root
                        has_fleet_flag = sh136_sample_origin
                        root = { has_country_flag = sh136_origin@prev }
                        any_owned_ship = {
                            has_ship_flag = sh136_sample_hull
                            has_ship_flag = sh136_hull@root
                            root = { has_country_flag = sh136_hull@prev }
                            sh_refit28_own = { COUNTRY = root }
                        }
                    }
                }
                set_timed_country_flag = { flag = sh136_joined days = 190 }
                log = "SIHAI136 FLEET joined"
            }
            if = {
                limit = {
                    has_country_flag = sh139_later
                    NOR = { has_country_flag = sh139_sunk has_country_flag = sh139_returned }
                    any_owned_fleet = {
                        has_fleet_flag = sh136_origin@root
                        has_fleet_flag = sh136_sample_origin
                        root = { has_country_flag = sh136_origin@prev }
                        sh_refit28_national = { COUNTRY = root }
                        any_owned_ship = {
                            has_ship_flag = sh139_sample_hull
                            has_ship_flag = sh139_hull@root
                            root = { has_country_flag = sh139_hull@prev }
                            sh_refit28_own = { COUNTRY = root }
                            fleet = { has_fleet_flag = sh136_sample_origin has_fleet_flag = sh136_origin@root }
                        }
                    }
                }
                set_timed_country_flag = { flag = sh139_returned days = 190 }
                log = "SIHAI139 TRACK returned"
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
        set_timed_country_flag = { flag = sh136_sample_closed days = 190 }
        log = "SIHAI136 FLEET invalid"
        log = "SIHAI136 FLEET close"
    }
}

# ROOT is the victim country again. Count the marked hull only, including
# later growth. No assumption about the assailant or why the ship was lost.
country_event = {
    id = sihaiobserve136.7
    hide_window = yes
    is_triggered_only = yes
    trigger = {
        has_global_flag = sh136_live
        NOT = { has_global_flag = sh136_done }
        has_global_flag = sh136_for@root
        has_country_flag = sh136_built
        NOT = { has_country_flag = sh136_lost }
        sh_028_active = yes
        exists = fromfrom
        has_country_flag = sh136_hull@fromfrom
        fromfrom = {
            has_ship_flag = sh136_hull@root
            sh_refit28_own = { COUNTRY = root }
        }
    }
    immediate = {
        set_timed_country_flag = { flag = sh136_lost days = 190 }
        log = "SIHAI136 FLEET lost"
    }
}

# ROOT is an existing ship starting an order. FROM is its country.
ship_event = {
    id = sihaiobserve136.8
    hide_window = yes
    is_triggered_only = yes
    trigger = {
        has_global_flag = sh136_live
        has_ship_flag = sh136_sample_hull
        NOT = { has_ship_flag = sh138_merging }
        exists = from
        exists = owner
        owner = { is_same_value = from }
    }
    immediate = {
        # observe merge
    }
}

# The later same-family hull enters the specific fleet tagged at open.
fleet_event = {
    id = sihaiobserve136.10
    hide_window = yes
    is_triggered_only = yes
    trigger = {
        has_global_flag = sh136_live
        NOT = { has_global_flag = sh136_done }
        has_fleet_flag = sh136_sample_origin
        exists = owner
        has_global_flag = sh136_for@root.owner
        has_fleet_flag = sh136_origin@root.owner
        exists = from
        owner = {
            sh_028_active = yes
            has_country_flag = sh136_sample_owner
            has_country_flag = sh139_later
            has_country_flag = sh136_origin@root
            has_country_flag = sh139_hull@from
            NOR = { has_country_flag = sh139_returned has_country_flag = sh139_sunk }
        }
        sh_refit28_national = { COUNTRY = root.owner }
        from = {
            has_ship_flag = sh139_sample_hull
            has_ship_flag = sh139_hull@root.owner
            sh_refit28_own = { COUNTRY = root.owner }
            fleet = { is_same_value = root }
        }
    }
    immediate = {
        owner = {
            set_timed_country_flag = { flag = sh139_returned days = 190 }
            log = "SIHAI139 TRACK returned"
        }
    }
}

# Independently confirm the later ship's destruction, never infer it from absence.
country_event = {
    id = sihaiobserve136.11
    hide_window = yes
    is_triggered_only = yes
    trigger = {
        has_global_flag = sh136_live
        NOT = { has_global_flag = sh136_done }
        has_global_flag = sh136_for@root
        has_country_flag = sh136_sample_owner
        has_country_flag = sh139_later
        NOT = { has_country_flag = sh139_sunk }
        sh_028_active = yes
        exists = fromfrom
        has_country_flag = sh139_hull@fromfrom
        fromfrom = {
            has_ship_flag = sh139_sample_hull
            has_ship_flag = sh139_hull@root
            sh_refit28_own = { COUNTRY = root }
        }
    }
    immediate = {
        set_timed_country_flag = { flag = sh139_sunk days = 190 }
        log = "SIHAI139 TRACK sunk"
    }
}
"""


_JOIN = """
# A fleet merge order does not expose its destination here. Only the
# separate roster check in .7158 can identify the receiving fleet.
ship_event = {
    id = sihaiobserve136.13
    hide_window = yes
    is_triggered_only = yes
    trigger = {
        exists = from
        has_ship_flag = sh156_new@from
        NOT = { has_ship_flag = sh156_observed@from }
        from = { has_country_flag = sh156_sent has_country_flag = sh156_new@root sh_028_active = yes }
        sh_refit28_own = { COUNTRY = from }
        fleet = { has_fleet_flag = sh156_launch@from has_fleet_order = merge_fleet_order }
    }
    immediate = {
        set_timed_ship_flag = { flag = sh156_observed@from days = 34 }
        log = "SIHAI156 JOIN order country=[From.GetName] hull=[Root.GetName]"
    }
}
"""


def _postwar(mod, families):
    """A 180-day loss sample cannot see a bid made 361 or 391 days after peace.

    Offer a separate sample, anchored to the actual choice and original fleet.
    Match the actual loss slot, never a name, another fleet or an earlier loss.
    Paired casualties may have different origins. For a single late loss,
    use the second casualty's fleet.
    Both exceptional slots mask the normal cursor until the next case.
    """
    path=mod/'events/sihai_refit.txt'
    text=path.read_text(encoding='utf-8-sig')
    mark='set_timed_country_flag = { flag = sh_refit64_typed days = 1280 }'
    selected='log = "SIHAI REFIT postwar replacement priority country=[Root.GetName]"'
    need(text.count(mark)==text.count(selected)==1 and 'sihaiobserve136.9' not in text
         and 'flag = sh_refit28_lock days = 560' in text and 'flag = sh_refit28_loss days = 720' in text
         and 'id = sihaiwater.282 days = 361' in text
         and 'id = sihaiwater.282 days = 30' in text, 'Review postwar sample lifetime')
    # Use the same bilateral origin as the player build. Never write a
    # second set of source flags or issue an action from this observer.
    need(text.count('sh156_record_source = { SLOT = ')==5 and 'sh156_original = yes' in text,
         'Review original fleet selection')
    origin='sh156_original = yes'
    remember='\n            '.join(
        f'if = {{ limit = {{ has_country_flag = sh_refit64_lost_{f} }} '
        f'set_timed_country_flag = {{ flag = sh136_size_{f} days = 190 }} }}' for f in families)
    text=text.replace(selected, selected+'\n                    country_event = { id = sihaiobserve136.9 }')
    path.write_text(text,encoding='utf-8')
    return f'''
country_event = {{
    id = sihaiobserve136.9
    hide_window = yes
    is_triggered_only = yes
    trigger = {{ sh_028_active = yes has_country_flag = sh_refit28_build }}
    immediate = {{
        if = {{
            limit = {{ has_global_flag = sh136_gap }}
            log = "SIHAI138 REFIT busy"
        }}
        else_if = {{
            limit = {{
                has_country_flag = sh_refit64_typed
                NOT = {{ has_country_flag = sh_refit141_pair }}
                count_owned_fleet = {{ count = 1 limit = {{ {origin} }} }}
            }}
            set_timed_global_flag = {{ flag = sh136_gap days = 390 }}
            set_timed_global_flag = {{ flag = sh136_live days = 190 }}
            set_timed_global_flag = {{ flag = sh136_for@root days = 190 }}
            set_timed_country_flag = {{ flag = sh136_sample_owner days = 190 }}
            set_timed_country_flag = {{ flag = sh138_sample_replacement days = 190 }}
            every_owned_fleet = {{
                limit = {{ {origin} }}
                set_timed_fleet_flag = {{ flag = sh136_sample_origin days = 190 }}
                set_timed_fleet_flag = {{ flag = sh136_origin@root days = 190 }}
                root = {{ set_timed_country_flag = {{ flag = sh136_origin@prev days = 190 }} }}
            }}
            {remember}
            log = "SIHAI136 FLEET refit"
            {_navy('choice')}
            country_event = {{ id = sihaiobserve136.5 days = 180 }}
        }}
        else = {{ log = "SIHAI138 REFIT no_origin" }}
    }}
}}
'''


def trace_fleet136(mod: Path):
    """Require an already instrumented observer roster. Never rewrite the player mod."""
    start = mod / 'events/sihai_start.txt'
    cast = mod / 'events/sihai_cast80.txt'
    hooks = mod / 'common/on_actions/sihai_fleet136.txt'
    events = mod / 'events/sihai_fleet136.txt'
    values = mod / 'common/script_values/sihai_fleet136.txt'
    need(start.is_file() and not start.is_symlink() and start.stat().st_nlink == 1 and
         'SIHAI85 ROSTER' in cast.read_text(encoding='utf-8-sig') and
         not hooks.exists() and not events.exists() and not values.exists(),
         'Require a fresh observer copy for fleet observations')
    families = _family_tests(mod / 'common/scripted_triggers')
    data = start.read_bytes()
    need(b'SIHAI136 FLEET' not in data, 'Fleet observation already present')
    for marker in (b'log = "SIHAI START 1.1.0 single player"', b'log = "SIHAI NATIVE RESUME 1.1.0"'):
        need(data.count(marker) == 1, 'Review start and resume observations')
        data = data.replace(marker, marker + b'\n        log = "SIHAI136 FLEET ready"\n        log = "SIHAI138 NAVY ready"\n        log = "SIHAI139 TRACK ready"')
    # Track the first delivery regardless of class. Waiting for the right
    # class alone would bias the measurement toward apparently successful cases.
    # Record the first later match separately when the first delivery differed.
    remember = '\n            '.join(
        f'if = {{ limit = {{ fromfrom = {{ {test} }} }} '
        f'set_timed_country_flag = {{ flag = sh136_size_{family} days = 190 }} }}'
        for family, test in families.items())
    matches = '\n                    '.join(
        f'AND = {{ has_country_flag = sh136_size_{family} root = {{ {test} }} }}'
        for family, test in families.items())
    compare = ('if = { limit = { OR = {\n                    '+matches+
               '\n                } } set_timed_country_flag = { flag = sh139_same days = 190 } '
               'log = "SIHAI136 FLEET sameclass" }')
    script = _EVENTS.replace('# remember class',remember).replace('# compare class',compare)
    need(script.count('# match later') == 2, 'Review second sample guards')
    script = script.replace('# match later','\n                    '+matches)
    for stage in ('loss', 'build', 'close'):
        marker = '# navy '+stage
        need(script.count(marker) == 1, 'Review navy sample placement '+stage)
        script = script.replace(marker, _navy(stage))
    need(script.count('# observe merge') == 2, 'Review merge-order observations')
    script = script.replace('# observe merge', _MERGING)
    script += _postwar(mod,families) + _JOIN
    # Read back the sampling mode on both ordinary and interrupted closes.
    # A missing replacement marker must not pass as a loss-window result.
    end='log = "SIHAI136 FLEET close"'
    need(script.count(end)==2,'Review both fleet observation exits')
    script=script.replace(end,_end_record()+'''
        if = {
            limit = { has_country_flag = sh138_sample_replacement }
            log = "SIHAI136 FLEET refit_close"
        }
        else = { log = "SIHAI136 FLEET close" }''')
    for target, content in ((events, script), (hooks, _HOOKS), (values, _VALUES)):
        with target.open('x', encoding='utf-8') as stream:
            stream.write(content)
    start.write_bytes(data)
