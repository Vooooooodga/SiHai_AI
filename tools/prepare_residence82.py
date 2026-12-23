"""Private 4.6.2 residence investigation. Never write to the installed game or a live run."""
import re

from prepare_dpe46 import need, read, masked
from prepare_owners80 import spans, PREFIX

BUILDING = 'building_luxury_residence'
BUILDINGS = 'common/buildings/07_amenity_buildings.txt'
CORE = 'mod/sihai/'
OP = 'has_carrier_flag = ignore_ai_building_limitations'


def section(text, name):
    hits = [(i,j) for key,i,j in spans(masked(text)) if key == name]
    need(len(hits)==1, 'Expected one '+name)
    return hits[0]


THEATRE = 'building_holo_theatres'
HOUSING = (BUILDING, 'building_communal_housing', 'building_drone_storage', 'building_hive_warren')
ADMISSION = (*HOUSING, THEATRE)


def move_gate(stock, merged, building=BUILDING):
    """Move only the volatile admission criterion. No exemption or resource effects."""
    i,j = section(merged,building)
    x,y = section(stock,building)
    obj = merged[i:j]
    need(stock[x:y]==obj, 'Residence diverged from 4.6.2')
    begin = obj.index('{')+1
    body = obj[begin:-1]
    a,b = section(body,'potential')
    need(building in ADMISSION, 'Unreviewed amenity building')
    allows = [(x,y) for k,x,y in spans(masked(body)) if k=='allow']
    if building == THEATRE:
        need(len(allows)==1 and allows[0][0] > b and
             masked(body[slice(*allows[0])]).split()==['allow','=','{','}'],
             'Review theatre admission rules')
    else:
        need(not allows, 'Review residence admission rules')
    inner = body.index('{',a)+1
    checks = body[inner:b-1]
    gates = [(left,right) for k,left,right in spans(masked(checks))
             if k=='OR' and OP in checks[left:right]]
    need(len(gates)==1,'Changed AI admission conditions')
    left,right = gates[0]
    gate = checks[left:right]
    tokens = masked(gate).split()
    need(tokens == ('OR = { '+OP+' owner = { is_ai = no } free_amenities < @amenity_ai_limit '
                    + ('days_passed = 0 }' if building in HOUSING else '}')).split(), 'Changed threshold or exceptions')
    # Keep all permanent visibility/eligibility checks and the complete OR.
    without = body[:inner+left] + body[inner+right:]
    if allows:
        start,end = section(without,'allow')
        pos = without.index('{',start,end)+1
        added = '\n\t\t'+gate
    else:
        pos = b-len(gate)
        added = '\n\n\tallow = {\n\t\t'+gate+'\n\t}'
    revised = without[:pos]+added+without[pos:]
    section(revised,'allow')
    section(revised,'potential')
    need(revised.count(gate)==1 and revised.replace(added,'',1)==body.replace(gate,'',1),
         'Unrelated residence change')
    return merged[:i]+obj[:begin]+revised+'}'+merged[j:]


def player_admission(game, entries):
    # Keep player output independent from optional observer instrumentation.
    stock = read(game, BUILDINGS)
    key = PREFIX + BUILDINGS
    need(key in entries, 'Missing merged amenity definitions')
    src = entries[key].decode('utf-8')
    for building in ADMISSION:
        src = move_gate(stock, src, building)
    entries[key] = src.encode('utf-8')


def probe(src, event, stage):
    """Add observations only to the existing callbacks. No persistent state or new event."""
    event_key = 'id = sihaiwater.'+event+'\n'
    matches = [(i,j) for k,i,j in spans(masked(src)) if k=='carrier_event' and event_key in src[i:j]]
    need(len(matches)==1, 'Missing residence callback: '+event)
    i,j = matches[0]
    body = src[i:j]
    need(body.count('immediate = {')==1 and 'exists = owner' in body, 'Callback contract changed')
    at = i+body.index('immediate = {')+len('immediate = {')
    checks = [('changed','last_building_changed = '+BUILDING),
              ('below','free_amenities < @amenity_ai_limit'),
              ('override',OP),
              ('day_zero','days_passed = 0'),
              ('queued','has_building_construction = '+BUILDING),
              ('present','num_buildings = { type = '+BUILDING+' in_construction = no value > 0 }')]
    lines = ['','        if = {','            limit = { last_building_changed = '+BUILDING+' }',
             '            log = "SIHAI82 RESIDENCE '+stage+' [Owner.GetName] / [This.GetName]"']
    for label,test in checks[1:]:
        lines.extend(['            if = { limit = { '+test+' } log = "SIHAI82 RESIDENCE '+label+' yes" }',
                      '            else = { log = "SIHAI82 RESIDENCE '+label+' no" }'])
    lines.extend(['        }','        '])
    # A holding can be granted without a normal queue. These samples
    # only cover the existing AI callbacks; the origin has its own probe.
    lines.extend(['if = {', '            limit = { last_building_changed = holding_garrison }',
                  '            log = "SIHAI85 GARRISON '+stage+'"'])
    for label,kind in [('existing','no'), ('pending','yes')]:
        lines.append('            if = { limit = { num_buildings = { owner_type = subject_holding '
                     'type = holding_garrison in_construction = '+kind+' value > 0 } } '
                     'log = "SIHAI85 GARRISON '+label+'" }')
    lines.extend(['        }','        '])
    result = src[:at]+'\n'.join(lines)+src[at:]
    list(spans(masked(result)))
    return result


def prepare(game, entries, order, mode):
    need(mode in ('observe','allow') and len(order)==15, 'Requires the 15-entry collection')
    text = read(game,'common/scripted_variables/00_scripted_variables.txt')
    need(re.search(r'(?m)^@amenity_ai_limit\s*=\s*500\b',text), 'Review amenities threshold')
    for f,evs in [('sihai_orders',[('61','queue'),('62','unqueue')]),('sihai_projects',[('46','complete_callback')])]:
        name = 'events/'+f+'.txt'
        need(PREFIX+name not in entries, 'Existing event overlay: '+name)
        src = entries[CORE+name].decode('utf-8')
        for event,stage in evs:
            src = probe(src,event,stage)
        entries[PREFIX+name] = src.encode('utf-8')
    old = entries[PREFIX+BUILDINGS].decode('utf-8')
    moved = move_gate(read(game,BUILDINGS),old)
    if mode=='allow':
        entries[PREFIX+BUILDINGS] = moved.encode('utf-8')
    print('Private residence diagnostics:',mode,'(no game launched)')
