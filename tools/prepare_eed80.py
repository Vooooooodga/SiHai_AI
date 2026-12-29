"""Local EED fixes for the reviewed five-mod stack. No third-party output in Git."""
import re
from textwrap import indent

from prepare_dpe46 import block, compact, read, need, masked


# EED creates these ships from existing designs. Only repair the ordinary
# ship set on a new AI empire, never infer a missing design from a warning.
FTL_HULLS = (('science', 'tech_space_exploration'),
             ('constructor', 'tech_space_construction'),
             ('corvette', 'tech_corvettes'))


def pre_ftl_designs(text):
    transition = block(text, 'achieve_ftl_effect')
    handoff = ('\tset_country_type = default\n\tchange_country_flag = random\n'
               '\tset_species_graphical_culture = yes\n')
    anchor = '\t# Governments Done\n'
    need(transition.count(handoff) == transition.count(anchor) == 1 and
         transition.count('set_species_graphical_culture') == transition.count('set_country_type') == 1 and
         'refresh_auto_generated_ship_designs' not in transition and
         transition.index(handoff) < transition.index('change_government = {') < transition.index(anchor) and
         all(transition.find('random_existing_design = '+hull) > transition.index(anchor)
             for hull, _ in FTL_HULLS), 'Review EED pre-FTL government and ship designs')
    # Keep the stock type -> graphics order. Like cyber.7040, refresh once
    # after government formation, before even the purifier's first fleet.
    missing = '\n'.join(
        '\t\t\t\tAND = { has_technology = '+tech+
        ' NOT = { any_owned_design = { is_ship_size = '+hull+' } } }'
        for hull, tech in FTL_HULLS)
    repair = '''\tif = {
\t\tlimit = {
\t\t\tis_country_type = default
\t\t\tis_ai = yes
\t\t\thas_country_flag = primitives_can_into_space
\t\t\tuses_standard_ship_sizes = yes
\t\t\thas_technology = tech_fission_power
\t\t\thas_technology = tech_thrusters_1
\t\t\tOR = {
''' + missing + '''
\t\t\t}
\t\t}
\t\trefresh_auto_generated_ship_designs = yes
\t}
'''
    return text.replace(transition, transition.replace(anchor, anchor+repair, 1), 1)


def replace(source, pattern, value, expected):
    result, count = re.subn(pattern, value, source, flags=re.M)
    need(count == expected, f'Unexpected EED sites for {pattern}: {count}')
    return result


def starbase(source, roots, outputs):
    # Keep an operation's availability test and its matching weighted outcome
    # together. Never turn a non-applicable removal into a removal of all slots.
    path='common/scripted_triggers/operation_scripted_triggers.txt'
    triggers=read(roots[3],path,14370)
    for key in ('module', 'building'):
        available = set()
        for root in roots:
            for file in (root/'common'/('starbase_'+key+'s')).glob('*.txt'):
                s = masked(read(root, file.relative_to(root)))
                available.update(re.findall(r'(?m)^([A-Za-z0-9_]+)\s*=\s*\{', s))
        targets = set(re.findall(r'has_starbase_'+key+r'\s*=\s*(\w+)', masked(source)))
        missing = targets - available
        need(len(available) > 5 and len(missing) < len(targets), 'Invalid starbase catalog')
        predicates=set(re.findall(r'has_starbase_'+key+r'\s*=\s*(\w+)',masked(triggers)))
        need(predicates-available==missing and len(missing)=={'module':23,'building':16}[key],
             'Review starbase eligibility and outcome pairs: '+key)
        print('Unavailable EED', key, 'choices omitted:', len(missing))
        for target in sorted(missing):
            check = 'has_starbase_'+key+' = '+target
            triggers=replace(triggers,r'^[ \t]*'+re.escape(check)+r'[ \t]*$', '',1)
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
    need(not re.search(r'\bOR\s*=\s*\{\s*\}', masked(triggers)), 'Empty infrastructure class')
    outputs[path]=triggers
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
        if stem == 'first_contact_dlc_events':
            # In 4.6.2 bombardment supplies a planet, ground combat a colony.
            # 5034 already dispatches 5035 as a carrier. Preserve FROM, the
            # delay, the original trigger, and all outcomes. Check both calls.
            need(text.count('fircon.5035') == 3 and
                 text.count('carrier_event = { id = fircon.5035 scopes = { from = from } days = 1 }') == 1,
                 'Review Solarpunk event callers')
            text = replace(text, r'^colony_event(?= = \{\s+id = fircon\.5035\b)', 'carrier_event', 1)
            text = replace(text, r'colony_event(?= = \{ id = fircon\.5035 \})', 'carrier_event', 1)
            # RC28 saw a valid personality right after the type change,
            # then one empty-ethics warning in the same second. Keep the
            # shared ethic on the exact stock transition only. Do not
            # assign a personality or affect a different starting ethos.
            solar = [(i,j) for k,t,i,j in event_spans(text)
                     if (k,t)==('fircon.5045','country_event')]
            need(len(solar)==1, 'Review Solarpunk conversion')
            i,j=solar[0]
            body=text[i:j]
            reset='\t\tclear_ethos = yes\n\t\tcountry_add_ethic = ethic_fanatic_egalitarian\n'
            need(body.count(reset + '\t\tcountry_add_ethic = ethic_militarist\n\t\tchange_government = {')==1,
                 'Review Solarpunk ethics and government order')
            preserve=('\t\tif = {\n'
                      '\t\t\tlimit = { num_ethics = 2 has_ethic = ethic_fanatic_egalitarian has_ethic = ethic_pacifist }\n'
                      '\t\t\tcountry_remove_ethic = ethic_pacifist\n'
                      '\t\t}\n'
                      '\t\telse = {\n'+reset.replace('\t\t','\t\t\t')+'\t\t}\n')
            text=text[:i]+body.replace(reset,preserve,1)+text[j:]
            need([(k,t) for k,t,_,_ in event_spans(text)] ==
                 [(k,'carrier_event' if k == 'fircon.5035' else t) for k,t in keep],
                 'Unexpected Solarpunk event type change')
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


