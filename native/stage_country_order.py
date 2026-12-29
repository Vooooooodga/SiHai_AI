"""Stage an observation or natural-order overlay for a fresh RC42 observer.

    python3 -B native/stage_country_order.py FRESH_OBSERVER --out NEW_OVERLAY

Only the overlay is created. It has the same relative paths as the observer.
No installation, game access, profile edits or native commands. Game log dates
and names are diagnostic only. An isolated daily slot links a probe to a
native country for reporting. It never selects a payer or conveys authority.
"""

import argparse
import json
from pathlib import Path
import secrets
import sys

# Use the same comment-aware script parser as the observer builder. Keep the
# tools directory read-only even when invoked without the -B option.
ROOT = Path(__file__).resolve().parents[1]
sys.dont_write_bytecode = True
sys.path.insert(0, str(ROOT / "tools"))
from prepare_dpe46 import block, compact, masked, need as require, read
from prepare_eed80 import event_spans
from observe_reserve166 import _gates, _terms, render_reserve
from prepare_market133 import MARKET, MATERIALS, NAVAL, RECEIPT, SHIP_BUY
from prepare_reserve166 import INPUTS, ROUTE, reserve_targets, _rules, push_weight, EARLY_FLOOR, NORMAL_FLOOR


MOD = Path("mod/sihai_collection_462")
START = "events/sihai_start.txt"
EVENTS = "events/sihai_reserve166.txt"
EFFECTS = "common/scripted_effects/sihai_reserve166.txt"

# Live motive, one-day copy, log label. No name or target from another
# country is ever copied into a permission. The core owns the long flags.
PURPOSES = (("sh166_response", "sh169_response", "response"),
            ("sh166_hidden", "sh169_hidden", "hidden"),
            ("sh166_expansion", "sh169_frontier", "frontier"))
TICKETS = tuple(short for _, short, _ in PURPOSES)
# Copy only the selected neighbour's controller and A/B generation. The live
# alert still checks the actual neighbour before a response can qualify.
PEER_STAMPS = (("sh169_peer1", "sh192_selected_ai", False),
               ("sh169_peer2", "sh192_selected_player", False),
               ("sh169_peer5", "sh192_selected_ai", True),
               ("sh169_peer6", "sh192_selected_player", True))
PEER_TICKETS = tuple(key for key, _, _ in PEER_STAMPS)
# Each key matches exactly one sh203_* release record. The mixed case
# requires BOTH live budgets. A food approval cannot pay for minerals.
# Only the country's own planner consumes this permission. It cannot
# authorize a specific design or provide a quote for fleet reinforcement.
SHIP_INPUTS = {
    "alloy": ("uses_standard_ship_sizes = yes", ("alloy",)),
    "mineral": ("uses_standard_ship_sizes = yes", ("mineral",)),
    "food": ("country_uses_bio_ships = yes uses_fauna_ship_sizes = no", ("food",)),
    "mixed": ("OR = { uses_fauna_ship_sizes = yes country_uses_bio_ships = yes }", ("food", "mineral")),
}
MATERIAL_TICKETS = tuple("sh212_" + kind for kind in SHIP_INPUTS)
ROUTINE_FLAGS = ("sh214_review", "sh214_ticket", *("sh214_mat_" + k for k in SHIP_INPUTS))
PERMISSION = ("sh_native_order1", *TICKETS, *PEER_TICKETS, *MATERIAL_TICKETS, *ROUTINE_FLAGS)
# A staging copy, not a process, owns this diagnostic ID. Substitute it
# only in the generated fragments, never across the input observer.
RUN_MARKER = "shrun_RUN_ID"
# Diagnostic only. The next day's inspection must not extend a live order,
# reuse yesterday's daily slot or depend on another approval today.
WITNESS = "shobs_RUN_ID"
SAMPLE_FLAGS = ("sh_native_probe1", "sh166_proof2", RUN_MARKER, "sh169_idle", *PERMISSION)
# STOP and a paid SAVE-to-PUSH transition revoke the sample. Keep the one-day limit
# until expiry so a new review cannot create a second sample that day.
# A paid release cannot sample inside the market. Both monthly and
# day-359 releases can collide with an earlier SAVE sample. These two-day
# flags carry a reason to review tomorrow, never a probe or permission.
DEFERRED = ("sh207_market", "sh207_monthly", "sh207_final")
SESSION_FLAGS = (*SAMPLE_FLAGS, "sh169_sampled", WITNESS, *DEFERRED)
SLOTS = tuple(f"{i:02d}" for i in range(1, 65))
OWNER_KEYS = tuple("sh169_slot"+slot for slot in SLOTS)


def clear(names, spaces):
    return ("\n"+" "*spaces).join("remove_country_flag = "+key for key in names)


def revoke_sample(spaces):
    # A revoked idle probe has already consumed a daily number. Close
    # its unused activation window without renewing a spent one or
    # releasing the slot. Reload performs a separate complete reset.
    return ("\n" + " " * spaces).join((
        "if = {",
        "    limit = { has_country_flag = sh_native_probe1 has_country_flag = sh166_proof2",
        "              has_country_flag = shrun_RUN_ID }",
        "    sh169_withdraw = yes",
        "}",
        "if = {",
        "    limit = { has_country_flag = sh_native_probe1 NOT = { has_country_flag = sh169_sampled } }",
        "    set_timed_country_flag = { flag = sh169_sampled days = 1 }",
        "}",
        clear(SAMPLE_FLAGS, spaces),
    ))


def defer_review(source):
    """Remember an unsampled PUSH for the existing next-day refresh only."""
    mark = "sh207_" + source
    require(mark in DEFERRED, "Unknown deferred review")
    pending = " ".join("has_country_flag = " + key for key in DEFERRED)
    return f"""if = {{
                limit = {{
                    has_global_flag = sh_native_fresh2
                    has_country_flag = sh166_push
                    has_country_flag = sh166_deadline
                    sh203_same_input = yes
                    NOR = {{ has_country_flag = sh_native_order1 has_country_flag = sh166_save {pending} }}
                }}
                set_timed_country_flag = {{ flag = {mark} days = 2 }}
            }}"""


def defer_sampled_release(source, run_id):
    # Insert only in the branch that executed SAVE -> PUSH. In particular
    # a recurring monthly check on a PUSH must not revoke a valid ticket.
    withdraw = revoke_sample(16).replace(RUN_MARKER, "shrun_" + run_id)
    return ("\n            if = {\n                limit = { has_country_flag = sh169_sampled }\n"
            "                " + defer_review(source) + "\n                " + withdraw
            + "\n            }")


def deferred_condition():
    unique = "\n                        ".join(
        "AND = { "+only_flag(key, DEFERRED)+" timed_flag_days_left = { flag = "
        +key+" value = 1 } }" for key in DEFERRED)
    return "OR = { "+unique+" }"


def deferred_origin(stage):
    return "\n                else_".join(
        'if = { limit = { has_country_flag = '+key+' } log = "SIHAI207 '+stage+' '
        +key.removeprefix("sh207_")+' country=[Root.GetName]" }' for key in DEFERRED)


