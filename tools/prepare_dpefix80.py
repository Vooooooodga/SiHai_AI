"""4.6.2 private overlay, in order: Base, DPE 4.4, Bug Fix 1.1.1, this overlay.

Always compose with the installed fix. Do not layer the DPE-only files on
top. No writes here. Inputs and generated third-party scripts stay local.
"""
import json
import re

from prepare_dpe46 import (BASE, INSULT, XENO, STOCK, PURGE, HOOKS, FLEET, MISSION,
                           PROJECT, FACTIONS, ELECTION, read, need, masked, compact,
                           block, check_one, subscription, event_header, fix_purge, officer_traits,
                           fix_ruler_species, INITIALIZER)

MISC = 'common/scripted_triggers/cc_misc_scripted_triggers.txt'
LEADERS = 'events/dpe_leader_events_overwrite.txt'
CC = 'common/on_actions/cc_events_on_actions.txt'
BRIDGE = 'events/sihai_dpe_bridge80.txt'


def check_upstream(game, fix):
    # Joint80's missing exercise, effect and optional references were
    # already fixed upstream. Keep its commander requirement and targets.
    project = check_one(read(fix,PROJECT,584),'special_project')
    fleet = read(fix,FLEET,5842)
    key = '"DPE_FLEET_MANEUVERS_1_PROJECT"'
    need('key = '+key in project and fleet.count('name = '+key)==2
         and 'count_owned_fleet' not in masked(fleet)
         and 'dpe_fleet.1011' not in masked(project)
         and 'requirements={leader=commander}' in compact(project), 'Review DPE maneuver project')
    stock = read(game,'events/diplomatic_events_2.txt',20506)
    for slot,kind,num in [('on_start','ship',1005),('on_progress_50','ship',1010),
                          ('on_success','ship',1025),('on_fail','country',1001)]:
        ident='diplomatic.'+str(num)
        need(compact(block(project,slot))==slot+'={'+kind+'_event={id='+ident+'}}',
             'Review DPE project '+slot)
        event_header(stock,kind,ident)
    mission = compact(read(fix,MISSION,91304))
    need('pop_group_transfer_ethic' not in mission
         and mission.count('pop_force_add_ethic={ethic=ethic_spiritualistpercentage=1}')==3
         and 'pop_force_add_ethic={ethic=ethic_$ETHIC$percentage=1}' in
         compact(read(game,'common/scripted_effects/first_contact_dlc_effects.txt')),
         'Review updated DPE pop conversion')
    need(not re.search(r'auth_(strict|direct|dict)_democratic',masked(read(fix,ELECTION,6941)))
         and not re.search(r'is_pop_faction_type\s*=\s*(bankers|socialists)\b',
                           masked(read(fix,FACTIONS,20253))), 'Review optional government or faction IDs')
    defect=masked(read(fix,'events/dpe_defecting_leaders.txt',45201))
    for name in ('official','commander','scientist'):
        need(len(re.findall(r'(?m)^\s*'+name+r'\s*=\s*\{',defect))==4,
             'Check upstream defection branches: '+name)
    refugees=masked(read(fix,'common/scripted_triggers/dpe_refugee_triggers_44.txt',6288))
    for leaf,size in [('cc_events_scripted_effects',42274),('cc_thought_police_effect',12970)]:
        effects=masked(read(fix,'common/scripted_effects/'+leaf+'.txt',size))
        uses=set(re.findall(r'\b(dpe_has_\w*habitability\w*)\s*=\s*yes',effects))
        need(uses and all(block(refugees,k) for k in uses), 'Missing refugee tests: '+leaf)