def event_repairs(roots, outputs):
    # Optional policy choices: only remove isolated cooldown blocks or
    # options which require their own expansion flag. Do not remove a veto
    # while keeping the downstream policy effect.
    eed=roots[3]
    path='events/!federations_diplo_events.txt'
    text=read(eed,path,37603)
    for key,indent in [('option',1),('else_if',2)]:
        pattern=r'^\t{%d}%s = \{.*?^\t{%d}\}' % (indent,key,indent)
        drops=[m[0] for m in re.finditer(pattern,text,re.M|re.S)
               if 'policy = leader_enhancement_machine' in m[0] and
               (key=='else_if' or '\n\t\tset_policy = {' in m[0])]
        need(len(drops)==2 and all('has_global_flag = expanded_megastructures_installed' in b
             and b.count('{')==b.count('}') for b in drops),'Review EED machine policy')
        for drop in drops:
            text=text.replace(drop,'',1)
    need('leader_enhancement_machine' not in masked(text),'Unmatched machine policy')
    outputs[path]=text

    path='events/diplo_events.txt'
    text=read(eed,path,144284)
    drops=[m[0] for m in re.finditer(r'^\t\tif = \{.*?^\t\t\}',text,re.M|re.S)
           if re.search(r'set_policy_cooldown = (eco_environmental_policy|union_rights|media_rights)\b',m[0])]
    need(len(drops)==12 and all(re.search(r'has_global_flag = (ecology_pops_patch_flag|expanded_pops_active)',b)
         and b.count('{')==b.count('}') and b.count('set_policy_cooldown')==1
         and 'add_resource' not in b for b in drops),'Review optional EED cooldowns')
    for drop in drops:
        text=text.replace(drop,'',1)
    # Missing country modifiers have no stat effect. Preserve the paired
    # pacification checks in the EED council overlay using country flags.
    for target in ('clouds','drones'):
        key='pacified_'+target
        text=replace(text,r'add_modifier = \{\s*modifier = '+key+r'[ \t]*# friendly amoebas\s*days = -1\s*\}',
                     'set_country_flag = sh80_'+key,1)
        text=replace(text,r'remove_modifier = '+key,r'remove_country_flag = sh80_'+key,1)
    outputs[path]=text

    # Tiered predicates expand suffixes even when a class now has only
    # one rank. Resolve only the families implicated by the joint log.
    available=set()
    for root in roots:
        for f in (root/'common/traits').glob('*.txt'):
            available.update(re.findall(r'(?m)^\s*(\w+)\s*=\s*\{',masked(read(root,f.relative_to(root)))))
    singles='adaptable resilient restrained aggressive butcher army_veteran enlister'.split()
    for key in singles:
        need('leader_trait_'+key in available and 'leader_trait_'+key+'_2' not in available,
             'Review single-tier trait '+key)
    need({'trait_ruler_military_pioneer','trait_ruler_military_pioneer_2'}<=available
         and 'trait_ruler_military_pioneer_3' not in available,'Review military pioneer')
    absent=['leader_trait_'+k for k in ('academic','academic_2','academic_3','army_logistician',
            'army_logistician_2','army_veteran_2','bureaucrat_2','glory_seeker','glory_seeker_2',
            'inspiring','inspiring_2','retired_fleet_officer_2','trickster_2')]+['subclass_governor_economist']
    need(not set(absent)&available,'Review optional leaders')
    election='events/!fed_election_diplo_events.txt'
    outputs[election]=read(eed,election,49192)
    for filename,tiers,direct in [(path,6,3),(election,8,13)]:
        text=replace(outputs[filename],r'has_trait_tier1or2\s*=\s*\{\s*TRAIT = (leader_trait_(?:'
                     +'|'.join(singles)+r'))\s*\}',r'has_trait = \1',tiers)
        text=replace(text,r'has_trait\s*=\s*(?:'+'|'.join(absent)+r')\b','always = no',direct)
        if filename==path:
            text=replace(text,r'has_trait_tier1or2or3\s*=\s*\{\s*TRAIT = trait_ruler_military_pioneer\s*\}',
                         'has_trait_tier1or2 = { TRAIT = trait_ruler_military_pioneer }',2)
        outputs[filename]=text
    path='events/diplo_operations_events.txt'
    text=replace(outputs[path],r'has_designation = col_(?:habitat_)?refinery\b','always = no',2)
    outputs[path]=replace(text,r'num_districts = \{ type = district_(?:hab_)?industrial value >= 3 \}',
                          'always = no',2)


