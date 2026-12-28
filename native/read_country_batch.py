"""Read an isolated Mac observer run from a new 2200.1.1 game.

    python3 -B native/read_country_batch.py RUN

Only reads plugin.log, user/logs/game.log and optional exit.txt. Prints JSON.
Dates align counts only. A script display name cannot identify a native handle.
"""

import argparse
from collections import Counter, defaultdict
import json
from pathlib import Path
import re


MARKERS = {"PROBE1": "probe", "SAVE1": "save", "PUSH1": "push",
           "DEADLINE1": "deadline", "AUTHORIZE1": "order"}
DATE = re.compile(r"\[([0-9]{4})\.([0-9]{1,2})\.([0-9]{1,2})\]")
HEADER = re.compile(r"BATCH mode=(observe|domestic-once) version=9281(?: schema=(2))?")
BITS = "probe order push deadline conflict grant minister valid".split()
COUNTRY = "tick country wars original_pending original_builds original_pairs".split()
BATCH = ("tick main count ai resolved sets names stellar probe grants ministers "
         "original_pairs").split()


def log_path(root, name):
    path = root
    for part in Path(name).parts:
        path /= part
        if path.is_symlink():
            raise ValueError(f"Linked log path: {name}")
    return path


def script_counts(root, issues):
    counts = defaultdict(Counter)
    starts = []
    holds = []
    decisions = defaultdict(Counter)
    previous = 0
    with log_path(root, "user/logs/game.log").open(encoding="utf-8-sig") as log:
        for line_no, line in enumerate(log, 1):
            if not line.endswith("\n"):
                issues.append("Incomplete final line in game.log; ignored")
                continue
            if not any(key in line for key in (". SIHAI169 HOLD ", ". SIHAI START ", ". SIHAI NATIVE ")):
                continue
            date = DATE.search(line)
            if not date:
                issues.append(f"game.log line {line_no}: missing date")
                continue
            year, month, day = map(int, date.groups())
            if ". SIHAI START " in line or ". SIHAI NATIVE RESUME " in line:
                if ". SIHAI NATIVE RESUME " in line:
                    issues.append("Reloaded game; cannot align a fresh-game tick sequence")
                starts.append((year, month, day))
                continue
            marker = re.search(r"\. (SIHAI NATIVE|SIHAI169 HOLD) (\w+) country=(.+)$", line)
            if (not marker or year < 2200
                    or not 1 <= month <= 12 or not 1 <= day <= 30):
                issues.append(f"game.log line {line_no}: invalid marker or date")
                continue
            tick = 2 + 360 * (year - 2200) + 30 * (month - 1) + day - 1
            if not starts or tick < previous:
                issues.append(f"game.log line {line_no}: marker outside a continuous timeline")
            previous = tick
            kind, label, name = marker.groups()
            if kind == "SIHAI169 HOLD":
                holds.append(line.rstrip("\r\n"))
                decisions[tick, name]["hold:"+label] += 1
            elif label in MARKERS:
                counts[tick][label] += 1
                decisions[tick, name][label] += 1
            else:
                issues.append(f"game.log line {line_no}: unknown marker")
    if starts != [(2200, 1, 1)]:
        issues.append("Expected exactly one SIHAI START at 2200.1.1; tick alignment uncertain")
    # Only compare names inside the same script day. Never use their order
    # to identify native countries. Multiple failed gates can share one PUSH.
    pushes = []
    for (tick, name), marks in decisions.items():
        reasons = sorted(k[5:] for k in marks if k.startswith("hold:"))
        if not (marks["PUSH1"] or marks["AUTHORIZE1"] or reasons):
            continue
        if (name in {"不明帝国", "Unknown Empire", "<gone>"} or "[" in name
                or marks["PROBE1"] != 1 or marks["PUSH1"] != 1 or max(marks.values()) > 1
                or marks["SAVE1"] or (marks["AUTHORIZE1"] and (reasons or not marks["DEADLINE1"]))):
            state = "ambiguous"
            issues.append(f"tick {tick}: conflicting or unidentifiable script decision")
        elif marks["AUTHORIZE1"]:
            state = "authorized"
        else:
            state = "held" if reasons else "unexplained"
        pushes.append({"tick": tick, "script_name": name, "state": state, "failed_checks": reasons})
    return counts, holds, pushes