def officer(game,fix,stock,actions,out):
    # The fix still shadows vanilla leader.1. Route only DPE's draw through
    # our private ID, retaining upstream's military/commander + 720d guard.
    src=read(fix,LEADERS,4894)
    original=read(game,'events/leader_events_1.txt')
    event_header(original,'country','leader.1')
    need(not re.search(r'\bid\s*=\s*leader\.9[12]\b',masked(original)), 'Leader event collision')
    a,b,c=[event_header(src,'country','leader.'+i).start() for i in ('1','91','92')]
    need(a<b<c and compact(src[:a])=='namespace=leadernamespace=leader','Changed leader header')
    head=officer_traits(game,src[a:b]).replace('id = leader.1','id = sihaidpe80.1',1)
    event_header(head,'country','sihaidpe80.1')
    need('any_owned_leader={leader_class=commander}NOT={has_country_flag=recent_promising_officer}'
         in compact(head) and 'set_timed_country_flag={flag=recent_promising_officerdays=720}' in compact(head)
         and 'FROMFROM={OR={is_ship_class=shipclass_military}}' in compact(head),
         'Changed officer guard')
    gate=block(head,'trigger')
    head=head.replace(gate,gate.replace('{','''{
        exists = fromfrom
        exists = fromfrom.solar_system
        fromfrom = { any_controlled_ship = { has_hp > 0 } }''',1),1)
    for size in ('battleship','cruiser'):
        test='any_controlled_ship = { is_ship_size = '+size+' }'
        need(head.count(test)==1,'Review officer ship class')
        head=head.replace(test,test[:-1]+'has_hp > 0 }',1)
    tail='namespace = leader\n\n'+src[b:]
    option='name = dpe_leader.1.B\n'
    need(tail.count(option)==1 and 'event_target:ship = {' in tail, 'Officer option changed')
    out[LEADERS]=tail.replace(option,option+'''        trigger = {
            exists = event_target:officer
            exists = event_target:ship
            event_target:officer = { is_owned_by = root }
            event_target:ship = { is_owned_by = root }
        }
''',1)
    out[BRIDGE]='namespace = sihaidpe80\n\n'+PURGE+'\n'+head
    hook=block(actions,'on_fleet_destroyed_perp')
    new=re.sub(r'(?m)^(\s*8\s*=\s*)leader\.1\b',r'\g<1>sihaidpe80.1',hook)
    need(compact(new)=='on_fleet_destroyed_perp={random_events={8=sihaidpe80.1}}'
         and '2=leader.1' in compact(block(stock,'on_fleet_destroyed_perp')),
         'Changed officer draw')
    out[CC]=actions.replace(hook,new,1)


def guard_patent_colonies(fix, out):
    """A planet may be owned before a colony has a valid founding date."""
    political = 'events/cc_political_events.txt'
    need(political not in out, 'Review DPE political event provider')
    for rel, ident, count in ((INITIALIZER, 'dpe_init.1006', 1),
                              (political, 'cc_events_mod.57', 2)):
        text = out[rel] if rel == INITIALIZER else read(fix, rel)
        start = event_header(text, 'country', ident).start()
        end = masked(text).find('\n}', start)
        need(end > start, 'Missing DPE patent event boundary')
        event = text[start:end+2]
        code = masked(event)
        need(code.count('{') == code.count('}') and
             compact(code).count('is_capital=nocolony_age>25') == count and
             len(re.findall(r'\bcolony_age\b', code)) == count, 'Review DPE patent age gates')
        revised, n = re.subn(r'(?m)^([ \t]*)colony_age > 25[ \t]*$',
                             r'\1is_colony = yes\n\1is_under_colonization = no\n\1colony_age > 25', event)
        need(n == count and compact(revised).count(
            'is_capital=nois_colony=yesis_under_colonization=nocolony_age>25') == count,
            'DPE patent guards missing or misplaced')
        out[rel] = text[:start]+revised+text[end+2:]


