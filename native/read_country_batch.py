"""Read an isolated Mac observer run from a new 2200.1.1 game.

    python3 -B native/read_country_batch.py RUN

Only reads plugin.log, user/logs/game.log and optional exit.txt. Prints JSON.
Schema 4 and later require a common isolated copy ID and a unique daily
slot. Schema 5 identifies unique pre-existing pairs. Schema 6 compares
the first subsequent batch without inferring an order ID or payment.
Mandate 5 adds an independent routine test, never a mobilization PUSH.
Mandate 6 selects at most one routine candidate from one day's ordered list.
Repeated launches of one copy still cannot be distinguished.
"""

import argparse
from collections import Counter, defaultdict
import json
from pathlib import Path
import re
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
from read_natural import receipt as natural_report
from read_muster import receipt as muster_report


MARKERS = {"PROBE1": "probe", "SAVE1": "save", "PUSH1": "push",
           "DEADLINE1": "deadline", "AUTHORIZE1": "order"}
EFFECT = re.compile(r"\[([0-9]{4})\.([0-9]{1,2})\.([0-9]{1,2})\] Log effect, "
                    r".*?\. (?=SIHAI(?:[0-9]+)? )")
SPENDING = re.compile(r"\[([0-9]{4})\.([0-9]{1,2})\.([0-9]{1,2})\] Log trigger, "
                      r"file: common/ai_budget/01_alloys_budget\.txt line: [0-9]+\. ")


def muster_effects(log):
    # These logs come from different engine consumers. A trigger read
    # is never a payment or the monthly country event itself.
    for line in log:
        if any(key in line for key in (". SIHAI220 ", ". SIHAI166 PUSH ", ". SIHAI166 SAVE ",
                                       ". SIHAI166 END ", ". SIHAI MASTER mobilize ")):
            match = EFFECT.search(line)
        elif ". SIHAI166 READ push " in line or ". SIHAI223 READ floor " in line:
            match = SPENDING.search(line)
        else:
            continue
        if match:
            year, month, day = map(int, match.groups())
            if year >= 2200 and 1 <= month <= 12 and 1 <= day <= 30:
                yield 2 + (year-2200)*360 + (month-1)*30 + day-1, line[match.end():].rstrip()


HEADER = re.compile(r"BATCH mode=(observe|domestic-once|natural-once|muster-once) version=9281(?: schema=([23456]))?")
RECHECK = re.compile(r"RECHECK source=([0-9]+) tick=([0-9]+) country=([0-9]+) "
                     r"(?:missing=(gap|context|payer|witness|unreadable)|"
                     r"design=([0-9]+) queue=([0-9]+) slot=([0-9]+) "
                     r"total=([0-9]+) builds=([0-9]+) pairs=([0-9]+) "
                     r"same_builds=([0-9]+) same_pairs=([0-9]+) run=([1-9][0-9]{15}))")
BASELINE = re.compile(r"BASELINE tick=([0-9]+) country=([0-9]+) design=([0-9]+) "
                      r"queue=([0-9]+) demand_slot=([0-9]+)")
RUN_ID = re.compile(r"[1-9][0-9]{15}")
MARKER = re.compile(r"(SIHAI NATIVE|SIHAI169 HOLD|SIHAI169 PURPOSE) (\w+)"
                    r"(?: slot=([0-5][0-9]|6[0-4]))?(?: peer=([1256]))? country=(.+)")
PURPOSES = {1: "response", 2: "hidden", 4: "frontier"}
TEST_PURPOSES = {**PURPOSES, 8: "routine"}
VETOES = {0: "none", 1: "sihai_ineligible", 2: "paused_or_cooldown",
          3: "other_priority", 4: "defence_alert_withdrawn", 5: "no_longer_hidden",
          6: "frontier_direction_invalid", 7: "invalid_motive", 8: "defence_peer_invalid",
          9: "defence_ticket_mismatch", 10: "missing_or_incompatible_ship_material",
          11: "postwar_fleet_handoff"}
MANDATE_START = r"MANDATE tick=([0-9]+) country=([0-9]+)"
PEER_FIELDS = r" selected=([01256]) peer_ticket=([012567])"
APPROVAL_FIELDS = r" material=([01248]|15) approved_material=([01248]|15)"
MANDATE = re.compile(MANDATE_START + r" live=([0-7]) ticket=([0-7])")
MANDATE_PEER = re.compile(MANDATE.pattern + PEER_FIELDS)
MANDATE_INPUT = re.compile(MANDATE_PEER.pattern + r" material=([0-9]|1[0-5])")
MANDATE_APPROVAL = re.compile(MANDATE_PEER.pattern + APPROVAL_FIELDS)
# Parse mixed masks to preserve the diagnostic, then reject them as a purpose.
MANDATE_TEST = re.compile(MANDATE_START + r" live=([0-9]|1[0-5]) ticket=([0-9]|1[0-5])"
                          + PEER_FIELDS + APPROVAL_FIELDS)
PEERS = {0: None, 1: "A_ai", 2: "A_player", 5: "B_ai", 6: "B_player", 7: "invalid"}
BITS = "probe order push deadline conflict grant minister valid".split()
COUNTRY = "tick country wars original_pending original_builds original_pairs".split()
BATCH = ("tick main count ai resolved sets names stellar probe grants ministers "
         "original_pairs").split()
UINT32_MAX = (1 << 32) - 1
UINT64_MAX = (1 << 64) - 1
SKIPS = {"context", "ambiguous_batch", "sample", "owner_or_war", "minister", "mandate", "reason",
         "unknown_inbox", "occupied_inbox", "unknown_strategy_list", "no_strategy_entries",
         "permission_spent_or_missing", "run", "drift",
         "recheck_campaign", "recheck_pause", "recheck_priority", "recheck_alert",
         "recheck_exposed", "recheck_frontier", "recheck_reason", "recheck_peer", "prior_inbox",
         "recheck_ticket", "recheck_material", "recheck_handoff"}


def unsigned(text, maximum=UINT32_MAX):
    if not re.fullmatch(r"(?:0|[1-9][0-9]{0,19})", text):
        raise ValueError("Malformed unsigned log field")
    value = int(text)
    if value > maximum:
        raise ValueError("Unsigned log field outside native range")
    return value


def pending_counts(valid, total, builds, pairs):
    # An unreadable native view returns an entirely zero-initialized Pending.
    if not valid:
        return total == builds == pairs == 0
    return pairs <= builds and builds + pairs <= total <= 256


def log_path(root, name):
    path = root
    for part in Path(name).parts:
        path /= part
        if path.is_symlink():
            raise ValueError(f"Linked log path: {name}")
    return path


def adjacent_defence(lines, stamp, actor):
    """Read just PUSH -> named handoff immediately before this probe.

    A monthly recheck with no new handoff has no known target here. Never
    carry a neighbour forward from an earlier decision by the same empire.
    """
    messages = []
    for line in lines:
        dated = EFFECT.search(line)
        if not dated or tuple(map(int, dated.groups())) != stamp:
            return None
        messages.append(line[dated.end():].rstrip("\r\n"))
    if messages[0] != "SIHAI166 PUSH country="+actor:
        return None
    handoff = re.fullmatch(r"SIHAI166 (ANNUAL|HANDOFF|FOLLOW) push country=([^=]+) target=([^=]+)", messages[1])
    if not handoff or handoff[2] != actor or handoff[3] == actor:
        return None
    if any(s.strip() != s or s in {"不明帝国", "Unknown Empire", "<gone>"} or
           re.search(r"[\[\]\x00-\x1f]", s) for s in handoff.groups()[1:]):
        return None
    return {"marker": handoff[1], "script_target_name": handoff[3]}


def adjacent_review(line, stamp, actor):
    """Today's fresh review, not yesterday's approval or defence target."""
    dated = EFFECT.search(line)
    if not dated or tuple(map(int, dated.groups())) != stamp:
        return None
    match = re.fullmatch(r"SIHAI207 REVIEW (market|monthly|final) country=([^=]+)",
                         line[dated.end():].rstrip("\r\n"))
    if (not match or match[2] != actor or actor.strip() != actor
            or actor in {"不明帝国", "Unknown Empire", "<gone>"}
            or re.search(r"[\[\]\x00-\x1f]", actor)):
        return None
    return match[1]


