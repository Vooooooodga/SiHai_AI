"""Guard missing hostile-action participants and unscoped job labels in 4.6.2."""

import re

from prepare_dpe46 import block, need, read
from prepare_owners80 import PREFIX, spans

RULES = 'common/game_rules/00_rules.txt'
LOC = 'common/scripted_loc/00_scripted_loc.txt'
JOBS = ('Biologist', 'Engineer', 'Technician', 'Farmer')


def prepare(game, entries):
    need(PREFIX + RULES not in entries and PREFIX + LOC not in entries,
         'Review overlapping rule or label provider')
    rules, loc = read(game, RULES), read(game, LOC)
    # The failing ROOT still has country type but an invalid ID. Reject before
    # the stock switches and dynamic flag lookup.
    rule = block(rules, 'can_take_hostile_actions')
    need(rule.count('fotd_seperatist_country@ROOT') == 1 and
         'first_contact_attack_allowed' in rule and rules.count(rule) == 1,
         'Review first-contact rules')
    first = '\n\tif = {'
    deny = """
	if = {
		limit = {
			OR = {
				NOT = { exists = ROOT }
				NOT = { exists = THIS }
			}
		}
		always = no
	}
	else_if = {"""
    need(rule.count(first) == 1, 'Review hostile-action conditional chain')
    rules = rules.replace(rule, rule.replace(first, deny, 1), 1)

    # Same no_scope check as common/inline_scripts/shroud/aura_wide_modifiers.
    # Leave country, owner and default localization choices intact.
    owner = '\n' + '\t' * 5 + 'exists = owner'
    guard = '\n' + '\t' * 5 + 'NOT = { is_scope_type = no_scope }'
    for job in JOBS:
        name = 'Get' + job + 'SwapPluralWithIcon'
        header = 'defined_text = {\n\tname = ' + name + '\n'
        need(loc.count(header) == 1, 'Review definition of ' + name)
        start = loc.index(header)
        end = loc.index('\n}', start) + 2
        definition = loc[start:end]
        need(definition.count(owner) == 2 and '\n\tdefault = ' in definition,
             'Review owner branches in ' + name)
        loc = loc[:start] + definition.replace(owner, guard + owner) + loc[end:]

    # This file replaces the stock path. The collection already supplies
    # selected rules from two other filenames. Preserve their sole ownership.
    providers = {}
    for path, data in entries.items():
        if '/common/game_rules/' not in path or not path.endswith('.txt'):
            continue
        name = path.rsplit('/', 1)[1]
        need(name in ('sihai_war.txt','expanded_undercoat_rules.txt'),
             'Review additional rule provider '+name)
        providers[name] = {key for key,_,_ in spans(data.decode('utf-8-sig'))}
    overrides = set().union(*providers.values())
    need('can_take_hostile_actions' not in overrides, 'Hostile-action owner changed')
    before = list(spans(rules))
    for key, start, end in reversed(before):
        if key in overrides:
            rules = rules[:start] + rules[end:]
    need([key for key,_,_ in spans(rules)] == [key for key,_,_ in before if key not in overrides],
         'Rule ownership mismatch')
    print('Retained existing game-rule overrides:', len({k for k,_,_ in before} & overrides))
    entries[PREFIX + RULES] = rules.encode()
    entries[PREFIX + LOC] = loc.encode()


def branch_relations(game, entries):
    """The engine also evaluates nested scopes while explaining failed construction.

    Both of these vanilla predicates already require a subject. Keep that
    requirement. Skip the scope switch when a country has no overlord.
    """
    path='common/scripted_triggers/00_scripted_triggers.txt'
    raw=entries[PREFIX+path]
    rules=raw.decode('utf-8-sig')
    original=read(game,path)
    for name in ('is_legit_or_legal_criminal','is_illegal_criminal'):
        part=block(rules,name)
        need(part==block(original,name),'Review branch office relation provider '+name)
        guarded,count=re.subn(r'(?m)(^[ \t]*is_subject = yes\n[ \t]*overlord)( = \{)',
                              r'\1?\2',part)
        need(count==2 and guarded.replace('overlord? = {','overlord = {')==part,
             'Review branch office subject scopes '+name)
        rules=rules.replace(part,guarded,1)
    entries[PREFIX+path]=rules.encode('utf-8-sig' if raw.startswith(b'\xef\xbb\xbf') else 'utf-8')


def commercial_forum(game, entries):
    """A colony reference can survive its last owner during a transition."""
    branch_relations(game,entries)
    path='common/buildings/14_branch_office_buildings.txt'
    need(not any(k.endswith('/'+path) for k in entries),'Review branch office overrides')
    source=read(game,path)
    forum=block(source,'building_commercial_forum')
    tag='has_branch_office = yes\n\t\tbranch_office_owner = {\n\t\t\tis_legit_or_legal_criminal = yes'
    need(forum.count(tag)==1,'Review commercial forum eligibility')
    new=forum.replace(tag,'exists = owner\n\t\t'+tag)
    entries[PREFIX+path]=source.replace(forum,new).encode()