def deferred_review(probe):
    # Called AFTER the game's regular strategic refresh returns. The exact
    # ages require yesterday's release. Use the same probe as on a monthly
    # review, including its live eligibility, HOLD reasons and one-day cap.
    # Report the source only inside the branch that will allocate a sample.
    point = "# Source of this sample"
    require(probe.count(point) == 1, "Review the first daily sample")
    sample = probe.replace(point, deferred_origin("REVIEW"), 1)
    return """
            if = {
                limit = {
                    has_global_flag = sh_runtime40_ready
                    has_country_flag = sh166_push
                    has_country_flag = sh166_deadline
                    timed_flag_days_left = { flag = sh166_deadline value = 149 }
                    NOR = {
                        is_variable_set = sh195_receipt
                        has_country_flag = sh169_sampled
                        has_country_flag = sh_native_order1
                        has_country_flag = sh166_save
                    }
                    """ + deferred_condition() + """
                }""" + sample + """
            }
            """ + clear(DEFERRED, 12)


def number_probes():
    # A day's first 64 probes get one short, exact flag each. No dependence
    # on callback order, localization, names surviving a regime change, or
    # an assumed equivalence between script IDs and native handles. Never
    # recycle a number early if its owner loses eligibility later that day.
    branches, active = [], []
    for slot in SLOTS:
        branches.append(rf"""if = {{
        limit = {{ NOT = {{ has_global_flag = sh169_used{slot} }} }}
        set_timed_global_flag = {{ flag = sh169_used{slot} days = 1 }}
        set_timed_country_flag = {{ flag = sh169_slot{slot} days = 1 }}
        log = "SIHAI NATIVE PROBE1 slot={slot} country=\\[Root.GetName]"
    }}""")
        active.append(rf"""if = {{
        limit = {{ has_country_flag = sh169_slot{slot} }}
        log = "SIHAI NATIVE ACTIVATE1 slot={slot} country=\\[Root.GetName]"
    }}""")
    # Reuse the exact same owner-to-number mapping on activation and
    # withdrawal. Neither action allocates or frees a daily slot.
    existing = "\n    else_".join(active) + r"""
    else = { log = "SIHAI NATIVE ACTIVATE1 slot=00 country=\\[Root.GetName]" }
}"""
    return ("\nsh169_number = {\n    " + "\n    else_".join(branches) +
            r"""
    else = { log = "SIHAI NATIVE PROBE1 slot=00 country=\\[Root.GetName]" }
}
""" + "\nsh169_activate = {\n    " + existing +
            "\nsh169_withdraw = {\n    " + existing.replace("ACTIVATE1", "WITHDRAW1") + "\n")


def only_flag(current, choices):
    others = " ".join("has_country_flag = "+key for key in choices if key != current)
    return "has_country_flag = "+current+" NOR = { "+others+" }"


def sole_live(live):
    return only_flag(live, (key for key, _, _ in PURPOSES))


def peer_stamps():
    for key, controller, slot_b in PEER_STAMPS:
        owner = only_flag(controller, ("sh192_selected_ai", "sh192_selected_player"))
        slot = "has_country_flag = sh166_b" if slot_b else "NOT = { has_country_flag = sh166_b }"
        yield key, owner+" "+slot


def same_peer(label):
    if label != "response":
        return "NOR = { "+" ".join("has_country_flag = "+key for key in PEER_TICKETS)+" }"
    return "OR = { "+" ".join(
        "AND = { "+condition+" "+only_flag(key, PEER_TICKETS)+" }"
        for key, condition in peer_stamps())+" }"


def material_routes(check):
    """Require a matching hull family, Stellar budget or approval copy."""
    branches = []
    for kind, (family, budgets) in SHIP_INPUTS.items():
        if check == "family":
            rule = family
        elif check == "navy":
            rule = " ".join(f"stellarai_{key}_navy = yes" for key in budgets)
        elif check == "push":
            rule = family + " " + " ".join(f"sh166_{key}_push = yes" for key in budgets)
        elif check == "ticket":
            rule = only_flag("sh212_" + kind, MATERIAL_TICKETS)
        else:
            raise ValueError("Unknown material check " + check)
        branches.append(f"AND = {{ has_country_flag = sh203_{kind} {rule} }}")
    return "OR = { " + " ".join(branches) + " }"


def material_stamp():
    # APPROVAL requires a single live release. Verify the one-day copy
    # before issuing the order and again on a repeated same-day callback.
    return "\n                    else_".join(
        f"if = {{ limit = {{ has_country_flag = sh203_{kind} }} "
        f"set_timed_country_flag = {{ flag = sh212_{kind} days = 1 }} }}"
        for kind in SHIP_INPUTS)


def purpose_branches():
    # Each push route already requires sh166_still. Keep the one-motive
    # requirement explicit on the actual admission path as well.
    branches = []
    for live, ticket, label in PURPOSES:
        stamp = ""
        receipt = f'log = "SIHAI169 PURPOSE {label} country=[Root.GetName]"'
        if label == "response":
            stamp = "\n                        " + "\n                        else_".join(
                f"if = {{ limit = {{ {condition} }} set_timed_country_flag = {{ flag = {key} days = 1 }} }}"
                for key, condition in peer_stamps())
            # Log the actual one-day copy. A later sample must not reconstruct
            # a missing ticket from the observer's current A/B generation.
            receipt = "\n                                else_".join(
                f'if = {{ limit = {{ has_country_flag = {key} }} '
                f'log = "SIHAI169 PURPOSE response peer={key[-1]} country=[Root.GetName]" }}'
                for key in PEER_TICKETS)
        branches.append(f"""if = {{
                        limit = {{ {sole_live(live)} }}
                        set_timed_country_flag = {{ flag = {ticket} days = 1 }}{stamp}
                        if = {{
                            limit = {{
                                {only_flag(ticket, TICKETS)} {same_peer(label)}
                                {material_routes("ticket")}
                            }}
                            set_timed_country_flag = {{ flag = sh_native_order1 days = 1 }}
                            if = {{
                                limit = {{ has_country_flag = sh_native_order1 }}
                                set_timed_country_flag = {{ flag = {WITNESS} days = 2 }}
                                {receipt}
                                log = "SIHAI NATIVE AUTHORIZE1 country=[Root.GetName]"
                            }}
                        }}
                        if = {{
                            limit = {{ NOT = {{ has_country_flag = sh_native_order1 }} }}
                            {clear(PERMISSION, 28)}
                            log = "SIHAI169 HOLD ticket country=[Root.GetName]"
                        }}
                    }}""")
    return "\n                    else_".join(branches)


def same_purpose():
    return "OR = { "+" ".join(
        "AND = { "+sole_live(live)+" "+only_flag(ticket, TICKETS)+" "+same_peer(label)+" }"
        for live, ticket, label in PURPOSES)+" }"