def script_counts(root, issues, probes=None, runs=None, schema=None, *, version=None, routines=None):
    counts = defaultdict(Counter)
    starts = []
    holds = []
    decisions = defaultdict(Counter)
    peer_tickets = {}
    nearby = {}
    deferred = {}
    last = ("", "")
    current = None
    activated = set()
    withdrawn = set()
    passive = set()
    probe_line = None
    broken_test = set()
    previous = 0
    with log_path(root, "user/logs/game.log").open(encoding="utf-8-sig") as log:
        for line_no, line in enumerate(log, 1):
            preceding, last = last, (last[1], line)
            if not line.endswith("\n"):
                issues.append("Incomplete final line in game.log; ignored")
                continue
            if not any(key in line for key in (". SIHAI169 HOLD ", ". SIHAI169 PURPOSE ",
                                                ". SIHAI START ", ". SIHAI NATIVE ")):
                continue
            date = EFFECT.search(line)
            if not date:
                issues.append(f"game.log line {line_no}: expected dated script effect")
                continue
            year, month, day = map(int, date.groups())
            message = line[date.end():].rstrip("\r\n")
            if message in ("SIHAI START 1.1.0 single player", "SIHAI NATIVE RESUME 1.1.0"):
                if message.startswith("SIHAI NATIVE RESUME "):
                    issues.append("Reloaded game; cannot align a fresh-game tick sequence")
                starts.append((year, month, day))
                continue
            if message.startswith("SIHAI NATIVE RUN"):
                run = message.removeprefix("SIHAI NATIVE RUN id=")
                if (not RUN_ID.fullmatch(run) or starts != [(2200, 1, 1)] or previous
                        or (year, month, day) != (2200, 1, 1)):
                    issues.append(f"game.log line {line_no}: invalid or misplaced isolated copy ID")
                    run = None
                if runs is not None:
                    runs.append(run)
                previous = 2
                continue
            marker = MARKER.fullmatch(message)
            if (not marker or year < 2200
                    or not 1 <= month <= 12 or not 1 <= day <= 30):
                issues.append(f"game.log line {line_no}: invalid marker or date")
                continue
            tick = 2 + 360 * (year - 2200) + 30 * (month - 1) + day - 1
            if not starts or tick < previous:
                issues.append(f"game.log line {line_no}: marker outside a continuous timeline")
            previous = tick
            kind, label, number, peer, name = marker.groups()
            if peer and (kind, label) != ("SIHAI169 PURPOSE", "response"):
                issues.append(f"game.log line {line_no}: unexpected defence ticket")
                continue
            if kind == "SIHAI NATIVE" and label == "WITHDRAW1":
                key = (tick, int(number) if number else None, name)
                # A STOP can arrive after another empire's sample. Never
                # attribute it to whichever country happened to log last.
                if (schema not in (5, 6) or not key[1] or key in withdrawn or key not in decisions
                        or decisions[key]["PROBE1"] != 1):
                    issues.append(f"game.log line {line_no}: withdrawal without a unique active sample")
                else:
                    withdrawn.add(key)
                current = None
                continue
            if kind == "SIHAI NATIVE" and label in ("PROBE1", "ACTIVATE1"):
                slot = int(number) if number is not None else None
                current = (tick, slot, name)
                probe_line = line_no
                # ACTIVATE1 replaces today's idle context, even when no
                # adjacent name is available. No search by displayed name.
                if slot:
                    nearby[current] = adjacent_defence(preceding, (year, month, day), name)
                    deferred[current] = adjacent_review(preceding[-1], (year, month, day), name)
                if current in withdrawn:
                    issues.append(f"game.log line {line_no}: revived a withdrawn sample")
                if label == "ACTIVATE1":
                    if (slot is None or current in activated
                            or decisions.get(current) != Counter({"PROBE1": 1})):
                        issues.append(f"game.log line {line_no}: activation without a unique idle probe")
                    activated.add(current)
                    continue
            elif (number is not None or current is None or
                  (current[0], current[2]) != (tick, name)):
                issues.append(f"game.log line {line_no}: decision outside its probe")
                current = None
                continue
            if kind == "SIHAI NATIVE" and label == "PASSIVE1":
                if (current in passive or current in withdrawn or not current[1]
                        or list(decisions[current]) != ["PROBE1", "PUSH1"]):
                    issues.append(f"game.log line {line_no}: passive watch outside a fresh push")
                else:
                    passive.add(current)
            elif kind == "SIHAI169 HOLD":
                holds.append(line.rstrip("\r\n"))
                decisions[current]["hold:"+label] += 1
            elif kind == "SIHAI169 PURPOSE":
                if label == "routine":
                    if probe_line != line_no - 1:
                        broken_test.add(current)
                elif label not in PURPOSES.values():
                    issues.append(f"game.log line {line_no}: unrecognized campaign purpose")
                if peer:
                    peer_tickets[current] = PEERS[int(peer)]
                decisions[current]["purpose:"+label] += 1
            elif label in MARKERS:
                if (label == "AUTHORIZE1" and decisions[current]["purpose:routine"]
                        and probe_line != line_no - 2):
                    broken_test.add(current)
                counts[tick][label] += 1
                decisions[current][label] += 1
            else:
                issues.append(f"game.log line {line_no}: unknown marker")
    if starts != [(2200, 1, 1)]:
        issues.append("Expected exactly one SIHAI START at 2200.1.1; tick alignment uncertain")
    # A second callback can only continue an empty sample. It is not a
    # second native country, and does not extend the lifetime of the first.
    pushes = []
    for (tick, slot, name), marks in decisions.items():
        reasons = sorted(k[5:] for k in marks if k.startswith("hold:"))
        purposes = [k for k in marks if k.startswith("purpose:")]
        key = (tick, slot, name)
        after_idle = key in activated
        purpose = purposes[0][8:] if len(purposes) == 1 else None
        paused_save = (list(marks) == ["PROBE1", "SAVE1", "hold:paused", "DEADLINE1"]
                       and max(marks.values()) == 1)
        probe = {"tick": tick, "slot": slot, "script_name": name,
                 "marks": marks, "purpose": purpose, "after_idle": after_idle,
                 "peer_ticket": peer_tickets.get(key),
                 "adjacent_defence": (nearby.get(key) if purpose == "response"
                                      and key in peer_tickets else None),
                 "withdrawn": key in withdrawn, "paused_save": paused_save}
        if probes is not None:
            probes.append(probe)
        if "purpose:routine" in marks:
            # A separate diagnostic decision never explains a natural PUSH.
            # Keep even contradictory evidence out of mobilization statistics.
            valid = (schema == 6 and version in (5, 6) and slot and not after_idle
                     and key not in broken_test and key not in passive and key not in peer_tickets
                     and name.strip() == name and name not in {"不明帝国", "Unknown Empire", "<gone>"}
                     and not re.search(r"[\[\]\x00-\x1f]", name)
                     and list(marks) == ["PROBE1", "purpose:routine", "AUTHORIZE1"]
                     and max(marks.values()) == 1)
            if not valid:
                issues.append(f"tick {tick} slot {slot}: invalid independent routine test sequence")
            if routines is not None:
                routines.append({"tick": tick, "slot": slot, "script_name": name,
                                 "state": "authorized" if valid else "ambiguous",
                                 "purpose": "routine", "withdrawn": probe["withdrawn"]})
            continue
        if paused_save:
            continue
        if slot is not None and (marks["PROBE1"] != 1 or max(marks.values()) > 1
                or (after_idle and marks["PUSH1"] + marks["SAVE1"] != 1)
                or (not marks["PUSH1"] and list(marks) not in
                    (["PROBE1"], ["PROBE1", "SAVE1", "DEADLINE1"]))):
            issues.append(f"tick {tick} slot {slot}: incomplete or duplicate script probe")
        if not (marks["PUSH1"] or marks["AUTHORIZE1"] or reasons or purposes):
            continue
        # The script emits the decision after its own sample. An earlier
        # order with matching daily totals cannot establish that sequence.
        authorized = ["PROBE1", "PUSH1", "DEADLINE1", *purposes, "AUTHORIZE1"]
        needs_purpose = slot is not None or schema in (3, 4, 5, 6)
        if (not name.strip() or name in {"不明帝国", "Unknown Empire", "<gone>"} or "[" in name
                or marks["PROBE1"] != 1 or marks["PUSH1"] != 1 or max(marks.values()) > 1
                or marks["SAVE1"] or len(purposes) > 1 or (purposes and not marks["AUTHORIZE1"])
                or (marks["AUTHORIZE1"] and list(marks) != authorized)
                or (marks["AUTHORIZE1"] and needs_purpose and purpose not in PURPOSES.values())):
            state = "ambiguous"
            issues.append(f"tick {tick}: conflicting or unidentifiable script decision")
        elif marks["AUTHORIZE1"]:
            state = "authorized"
        else:
            state = "held" if reasons else "unexplained"
        push = {"tick": tick, "slot": slot, "script_name": name, "state": state,
                "withdrawn": probe["withdrawn"], "after_idle": after_idle,
                "failed_checks": reasons, "purpose": purpose}
        if deferred.get(key):
            push["deferred_review"] = deferred[key]
        if key in passive:
            push["passive_refit_watch"] = True
            if "refit_handoff" in reasons:
                issues.append(f"tick {tick}: active fleet handoff reported as passive")
        if (probe["withdrawn"] and state == "authorized" and purpose == "response"
                and probe["peer_ticket"]):
            # A closed slot has no native match. Keep only what this script
            # approval recorded, including a null target on a later review.
            probe["script_defence_at_approval"] = push["script_defence_at_approval"] = {
                "peer_ticket": probe["peer_ticket"], "adjacent_defence": probe["adjacent_defence"]}
        pushes.append(push)
    return counts, holds, pushes


