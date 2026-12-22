"""Static local patch for FunEFork 2.0 within Sihai's curated 4.6.2 stack.

Call prepare(game,ws,existing), then existing.update(delta). Generated scripts
contain private local copies of installed content and must not be distributed.
No installation, output files, playset edits, or save access.
"""
from pathlib import Path
import json
import re

from prepare_dpe46 import BASE, block, compact, masked, need, read, subscription
from check_espionage_stack import top

PRE='common/agreement_presets/'
TERMS='common/agreement_terms/00_agreement_terms.txt'
VALUES='common/agreement_term_values/00_agreement_term_values.txt'
LOCK='common/agreement_term_values/zzz_cco_shifting_allegiance_agreement_term_values.txt'
DPE='common/scripted_triggers/cc_misc_scripted_triggers.txt'
COMPAT='common/scripted_triggers/!!_vear_compat_triggers.txt'
DIPLO='common/diplomatic_actions/zzz_veru_actions.txt'
SKIP='# Consolidated into the local Sihai overlay.\n'


def names(s):
    return [k for k,_ in top(masked(s)) if k]


def clauses(game,fork,cco,out):
    # The fork splits the five grouped taxes. Do not restore the grouped
    # UI or allow both tax schemes to levy the same stockpile.
    for path,size,vanilla,extras in [
        (TERMS,2158,1717,['subject_ideology','doctrinal_proxy_conditions']),
        (VALUES,82218,40220,['subject_ideological_ban','subject_unified_ideology',
                             'subject_ideological_freedom','modifiers_doctrinal_proxy'])]:
        current=read(fork,path,size)
        stock=read(game,path,vanilla)
        for name in extras:
            need(name not in names(current),'New Fork term: '+name)
            current+='\n'+block(stock,name)+'\n'
        out[path]=current
    # CCO adds two live-agreement locks. Keep its guards, all fork vetoes
    # and the 4.6 ban on integrating a subsidiary, absent from the fork.
    tag='subject_can_be_integrated'
    original=block(stock,tag)
    locks=read(cco,LOCK,2984)
    need(names(locks)==[tag],'CCO file changed')
    additional=block(locks,tag)
    start=additional.index('# A Fractured Chains lock')
    end=additional.rindex('\n\t}')
    extra=additional[start:end]
    need(compact(additional[:start]+additional[end:])==compact(original)
         and extra.count('custom_tooltip = {')==2
         and all('cco_'+k+'_integration_locked' in extra for k in ('fc','sa')),
         'CCO integration prerequisites changed')
    old=block(current,tag)
    possible=block(old,'possible')
    stock_checks=block(original,'possible')
    for key,body in top(masked(stock_checks)[masked(stock_checks).index('{')+1:-1]):
        if key!='custom_tooltip':continue
        if compact(body) not in compact(possible):
            need('not_allowed_for_subsidiary' in body,'Unknown 4.6 integration restriction')
            extra+='\n\t\tcustom_tooltip = {'+body+'}'
    updated=possible[:-1]+'\t'+extra+'\n\t}'
    out[VALUES]=current.replace(old,old.replace(possible,updated,1),1)
    out[LOCK]=SKIP


def tax_groups(stock,fork):
    # Prove that the resource basket before and after each split is
    # identical. Percentages come from the selected 4.6.2 preset.
    groups={}
    for text,collect in ((fork,False),(stock,True)):
        for name in names(text):
            if not name.startswith('resource_subsidies_'):continue
            resources=block(block(text,name),'resources').split('{',1)[1].split('}')[0].split()
            if not collect:
                for resource in resources:
                    need(resource not in groups,'Two fork taxes on '+resource)
                    groups[resource]=name
            else:
                converted=list(dict.fromkeys(groups[r] for r in resources))
                need(set(resources)=={r for r,n in groups.items() if n in converted},'Tax scope changed')
                yield name,converted