def check_ship_budgets(mod):
    """Check generated Stellar triggers and spending rows in the actual input."""
    reserve = read(mod, "common/scripted_triggers/sihai_reserve166.txt")
    targets = reserve_targets(reserve)
    live = _terms(block(reserve, "sh166_push_live"))
    require(all(rule in live for rule in (
        "has_country_flag = sh166_push", "has_country_flag = sh166_deadline",
        "sh203_same_input = yes", "sh166_room = yes", "sh166_still = yes",
        "sh166_floor = yes", "sh150_muster_yard = yes",
        *("NOT = { has_country_flag = "+name+" }" for name in ("sh166_save", "sh190_wait", "sh166_rest"))
    )), "Review authoritative naval release conditions")
    require("sh190_safety = yes" in _terms(block(reserve, "sh166_room")) and
            any(all(f"has_country_flag = sh_refit28_{kind}" in term for kind in ("build", "upgrade"))
                for term in _terms(block(reserve, "sh190_safety")) if term.startswith("NOR =")),
            "Review refit and naval task exclusion")
    route = read(mod, ROUTE)
    require(set(targets) == {key for _, budgets in SHIP_INPUTS.values() for key in budgets},
            "Review the domestic planner's budget families")
    for leaf, resource, navy, _, _ in INPUTS:
        budget = read(mod, f"common/ai_budget/{leaf}.txt")
        ships = block(budget, resource + "_expenditure_ships")
        buffer = block(budget, resource + "_expenditure_buffer")
        target = str(targets[navy])
        if navy == "alloy":
            minimum = block(ships, 'desired_min')
            require(compact(EARLY_FLOOR)[:-1] in compact(minimum) and
                    compact(minimum).count(compact(NORMAL_FLOOR)) == 1 and
                    minimum.count('log = "SIHAI223 READ floor country=[This.GetName]"') == 1,
                    "Review the released alloy ship minimum")
            require(compact(block(buffer, "potential")) ==
                    ("potential={sh166_alloy_save=yes}") and
                    compact(block(route, "sh218_buffer_open")) ==
                    "sh218_buffer_open={used_naval_capacity_percent>=@stellarai_baseline_fleet_target}" and
                    "sh218_buffer_open=yes" in compact(block(route, "sh166_alloy_save")),
                    "Review the Stellar baseline fleet before reserving alloys")
        require(compact(buffer).count("add=" + target + "sh166_" + navy + "_save=yes") == 1 and
                (navy != "alloy" or "desired_max={base=" + target + "}" in compact(buffer)) and
                buffer.count('log = "SIHAI166 READ save country=[This.GetName]"') == 1 and
                compact(ships).count(compact(push_weight(navy))[:-1]) == 1 and
                ships.count('log = "SIHAI166 READ push country=[This.GetName]"') == 1,
                "Review the reserve and spending weights for " + navy)
        for stage in ("save", "push"):
            require(compact(block(route, f"sh166_{navy}_{stage}")) == compact(_rules(navy, stage)),
                    "Review generated spending trigger for " + navy + " " + stage)

# Matching an A/B generation and controller type cannot distinguish two
# live neighbours. Require a unique target when issuing or retaining a
# defence ticket. This neither picks a target nor opens a new budget.
ONE_PEER = "count_neighbor_country = { count = 1 limit = { sh166_alert_peer = yes } }"
# Match the still-open acceptance window in sihaiwater.283. The separate
# sh_refit28_watch can observe a late launch for years without spending
# or redirecting it, even when the original fleet can no longer claim it.
RETURN_OPEN = "AND = { has_country_flag = sh156_accept has_country_flag = sh_refit64_typed }"


def hold_reasons(source):
    # Diagnostic only. Report all failed predicates for an actual PUSH.
    # Do not change the generated budget weight or the underlying triggers.
    checks = (
        ("purpose", "NOR = { "+" ".join("AND = { "+sole_live(key)+" }"
                                         for key, _, _ in PURPOSES)+" }"),
        ("sample", "NOT = { has_country_flag = sh169_sampled }"),
        ("missing_proof", "NAND = { has_country_flag = sh166_proof2 has_country_flag = shrun_RUN_ID }"),
        ("deadline", "NOT = { has_country_flag = sh166_deadline }"),
        ("nonstandard", "NOT = { "+material_routes("family")+" }"),
        ("other_material", "has_country_flag = sh203_mixed "
                           "resource_income_compare = { resource = minerals value <= 6 }"),
        ("saving", "has_country_flag = sh166_save"),
        ("cooldown", "has_country_flag = sh166_rest"),
        # Build and upgrade are already named by sh190_safety below.
        *(("sh_refit28_"+name, "has_country_flag = sh_refit28_"+name)
          for name in ("due", "loss")),
        ("refit_handoff", RETURN_OPEN),
        ("response", "has_country_flag = sh_mask121_response"),
        ("other_navy", "NOT = { "+material_routes("navy")+" }"),
        ("unmanaged", "stellarai_managed_empire = no"),
        ("energy", "stellarai_energy_critical = yes"),
        ("economy", "stellarai_economic_crisis = yes"),
        ("wartime", "stellarai_war_fleet_push = yes"),
        ("alarm", "sh128_alarm = yes"),
        ("material_changed", "sh203_same_input = no"),
        ("peer_count", "has_country_flag = sh166_response NOT = { "+ONE_PEER+" }"),
        ("floor", "sh166_floor = no"),
        ("yard", "sh150_muster_yard = no"),
        *(("motive_"+label, sole_live(live)+" sh166_still = no")
          for live, _, label in PURPOSES),
    )
    def note(label, rule):
        return ('if = { limit = { '+rule+' } log = "SIHAI169 HOLD '+label+' country=[Root.GetName]" }')

    lines = [note(label, rule) for label, rule in checks]
    # SAMPLE is managed and non-nomadic. Only explain the civil refusal
    # when the edge exception failed as well. Failing the exception alone
    # is normal for an empire which can already afford to build.
    lines.append("if = { limit = { NOR = { sh_mode30_civil = yes sh166_edge_gap = yes } }")
    for label, rule in (
            ("policy_hold", "sh_d35_hold = yes"),
            ("policy_peace", "sh_peace39_clear = no"),
            ("policy_missing", "NOT = { has_country_flag = sh_mode30_valid }"),
            ("policy_mode", "has_country_flag = sh_mode30_valid NOT = { check_variable = { which = sh_mode30 value = 0 } }"),
            ("policy_task", "sh_task290_live = yes"),
            ("policy_short", "has_country_flag = sh_stage48_prepare sh_course48_short = yes")):
        lines.append("    "+note(label, rule))
    lines.append("}")
    # Invert the actual domestic vetoes and account checks. Neither section
    # needs the civil plan or the rejected edge-exception alternatives.
    for section in ("sh190_safety", "sh190_income"):
        lines.append("if = { limit = { "+section+" = no }")
        lines.extend("    "+line.replace("SIHAI168 FAIL ", "SIHAI169 HOLD ")
                     for line in _gates(source, None, section=section))
        lines.append("}")
    return "\n".join(" "*24+line for line in lines)


# The chosen Stellar spending route already calls sh166_push_live, which
# owns the live deadline, materials, conflict, solvency and yard checks.
# Keep only same-day handoff checks and the unique peer constraint here.
APPROVAL = """
                    has_country_flag = sh169_sampled
                    has_country_flag = sh_native_probe1
                    has_country_flag = sh166_proof2
                    has_country_flag = shrun_RUN_ID
                    NOR = {
                        has_country_flag = sh_refit28_due
                        """ + RETURN_OPEN + """
                        has_country_flag = sh_refit28_loss
                    }
                    """ + material_routes("push") + """
                    OR = { NOT = { has_country_flag = sh166_response } """+ONE_PEER+""" }"""