def optional_mem(roots,outputs):
    # No MEM content in the tested profile. primitivesexpanded.700 destroys
    # an observation post; it is not the missing mem_primitives.700 (Y2K).
    # Preserve the nominal pool weight with stock's no-event entry.
    game,_,_,eed=roots[:4]
    for area,pattern in [
            ('special_projects',r'\bMEM_STARFIGHTER_PROJECT\b'),
            ('traits',r'\bleader_trait_mem_starfighter_admiral\b'),
            ('static_modifiers',r'\bmem_starfighter_(admiral|general)_modifier\b'),
            ('deposits',r'\bd_lost_colony\b')]:
        for root in roots:
            for file in (root/'common'/area).glob('*.txt'):
                need(not re.search(pattern,read(root,file.relative_to(root))),
                     'Review optional provider: '+file.name)
    stock=masked(read(game,'common/on_actions/00_on_actions.txt'))
    need(re.search(r'random_events\s*=\s*\{\s*\d+\s*=\s*0\s',stock),'Check no-event weight syntax')
    path='common/on_actions/on_action_diplo.txt'
    text=read(eed,path,16905)
    pattern=r'(?m)^\t\t3 = mem_primitives\.406[^\n]*\n\t\t5 = mem_primitives\.600[^\n]*\n\t\t3 = mem_primitives\.602[^\n]*\n\t\t5 = mem_primitives\.700[^\n]*\n\t\t1 = mem_starfighter\.1[^\n]*$'
    need('on_monthly_pulse_pre_ftl_cold_war = {' in text,'Cold war callback changed')
    edited=replace(text,pattern,'\t\t17 = 0 # Missing optional MEM draws',1)
    need(not re.search(r'\b(?:mem_primitives|mem_starfighter)\.',masked(edited)),
         'Unreviewed optional pulse entry')
    outputs[path]=edited
    path='events/!mem_starfighter.txt'
    original=read(eed,path,8153)
    need([k for k,_,_,_ in event_spans(original)]==['mem_starfighter.'+str(i) for i in range(1,6)]
         and 'has_global_flag = mem_more_events_mod' in masked(original)
         and 'MEM_STARFIGHTER_PROJECT' in original,'Unexpected optional MEM event changes')
    outputs[path]='# MEM-only chain omitted with its pulse entry. No MEM project or traits in this profile.\n'
    path='common/solar_system_initializers/diplo_initializers.txt'
    outputs[path]=replace(read(eed,path,13323),r'^[ \t]*add_deposit = d_lost_colony[ \t]*$', '',1)


