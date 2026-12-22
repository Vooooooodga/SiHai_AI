"""Private EED first-contact survey. Never use either country's capital as an anchor."""
import re
from textwrap import indent

from prepare_dpe46 import block, compact, masked, need, read
from prepare_eed80 import event_spans
from prepare_owners80 import PREFIX

PATH = 'events/diplo_first_contact_events.txt'
EED = 'mod/local_2574175110/' + PATH
RULES = 'common/scripted_triggers/02_scripted_triggers_first_contact.txt'


def prepare(game, entries, order):
    need(len(order) == 15 and order[-1] == 'mod/sihai_local80.mod'
         and 'mod/local_2574175110.mod' in order, 'Expected full private EED profile')
    for name, data in entries.items():
        if name == EED or not name.endswith('.txt'):
            continue
        need(not name.endswith(('/'+PATH, '/'+RULES)), 'Review first-contact provider '+name)
        if '/events/' in name and b'diplocontact.' in data:
            need(not re.search(r'\bid\s*=\s*diplocontact\.[12]\b', masked(data.decode('utf-8-sig'))),
                 'Review alternate first-contact event '+name)
        if '/common/scripted_triggers/' in name and b'first_contact_can_see_their_system' in data:
            need(not re.search(r'\bfirst_contact_can_see_their_system\s*=\s*\{', masked(data.decode('utf-8-sig'))),
                 'Review first-contact visibility '+name)

    # Apply the stock visibility test to each individual system. The
    # country-wide trigger only checks whether *any* system is known.
    visible = ('OR = { is_in_sensor_range_of_country = root.owner '
               'root.owner = { intel_level = { level > low system = prev } } }')
    rule = block(read(game, RULES), 'first_contact_can_see_their_system')
    need(compact(rule) == 'first_contact_can_see_their_system={contact_country={any_system_within_border={'
         + compact(visible) + '}}}', 'Review 4.6.2 first contact sight rules')

    raw = entries[EED].decode('utf-8')
    newline = '\r\n' if '\r\n' in raw else '\n'
    src = raw.replace('\r\n', '\n')
    events = list(event_spans(src))
    need(len(src) == 1729 and [(k,t) for k,t,_,_ in events] == [
        ('diplocontact.1','first_contact_event'), ('diplocontact.2','first_contact_event')],
        'Review EED contact events')
    _, _, i, j = events[0]
    event = src[i:j]
    immediate = block(event, 'immediate')
    need(compact(immediate) == (
        'immediate={add_stage_clues=2while={count=3closest_system={limit={'
        'exists=space_ownerspace_owner={is_same_empire=root.contact_country}'
        'NOT={is_surveyed={who=root.ownerstatus=yes}}}'
        'set_surveyed={surveyed=yessurveyor=root.owner}}}}'),
        'Review EED survey limits')

    # The root is the first-contact site. Only its solar system provides
    # a real map coordinate. Missing or unseen anchors still earn clues.
    loop = block(immediate, 'while')
    marker = '\t'*5 + 'exists = space_owner'
    need(loop.count(marker) == 1, 'Review closest-system filter')
    restricted = loop.replace(marker, '\t'*5 + visible + '\n' + marker)
    wrapped = '''        if = {
            limit = {
                exists = owner
                exists = contact_country
                exists = solar_system
                solar_system = { VISIBLE }
            }
            solar_system = {
LOOP
            }
        }
        else = { log = "SIHAI86 CONTACT survey skipped no visible contact system" }'''
    wrapped = wrapped.replace('VISIBLE', visible).replace('LOOP', indent(restricted, '\t\t'))
    revised = src[:i] + event.replace(loop, wrapped) + src[j:]
    need(revised.replace(wrapped, loop, 1) == src and
         len(list(event_spans(revised))) == len(events) and
         revised.count(visible) == 2 and src.replace('\n', newline) == raw,
         'Unexpected change to EED contact events')
    entries[PREFIX+PATH] = revised.replace('\n', newline).encode('utf-8')
