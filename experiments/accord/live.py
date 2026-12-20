"""Read this experiment's completed isolated pair only. Never starts the game."""
from collections import Counter
import json
from pathlib import Path
import re
import sys

if len(sys.argv) != 2:
    sys.exit('Usage: live.py <finished-isolated-pair>')
root = Path(sys.argv[1]).resolve(strict=True)
missing = []
traces = []

def summarize(arm):
    home = root / arm
    def read(name):
        p = home / name
        if p.resolve(strict=True) != p or not p.is_file():
            raise ValueError(name)
        return p.read_text(encoding='utf-8', errors='replace')
    def one(expr, s):
        hits = re.findall(expr, s)
        if len(hits) != 1:
            raise ValueError(expr)
        return hits[0]
    cfg = json.loads(read('user/dlc_load.json'))
    expected = ['mod/sihai.mod'] if arm == 'mod' else []
    assert cfg == {'enabled_mods': expected, 'disabled_dlcs': []}
    code = int(one(r'^exit=(\d+)', read('exit.txt')))
    crashes = home / 'user/crashes'
    assert not crashes.is_symlink() and crashes.resolve() == crashes
    game, setup, errors, system = [read('user/logs/' + key + '.log') for key in ('game','setup','error','system')]
    assert 'Corona Borealis v4.6.2' in game and 'Fullscreen=no' in system and 'Resolution=1280x800' in system
    assert 'Event story.7 added info about event selection. selectedOption 6, human 1' in game
    stars = one(r'Generating Stars! Random Seed: (\d+), Number of Stars: (\d+)',setup)
    missing.append(Counter(line.split('Could not find files for mod: ',1)[1] for line in errors.splitlines() if 'Could not find files for mod: ' in line))
    duplicate = sum('ideological_strength_difficulty_bonus already exists' in line and 'common/script_values/sihai_difficulty.txt line: 2' in line for line in errors.splitlines())
    other = len(errors.splitlines()) - sum(missing[-1].values()) - duplicate
    stderr = read('stderr')
    events = []
    for line in game.splitlines():
        if 'SIHAI ' not in line:
            continue
        stamp, text = one(r'\[(\d+\.\d+\.\d+)\] Log effect, .*?SIHAI (.+)$',line)
        # Export only literal markers found in our own source, never generated names.
        name = text if text in literals else text.split()[0] if text.split()[0] in families else 'other'
        events.append([stamp,name])
    traces.append(events)
    return dict(mods=expected,exit=code,crashEntries=len(list(crashes.iterdir())) if crashes.exists() else None,
                launch=int(one(r'launch option: random=(\d+)',game)),world=int(one(r'Specified Seed: (\d+)',game)),
                starSeed=int(stars[0]),generatorStarCount=int(stars[1]),
                missingFiles=sum(missing[-1].values()),duplicateValue=duplicate,otherErrorLines=other,
                mountMessages=stderr.count('Failed to mount'),textureMessages=stderr.count('GLD_TEXTURE_INDEX_2D'),
                telemetryWait='Waiting for queued telemetry' in stderr,events=events)

tree = Path(__file__).resolve().parents[2] / 'mod/sihai'
labels = [key for p in sorted(tree.rglob('*.txt')) for key in re.findall(r'log\s*=\s*"SIHAI ([^"]+)"',p.read_text())]
literals = {k for k in labels if re.fullmatch('[A-Za-z_0-9 -]+',k)}
for stance in ['cooperative','expansionist','mercantile']:
    literals.add('ACCORD stance immediate diplo_stance_'+stance)
families = {k.split()[0] for k in labels if re.fullmatch('[A-Z_]+',k.split()[0])}
arms = {arm:summarize(arm) for arm in ('base','mod')}
print(json.dumps(dict(scope='Single new game per arm. UI observations documented separately. No spend or performance inference.',
                      arms=arms, sameMissingFileList=missing[0]==missing[1],
                      sameSeeds=all(arms['base'][key]==arms['mod'][key] for key in ['launch','world','starSeed']),
                      counts=dict(sorted(Counter(x[1] for x in traces[1]).items()))), indent=2))
