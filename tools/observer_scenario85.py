"""Private single-game observer preset. Change defaults, never a live galaxy.

Keep the original scenario keys: stock crisis, storm and initializer scripts
test galaxy_size = small. A new key would not exercise the same branches.
"""
from pathlib import Path
import re

from prepare_dpe46 import compact, masked, need, read
from prepare_owners80 import PREFIX, spans


def prepare(game, entries, order):
    need(len(order) == 15 and order[-1] == PREFIX.rstrip('/') + '.mod',
         'Observer preset requires the 15-entry profile with local overlay last')
    root = 'map/setup_scenarios/'
    need(not any('/' + root in name for name in entries), 'Review existing map settings')
    scenarios = {}
    for path in sorted((Path(game) / root).glob('*.txt')):
        src = read(game, root + path.name)
        if re.search(r'(?m)^\s*default\s*=\s*yes\b', masked(src)):
            need(path.name == 'medium.txt', 'Review additional default galaxy')
        if path.name in ('small.txt', 'medium.txt'):
            need([key for key, _, _ in spans(src)] == ['setup_scenario'] and
                 src.count('name = "' + path.stem + '"') == 1, 'Review scenario ' + path.name)
            scenarios[path.stem] = src
    need(len(scenarios) == 2, 'Expected stock small and medium galaxy settings')
    small, medium = scenarios['small'], scenarios['medium']
    default = '\tdefault = yes\n'
    need(medium.count(default) == 1 and 'default=yes' not in compact(small),
         'Review default galaxy')
    need('num_empires={min=0max=12}' in compact(small), 'Review small galaxy AI limit')
    for key, old, new in (
        ('num_stars', '400', '400'),
        ('num_empire_default', '6', '12'),
        ('advanced_empire_default', '1', '2'),
        ('fallen_empire_default', '1', '1'),
        ('marauder_empire_default', '1', '1'),
        ('primitive_odds', '1.0', '2.0'),
    ):
        line = '\t' + key + ' = ' + old + '\n'
        need(small.count(line) == 1, 'Review small galaxy field ' + key)
        small = small.replace(line, (default if key == 'num_stars' else '') +
                              '\t' + key + ' = ' + new + '\n')
    entries[PREFIX + root + 'small.txt'] = small.encode('utf-8')
    entries[PREFIX + root + 'medium.txt'] = medium.replace(default, '').encode('utf-8')
    print('Observer defaults: small, 400 stars, 12 AI incl. 2 advanced, '
          '1 fallen, 1 marauder, pre-FTL 2x. Check the final settings in game.')
