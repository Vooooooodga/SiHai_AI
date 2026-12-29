"""Validate one natural domestic demand change. Never infer payment from it."""
import re

BID = re.compile(r"bid tick=([1-9][0-9]*) run=([1-9][0-9]{15}) country=([0-9]+) "
                 r"slot=([0-9]+) before=([0-9]+) route=(push|base|funded) old=0 new=1")
RESULT = re.compile(r"result=(pending_pair|other_slot|no_append|unconfirmed) tick=([1-9][0-9]*) "
                    r"country=([0-9]+) after=([0-9]+) intact=([01]) design=([0-9]+) "
                    r"queue=([0-9]+) slot=([0-9]+)")


def receipt(records, runs, issues, effects):
    days, rosters, baseline, pushes = [], 0, 0, 0
    baseline_names, plans, saves, funded = set(), 0, 0, 0
    for message in effects:
        if message == "SIHAI220 ROSTER":
            rosters += 1
        elif horizon := re.fullmatch(r"SIHAI220 WINDOW days=([0-9]{1,5})", message):
            days.append(int(horizon[1]))
        elif message.startswith("SIHAI220 BASE country="):
            baseline += 1
            baseline_names.add(message.partition("country=")[2])
        elif message.startswith("SIHAI MASTER mobilize "):
            plans += 1
        elif message.startswith("SIHAI220 FUNDED country="):
            funded += 1
        elif message.startswith("SIHAI166 SAVE country="):
            saves += 1
        elif message.startswith("SIHAI166 PUSH country="):
            pushes += 1
        elif message.startswith("SIHAI220 "):
            issues.append("Unrecognized muster record in game.log")
    if rosters != 1 or len(days) != 1 or not (350 <= days[0] <= 17990 and (days[0]+10) % 360 == 0):
        issues.append("Missing or ambiguous isolated roster and horizon")

    session = window = choice = result = None
    passes = {}
    for line, text in records:
        error = f"plugin.log line {line}: "
        if not session and (match := re.fullmatch(r"ready=1 run=([1-9][0-9]{15})", text)):
            session = match[1]
        elif session and not window and (match := re.fullmatch(r"window=([1-9][0-9]*)", text)):
            window = int(match[1])
        elif window and (match := re.fullmatch(r"pass=([a-z_]+) tick=([1-9][0-9]*)", text)):
            if match[1] in passes or int(match[2]) < window or match[1] in ("wrong_session", "permission_or_shutdown"):
                issues.append(error+"invalid trial or repeated skip")
            passes[match[1]] = int(match[2])
        elif window and not choice and (match := BID.fullmatch(text)):
            tick, run, payer, slot, before, path = match.groups()
            choice = dict(tick=int(tick), country=int(payer), slot=int(slot), before=int(before), route=path)
            if (run != session or int(tick) < window or int(payer) >= 0xffffffff or int(slot) >= 4096
                    or int(before) > 254 or not {"base":baseline, "push":pushes, "funded":funded}[path]):
                issues.append(error+"candidate without a corresponding local signal")
        elif choice and not result and (match := RESULT.fullmatch(text)):
            status = match[1]
            tick, payer, after, intact, design, queue, slot = map(int,match.groups()[1:])
            result = dict(status=status, after=after, intact=bool(intact), design=design, queue=queue, slot=slot)
            if tick != choice["tick"] or payer != choice["country"] or not intact:
                issues.append(error+"mismatched return or changed prefix")
            if status in ("pending_pair", "other_slot"):
                if (after != choice["before"]+2 or max(design,queue) >= 0xffffffff or slot > 0x7fffffff
                        or (choice["slot"] == slot) != (status == "pending_pair")):
                    issues.append(error+"invalid pending command pair")
            elif status == "no_append" and (after != choice["before"] or min(design,queue,slot)!=0xffffffff):
                issues.append(error+"inconsistent unchanged list")
            elif status == "unconfirmed":
                issues.append(error+"ambiguous new commands")
        else:
            issues.append(error+"unexpected, incomplete or repeated demand change")
    if not session or runs != [session] or not window:
        issues.append("Missing or mismatched trial session or batch")
    if choice and not result:
        issues.append("Demand changed without a recorded return")
    # A conquest objective and an invitation to spend a funded reserve
    # are different signals. Only a reserve release can explain a push bid.
    return dict(window_days=days[0] if len(days)==1 else None, baseline_snapshots=baseline,
                baseline_display_names=len(baseline_names), mobilize_mode_entries=plans,
                reserve_starts=saves, reserve_releases=pushes, funded_snapshots=funded,
                first_passes=passes, bid=choice, result=result,
                evidence="invalid" if issues else result["status"] if result else "no_change",
                matched_pending_pair=bool(not issues and result and result["status"]=="pending_pair"),
                paid=None, delivered=None)
