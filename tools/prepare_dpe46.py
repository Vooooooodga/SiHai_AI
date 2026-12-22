"""Prepare a private, untested 4.6.2 DPE + Expanded Mods Base overlay.

Use Python 3.9+ with GAME_ROOT WORKSHOP_281990. Without --out this only
checks the local transforms. --out requires a new directory in an existing
scratch folder. Never publish the generated files (third-party content).
Use below both sources, without other DPE/zzz_actions fixes. Recheck source
versions on every update. No installation, launch, or save access.
"""
import argparse
import json
from pathlib import Path
import re

BASE = 'common/diplomatic_actions/zzz_actions.txt'
INSULT = 'common/diplomatic_actions/dpe_insult.txt'
XENO = 'common/ascension_perks/dpe_xenocompatibility_overwrite.txt'
STOCK = 'common/ascension_perks/00_ascension_perks.txt'
HOOKS = {
    'cc_events_on_actions': (2851, 'cc_cleanup_events.1', 'cc_cleanup_events.9993'),
    'dpe_diplo_missions_on_actions': (666, 'dpe_spiritualist_mission.97', None),
    'dpe_royal_marriage_on_actions': (474, 'dpe_royal_marriages_events.906', 'dpe_royal_marriages_events.906'),
}


def need(ok, msg):
    if not ok:
        raise ValueError(msg)


def read(root, name, length=None):
    p = root / name
    need(not p.is_symlink() and p.resolve().is_relative_to(root.resolve()) and p.is_file(),
         f'Missing or linked input: {name}')
    source = p.read_text(encoding='utf-8-sig')
    # Counts are only a coarse version guard. Also check edited blocks below.
    need(length is None or len(source) == length, f'Unreviewed file revision: {name}')
    need(not str(name).endswith('.txt') or '\ufeff' not in source,'Unexpected script BOM')
    return source


def subscription(ws, ident, version, game):
    root = ws / ident
    need(not root.is_symlink(), 'Linked subscription')
    s = read(root, 'descriptor.mod')
    for key, value in [('version', version), ('supported_version', game), ('remote_file_id', ident)]:
        need(re.findall(r'(?m)^\s*'+key+r'\s*=\s*"([^"]+)"', s) == [value], f'Unexpected {ident} {key}')
    need(not re.search(r'(?m)^\s*replace_path\s*=', s), 'Unreviewed replacement')
    return root


def masked(s):
    return re.sub(r'"(?:[^"\\\n]|\\.)*"|#[^\n]*', lambda m: ' '*len(m[0]), s)


def block(s, name):
    body = masked(s)
    hits = list(re.finditer(r'(?m)^[ \t]*'+name+r'\s*=\s*\{', body))
    need(len(hits) == 1, 'Expected one block: '+name)
    start = hits[0].start()
    depth = 1
    for i in range(hits[0].end(),len(body)):
        depth += (body[i]=='{') - (body[i]=='}')
        if not depth:
            return s[start:i+1]
    raise ValueError('Unclosed '+name)


def check_one(s, key):
    item = block(s, key)
    need(not masked(s.replace(item, '')).strip(), 'Unexpected extra definitions in '+key)
    return item


def compact(text):
    return re.sub(r'\s+', '', masked(text))


def event_header(source, kind, ident):
    hits = list(re.finditer(r'(?m)^'+kind+r'_event\s*=\s*\{\s*id\s*=\s*'+re.escape(ident)+r'\b',
                            masked(source)))
    need(len(hits) == 1, 'Missing or ambiguous '+kind+' event: '+ident)
    return hits[0]