# ROOT remains the paying country. An empty annual review observes the
# owner but does not spend the first actionable review. A later same-day
# report may use that exact idle probe. SAVE, PUSH or a revoked mandate
# cannot be upgraded or reissued, even if the motive subsequently changes.
SAMPLE = """
        if = {
            limit = {
                is_multiplayer = no
                is_ironman = no
                has_global_flag = sh_native_fresh2
                is_ai = yes
                is_country_type = default
                is_subject = no
                is_nomadic = no
                is_at_war = no
                sh_028_active = yes
                has_country_flag = sh_stellar79
            }
            if = {
                limit = {
                    NOT = { has_country_flag = sh169_sampled }
                    OR = {
                        NOR = { has_country_flag = sh_native_probe1 has_country_flag = sh169_idle }
                        AND = {
                            has_country_flag = sh169_idle
                            has_country_flag = sh_native_probe1
                            has_country_flag = sh166_proof2
                            has_country_flag = shrun_RUN_ID
                            NOT = { has_country_flag = sh_native_order1 }
                            OR = { has_country_flag = sh166_save has_country_flag = sh166_push }
                        }
                    }
                }
                """ + clear(PERMISSION, 16) + """
                # Source of this sample
                if = {
                    limit = { has_country_flag = sh169_idle }
                    remove_country_flag = sh169_idle
                    sh169_activate = yes
                }
                else = {
                    set_timed_country_flag = { flag = sh_native_probe1 days = 1 }
                    set_timed_country_flag = { flag = sh166_proof2 days = 1 }
                    set_timed_country_flag = { flag = shrun_RUN_ID days = 1 }
                    if = { limit = { has_country_flag = sh_native_probe1 } sh169_number = yes }
                }
                if = {
                    limit = { OR = { has_country_flag = sh166_save has_country_flag = sh166_push } }
                    set_timed_country_flag = { flag = sh169_sampled days = 1 }
                }
                else = { set_timed_country_flag = { flag = sh169_idle days = 1 } }
                if = {
                    limit = { has_country_flag = sh_native_probe1 }
                    if = {
                        limit = { has_country_flag = sh166_save }
                        log = "SIHAI NATIVE SAVE1 country=[Root.GetName]"
                    }
                    if = {
                        limit = { has_country_flag = sh166_push }
                        # A regular review already covers this PUSH, even
                        # when the current state results in a HOLD.
                        """ + clear(DEFERRED, 24) + """
                        log = "SIHAI NATIVE PUSH1 country=[Root.GetName]"
                        if = {
                            limit = {
                                has_country_flag = sh_refit28_watch
                                NOR = {
                                    has_country_flag = sh_refit28_build
                                    has_country_flag = sh_refit28_upgrade
                                    has_country_flag = sh_refit28_due
                                    has_country_flag = sh_refit28_loss
                                    """ + RETURN_OPEN + """
                                }
                            }
                            log = "SIHAI NATIVE PASSIVE1 country=[Root.GetName]"
                        }
HOLD_REASONS
                    }
                    if = {
                        limit = {
                            has_country_flag = sh190_wait
                            OR = { has_country_flag = sh166_save has_country_flag = sh166_push }
                        }
                        log = "SIHAI169 HOLD paused country=[Root.GetName]"
                    }
                    if = {
                        limit = { has_country_flag = sh166_deadline }
                        log = "SIHAI NATIVE DEADLINE1 country=[Root.GetName]"
                    }
                }
                if = {
                    limit = {""" + APPROVAL + """
                    }
                    """ + material_stamp() + """
                    """ + purpose_branches() + """
                }
            }
            else_if = {
                limit = {
                    has_country_flag = sh_native_order1
                    NAND = {""" + APPROVAL + """
                        """ + same_purpose() + """
                        """ + material_routes("ticket") + """
                    }
                }
                """ + revoke_sample(16) + """
            }
        }
        else = {
            """ + revoke_sample(12) + """
        }"""

REVOKE = "\n    " + clear(DEFERRED, 4) + "\n    " + revoke_sample(4)


def observer_scripts(source):
    require({p.name for p in source.iterdir()} - {".DS_Store"} == {"dlc_load.json", "mod"},
            "Expected a fresh observer root without runtime data")
    require(not any(p.is_symlink() for p in source.rglob("*")), "Linked observer input")
    profile = json.loads((source / "dlc_load.json").read_text(encoding="utf-8-sig"))
    require(profile == {"enabled_mods": ["mod/sihai_collection_462.mod"], "disabled_dlcs": []},
            "Expected the isolated single-mod profile")
    mod = source / MOD
    start = read(mod, START)
    require(start.count('log = "SIHAI COLLECTION 1.1.0 RC42"') == 2 and
            start.count('log = "SIHAI147 OBS ready"') == 2,
            "Only the RC42 decision observer is supported")
    check_ship_budgets(mod)
    refit = read(mod, "events/sihai_refit.txt")
    returning = [compact(refit[a:b]) for key, _, a, b in event_spans(refit)
                 if key == "sihaiwater.283"]
    require(len(returning) == 1 and compact(RETURN_OPEN) in returning[0] and
            "has_country_flag=sh156_accepthas_country_flag=sh_refit64_typed"
            "is_at_war=nosh156_join_candidate=yes" in returning[0],
            "Review postwar replacement handoff before allowing a passive watch")
    # Compare the actual rules and pulse bindings with the unmodified source.
    # Keep any additional observation-only logging in the input event bodies.
    for name in ("common/on_actions/sihai_reserve166.txt",
                 "common/scripted_triggers/sihai_warning166.txt",
                 "common/scripted_triggers/sihai_reserve166.txt"):
        require(compact(read(mod, name)) == compact(read(ROOT / "mod/sihai", name)),
                "Review reserve rules: " + name)
    # Older RC29 observers could let an optional covert bid cancel an
    # approved defence budget. Do not compare that behaviour with this build.
    for path, key in (("common/scripted_triggers/sihai_plan.txt", "sh_mode30_civil"),
                      ("common/scripted_triggers/sihai_mask80.txt", "sh_mask81_slot"),
                      ("common/scripted_effects/sihai_campaign.txt", "sh_mask45_review")):
        require(compact(block(read(mod, path), key)) ==
                compact(block(read(ROOT / "mod/sihai", path), key)),
                "Review naval priority in the observer: " + key)
    # compact() masks quoted log strings, including scripted-effect escapes.
    effects = read(mod, EFFECTS)
    require(effects == read(ROOT / "mod/sihai", EFFECTS),
            "Regenerate the observer with current reserve effects and purchase receipts")
    # The observer may insert receipt diagnostics. Require the current
    # per-material handoffs and the single post-purchase review nonetheless.
    naval = compact(read(mod, NAVAL))
    market = compact(read(mod, MARKET))
    post_purchase = (SHIP_BUY+"=yesif={limit={is_variable_set=sh195_receipt}"
                     "sh195_filled=yesclear_variable=sh195_receipt}")
    require(naval.count(compact(RECEIPT)) == len(MATERIALS)
            and "clear_variable=sh195_receipt" in naval
            and "sh195_filled=" not in naval and market.count(SHIP_BUY+"=yes") == 1
            and market.count("sh195_filled=") == 1 and post_purchase in market,
            "Review reserve purchase receipt and single market handoff")
    # The observer adds diagnostics to assessment and report, but the
    # assignment of a dated A/B selection must match the actual mod.
    warning = "common/scripted_effects/sihai_warning166.txt"
    for name in ("sh166_stamp", "sh189_rotate"):
        require(compact(block(read(mod, warning), name)) ==
                compact(block(read(ROOT / "mod/sihai", warning), name)),
                "Review defence selection: " + name)
    for path in mod.rglob("*.txt"):
        raw = path.read_bytes()
        require(not any(key.encode() in raw for key in (*SESSION_FLAGS, "sh_native_fresh2",
                                                         "sh169_number", "sh169_activate", "sh169_withdraw",
                                                         "sh169_slot", "sh169_used", "sh169_peer", "sh212_",
                                                         "shrun_", "shobs_", "shnat_", "shnt2_",
                                                         "sh218hold", "shmt3_", "shm4c_", "shm4t_", "sh220_", "SIHAI220 ", "SIHAI NATIVE RUN")),
                "Existing native markers in " + str(path))
    # An early observer carried the right version and budget logs but was
    # missing the STOP witnesses. Require the entire current instrumented
    # event, not merely its revision name or the presence of a log string.
    expected = render_reserve(mod, read(ROOT / "mod/sihai", EVENTS))
    observed = read(mod, EVENTS)
    require(observed == expected, "Regenerate the RC42 observer with current reserve diagnostics")
    return observed, effects, start


