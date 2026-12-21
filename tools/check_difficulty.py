"""Compare text definitions in a local Stellaris 4.6.2 installation. No game launch."""
import argparse
from collections import Counter
from pathlib import Path
import re

MOD = Path(__file__).resolve().parents[1] / 'mod' / 'sihai' / 'common'
KEY = r'(?:difficulty_\w+|voidworm_scaling_difficulty_\w+)'
VALUE = 'ideological_strength_difficulty_bonus'


def files(directory):
    if not directory.is_dir() or directory.is_symlink():
        raise ValueError('Expected an ordinary script directory: ' + directory.name)
    for path in sorted(directory.rglob('*.txt')):
        if path.is_symlink() or not path.is_file():
            raise ValueError('Unexpected input: ' + path.name)
        yield path


def code(path):
    # Preserve newlines. Do not count comments or UI/log text as conditions.
    text = path.read_text(encoding='utf-8-sig')
    return re.sub(r'"(?:[^"\\\n]|\\.)*"|#[^\n]*', ' ', text)


def blocks(paths, pattern):
    result = {}
    for path in paths:
        text = code(path)
        for m in re.finditer(r'(?m)^[ \t]*(' + pattern + r')\s*=\s*\{', text):
            name = m[1]
            before = text[:m.start()]
            if before.count('{') != before.count('}'):
                continue
            if name in result:
                raise ValueError('Duplicate definition: ' + name)
            depth = 1
            for b in re.finditer('[{}]', text[m.end():]):
                depth += 1 if b[0] == '{' else -1
                if depth == 0:
                    result[name] = text[m.end():m.end()+b.start()].strip()
                    break
            else:
                raise ValueError('Unclosed definition: ' + name)
    return result


def require(condition, detail):
    if not condition:
        raise ValueError(detail)


def check(game):
    common = game / 'common'
    original = blocks(files(common / 'static_modifiers'), KEY)
    neutral = blocks(files(MOD / 'static_modifiers'), r'\w+')
    # Two UI-only country modifiers. Check the quoted assets separately since
    # code() drops strings. No other fields or unreviewed modifiers are allowed.
    status = (MOD / 'static_modifiers' / 'sihai_status.txt').read_text(encoding='utf-8-sig')
    status = re.sub(r'(?m)^[ \t]*#.*$', '', status)
    for name, icon in (('sihai45_online', 'mod_ship_sensor_range_add'),
                       ('sihai45_offline', 'mod_ghost_signal')):
        asset = f'gfx/interface/icons/modifiers/{icon}.dds'
        expected = rf'{name}\s*=\s*\{{\s*icon\s*=\s*"{re.escape(asset)}"\s*\}}'
        require(re.fullmatch(r'icon\s*=', neutral.pop(name, '')) and (game / asset).is_file(),
                'Unexpected status fields or missing stock icon: ' + name)
        status, n = re.subn(expected, '', status)
        require(n == 1, 'Unexpected status definition: ' + name)
    require(not status.strip(), 'Unexpected content in status modifiers')
    print('Two connection icons checked, no gameplay fields')
    active = {k for k, body in original.items() if body}
    require(len(active) == 13 and original.get('difficulty_ensign') == '', 'Review base definitions')
    require(active == set(neutral) and not any(neutral.values()), 'Review neutral modifier keys or bodies')
    totals = Counter()
    for key in sorted(active):
        pattern = r'\b\w+\s*=\s*[+-]?\d+(?:\.\d+)?'
        body = original[key]
        require(not re.sub(pattern, '', body).strip(), 'Review non-scalar entry: ' + key)
        kind = ('voidworm' if key.startswith('voidworm_') else 'player' if key.endswith('_player')
                else 'npc' if key.endswith('_npc') else 'regular')
        totals[kind] += len(re.findall(pattern, body))
    print('Nonempty base keys with empty counterparts:', len(active), 'numeric entries:', dict(totals))
    original_value = blocks(files(common / 'script_values'), VALUE)[VALUE]
    require(re.findall(r'\badd\s*=\s*([\d.]+)', original_value) == ['0.5', '0.25'] and
            re.findall(r'\bis_difficulty\s*=\s*(\d+)', original_value) == ['0', '1'] and
            len(re.findall(r'\bis_ai\s*=\s*no\b', original_value)) == 2, 'Review player handicap')
    values = blocks(files(MOD / 'script_values'), r'\w+')
    for key, source in (("sh_net46", "income"), ("sh_stock46", "stockpile")):
        expected = "base = 0 complex_trigger_modifier = { trigger = resource_" + source + "_compare parameters = { resource = $GOOD$ } mode = add }"
        require(" ".join(values.pop(key, "").split()) == expected, "Unexpected forecast value " + key)
    require(" ".join(values.pop("sh_line61_floor", "").split()) == "base = 0 add = trigger:fleet_power mult = 0.20",
            "Unexpected formation floor or difficulty modifier")
    require(" ".join(values.pop("sh_refit68_titan_limit", "").split()) ==
            "base = 0 add = trigger:max_naval_capacity mult = 0.10 add = 80 max = 1600",
            "Review national titan pool limit")
    require(" ".join(values.pop("sh_refit68_titan_load", "").split()) ==
            "base = 0 complex_trigger_modifier = { trigger = count_used_naval_cap parameters = { limit = { OR = { "
            "is_ship_size = titan is_ship_size = bio_titan is_ship_size = cosmo_crisis_titan "
            "is_ship_size = cosmo_crisis_stinger } } } mode = add }",
            "Review shared titan hull usage")
    require(set(values) == {VALUE} and re.fullmatch(r'base\s*=\s*0', values[VALUE]), 'Review script value')
    print(VALUE, 'base=0')
    # A line inventory, not evaluation or proof that a script is reachable.
    for directory in (common, game / 'events'):
        count = Counter()
        for path in files(directory):
            lines = code(path).splitlines()
            hits = [i for i, line in enumerate(lines, 1) if re.search(r'\bis_difficulty\b', line, re.I)]
            if not hits:
                continue
            print(path.relative_to(game), ','.join(map(str, hits)))
            count['files'] += 1
            count['lines'] += len(hits)
            count['numeric_reads'] += sum(bool(re.search(r'\btrigger:is_difficulty\b', lines[i-1], re.I))
                                          for i in hits)
        print(directory.name, dict(count))
    print('Static source inventory only. Load order, effective values and engine rules are untested.')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('game', type=Path, help='Stellaris installation containing common and events')
    check(parser.parse_args().game)