def fix_classes(game, dpe):
    # Four switch blocks on the defector, including the two previews.
    # Compare complete military bodies before collapsing them. Do not
    # substitute text in modifier names, localization keys or comments.
    classes = masked(read(game,'common/leader_classes/00_base_classes.txt'))
    need(set(re.findall(r'(?m)^(\w+)\s*=\s*\{', classes)) == {'scientist','official','commander','envoy'},
         'Review leader classes')
    source = read(dpe,'events/dpe_defecting_leaders.txt',47666)
    body = masked(source)
    starts = list(re.finditer(
        r'event_target:dpe_defect_leader\s*=\s*\{\s*switch\s*=\s*\{\s*trigger\s*=\s*leader_class\b',body))
    need(len(starts) == len(re.findall(r'trigger\s*=\s*leader_class\b',body)) == 4,
         'Review defector selector scopes')
    for hit in reversed(starts):
        # Match this switch, NOT the nested country-flag switches.
        depth = 1
        for end in range(hit.end(),len(body)):
            depth += (body[end]=='{') - (body[end]=='}')
            if not depth:
                break
        need(depth == 0, 'Unbalanced defection switch')
        branches = source[hit.end():end]
        science, civilian, army, navy = [block(branches,k) for k in
                                          ('scientist','governor','general','admiral')]
        need(compact(branches) == compact(science+civilian+army+navy)
             and compact(army).split('=',1)[1] == compact(navy).split('=',1)[1]
             and 'dpe_defector_military_receive' in army and 'dpe_defector_military_from' in army
             and 'dpe_defector_governor_from' in civilian, 'Changed defection rewards')
        updated = branches.replace(civilian,civilian.replace('governor','official',1),1)
        updated = updated.replace(army,army.replace('general','commander',1),1).replace(navy,'',1)
        source = source[:hit.end()]+updated+source[end:]
    for name in ('official','commander','scientist'):
        need(len(re.findall(r'(?m)^\s*'+name+r'\s*=\s*\{',masked(source)))==4,
             'Incomplete defector conversion: '+name)
    return source


# The old start-of-purge pulse is absent. At the first observable actual
# purge, pass ONLY the callback's own surviving pop group to the original
# pop_group_event. Keep the original colony as FROM. A missing FROMFROM is
# normal (e.g. crisis.202 removed the final group); never pick a substitute.
PURGE = """carrier_event = {
    id = sihaidpe80.7
    hide_window = yes
    is_triggered_only = yes
    trigger = {
        exists = from
        exists = fromfrom
        is_controlled_by = from
        NOT = { has_carrier_flag = cc_conquered_purge }
        fromfrom = { has_modifier = pop_recently_conquered }
    }
    immediate = {
        fromfrom = {
            pop_group_event = { id = cc_cleanup_events.9997 scopes = { from = root } }
        }
    }
}
"""


def fix_purge(game, dpe, stock, actions):
    old = block(actions,'on_purge_begun')
    receipt = block(actions,'on_pop_purged')
    need(compact(old) == 'on_purge_begun={events={cc_cleanup_events.9997}}'
         and compact(receipt) == 'on_pop_purged={events={cc_cleanup_events.9999}}'
         and 'on_purge_begun' not in masked(stock), 'Review purge hooks')
    need('action.21' in block(stock,'on_pop_purged') and 'action.22' in block(stock,'on_pop_purged'),
         'Unrecognised purge dispatch')
    vanilla = read(game,'events/on_action_events_1.txt')
    for key in ('action.21','action.22'):
        i = event_header(vanilla,'carrier',key).end()
        need('trigger={exists=fromfromfromfrom={' in compact(vanilla[i:i+400]).lower(),
             'Review purge group input: '+key)
    cleanup = read(dpe,'events/cc_cleanup_colony_events.txt',58264)
    start = event_header(cleanup,'pop_group','cc_cleanup_events.9997').end()
    end = event_header(cleanup,'carrier','cc_cleanup_events.9998').start()
    event_header(cleanup,'carrier','cc_cleanup_events.9999')
    event_header(cleanup,'carrier','cc_cleanup_events.9992')
    target = compact(cleanup[start:end])
    need('trigger={has_modifier=pop_recently_conqueredfrom={has_political_colony_modifier=yes' in target
         and 'immediate={from={set_timed_carrier_flag={flag=cc_conquered_purgeyears=25}' in target
         and 'carrier_event={id=cc_cleanup_events.9992days=2000random=500}' in target,
         'Review DPE purge cleanup')
    return actions.replace(old,'# Purge observation now uses on_pop_purged below.',1).replace(
        receipt,receipt.replace('cc_cleanup_events.9999','sihaidpe80.7\n\t\tcc_cleanup_events.9999',1),1)