def script_hold_summary(pushes):
    """Count decisions at sample time, independently of subsequent withdrawals."""
    counts = Counter()
    held = concurrent = legacy = legacy_only = 0
    for push in pushes:
        if push["state"] != "held":
            continue
        held += 1
        checks = set(push["failed_checks"])
        # Older overlays emitted this for any failure of sh166_push_live,
        # often alongside a specific HOLD. It does not establish expiry.
        if "expired_plan" in checks:
            checks.remove("expired_plan")
            legacy += 1
            legacy_only += not checks
        counts.update(sorted(checks))
        concurrent += len(checks) > 1
    return {"held_pushes": held, "by_check": dict(sorted(counts.items())),
            "multiple_specific_checks": concurrent,
            "legacy_push_live_failed": legacy, "legacy_only": legacy_only}


def outstanding(script, probes, rows, issues):
    """Reconcile an explicitly closed slot only if no native row contests it.

    Keep the original totals for the audit. A withdrawal cannot erase a
    native decision or explain a different country's missing response.
    """
    expected = {tick: marks.copy() for tick, marks in script.items()}
    issued = Counter((p["tick"], p["slot"]) for p in probes)
    observed = {(tick, r["slot"]) for tick, batch in rows.items() for r in batch if "slot" in r}
    active, closed = [], []
    for p in probes:
        if not p["withdrawn"]:
            active.append(p)
            continue
        key = p["tick"], p["slot"]
        conflict = issued[key] != 1 or key in observed
        withdrawal = {"tick": key[0], "slot": key[1], "script_name": p["script_name"],
                      "markers": dict(p["marks"]), "conflict": conflict}
        if "script_defence_at_approval" in p:
            withdrawal["script_defence_at_approval"] = p["script_defence_at_approval"]
        closed.append(withdrawal)
        if conflict:
            issues.append(f"tick {key[0]} slot {key[1]}: withdrawal conflicts with another record")
            active.append(p)
            continue
        for marker in MARKERS:
            expected[p["tick"]][marker] -= p["marks"][marker]
    return expected, active, closed


def check_peer(row, selected, ticket, issues):
    # The ticket was set at approval. Both fields are read by the native
    # observer. They identify a selection window, never a country handle.
    defence = row["purpose"] == "response"
    if row["purpose"] == "routine":
        # A live neighbour selection is incidental. A defence approval is not.
        if ticket or row["veto"] not in (0, 1, 2, 3, 11):
            issues.append(f"tick {row['tick']} country {row['country']}: incompatible routine ticket or veto")
        return
    if defence or ticket:
        row["peer_window"] = {"approval": PEERS[ticket], "initial": PEERS[selected]}
    # Campaign, pause and priority preempt the purpose checks. A withdrawn
    # defensive alert also wins before the selection is considered.
    veto = row["veto"]
    if veto in (1, 2, 3, 10, 11) or (defence and veto == 4):
        return
    if defence:
        valid = {8 if not selected else (9 if selected != ticket else 0)}
    elif ticket:
        valid = {9}
    else:
        valid = {0, 5} if row["purpose"] == "hidden" else {0, 6}
    if veto not in valid:
        issues.append(f"tick {row['tick']} country {row['country']}: inconsistent defence ticket veto")