def prepare(game,ws):
    info=json.loads(read(game,'launcher-settings.json'))
    need(info.get('rawVersion')=='v4.6.2' and '(9281)' in info['version']
         and info['gameId']=='stellaris','Expected Stellaris 4.6.2 (9281)')
    dpe=subscription(ws,'1227620643','4.4','v4.4.*')
    fix=subscription(ws,'3804350662','1.1.1','4.5.*')
    base=subscription(ws,'2994821528','4.6.*','v4.6.*')
    check_upstream(game,fix)
    out={}
    fix_ruler_species(dpe,out,fix)
    guard_patent_colonies(fix, out)
    # 1.1.1 restores the duel on ANY accepted insult. Never gate it on
    # Satisfying Insults or double-pay that technology's reward.
    actions=read(base,BASE,191856)
    insult=block(actions,'action_insult')
    accept=block(insult,'on_accept')
    revised=block(check_one(read(fix,INSULT,3701),'action_insult'),'on_accept')
    duel=block(revised,'hidden_effect')
    need(compact(duel)=='hidden_effect={set_timed_relation_flag={flag=dpe_insultwho=fromdays=3}'
         'from={country_event={id=dpe_hw_duel.1}}}'
         and compact(revised.replace(duel,'')).replace('years=5','days=1800')==compact(accept)
         and 'from_has_antagonistic_ethics' in insult and 'dpe_hw_duel' not in actions
         and insult.count(accept)==1 and compact(revised).endswith(compact(duel)+'}'),
         'Review insult callback')
    event_header(read(dpe,'events/dpe_honourbound_warrior.txt'),'country','dpe_hw_duel.1')
    out[BASE]=actions.replace(insult,insult.replace(accept,accept[:-1].rstrip()+'\n'+duel+'\n\t}',1),1)
    out[INSULT]='# DPE Bug Fix duel merged into Base action_insult.\n'
    perk=block(read(game,STOCK,55000),'ap_xeno_compatibility')
    marriage=block(check_one(read(fix,XENO,2979),'ap_xeno_compatibility'),'on_enabled')
    old=block(perk,'on_enabled')
    need('ethic_absolute_xenophile' in perk and 'has_megacorp_dlc' in perk
         and 'cc_interspecies_marriage' in marriage and marriage.count('allow_crossbreeding')==1
         and re.sub(r'\s+','',old)=='on_enabled={custom_tooltip="allow_crossbreeding"}',
         'Review Xeno-Compatibility')
    out[XENO]=perk.replace(old,marriage,1)+'\n'
    stock=read(game,'common/on_actions/00_on_actions.txt')
    events=read(dpe,'events/cc_cleanup_colony_events.txt')+'\n'+read(fix,MISSION)+'\n'+read(fix,'events/dpe_royal_marriages_events.txt')
    for name,(length,transfer,loss) in HOOKS.items():
        path='common/on_actions/'+name+'.txt'
        source=fix if path==CC else dpe
        need(source==fix or not (fix/path).exists(), 'New Bug Fix callback: '+path)
        text=read(source,path,length)
        for suffix,target in [('transfer',transfer),('ownerless',loss)]:
            if not target:
                continue
            before,after='on_planet_'+suffix,'on_colony_'+suffix
            hook=block(text,before)
            need(compact(hook)==before+'={events={'+target+'}}' and after not in masked(text)
                 and 'action.89' in block(stock,after) and before not in masked(stock),
                 'Changed DPE hook '+before)
            event_header(events,'carrier',target)
            text=text.replace(hook,hook.replace(before,after,1),1)
        out[path]=text
    officer(game,fix,stock,fix_purge(game,dpe,stock,out[CC]),out)
    # Supply the effective trigger to the VEAR compatibility merger.
    misc=read(fix,MISC,190)
    need(compact(block(misc,'is_spiritualist_faction'))==
         'is_spiritualist_faction={OR={is_pop_faction_type=traditionalist}}'
         and compact(block(misc,'is_imp_or_dict'))==compact(block(read(dpe,MISC),'is_imp_or_dict')),
         'Review shared faction filters')
    out[MISC]=misc
    # Delayed colony events (notably .923 after 1800 days) must still
    # belong to the original owner. A missing owner cancels the event.
    rel='events/cc_colony_events.txt'
    colonies=out[rel] if rel in out else read(fix,rel)
    same_owner='trigger = { is_owned_by = event_target:cc_owner }'
    need(masked(colonies).count(same_owner)==colonies.count(same_owner)==29,
         'Review DPE delayed ownership tests')
    out[rel]=colonies.replace(same_owner,
        'trigger = { exists = event_target:cc_owner is_owned_by = event_target:cc_owner }')
    for name,text in out.items():
        depth=0
        for c in masked(text):
            depth+=(c=='{')-(c=='}')
            need(depth>=0,'Unexpected } in '+name)
        need(not depth,'Unclosed block in '+name)
    return out
