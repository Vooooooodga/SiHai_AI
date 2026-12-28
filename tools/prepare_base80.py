"""Private Expanded Mods Base 4.6 fixes for this five-mod playset only.

Return in-memory overrides. Never edit workshop sources or distribute the
generated third-party files. Re-review before adding other Expanded mods.
"""
from collections import Counter
import json
import re

from prepare_dpe46 import masked, need, read, subscription


AMENITIES = 'jobs/automodding_priority_amenities'
# Normalized UTF-8 character counts and exact active calls in each source.
SITES = {
    'common/pop_categories/00_social_classes.txt':
        (7670, {'pop_categories/facpol_pop_triggered_modifiers': 3}),
    'common/pop_jobs/02_specialist_jobs.txt': (111134, {AMENITIES: 1}),
    'common/pop_jobs/03_worker_jobs.txt': (31914, {AMENITIES: 1}),
    'common/pop_jobs/04_gestalt_jobs.txt': (83060, {AMENITIES: 2}),
    'common/pop_jobs/08_overlord_jobs.txt': (48950, {AMENITIES: 2}),
    'common/scripted_effects/zz_undercoat_start_of_game_effects.txt':
        (29083, {'game_start/origin_exploited_homeworld': 1, 'game_start/origin_extant_creators': 1}),
    'common/inline_scripts/game_start/civics.txt':
        (1727, {'game_start/civic_agrarian': 1, 'game_start/civic_crafters': 1}),
}

# Missing expansion predicates. (positive, negative) calls in Base. A negative
# test must still pass without the expansion. Do not alias them to similarly
# named stock traits: Base already tests those on separate branches.
ABSENT = {
    'has_any_dianite_zone': (3, 0),
    'has_any_engos_zone': (4, 0),
    'has_any_replicator_zone': (3, 0),
    'miner_is_mineral_diver_trigger': (2, 0),
    'pd_is_pd_arcology': (1, 0),
    # Expanded Base supplies a partial set of Planetary Diversity checks.
    # Vanilla planet classes stay active in the neighbouring OR branches.
    'pd_is_planet_class_gaia': (1, 0),
    'pd_is_planet_class_hive_all': (1, 0),
    'pd_is_planet_class_machine_all': (1, 0),
    'pd_is_planet_class_nuked': (1, 0),
    'pd_is_pc_hothouse': (1, 0),
    'is_exp_tree_caretaker': (14, 0),
    'is_exp_cooperative': (9, 2),
    'is_exp_private_auth': (4, 1),
    'is_exp_clone': (1, 0),
    'is_exp_memorex_comatos': (1, 0),
    'is_exp_lithoid_shiny': (2, 0),
    'is_exp_pheremone': (2, 0),
}


def prepare(game, ws):
    meta = json.loads(read(game,'launcher-settings.json'))
    need(meta.get('gameId')=='stellaris' and meta.get('rawVersion')=='v4.6.2'
         and '(9281)' in meta.get('version',''), 'Expected Stellaris 4.6.2 (9281)')
    base = subscription(ws,'2994821528','4.6.*','v4.6.*')
    roots = (game,base,subscription(ws,'3610149307','0.21.8','v4.6.2'),
             subscription(ws,'2574175110','4.6','v4.6.*'),
             subscription(ws,'3496262792','1.11.0','v4.6.*'),
             subscription(ws,'3571310683','1.4.0','v4.5.*'))
    targets = {key for _, sites in SITES.values() for key in sites}
    output = {}
    key = 'common/scripted_triggers/sihai_missing_expansions80.txt'
    for root in roots:
        for name in targets:
            path = root/'common/inline_scripts'/(name+'.txt')
            need(not path.exists() and not path.is_symlink(), 'Inline provider present: '+name)
        need(not (root/key).exists(), 'Existing Base compatibility file')
        # Read with utf-8-sig: a leading byte order mark cannot hide a writer.
        for file in (root/'common/scripted_triggers').rglob('*.txt'):
            text = masked(read(root,file.relative_to(root)))
            names = set(re.findall(r'\b(\w+)\s*=\s*\{',text))
            need(not names.intersection(ABSENT), 'Expansion trigger provider: '+file.name)
    for rel,(length,wanted) in SITES.items():
        need(not any((r/rel).exists() for r in roots[2:]), 'Another mod supplies '+rel)
        text = read(base,rel,length)
        for name,count in wanted.items():
            # Match only the standalone statement, never a parameterized
            # call, comment, quoted example or enclosing job definition.
            pattern = r'^[ \t]*inline_script[ \t]*=[ \t]*"'+re.escape(name)+r'"[ \t]*$'
            text,found = re.subn(pattern,'',text,flags=re.M)
            need(found == count and name not in text, 'Changed inline sites: '+rel+' / '+name)
        need(masked(text).strip(), 'Would empty '+rel)
        output[rel] = text

    calls = Counter()
    for file in (base/'common').rglob('*.txt'):
        body = masked(read(base,file.relative_to(base)))
        calls.update(re.findall(r'\b(\w+)\s*=\s*(yes|no)\b',body))
    for name,expected in ABSENT.items():
        need((calls[name,'yes'],calls[name,'no'])==expected, 'Review predicate use: '+name)
    output[key] = '# Only for the five-source profile without the optional expansions.\n' + ''.join(
        name+' = { always = no }\n' for name in sorted(ABSENT))
    return output