def officer_traits(game, head):
    # The first 2-skill officer is created before the officer target exists.
    # Its council-only veteran speed trait can be rejected at creation.
    definition=block(read(game,'common/traits/00_admiral_traits.txt'),'leader_trait_gale_speed')
    need('councilor_modifier=' in compact(definition) and 'COUNCIL=yes' in compact(definition)
         and head.count('trait = leader_trait_gale_speed')==1
         and 'skill=2traits={trait=leader_trait_gale_speedtrait=leader_trait_aggressivetrait=leader_trait_eager}'
         in compact(head), 'Review DPE officer traits')
    return re.sub(r'(?m)^[ \t]*trait = leader_trait_gale_speed[ \t]*\n', '', head, count=1)


def fix_officer(game, dpe, stock, actions):
    # Do not shadow the game's leader.1 globally. Leave the game's own
    # weighted draw alone and route only DPE's extra draw to its branch.
    # Keep leader.91/.92 IDs for DPE follow-ups and all localization keys.
    path = 'events/dpe_leader_events_overwrite.txt'
    source = read(dpe,path,4640)
    stock_events = read(game,'events/leader_events_1.txt')
    event_header(stock_events,'country','leader.1')
    need(not re.search(r'\bid\s*=\s*leader\.9[12]\b', masked(stock_events)),
         'New stock officer event conflict')
    hook = block(actions,'on_fleet_destroyed_perp')
    need(compact(hook)=='on_fleet_destroyed_perp={random_events={8=leader.1}}'
         and '2=leader.1' in compact(block(stock,'on_fleet_destroyed_perp')),
         'Changed officer dispatch')
    first = event_header(source,'country','leader.1').start()
    second = event_header(source,'country','leader.91').start()
    third = event_header(source,'country','leader.92').start()
    need(compact(source[:first])=='namespace=leadernamespace=leader' and first<second<third,
         'Unexpected DPE officer entry')
    officer = officer_traits(game,source[first:second])
    need('id = leader.1' in officer and 'fromfrom.solar_system = {' in officer
         and 'mem_dpe_space_battle' in officer and officer.count('id = leader.92')==2
         and officer.count('id = leader.91')==1, 'Officer dispatch changed')
    officer = officer.replace('id = leader.1','id = sihaidpe80.1',1)
    officer = officer.replace('fromfrom.solar_system = {',
        'exists = fromfrom\n\t\texists = fromfrom.solar_system\n'
        '\t\tfromfrom = { any_controlled_ship = { has_hp > 0 } }\n\t\tfromfrom.solar_system = {',1)
    for size in ('battleship','cruiser'):
        old = 'any_controlled_ship = { is_ship_size = '+size+' }'
        need(officer.count(old)==1,'Changed officer ship preference')
        officer = officer.replace(old,old[:-1]+'has_hp > 0 }',1)
    tail = 'namespace = leader\n\n'+source[second:]
    # A player can leave a choice open until the ship is gone. Never
    # dismiss the officer for a ship that is missing or no longer ours.
    option = 'name = dpe_leader.1.B'
    need(tail.count(option+'\n')==1 and 'event_target:ship = {' in tail,'Changed officer option')
    tail = tail.replace(option+'\n',option+"""
        trigger = {
            exists = event_target:officer
            exists = event_target:ship
            event_target:officer = { is_owned_by = root }
            event_target:ship = { is_owned_by = root }
        }
""",1)
    changed = re.sub(r'(?m)^(\s*8\s*=\s*)leader\.1\b',r'\g<1>sihaidpe80.1',hook)
    need(compact(changed)=='on_fleet_destroyed_perp={random_events={8=sihaidpe80.1}}',
         'New officer dispatch failed')
    return actions.replace(hook,changed,1), officer, tail


FLEET = 'events/dpe_fleet_events.txt'
PROJECT = 'common/special_projects/dpe_fleet_projects.txt'
MISSION = 'events/dpe_spiritualist_mission.txt'
ELECTION = 'events/dpe_election_events.txt'
FACTIONS = 'common/scripted_triggers/ccrebel_factions_triggers.txt'
STOCK_DRILL = 'FLEET_MANEUVERS_3_PROJECT'