def native_counts(root, issues):
    mode = schema = None
    domestic = []
    rows = defaultdict(list)
    batches = {}
    with log_path(root, "plugin.log").open(encoding="utf-8-sig") as log:
        for line_no, line in enumerate(log, 1):
            if not line.endswith("\n"):
                issues.append("Incomplete final line in plugin.log; ignored")
                continue
            _, sep, message = line.rstrip().partition("SIHAI ")
            if sep and message.startswith("DOMESTIC "):
                domestic.append(line.rstrip("\r\n"))
                continue
            if not sep or not message.startswith(("COUNTRY ", "BATCH ")):
                continue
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
            kind, *tokens = message.split()
            bits = BITS + (["save", "proof"] if schema == 2 else [])
            keys = COUNTRY + bits if kind == "COUNTRY" else BATCH
            try:
                raw = dict(token.split("=", 1) for token in tokens)
                branch = raw.pop("branch")
                if (len(tokens) != len(keys) + 1 or set(raw) != set(keys)
                        or branch not in ("1", "N") or not all(v.isdecimal() for v in raw.values())):
                    raise ValueError
                row = {key: int(value) for key, value in raw.items()}
                if kind == "COUNTRY" and any(row[key] > 1 for key in bits):
                    raise ValueError
            except (ValueError, KeyError):
                issues.append(f"plugin.log line {line_no}: invalid {kind} record")
                continue
            tick = row["tick"]
            row["branch"] = branch
            if kind == "COUNTRY":
                rows[tick].append(row)
            elif tick in batches:
                issues.append(f"tick {tick}: duplicate BATCH")
            else:
                batches[tick] = row
    if not schema:
        raise ValueError("Missing observer header")
    if not batches or next(iter(batches)) != 2:
        issues.append("Expected first BATCH at tick 2; tick alignment uncertain")
    return mode, schema, rows, batches, domestic


def planner_receipt(lines, mode, rows, batches, script, issues, unknown):
    """Tie an attempt to a single empty inbox. A pair still precedes settlement."""
    if mode == "observe":
        if lines:
            issues.append("Unexpected domestic trial in an observation-only run")
        return None
    attempt = outcome = pending = None
    skipped = Counter()
    recorded = set()
    spent_tick = None
    for line in lines:
        raw = line.partition("SIHAI DOMESTIC ")[2]
        match = re.fullmatch(r"tick=(\d+) country=(\d+) (.+)", raw)
        if not match:
            issues.append("Malformed domestic record")
            continue
        tick, payer, event = int(match[1]), int(match[2]), match[3]
        skip = re.fullmatch(r"skip=(\w+) grants=(\d+)", event)
        if skip:
            skipped[skip[1]] += 1
            if (attempt or spent_tick is not None or tick in recorded or not int(skip[2])
                    or batches.get(tick, {}).get("grants") != int(skip[2])):
                issues.append(f"tick {tick}: duplicate or inconsistent domestic skip")
            recorded.add(tick)
            if skip[1] == "permission_spent_or_missing":
                spent_tick = tick
            continue
        entry = re.fullmatch(r"attempt=1 before=0 entries=([1-9]\d*)", event)
        if entry:
            if attempt is not None or spent_tick is not None or tick in recorded:
                issues.append("Multiple domestic attempts")
                continue
            recorded.add(tick)
            attempt = (tick, payer)
            actor = [r for r in rows.get(tick, []) if r["country"] == payer]
            if (int(entry[1]) > 4096 or len(actor) != 1 or not actor[0]["grant"] or not actor[0]["valid"]
                    or actor[0]["original_pending"] or actor[0]["branch"] != "1"
                    or batches.get(tick, {}).get("grants") != 1
                    or script.get(tick, {}).get("AUTHORIZE1") != 1):
                issues.append("Attempt lacks a unique authorization or empty-inbox observation")
            continue
        if attempt != (tick, payer) or outcome is not None:
            issues.append("Unexpected or unmatched domestic result")
            continue
        pair = re.fullmatch(r"outcome=pending_pair design=(\d+) queue=(\d+) slot=(\d+)", event)
        if pair:
            outcome = "pending_pair"
            pending = dict(zip(("design", "queue", "slot"), map(int, pair.groups())))
        elif event == "outcome=identity_changed":
            outcome = "identity_changed"
        elif re.fullmatch(r"outcome=(empty|unconfirmed) valid=[01] after=\d+ builds=\d+ pairs=\d+", event):
            outcome = event.split()[0].split("=")[1]
        else:
            issues.append("Malformed domestic result")
    if attempt is not None and outcome is None:
        unknown.append("Attempt recorded without matching return; never replay")
    # Once claimed, all later grants are deliberately ignored by the plugin.
    cutoff = attempt[0] if attempt else spent_tick
    missing = [tick for tick,batch in batches.items() if batch["grants"] and tick not in recorded
               and (cutoff is None or tick <= cutoff)]
    if missing:
        unknown.append("Native grant without a skip or attempt record; never infer execution")
    return {"attempt_tick_country": attempt, "returned": outcome, "pending_identifiers": pending,
            "skipped": dict(skipped), "unexplained_grant_ticks": missing}