def fresh_session(start, run_id):
    # .221 is entered from on_game_start_country. A single-player reload
    # may carry one-day flags, including on the exact day of approval.
    new = 'log = "SIHAI START 1.1.0 single player"'
    load = 'log = "SIHAI NATIVE RESUME 1.1.0"'
    require(start.count(new) == start.count(load) == 1 and
            start.index('id = sihaiwater.221') < start.index(new) < start.index('id = sihaiwater.222')
            and start.index('id = sihaiwater.550') < start.index(load),
            "Review new-game and reload events")
    start = start.replace(new, new + f"""
        if = {{
            limit = {{ is_multiplayer = no is_ironman = no NOT = {{ has_global_flag = sh_native_fresh2 }} }}
            log = "SIHAI NATIVE RUN id={run_id}"
            set_global_flag = sh_native_fresh2
        }}""")
    # Numbering is instrumentation only. A saved slot must not carry
    # evidence into a different timeline, even on a same-day reload.
    reset = tuple(key.replace("RUN_ID", run_id) for key in SESSION_FLAGS) + OWNER_KEYS
    return start.replace(load, load + """
        remove_global_flag = sh_native_fresh2
        """ + "\n        ".join("remove_global_flag = sh169_used"+slot for slot in SLOTS) + """
        every_country = {
            limit = {
                OR = {
                    """ + "\n                    ".join("has_country_flag = "+key for key in reset) + """
                }
            }
            """ + clear(reset, 12) + """
        }""")