def optional_contact(text):
    """Drop only the absent Expanded Events branch of Base's first contact."""
    plain = masked(text)
    calls = list(re.finditer(r'\bcountryexpanded\.(\d+)\b', plain))
    need(len(calls) == 1 and calls[0][1] in ('42', '90'),
         'Review Expanded Mods Base contact event ID')
    call = calls[0]
    events = [(i, j) for key, kind, i, j in event_spans(text)
              if key == 'action.1' and kind == 'country_event']
    marker = '\n\t\t\t\tif = {'
    start = plain.rfind(marker, 0, call.start())
    end = plain.find(marker, call.end())
    need(len(events) == 1 and events[0][0] < start < call.start() < end < events[0][1],
         'Review first-contact event boundaries')
    branch = text[start:end]
    # The entire slice must be a single guarded if, with no other effects
    # at its level. The following native contact reward must stay in place.
    body = compact(branch)
    depth = 0
    for i, char in enumerate(body):
        depth += (char == '{') - (char == '}')
        if char == '}' and depth == 0:
            need(i == len(body)-1, 'Extra effect after optional contact branch')
    need(body.startswith('if={limit={has_global_flag=expanded_events_active')
         and depth == 0
         and body.count('country_event=') == 1
         and 'country_event={id='+call[0] in body,
         'Review optional contact event')
    if call[1] == '90':
        need(len(text) == 105762 and len(branch) == 861
             and 'event_target:contact_empire={has_origin=origin_lost_colony' in body
             and 'has_country_flag=human_1}set_country_flag=found_com' in body
             and 'country_event={id=countryexpanded.90days=5}' in body
             and body.endswith('set_country_flag=une_alien_president}}')
             and 'set_country_flag=contact_with_earth' in compact(text[end:events[0][1]]),
             'Review updated Base lost-colony contact branch')
    return text[:start]+text[end:]


def counter_spy_alert(text, effects):
    # High Alert is a country event dispatched by the operation to its
    # owner. The delayed reply must retain that operation, not its parent
    # country. Stages 101 and 103 already send the operation directly.
    callers = block(effects, 'operation_random_events_counter_espionage')
    events = {key: (kind, text[i:j]) for key, kind, i, j in event_spans(text)
              if key in ('diplospy.2', 'diplospy.101', 'diplospy.102', 'diplospy.103')}
    direct = 'owner={country_event={id=diplospy.102}}'
    need('owner={country_event={id=diplospy.2}}' in compact(callers) and
         len(events) == 4 and
         all(events[key][0] == 'country_event' for key in ('diplospy.2', 'diplospy.102')) and
         all(events[key][0] == 'espionage_operation_event' and
             compact(events[key][1]).count(direct) == 1 for key in ('diplospy.101', 'diplospy.103')) and
         compact(text).count('country_event={id=diplospy.102') == 4,  # handler and three callers
         'Review EED counter-espionage senders')
    alert, result = events['diplospy.2'][1], events['diplospy.102'][1]
    delay = r'(\bid = diplospy\.102\s+days = 15\s+random = 90\s+scopes = \{ from = )fromfrom(?= \})'
    text = text.replace(alert, replace(alert, delay, r'\g<1>from', 1), 1)
    gate, after = block(result, 'trigger'), block(result, 'after')
    need(compact(gate) == 'trigger={exists=from}' and
         compact(after) == 'after={destroy_espionage_operation=from}' and
         result.count('recent_counter_spy@from.target') == result.count('from.spynetwork = {') == 1,
         'Review EED counter-espionage cooldown and dismissal')
    # A delayed operation can end before the event fires, or while the
    # human player is reading the notice. Never look up a replacement.
    live = '''exists = from
from = { is_scope_type = espionage_operation }
from = { has_espionage_type = operation_counter_spy }
exists = from.owner
from.owner = { is_same_value = root }'''
    fixed = result.replace(gate, '''    trigger = {
'''+indent(live, '        ')+'''
        exists = from.target
        exists = from.spynetwork
    }''', 1)
    fixed = fixed.replace(after, '''    after = {
        if = {
            limit = {
'''+indent(live, '                ')+'''
            }
            destroy_espionage_operation = from
        }
    }''', 1)
    return text.replace(result, fixed, 1)


