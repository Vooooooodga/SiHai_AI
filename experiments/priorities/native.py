"""Optional 4.6.2 read-only cross-check of local identifiers and documented scopes."""
from pathlib import Path
import json
import re
import sys

if not __debug__:
    raise RuntimeError('Run without optimization')
common = Path(sys.argv[1]) / 'common'
index = Path(sys.argv[2]) / 'triggers.log'


def read(path):
    assert path.is_file() and not path.is_symlink()
    return path.read_text(encoding='utf-8-sig')


def block(file, name):
    txt = re.sub(r'#[^\n]*', '', read(common / file))
    matches = list(re.finditer(r'^' + name + r'\s*=\s*\{', txt, re.M))
    assert len(matches) == 1, name
    start = matches[0].end()
    depth = 1
    for j in range(start, len(txt)):
        depth += int(txt[j] == '{') - int(txt[j] == '}')
        if not depth:
            return ' '.join(txt[start:j].split())
    raise ValueError(name)


ethics = 'xenophile xenophobe pacifist militarist egalitarian authoritarian materialist spiritualist'.split()
for ethic in ethics:
    file = 'scripted_triggers/00_scripted_triggers.txt'
    assert 'is_fanatic_' + ethic + ' = yes' in block(file, 'is_' + ethic)
    strong = block(file, 'is_fanatic_' + ethic)
    for label in ['fanatic', 'absolute']:
        assert 'has_ethic = ethic_' + label + '_' + ethic in strong
for civic in ('servitor', 'assimilator'):
    block('governments/civics/02_gestalt_civics.txt', 'civic_machine_' + civic)
assert 'is_unemployment_job = yes' in block('pop_categories/02_other_categories.txt', 'bio_trophy_unemployment')
block('traditions/01_virtuality.txt', 'tr_virtuality_finish')
nano = block('traditions/01_nanotech.txt', 'tr_nanotech_1')
for job, district in [('miners', 'mining'), ('farmers', 'farming')]:
    assert 'planet_' + job + '_nanites_produces_add = 0.2' in nano
    block('districts/02_rural_districts.txt', 'district_' + district)
scopes = {
    'country': 'has_active_tradition has_valid_civic any_owned_colony resource_income_compare has_monthly_income',
    'planet': 'is_controlled_by is_owned_by is_under_colonization has_orbital_bombardment has_building_construction free_building_slots free_district_slots free_housing free_jobs num_free_districts num_unemployed any_owned_pop_group',
    'pop_group': 'is_pop_category is_being_assimilated'
}
entries = read(index).split('\n\n')
for scope, keys in scopes.items():
    for key in keys.split():
        docs = [line for entry in entries if entry.startswith(key + ' - ')
                for line in entry.splitlines() if line.startswith('Supported Scopes:')]
        assert any(scope in line.split() for line in docs), (scope, key)
print(json.dumps(dict(scope='Static references only, not an engine validation.',
                      ethicPairs=len(ethics), civics=2, traditions=2, districts=2,
                      documentedConditions=sum(len(keys.split()) for keys in scopes.values())),
                 sort_keys=True, indent=2))