def report(root):
    if root.is_symlink() or not root.is_dir():
        raise ValueError("Expected an unlinked run directory")
    issues = []
    unknown = ["Country identity across logs, submission, payment and completion"]
    exit_code = None
    try:
        exit_code = int(log_path(root, "exit.txt").read_text(encoding="utf-8-sig").strip())
    except (FileNotFoundError, ValueError):
        unknown.append("Missing or unreadable exit code")
    if exit_code not in (0, None):
        issues.append(f"Nonzero exit code {exit_code}")

    script, holds, pushes = script_counts(root, issues)
    if any(p["state"] == "unexplained" for p in pushes):
        unknown.append("Mobilization sample without an authorization or a recorded reason")
    mode, schema, rows, batches, domestic = native_counts(root, issues)
    compare = MARKERS if schema == 2 else {"PROBE1": "probe"}
    fields = [*compare.values(), "proof", "grant"] if schema == 2 else ["probe"]
    if schema == 1:
        unknown.append("Legacy reader missed sh166_* flags; authorization is unreliable")
    if not script or not any(c["PROBE1"] for c in script.values()):
        unknown.append("No script probes recorded")

    samples = []
    totals = Counter()
    mismatches = []
    for tick in sorted(set(script) | set(rows) | set(batches)):
        countries = rows.get(tick, [])
        batch = batches.get(tick)
        expected = script.get(tick, Counter())
        observed = Counter()
        for row in countries:
            observed.update({field: row[field] for field in fields})
            key = f"tick {tick} country {row['country']}"
            if not row["probe"] or row["wars"] or not row["minister"]:
                issues.append(f"{key}: missing probe/minister or at war")
            if schema == 2:
                if not row["proof"]:
                    issues.append(f"{key}: incomplete sh166_* flag read (proof=0)")
                if row["save"] and not row["conflict"]:
                    issues.append(f"{key}: save without conflict")
                if row["grant"] != row["order"] or (row["grant"] and
                        (not row["push"] or not row["deadline"] or row["conflict"])):
                    issues.append(f"{key}: inconsistent authorization flags")
            pairs = row["original_pairs"]
            builds = row["original_builds"]
            if not row["valid"]:
                unknown.append(f"{key}: unreadable pending list")
            elif not (pairs <= builds and builds + pairs <= row["original_pending"] <= 256):
                issues.append(f"{key}: invalid pending counts")
            elif pairs:
                samples.append({k: row[k] for k in ("tick", "country", "original_pairs")})
        totals.update(observed)
        if len({r["country"] for r in countries}) != len(countries):
            issues.append(f"tick {tick}: duplicate country")
        if not batch:
            issues.append(f"tick {tick}: missing BATCH")
        else:
            # BATCH also includes Stellar countries without a COUNTRY line.
            if (any(r["branch"] != batch["branch"] for r in countries)
                    or batch["probe"] != observed["probe"]
                    or batch["grants"] != sum(r["grant"] for r in countries)
                    or batch["original_pairs"] < sum(r["original_pairs"] for r in countries)
                    or batch["ministers"] < sum(r["minister"] for r in countries)):
                issues.append(f"tick {tick}: BATCH disagrees with COUNTRY records")
            if (batch["main"] != 1 or batch["ai"] != batch["resolved"]
                    or batch["resolved"] != batch["sets"]):
                issues.append(f"tick {tick}: off main thread or incomplete country reads")
        differences = {mark: {"script": expected[mark], "native": observed[field]}
                       for mark, field in compare.items() if expected[mark] != observed[field]}
        if differences:
            mismatches.append({"tick": tick, "differences": differences})

    script_totals = {mark: sum(c[mark] for c in script.values()) for mark in MARKERS}
    if not script_totals["AUTHORIZE1"]:
        unknown.append("No positive script authorization sample")
    receipt = planner_receipt(domestic, mode, rows, batches, script, issues, unknown)
    if receipt is not None:
        # Even a complete handoff only documents the pending list, never
        # submission to a yard. Other log issues invalidate cross-log claims.
        if issues or mismatches or schema != 2 or receipt["unexplained_grant_ticks"]:
            receipt["evidence"] = "inconsistent_or_incomplete"
        elif not receipt["attempt_tick_country"]:
            receipt["evidence"] = "no_attempt_recorded"
        elif receipt["returned"] is None:
            receipt["evidence"] = "attempt_without_return"
        elif receipt["returned"] == "pending_pair":
            receipt["evidence"] = "pending_list_only"
        else:
            receipt["evidence"] = "no_confirmed_pair"
    return {
        "mode": mode, "schema": schema, "exit_code": exit_code, "batches": len(batches),
        "country_rows": sum(map(len, rows.values())), "script": script_totals,
        "native": {field: totals[field] for field in fields},
        "compared": list(compare), "marker_mismatches": mismatches,
        "pending_domestic_pair_samples": samples,
        "batch_pending_pair_sum_including_unprobed": sum(b["original_pairs"] for b in batches.values()),
        "script_hold_lines": holds, "script_push_samples": pushes,
        "planner": receipt, "domestic_log_lines": domestic,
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