def optional_events(roots, outputs):
    game,base,_,eed=roots[:4]
    for root in roots:
        for f in (root/'events').glob('*.txt'):
            if root==eed and f.name=='!mem_starfighter.txt':
                continue
            need(not re.search(r'(?m)^\s*id\s*=\s*(?:mem_starfighter\.\d+|mem_primitives\.(?:406|600|602|700)|countryexpanded\.(?:42|90)|popspyexpanded\.[123])\b',
                               masked(read(root,f.relative_to(root)))), 'Optional event pack detected')

    # Do not offer the patrol choice when none of its three outcomes exist.
    path='events/diplo_operations_events.txt'
    s=counter_spy_alert(read(eed,path,244543),
                        outputs['common/scripted_effects/operation_scripted_effects.txt'])
    # The sabotage operation targets a starbase. Only the network target
    # is the country whose encryption and reverse network matter here.
    hits = [(i,j) for name,kind,i,j in event_spans(s)
            if name == 'diplospy.4' and kind == 'country_event']
    need(len(hits) == 1, 'Review sabotage inspection event')
    i,j = hits[0]
    inspection = s[i:j]
    gate = block(inspection.partition('is_triggered_only = yes')[2].partition('immediate =')[0], 'trigger')
    need(inspection.count('from.target = {') == 4 and
         inspection.count('relative_encryption_decryption =') == 3 and
         inspection.count('any_spynetwork = {') == 1 and
         inspection.count('owner = { is_same_value = prev }') == 1 and
         compact(gate) == 'trigger={exists=from}' and inspection.count(gate) == 1,
         'Review target country and reverse network in diplospy.4')
    # Only the event trigger tests "exists = from". The operation is not
    # locked until immediate. Never lock a project without a target.
    revised = inspection.replace(gate,gate.replace('exists = from',
        'exists = from\n        exists = from.spynetwork.target'),1)
    revised = revised.replace('from.target = {','from.spynetwork.target = {')
    revised = revised.replace('owner = { is_same_value = prev }',
                              'owner = { is_same_value = prevprev }')
    s = s[:i]+revised+s[j:]
    m=re.search(r'(?ms)^[ \t]*option\s*=\s*\{\s*name\s*=\s*operation\.5020\.patrol\b.*?^\s*}\s*}\s*}\s*(?=^\})', s)
    need(m and m[0].count('popspyexpanded.')==3 and m[0].count('option =')==1
         and m[0].count('{')==m[0].count('}'),'Review patrol outcome')
    outputs[path]=s[:m.start()]+s[m.end():]

    path='events/!_000_on_action_events_undercoat.txt'
    outputs[path]=optional_contact(read(base,path))

    # One pass per eligible group. A failed relocation cannot cause an
    # unbounded repeat on the same group or repeat its influence grant.
    path='events/on_action_diplo.txt'
    s=read(eed,path,46259)
    s=replace(s,r'has_modifier = underground_railroad\b','always = no',1)
    # on_system_lost: ROOT previous owner, FROM system, FROMFROM new owner.
    # Only the original owner's country predicate is misplaced in this release.
    loss=[(i,j) for k,kind,i,j in event_spans(s) if k=='onactiondiplo.1' and kind=='country_event']
    need(len(loss)==1, 'Review system loss handler')
    i,j=loss[0]
    event=s[i:j]
    need('original_owner_is@root' in event and event.count('is_nomadic = no')==2
         and 'fromfrom = {\n\t\t\tis_nomadic = no' in event, 'Review owner guards')
    old='\t\texists = fromfrom\n\t\tfrom = {\n\t\t\tis_nomadic = no\n'
    need(event.count(old)==1 and old+'\t\t\tNOT = { has_star_flag = has_original_owner }' in event,
         'Review original owner check')
    event=event.replace(old,'\t\texists = fromfrom\n\t\tis_nomadic = no\n\t\tfrom = {\n')
    s=s[:i]+event+s[j:]
    # A migration treaty does not guarantee an eligible source pop. Guard
    # both habitability reads, not just the subsequent resettlement.
    migrant='greater_than_ourselves_target_pop'
    (i,j),=[(i,j) for k,kind,i,j in event_spans(s) if k=='onactiondiplo.6' and kind=='country_event']
    event=s[i:j]
    relation=block(event,'random_relation')
    need(event.count('random_relation = {')==1 and event.count('save_event_target_as = '+migrant)==1
         and relation.count('habitability = { who = event_target:'+migrant+' value >= 0.5 }')==2
         and event.index('save_event_target_as = '+migrant)<event.index(relation)
         <event.index('exists = event_target:'+migrant)<event.index('resettle_pop_group = {'),
         'Review EED treaty migration scopes')
    wrapper=('if = {\n\t\t\t\t\tlimit = { exists = event_target:'+migrant+' }\n'
             '\t\t\t\t'+indent(relation,'\t')+'\n\t\t\t\t}')
    guarded=event.replace(relation,wrapper)
    need(guarded.replace(wrapper,relation)==event and guarded!=event,'Missing migration guard')
    s=s[:i]+guarded+s[j:]
    # on_war_ended can also have no surviving winner. Do not
    # substitute the loser, an ally or a different recent opponent.
    (i,j),=[(i,j) for k,kind,i,j in event_spans(s) if k=='onactiondiplo.100' and kind=='country_event']
    event=s[i:j]
    old='is_honorbound_warriors = yes\n\t\tFROM = {'
    need(event.count(old)==1 and 'who = FROM modifier = opinion_worthy_opponent' in event,
         'Review post-war EED opinion recipient')
    fixed=event.replace(old,'is_honorbound_warriors = yes\n\t\texists = from\n\t\tFROM = {\n\t\t\tis_scope_type = country')
    s=s[:i]+fixed+s[j:]
    (start,end),=[(i,j) for k,_,i,j in event_spans(s) if k=='onactiondiplo.10']
    event=s[start:end]
    a=event.index('while = {')
    b=event.index('random_list = {',a)
    need(event[a:b].count('is_valid_refugee_pop = yes')==2 and
         event[a:b].count('influence = 1')==1 and event.count('random_list = {')==1,
         'Review refugee selection')
    first=event[:a]+"""every_owned_pop_group = {
                limit = { is_being_purged = yes is_valid_refugee_pop = yes }
                save_event_target_as = refugee_pop
                save_event_target_as = resettled_pop_group
                """
    choices=event[b:event.rindex('\n\t\t\t\t}')]
    stock=read(game,'common/scripted_effects/refugee_effects.txt')
    need('POP_GROUP = event_target:refugee_pop' in stock and 'PERCENTAGE = 1' in stock
         and 'event_target:resettled_pop_group' in stock, 'Review relocation API')
    # Seed the result with this iteration's source so failed attempts
    # cannot reuse a previous group's result. The stock effect replaces it.
    choices=replace(choices,r'resettle_pop\s*=\s*\{\s*pop\s*=\s*prevprev\s*planet\s*=\s*this\s*\}',
                    """resettle_pop_group = { POP_GROUP = event_target:refugee_pop PLANET = this PERCENTAGE = 1 }
                                    if = {
                                        limit = {
                                            exists = event_target:resettled_pop_group
                                            event_target:resettled_pop_group = {
                                                pop_group_size > 0
                                                colony = { is_same_value = prevprev }
                                            }
                                        }
                                        event_target:resettled_pop_group = {
                                            remove_modifier = pop_recently_conquered
                                            remove_culture_shock = yes
                                            add_modifier = { modifier = recent_refugee days = 3600 }
                                        }
                                    }""",1)
    choices=replace(choices,r'^[ \t]*remove_modifier = "pop_recently_conquered"\s+remove_culture_shock = yes[ \t]*$','',1)
    choices=replace(choices,r'^\t+add_modifier = \{ modifier = recent_refugee days = 3600 \}[ \t]*$', '',1)
    updated=first+choices+"""
                if = {
                    limit = {
                        exists = event_target:resettled_pop_group
                        event_target:resettled_pop_group = {
                            pop_group_size > 0
                            exists = colony
                            colony = { NOT = { is_same_value = fromfrom } }
                        }
                    }
                    root = { add_resource = { influence = 1 } }
                }
            }
        }
    }
}"""
    need(masked(updated).count('{')==masked(updated).count('}'),'Unbalanced refugee effect')
    outputs[path]=s[:start]+updated+s[end:]