def native_counts(root, issues, mandates=None):
    mode = schema = None
    domestic = []
    rows = defaultdict(list)
    batches = {}
    open_tick = last_batch = domestic_tick = None
    if mandates is None:
        mandates = {}
    version = pending = baseline_for = None
    with log_path(root, "plugin.log").open(encoding="utf-8-sig") as log:
        for line_no, line in enumerate(log, 1):
            if not line.endswith("\n"):
                issues.append("Incomplete final line in plugin.log; ignored")
                continue
            if "SH_MUSTER " in line:
                mandates.setdefault("muster", []).append((line_no, line.rstrip().partition("SH_MUSTER ")[2]))
                continue
            if "SH_NATURAL " in line:
                mandates.setdefault("natural", []).append((line_no, line.rstrip().partition("SH_NATURAL ")[2]))
                continue
            permit = re.search(r"\bSH_TRIAL routine_permitted=([01])\s*$", line)
            if permit:
                if "routine_permitted" in mandates:
                    issues.append("Repeated routine permission header")
                mandates["routine_permitted"] = bool(int(permit[1]))
                continue
            refused = re.search(r"\bSH_TRIAL rejected=([a-z_]+)\s*$", line)
            if refused:
                raise ValueError(f"Native startup refused before play: {refused[1]}")
            _, sep, message = line.rstrip().partition("SIHAI ")
            if not sep or not message:
                continue
            kind, *tokens = message.split()
            if pending is not None and kind != "COUNTRY":
                issues.append(f"plugin.log line {line_no}: expected COUNTRY after MANDATE")
                pending = None
            if kind == "BASELINE":
                mark = BASELINE.fullmatch(message)
                try:
                    if (baseline_for is None or not mark or mark[1] != str(baseline_for["tick"])
                            or mark[2] != str(baseline_for["country"])):
                        raise ValueError
                    baseline_for["existing_pair"] = {
                        "design": unsigned(mark[3], UINT32_MAX - 1),
                        "queue": unsigned(mark[4], UINT32_MAX - 1),
                        "demand_slot": unsigned(mark[5], (1 << 31) - 1),
                    }
                except ValueError:
                    issues.append(f"plugin.log line {line_no}: invalid or misplaced BASELINE")
                baseline_for = None
                continue
            if baseline_for is not None:
                issues.append(f"plugin.log line {line_no}: missing BASELINE after unique original pair")
                baseline_for = None
            if kind == "MANDATE":
                domestic_tick = None
                if re.fullmatch(r"MANDATE version=[1-6]", message):
                    new_version = int(message[-1])
                    if (version or schema not in (2, 3, 4, 5, 6) or rows or batches or domestic
                            or (new_version >= 2 and schema < 5) or (new_version >= 4 and schema != 6)):
                        issues.append(f"plugin.log line {line_no}: misordered mandate header")
                    version = new_version
                    continue
                fmt = {2: MANDATE_PEER, 3: MANDATE_INPUT, 4: MANDATE_APPROVAL,
                       5: MANDATE_TEST, 6: MANDATE_TEST}
                mark = fmt.get(version, MANDATE).fullmatch(message)
                if not version or not mark:
                    issues.append(f"plugin.log line {line_no}: missing header or malformed mandate")
                    continue
                pending = mark.groups()
                continue
            if kind == "RECHECK":
                mark = RECHECK.fullmatch(message)
                if (schema != 6 or mode != "domestic-once" or not mark or "recheck" in mandates
                        or domestic_tick is None or mark[2] != str(domestic_tick)):
                    issues.append(f"plugin.log line {line_no}: unexpected or malformed RECHECK")
                else:
                    mandates["recheck"] = message
                domestic_tick = None
                continue
            if kind == "DOMESTIC":
                domestic.append(line.rstrip("\r\n"))
                # finish() runs synchronously just after its BATCH, before
                # another COUNTRY or BATCH can open a new observation.
                if domestic_tick is None or not message.startswith(f"DOMESTIC tick={domestic_tick} "):
                    issues.append(f"plugin.log line {line_no}: DOMESTIC outside its BATCH")
                continue
            if kind not in ("COUNTRY", "BATCH"):
                continue
            domestic_tick = None
            if message.startswith("BATCH mode="):
                header = HEADER.fullmatch(message)
                if schema or not header:
                    raise ValueError("Repeated or unsupported observer header")
                mode, schema = header[1], int(header[2] or "1")
                if schema == 1 and mode != "observe":
                    raise ValueError("Unexpected legacy mode")
                continue
            if not schema:
                raise ValueError("Missing observer header before records")
            bits = BITS + (["save", "proof"] if schema >= 2 else [])
            keys = (COUNTRY + bits + (["slot"] if schema >= 3 else [])
                    if kind == "COUNTRY" else BATCH)
            # Keep copy IDs as strings throughout, including JSON output.
            # An absent ID must not erase other usable native measurements.
            if schema >= 4 and kind == "COUNTRY":
                keys.append("veto")
                run = tokens.pop()[4:] if tokens and tokens[-1].startswith("run=") else None
                if (not RUN_ID.fullmatch(run or "") or not tokens or not tokens[-1].startswith("slot=")):
                    issues.append(f"plugin.log line {line_no}: missing or invalid isolated copy ID")
                    mandates["invalid_run"] = True
            try:
                raw = dict(token.split("=", 1) for token in tokens)
                branch = raw.pop("branch")
                if len(tokens) != len(keys) + 1 or set(raw) != set(keys) or branch not in ("1", "N"):
                    raise ValueError
                row = {key: unsigned(value, UINT64_MAX if key == "tick" else UINT32_MAX)
                       for key, value in raw.items()}
                if "veto" in row and (row["veto"] not in VETOES or not tokens[-2].startswith("veto=")
                                      or (row["veto"] == 8 and schema < 5)
                                      or (row["veto"] == 9 and version not in (2, 3, 4, 5, 6))
                                      or (row["veto"] == 10 and version not in (3, 4, 5, 6))
                                      or (row["veto"] == 11 and schema != 6)):
                    raise ValueError
                if row["tick"] < 2 or (kind == "COUNTRY" and
                        (row["country"] == UINT32_MAX or row.get("slot", 0) > 64
                         or any(row[key] > 1 for key in bits))):
                    raise ValueError
            except (ValueError, KeyError):
                issues.append(f"plugin.log line {line_no}: invalid {kind} record")
                pending = None
                continue
            tick = row["tick"]
            row["branch"] = branch
            if last_batch is not None and tick <= last_batch:
                issues.append(f"plugin.log line {line_no}: {kind} after a closed or later BATCH")
            if open_tick is not None and tick != open_tick:
                issues.append(f"plugin.log line {line_no}: COUNTRY tick {open_tick} not closed by its BATCH")
            if kind == "COUNTRY":
                if schema >= 4:
                    row["run"] = run
                if pending is not None:
                    at, payer, live, ticket, *peer = pending
                    pending = None
                    purposes = TEST_PURPOSES if version in (5, 6) else PURPOSES
                    # Preserve both sides of a disagreement even if it
                    # prevents attribution. Do not turn a motive bit mask
                    # with several bits set into an inferred order.
                    if (at == str(tick) and payer == str(row["country"]) and
                            (not row["order"] or live != ticket or int(live) not in purposes
                             or row.get("veto"))):
                        mandates.setdefault("exceptions", []).append({
                            "tick": tick, "country": row["country"], "order": row["order"],
                            "live_mask": int(live), "ticket_mask": int(ticket),
                            "live": purposes.get(int(live)), "approved": purposes.get(int(ticket)),
                            "selected": int(peer[0]) if peer else None,
                            "peer_ticket": int(peer[1]) if peer else None,
                            "material_mask": int(peer[2]) if len(peer) >= 3 else None,
                            "approved_material": int(peer[3]) if len(peer) == 4 else None,
                            "veto": row.get("veto"),
                        })
                    if (at != str(tick) or payer != str(row["country"]) or not row["order"]
                            or live != ticket or int(live) not in purposes):
                        issues.append(f"tick {tick}: invalid or mismatched campaign mandate")
                    else:
                        row["purpose"] = purposes[int(live)]
                        if version in (3, 4, 5, 6) and schema >= 5:
                            row["material_mask"] = int(peer[2])
                            compatible = row["material_mask"] == 1
                            if version in (4, 5, 6):
                                row["approved_material"] = int(peer[3])
                                compatible = (row["material_mask"] in (1, 2, 4, 8)
                                              and row["material_mask"] == row["approved_material"])
                                if row["purpose"] == "routine" and not compatible:
                                    issues.append(f"tick {tick}: invalid or mismatched routine materials")
                            # Campaign, pause and national priorities are
                            # evaluated before the release material.
                            if row["veto"] not in (1, 2, 3) and (
                                    (not compatible) != (row["veto"] == 10)):
                                issues.append(f"tick {tick}: inconsistent ship material veto")
                        if peer and schema >= 5:
                            check_peer(row, int(peer[0]), int(peer[1]), issues)
                elif version and row["order"]:
                    issues.append(f"tick {tick}: missing live motive for a script order")
                open_tick = tick
                rows[tick].append(row)
                if schema >= 5 and row["original_pairs"] == 1:
                    baseline_for = row
            else:
                open_tick = None
                if tick in batches:
                    issues.append(f"tick {tick}: duplicate BATCH")
                else:
                    batches[tick] = row
                    domestic_tick = tick
                last_batch = max(last_batch or 0, tick)
    if not schema:
        raise ValueError("Missing observer header")
    mandates["version"] = version
    if schema == 6 and version not in (3, 4, 5, 6):
        issues.append("Schema 6 requires the release material and defence ticket records")
    if pending is not None:
        issues.append("Unterminated MANDATE")
    if baseline_for is not None:
        issues.append("Unterminated original pair without BASELINE")
    if (mode == "domestic-once" or schema >= 3) and not version:
        issues.append("Trial without an independent campaign purpose record")
    if open_tick is not None:
        issues.append(f"tick {open_tick}: unterminated COUNTRY group")
    if mode not in ("natural-once", "muster-once") and (not batches or next(iter(batches)) != 2):
        issues.append("Expected first BATCH at tick 2; tick alignment uncertain")
    return mode, schema, rows, batches, domestic


def domestic_record(line):
    match = re.fullmatch(r"tick=([0-9]+) country=([0-9]+) (.+)", line.partition("SIHAI DOMESTIC ")[2])
    if not match:
        raise ValueError
    tick = unsigned(match[1], UINT64_MAX)
    payer = unsigned(match[2], UINT32_MAX - 1)
    event = match[3]
    skip = re.fullmatch(r"skip=([a-z_]+) grants=([0-9]+)", event)
    if skip and skip[1] in SKIPS:
        return tick, payer, "skip", (skip[1], unsigned(skip[2], 4096))
    entry = re.fullmatch(r"attempt=1 before=0 entries=([1-9][0-9]*)", event)
    if entry:
        return tick, payer, "attempt", unsigned(entry[1], 4096)
    pair = re.fullmatch(r"outcome=pending_pair design=([0-9]+) queue=([0-9]+) slot=([0-9]+)", event)
    if pair:
        return tick, payer, "pending_pair", {
            "design": unsigned(pair[1], UINT32_MAX - 1),
            "queue": unsigned(pair[2], UINT32_MAX - 1),
            "slot": unsigned(pair[3], (1 << 31) - 1),
        }
    if event == "outcome=identity_changed":
        return tick, payer, "identity_changed", None
    result = re.fullmatch(r"outcome=(empty|unconfirmed) valid=([01]) after=([0-9]+) "
                          r"builds=([0-9]+) pairs=([0-9]+)", event)
    if result:
        valid, total, builds, pairs = map(unsigned, result.groups()[1:])
        # The exact two-command case has a dedicated receipt with identifiers.
        if (pending_counts(valid, total, builds, pairs)
                and (result[1] == "empty") == (valid == 1 and total == 0)
                and (total, builds, pairs) != (2, 1, 1)):
            return tick, payer, result[1], {
                "valid": bool(valid), "total": total, "builds": builds, "pairs": pairs}
    raise ValueError