def fix_drills(game,dpe,out):
    # The installed DPE project is spelt LEET, but both callers say FLEET.
    # 4.6.2 special_projects/00_projects_1.txt:3375 matches its 10k fleet
    # requirement, duration, targets and start/success/failure receivers.
    # Restore the real halfway ship callback, NOT country event .1011.
    projects=read(game,'common/special_projects/00_projects_1.txt',64591)
    key='key = "'+STOCK_DRILL+'"'
    need(projects.count(key)==1,'Missing stock tier III exercise')
    src=projects[projects.rindex('special_project = {',0,projects.index(key)):]
    reference=block(src.split('\n# AI Crisis Machine Empire Project',1)[0],'special_project')
    legacy=read(dpe,PROJECT,653)
    old=check_one(legacy,'special_project')
    need('key = "DPE_LEET_MANEUVERS_1_PROJECT"' in old
         and compact(block(old,'on_progress_25'))=='on_progress_25={ship_event={id=dpe_fleet.1011}}'
         and compact(block(old,'on_progress_50'))=='on_progress_50={}'
         and compact(block(reference,'on_progress_50'))=='on_progress_50={ship_event={id=diplomatic.1010}}',
         'Review fleet exercise progress receiver')
    corrected=legacy
    for section in ('on_progress_25','on_progress_50'):
        corrected=corrected.replace(block(old,section),block(reference,section),1)
    need(compact(corrected)==compact(reference) and 'fleet_power>=10000' in compact(reference),
         'Exercise cost, timing or scope differs from vanilla')
    stock=read(game,'events/diplomatic_events_2.txt',20506)
    for receiver,num in [('ship',1005),('ship',1010),('ship',1025),('country',1001)]:
        event_header(stock,receiver,'diplomatic.'+str(num))
    # Retain the misspelt legacy key for any outstanding projects. New
    # projects use the stock key so its own later cancellation paths work.
    out[PROJECT]=corrected
    source=read(dpe,FLEET,5827)
    start=event_header(source,'country','dpe_fleet.1010').start()
    body=source[start:]
    need(all('save_event_target_as=exercise_'+k in compact(body)
             for k in ('neighbor','admiral','system','location')), 'Review DPE exercise targets')
    where=body.index('count_owned_fleet')
    left=body.rindex('\n\t\tif = {',0,where)
    right=body.index('\n\t\tevent_target:exercise_system = {',where)
    empty=body[left:right]
    cond='={limit={count_owned_fleet={limit={is_ship_class=shipclass_military}count'
    need(compact(empty)=='if'+cond+'>=3}}}else_if'+cond+'>0}}}', 'Exercise branch no longer empty')
    project='name = "DPE_FLEET_MANEUVERS_1_PROJECT"'
    need(body.count(project)==2 and compact(body).count('save_event_target_as=exercise_locationenable_special_project={name=location=thisowner=root}')==2,
         'Review exercise options')
    out[FLEET]=source[:start]+body.replace(empty,'',1).replace(project,'name = "'+STOCK_DRILL+'"')


def fix_mission(game,dpe,out):
    # DPE describes each PERCENTAGE = 1 as 100%. 4.6.2 uses a different
    # scale. Use the documented pop-group primitive, not a forced transfer
    # from an invented source ethic. Preserve all three outer filters.
    example=read(game,'common/decisions/08_paragon_decisions.txt')
    hits=re.findall(r'pop_change_ethic\s*=\s*\{\s*ethic\s*=\s*ethic_spiritualist\s+percentage\s*=\s*100\s*\}',masked(example))
    need(len(hits)==1 and 'every_owned_pop_group' in example,'Review vanilla conversion percentage')
    text=read(dpe,MISSION,91389)
    pat=(r'random_owned_pop_group\s*=\s*\{\s*limit\s*=\s*\{\s*pop_group_has_happiness\s*=\s*yes\s*'
         r'NOT\s*=\s*\{\s*has_ethic\s*=\s*ethic_spiritualist\s*\}\s*\}\s*'
         r'(pop_group_transfer_ethic\s*=\s*\{\s*POP_GROUP\s*=\s*this\s+ETHOS\s*=\s*ethic_spiritualist\s+PERCENTAGE\s*=\s*1\s*\})\s*\}')
    spans=list(re.finditer(pat,masked(text)))
    need(len(spans)==text.count('pop_group_transfer_ethic')==3,'Review DPE religious conversion loops')
    for hit in reversed(spans):
        lo,hi=hit.span(1)
        need('PERCENTAGE = 1 # 100%' in text[lo:hi],'Conversion fraction changed')
        text=text[:lo]+' '.join(hits[0].split())+text[hi:]
    out[MISSION]=text


