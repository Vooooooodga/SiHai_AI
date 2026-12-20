"""Local 4.6.2 reference check. Emits counts only. Never copies native game data."""
import json
import re
import sys
from pathlib import Path

game = Path(sys.argv[1]) / 'common'
mod = Path(__file__).resolve().parents[2] / 'mod' / 'sihai' / 'common'


def read(root, name):
    path = root / name
    assert path.is_file() and not path.is_symlink()
    return re.sub(r'#[^\n]*', '', path.read_text(encoding='utf-8-sig'))


def definitions(text, pattern):
    matches = list(re.finditer(r'^(' + pattern + r')\s*=\s*\{([^{}]*)\}', text, re.M))
    out = {m[1]: m[2].strip() for m in matches}
    assert len(out) == len(matches)
    return out


native = read(game, 'static_modifiers/00_static_modifiers.txt')
worms = read(game, 'static_modifiers/21_static_modifiers_grand_archive.txt')
values = read(game, 'script_values/09_script_values_forceofwill.txt')
ordinary = definitions(native, r'difficulty_\w+')
assert len(ordinary) == 12 and ordinary.pop('difficulty_ensign') == ''
assert len(re.findall(r'^difficulty_\w+\s*=', native, re.M)) == 12
special = definitions(worms, r'voidworm_scaling_difficulty_\w+')
assert len(special) == 2
targets = {**ordinary, **special}
patch = definitions(read(mod, 'static_modifiers/sihai_difficulty.txt'), r'\w+')
assert set(patch) == set(targets) and not any(patch.values())
assert all(targets.values())
assert native.count('difficulty_modifier_mult') == 4
assert len(re.findall(r'^ideological_strength_difficulty_bonus\s*=', values, re.M)) == 1
assert definitions(read(mod, 'script_values/sihai_difficulty.txt'), r'\w+') == {
    'ideological_strength_difficulty_bonus': 'base = 0'}
counts = {}
for key, body in targets.items():
    lines = [s.strip() for s in body.splitlines() if s.strip()]
    assert all(re.fullmatch(r'\w+\s*=\s*-?\d+(\.\d+)?', line) for line in lines)
    assert all(float(line.split('=')[1]) != 0 for line in lines)
    category = ('voidworm' if key in special else 'player' if key.endswith('_player')
                else 'npc' if key.endswith('_npc') else 'ai')
    counts[category] = counts.get(category, 0) + len(lines)
assert counts == {'ai': 48, 'player': 11, 'npc': 20, 'voidworm': 6}
print(json.dumps(dict(scope='4.6.2 source comparison only. Not an engine result.',
                      nonzeroStaticEntries=counts, staticKeys=len(targets),
                      separatePlayerValue=1), sort_keys=True, indent=2))