def routine_choice(tick, granted, payer):
    """Reconstruct the diagnostic choice from COUNTRY order, never slot order."""
    chosen = next((r for r in granted if not r["veto"] and not r["original_pending"]), None)
    # If every candidate was blocked, C++ names the last one only to
    # explain the refusal. It did not select that empire for an attempt.
    representative = chosen or granted[-1]
    candidates = []
    for row in granted:
        candidates.append({
            "country": row["country"], "slot": row["slot"],
            "original_pending": row["original_pending"],
            "initial_veto": VETOES[row["veto"]] if row["veto"] else None,
            "selection": ("provisional" if row is chosen else
                          "refusal_only" if row is representative else "not_selected"),
        })
    return representative, {
        "tick": tick, "candidates": candidates,
        "provisional_country": chosen["country"] if chosen else None,
        "expected_country": representative["country"], "reported_country": payer,
    }


def planner_receipt(lines, mode, rows, batches, script, issues, unknown, schema=None, *, version=None):
    """Tie an attempt to a single empty inbox. A pair still precedes settlement."""
    if mode == "observe":
        if lines:
            issues.append("Unexpected domestic trial in an observation-only run")
        return None
    attempt = outcome = pending = None
    entries = returned_counts = None
    skipped = Counter()
    refusals = []
    selection = None
    recorded = set()
    spent_tick = None
    for line in lines:
        try:
            tick, payer, event, data = domestic_record(line)
        except ValueError:
            issues.append("Malformed domestic record")
            continue
        if event not in ("skip", "attempt"):
            if attempt != (tick, payer) or outcome is not None:
                issues.append("Unexpected or unmatched domestic result")
                continue
            outcome = event
            if event == "pending_pair":
                pending = data
                returned_counts = {"valid": True, "total": 2, "builds": 1, "pairs": 1}
            else:
                returned_counts = data
            continue
        if attempt is not None or spent_tick is not None or tick in recorded:
            issues.append(f"tick {tick}: duplicate domestic decision or permission already claimed")
            continue
        countries = rows.get(tick, [])
        batch = batches.get(tick)
        granted = [r for r in countries if r["grant"]]
        if (not batch or not granted
                or batch["grants"] != len(granted)
                or any(r["branch"] != batch["branch"] for r in countries)):
            issues.append(f"tick {tick}: domestic decision lacks matching batch and payer")
            continue
        routine = (schema == 6 and version == 6 and
                   all(r.get("purpose") == "routine" for r in granted))
        if routine:
            if selection is not None:
                issues.append(f"tick {tick}: repeated routine candidate list")
                continue
            candidate, selection = routine_choice(tick, granted, payer)
        else:
            # Mixed, strategic and legacy batches still retain only the
            # last payer for diagnostics. Multiple grants must be refused.
            candidate = granted[-1]
        if candidate["country"] != payer:
            issues.append(f"tick {tick}: domestic decision disagrees with native candidate order")
            continue
        context = batch["branch"] == "1" and batch["main"] == 1
        ambiguous = ((len(granted) != 1 and not routine)
                     or batch["count"] != batch["ai"] or batch["sets"] != batch["ai"]
                     or any(r["probe"] != r["proof"] or r["order"] != r["grant"]
                            or (r["save"] and r["push"]) or not r["valid"]
                            or not r["minister"] or r["wars"] for r in countries))
        if event == "skip":
            reason, count = data
            if reason == "recheck_handoff" and schema != 6:
                issues.append(f"tick {tick}: unsupported postwar refusal")
            if count != len(granted) or (reason != "context" and
                    (not context or (reason == "ambiguous_batch") != ambiguous)):
                issues.append(f"tick {tick}: inconsistent domestic skip")
                continue
            if (reason not in {"context", "ambiguous_batch", "run", "sample"} and
                    (reason == "drift") != bool(candidate.get("veto"))):
                issues.append(f"tick {tick}: refusal disagrees with initial veto")
            if schema in (5, 6):
                if (reason not in {"context", "ambiguous_batch", "run", "sample", "drift"}
                        and (reason == "prior_inbox") != bool(candidate["original_pending"])):
                    issues.append(f"tick {tick}: refusal disagrees with original inbox")
                required = {"recheck_peer": "response", "recheck_alert": "response",
                            "recheck_frontier": "frontier", "recheck_exposed": "hidden"}
                if reason in required and candidate.get("purpose") != required[reason]:
                    issues.append(f"tick {tick}: {reason} outside a {required[reason]} decision")
            elif reason in {"prior_inbox", "recheck_peer", "recheck_ticket", "recheck_material"}:
                issues.append(f"tick {tick}: unsupported refusal for this observer version")
            skipped[reason] += 1
            # Only the routine shortlist can give a multi-grant refusal
            # an individual owner. Keep whole-batch failures separate.
            individual = count == 1 or (routine and reason not in {"ambiguous_batch", "context"})
            refusals.append({"tick": tick, "grants": count, "country": payer if individual else None,
                             "reason": reason})
            if reason == "permission_spent_or_missing":
                spent_tick = tick
        else:
            if candidate.get("veto"):
                issues.append(f"tick {tick}: attempt despite native veto")
            if (not context or ambiguous or candidate["original_pending"]
                    or script.get(tick, {}).get("AUTHORIZE1") != len(granted)):
                issues.append("Attempt lacks unique selection, matching authorizations or empty inbox")
            attempt = (tick, payer)
            entries = data
        recorded.add(tick)
    if attempt is not None and outcome is None:
        unknown.append("Attempt recorded without matching return; never replay")
    # Once claimed, all later grants are deliberately ignored by the plugin.
    cutoff = attempt[0] if attempt else spent_tick
    missing = [tick for tick,batch in batches.items() if batch["grants"] and tick not in recorded
               and (cutoff is None or tick <= cutoff)]
    if missing:
        unknown.append("Native grant without a skip or attempt record; never infer execution")
    return {"attempt_tick_country": attempt, "returned": outcome, "pending_identifiers": pending,
            "strategy_entries_before": entries, "pending_counts_after": returned_counts,
            "routine_selection": selection,
            "skipped": dict(skipped), "refusals": refusals, "unexplained_grant_ticks": missing}


def unreported_stellar_limit(batch, countries):
    # Only Stellar countries can contribute pairs or ministers without a
    # COUNTRY row. Each grant already accounts for one Stellar country.
    return min(batch["sets"] - len(countries), batch["stellar"] - batch["grants"])


def recheck_country(batch, countries, payer, missing, pairs):
    """Account for the payer in the same pass that produced the batch."""
    if missing in ("gap", "context"):
        return None
    reported = [r for r in countries if r["country"] == payer]
    remaining = batch["sets"] - len(countries)
    if missing == "payer":
        # The native count was zero OR greater than one. Only a full
        # roster rules out another occurrence of the handle.
        if len(reported) == 1 and remaining == 0:
            raise ValueError
        return None
    if len(reported) > 1 or (not reported and remaining <= 0):
        raise ValueError
    if reported:
        if missing == "unreadable" and reported[0]["valid"]:
            raise ValueError
        return reported[0]
    if missing != "witness":
        # A witnessed read without a probe consumed one unreported
        # Stellar position. An unreadable list contributes zero pairs.
        extra = unreported_stellar_limit(batch, countries) - 1
        known = sum(r["original_pairs"] for r in countries) + pairs
        if not known <= batch["original_pairs"] <= known + 128 * extra:
            raise ValueError
    return None


