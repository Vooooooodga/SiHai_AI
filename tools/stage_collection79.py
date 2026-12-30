"""Stage a private test profile. Never register, install, start or distribute it."""
from argparse import ArgumentParser
from pathlib import Path
from collections import defaultdict
import json
import re

from check_collection79 import Inventory, WORKSHOP
from check_stellar79 import audit
from prepare_stellar90 import private_readiness
from package import ROOT, sources
from package_integrations import ADDONS, assemble
from prepare_dpe46 import need, read, subscription
from prepare_covert46 import prepare as combined
from prepare_council46 import prepare as council
from prepare_ariphaos46 import prepare as districts


def guard_focus_owner(game, entries):
    # The hire pulse can run before a leader belongs to a country.
    from prepare_dpe46 import block, compact, event_header
    rel = 'events/focus_events_1.txt'
    if any(k.lower().endswith('/'+rel) for k in entries):
        print('Skip focus.46 guard: another provider')
        return
    original = read(game, rel)
    start = event_header(original, 'leader', 'focus.46').start()
    event = block(original[start:].split('\n}', 1)[0]+'\n}', 'leader_event')
    trigger = block(event, 'trigger')
    need(compact(trigger) == 'trigger={owner={NOT={has_country_flag=scientist_level_4}}}'
         and event in original, 'Review focus.46 scientist check')
    guarded = trigger.replace('{', '{\n\t\texists = owner', 1)
    entries['mod/sihai_local80/'+rel] = original.replace(event, event.replace(trigger, guarded, 1), 1).encode()


def guard_starting_city(game, entries):
    """Recheck capacity on each iteration of action.361's regular colony bonus."""
    from prepare_eed80 import event_spans
    rel = 'events/on_action_events_1.txt'
    key = 'mod/sihai_local80/' + rel
    need(key in entries, 'Missing colony event overlay')
    staged = entries[key].decode('utf-8')
    def city_loop(source):
        events = [source[i:j] for name, kind, i, j in event_spans(source)
                  if name == 'action.361' and kind == 'colony_event']
        need(len(events) == 1, 'Review action.361')
        loops = list(re.finditer(
            r'count\s*=\s*owner\.modifier:colony_start_urban_districts_add\s+'
            r'(?P<add>add_district\s*=\s*\{\s*district_type\s*=\s*district_city\s+'
            r'type_conversion\s*=\s*yes\s*\})', events[0]))
        need(len(loops) == 1, 'Review starting city conversion')
        return events[0], loops[0]
    event, loop = city_loop(staged)
    _, stock = city_loop(read(game, rel))
    need(staged.count(event) == 1 and loop[0] == stock[0], 'Changed colony bonus')
    # Keep validation and the capital request outside this check. Do not
    # bypass the cap or change the habitat and ring-world bonus types.
    checked = 'if = {\n\t\t\t\t\tlimit = { free_district_slots > 0 }\n\t\t\t\t\t' + (
        loop['add'].replace('\n', '\n\t')) + '\n\t\t\t\t}'
    updated = event[:loop.start('add')] + checked + event[loop.end('add'):]
    entries[key] = staged.replace(event, updated, 1).encode('utf-8')


