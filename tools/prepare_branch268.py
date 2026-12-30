"""Verify criminal office eligibility and preserve the game's conversion rules.

The 4.6.2 building parser rejected abort_construction_trigger at both sites.
Commented examples and keys on starbase buildings are not evidence of support.
"""
from prepare_dpe46 import block, compact, masked, need, read
from prepare_owners80 import PREFIX

RULES = 'common/scripted_triggers/00_scripted_triggers.txt'
FILE = 'common/buildings/14_branch_office_buildings.txt'
PAIRS = {'building_smuggling_rings':'building_commercial_forum',
         'building_pirate_haven':'building_military_contractors'}
TARGETS = tuple(PAIRS)


def verify(game, before, rules):
    """Check the staged predicates and reject the unsupported building key."""
    need('abort_construction_trigger' not in masked(before),
         'The game rejects abort_construction_trigger on branch office buildings')
    original = read(game,RULES)
    for name in ('is_legit_or_legal_criminal','is_illegal_criminal'):
        term = block(rules,name)
        need(term.count('overlord? = {')==2 and
             term.replace('overlord? = {','overlord = {')==block(original,name),
             'Review subject or office eligibility changes in '+name)
    need(compact(block(rules,'is_illegal_criminal')).startswith(
             'is_illegal_criminal={is_criminal_syndicate=yesNOT={has_commercial_pact=root.owner')
         and 'has_commercial_pact=root.owner' in compact(block(rules,'is_legit_or_legal_criminal')),
         'Review commercial pact eligibility')
    stock = read(game,FILE)
    for name, counterpart in PAIRS.items():
        old = block(before,name)
        legal = block(before,counterpart)
        need(old==block(stock,name) and 'abort' not in masked(old)
             and 'owner_type=corporate' in compact(old)
             and 'potential={has_branch_office=yesbranch_office_owner={is_illegal_criminal=yes}}'
                 in compact(old)
             and compact(block(old,'destroy_trigger'))==
                 'destroy_trigger={exists=ownerbranch_office_owner={is_legit_or_legal_criminal=yes}}'
             and compact(block(old,'convert_to'))=='convert_to={'+counterpart+'}',
             'Review construction eligibility for '+name)
        host = 'exists=owner' if counterpart=='building_commercial_forum' else ''
        need('potential={'+host+'has_branch_office=yesbranch_office_owner={is_legit_or_legal_criminal=yes}}'
                  in compact(legal)
             and compact(block(legal,'destroy_trigger'))==
                 'destroy_trigger={exists=ownerbranch_office_owner={is_illegal_criminal=yes}}'
             and compact(block(legal,'convert_to'))=='convert_to={'+name+'}',
             'Review office conversion for '+counterpart)


def prepare(game, entries):
    """Validate the staged file in place. Do not add queue cancellation rules."""
    need(PREFIX+FILE in entries and PREFIX+RULES in entries,'Run commercial_forum before branch checks')
    verify(game,entries[PREFIX+FILE].decode('utf-8'),entries[PREFIX+RULES].decode('utf-8'))