def next_inbox(receipt, message, schema, rows, batches, issues, unknown):
    """Compare the immediate subsequent sample only. Never infer settlement."""
    if not receipt or receipt["returned"] != "pending_pair":
        if message:
            issues.append("RECHECK without an originating pending pair")
        return None
    if schema < 6:
        return {"status": "unsupported"}
    if not message:
        unknown.append("No following inbox observation; the pair cannot be followed")
        return {"status": "unrecorded"}
    try:
        mark = RECHECK.fullmatch(message)
        if not mark:
            raise ValueError
        source, tick = (unsigned(mark[i], UINT64_MAX) for i in (1, 2))
        payer = unsigned(mark[3], UINT32_MAX - 1)
        batch = batches.get(tick)
        if (receipt["attempt_tick_country"] != (source, payer) or not batch
                or next((at for at in batches if at > source), None) != tick):
            raise ValueError
        expected = ("gap" if tick != source + 1 else
                    "context" if batch["branch"] != "1" or not batch["main"]
                    or batch["sets"] != batch["count"] else None)
        if expected != (mark[4] if mark[4] in ("gap", "context") else None):
            raise ValueError
        counts = None if mark[4] else tuple(map(unsigned, mark.groups()[7:12]))
        row = recheck_country(batch, rows.get(tick, []), payer, mark[4], counts[2] if counts else 0)
        if mark[4]:
            unknown.append(f"tick {tick}: next inbox unavailable ({mark[4]})")
            return {"tick": tick, "status": "unavailable", "reason": mark[4]}
        key = {field: unsigned(mark[i]) for i, field in enumerate(("design", "queue", "slot"), 5)}
        origin = [r for r in rows[source] if r["country"] == payer and r["grant"]]
        if (len(origin) != 1 or origin[0].get("run") != mark[13]
                or key != receipt["pending_identifiers"]):
            raise ValueError
        total, builds, pairs, similar, exact = counts
        if (not pending_counts(True, total, builds, pairs) or pairs > batch["original_pairs"]
                or not exact <= similar <= builds or exact > pairs):
            raise ValueError
        # A new script sample is not required. If there is one, both
        # records came from exactly the same read and must agree.
        if row is not None:
            if (not row["valid"] or (total, builds, pairs) !=
                    (row["original_pending"], row["original_builds"], row["original_pairs"])):
                raise ValueError
            existing = row.get("existing_pair")
            if existing:
                design_match = (existing["design"], existing["queue"]) == (key["design"], key["queue"])
                if (exact != int(design_match and existing["demand_slot"] == key["slot"])
                        or not int(design_match) <= similar <= builds - int(not design_match)):
                    raise ValueError
        status = ("empty" if not total else "no_matching_build" if not similar else
                  "repeated_design_queue" if similar > 1 else
                  "matching_pair" if exact else "build_without_matching_pair")
        return {"tick": tick, "status": status, "total": total, "builds": builds, "pairs": pairs,
                "same_design_queue": similar, "same_design_queue_and_slot": exact}
    except ValueError:
        issues.append("RECHECK disagrees with source, following batch or list counts")
        return {"status": "inconsistent"}


def link_probes(probes, rows, mismatches):
    """Pair by day+slot only. Compare each flag, not just per-day sums.

    Never infer a match for an unnumbered sample, even on a one-country
    day. Handles and display names can both recur on later dates.
    """
    left, right = defaultdict(list), defaultdict(list)
    for p in probes:
        left[p["tick"], p["slot"] or 0].append(p)
    for tick, countries in rows.items():
        for row in countries:
            right[tick, row["slot"]].append(row)
    matched = {}
    for tick, slot in sorted(left.keys() | right.keys()):
        samples = left[tick, slot]
        countries = right[tick, slot]
        if not slot or len(samples) != 1 or len(countries) != 1:
            mismatches.append({"tick": tick, "slot": slot, "script_probes": len(samples),
                               "native_rows": len(countries), "reason": "missing_or_ambiguous_slot"})
            continue
        p, row = samples[0], countries[0]
        marks = p["marks"]
        differences = [key for key, field in MARKERS.items() if marks[key] != row[field]]
        if p["purpose"] != row.get("purpose"):
            differences.append("purpose")
        if p.get("peer_ticket") != row.get("peer_window", {}).get("approval"):
            differences.append("peer_ticket")
        if not row["proof"] or row["grant"] != marks["AUTHORIZE1"]:
            differences.append("native_admission")
        if differences:
            mismatches.append({"tick": tick, "slot": slot, "fields": differences,
                               "country": row["country"], "script_name": p["script_name"]})
            continue
        matched[tick, row["country"]] = {
            "tick": tick, "slot": slot, "country": row["country"], "script_name": p["script_name"],
            "phase": ("routine" if p["purpose"] == "routine" else
                      "push" if row["push"] else "save" if row["save"] else "idle"),
            "paused_save": p.get("paused_save", False),
            "after_idle": p["after_idle"], "purpose": p["purpose"], "grant": row["grant"],
            "initial_veto": VETOES[row["veto"]] if row.get("veto") else None,
            "material_mask": row.get("material_mask"),
            "approved_material": row.get("approved_material"),
            "peer_window": row.get("peer_window"),
            "adjacent_defence": p.get("adjacent_defence"),
            "original_pending": row["original_pending"] if row["valid"] else None,
            "original_builds": row["original_builds"] if row["valid"] else None,
            "original_pairs": row["original_pairs"] if row["valid"] else None,
            "existing_pair": row.get("existing_pair"),
        }
    return matched


def check_run(schema, runs, rows, mandates, receipt, issues, unknown, *, withdrawn_only=False):
    native = Counter(row["run"] for countries in rows.values() for row in countries
                     if row.get("run") is not None)
    if schema < 4:
        status = "legacy_unverified"
        unknown.append("Legacy logs lack isolated copy verification; no cross-log attribution")
    elif len(runs) != 1 or runs[0] is None:
        status = "missing_or_invalid_script_id"
    elif withdrawn_only and not rows and not mandates.get("invalid_run"):
        # Only COUNTRY carries the native sample's copy ID. If nothing
        # survived until the callback we cannot compare the two IDs.
        status = "no_native_sample"
        unknown.append("No native sample for copy verification; no cross-log attribution")
    elif not native or mandates.get("invalid_run"):
        status = "missing_or_invalid_native_id"
    elif set(native) != {runs[0]}:
        status = "mismatch"
    elif receipt and receipt["skipped"].get("run"):
        status = "native_rejected"
    else:
        status = "matched"
    if schema >= 4 and status not in ("matched", "no_native_sample"):
        issues.append(f"Isolated copy verification failed: {status}")
    return {"status": status, "script_ids": runs, "native_counts": dict(native),
            "scope": "Isolated copy only; cannot distinguish repeated launches of the same copy"}