def guard_floating_parts(game, entries):
    """A project and delayed event can outlive the originating divination."""
    from prepare_eed80 import event_spans
    rel = 'events/overlord_enclaves_events.txt'
    if any(k.lower().endswith('/'+rel) for k in entries):
        print('Skip floating parts guard: another provider')
        return
    original = read(game, rel)
    target = 'event_target:floating_parts_situation'
    # Never replace an event independently provided under a different path.
    ids = {'enclave.5130', 'enclave.5136'}
    for key, data in entries.items():
        if '/events/' not in key or not key.endswith('.txt') or b'enclave.513' not in data:
            continue
        if any(name in ids for name, *_ in event_spans(data.decode('utf-8-sig'))):
            print('Skip floating parts guard: alternate event provider')
            return
    events = list(event_spans(original))
    found = [item for item in events if item[0] in ids]
    need(len(found) == 2 and {name for name, *_ in found} == ids and
         original.count('save_event_target_as = floating_parts_situation') == 1,
         'Review floating parts event chain')
    progress = re.compile(r'(?m)^(\t\t)' + re.escape(target) +
                          r' = \{\n\t\t\tadd_situation_progress = 6\n\t\t\}$')
    edited = original
    for name, kind, start, end in reversed(found):
        event = original[start:end]
        link = 'FLOATING_PARTS_PROJECT_00' if name == 'enclave.5130' else 'id = enclave.5140'
        match = progress.search(event)
        need(kind == 'country_event' and event.count(target) == 1 and match
             and event.index('option = {') < match.start() < event.index(link),
             'Review floating parts progress in '+name)
        # The option, rewards, project and later events must still run.
        guarded = ('\t\tif = {\n\t\t\tlimit = { exists = '+target+' }\n'
                   + '\n'.join('\t'+line for line in match[0].splitlines()) + '\n\t\t}')
        edited = edited[:start+match.start()] + guarded + edited[start+match.end():]
    need(edited.count('exists = '+target) == 2 and
         [e[:2] for e in event_spans(edited)] == [e[:2] for e in events],
         'Review guarded divination options')
    entries['mod/sihai_local80/'+rel] = edited.encode('utf-8')


def guard_wenkwort(game, entries):
    """Do not add a research deposit over an existing mining site."""
    from prepare_eed80 import event_spans
    rel = 'events/federations_events_3.txt'
    for key, data in entries.items():
        if key.lower().endswith('/'+rel) or (
            '/events/' in key and key.endswith('.txt') and b'federations3.135' in data
            and any(name == 'federations3.135' for name, *_ in event_spans(data.decode('utf-8-sig')))
        ):
            print('Skip Wenkwort guard: another provider')
            return
    source = read(game, rel)
    events = list(event_spans(source))
    targets = [source[i:j] for name, kind, i, j in events
               if name == 'federations3.135' and kind == 'ship_event']
    deposit = '\t\t\tadd_deposit = d_society_4'
    need(len(targets) == 1 and targets[0].count(deposit) == 1 and
         'event_target:wenkwort_rellrait = {\n'+deposit+'\n\t\t\tadd_modifier = {' in targets[0]
         and 'pm_wenkwort_zen' in targets[0], 'Review Wenkwort project reward')
    # Keep the mineral deposit, station and permanent modifier. No free
    # replacement resources when the original command would have failed.
    guarded = ('\t\t\tif = {\n\t\t\t\tlimit = { NOT = { has_deposit_for = shipclass_mining_station } }\n'
               + '\t'+deposit + '\n\t\t\t}')
    edited = source.replace(targets[0], targets[0].replace(deposit, guarded), 1)
    need(edited.replace(guarded,deposit,1) == source and
         [e[:2] for e in event_spans(edited)] == [e[:2] for e in events],
         'Review Wenkwort event structure')
    entries['mod/sihai_local80/'+rel] = edited.encode('utf-8')
    guard_patrol(game, entries, 'mod/sihai_local80/'+rel)