def prune_optional_politics(game,dpe,out):
    # Only for the reviewed profile without ECAF and extra authorities.
    source=read(dpe,ELECTION,10265)
    vanilla=compact(block(source,'auth_democratic')).split('=',1)[1]
    for key in ('auth_strict_democratic','auth_dict_democratic','auth_direct_democratic'):
        case=block(source,key)
        need(compact(case).split('=',1)[1]==vanilla,'Review third-party election branch '+key)
        source=source.replace(case,'',1)
    out[ELECTION]=source
    text=read(dpe,FACTIONS,20508)
    core=block(text,'is_regular_faction')
    short,n=re.subn(r'(?m)^[ \t]*is_pop_faction_type = (?:bankers|socialists)[ \t]*$', '',core)
    need(n==2 and core.count('is_pop_faction_type')==11,'Review faction gate')
    out[FACTIONS]=text.replace(core,short,1)
    for folder,keys in [('governments/authorities',re.findall(r'\b(auth_\w+)\s*=\s*\{',masked(source))),
                        ('pop_faction_types',re.findall(r'is_pop_faction_type\s*=\s*(\w+)',masked(short)))]:
        stock='\n'.join(masked(read(game,p.relative_to(game))) for p in (game/'common'/folder).glob('*.txt'))
        need(keys and set(keys)<=set(re.findall(r'(?m)^(\w+)\s*=\s*\{',stock)),'Unknown DPE option '+folder)


INITIALIZER = 'events/zz_dpe_event_initializer.txt'
SCANDAL = 'events/dpe_scandal_events.txt'


def fix_ruler_species(dpe, out, fix=None):
    # dpe_init.1029 schedules a second check up to 359 days later. Resolve
    # the current ruler independently at each check, never the founder species.
    if fix is not None:
        need(not (fix/SCANDAL).exists(), 'Review Bug Fix scandal override')
    for name, source, size, ident in (
        (INITIALIZER, fix or dpe, 40474 if fix else 38388, 'dpe_init.1029'),
        (SCANDAL, dpe, 27161, 'dpe_scandal.10'),
    ):
        need(name not in out, 'Duplicate DPE ruler overlay: '+name)
        text = read(source, name, size)
        start = event_header(text, 'country', ident).start()
        end = masked(text).find('\n}', start)
        need(end > start, 'Missing end of '+ident)
        event = text[start:end+2]
        need(masked(event).count('{')==masked(event).count('}'), 'Changed bounds: '+ident)
        trigger = block(event, 'trigger')
        group = block(trigger, 'any_owned_pop_group')
        need(compact(group)=='any_owned_pop_group={is_same_species=root.ruleris_enslaved=yes}'
             and compact(trigger).endswith(compact(group)+'ruler?={NOT={has_trait=leader_trait_chosen}}}')
             and group.count('is_same_species = root.ruler')==1,
             'Review escaped slave ruler check: '+ident)
        updated = ('\t\texists = ruler\n\t\truler = { exists = species }\n'
                   + group.replace('is_same_species = root.ruler','is_same_species = root.ruler.species'))
        out[name] = text[:start]+event.replace(trigger,trigger.replace(group,updated,1),1)+text[end+2:]