def report(root):
    if root.is_symlink() or not root.is_dir():
        raise ValueError("Expected an unlinked run directory")
    issues = []
    unknown = ["Submission, payment and completion"]
    exit_code = None
    try:
        exit_code = int(log_path(root, "exit.txt").read_text(encoding="utf-8-sig").strip())
    except (FileNotFoundError, ValueError):
        unknown.append("Missing or unreadable exit code")
    if exit_code not in (0, None):
        issues.append(f"Nonzero exit code {exit_code}")

    mandates = {}
    mode, schema, rows, batches, domestic = native_counts(root, issues, mandates)
    probes, runs, routines = [], [], []
    issued, holds, pushes = script_counts(root, issues, probes, runs, schema,
                                         version=mandates["version"], routines=routines)
    if mode == "muster-once":
        if (domestic or rows or batches or probes or pushes or routines or holds or issued
                or "routine_permitted" in mandates or mandates.get("natural")):
            issues.append("Unexpected legacy records in a demand trial")
        if schema != 6 or mandates["version"] != 6:
            issues.append("Unexpected demand schema")
        with log_path(root, "user/logs/game.log").open(encoding="utf-8-sig") as log:
            evidence = muster_report(mandates.get("muster", []), runs, issues, muster_effects(log))
        return {"mode":mode, "exit_code":exit_code, "muster":evidence, "issues":issues, "unknown":unknown}
    if mandates.get("muster"):
        issues.append("Unexpected demand change in a different mode")
    if mode == "natural-once":
        if domestic or rows or batches or probes or pushes or routines or holds or "routine_permitted" in mandates:
            issues.append("Mixed synthetic and natural decision records")
        if schema != 6 or mandates["version"] != 6:
            issues.append("Unexpected observation schema")
        rosters, windows, frontier, eligible = 0, [], 0, 0
        with log_path(root, "user/logs/game.log").open(encoding="utf-8-sig") as log:
            for line in log:
                if "SIHAI218 ROSTER" not in line and ". SIHAI219 " not in line:
                    continue
                if not EFFECT.search(line):
                    continue
                if line.rstrip().endswith(". SIHAI218 ROSTER"):
                    rosters += 1
                elif window := re.search(r"\. SIHAI219 WINDOW days=([0-9]{1,5})$", line.rstrip()):
                    windows.append(int(window[1]))
                elif ". SIHAI219 FRONTIER country=" in line:
                    frontier += 1
                elif ". SIHAI219 OPTIONAL country=" in line:
                    eligible += 1
                    if eligible > frontier:
                        issues.append("More eligible reserve periods than opened periods")
                else:
                    issues.append("Malformed trial roster or trial horizon")
        evidence = natural_report(mandates.get("natural", []), runs, issues, rosters, windows)
        if windows:
            evidence["frontier_periods"] = frontier
            evidence["periods_with_eligible_day"] = eligible
            if not eligible and evidence["decision"]:
                issues.append("Deferral without a live optional window")
                evidence.update(evidence="invalid", changed_original_choice=None,
                                pending_pair_matched=False)
            if not issues and not evidence["decision"]:
                evidence["last_confirmed_step"] = (
                    "eligible_day_no_matching_intervention" if eligible else
                    "frontier_reserve_never_eligible" if frontier else
                    "no_frontier_reserve_in_window")
        return {"mode": mode, "exit_code": exit_code, "natural": evidence,
                "issues": issues, "unknown": unknown}
    if mandates.get("natural"):
        issues.append("Unexpected natural decisions in a legacy or observation-only run")
    if routines and not mandates.get("routine_permitted"):
        issues.append("Routine test without the corresponding permission header")
    decisions = pushes + routines
    if mandates["version"] == 6:
        routine_days = {p["tick"] for p in routines}
        routine_days.update(tick for tick, batch in rows.items()
                            if any(row.get("purpose") == "routine" for row in batch))
        if len(routine_days) > 1:
            issues.append("Routine shortlist spans multiple game days")
        if len({p["slot"] for p in routines}) != len(routines):
            issues.append("Routine shortlist contains duplicate slots")
    for p in probes:
        if bool(p.get("peer_ticket")) != (mandates["version"] in (2, 3, 4, 5, 6) and p["purpose"] == "response"):
            issues.append(f"tick {p['tick']} slot {p['slot']}: missing or unexpected defence ticket")
    script, probes, withdrawals = outstanding(issued, probes, rows, issues)
    closed_slots = set()
    for withdrawal in withdrawals:
        withdrawal["batch_recorded"] = withdrawal["tick"] in batches
        if not withdrawal["conflict"]:
            closed_slots.add((withdrawal["tick"], withdrawal["slot"]))
    closed_ticks = {tick for tick, _ in closed_slots}
    if any(p["state"] == "unexplained" for p in pushes):
        unknown.append("Mobilization sample without an authorization or a recorded reason")
    script_motives = defaultdict(Counter)
    # A contested withdrawal stays outstanding, including its purpose.
    for decision in decisions:
        if (decision["state"] == "authorized" and decision["purpose"]
                and (decision["tick"], decision["slot"]) not in closed_slots):
            script_motives[decision["tick"]][decision["purpose"]] += 1
    if script_motives and not mandates["version"]:
        issues.append("Script purposes without native mandate support")
    compare = MARKERS if schema >= 2 else {"PROBE1": "probe"}
    fields = [*compare.values(), "proof", "grant"] if schema >= 2 else ["probe"]
    if schema < 3:
        unknown.append("Legacy logs cannot establish country identity across logs")
        if any(p["slot"] is not None for p in probes):
            issues.append("Numbered script probes with an older native reader")
    if schema == 1:
        unknown.append("Legacy reader missed sh166_* flags; authorization is unreliable")
    if not issued or not any(c["PROBE1"] for c in issued.values()):
        unknown.append("No script probes recorded")
    elif not any(c["PROBE1"] for c in script.values()):
        unknown.append("All script probes withdrawn; no remaining sample to compare")

    samples, vetoes = [], []
    totals = Counter()
    mismatches = []
    ticks = sorted(set(script) | set(rows) | set(batches))
    # A silent tick between batches may mean the callback never ran.
    # Report holes in the early/annual series without extending the run
    # or iterating over a potentially very large native tick interval.
    if batches:
        first, last = min(batches), max(batches)
        for left, right in zip(ticks, ticks[1:]):
            if left < first or right > last:
                continue
            early = max(0, min(12, right) - left - 1)
            annual = (right - 1) // 360 - left // 360
            if early or annual:
                start = left + 1 if early else (left // 360 + 1) * 360
                unknown.append(f"tick {start}: missing BATCH in gap between ticks {left} and {right}"
                               f" ({early} early, {annual} annual)")
    for tick in ticks:
        countries = rows.get(tick, [])
        batch = batches.get(tick)
        expected = script.get(tick, Counter())
        observed = Counter()
        for row in countries:
            observed.update({field: row[field] for field in fields})
            key = f"tick {tick} country {row['country']}"
            if row.get("veto"):
                vetoes.append({"tick": tick, "country": row["country"], "veto": row["veto"],
                               "reason": VETOES[row["veto"]]})
                if not row["order"]:
                    issues.append(f"{key}: veto without a script order")
                if row["veto"] == 8 and row.get("purpose") != "response":
                    issues.append(f"{key}: defence peer veto without a defence mandate")
            if not row["probe"] or row["wars"] or not row["minister"]:
                issues.append(f"{key}: missing probe/minister or at war")
            if schema >= 2:
                if not row["proof"]:
                    issues.append(f"{key}: incomplete sh166_* flag read (proof=0)")
                if row["save"] and not row["conflict"]:
                    issues.append(f"{key}: save without conflict")
                if row["save"] and row["push"]:
                    issues.append(f"{key}: simultaneous save and push")
                if row.get("purpose") == "routine":
                    if (not row["order"] or not row["grant"] or not row["slot"] or row["save"]
                            or row["push"] or row["deadline"] or row["conflict"]):
                        issues.append(f"{key}: independent routine flags missing or mixed with mobilization")
                elif row["grant"] != row["order"] or (row["grant"] and
                        (not row["push"] or not row["deadline"] or row["conflict"])):
                    issues.append(f"{key}: inconsistent authorization flags")
            pairs = row["original_pairs"]
            builds = row["original_builds"]
            if not pending_counts(row["valid"], row["original_pending"], builds, pairs):
                issues.append(f"{key}: invalid pending counts")
            elif not row["valid"]:
                unknown.append(f"{key}: unreadable pending list")
            elif pairs:
                sample = {k: row[k] for k in ("tick", "country", "original_pairs")}
                sample["existing_pair"] = row.get("existing_pair")
                sample["identity"] = ("multiple" if pairs > 1 else
                                      "single" if row.get("existing_pair") else "unrecorded")
                samples.append(sample)
        totals.update(observed)
        if len({r["country"] for r in countries}) != len(countries):
            issues.append(f"tick {tick}: duplicate country")
        if not batch:
            # The observer logs early and annual batches unconditionally.
            # On ordinary days revoking the last probe *before* the native
            # callback can leave no COUNTRY and therefore no BATCH. Keep
            # the script withdrawal without treating silence as a receipt.
            # A requested next-inbox observation is checked independently.
            if (tick < 12 or tick % 360 == 0 or tick not in closed_ticks
                    or countries or any(expected.values())):
                issues.append(f"tick {tick}: missing BATCH")
        else:
            extra = unreported_stellar_limit(batch, countries)
            ministers = sum(r["minister"] for r in countries)
            pairs = sum(r["original_pairs"] for r in countries)
            if (not 1 <= batch["count"] <= 4096 or batch["stellar"] > batch["sets"]
                    or not batch["sets"] <= batch["resolved"] <= batch["ai"] <= batch["count"]
                    or batch["grants"] > batch["probe"] or batch["names"] > 65535
                    or (not batch["names"] and (countries or batch["stellar"]))):
                issues.append(f"tick {tick}: impossible BATCH counts")
            if (any(r["branch"] != batch["branch"] for r in countries)
                    or batch["probe"] != observed["probe"]
                    or batch["grants"] != sum(r["grant"] for r in countries)
                    or not pairs <= batch["original_pairs"] <= pairs + 128 * extra
                    or not ministers <= batch["ministers"] <= ministers + extra):
                issues.append(f"tick {tick}: BATCH disagrees with COUNTRY records")
            if (batch["main"] != 1 or batch["ai"] != batch["resolved"]
                    or batch["resolved"] != batch["sets"]):
                issues.append(f"tick {tick}: off main thread or incomplete country reads")
        differences = {mark: {"script": expected[mark], "native": observed[field]}
                       for mark, field in compare.items() if expected[mark] != observed[field]}
        if mandates["version"]:
            reasons = Counter(row["purpose"] for row in countries if row["grant"] and "purpose" in row)
            if reasons != script_motives[tick] or sum(reasons.values()) != expected["AUTHORIZE1"]:
                differences["purposes"] = {"script": dict(script_motives[tick]), "native": dict(reasons)}
        if differences:
            mismatches.append({"tick": tick, "differences": differences})

    slot_mismatches = []
    matched = link_probes(probes, rows, slot_mismatches) if schema >= 3 else {}
    if slot_mismatches:
        unknown.append("Daily sample assignments disagree; no cross-log attribution")
        test_slots = {(p["tick"], p["slot"] or 0) for p in routines}
        test_slots.update((tick, row["slot"]) for tick, batch in rows.items() for row in batch
                          if row.get("purpose") == "routine")
        for mismatch in slot_mismatches:
            if (mismatch["tick"], mismatch["slot"]) in test_slots:
                issues.append(f"tick {mismatch['tick']} slot {mismatch['slot']}: routine test records disagree")
    script_totals = {mark: sum(c[mark] for c in issued.values()) for mark in MARKERS}
    live_totals = {mark: sum(c[mark] for c in script.values()) for mark in MARKERS}
    if not live_totals["AUTHORIZE1"]:
        unknown.append("No outstanding positive script authorization sample")
    receipt = planner_receipt(domestic, mode, rows, batches, script, issues, unknown, schema,
                              version=mandates["version"])
    following = next_inbox(receipt, mandates.get("recheck"), schema, rows, batches, issues, unknown)
    if mandates["version"] not in (3, 4, 5, 6):
        if live_totals["AUTHORIZE1"]:
            unknown.append("Legacy approvals do not record the release material")
        if receipt and receipt["skipped"].get("recheck_material"):
            issues.append("Material refusal without material support")
    if mandates["version"] not in (2, 3, 4, 5, 6):
        if any(r.get("purpose") == "response" for countries in rows.values() for r in countries):
            unknown.append("No approval-time defence selection in legacy records")
        if receipt and receipt["skipped"].get("recheck_ticket"):
            issues.append("Defence ticket refusal without ticket support")
    withdrawn_only = bool(withdrawals) and not probes and not any(live_totals.values())
    run_check = check_run(schema, runs, rows, mandates, receipt, issues, unknown,
                          withdrawn_only=withdrawn_only)
    aligned = (run_check["status"] == "matched" and bool(matched)
               and not (issues or mismatches or slot_mismatches))
    if aligned:
        owners = {(p["tick"], p["slot"]): p["country"] for p in matched.values()}
        refusals = {item["tick"]: item for item in receipt["refusals"]} if receipt else {}
        for push in decisions:
            if push["withdrawn"]:
                push["native_step"] = "script_withdrawn"
                continue
            push["country"] = owners[push["tick"], push["slot"]]
            key = push["tick"], push["country"]
            push["initial_veto"] = matched[key]["initial_veto"]
            push["material_mask"] = matched[key]["material_mask"]
            push["approved_material"] = matched[key]["approved_material"]
            if matched[key]["peer_window"]:
                push["peer_window"] = matched[key]["peer_window"]
                push["adjacent_defence"] = matched[key]["adjacent_defence"]
            if push["state"] != "authorized":
                continue
            # Preserve the distinction between an observed decision, an
            # actual refusal and a missing receipt. An early veto in an
            # observe-only build cannot have cancelled an in-game order.
            if receipt is None:
                push["native_step"] = "observation_only"
            elif (receipt["routine_selection"] and receipt["routine_selection"]["tick"] == push["tick"]
                  and receipt["routine_selection"]["expected_country"] != push["country"]
                  and (push["tick"] not in refusals or refusals[push["tick"]]["country"] is not None)):
                push["native_step"] = "not_selected"
            elif push["tick"] in refusals:
                stop = refusals[push["tick"]]
                push["native_step"] = "batch_refused" if stop["country"] is None else "refused"
                push["refusal"] = stop["reason"]
            elif key == receipt["attempt_tick_country"]:
                push["native_step"] = ("evaluation_returned" if receipt["returned"] is not None
                                       else "before_call_only")
            elif push["tick"] in receipt["unexplained_grant_ticks"]:
                push["native_step"] = "missing_receipt"
            else:
                push["native_step"] = "trial_already_closed"
        for sample in samples:
            p = matched[sample["tick"], sample["country"]]
            sample.update(script_name=p["script_name"], slot=p["slot"], phase=p["phase"])
    if receipt is not None:
        receipt["purpose"] = None
        receipt["script_probe"] = None
        receipt["next_inbox"] = following if aligned else None
        if receipt["attempt_tick_country"] and aligned:
            tick, payer = receipt["attempt_tick_country"]
            receipt["purpose"] = next((r.get("purpose") for r in rows[tick]
                                       if r["country"] == payer and r["grant"]), None)
            receipt["script_probe"] = matched[tick, payer]
        # Even a complete handoff only documents the pending list, never
        # submission to a yard. Other log issues invalidate cross-log claims.
        if not aligned or receipt["unexplained_grant_ticks"]:
            receipt["evidence"] = "inconsistent_or_incomplete"
        elif not receipt["attempt_tick_country"]:
            receipt["evidence"] = "no_attempt_recorded"
        elif receipt["returned"] is None:
            receipt["evidence"] = "attempt_without_return"
        elif receipt["returned"] == "pending_pair":
            receipt["evidence"] = "pending_list_only"
        else:
            receipt["evidence"] = "no_confirmed_pair"
        # IDs in existing_pair belong to the list before our call. They
        # must never be used to fill in a missing result or a payment.
        receipt["stages"] = {
            "source_pending": receipt["evidence"],
            "queue_insert": "unverified", "payment": "unverified", "delivery": "unverified",
        }
    screening = Counter()
    if mandates.get("routine_permitted"):
        with log_path(root, "user/logs/game.log").open(encoding="utf-8-sig") as log:
            for line in log:
                mark = re.search(r"\. SIHAI214 (SKIP|REVIEW) ([a-z_]+)(?: country=.+)?$", line.rstrip())
                if mark and EFFECT.search(line):
                    screening[mark[1] + ":" + mark[2]] += 1
    return {
        "routine_permitted": mandates.get("routine_permitted"), "screening": dict(screening),
        "mode": mode, "schema": schema, "mandate_version": mandates["version"],
        "run_check": run_check,
        "native_vetoes": vetoes, "native_mandate_exceptions": mandates.get("exceptions", []),
        "exit_code": exit_code, "batches": len(batches),
        "country_rows": sum(map(len, rows.values())), "script": script_totals,
        "outstanding_script": live_totals, "script_withdrawals": withdrawals,
        "native": {field: totals[field] for field in fields},
        "compared": list(compare), "marker_mismatches": mismatches,
        "slot_mismatches": slot_mismatches, "probes_aligned": aligned,
        "daily_probes": list(matched.values()) if aligned else [],
        "unverified_slot_candidates": [] if aligned else list(matched.values()),
        "pending_domestic_pair_samples": samples,
        "batch_pending_pair_sum_including_unprobed": sum(b["original_pairs"] for b in batches.values()),
        "script_hold_lines": holds, "script_push_samples": pushes,
        "script_routine_samples": routines,
        "script_hold_summary": script_hold_summary(pushes),
        "script_paused_saves": [{k: p[k] for k in ("tick", "slot", "script_name", "after_idle")}
                                for p in probes if p["paused_save"]],
        "planner": receipt, "domestic_log_lines": domestic, "recheck_log": mandates.get("recheck"),
        "issues": issues, "unknown": unknown,
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("run", type=Path)
    args = parser.parse_args()
    try:
        print(json.dumps(report(args.run), ensure_ascii=False, indent=2))
    except (OSError, ValueError) as error:
        parser.error(str(error))