def guard_patrol(game, entries, event_key):
    """Skip missing Wenkwort destinations without changing the surviving weights."""
    from prepare_dpe46 import block, compact
    rel = 'common/scripted_effects/federations_event_effects.txt'
    name = 'wenkwort_continue_patrol'
    for key, data in entries.items():
        if key.lower().endswith('/'+rel) or (
            '/common/scripted_effects/' in key and key.endswith('.txt') and name.encode() in data
            and re.search(r'(?m)^\s*'+name+r'\s*=\s*\{', data.decode('utf-8-sig'))
        ):
            print('Skip Wenkwort patrol guard: another provider')
            return
    source = read(game,rel)
    original = block(source,name)
    choices = block(original,'random_list')
    move = block(original,'auto_move_to_planet')
    need(original == name+' = {\n'+choices+'\n'+move+'\n}' and
         'target=event_target:wenkwort_patrol_destination' in compact(move) and
         'arrival_effect='+name in compact(move), 'Review Wenkwort patrol route')
    candidates = re.findall(r'(?m)^\s*(\d+)\s*=\s*\{\s*event_target:(wenkwort_\w+)\s*=\s*\{'
                            r'\s*save_event_target_as\s*=\s*wenkwort_patrol_destination\s*\}\s*\}', choices)
    expected = {'wenkwort_'+key:weight for key,weight in
                zip(('artem','rellrait','toxic','truin','gasgiant','moon'),'222111')}
    body = ''
    checks = ''
    guarded = ''
    for weight,target in candidates:
        effect = 'event_target:'+target+' = { save_event_target_as = wenkwort_patrol_destination }'
        condition = 'exists = event_target:'+target
        body += weight+' = { '+effect+' }\n'
        checks += '\t\t\t\t'+condition+'\n'
        guarded += ('\t\t\t'+weight+' = {\n'
                    '\t\t\t\tmodifier = { factor = 0 NOT = { '+condition+' } }\n'
                    '\t\t\t\t'+effect+'\n\t\t\t}\n')
    need(len(candidates)==len(expected) and {t:w for w,t in candidates}==expected and
         compact(choices)==compact('random_list = {\n'+body+'}'), 'Review Wenkwort patrol choices')
    # Only continue with a valid route. Check the selected destination again
    # at the movement effect, independently of selection.
    edited = (name+' = {\n\tif = {\n\t\tlimit = {\n\t\t\tOR = {\n'+checks+
              '\t\t\t}\n\t\t}\n\t\trandom_list = {\n'+guarded+'\t\t}\n'
              '\t\tif = {\n\t\t\tlimit = { exists = event_target:wenkwort_patrol_destination }\n'+
              '\n'.join('\t\t'+line for line in move.splitlines())+'\n\t\t}\n\t}\n}')
    updated = source.replace(original,edited,1)
    need(block(updated,name)==edited and updated.replace(edited,original,1)==source,
         'Review Wenkwort patrol boundaries')
    # Change only the route started by the already staged event. Other
    # federation effects and the original effect remain the game's own.
    local_name = 'sh_wenkwort_patrol'
    local_key = 'mod/sihai_local80/common/scripted_effects/sihai_wenkwort_patrol.txt'
    caller = entries[event_key].decode('utf-8')
    old_call = 'arrival_effect = '+name
    need(caller.count(old_call)==1 and caller.count(name)==1 and edited.count(name)==2
         and local_key not in entries, 'Review Wenkwort patrol entry or recursion')
    entries[event_key] = caller.replace(old_call,'arrival_effect = '+local_name,1).encode('utf-8')
    entries[local_key] = (edited.replace(name,local_name)+'\n').encode('utf-8')


def guard_mercenary_end(game, entries):
    # Apply only to the stock event. Do not displace a Workshop fix.
    rel='events/marauder_events.txt'
    if any(k.lower().endswith('/'+rel) for k in entries):
        print('Skip mercenary guard: another provider')
        return
    original=read(game,rel)
    target=tuple(i for i,line in enumerate(original.splitlines(),1)
                 if line.strip()=='remove_leader_flag = marauder_merc_leader')
    lines=original.splitlines(keepends=True)
    need(3362 in target and lines[3360].strip()=='leader = {'
         and 'id = marauder.50' in ''.join(lines[3209:3360])
         and lines[3362].strip()=='kill_leader = { show_notification = no }'
         and lines[3363].strip()=='}' and lines[3364].strip()=='delete_fleet = this',
         'Review marauder.50 contract end before guarding')
    lines[3360:3364]=['\t\t\tif = {\n\t\t\t\tlimit = { exists = leader }\n',
                     *['\t'+line for line in lines[3360:3364]],'\t\t\t}\n']
    entries['mod/sihai_local80/'+rel]=''.join(lines).encode('utf-8')


