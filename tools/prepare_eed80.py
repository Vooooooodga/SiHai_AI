"""Local EED fixes for the reviewed five-mod stack. No third-party output in Git."""
import re

from prepare_dpe46 import read, need, masked


def replace(source, pattern, value, expected):
    result, count = re.subn(pattern, value, source, flags=re.M)
    need(count == expected, f'Unexpected EED sites for {pattern}: {count}')
    return result


def starbase(source, roots):
    # Keep an operation's availability test and its matching weighted outcome
    # together. Never turn a non-applicable removal into a removal of all slots.
    for key in ('module', 'building'):
        available = set()
        for root in roots:
            for file in (root/'common'/('starbase_'+key+'s')).glob('*.txt'):
                s = masked(read(root, file.relative_to(root)))
                available.update(re.findall(r'(?m)^([A-Za-z0-9_]+)\s*=\s*\{', s))
        targets = set(re.findall(r'has_starbase_'+key+r'\s*=\s*(\w+)', masked(source)))
        missing = targets - available
        need(len(available) > 5 and len(missing) < len(targets), 'Invalid starbase catalog')
        print('Unavailable EED', key, 'choices omitted:', len(missing))
        for target in sorted(missing):
            check = 'has_starbase_'+key+' = '+target
            action = 'remove_starbase_'+key+' = { '+key+' = '+target+' }'
            source = replace(source, '^\t{5}'+check+'[ \t]*$', '', 1)
            # Only match a single weighted option at this indent.
            pattern = r'^\t{3}\d+ = \{\n(?:\t{4,}[^\n]*\n)+^\t{3}\}$'
            choices = [m[0] for m in re.finditer(pattern, source, re.M)
                       if action in m[0] and 'NOT = { '+check+' }' in m[0]]
            need(len(choices) == 1 and choices[0].count('remove_starbase_') == 1
                 and choices[0].count('factor = 0') == 2, 'Check option '+target)
            source = source.replace(choices[0], '', 1)
    need(not re.search(r'\bOR\s*=\s*\{\s*\}', masked(source)), 'Empty OR after removal')
    return source



# Duplicate definitions reported by 4.6.2 in the joint profile. The ! files
# are loaded first; leave those events in their own namespace, with their
# original @constants and references. Remove only rejected later definitions.
SHADOWED = {
    'biogenesis_events': (206919,1), 'cosmic_storms_events_1': (100462,1),
    'distant_stars_events_1': (209023,1), 'distant_stars_events_2': (189373,1),
    'distant_stars_events_3': (48637,1), 'envoy_events': (66548,15),
    'federations_election_events': (78878,5), 'federations_events_1': (65032,6),
    'first_contact_dlc_events': (217732,20), 'first_contact_dlc_operations_events': (80271,3),
    'first_contact_dlc_situation_events': (157701,6), 'first_contact_events': (185842,2),
    'nemesis_custodian_events': (15785,4), 'nemesis_emperor_events': (45168,4),
    'nemesis_espionage_events': (62854,5), 'nemesis_operations_events_1': (133833,12),
    'nemesis_operations_events_2': (49511,6), 'observation_events': (129209,20),
    'on_action_events_1': (194687,3),
}


def event_spans(text):
    plain = masked(text)
    for match in re.finditer(r'(?m)^((?:\w+_)?event)\s*=\s*\{\s*id\s*=\s*(\w+\.\d+)\b', plain):
        depth = 1
        for pos in range(match.end(), len(plain)):
            depth += (plain[pos]=='{') - (plain[pos]=='}')
            if not depth:
                yield match[2], match[1], match.start(), pos+1
                break
        else:
            raise ValueError('Unclosed event '+match[2])