def primitive_asylum(text):
    # FROM in .711 is the situation. Its owner was saved by .710 before
    # the offer was sent to the observer, who owns the destination colony.
    chain = [(key, kind, start, end) for key, kind, start, end in event_spans(text)
             if key in ('primitivesexpanded.710', 'primitivesexpanded.711')]
    need([(key, kind) for key, kind, _, _ in chain] == [
        ('primitivesexpanded.710', 'situation_event'), ('primitivesexpanded.711', 'country_event')
    ], 'Review primitive asylum event chain')
    (_, _, a, b), (_, _, start, end) = chain
    sender = compact(block(text[a:b], 'immediate'))
    save = compact('owner = { save_event_target_as = pre_ftl_country set_country_flag = primitives_asylum }')
    send = compact('owner.capital_scope.observation_outpost_owner = { country_event = { id = primitivesexpanded.711 } }')
    need(sender.count('save_event_target_as=pre_ftl_country') == 1 and
         sender.count(send) == 1 and 0 <= sender.find(save) < sender.find(send),
         'Review primitive asylum sender')
    event = text[start:end]
    options = re.findall(r'(?ms)^\toption = \{.*?^\t\}$', event)
    need(len(options) == 2 and 'name=primitivesexpanded.711.a' in compact(options[0])
         and 'name=primitivesexpanded.711.b' in compact(options[1]), 'Review primitive asylum options')
    accept = options[0]
    selection = block(accept, 'hidden_effect')
    colony = block(accept, 'random_owned_colony')
    old = selection + '\n' + colony
    need(accept.count(old) == 1 and
         compact(selection) == 'hidden_effect={FROM={random_owned_pop_group={save_event_target_as=asylum_pop}}}' and
         compact('habitability = { who = from.owner_species value > 0.2 }') in compact(colony) and
         compact('resettle_pop_group = { POP_GROUP = event_target:asylum_pop PLANET = this AMOUNT = 100 }') in compact(colony),
         'Review primitive asylum relocation')
    colony = replace(colony, r'\bfrom\.owner_species\b', 'event_target:pre_ftl_country.owner_species', 1)
    guarded = """        if = {
            limit = {
                exists = event_target:pre_ftl_country
                event_target:pre_ftl_country = {
                    is_primitive = yes
                    exists = owner_species
                    any_owned_pop_group = { pop_group_size >= 100 }
                }
            }
            hidden_effect = {
                event_target:pre_ftl_country = {
                    random_owned_pop_group = {
                        limit = { pop_group_size >= 100 }
                        save_event_target_as = asylum_pop
                    }
                }
            }
            if = {
                limit = { exists = event_target:asylum_pop }
""".replace('    ', '\t') + indent(colony, '\t\t') + '\n\t\t\t}\n\t\t}'
    return text[:start] + event.replace(accept, accept.replace(old, guarded), 1) + text[end:]