def effective(roots):
    # Resolve identical paths in the proposed order, then find remaining
    # cross-mod names in separate files. Does not emulate engine loading.
    scans=[Inventory(r) for r in roots]
    providers={}
    names=defaultdict(list)
    for i,scan in enumerate(scans):
        need(not scan.skips and not scan.encoding_fallback,'Unparsed inputs')
        providers.update(dict.fromkeys(scan.paths,i))
    for i,scan in enumerate(scans):
        for key,paths in scan.ids.items():
            if any(providers[path]==i for path in paths):
                names[key].append(i)
    shared={key for key,owners in names.items() if len(owners)>1}
    for kind,key in sorted(shared):
        if kind=='defines' and key=='NAI.PEACE_RELATIVE_NAVY_STRENGTH_FACTOR':
            need(len(set.union(*(scans[i].scalars[kind,key] for i in names[kind,key])))==1,
                 'Divergent peace weights')
            continue
        raise ValueError('Unresolved cross-package identifier: '+kind+'/'+key)
    print('Effective TXT paths:',len(providers),'shared names:',len(shared))


def subject_offer91(game, entries):
    from prepare_subject91 import MERGED, ROUTE, subject_files
    prefix='mod/sihai_local80/'
    need(prefix+ROUTE not in entries and
         b'always = no' in entries['mod/sihai_vassals/'+ROUTE], 'Review subject preference provider')
    overlay=subject_files(game,entries[prefix+MERGED].decode())
    for path,text in overlay.items():
        entries[prefix+path]=text.encode()
    # Only the full profile has both providers. Reuse the existing inquiry
    # slot and its live recheck. Do not schedule a second scan or proposal.
    key='mod/sihai_espionage/common/scripted_triggers/sihai_partner79.txt'
    hook='                sh93_pact_question = { PEER = $PEER$ }'
    src=entries[key].decode()
    need(src.count(hook)==1 and 'shv91_' not in src, 'Review subject inquiry hook')
    from prepare_dpe46 import compact, masked
    from check_espionage_stack import top
    # Inline existing diplomacy checks to keep the budget chain within
    # eight levels. Stale estimates never authorize the proposal itself.
    rules=entries['mod/sihai_vassals/common/scripted_triggers/sihai_vassals91.txt'].decode()
    pair, = [body for key,body in top(masked(rules)) if key=='shv91_pair']
    for test in ('sh_trend_fresh = { PEER = $PEER$ INTEL = relative_fleet }',
                 'relative_power = { who = $PEER$ category = fleet value > equivalent }'):
        need(pair.count(test)==1,'Review fleet check in subject offer')
        pair=pair.replace(test,'')
    need('relative_power' not in pair and 'relative_fleet' not in pair and
         'trust=' not in compact(pair) and 'INTEL=diplomatic_pacts' in compact(pair),
         'Review pre-proposal intelligence boundaries')
    inquiry="""                AND = {
                    has_stale_intel = { who = $PEER$ intel = relative_fleet }
                    $PEER$ = { sh_028_active = yes }
                    shv91_route = yes
                    has_country_flag = sh_mode30_valid
                    check_variable = { which = sh_mode30 value = 0 }
                    sh_style79_closed = no
                    is_nomadic = no
                    NOT = { has_country_flag = sh_domestic78_recent }
""" + ''.join('                '+line.rstrip()+'\n' for line in pair.splitlines() if line.strip()) + '                }\n'
    # Keep the common contact, deferral and treaty vetoes outside both
    # information gaps. Never unlock a frontier action with stale diplomacy.
    from prepare_dpe46 import block
    src=src.replace(hook,inquiry+hook)
    original=block(src.split('sh79_same = {',1)[0],'sh79_interest')
    start=original.index('    # A stale report')
    veto=original.index('    NOR = {',start)
    after=original.index('    OR = {',veto)
    need('sh_sensitive_link' in original[veto:after] and 'sh79_defer' in original[veto:after]
         and 'sh78_focus' in original[:start], 'Review common investigation safeguards')
    fleet=original[start:veto]+original[after:-1]
    need('NOT = { has_country_flag = sh130_pause_fleet@$PEER$ }' in fleet,
         'Fleet pause must stay inside the fleet inquiry')
    union=original[:start]+original[veto:after]+"""    OR = {
        sh103_verify_terms = { PEER = $PEER$ }
        AND = {
""" + ''.join('        '+line+'\n' for line in fleet.splitlines() if line.strip()) + '        }\n    }\n}'
    terms=read(ROOT/'integrations/local_templates','sihai_subject_inquiry103.txt')
    # Use the same check when nominating, writing the question stamp and
    # scoring a live request. A fleet pause cannot block a treaty inquiry.
    header='sh103_verify_terms = {'
    need(terms.count(header)==1 and 'sh130_pause_' not in terms,
         'Review treaty inquiry pause')
    terms=terms.replace(header,header+'\n    NOT = { has_country_flag = sh130_pause_treaties@$PEER$ }')
    # The two branches of sh79_interest are disjoint on fresh fleet intel.
    # Match that property to the original stamp before scoring a posting
    # or a paid operation. Older untagged requests remain fleet inquiries.
    standalone='NOT = { has_country_flag = sh103_terms@$PEER$ }'
    need(src.count(standalone)==1 and standalone in block(src.split('sh79_staffed = {',1)[0],'sh79_same'),
         'Review original partner inquiry guard')
    frozen="""OR = {
        AND = {
            has_country_flag = sh103_terms@$PEER$
            sh_trend_fresh = { PEER = $PEER$ INTEL = relative_fleet }
        }
        NOR = {
            has_country_flag = sh103_terms@$PEER$
            sh_trend_fresh = { PEER = $PEER$ INTEL = relative_fleet }
        }
    }"""
    entries[key]=(src.replace(original,union,1).replace(standalone,frozen)+'\n'+terms).encode()
    event='mod/sihai_espionage/events/sihai_covert78.txt'
    text=entries[event].decode()
    for peer,days in [('prev.target',120),('prev',300)]:
        marker='set_timed_country_flag = { flag = sh79_peer@'+peer+' days = '+str(days)+' }'
        need(text.count(marker)==1,'Review partner investigation target')
        note="""
                        remove_country_flag = sh103_terms@PEER
                        if = {
                            limit = { sh103_verify_terms = { PEER = PEER_SCOPE } }
                            set_timed_country_flag = { flag = sh103_terms@PEER days = DAYS }
                            log = "SIHAI103 VERIFY terms [Root.GetName] / [SCOPE.GetName]"
                        }"""
        text=text.replace(marker,marker+note.replace('PEER_SCOPE',peer).replace('@PEER','@'+peer)
                          .replace('DAYS',str(days)).replace('SCOPE',peer.title()))
    entries[event]=text.encode()
    print('Subject demand: stock trust veto, one shortlisted pair, unchanged acceptance.')


