"""Evidence for the in-task, single ordinary purchase decision on Mac.

This format is intentionally disjoint from a historical post-batch probe.
A natural proposal approved unchanged is not a new SiHai-generated order.
"""
import re

READY = re.compile(r"ready=([01]) run=([1-9][0-9]{15})( policy=2)?")
WINDOW = re.compile(r"window=([1-9][0-9]*)")
PASS = re.compile(r"pass=([a-z_]+) tick=([1-9][0-9]*)")
CHOICE = re.compile(
    r"decision=(forward|defer) tick=([1-9][0-9]*) run=([1-9][0-9]{15}) "
    r"country=(\d+) design=(\d+) stage=(\d+) queue=(\d+) slot=(\d+) before=(\d+) "
    r"save=([01]) push=([01]) hold=([01])", re.ASCII)
RESULT = re.compile(
    r"result=(pending_pair|deferred|no_append|unconfirmed) tick=([1-9][0-9]*) "
    r"country=(\d+) calls=([01]) after=(\d+) intact=([01])", re.ASCII)


def _receipt(lines, runs, issues, rosters):
    """Check exactly one ordered decision/return pair, even for payer zero."""
    ready = choice = result = window = None
    passes = {}
    for line, text in lines:
        status = READY.fullmatch(text)
        opened = WINDOW.fullmatch(text)
        skip = PASS.fullmatch(text)
        select = CHOICE.fullmatch(text)
        done = RESULT.fullmatch(text)
        if status and ready is None and not passes and not choice:
            ready = status[2]
            if status[1] != '1' or runs != [ready]:
                issues.append("Natural callback disabled or wrong isolated session")
        elif ready and opened and window is None:
            window = int(opened[1])
        elif window and skip and skip[1] not in passes and int(skip[2]) >= window:
            passes[skip[1]] = int(skip[2])
            if skip[1] in {"permission_or_shutdown", "wrong_session"}:
                issues.append(f"Trial authorization failed: {skip[1]}")
        elif window and select and not choice and int(select[2]) >= window:
            choice = dict(zip(('tick','run','country','design','stage','queue','slot','before',
                               'save','push','hold'), map(int, select.groups()[1:])))
            choice['action'] = select[1]
            choice['run'] = select[3]
            if (select[3] != ready or choice['before'] > 254 or choice['slot'] > 0x7fffffff
                    or any(choice[k] >= 0xffffffff for k in ('country','design','stage','queue'))
                    or choice['save'] + choice['push'] > 1 or
                    (select[1] == 'defer' and not (choice['save'] and choice['hold']))):
                issues.append(f"plugin.log line {line}: inconsistent natural authorization")
        elif ready and done and choice and not result:
            tick, payer, calls, after, intact = map(int, done.groups()[1:])
            result = dict(status=done[1], calls=calls, after=after, prefix_intact=bool(intact))
            if (tick != choice['tick'] or payer != choice['country']
                    or calls != int(choice['action'] == 'forward')
                    or (done[1] != 'unconfirmed' and (
                        not intact or (done[1] == 'deferred') != (calls == 0)
                        or after != choice['before'] + (2 if done[1] == 'pending_pair' else 0)))):
                issues.append(f"plugin.log line {line}: mismatched natural return")
        else:
            issues.append(f"plugin.log line {line}: invalid or repeated natural callback")
    if not ready:
        issues.append("Missing natural callback registration")
    if rosters > 1 or (choice and rosters != 1):
        issues.append("Missing or repeated initial AI roster")
    if choice and not result:
        issues.append("Decision without matching return")
    evidence = ('invalid' if issues else result['status'] if result else
                'no_batch' if not window else 'no_roster' if not rosters else
                'no_eligible_proposal' if passes else 'no_proposal_observed')
    return {'registration': ready, 'first_batch': window, 'rosters': rosters,
            'first_pass_tick_by_reason': passes,
            'decision': choice, 'return': result, 'evidence': evidence,
            'changed_original_choice': (True if evidence == 'deferred' else
                                        False if evidence in ('pending_pair','no_append') else None),
            'pending_pair_matched': evidence == 'pending_pair',
            'limits': ['No durable construction ID, payment or delivery in this receipt']}


def receipt(lines, runs, issues, rosters, windows=()):
    """RC31 separates an unchanged observation from the sole intervention.

    Both may arrive in one batch on different workers. Never borrow a
    return from the other channel, or infer a deferral from a missing pair.
    """
    active, sample = [], []
    policy2 = False
    for line, text in lines:
        ready = READY.fullmatch(text)
        if ready:
            policy2 = bool(ready[3])
        if text.startswith("control "):
            if not policy2:
                issues.append(f"plugin.log line {line}: control without RC31 registration")
            sample.append((line, text[len("control "):]))
            continue
        active.append((line, text))
        if ready or WINDOW.fullmatch(text):
            sample.append((line, text))
    if not policy2:
        if windows:
            issues.append("RC31 overlay without RC31 native registration")
        return _receipt(active, runs, issues, rosters)
    if len(windows) != rosters or any(d < 350 or d > 17990 or (d+10) % 360 for d in windows):
        issues.append("Invalid or missing RC31 trial horizon")
    control = _receipt(sample, runs, issues, rosters)
    if control["decision"] and control["decision"]["action"] != "forward":
        issues.append("Control observation modified a proposal")
    result = _receipt(active, runs, issues, rosters)
    if result["decision"] and result["decision"]["action"] != "defer":
        issues.append("Unchanged proposal counted as an intervention")
    if issues:
        result.update(evidence="invalid", changed_original_choice=None)
    elif control["decision"] and not result["decision"]:
        result.update(evidence="control_only", changed_original_choice=False)
    result.update(window_days=windows[0] if len(windows) == 1 else None,
                  control={k: control[k] for k in ("decision", "return")},
                  pending_pair_matched=not issues and control["pending_pair_matched"])
    return result
