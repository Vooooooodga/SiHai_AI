"""Validate one natural domestic demand change. Never infer payment from it."""
import re

BID = re.compile(r"bid tick=([1-9][0-9]*) run=([1-9][0-9]{15}) country=([0-9]+) "
                 r"slot=([0-9]+) before=([0-9]+) route=(push|base|funded|alarm) "
                 r"old=(0|[1-9][0-9]{0,9}) new=(0|[1-9][0-9]{0,9})(?: actor=([0-9]{1,2}))?")
RETURNED = re.compile(r"returned tick=([1-9][0-9]*) country=([0-9]+) repeat=([01])")
MARKER = re.compile(r"marker=(control_pair|treatment_pair) tick=([1-9][0-9]*) country=([0-9]+) "
                    r"slot=([0-9]+) design=([0-9]+) queue=([0-9]+)")
RESULT = re.compile(r"result=(pending_pair|other_slot|no_append|unconfirmed) tick=([1-9][0-9]*) "
                    r"country=([0-9]+) after=([0-9]+) intact=([01]) design=([0-9]+) "
                    r"queue=([0-9]+) slot=([0-9]+)(?: other_positive=([01]))?")


def receipt(records, runs, issues, effects):
    days, rosters, baseline, pushes = [], 0, 0, 0
    baseline_names, plans, saves, funded = set(), 0, 0, 0
    actors = {}
    needs_review = False
    reviews = []
    releases = {}
    reads = []
    signals = {key: set() for key in ("push", "funded", "alarm", "base")}
    alarms = 0
    strategy_only = False
    arm = returned = marker = None
    for tick, message in effects:
        if message == "SIHAI220 ROSTER":
            rosters += 1
        elif (tag := re.fullmatch(r"SIHAI220 MARKER (control|treatment) zero_only", message)):
            if arm is not None or rosters != 1:
                issues.append("Duplicate or misplaced marker arm")
            arm = tag[1]
        elif message == "SIHAI220 STRATEGY_ONLY" and not strategy_only:
            strategy_only = True
        elif message == "SIHAI220 REVIEW_AFTER_MONTH" and not needs_review:
            needs_review = True
        elif needs_review and (review := re.fullmatch(r"SIHAI220 REVIEWED slot=([0-9]{2}) country=(.+)", message)):
            slot, name = int(review[1]), review[2]
            if slot not in actors:
                issues.append("Unregistered spending review slot")
            reviews.append((tick, slot, name, releases.get(name)))
        elif message.startswith("SIHAI166 END country="):
            releases.pop(message.partition("country=")[2], None)
        elif read := re.fullmatch(r"SIHAI(?:166 READ (push)|223 READ (floor)) country=(.+)", message):
            reads.append((tick, read[1] or read[2], read[3]))
        elif horizon := re.fullmatch(r"SIHAI220 WINDOW days=([0-9]{1,5})", message):
            days.append(int(horizon[1]))
        elif actor := re.fullmatch(r"SIHAI220 ACTOR slot=([0-9]{2}) country=(.+)", message):
            index = int(actor[1])
            if index != len(actors) + 1 or index > 64:
                issues.append("Missing, repeated or unordered roster label")
            actors[index] = actor[2]
        elif message.startswith("SIHAI220 BASE country="):
            baseline += 1
            baseline_names.add(message.partition("country=")[2])
            signals["base"].add(message.partition("country=")[2])
        elif message.startswith("SIHAI MASTER mobilize "):
            plans += 1
        elif message.startswith("SIHAI220 FUNDED country="):
            funded += 1
            signals["funded"].add(message.partition("country=")[2])
        elif message.startswith("SIHAI220 ALARM country="):
            alarms += 1
            signals["alarm"].add(message.partition("country=")[2])
        elif message.startswith("SIHAI166 SAVE country="):
            saves += 1
        elif message.startswith("SIHAI166 PUSH country="):
            pushes += 1
            releases[message.partition("country=")[2]] = tick
            signals["push"].add(message.partition("country=")[2])
        elif message.startswith("SIHAI220 "):
            issues.append("Unrecognized muster record in game.log")
    if rosters != 1 or len(days) != 1 or not (350 <= days[0] <= 17990 and (days[0]+10) % 360 == 0):
        issues.append("Missing or ambiguous isolated roster and horizon")

    session = window = choice = result = None
    passes = {}
    for line, text in records:
        error = f"plugin.log line {line}: "
        sample = re.match(r"sample=(control|treatment) ", text)
        if sample:
            if not arm or sample[1] != arm:
                issues.append(error+"wrong marker arm")
            text = 'bid '+text[sample.end():]
        elif arm and text.startswith("bid "):
            issues.append(error+"legacy adjustment in marker trial")
        if not session and (match := re.fullmatch(r"ready=1 run=([1-9][0-9]{15})", text)):
            session = match[1]
        elif session and not window and (match := re.fullmatch(r"window=([1-9][0-9]*)", text)):
            window = int(match[1])
        elif window and (match := re.fullmatch(r"pass=([a-z_]+) tick=([1-9][0-9]*)", text)):
            if match[1] in passes or int(match[2]) < window or match[1] in ("wrong_session", "permission_or_shutdown"):
                issues.append(error+"invalid trial or repeated skip")
            passes[match[1]] = int(match[2])
        elif window and not choice and (match := BID.fullmatch(text)):
            tick, run, payer, slot, before, path, old, new, actor = match.groups()
            old, new = int(old), int(new)
            if arm and (not actor or old != 0 or new != int(arm == 'treatment')):
                issues.append(error+"not a matched zero-demand sample")
            if not arm and (new != old + 1 or new > 0x7fffffff):
                issues.append(error+"invalid deficit change")
            choice = dict(tick=int(tick), country=int(payer), slot=int(slot), before=int(before),
                          route=path, old=old, new=new,
                          change="unchanged" if arm == "control" else "admit" if not old else "reprioritize")
            if (run != session or int(tick) < window or int(payer) >= 0xffffffff or int(slot) >= 4096
                    or int(before) > 254 or not signals[path]):
                issues.append(error+"candidate without a corresponding local signal")
            if path == "push" and needs_review:
                # A later review, an expired one or a different actor's
                # review must never validate the one C++ score change.
                at = choice["tick"]
                recent = [r for r in reviews if r[1] == int(actor or "0") and 0 <= at-r[0] < 30]
                if len(recent) != 1:
                    issues.append(error+"missing unique live review for this roster slot")
                else:
                    checked, slot_id, reviewed_name, opened = recent[0]
                    choice["review_tick"] = checked
                    # Optional same-name budget context, not proof of identity.
                    if (opened is not None and actors.get(slot_id) == reviewed_name
                            and list(actors.values()).count(reviewed_name) == 1
                            and 30 <= checked-opened and at-opened < 150):
                        choice["release_tick"] = opened
                        choice["earlier_alloy_reads_by_name"] = {
                            kind: min((t for t, k, who in reads if k == kind
                                       and opened <= t < at and who == reviewed_name), default=None)
                            for kind in ("push", "floor")}
            if actor is not None or actors:
                index = int(actor or "0")
                name = actors.get(index)
                choice.update(roster_slot=index, opening_name=name)
                # Names can change and multiple empires can share a name.
                # Only the short private roster ID joins the script to C++.
                choice["same_name_signal"] = bool(name and name in signals[path]
                                                  and list(actors.values()).count(name) == 1)
                if not name:
                    issues.append(error+"missing actor label")
        elif choice and not result and (match := RESULT.fullmatch(text)):
            status = match[1]
            tick, payer, after, intact, design, queue, slot = map(int,match.groups()[1:8])
            result = dict(status=status, after=after, intact=bool(intact), design=design, queue=queue, slot=slot)
            if match[9] is not None:
                result["other_positive_query"] = match[9] == "1"
            elif choice["old"] or arm:
                issues.append(error+"missing comparison record for reprioritized demand")
            if tick != choice["tick"] or payer != choice["country"] or not intact:
                issues.append(error+"mismatched return or changed prefix")
            if status in ("pending_pair", "other_slot"):
                if (after != choice["before"]+2 or max(design,queue) >= 0xffffffff or slot > 0x7fffffff
                        or (choice["slot"] == slot) != (status == "pending_pair")):
                    issues.append(error+"invalid pending command pair")
            elif status == "no_append" and (after != choice["before"] or min(design,queue,slot)!=0xffffffff):
                issues.append(error+"inconsistent unchanged list")
            elif status == "no_append":
                # UINT32_MAX indicates no new command, not a design or queue ID.
                result.update(design=None, queue=None, slot=None)
            elif status == "unconfirmed":
                issues.append(error+"ambiguous new commands")
        elif arm and result and returned is None and (match := RETURNED.fullmatch(text)):
            if (int(match[1]),int(match[2])) != (choice['tick'],choice['country']):
                issues.append(error+"return belongs to another review")
            returned = int(match[3])
        elif arm and returned is not None and marker is None and (match := MARKER.fullmatch(text)):
            marker = match[1]
            expected = (choice['tick'],choice['country'],choice['slot'],result['design'],result['queue'])
            if marker != arm+'_pair' or tuple(map(int, match.groups()[1:])) != expected:
                issues.append(error+"marker does not identify the same command pair")
        else:
            issues.append(error+"unexpected, incomplete or repeated demand change")
    if not session or runs != [session] or not window:
        issues.append("Missing or mismatched trial session or batch")
    if choice and not result:
        issues.append("Demand changed without a recorded return")
    if arm:
        if choice and returned is None:
            issues.append("Missing completed marker review")
        qualifies = bool(result and result['status'] == 'pending_pair'
                         and returned == 0 and result.get('other_positive_query') is False)
        if bool(marker) != qualifies:
            issues.append("Exclusive marker and command pair disagree")
    if strategy_only and (baseline or (choice and choice["route"] == "base")):
        issues.append("Baseline activity in a strategy-only trial")
    # A conquest objective and an invitation to spend a funded reserve
    # are different signals. Only a reserve release can explain a push bid.
    return dict(window_days=days[0] if len(days)==1 else None, baseline_snapshots=baseline,
                **({"strategy_only": True} if strategy_only else {}),
                baseline_display_names=len(baseline_names), mobilize_mode_entries=plans,
                reserve_starts=saves, reserve_releases=pushes, funded_snapshots=funded,
                **({"roster_size": len(actors), "alarm_snapshots": alarms} if actors or alarms else {}),
                **({"spending_reviews": len(reviews)} if needs_review else {}),
                first_passes=passes, bid=choice if arm != "control" else None, result=result,
                **({"marker_arm":arm, "sample":choice, "repeated":None if returned is None else bool(returned),
                    "exclusive_pair":marker if not issues else None} if arm else {}),
                evidence="invalid" if issues else result["status"] if result else "no_change",
                matched_pending_pair=bool(not issues and result and result["status"]=="pending_pair"),
                paid=None, delivered=None)
