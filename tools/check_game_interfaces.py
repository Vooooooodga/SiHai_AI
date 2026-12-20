"""Read-only comparison with Stellaris 4.6.2 rules and exported script documentation.

No saves, launcher data or game launch. Symbol membership and selected event
declarations only. This does not resolve engine execution, timing or all scopes.
"""
import argparse
import re
from pathlib import Path
from check_loading import HEADER, TEXT
from check_save_surface import EVENT, blocks

ROOT = Path(__file__).resolve().parents[1] / 'mod' / 'sihai'
# One rule may use the same name repeatedly. Check literal keys, not line counts.
LITERAL = {
    'traits': ('has_trait',),
    'ship_sizes': ('is_ship_size',),
    'country_types': ('is_country_type',),
    'pop_jobs': ('job',),
    'traditions': ('has_tradition',),
    'technology': ('has_technology',),
    'ethics': ('has_ethic',),
    'leader_tiers': ('is_leader_tier',),
    'megastructures': ('is_megastructure_type',),
    'planet_classes': ('is_planet_class',),
    'starbase_modules': ('has_starbase_module',),
    'colony_types': ('has_designation', 'set_colony_type'),
    'strategic_resources': ('resource',),
    'policies': ('can_change_policy',),
    'governments/civics': ('has_valid_civic', 'has_origin'),
    'ascension_perks': ('has_ascension_perk',),
}
# Declared root types reviewed against common/on_actions/00_on_actions.txt
# and the matching stock events. This table does not test the engine callback.
ENTRY = {
    'on_new_country_selected': (389, 'country'),
    'on_yearly_pulse_country': (380, 'country'),
    'on_leader_hired': (381, 'leader'),
    'on_ship_built': (382, 'ship'),
    'on_system_survey': (384, 'country'),
    'on_leader_unassigned': (385, 'leader'),
    'on_building_starbase_outpost': (243, 'ship'),
    'on_colonization_started': (350, 'planet'),
    'on_colonized': (351, 'carrier'),
    'on_colony_transfer': (352, 'carrier'),
    'on_colony_ownerless': (352, 'carrier'),
    'on_colony_destroyed': (353, 'carrier'),
    'on_starbase_transfer': (354, 'ship'),
    'on_agenda_finished': (290, 'country'),
    'on_country_attacked': (32, 'country'),
}
# Declaration and parameter names, not alternative engine commands.
FIELDS = set('''days limit modifier factor flag value id type resource trigger amount
is_triggered_only immediate hide_window who weight scopes which category option
namespace potential policy tags variable status name job base weights parameters
cooldown side localization years desc count task title picture trade_type scope
country disabled in_construction pre_triggers safety_buffer include_deprioritized_jobs
ship_size role desired_min desired_max'''.split())


def read(path):
    if not path.is_file() or path.is_symlink():
        raise ValueError('Expected a regular file: ' + path.name)
    return path.read_text(encoding='utf-8-sig')


def folder(path):
    if not path.is_dir() or path.is_symlink():
        raise ValueError('Expected an ordinary directory: ' + path.name)
    return '\n'.join(TEXT.sub(' ', read(f)) for f in sorted(path.glob('*.txt')))


def expect(condition, detail):
    if not condition:
        raise ValueError(detail)


def check(game, docs):
    base = game / 'common'
    local = ROOT / 'common'
    source = '\n'.join(folder(local / sub) for sub in ('scripted_effects','scripted_triggers','ai_budget'))
    events = folder(ROOT / 'events')
    source += '\n' + events
    callbacks = folder(local / 'on_actions')
    hooks = {key for key, _, level in blocks(callbacks) if not level}
    declared = set(re.findall(r'(?m)^\s*(on_\w+)\s*=\s*\{', folder(base / 'on_actions')))
    expect(hooks and hooks <= declared, 'Unknown callbacks: ' + str(sorted(hooks-declared)))
    ids = {event: scope for scope, event in EVENT.findall(events)}
    links = [(key, name) for key, body, level in blocks(callbacks) if not level
             for name in re.findall(r'\bsihaiwater\.\d+\b', body)]
    expect(len(links) == len(set(links)), 'Repeated event within a callback')
    expect(all(name in ids for _, name in links), 'Callback references an absent event')
    for key, (number, scope) in ENTRY.items():
        name = 'sihaiwater.' + str(number)
        expect((key, name) in links and ids[name] == scope + '_event', 'Review ' + key + ' -> ' + name)
    print('Callback names:',len(hooks),'links:',len(links),'reviewed root declarations:',len(ENTRY))

    # Match lower-case simple names only. Excludes parameter templates and
    # chained scopes. Entries on the left of comparisons need a known name.
    # Event option field, verified separately from effects and triggers.
    # Check for the stock syntax without relying on undocumented timeout behaviour.
    stock = TEXT.sub(' ',read(game / 'events' / 'astral_planes_events.txt'))
    expect(any(key == 'option' and re.search(r'\bdefault_hide_option\s*=\s*yes\b', body)
               for key,body,_ in blocks(stock)), 'Review stock event option field')
    known = {'default_hide_option'}
    for name in ('effects', 'triggers', 'scopes'):
        known.update(re.findall(r'(?m)^(\w+) - ', read(docs / (name + '.log'))))
    for sub in ('scripted_effects','scripted_triggers'):
        known.update(HEADER.findall(folder(base / sub)))
        known.update(HEADER.findall(folder(local / sub)))
    known.update(HEADER.findall(folder(local / 'ai_budget')))
    used = set(re.findall(r'(?<![.$\w:])([a-z_]\w*)\s*[=<>]',source)) - FIELDS
    expect(not used-known, 'Review command spellings: ' + str(sorted(used-known)))
    print('Distinct simple command/definition names:',len(used))
    total = 0
    for sub, keywords in LITERAL.items():
        available = set(HEADER.findall(folder(base / sub)))
        keys = set(re.findall(r'\b(?:'+'|'.join(keywords)+r')\s*=\s*([a-z_]\w*)\b(?!\$)',source))
        expect(available and keys and keys <= available, 'Review ' + sub + ': ' + str(sorted(keys-available)))
        total += len(keys)
    print('Literal names across',len(LITERAL),'rule folders:',total)

    agendas = set(HEADER.findall(folder(base / 'council_agendas')))
    finish = set(HEADER.findall(folder(base / 'static_modifiers')))
    picks, records = (set(re.findall(r'\bsh_council28_'+verb+r'\s*=\s*\{\s*TOPIC\s*=\s*(\w+)\s*\}',source))
                      for verb in ('select','remember'))
    expect(picks and picks == records, 'Agenda selection and cooldown lookup differ')
    for topic in picks:
        name = 'agenda_' + topic
        expect(name in agendas and name+'_finish' in finish, 'Unknown agenda or modifier: ' + name)
    print('Agenda topics with matching records and finish modifiers:',len(picks))
    print('Static names only. No engine load, live scope execution or effective behavior verified.')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('game',type=Path)
    parser.add_argument('docs',type=Path,help='Existing script_documentation directory')
    args = parser.parse_args()
    check(args.game,args.docs)