def stage(game,ws,dest,political=False,dpe_fix=False,residence=None,trace_diplomacy=False,observer_test=False):
    need(not residence or dpe_fix, 'Residence investigation requires --political --dpe-fix')
    need(not dpe_fix or political,'--dpe-fix requires --political')
    if dpe_fix:
        patch=subscription(ws,'3804350662','1.1.1','4.5.*')
        need(re.search(r'dependencies\s*=\s*\{\s*"Dynamic Political Events"\s*\}',read(patch,'descriptor.mod')),
             'Changed DPE Bug Fix dependency')
    need(not dest.exists() and not dest.is_symlink() and
         not any(dest.is_relative_to(p) for p in (game,ws,ROOT)),'New private directory required')
    audit(game,ws)
    parts=[combined(game,ws,with_dpe=political,stellar=True,dpe_fix=dpe_fix),council(game,ws),
           districts(game,subscription(ws,'1995601384','4.2.4','v4.2.4'))]
    paths={k for part in parts for k in part}
    need(len(paths)==sum(map(len,parts)),'Overlapping private overlays')
    if political:
        from prepare_funefork80 import prepare as fork
        merged={k:v for part in parts for k,v in part.items()}
        extra=fork(game,ws,merged)
        for part in parts:
            for k in set(extra) & part.keys():
                part[k]=extra.pop(k)
        parts.append(extra)
        paths.update(extra)
    version,entries=sources()
    order=[]
    roots=[]
    def register(name,folder):
        order.append('mod/'+name+'.mod')
        roots.append(folder)
    stack=['Base','Stellar','EED','CCO','Patch']
    if political:
        stack.append('DPE')
        if dpe_fix:
            stack.append('DPEFix')
        stack.append('FunEFork')
    from trim_optional80 import trim
    resolved={k:v for part in parts for k,v in part.items()}
    trim(game,ws,[WORKSHOP[k] for k in stack],resolved)
    parts=[resolved]
    paths=set(resolved)
    for kind in stack:
        name='local_'+WORKSHOP[kind]
        folder=ws/WORKSHOP[kind]
        need(not folder.is_symlink(), 'Linked subscription')
        local='mod/'+name
        register(name,dest/local)
        s=read(folder,'descriptor.mod')
        need(not re.search(r'(?m)^\s*(path|archive|replace_path)\s*=',s),'Unexpected descriptor')
        s=re.sub(r'(?m)^[ \t]*(?:remote_file_id|picture)\s*=.*$', '', s).strip()+'\n'
        entries[order[-1]]=(s+'path="'+local+'"\n').encode()
        entries[local+'/descriptor.mod']=s.encode()
        for directory in ('common','events','gfx','interface','localisation'):
            base=folder/directory
            need(not base.is_symlink(),'Unexpected symlink')
            for f in sorted(base.rglob('*')):
                need(not f.is_symlink(),'Unexpected symlink')
                if f.is_dir() or f.suffix=='.bak':
                    continue
                need(f.is_file() and f.suffix in ('.txt','.dds','.gfx','.yml','.gui','.png'),'Unknown content: '+f.name)
                data=f.read_bytes()
                if kind=='DPE' and f.name=='l_russian_mem_hive_encounter.yml' and data.startswith(b'l_russian:'):
                    data.decode('utf-8')
                    data=b'\xef\xbb\xbf'+data
                entries[local+'/'+f.relative_to(folder).as_posix()]=data
    register('sihai',dest/'mod/sihai')
    for folder,name in ADDONS.items():
        if folder=='politics' and not political:
            continue
        addon=assemble(folder,name,version)
        need(not entries.keys() & addon.keys(),'Duplicate package files')
        entries.update(addon)
        register(name,dest/'mod'/name)
    register('sihai_local80',dest/'mod/sihai_local80')
    desc=f'name="Sihai local collection (private)"\nversion="{version}"\nsupported_version="v4.6.2"\n'
    entries[order[-1]]=(desc+'path="mod/sihai_local80"\n').encode()
    entries['mod/sihai_local80/descriptor.mod']=desc.encode()
    for part in parts:
        for name,s in part.items():
            entries['mod/sihai_local80/'+name]=s.encode('utf-8')
    # In this profile the CCO AI variant pays the same spy power as the
    # human variant. Recheck that cost both at nomination and at execution.
    gate='mod/sihai_espionage/common/scripted_triggers/sihai_covert78.txt'
    old=b'has_available_spy_power >= 26'
    need(entries[gate].count(old)==1 and old in entries[gate].split(b'sh78_envoy = {',1)[1],
         'Review private CCO discredit cost')
    entries[gate]=entries[gate].replace(old,b'has_available_spy_power >= 50')
    mask=private_readiness(ws/WORKSHOP['Stellar'])
    from prepare_war94 import viable
    campaign='mod/sihai/common/scripted_triggers/sihai_plan.txt'
    entries[campaign]=viable(entries[campaign].decode(),ws/WORKSHOP['Stellar']).encode()
    from prepare_stellar90 import apply_naval_inputs
    apply_naval_inputs(entries)
    from prepare_market133 import MARKET, NAVAL, RESERVE_CORE, prepare as market, ship_market, optional_topup
    core = entries['mod/sihai/'+RESERVE_CORE].decode('utf-8-sig')
    for path in (MARKET, NAVAL):
        providers = [name for name in entries if name.endswith('/'+path)]
        need(providers == ['mod/local_'+WORKSHOP['Stellar']+'/'+path] and path not in mask,
             '请复核市场脚本来源 '+path)
        stellar_root = ws/WORKSHOP['Stellar']
        mask[path] = market(stellar_root) if path == MARKET else ship_market(stellar_root, core)
    mask['common/scripted_triggers/sihai_mask80_route.txt'] += optional_topup(stellar_root,core)
    if not political:
        from prepare_war94 import STOCK, stock_fallback
        mask[STOCK]=stock_fallback(game)
    need(not (mask.keys() & paths),'Duplicate Stellar readiness provider')
    for name,script in mask.items():
        entries['mod/sihai_local80/'+name]=script.encode()
    from check_stellar79 import check_private
    check_private(entries,order)
    from prepare_owners80 import prepare as prepare_owners
    prepare_owners(game,entries,order,political)
    from prepare_optional82 import prepare as prepare_optional
    prepare_optional(game,entries,order)
    if dpe_fix:
        from prepare_fiefdom86 import prepare as fiefdom, succession
        from prepare_lab86 import prepare as colony_lab
        fiefdom(game,entries,order)
        succession(game,entries)
        colony_lab(game,entries,order)
        from prepare_contact86 import prepare as contact
        contact(game,entries,order)
        from prepare_standards86 import prepare as standards
        standards(game,entries,order)
    from prepare_economy80 import prepare as prepare_economy
    prepare_economy(game,entries,order)
    from prepare_icons80 import prepare as prepare_icons
    print('Private icon aliases:',len(prepare_icons(game,entries)))
    from prepare_locale80 import prepare as prepare_locale
    prepare_locale([game]+[ws/WORKSHOP[k] for k in stack],entries)
    if political:
        from prepare_funefork80 import policy84
        policy84(entries,order)
        subject_offer91(game,entries)
        from prepare_nemesis115 import prepare as nemesis_preference
        nemesis_preference(game,entries)
    if residence:
        from prepare_residence82 import prepare as residence_trial
        residence_trial(game,entries,order,residence)
    elif dpe_fix:
        from prepare_residence82 import player_admission
        player_admission(game,entries)
    if trace_diplomacy:
        from trace_diplomacy85 import prepare as trace
        from trace_hive86 import trace_personality
        trace_personality(entries)
        trace(entries,order)
        # The result alone cannot distinguish a voluntary deal from defeat.
        entries['mod/sihai_local80/common/on_actions/sihai_subject89.txt']=(
            b'on_becoming_subject = { events = { sihaisubject89.1 } }\n')
        entries['mod/sihai_local80/events/sihai_subject89.txt']=b"""namespace = sihaisubject89
country_event = {
    id = sihaisubject89.1
    hide_window = yes
    is_triggered_only = yes
    trigger = { exists = from is_country_type = default from = { is_country_type = default } }
    immediate = { log = "SIHAI89 SUBJECT established [This.GetName] / [From.GetName]" }
}
"""
        from prepare_primitive85 import prepare as trace_primitive
        trace_primitive(game,entries,order)
        # Test a local growth snapshot only in isolated diagnostic profiles.
        from prepare_assimilation86 import prepare as assimilation
        assimilation(game,entries,order)
        from trace_holdings86 import prepare as trace_holdings
        trace_holdings(game,entries,order)
        from trace_hive86 import prepare as trace_hive
        trace_hive(game,entries,order)
    if dpe_fix:
        from prepare_scope122 import prepare as scope_checks, commercial_forum
        from prepare_politics122 import prepare as civic_checks, council_traits, observation_target, naval_request
        from prepare_pop122 import prepare as population_checks
        scope_checks(game, entries)
        commercial_forum(game, entries)
        from prepare_branch268 import prepare as branch_guard
        from prepare_influence268 import prepare as influence_priority
        branch_guard(game, entries)
        influence_priority(game, entries)
        civic_checks(game, entries)
        council_traits(game, entries)
        observation_target(entries)
        naval_request(entries)
        population_checks(game, entries)
    # Apply tested AI holding and missing-leader checks even without tracing.
    if dpe_fix or trace_diplomacy:
        from prepare_holding_queue87 import prepare as queue_guard
        queue_guard(game,entries,order)
        guard_starting_city(game,entries)
        guard_mercenary_end(game,entries)
        guard_focus_owner(game,entries)
        guard_floating_parts(game,entries)
        guard_wenkwort(game,entries)
    from prepare_operations92 import prepare as operation_receipts
    operation_receipts(game,entries,order)
    from prepare_inquiry95 import prepare as inquiry_priority
    inquiry_priority(entries,order)
    if observer_test:
        need(trace_diplomacy and residence and dpe_fix, 'Observer profile requires full diagnostics')
        from observer_scenario85 import prepare as scenario
        from observer_roster85 import prepare as roster
        scenario(game,entries,order)
        roster(game,entries,order)
    dest.mkdir()
    for name,data in entries.items():
        if name.endswith('.txt'):
            need(b'\xef\xbb\xbf' not in data,'BOM in script: '+name)
        if name.endswith('.yml'):
            need(data.startswith(b'\xef\xbb\xbf'),'Missing localisation BOM: '+name)
        p=dest/name
        need(p.resolve().is_relative_to(dest),'Invalid output path')
        p.parent.mkdir(parents=True,exist_ok=True)
        with p.open('xb') as f:
            f.write(data)
        need(p.read_bytes()==data,'Readback failed')
    from check_espionage_stack import check_cast, check_receipts, check_final_menus
    check_final_menus(game,dest,order)
    check_cast(dest/"mod/sihai_espionage")
    check_receipts(dest/"mod/sihai_espionage",creation=True,operation_root=dest/"mod/sihai_local80")
    effective(roots)
    manifest={'disabled_dlcs':[],'enabled_mods':order}
    for name in order:
        need((dest/name).is_file(),'Missing descriptor')
    with (dest/'dlc_load.json').open('x',encoding='utf-8') as f:
        json.dump(manifest,f,indent=2)
    need(json.loads(read(dest,'dlc_load.json'))==manifest,'Unexpected manifest')
    print('Private profile:',len(order),'descriptors, local TXT:',sum(n.startswith('mod/sihai_local80/') and n.endswith('.txt') for n in entries),
          'local YML:',sum(n.startswith('mod/sihai_local80/') and n.endswith('.yml') for n in entries))
    print('No launcher changes or game test. Rebuild if Workshop files change.')


if __name__=='__main__':
    parser=ArgumentParser(description=__doc__)
    parser.add_argument('game',type=Path)
    parser.add_argument('workshop',type=Path)
    parser.add_argument('--out',required=True,type=Path)
    parser.add_argument('--political',action='store_true',help='Include original DPE, politics adapter and VER FunEFork')
    parser.add_argument('--dpe-fix',action='store_true',help='Apply 3804350662 below DPE before the final private overlay')
    parser.add_argument('--residence',choices=('observe','allow'),
                        help='Private test only: trace luxury residences, optionally move the threshold to allow')
    parser.add_argument('--trace-diplomacy',action='store_true',
                        help='Private 15-entry run only: record option gates for 51 years without changing decisions')
    parser.add_argument('--observer-test',action='store_true',help='Private preset and role diagnostics only')
    args=parser.parse_args()
    stage(args.game.resolve(strict=True),args.workshop.resolve(strict=True),
          args.out.parent.resolve(strict=True)/args.out.name,args.political,args.dpe_fix,args.residence,args.trace_diplomacy,args.observer_test)
