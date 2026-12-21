"""Read-only single-session telemetry. Neither a country ID nor a command API."""
import argparse
import json
import re
from pathlib import Path
from collections import Counter

# Recognize only observed plan event sources. Never let localized names become
# instructions, paths, persistent IDs or labels in public output.
LINE = re.compile(
    r'^\[\d+:\d+:\d+\]\[effect_impl\.cpp:\d+\]: \[(\d+)\.(\d+)\.(\d+)\] Log effect, '
    r'(?P<source>(?:common/scripted_effects/sihai_plan\.txt|file: events/sihai_plan\.txt)[^\r\n]*?)'
    r'\. SIHAI (?:MASTER (?P<mode>develop|recover|mobilize|war|emergency)|TASK (?P<task>begin|checkpoint|inputs first|emergency|persistent shortage)) '
    r'(?P<label>[^\x00-\x1f]{1,256})$'
)



def observations(lines):
    """Consume newline-terminated records incrementally, without reading saves."""
    last = -1
    labels, pending, states = {}, {}, {}
    counts = Counter()
    for line in lines:
        if not line.endswith('\n'):
            counts['incomplete'] += 1
            continue
        match = LINE.fullmatch(line.rstrip('\r\n'))
        if not match:
            continue
        year, month, day = map(int, match.group(1, 2, 3))
        if not (1 <= month <= 12 and 1 <= day <= 30):
            raise ValueError('invalid date')
        now = year * 360 + month * 30 + day
        if now < last:
            raise ValueError('time reversed; separate the two play sessions')
        last = now
        label = match['label']
        actor = labels.setdefault(label, len(labels) + 1)
        event = match['task']
        if match['mode'] is not None:
            if 'scripted effect sh_mode30_enter at ' not in match['source']:
                counts['unrecognized_mode_source'] += 1
                continue
            event = 'master_' + match['mode']
            states[actor] = event
        elif event == 'begin':
            if actor in pending:
                raise ValueError('ambiguous overlapping projects; split the input')
            pending[actor] = now
        elif event in ('checkpoint', 'emergency', 'persistent shortage'):
            start = pending.pop(actor, None)
            if start is None:
                counts['unpaired_receipt'] += 1
            elif event == 'checkpoint':
                counts['matched_150d' if now - start == 150 else 'other_interval'] += 1
        counts[event] += 1
        yield dict(date=f'{year}.{month:02}.{day:02}', label=actor, event=event)
    if not counts or not states:
        raise ValueError('no recognized 0.30 state records')
    yield dict(counts=dict(counts), last_observed=states,
               without_receipt=sorted(pending), identity='session label only')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('log', type=Path, help='one isolated game.log')
    args = parser.parse_args()
    if args.log.name != 'game.log' or args.log.is_symlink() or not args.log.is_file():
        parser.error('choose one regular game.log')
    try:
        with args.log.open(encoding='utf-8-sig') as source:
            for event in observations(source):
                print(json.dumps(event, sort_keys=True), flush=True)
    except (ValueError, OSError) as exc:
        parser.error(str(exc))


if __name__ == '__main__':
    main()