def overrides(events, effects, start_events, run_id):
    reasons = hold_reasons(read(ROOT / "mod/sihai", "common/scripted_triggers/sihai_reserve166.txt"))
    probe = (SAMPLE.replace("HOLD_REASONS", reasons).replace(RUN_MARKER, "shrun_" + run_id)
             .replace(WITNESS, "shobs_" + run_id))
    # Both reviewed immediate blocks end immediately before the event brace.
    # War entry revokes through sh166_end. A deferred alert goes back
    # through .16601 and must not create another independent sample.
    entries = list(event_spans(events))
    expected = ("sihaiwater.16601", "sihaiwater.16602", "sihaiwater.16603", "sihaiwater.16604",
                "sihaiwater.16605", "sihaiwater.16609", "sihaiwater.16606",
                "sihaiwater.16607", "sihaiwater.16608")
    require([(key, kind) for key, kind, _, _ in entries] ==
            [(key, "country_event") for key in expected], "Review country events")
    for key, _, start, end in reversed(entries):
        body = events[start:end]
        immediate = block(body, "immediate")
        logic = compact(immediate)
        if key == "sihaiwater.16608":
            # The monthly approval remains at the end of .16602. This
            # comparison can update the evidence but cannot issue a probe.
            require(compact(block(body, "trigger")) == (
                    "trigger={exists=fromis_neighbor_of=fromsh_028_active=yes"
                    "sh_observer28_pair={PEER=from}has_country_flag=sh166_response"
                    "has_country_flag=sh166_alert@fromfrom={sh166_chosen=yes}}") and
                    logic == (
                    "immediate={if={limit={sh193_reserved=yes}log=}"
                    "else_if={limit={NOT={sh_trend_fresh={PEER=fromINTEL=relative_fleet}}}log=}"
                    "else_if={limit={NOR={relative_power={who=fromcategory=fleetvalue<equivalent}"
                    "relative_power={who=fromcategory=fleetvalue>=equivalent}}}log=}"
                    "else_if={limit={from={sh166_alert_peer=no}}log=}"
                    "else_if={limit={OR={sh166_save_live=nosh166_bid_open=no"
                    "NOT={count_neighbor_country={count=1limit={sh166_alert_peer=yes}}}}}log=}"
                    "else={sh_assess_visible=yesif={limit={has_country_flag=sh166_alert"
                    "timed_flag_days_left={flag=sh143_navy@fromvalue>239}"
                    "from={sh166_alert_peer=yes}}log=}else={log=}}}"),
                    "Review defence evidence refresh before monthly approval")
            continue
        if key == "sihaiwater.16607":
            # Observe a promotion at the same point as the monthly handoff.
            # A prior SAVE probe from today must be withdrawn, not relabelled
            # as PUSH or used for a second decision. Failed reviews do nothing.
            marker = "sh195_follow = yes"
            require(compact(block(body, "trigger")) ==
                    ("trigger={has_country_flag=sh166_savehas_country_flag=sh166_deadline"
                     "timed_flag_days_left={flag=sh166_savevalue<33}"
                     "timed_flag_days_left={flag=sh166_deadlinevalue<3}"
                     "NOR={has_country_flag=sh166_pushhas_country_flag=sh166_rest}sh_028_active=yes}")
                    and "limit={sh166_ready=no}sh197_review_material=yes" in logic
                    and "limit={sh210_refresh_span=no}sh197_interrupt={WHY=final}" in logic
                    and logic.count("sh166_release=yes") == 1 and immediate.count(marker) == 1
                    and logic.endswith("else={log=sh166_release=yessh195_follow=yes}}")
                    and logic.index("sh166_save_live=no") < logic.index("sh166_bid_open=no")
                    < logic.index("sh166_ready=no") < logic.index("sh210_refresh_span=no")
                    < logic.index("sh166_release=yes"),
                    "Review final pre-expiry release")
            at = start + body.index(immediate) + immediate.index(marker) + len(marker)
            final = defer_sampled_release("final", run_id) + "\n            else = {" + probe + "\n            }"
            events = events[:at] + final + events[at:]
            continue
        if key == "sihaiwater.16606":
            # A refresh alone can never qualify. Only a deferred promotion
            # that has not already had its own review can get a first look.
            # The observer adds individual failure reasons inside both
            # declines. observer_scripts checks its exact rendered content.
            # Validate the underlying player branches separately.
            player = read(ROOT / "mod/sihai", EVENTS)
            original, = [player[a:b] for name, _, a, b in event_spans(player) if name == key]
            require(compact(block(body, "trigger")) == "trigger={sh_028_active=yes}" and
                    compact(block(original, "immediate")) ==
                             ("immediate={if={limit={NAND={has_country_flag=sh166_push"
                              "has_country_flag=sh166_deadline"
                              "timed_flag_days_left={flag=sh166_deadlinevalue>148}}}log=}"
                              "else_if={limit={sh166_push_live=no}log=}"
                              "else_if={limit={sh166_bid_open=no}log=}"
                              "else={log=run_ai_strategic_data=yes}}"),
                    "Review one-day strategic refresh")
            refresh = "run_ai_strategic_data = yes"
            require(immediate.count(refresh) == 1 and immediate.count('SIHAI170 DONE ') == 2,
                    "Expected one strategic refresh and two instrumented declines")
            # DUE attributes a check, even if no probe can be issued. Only
            # REVIEW immediately before a probe attributes an actual sample.
            begin = start + body.index(immediate)
            before = begin + immediate.index("{") + 1
            at = begin + immediate.index(refresh) + len(refresh)
            due = ("\n        if = {\n            limit = { "+deferred_condition()+" }\n            "
                   +deferred_origin("DUE")+"\n        }")
            events = events[:before] + due + events[before:at] + deferred_review(probe) + events[at:]
            continue
        if key == "sihaiwater.16609":
            # One last look at the same unanswered question. Never grant
            # a native order, renew the watch or assign another observer.
            require(compact(block(body, "trigger")) == (
                    "trigger={exists=fromhas_country_flag=sh240_pending@from"
                    "timed_flag_days_left={flag=sh240_pending@fromvalue<3}}") and
                    logic == ("immediate={remove_country_flag=sh240_pending@from"
                              "if={limit={sh240_original={LOW=83HIGH=87}"
                              "NOR={has_country_flag=sh166_recenthas_country_flag=sh143_navy@from"
                              "has_country_flag=sh_read_short@fromhas_country_flag=sh_trend_rest@from}}"
                              "if={limit={OR={sh193_reserved=yeshas_country_flag=sh166_asked@from}}log=}"
                              "else_if={limit={NOT={sh_trend_fresh={PEER=fromINTEL=relative_fleet}}}log=}"
                              "else_if={limit={NOR={relative_power={who=fromcategory=fleetvalue<equivalent}"
                              "relative_power={who=fromcategory=fleetvalue>=equivalent}}}log=}"
                              "else={log=sh_assess_visible=yes}}}"),
                    "Review the bounded second reading")
            continue
        if key == "sihaiwater.16605":
            # This is an intel refresh, not another native probe or an order.
            require(compact(block(body, "trigger")) ==
                    "trigger={OR={AND={has_country_flag=sh166_recentsh240_first_due=yes}sh205_trend_due=yes}}" and
                    logic == ("immediate={if={limit={sh193_reserved=yes}log=}"
                              "else_if={limit={NOT={sh_trend_fresh={PEER=fromINTEL=relative_fleet}}}log="
                              "if={limit={sh240_retry_open=yes}set_timed_country_flag={flag=sh240_pending@fromdays=181}"
                              "country_event={id=sihaiwater.16609days=180scopes={from=from}}log=}}"
                              "else_if={limit={NOR={relative_power={who=fromcategory=fleetvalue<equivalent}"
                              "relative_power={who=fromcategory=fleetvalue>=equivalent}}}log=}"
                              "else={if={limit={NOT={has_country_flag=sh166_blind@from}}log=}log=sh_assess_visible=yes}}"),
                    "Review named intel refresh")
            continue
        if key == "sihaiwater.16604":
            require(logic.count("country_event=") == 1 and
                    "root={country_event={id=sihaiwater.16601scopes={from=prev}}}" in logic and
                    "sh166_release" not in logic, "Review delayed alert referral")
            continue
        if key == "sihaiwater.16603":
            require(logic.count("sh166_end=yes") == 1 and "SIHAI166 STOP war" in immediate,
                    "Review war cancellation")
            continue
        release = ("limit={sh166_ready=yes}sh166_release=yes" if key == "sihaiwater.16601"
                   else "limit={has_country_flag=sh166_savesh166_ready=yes}sh166_release=yes")
        require(logic.count("sh166_release=yes") == 1 and release in logic,
                "Review release in " + key)
        sample = probe
        at = start + body.index(immediate) + len(immediate) - 1
        if key == "sihaiwater.16601":
            require("sh166_alert_live=yessh210_alert_open=yes" in logic
                    and "AND={sh166_ready=yessh166_frontier={DAYS=1}}" in logic,
                    "Review the initial release horizon")
        if key == "sihaiwater.16602":
            require(logic.count("sh166_end=yes") == 4 and
                    logic.count("country_event=") == 1 and
                    "root={country_event={id=sihaiwater.16608scopes={from=prev}}}" in logic and
                    logic.index("sihaiwater.16608") < logic.index("sh166_end=yes") and
                    "NOT={has_country_flag=sh166_deadline}" in logic and
                    "set_timed_country_flag={flag=sh190_waitdays=360}" in logic and
                    "remove_country_flag=sh190_wait" in logic and
                    "limit={has_country_flag=sh166_savesh166_ready=yessh210_refresh_span=no}" in logic and
                    logic.index("sh210_refresh_span=no") < logic.index("sh166_release=yes") and
                    "sh197_review_material=yesif={limit={has_country_flag=sh166_savesh166_ready=yes}" in logic and
                    "sh203_same_input=no" in logic and
                    "has_country_flag=sh166_pushsh166_floor=no" in logic,
                    "Review monthly cancellation")
            # Keep the normal monthly probe for unsampled countries. After
            # a same-day SAVE the withdrawal clears that probe and retains
            # sh169_sampled, so the tail below cannot issue a second one.
            follow = "sh195_follow = yes"
            require(immediate.count(follow) == 1 and "sh166_release=yessh195_follow=yes" in logic,
                    "Review monthly reserve release and follow-up")
            head = start + body.index(immediate) + immediate.index(follow) + len(follow)
            sample = sample.replace("                sh_028_active = yes",
                                    "                sh_028_active = yes\n"
                                    "                OR = { has_country_flag = sh166_save "
                                    "has_country_flag = sh166_push }", 1)
            # Insert the two fragments at their own boundaries. The braces
            # between them close the release branch and must occur only once.
            events = events[:at].rstrip(" \t\n") + sample + "\n    " + events[at:]
            events = events[:head] + defer_sampled_release("monthly", run_id) + events[head:]
            continue
        events = events[:at].rstrip(" \t\n") + sample + "\n    " + events[at:]
    # The market can finish a SAVE after today's sample. Preserve the
    # promote / PUSH / optional FOLLOW sequence before withdrawing it.
    # Never run SAMPLE here or spend an unsampled country's daily slot.
    filled = block(effects, "sh195_filled")
    follow = "sh195_follow = yes"
    logic = compact(filled)
    require(filled.count(follow) == 1 and logic.count("sh166_release=yes") == 1
            and logic.count("sh195_follow=yes") == 1 and "log=sh166_release=yessh195_follow=yes" in logic,
            "Review paid reserve release and follow-up")
    withdraw = revoke_sample(12).replace(RUN_MARKER, "shrun_" + run_id)
    at = effects.index(filled) + filled.index(follow) + len(follow)
    effects = (effects[:at] + "\n            " + defer_review("market") +
               "\n            " + withdraw + effects[at:])
    end_effect = block(effects, "sh166_end")
    require("remove_country_flag=sh166_pushremove_country_flag=sh166_deadline"
            in compact(end_effect), "Review sh166_end")
    at = effects.index(end_effect) + end_effect.index("{") + 1
    revoke = REVOKE.replace(RUN_MARKER, "shrun_" + run_id)
    return {EVENTS: events, EFFECTS: effects[:at] + revoke + effects[at:] + number_probes(),
            START: fresh_session(start_events, run_id)}