def presets(game,base,fork,existing,out):
    tax=dict(tax_groups(read(game,VALUES),out[VALUES]))
    need(len(tax)==5,'Recheck grouped taxes')
    sources={}
    for p in sorted((fork/PRE).glob('zz*veru*presets*.txt')):
        path=PRE+p.name
        s=read(fork,path)
        for name in names(s):
            need(name not in sources,'Duplicate fork preset '+name)
            sources[name]=path
    row=re.compile(r'\{\s*key\s*=\s*(resource_subsidies_\w+)\s*value\s*=\s*(-?[0-9.]+)\s*\}')
    def translate(m):
        return '\n\t\t\t'.join('{ key = '+key+' value = '+m[2]+' }' for key in tax[m[1]])
    handled=base_handled=0
    for p in sorted((game/PRE).glob('*.txt')):
        path=PRE+p.name
        base_override=(base/path).is_file()
        raw=existing.get(path,read(base if base_override else game,path))
        merged=raw
        for name in names(raw):
            old=block(raw,name)
            data=block(old,'term_data')
            result=row.sub(translate,data)
            need(not re.search(r'\bresource_subsidies_(?:basic|advanced|research|strategic|unity)\b',
                               masked(result)), 'Unconverted group in '+name)
            if name in sources:
                src=sources[name]
                donor=out.get(src,read(fork,src))
                fork_block=block(donor,name)
                # Preserve every 4.6 restriction, hook, weight and discrete
                # right. Import only new fork-specific discrete dimensions.
                terms=block(block(fork_block,'term_data'),'discrete_terms')
                extra=re.findall(r'\{\s*key\s*=\s*subject_ver_\w+\s*value\s*=\s*\w+\s*\}',masked(terms))
                need(len(extra)==len(re.findall(r'key\s*=\s*subject_ver_',masked(terms))),
                     'Review custom agreement terms '+name)
                original=block(result,'discrete_terms')
                need('subject_ver_' not in original,'Already merged')
                if extra:
                    updated=original[:-1]+'\n\t\t\t'+'\n\t\t\t'.join(extra)+'\n\t\t}'
                    result=result.replace(original,updated,1)
                out[src]=donor.replace(fork_block,'',1)
                handled+=1
                base_handled+=int(base_override)
            merged=merged.replace(old,old.replace(data,result,1),1)
        if merged!=raw:out[path]=merged
    need((handled,base_handled)==(50,34),'Recheck stock/Base intersections')
    for src in set(sources.values()) & out.keys():
        if not names(out[src]):out[src]=SKIP


def validate(game,base,fork,existing,out):
    # A term key must map to its own family, not merely to a known
    # unrelated script object. Inspect the unchanged special presets too.
    terms=set(names(out[TERMS]))
    values={}
    for name,body in top(masked(out[VALUES])):
        term,=re.findall(r'(?m)^\s*term\s*=\s*(\w+)',body)
        need(name not in values and term in terms,'Invalid value '+name)
        values[name]=term
    roots=(game,base,fork)
    files={PRE+p.name:read(root,p) for root in roots for p in (root/PRE).glob('*.txt')}
    for layer in (existing,out):
        files.update((k,v) for k,v in layer.items() if k.startswith(PRE))
    seen=set()
    for path,source in files.items():
        for name,body in top(masked(source)):
            need(name not in seen,'Duplicate agreement preset '+name)
            seen.add(name)
            pairs=re.findall(r'\bkey\s*=\s*(\w+)\s+value\s*=\s*([\w.-]+)',body)
            need(len(pairs)==len(set(k for k,v in pairs))==len(re.findall(r'\bkey\s*=',body)),
                 'Review terms in '+name)
            for key,value in pairs:
                if key.startswith('resource_subsidies_'):
                    need(key in values and -0.75 <= float(value) <= 0.75,'Invalid tax '+key)
                else:
                    need(key in terms and values.get(value)==key,'Wrong term value '+name+' '+key+' '+value)
    need(len(seen)==71,'Unexpected active agreement presets')
    for path,s in out.items():
        depth=0
        for char in masked(s):
            depth+=(char=='{')-(char=='}')
            need(depth>=0,path)
        need(depth==0,path)