def event_overrides(roots, out):
    game,base,_,eed = roots[:4]
    path = 'events/!nemesis_operations_diplo_events.txt'
    text = out[path]
    a,b = [(start,end) for key,_,start,end in event_spans(text) if key=='operation.6206']
    need('privateers_trade_protection' not in text[slice(*a)] and
         text[slice(*b)].count('privateers_trade_protection')==2, 'Review privateer duplicate')
    out[path] = text[:b[0]]+text[b[1]:]
    winners = {}
    for root in (base,eed):
        for f in sorted((root/'events').glob('!*.txt')):
            path = f.relative_to(root).as_posix()
            text = out[path] if path in out else read(root,path)
            for key,kind,_,_ in event_spans(text):
                need(key not in winners, 'Conflicting early events: '+key)
                winners[key] = kind
    removed=set()
    for stem,(size,count) in SHADOWED.items():
        path = 'events/'+stem+'.txt'
        need(not any((r/path).exists() for r in roots[1:]), 'Additional owner of '+path)
        text = read(game,path,size)
        entries = list(event_spans(text))
        keep = [(k,kind) for k,kind,_,_ in entries if k not in winners]
        need(len(entries)-len(keep)==count, 'Changed event overrides: '+path)
        for k,kind,start,end in reversed(entries):
            if k in winners:
                need(k not in removed and winners[k]==kind, 'Event receiver mismatch: '+k)
                removed.add(k)
                text = text[:start]+'\n'*text[start:end].count('\n')+text[end:]
        need([(k,t) for k,t,_,_ in event_spans(text)]==keep, 'Event loss: '+path)
        out[path]=text


def deposits(roots,out):
    for root in roots:
        for f in (root/'common/strategic_resources').glob('*.txt'):
            need(not re.search(r'(?m)^\s*waste\s*=\s*\{',masked(read(root,f.relative_to(root)))),
                 'Review Ecology resource provider')
    for name,size,value in [('diplo_deposits',4043,'-200'),('zz_diplo_vanilla_deposits',806,'200')]:
        path = 'common/deposits/'+name+'.txt'
        text = read(roots[3],path,size)
        field = r'produces\s*=\s*\{\s*trigger\s*=\s*\{\s*has_global_flag\s*=\s*EcologyMod_active\s*\}\s*waste\s*=\s*'+value+r'\s*\}'
        if value=='200':
            field = r'resources\s*=\s*\{\s*category\s*=\s*planet_deposits\s*'+field+r'\s*\}'
        out[path] = replace(text,field,'',1)


def optional_events(roots, outputs):
    game,base,_,eed=roots[:4]
    for root in roots:
        for f in (root/'events').glob('*.txt'):
            need(not re.search(r'(?m)^\s*id\s*=\s*(?:countryexpanded\.42|popspyexpanded\.[123])\b',
                               masked(read(root,f.relative_to(root)))), 'Optional event pack detected')

    # Do not offer the patrol choice when none of its three outcomes exist.
    path='events/diplo_operations_events.txt'
    s=read(eed,path)
    m=re.search(r'(?ms)^[ \t]*option\s*=\s*\{\s*name\s*=\s*operation\.5020\.patrol\b.*?^\s*}\s*}\s*}\s*(?=^\})', s)
    need(m and m[0].count('popspyexpanded.')==3 and m[0].count('option =')==1
         and m[0].count('{')==m[0].count('}'),'Review patrol outcome')
    outputs[path]=s[:m.start()]+s[m.end():]

    path='events/!_000_on_action_events_undercoat.txt'
    s=read(base,path)
    anchor=s.index('id = countryexpanded.42')
    start=s.rindex('\n\t\t\t\tif = {',0,anchor)
    end=s.index('\n\t\t\t\tif = {',anchor)
    branch=masked(s[start:end])
    need('has_global_flag = expanded_events_active' in branch and branch.count('{')==branch.count('}'),
         'Review optional contact event')
    outputs[path]=s[:start]+s[end:]

    # One pass per eligible group. A failed relocation cannot cause an
    # unbounded repeat on the same group or repeat its influence grant.
    path='events/on_action_diplo.txt'
    s=read(eed,path)
    (start,end),=[(i,j) for k,_,i,j in event_spans(s) if k=='onactiondiplo.10']
    event=s[start:end]
    a=event.index('while = {')
    b=event.index('random_list = {',a)
    need(event[a:b].count('is_valid_refugee_pop = yes')==2 and
         event[a:b].count('influence = 1')==1 and event.count('random_list = {')==1,
         'Review refugee selection')
    first=event[:a]+"""every_owned_pop_group = {
                limit = { is_being_purged = yes is_valid_refugee_pop = yes }
                ROOT = { add_resource = { influence = 1 } }
                save_event_target_as = refugee_pop
                """
    choices=event[b:event.rindex('\n\t\t\t}')]
    stock=read(game,'common/scripted_effects/refugee_effects.txt')
    need('POP_GROUP = event_target:refugee_pop' in stock and 'PERCENTAGE = 1' in stock
         and 'event_target:resettled_pop_group' in stock, 'Review relocation API')
    choices=replace(choices,r'resettle_pop\s*=\s*\{\s*pop\s*=\s*prevprev\s*planet\s*=\s*this\s*\}',
                    'resettle_pop_group = { POP_GROUP = event_target:refugee_pop PLANET = this PERCENTAGE = 1 }\n\t\t\t\t\t\t\t\t\tif = { limit = { exists = event_target:resettled_pop_group event_target:resettled_pop_group = { planet = { is_same_value = prevprev } } } event_target:resettled_pop_group = { add_modifier = { modifier = recent_refugee days = 3600 } } }',1)
    choices=replace(choices,r'^[ \t]*add_modifier = \{ modifier = recent_refugee days = 3600 \}[ \t]*$', '',1)
    updated=first+choices+'\n\t\t}\n\t}\n}'
    need(masked(updated).count('{')==masked(updated).count('}'),'Unbalanced refugee effect')
    outputs[path]=s[:start]+updated+s[end:]