def primitive_survivors(roots, outputs):
    """Keep the EED survivor outcome distinct from its depopulation branch."""
    game, _, _, eed = roots[:4]
    rel = 'common/scripted_effects/primitive_scripted_effects.txt'
    need(rel not in outputs and all(not (r/rel).exists() for r in roots if r != eed),
         'Review other primitive effect providers')
    text = read(eed, rel, 2937)
    stock = read(game, 'common/scripted_effects/00_scripted_effects.txt')
    need(compact(block(stock,'kill_single_pop')) ==
         'kill_single_pop={kill_pop_group={pop_group=thisamount=100}}'
         and 'pop_amount>200' in compact(block(stock,'nuke_pre_ftls_stone_age_effect')),
         'Review population units and survivor cutoff')
    effect = block(text, 'nuke_pre_ftls_survivors_effect')
    need(effect.count('kill_single_pop = yes') == 2 and effect.count('owner = {') == 3,
         'Review owner and population transitions in EED')
    # Check the total at each robotic group as well as each random loss.
    # The opening owner check also covers stale targets of delayed events.
    protected = replace(effect, r'^(\t\t)kill_single_pop = yes$',
        r'\1if = { limit = { prev = { pop_amount > 200 } } kill_single_pop = yes }', 1)
    protected = replace(protected, r'pop_amount > 10\b',
        'pop_amount > 200\n\t\t\tany_owned_pop_group = { pop_group_size > 0 }', 1)
    protected = replace(protected, r'^(\t\t)random_owned_pop_group = \{$',
        r'\1random_owned_pop_group = {\n\1\tlimit = { pop_group_size > 0 }', 1)
    # Don't use a missing species target if none of the original species survived.
    protected = replace(protected, r'^(\t\t\t)change_dominant_species = \{ species = event_target:new_main_species \}$',
        r'\1if = { limit = { exists = event_target:new_main_species } change_dominant_species = { species = event_target:new_main_species } }', 1)
    # Preserve hostile consequences and all age/ethic weights. Recheck after reroll.
    protected = replace(protected, r'^(\t\t)owner = \{\n\t\t\tadd_pre_ftl_buildings = yes\n\t\t\}',
        r'\1if = { limit = { exists = owner } owner = { add_pre_ftl_buildings = yes } }', 1)
    # In this carrier event FROM.target is a colony, not the target country
    # of an espionage operation. The surviving country is already THIS.
    direct = compact(block(text, 'shift_pre_ftl_pop_ethic_event'))
    need('from.target' not in direct and 'capital_scope={' in direct
         and 'value:pre_ftl_pops_shifting_ethic|BONUS|$BONUS$|' in direct
         and 'ETHOS=ethic_$ETHIC$' in direct, 'Review direct EED ethics helper')
    country = protected[protected.index('\n\towner = {'):].split('\n\t}', 1)[0]+'\n\t}'
    for ethic in ('pacifist', 'spiritualist'):
        call = 'shift_pre_ftl_pop_ethic = { ETHIC = '+ethic+' BONUS = -1 }'
        need(protected.count(call) == 1 and call in block(country, 'owner'),
             'Review country scope of survivor ethics '+ethic)
        protected = protected.replace(call, 'if = { limit = { exists = capital_scope } '
                                      +call.replace('ethic =', 'ethic_event =')+' }')
    start = protected.index('\n')
    post = protected.index('\n\towner = {')
    body = protected[start+1:post]
    tail = protected[post+1:protected.rindex('\n}')]
    gate = 'if = {\n\t\tlimit = { exists = owner owner = { is_primitive = yes } }\n'
    fixed = (protected[:start]+'\n\t'+gate+indent(body,'\t')+'\n\t}\n\t'
             +gate+indent(tail,'\t')+'\n\t}\n}')
    outputs[rel] = text.replace(effect, fixed, 1)
    path = 'events/diplo_primitive_events.txt'
    src = outputs[path]
    [(i,j)] = [(i,j) for name,kind,i,j in event_spans(src)
               if name=='primitivesexpanded.3' and kind=='carrier_event']
    event = src[i:j]
    after = block(event,'owner')
    need('set_awareness = 0' in after and 'nuke_pre_ftls_survivors_effect = yes' in event,
         'Review EED regression receiver')
    guarded = ('\t\t\tif = {\n\t\t\t\tlimit = { exists = owner owner = { is_primitive = yes } }\n'
               +indent(after,'\t')+'\n\t\t\t}')
    outputs[path] = src[:i]+event.replace(after,guarded,1)+src[j:]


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
    outputs[path] = primitive_asylum(s)

    path = 'common/decisions/diplo_decisions.txt'
    s = read(eed, path, 14991)
    outputs[path] = replace(s, r'type = unity\b', 'type = balance', 6)
    path = 'common/scripted_effects/operation_scripted_effects.txt'
    s = read(eed, path, 53648)
    s = replace(s, r'remove_starbase_module = \{ building = astromining_bay \}',
                'remove_starbase_module = { module = astromining_bay }', 1)
    outputs[path] = starbase(s, roots, outputs)

    # Compiled orders require a unique trigger/effect ID per expansion site.
    need('create_privateer_fleet = {' in read(game,'common/scripted_effects/pirate_fleet_effects.txt'),
         'Missing original privateer handler')
    path = 'common/scripted_effects/zz_diplo_vanilla_scripted_effects.txt'
    s = pre_ftl_designs(read(eed, path, 119800))
    # The generic roller switches to owner (country). Only the operation
    # type test belongs on ROOT. Leave the owner's history and odds intact.
    generic=block(read(game,'common/scripted_effects/espionage_event_effects.txt'),
                  'operation_random_events_generic')
    for handler in ('operation_random_events_regular_regular','operation_random_events_gestalt_regular'):
        part=block(s,handler)
        test='has_espionage_type = operation_acquire_asset'
        need('owner={'+handler+'=yes}' in compact(generic) and part.count(test)==1
             and 'modifier={factor=0.5has_espionage_type=operation_acquire_asset}country_event={id=diplospy.8}' in compact(part),
             'Review operation owner and asset incident: '+handler)
        s=s.replace(part,part.replace(test,'root = { '+test+' }'),1)
    # These two random lists run directly on an operation. The four
    # country-scoped generic lists above must keep their direct flag reads.
    for handler, flags in (
        ('operation_random_events_sabotage_targeted', ('recent_op_enigmatic',)),
        ('operation_random_events_deepcover', ('recent_op_operative_spooked','recent_op_enigmatic')),
    ):
        part = revised = block(s,handler)
        for flag in flags:
            check = 'has_country_flag = '+flag
            need(part.count(check) == 1 and '\n\t\t\t\t'+check+'\n' in part
                 and 'owner = { country_event' in part, 'Review operation flag in '+handler)
            revised = revised.replace(check,'owner = { '+check+' }',1)
        s = s.replace(part,revised,1)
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
    optional_mem(roots,outputs)
    optional_events(roots,outputs)
    event_repairs(roots,outputs)
    event_overrides(roots,outputs)
    primitive_survivors(roots, outputs)
    return outputs