def prepare(game,ws,existing=None):
    game,ws=Path(game),Path(ws)
    existing={} if existing is None else existing
    info=json.loads(read(game,'launcher-settings.json'))
    need(info['rawVersion']=='v4.6.2' and '(9281)' in info['version'],'Expected 4.6.2 (9281)')
    fork=subscription(ws,'2183551683','2.0','v4.4.*')
    base=subscription(ws,'2994821528','4.6.*','v4.6.*')
    cco=subscription(ws,'3496262792','1.11.0','v4.6.*')
    dpe=existing.get(DPE,read(ws/'1227620643',DPE))
    compat=read(fork,COMPAT,807)
    name='is_imp_or_dict'
    old=block(compat,name)
    need(compact(old)==compact(block(dpe,name)), 'Changed DPE trigger')
    dupe='is_civstrife_sec_sit = { always = no }'
    need(compat.count(dupe)==2,'Changed fallback trigger')
    out={COMPAT:compat.replace(old,'',1).replace(dupe,'',1)}
    # Keep the 4.6+Base merged legality rules, AI and callback hooks. The
    # fork's 4.4 replacement would discard them, including current DLC tests.
    legacy=names(read(fork,DIPLO,15239))
    active=existing.get(BASE,read(base,BASE))
    need(len(legacy)==4 and all(names(active).count(k)==1 for k in legacy),'Review diplomacy')
    out[DIPLO]=SKIP
    clauses(game,fork,cco,out)
    presets(game,base,fork,existing,out)
    need("common/war_goals/00_war_goals.txt" not in existing, "Review combined war goals")
    joint80(game,fork,out)
    # Joint80 selected all seven Stellar goals over the corresponding
    # stock entries. Preserve the selected definitions, never double-load.
    st=subscription(ws,'3610149307','0.21.8','v4.6.2')
    winners=read(st,'common/war_goals/~stellarai_war_goals.txt')
    wanted={'wg_'+n for n in ('conquest','subjugation','tribute','humiliation',
                              'force_ideology','megacorp_subjugate','hostile_takeover')}
    need(len(names(winners))==7 and set(names(winners))==wanted,'Review Stellar war goals')
    path='common/war_goals/00_war_goals.txt'
    for name in sorted(wanted):
        out[path]=out[path].replace(block(out[path],name),'',1)
    need(not wanted.intersection(names(out[path])) and names(out[path]).count('wg_independence')==1,
         'Missing or duplicate combined war goals')
    validate(game,base,fork,existing,out)
    return out


def prune(source,key,condition,count):
    """Omit just the verified optional add-on branches, never entire events."""
    plain=masked(source)
    spans=[]
    for m in re.finditer(r'(?m)^[ \t]*'+key+r'[ \t]*=[ \t]*\{',plain):
        depth=1
        for end in range(m.end(),len(plain)):
            depth+=(plain[end]=='{')-(plain[end]=='}')
            if not depth:break
        need(not depth,'Unclosed '+key)
        if re.search(condition,plain[m.start():end+1]):
            spans.append((m.start(),end+1))
    need(len(spans)==count, f'Check {key} {condition}: {len(spans)} branches')
    for a,b in reversed(spans):
        source=source[:a]+source[b:]
    return source