def prepare(game, ws):
    roots = [game]+[ws/i for i in ('2994821528','3610149307','2574175110','3496262792','3571310683')]
    eed = roots[3]
    outputs = {}
    path = 'events/diplo_primitive_events.txt'
    s = read(eed, path, 285621)
    s = replace(s, r'^(\s*)xenophobe = yes$', r'\1is_xenophobe = yes', 18)
    s = replace(s, r'Nis_materialist = yes', 'is_spiritualist = yes', 1)
    s = replace(s, r'Nis_xenophile = yes', 'is_xenophile = no is_xenophobe = no', 1)
    stock = read(game, 'events/first_contact_dlc_events.txt')
    for i in ('1','2'):
        tag = 'laser_ship.patrol.'+i
        need('id = '+tag in stock and s.count(tag) == 1, 'Check patrol ID')
        s = s.replace(tag, 'sihai80.patrol.'+i)
    outputs[path] = s

    path = 'common/decisions/diplo_decisions.txt'
    s = read(eed, path, 14991)
    outputs[path] = replace(s, r'type = unity\b', 'type = balance', 6)
    path = 'common/scripted_effects/operation_scripted_effects.txt'
    s = read(eed, path, 53648)
    s = replace(s, r'remove_starbase_module = \{ building = astromining_bay \}',
                'remove_starbase_module = { module = astromining_bay }', 1)
    outputs[path] = starbase(s, roots)

    # Compiled orders require a unique trigger/effect ID per expansion site.
    need('create_privateer_fleet = {' in read(game,'common/scripted_effects/pirate_fleet_effects.txt'),
         'Missing original privateer handler')
    path = 'common/scripted_effects/zz_diplo_vanilla_scripted_effects.txt'
    s = read(eed, path, 119800)
    s = replace(s, '^create_privateer_fleet =', 'sh80_privateer =', 1)
    for i, key in enumerate(('privateer.x1.trigger.1','privateer.x1.trigger.2',
                             'privateer.x1.trigger.3','create_pirate_fleet_npc.1')):
        s = replace(s, 'id = '+re.escape(key)+r'\b', f'id = sh80.privateer.$SITE$.{i}', 1)
    outputs[path] = s
    path = 'events/!nemesis_operations_diplo_events.txt'
    s = read(eed, path, 86803)
    sites = iter(range(1, 14))
    outputs[path] = replace(s, r'\bcreate_privateer_fleet = yes\b',
                            lambda _: 'sh80_privateer = { SITE = %s }' % next(sites), 12)
    deposits(roots,outputs)
    optional_events(roots,outputs)
    event_overrides(roots,outputs)
    return outputs
