"""Cancel two now-ineligible criminal office builds on a host commercial pact.

Apply only to the staged local 4.6.2 profile after prepare_scope122.commercial_forum.
Does not issue orders, replace conversions, script refunds or change eligibility.
"""
from prepare_dpe46 import block, compact, masked, need, read
from prepare_owners80 import PREFIX

RULES = 'common/scripted_triggers/00_scripted_triggers.txt'
FILE = 'common/buildings/14_branch_office_buildings.txt'
PAIRS = {'building_smuggling_rings':'building_commercial_forum',
         'building_pirate_haven':'building_military_contractors'}
TARGETS = tuple(PAIRS)
# crime.1000 uses prev.owner inside branch_office_owner. This is the current
# host of this colony, even when the calling context's root is not the colony.
ABORT = '''\tabort_construction_trigger = {
\t\texists = owner
\t\thas_branch_office = yes
\t\texists = branch_office_owner
\t\tbranch_office_owner? = {
\t\t\tis_criminal_syndicate = yes
\t\t\thas_commercial_pact = prev.owner
\t\t}
\t}
'''


def verify(game, before, rules, after):
    """Check the two staged predicate owners and the exact reversible delta."""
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
    need('abort_construction_trigger' in read(game,'common/buildings/00_example.txt'),
         'Review construction cancellation support')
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
             and compact(block(legal,'convert_to'))=='convert_to={'+name+'}'
             and legal==block(after,counterpart),
             'Review office conversion for '+counterpart)
        now = block(after,name)
        need(block(now,'abort_construction_trigger')==ABORT.rstrip()
             and now.replace(ABORT,'')==old,'Missing or misplaced construction guard for '+name)
    need(after.count(ABORT)==2 and after.replace(ABORT,'')==before,
         'Unexpected branch building changes')


def prepare(game, entries):
    """Only change a fully validated copy, never the installed game."""
    need(PREFIX+FILE in entries and PREFIX+RULES in entries,'Run commercial_forum before branch guards')
    before = entries[PREFIX+FILE].decode('utf-8')
    rules = entries[PREFIX+RULES].decode('utf-8')
    after = before
    for name in TARGETS:
        original = block(before,name)
        anchor = block(original,'destroy_trigger')
        revised = original.replace(anchor,ABORT+anchor,1)
        after = after.replace(original,revised,1)
    verify(game,before,rules,after)
    entries[PREFIX+FILE] = after.encode('utf-8')