def roster_labels(days):
    """Label the original roster once, without drawing random numbers or selecting a payer."""
    return "\n            else_".join(f"""if = {{
                limit = {{ root = {{ check_variable = {{ which = sh222_index value = {int(n)} }} }} }}
                set_timed_country_flag = {{ flag = sh222_slot{n} days = {days} }}
                log = "SIHAI220 ACTOR slot={n} country=[This.GetName]"
            }}""" for n in SLOTS)


def muster_window(start, events, run_id, years, *, strategy_only=True, marker_arm="control"):
    """Add time-limited mandates, never schedule a native evaluation."""
    # Each arm has a separate short tag. An old library cannot take a
    # control roster for an intervention. A new library ignores old tags.
    require(marker_arm in ("control", "treatment"), "Unknown marker arm")
    mark = ("shm4c_" if marker_arm == "control" else "shm4t_") + run_id
    require(1 <= years <= 50, "Expected a bounded trial of 1 to 50 years")
    duration = 360 * years - 10
    # Use the same private roster as the C++ receipt. Only a released
    # country passing the monthly spending review emits this record.
    review_label = "\n            else_".join(f"""if = {{
                limit = {{ has_country_flag = sh222_slot{n} }}
                log = "SIHAI220 REVIEWED slot={n} country=[Root.GetName]"
            }}""" for n in SLOTS)
    baseline_cleanup = '' if strategy_only else '\n            remove_country_flag = sh220_base'
    snapshot_reset = '' if strategy_only else '\n        remove_country_flag = sh220_base'
    initial_cleanup = '' if strategy_only else '\n        remove_global_flag = sh220_initial'
    initial = ('log = "SIHAI220 STRATEGY_ONLY"' if strategy_only
               else 'set_timed_global_flag = { flag = sh220_initial days = 346 }')
    wants_review = ('OR = { has_country_flag = sh_w30_ship has_country_flag = sh_defend has_country_flag = sh166_push'
                    + ('' if strategy_only else ' has_global_flag = sh220_initial') + ' }')
    new = 'log = "SIHAI START 1.1.0 single player"'
    load = 'log = "SIHAI NATIVE RESUME 1.1.0"'
    require(start.count(new) == start.count(load) == 1 and 'sihaiwater.2200' not in start,
            "Review the new game and load hooks")
    start = start.replace(new, new + f"""
        if = {{
            limit = {{ is_multiplayer = no is_ironman = no }}
            log = "SIHAI NATIVE RUN id={run_id}"
            set_timed_global_flag = {{ flag = sh220_trial days = {duration} }}
            country_event = {{ id = sihaiwater.22000 days = 4 }}
        }}""")
    start = start.replace(load, load + f"""
        remove_global_flag = sh220_trial
        every_country = {{
            remove_country_flag = {mark}{baseline_cleanup}
            remove_country_flag = sh220_funded
            remove_country_flag = sh222_alarm
            remove_country_flag = sh222_reviewed
        }}{initial_cleanup}""")
    # Only a first-year fleet-level snapshot for the diagnostic fallback.
    # A PUSH lasts 150 days. Give the existing spending cycle a full
    # month before the single native change. This is not proof of payment.
    pulse = "common/on_actions/sihai_muster220.txt"
    on_month = "on_monthly_pulse_country = { events = { sihaiwater.22001 } }\n"
    start += f"""
country_event = {{
    id = sihaiwater.22000
    is_triggered_only = yes
    hide_window = yes
    trigger = {{ is_multiplayer = no is_ironman = no has_global_flag = sh220_trial }}
    immediate = {{
        log = "SIHAI220 ROSTER"
        log = "SIHAI220 MARKER {marker_arm} zero_only"
        log = "SIHAI220 WINDOW days={duration}"
        log = "SIHAI220 REVIEW_AFTER_MONTH"
        {initial}
        set_variable = {{ which = sh222_index value = 0 }}
        every_country = {{
            limit = {{ is_ai = yes is_country_type = default NOT = {{ is_same_value = root }}
                    uses_fauna_ship_sizes = no has_technology = tech_corvettes sh166_alloy = yes }}
            set_timed_country_flag = {{ flag = {mark} days = {duration - 4} }}
            root = {{ change_variable = {{ which = sh222_index value = 1 }} }}
            {roster_labels(duration - 4)}
            country_event = {{ id = sihaiwater.22001 }}
        }}
        clear_variable = sh222_index
    }}
}}

country_event = {{
    id = sihaiwater.22001
    is_triggered_only = yes
    hide_window = yes
    trigger = {{
        is_multiplayer = no is_ironman = no
        has_global_flag = sh220_trial
        has_country_flag = {mark}
        {wants_review}
    }}
    immediate = {{{snapshot_reset}
        remove_country_flag = sh220_funded
        remove_country_flag = sh222_alarm
        remove_country_flag = sh222_reviewed
        if = {{
            limit = {{
                has_country_flag = sh166_push
                has_country_flag = sh166_deadline
                timed_flag_days_left = {{ flag = sh166_deadline value < 121 }}
                sh166_alloy_push = yes
            }}
            set_timed_country_flag = {{ flag = sh222_reviewed days = 30 }}
            {review_label}
        }}
        else_if = {{
            limit = {{
                has_country_flag = sh_w30_ship
                is_ai = yes is_country_type = default
                is_at_war = no is_subject = no is_nomadic = no
                has_country_flag = sh_stellar79 sh_028_active = yes
                sh166_alloy = yes uses_fauna_ship_sizes = no stellarai_alloy_navy = yes
                used_naval_capacity_percent < 0.8
                NOT = {{ has_country_flag = sh_arm43_ready }}
                sh149_commit = yes
            }}
            # Reuse the actual funded mandate. Do not treat the objective
            # alone as authority, schedule another event or release reserves.
            set_timed_country_flag = {{ flag = sh220_funded days = 30 }}
            log = "SIHAI220 FUNDED country=[Root.GetName]"
        }}
        else_if = {{
            limit = {{
                has_country_flag = sh_defend
                is_ai = yes is_country_type = default
                is_subject = no is_nomadic = no
                has_country_flag = sh_stellar79
                NOR = {{
                    has_country_flag = sh166_save has_country_flag = sh166_push
                    has_country_flag = sh_w30_committed has_country_flag = sh_w30_ship
                    has_country_flag = sh_arm43_ready
                }}
                # Only a fresh, disadvantaged pair with a concrete claim or
                # unresolved invasion qualifies. A missing report never does.
                sh128_alarm = yes
                sh166_alloy = yes stellarai_alloy_navy = yes
                stellarai_economic_crisis = no stellarai_energy_critical = no
                sh150_muster_yard = yes
            }}
            set_timed_country_flag = {{ flag = sh222_alarm days = 30 }}
            log = "SIHAI220 ALARM country=[Root.GetName]"
        }}"""
    if not strategy_only:
        start += """
        else_if = {
            limit = {
                has_global_flag = sh220_initial
                NOT = { has_country_flag = sh_w30_ship }
                is_ai = yes is_country_type = default
                is_at_war = no is_subject = no is_nomadic = no
                has_country_flag = sh_stellar79 sh_028_active = yes
                sh166_alloy = yes uses_fauna_ship_sizes = no
                sh218_buffer_open = no sh166_bid_open = yes sh150_muster_yard = yes
            }
            set_timed_country_flag = { flag = sh220_base days = 30 }
            log = "SIHAI220 BASE country=[Root.GetName]"
        }"""
    start += '\n    }\n}\n'
    return {START: start, EVENTS: events, pulse: on_month}


