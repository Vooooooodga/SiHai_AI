"""Attribute only trace sites verified against the exact tested scripts. No save data."""
import re
from pathlib import Path

EFFECT = 'common/scripted_effects/sihai_orders.txt'
EVENT = 'events/sihai_orders.txt'
HOOK = 'common/on_actions/sihai_orders.txt'
SITE = re.compile(
    re.escape(EFFECT) + r':(\d+) @ scripted effect sh_note_kind at ' +
    re.escape(EFFECT) + r':(\d+) @ scripted effect sh_note_(district|building) at file: ' +
    re.escape(EVENT) + r' line: (\d+)\. SIHAI ORDER ACCEPT$'
)


def analyze(tree, line):
    m = SITE.search(line)
    if not m:
        return None
    logged, call, kind, event = m.groups()
    def lines(file):
        p = tree / file
        if p.resolve(strict=True) != p:
            raise ValueError(file)
        return p.read_text(encoding='utf-8').splitlines()
    fx, ev, hook = lines(EFFECT), lines(EVENT), lines(HOOK)
    logged, call, event = map(int, (logged, call, event))
    if not (0 < logged < call <= len(fx) and 0 < event <= len(ev)):
        return None
    if fx[logged-1].strip() != 'log = "SIHAI ORDER ACCEPT"':
        return None
    i = '60' if kind == 'district' else '61'
    if 'on_'+kind+'_queued = { events = { sihaiwater.'+i+' } }' not in hook:
        return None
    if ev[event-1].strip() != 'sh_note_'+kind+' = yes':
        return None
    ids = [s.strip() for s in ev[:event] if s.strip().startswith('id = sihaiwater.')]
    if not ids or ids[-1] != 'id = sihaiwater.'+i:
        return None
    branch = re.fullmatch(r'(?:else_)?if = \{ limit = \{ last_'+kind+r'_changed = ('+kind+r'_[a-z0-9_]+) \} sh_note_kind = \{ KEY = '+kind[0]+r'\d+ \} \}', fx[call-1].strip())
    if not branch:
        return None
    return {'item': branch[1], 'callback': 'on_'+kind+'_queued', 'eventLine': event, 'callLine': call}


def check_source(user, source):
    tree = (user/'mod/sihai').resolve(strict=True)
    if tree != user/'mod/sihai':
        raise ValueError('mod root')
    for name in [EVENT, EFFECT, HOOK]:
        if (tree/name).resolve(strict=True) != tree/name or (tree/name).read_bytes() != (source/name).read_bytes():
            raise ValueError('Test source mismatch')
    return tree