def prepare(game, ws):
    meta = json.loads(read(game,'launcher-settings.json'))
    need(meta.get('gameId') == 'stellaris' and meta.get('rawVersion') == 'v4.6.2'
         and '(9281)' in meta.get('version',''), 'Expected Stellaris 4.6.2 (9281)')
    dpe = subscription(ws,'1227620643','4.4','v4.4.*')
    base = subscription(ws,'2994821528','4.6.*','v4.6.*')
    out = {}

    # Keep Base eligibility and costs. Append only the DPE-specific callback
    # inside the SAME tech + cooldown gate, never a second trust/reward event.
    actions = read(base, BASE, 191856)
    a = block(actions,'action_insult')
    b = check_one(read(dpe, INSULT, 3483),'action_insult')
    gates = [block(block(x,'on_accept'),'if') for x in (a,b)]
    for gate in gates:
        need(re.sub(r'\s+', '', masked(block(gate,'limit'))) ==
             'limit={has_technology=tech_satisfying_insultsNOT={has_modifier=satisfying_insult_recently}}',
             'Changed insult gate')
        need('fircon.20' in gate and gate.count('add_resource')==1,'Changed payoff')
    need('from_has_antagonistic_ethics' in a and 'dpe_insult' not in actions
         and 'dpe_hw_duel' not in actions and actions.count(gates[0])==1,'Unexpected Base content')
    start = gates[1].index('set_timed_relation_flag')
    extra = gates[1][start:-1].strip()
    need(re.sub(r'\s+', '', extra) ==
         'set_timed_relation_flag={flag=dpe_insultwho=fromdays=3}from={country_event={id=dpe_hw_duel.1}}',
         'Changed DPE duel')
    need(re.search(r'\bid\s*=\s*dpe_hw_duel\.1\b',masked(read(dpe,'events/dpe_honourbound_warrior.txt'))),
         'Missing duel event')
    i = actions.index(gates[0])+len(gates[0])-1
    out[BASE] = actions[:i]+'\t'+extra+'\n\t\t'+actions[i:]
    out[INSULT] = '# The DPE duel is included in the Base action in zzz_actions.txt.\n'

    # Use the stock eligibility, modifiers and weighting. DPE adds marriage
    # handling only; retain the shared unlock tooltip exactly once.
    perk = block(read(game,STOCK,55000),'ap_xeno_compatibility')
    dperk = check_one(read(dpe,XENO,2912),'ap_xeno_compatibility')
    old, new = block(perk,'on_enabled'), block(dperk,'on_enabled')
    need(re.sub(r'\s+','',old)=='on_enabled={custom_tooltip="allow_crossbreeding"}'
         and new.count('allow_crossbreeding')==1 and 'cc_interspecies_marriage' in new
         and 'cc_has_had_interspecies_marriage' in new, 'Changed ascension effect')
    need(all(x in perk for x in ['has_megacorp_dlc','refugee_attraction',
          'add_attunement_the_composer_of_strands','ethic_absolute_xenophile']),
         'Changed stock ascension')
    out[XENO] = perk.replace(old,new)+'\n'

    # 4.6.2 stock action.89 is a carrier_event registered on both callbacks,
    # just like the four DPE carrier_event destinations.
    stock = read(game,'common/on_actions/00_on_actions.txt')
    events = '\n'.join(masked(read(dpe,'events/'+f+'.txt')) for f in
                       ['cc_cleanup_colony_events','dpe_spiritualist_mission','dpe_royal_marriages_events'])
    for name,(length,transfer,loss) in HOOKS.items():
        path = 'common/on_actions/'+name+'.txt'
        s = read(dpe,path,length)
        for suffix,target in [('transfer',transfer),('ownerless',loss)]:
            if not target:
                continue
            before,after = 'on_planet_'+suffix,'on_colony_'+suffix
            hook = block(s,before)
            need(re.sub(r'\s+','',masked(hook)) == before+'={events={'+target+'}}'
                 and after not in masked(s) and 'action.89' in block(stock,after)
                 and before not in masked(stock), 'Unexpected callback '+path)
            need(len(re.findall(r'\bcarrier_event\s*=\s*\{\s*id\s*=\s*'+re.escape(target)+r'\b',events))==1,
                 'Missing or changed event '+target)
            s = s.replace(hook,hook.replace(before,after,1))
        out[path] = s
    path = 'common/on_actions/cc_events_on_actions.txt'
    actions = fix_purge(game,dpe,stock,out[path])
    actions,officer,tail = fix_officer(game,dpe,stock,actions)
    out[path] = actions
    out['events/dpe_defecting_leaders.txt'] = fix_classes(game,dpe)
    out['events/dpe_leader_events_overwrite.txt'] = tail
    out['events/sihai_dpe_bridge80.txt'] = 'namespace = sihaidpe80\n\n'+PURGE+'\n'+officer
    # This profile has no Divided Loyalties faction types.
    path = 'common/scripted_triggers/cc_misc_scripted_triggers.txt'
    misc = read(dpe,path,304)
    for faction in ('crusader','shepherd'):
        misc,n = re.subn(r'(?m)^[ \t]*is_pop_faction_type = '+faction+r'[ \t]+# Divided Loyalties$', '', misc)
        need(n==1, 'DPE faction options changed')
    need('is_pop_faction_type = traditionalist' in misc, 'DPE faction fallback missing')
    out[path] = misc

    # 4.6 country_has_habitability_and_housing requires an advance flag
    # DPE never sets. Keep the stock eligibility test and check the same
    # planet thresholds in both any_relation and random_relation.
    stock_refugees = read(game,'common/scripted_triggers/01_scripted_triggers_refugees.txt')
    for key in ('has_any_habitability','planet_has_habitability_and_housing'):
        need(key+' = {' in stock_refugees, 'Missing stock refugee filter: '+key)
    for leaf,size in [('cc_events_scripted_effects',41714), ('cc_thought_police_effect',12194)]:
        path = 'common/scripted_effects/'+leaf+'.txt'
        body = read(dpe,path,size)
        for tier,threshold in [('decent','0.5'), ('some','0.2'), ('any',None)]:
            for housing in (True,False):
                if not threshold and not housing:
                    continue
                target = 'has_'+tier+'_habitability'+('_and_housing' if housing else '')+' = yes'
                need(masked(body).count(target)==2, 'Changed DPE refugee filter: '+target)
                params = ('HABITABILITY = '+threshold if threshold else '')+(' HOUSING = 100' if housing else '')
                body = body.replace(target, 'has_any_habitability = yes any_owned_planet = { '
                                   'planet_has_habitability_and_housing = { '+params+' } }')
        out[path] = body
    fix_ruler_species(dpe,out)
    fix_drills(game,dpe,out)
    fix_mission(game,dpe,out)
    prune_optional_politics(game,dpe,out)
    for filename,script in out.items():
        need('\ufeff' not in script,'Script BOM: '+filename)
        depth = 0
        for char in masked(script):
            depth += (char=='{')-(char=='}')
            need(depth >= 0,'Unexpected closing brace: '+filename)
        need(not depth,'Unclosed block: '+filename)
    return out


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('game',type=Path)
    p.add_argument('workshop',type=Path)
    p.add_argument('--out',type=Path,help='New private staging directory outside sources and repository')
    args = p.parse_args()
    game, ws = args.game.resolve(strict=True), args.workshop.resolve(strict=True)
    files = prepare(game,ws)
    print('Checked insult, ascension, five colony callbacks, purge receipt and leader selectors.')
    print('Checked fleet exercise targets, three conversion loops and optional politics references.')
    print('Purge receipt can be later or absent. Stock and DPE officer draws are separate. No engine test.')
    if not args.out:
        return
    dest = args.out.parent.resolve(strict=True) / args.out.name
    need(args.out.name not in ('','.','..') and not dest.is_symlink() and not dest.exists()
         and not any(dest.is_relative_to(root) for root in (game,ws,Path(__file__).resolve().parents[1])),
         'Expected a new, private output directory outside the source trees')
    dest.mkdir()
    mod = dest/'mod'
    package = mod/'sihai_dpe46'
    for path,s in files.items():
        f = package/path
        f.parent.mkdir(parents=True,exist_ok=True)
        with f.open('x',encoding='utf-8',newline='\n') as stream:
            stream.write(s)
    desc = 'name="Sihai DPE + Base (private experimental overlay)"\nversion="0.1"\nsupported_version="4.6.2"\n'
    (package/'descriptor.mod').write_text(desc,encoding='utf-8')
    (mod/'sihai_dpe46.mod').write_text(desc+'path="mod/sihai_dpe46"\n',encoding='utf-8')
    print('Staged privately. Never redistribute. Regenerate after updates. No files installed.')


if __name__=='__main__':
    try:
        main()
    except (ValueError,OSError) as e:
        raise SystemExit(str(e))