def stage(source, out, *, muster=False, years=1, strategy_only=None, marker_arm=None, scenarios=False,
          frontier=None):
    require(not source.is_symlink(), "Expected an unlinked observer root")
    source = source.resolve(strict=True)
    require(out.name not in {"", ".", ".."}, "Expected a new overlay directory")
    out = out.parent.resolve(strict=True) / out.name
    require(not any(p.samefile(source) for p in out.parents)
            and not out.exists() and not out.is_symlink(),
            "Overlay must be new and outside the input")
    run_id = str(secrets.randbelow(9_000_000_000_000_000) + 1_000_000_000_000_000)
    scripts = observer_scripts(source)
    if strategy_only is None:
        strategy_only = muster
    require(muster or years == 1, "Only a muster trial has a decision window")
    require(not strategy_only or muster, "Strategy-only selection requires --muster-once")
    require(muster or marker_arm is None, "A marker arm requires --muster-once")
    if frontier:
        require(not muster and not marker_arm and not strategy_only, "One native experiment per observer")
        sys.path.insert(0, str(ROOT/"native"))
        import stage_frontier
        files = stage_frontier.overlay(source/MOD, scripts[2], run_id, frontier)
    elif muster:
        files = muster_window(scripts[2], scripts[0], run_id, years, strategy_only=strategy_only,
                              marker_arm="control" if marker_arm is None else marker_arm)
    elif scenarios:
        # Script-only research never installs routine ship permissions.
        files = {'events/sihai_start.txt': scripts[2]}
    else:
        files = overrides(*scripts, run_id)
    if scenarios:
        import scenario_intel228, scenario_persona228, scenario_memory228
        start = 'events/sihai_start.txt'
        anchor = 'log = "SIHAI START 1.1.0 single player"'
        require(files.get(start, '').count(anchor) == 1, "Missing unique scenario header")
        resume = 'log = "SIHAI NATIVE RESUME 1.1.0"'
        require(files[start].count(resume)==1 and 'sh228_trial' not in files[start],
                "Missing unique load boundary or duplicate scenario suite")
        files[start] = files[start].replace(
            anchor, anchor+'\n        log = "SIHAI228 SUITE"'
            '\n        set_timed_global_flag = { flag = sh228_trial days = 65 }'
        ).replace(resume, resume+'\n        remove_global_flag = sh228_trial')
        for suite in (scenario_intel228, scenario_persona228, scenario_memory228):
            options = {'muster': muster, 'baseline': not strategy_only} if suite is scenario_persona228 else {}
            for name, body in suite.scripts(**options).items():
                require(name not in files and not (source / MOD / name).exists(), "Scenario file collision")
                # A child called with explicit scopes gets ROOT and FROM.
                # The parent's saved event targets disappeared on 4.6.2.
                if name.startswith('events/'):
                    for tag, previous in (('shmemory228', ('memory_actor','memory_peer')),
                                          ('shpersona228', ('persona_peer',))):
                        if 'namespace = '+tag not in body:
                            continue
                        parent, boundary, child = body.partition('id = '+tag+'.3\n')
                        require(boundary and parent.count('id = '+tag+'.3 scopes =')==1
                                and 'exists = from' in child and 'is_same_value = from' in child
                                and not any('event_target:sh228_'+p in child for p in previous),
                                'Recheck explicit player/peer event handoff '+tag)
                files[name] = body
    # Check the finished overlay, not just the source events. event_spans
    # stops at an event's first matching brace and skips stray closing braces.
    for name, text in files.items():
        depth = 0
        for line_number, line in enumerate(masked(text).splitlines(), 1):
            for token in line:
                depth += (token == "{") - (token == "}")
                if depth < 0:
                    raise ValueError(f"Unmatched closing brace in {name} line {line_number}")
        require(depth == 0, "Unclosed script block in " + name)
    out.mkdir(mode=0o700)
    for name, text in files.items():
        target = out / MOD / name
        target.parent.mkdir(parents=True, exist_ok=True)
        with target.open("xb") as handle:
            handle.write(text.encode("utf-8"))
    print("SIHAI228 SCRIPT ONLY" if scenarios and not (muster or frontier) else "SIHAI_RC29_RUN=" + run_id)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("observer", type=Path)
    parser.add_argument("--out", required=True, type=Path)
    parser.add_argument("--muster-once", action="store_true",
                        help="Isolated trial only. Consider one corvette in a normal review. No extra evaluations.")
    parser.add_argument("--muster-years", type=int, default=1,
                        help="Bound the isolated trial window (1 to 50 years, less ten days).")
    parser.add_argument("--marker-arm", choices=("control", "treatment"),
                        help="Keep zero unchanged (default) or test zero to one in the same natural review.")
    parser.add_argument("--scenarios", action="store_true",
                        help="Run private first-year persona, intel and memory probes. Without --muster-once, scripts only.")
    selection = parser.add_mutually_exclusive_group()
    selection.add_argument("--strategy-only", action="store_true",
                           help="Use strategic signals alone (the default for --muster-once).")
    selection.add_argument("--include-baseline", action="store_true",
                           help="Also allow the old first-year interface check to use the single change.")
    parser.add_argument("--frontier", choices=("control","once","claim-control","claim-once","survey-control","survey-once"),
                        help="Private trial of the original outpost or claim ranking. Excludes ship trials.")
    args = parser.parse_args()
    if args.include_baseline and not args.muster_once:
        parser.error("The first-year check requires --muster-once")
    try:
        stage(args.observer, args.out, muster=args.muster_once, years=args.muster_years,
              strategy_only=args.strategy_only or (args.muster_once and not args.include_baseline),
              marker_arm=args.marker_arm, scenarios=args.scenarios, frontier=args.frontier)
    except (OSError, ValueError) as error:
        parser.error(str(error))
