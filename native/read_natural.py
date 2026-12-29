"""Evidence for the in-task, single ordinary purchase decision on Mac.

This format is intentionally disjoint from a historical post-batch probe.
A natural proposal approved unchanged is not a new SiHai-generated order.
"""
import re

READY = re.compile(r"ready=([01]) run=([1-9][0-9]{15})")
WINDOW = re.compile(r"window=([1-9][0-9]*)")
PASS = re.compile(r"pass=([a-z_]+) tick=([1-9][0-9]*)")
CHOICE = re.compile(
    r"decision=(forward|defer) tick=([1-9][0-9]*) run=([1-9][0-9]{15}) "
    r"country=(\d+) design=(\d+) stage=(\d+) queue=(\d+) slot=(\d+) before=(\d+) "
    r"save=([01]) push=([01]) hold=([01])", re.ASCII)
RESULT = re.compile(
    r"result=(pending_pair|deferred|no_append|unconfirmed) tick=([1-9][0-9]*) "
    r"country=(\d+) calls=([01]) after=(\d+) intact=([01])", re.ASCII)


def receipt(lines, runs, issues, rosters):
    """Fail closed on truncated, mixed or repeated evidence, even for payer zero."""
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