def joint80(game,fork,out):
    # Joint80 loading failures on this specific collection. No Civil Wars,
    # Adoptive Dynasties, Ethics/Civics authority pack or Civil Strife.
    # Do not install fake ethics, factions, scripted triggers or events.
    old='planet_max_subject_holding_buildings_add'
    current='subject_holding_target_max_buildings_add'
    stock=read(game,VALUES)
    for i in range(5):
        key='subject_holdings_limit_'+str(i)
        for source,field in ((stock,current),(out[VALUES],old)):
            need(field+' = '+str(i) in block(block(source,key),'target_modifier'),
                 'Review holding capacity '+key)
    need(out[VALUES].count(old)==5,'Unknown legacy holding modifier')
    out[VALUES]=out[VALUES].replace(old,current)

    auth=r'auth_(?:bugged_)?(?:corporate_imperial|corporate_democratic|strict_democratic|direct_democratic|dict_democratic)\b'
    path='events/veru_events.txt'
    events=read(fork,path,53187)
    helper='effects/get_subjects_buffer_zone_effect'
    inline=read(fork,'common/inline_scripts/'+helper+'.txt',233)
    need('$NUM$' in inline and 'border_subject' in inline and
         re.findall(r'events/get_subjects_buffer_zone_effect NUM = (\d+)',events)==list(map(str,range(1,11))),
         'Review buffer-zone expansion')
    events=events.replace('events/get_subjects_buffer_zone_effect',helper)
    events=prune(events,'option',auth,10)
    events=prune(events,'option',r'events/pick_faction_option ETHIC = (socialism|capitalism)',2)
    events=prune(events,'if',r'get_ethics_check_soc_cap = yes',1)
    need(events.count('desc = veru.6400.desc\n')==1 and 'text = veru.6400.desc' in events,
         'Review conditional ruler descriptions')
    out[path]=events.replace('desc = veru.6400.desc\n','\n',1)
    path='common/scripted_loc/vear_scripted_loc.txt'
    out[path]=prune(read(fork,path,3088),'text',auth,7)
    path='events/veru_misc_events.txt'
    out[path]=prune(read(fork,path,42652),'success_text',r'is_pop_faction_type = (socialists|bankers)',2)

    path='common/scripted_effects/veru_scripted_effects.txt'
    s=read(fork,path,21720)
    s=prune(s,'ruler_has_faction_ethic',r'ETHIC = (socialism|capitalism)',24)
    s=s.replace(block(s,'get_ethics_check_soc_cap'),'')
    # Retain the author's own default heir handling, including its check
    # that an heir exists. Remove the optional integration as a whole.
    name='vear_install_leader_effect'
    donor=block(s,name)
    start=donor.index('if = {',donor.index('limit = { exists = heir }'))
    stop=donor.index('if = {',donor.index('id = veru_misc.4005'))
    branches=donor[start:stop]
    need('has_civil_wars_mod = yes' in branches and 'civheir.1000' in branches and
         'remove_adoptive_dynasties = yes' in branches,'Review heir handling')
    fallback=block(branches,'else')
    need('kill_leader' in fallback,'Unexpected author fallback')
    out[path]=s.replace(donor,donor[:start]+fallback.split('{',1)[1].rsplit('}',1)[0]+'}\n\t\t'+donor[stop:],1)
    optional='common/scripted_effects/!!_compat_veru_scripted_effects.txt'
    need(names(read(fork,optional,139))==['remove_adoptive_dynasties'],'Other optional effects present')
    out[optional]='# No Adoptive Dynasties in this collection.\n'
    path='common/scripted_triggers/veru_scripted_triggers.txt'
    s=read(fork,path,7579)
    out[path]=re.sub(r'(?m)^\s*has_valid_civic = civic_(slaving_despots|divine_order)\s*$','',s)

    path='common/decisions/verf_decisions.txt'
    s=read(fork,path,1325)
    s=prune(s,'NOT','is_civstrife_plan_sit',1)
    out[path]=prune(s,'NAND','is_civstrife_sec_sit',1)
    path='common/situations/vear_situations.txt'
    s=prune(read(fork,path,7425),'modifier','desc = ps_separatists',1)
    s,n=re.subn(r'(?m)^\s*auth_\w+_flag = \{ create_ps_country = \{ PS_AUTH = '+auth+r' \} \}\s*$','',s)
    need(n==7,'Review extended government flags')
    out[path]=s

    path=PRE+'zz_veru_presets.txt'
    s=prune(read(fork,path,31512),'modifier','has_ethic = ethic_capitalism',1)
    out[path]=re.sub(r'(?m)^[ \t]*is_(?:fanatic_)?capitalist = yes[ \t]*$','',s)

    # Option names and policy flags are distinct entries in 4.6.
    rules=read(game,'common/policies/00_policies.txt')
    policy=block(rules,'trade_policy')
    need(re.search(r'name\s*=\s*"trade_policy_default"[^"]*?policy_flags\s*=\s*\{\s*trade_conversion_default\s*\}',
                   policy), 'Review the default trade option')
    path='events/veru_misc_events.txt'
    need(out[path].count('has_policy_flag = trade_policy_default')==1,'Default trade check changed')
    out[path]=out[path].replace('has_policy_flag = trade_policy_default','has_policy_flag = trade_conversion_default')

    # Organic Zealots is absent. The author's own fallback is false, so
    # only its optional tooltip is unreachable. Preserve the adjacent vetoes.
    need(compact(block(out[COMPAT],'is_organic_zealots'))=='is_organic_zealots={always=no}',
         'Review Organic Zealots support')
    guard=r'custom_tooltip\s*=\s*\{\s*fail_text = not_allowed_for_organic_zealots\s*target = \{ is_organic_zealots = no \}\s*\}'
    out[VALUES],n=re.subn(guard,'',out[VALUES])
    need(n==1,'Review optional integration tooltip')

    # Keep the independence callbacks in exactly one active definition.
    # No generic relaxation of war goals or their eligibility.
    key='wg_independence'
    dst='common/war_goals/00_war_goals.txt'
    src='common/war_goals/zz_veru_overwrite_war_goals.txt'
    stock=read(game,dst,52390)
    legacy=read(fork,src,2734)
    before=block(stock,key)
    after=block(legacy,key)
    need(names(legacy)==[key] and after.count('on_action = on_becoming_independent')==2,
         'Unexpected independence changes')
    remaining=iter(masked(after).split())
    need(all(token in remaining for token in masked(before).split()),'Review Fork independence rules')
    out[dst]=stock.replace(before,after,1)
    out[src]=SKIP
