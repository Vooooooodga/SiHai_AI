"""Trace mixed effect warnings without suppressing check_loading failures."""
from argparse import ArgumentParser
from collections import Counter
from pathlib import Path
import re
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
from check_collection79 import TOKEN, WORKSHOP
from check_loading import PARAM, definitions
from prepare_dpe46 import need


FOLDER = 'common/scripted_effects'


def read_effects(root, keys):
    """Compare full top-level token streams, keeping quoted keys and values."""
    found = {}
    for path in (root / FOLDER).glob('*.txt'):
        source = path.read_text(encoding='utf-8-sig')
        if not any(key in source for key in keys):
            continue
        tokens = tuple(t[0] for t in TOKEN.finditer(source) if not t[0].startswith('#'))
        depth, start = 0, None
        for i, token in enumerate(tokens):
            if depth == 0 and token in keys and tokens[i+1:i+3] == ('=', '{'):
                start = i
            depth += (token == '{') - (token == '}')
            if token == '}' and depth == 0 and start is not None:
                key = tokens[start]
                need(key not in found, 'Multiple sources in one directory for '+key)
                found[key] = tokens[start:i+1]
                start = None
        need(depth == 0, 'Unbalanced file '+path.name)
    return found


def lists(tokens):
    for i, token in enumerate(tokens):
        if token != 'random_list' or tokens[i+1:i+3] != ('=', '{'):
            continue
        depth, j = 1, i+3
        while depth and j < len(tokens):
            depth += (tokens[j] == '{') - (tokens[j] == '}')
            j += 1
        need(depth == 0, 'Incomplete random_list')
        yield tokens[i:j]


def check(game, workshop, mod, before=None):
    keys = {name for name, (code, body) in definitions(mod/FOLDER).items()
            if PARAM.search(body) and re.search(r'\brandom_list\s*=\s*\{', code)}
    current = read_effects(mod, keys)
    need(current.keys() == keys, 'Incomplete effect scan')
    if before:
        need(current == read_effects(before, keys), 'One or more mixed effects changed')
    original = read_effects(game, keys)
    eed = read_effects(workshop / WORKSHOP['EED'], keys)
    same = Counter()
    for key, body in current.items():
        if body == original.get(key):
            same['game'] += 1
        elif body == eed.get(key):
            same['EED'] += 1
        else:
            need(key == 'achieve_ftl_effect' and key in eed, 'Review mixed effect '+key)
            old = eed[key]
            rolls = list(lists(body))
            need(len(rolls) == 2 and rolls == list(lists(old)), 'Changed pre-FTL rolls')
            need(Counter(PARAM.findall(' '.join(body))) == Counter(PARAM.findall(' '.join(old))),
                 'Changed pre-FTL parameter references')
            same['EED adapted'] += 1
    print(len(keys),'mixed effects.',dict(same))
    print('Source comparison only. Engine expansion and runtime behavior remain untested.')


if __name__ == '__main__':
    parser = ArgumentParser(description=__doc__)
    for key in ('game', 'workshop', 'mod'):
        parser.add_argument(key, type=Path)
    parser.add_argument('--before', type=Path)
    check(**vars(parser.parse_args()))
