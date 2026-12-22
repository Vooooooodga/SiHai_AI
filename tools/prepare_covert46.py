"""Local-only overlay for installed EED/CCO. No download, deployment or redistribution."""
import argparse
import json
from pathlib import Path
import re
from check_espionage_stack import STRATEGIES, OPS, POLICIES, menu, price, rows, top
from check_espionage_stack import read as inventory
from prepare_dpe46 import block, masked, need, read, subscription

# Keep all eligibility, upkeep, targets, stages, consequences and callbacks.
def equalize(s):
    defs = dict(top(masked(s)))
    ai, = [k for k in defs if k.endswith('_ai')]
    need(len(defs)==2 and ai[:-3] in defs, 'Expected one separate pair')
    player = price(defs[ai[:-3]])
    old = price(defs[ai])
    need(player and old and all(a>b for a,b in zip(player,old)), 'Recheck AI costs')
    src = new = block(s,ai)
    for prefix,value in zip((r'\bcost\s*=\s*\{\s*influence',r'\bspy_power_cost'),player):
        match, = re.finditer(prefix+r'\s*=\s*(\d+)\b(?!\.)', masked(new))
        new = new[:match.start(1)]+str(value)+new[match.end(1):]
    out = s.replace(src,new,1)
    need(price(dict(top(masked(out)))[ai])==player, 'Price check failed')
    return out


def join_subject_actions(game,b,c,files):
    # One local copy of the Base file, including the insult fix if requested.
    # Move CCO callbacks into the five blocks and suppress its three sources.
    from prepare_dpe46 import BASE
    folder='common/diplomatic_actions/'
    base=files.get(BASE) or read(b,BASE,191856)
    stock=read(game,folder+'00_actions.txt')
    names=set()
    for stem,size in [('fractured_chains_support',7539),('fractured_chains',2620),
                      ('shifting_allegiance',5051)]:
        path=folder+'zzz_cco_'+stem+'_actions.txt'
        raw=read(c,path,size)
        for name,_ in top(masked(raw)):
            need(name.startswith('action_') and name not in names,'Unexpected CCO key')
            names.add(name)
            old=block(base,name)
            replacement=block(raw,name)
            removed=old
            if name=='action_support_independence':
                # Preserve the two Base-specific exclusions exactly once.
                first=old.index('custom_tooltip = {',old.index('civic_inwards_perfection'))
                last=old.rindex('custom_tooltip = {',0,old.index('requires_actor_not_khan'))
                extra=old[first:last]
                need(extra.count('custom_tooltip')==2 and 'civic_closed_collective' in extra
                     and 'civic_closed_network' in extra and 'civic_closed_' not in replacement,
                     'Changed support requirements')
                removed=old[:first]+old[last:]
                i=replacement.rindex('custom_tooltip = {',0,replacement.index('requires_actor_not_khan'))
                replacement=replacement[:i]+extra+replacement[i:]
            need(removed.split()==block(stock,name).split(),'Base/stock divergence: '+name)
            base=base.replace(old,replacement,1)
        files[path]='# Handled by Sihai local copy of zzz_actions.txt.\n'
    need(len(names)==5 and len(list(top(masked(base))))==72,'Unexpected action inventory')
    files[BASE]=base


def protect_subjects(files):
    # Reuse 4.6.2's existing autonomy and two-way defensive pact instead
    # of reviving 2.4 subjects or changing an agreement by force. The AI
    # weight must see both actual parties or the preference is ineligible.
    key='common/agreement_presets/01_agreement_presets_ai_vassal.txt'
    original=files[key]
    preset=block(original,'preset_vassal_nice_01')
    data=block(preset,'term_data')
    for term in ('basic','advanced','research'):
        need('key = resource_subsidies_'+term+' value = 0 }' in data,'Missing zero tariff')
    for term in ('subject_can_do_diplomacy','subject_can_expand',
                 'joins_overlord_wars_defensive','joins_subject_wars_defensive'):
        need('value = '+term in data,'Review fair protection terms')
    old=block(preset,'overlord_weight')
    need(' '.join(masked(old).split())=='overlord_weight = { base = 75 }','Review overlord weight')
    extra="""
        modifier = {
            add = 110
            exists = from
            sh_subject78_review = yes
            from = {
                sh_028_active = yes
                has_overlord = prev
                has_communications = prev
                has_loyalty < 0
                has_monthly_loyalty < 0
                is_at_war = no
            }
            OR = {
                is_pacifist = yes
                is_egalitarian = yes
                is_xenophile = yes
                AND = {
                    is_authoritarian = yes
                    is_neighbor_of = from
                    OR = {
                        AND = { has_authority = auth_imperial has_valid_civic = civic_feudal_realm }
                        AND = {
                            OR = { has_authority = auth_imperial has_authority = auth_oligarchic }
                            has_valid_civic = civic_aristocratic_elite
                        }
                    }
                }
                AND = {
                    has_valid_civic = civic_diplomatic_corps
                    has_country_flag = sh_aim31_exchange
                }
                AND = {
                    is_militarist = yes
                    is_neighbor_of = from
                    has_country_flag = sh_subject78_alert
                    any_agreement = {
                        has_agreement_flag = sh_subject78_report
                        owner = { is_same_value = prevprev }
                        target = { is_same_value = from }
                        sh_subject78_defence = yes
                    }
                }
            }
        }
"""
    patched=preset.replace(old,old[:-1]+extra+'    }',1)
    updated=original.replace(preset,patched,1)
    need(updated!=original and block(patched,'term_data')==data
         and block(patched,'subject_weight')==block(preset,'subject_weight'),'Changed subject terms')
    files[key]=updated


def stellar_profile(game, ws, files):
    from merge_stellar79 import merge_zones
    stellar=subscription(ws,'3610149307','0.21.8','v4.6.2')
    merge_zones(game,ws,files)
    protect_subjects(files)
    # Do not infer weakness from the hidden treasury of a player or partner.
    # Keep the caller and the original recovery of old pending markers.
    aid='common/scripted_effects/111_stellarai_aid_effects.txt'
    source=read(stellar,aid,8319)
    run=block(source,'stellarai_run_monthly_aid')
    need('stellarai_aid_resource' in run and 'stellarai_reset_recovered_aid_episodes' in source,
         'Review aid entry points')
    files[aid]=source.replace(run,'stellarai_run_monthly_aid = { } # No exact-stock top-up in this profile.',1)
    path='common/scripted_triggers/stellarai_strategy_triggers.txt'
    original=read(stellar,path,15352)
    known=block(original,'^stellarai_knows_fleet_strength')
    ally=block(original,'stellarai_ally_of_size')
    need(' '.join(masked(known).split())==
         'stellarai_knows_fleet_strength = { OR = { has_intel = { who = $OTHER$ intel = relative_fleet } has_stale_intel = { who = $OTHER$ intel = relative_fleet } } }'
         and ally.count('relative_power =')==1,'Review fleet evidence')
    current='stellarai_knows_fleet_strength = { has_intel = { who = $OTHER$ intel = relative_fleet } }'
    visible=ally.replace('relative_power =','root = { has_communications = prev has_intel = { who = prev intel = relative_fleet } }\n relative_power =')
    files[path]=original.replace(known,current,1).replace(ally,visible,1)
    # Keep the combined authors' operation lists and their existing war
    # multiplier. Take only the two intel criteria and final ally exclusion.
    key=STRATEGIES+'/00_base_strategies.txt'
    standard=read(stellar,key,4185)
    incoming=block(block(standard,'default_empire'),'network_weight')
    extras=[x for k,x in top(masked(incoming).split('{',1)[1][:-1])
            if k=='modifier' and ('has_intel_level' in x or 'is_in_federation_with' in x)]
    need([' '.join(x.split()) for x in extras]==[
         'owner = { NOT = { has_intel_level = { who = root.target category = '+category+' level = 1 } } } weight = 5'
         for category in ('military','technology')]+['owner = { is_in_federation_with = root.target } factor = 0'],
         'Review Stellar network scoring')
    before=files[key]
    network=block(block(before,'default_empire'),'network_weight')
    need(network.count('is_at_war_with')==1 and 'has_intel_level' not in network
         and 'is_in_federation_with' not in network,'Network already merged')
    extra=''.join('\t\tmodifier = { '+' '.join(x.split())+' }\n' for x in extras)
    after=before.replace(network,network[:-1].rstrip()+'\n'+extra+'\t}',1)
    need(list(menu(top(masked(before))))==list(menu(top(masked(after)))),'Changed operation list')
    files[key]=after
    # Sihai removes the vanilla difficulty ladder. Keep the paired cost and
    # capacity permit, normalized to the Ensign calculation for every level.
    for folder,size,changes in [
            ('fleet',12893,{f'difficulty_{level}_{kind}_mult':(value,'1')
                for kind,values in [('capacity',['1.25','1.5','1.75','2']),('upkeep',['0.9','0.8','0.7','0.6'])]
                for level,value in enumerate(values,3)}),
            ('diplomacy',3181,{'we_can_win_opinion':('-75','-10'),
                               'we_can_win_reach_opinion':('-75','-10'),
                               'we_can_win_overwhelming_opinion':('-150','-20'),
                               'not_to_be_provoked_opinion':('150','15'),
                               'not_to_be_provoked_pathetic_opinion':('150','15')})]:
        path='common/scripted_variables/stellarai_vars_'+folder+'.txt'
        s=read(stellar,path,size)
        for var,(old,new) in changes.items():
            expr=r'(?m)^(@stellarai_'+var+r'[ \t]*=[ \t]*)'+re.escape(old)+r'[ \t]*(?:#.*)?$'
            s,n=re.subn(expr,lambda m:m[1]+new+' # Sihai local profile',s)
            need(n==1,'Review Stellar parameter '+var)
        files[path]=s


def prepare(game, ws, with_dpe=False, stellar=False, dpe_fix=False):
    need(not dpe_fix or with_dpe,'DPE Bug Fix requires DPE')
    meta = json.loads(read(game,'launcher-settings.json'))
    need(meta.get('gameId')=='stellaris' and meta.get('rawVersion')=='v4.6.2'
         and '(9281)' in meta.get('version',''), 'Expected Stellaris 4.6.2 (9281)')
    b=subscription(ws,'2994821528','4.6.*','v4.6.*')
    e=subscription(ws,'2574175110','4.6','v4.6.*')
    c=subscription(ws,'3496262792','1.11.0','v4.6.*')
    p=subscription(ws,'3571310683','1.4.0','v4.5.*')
    need('1.5.0' in read(p,'README.md'), 'Expected October strategy update')
    files={}
    merged={f:{} for f in (OPS,STRATEGIES,POLICIES)}
    for root in [game,b,e,c,p,Path(__file__).resolve().parents[1]/'mod/sihai',
                 Path(__file__).resolve().parents[1]/'integrations/espionage/mod/sihai_espionage']:
        for f in merged:
            merged[f].update(inventory(root,f))
    ops={k for k,_ in rows(merged[OPS])}
    need('operation_awaken_worm' not in ops and 'operation_consume_star' in ops,
         'Review worm action before removal')
    for name,defs in inventory(c,OPS).items():
        if name=='cco_corporate_purge_operations.txt':
            need(not merged[OPS][name], 'Branch Shutdown overlay changed')
            continue
        need(merged[OPS][name]==defs,'Other source provided CCO action')
        key=OPS+'/'+name
        files[key]=equalize(read(c,key))
    need(len(files)==11,'Unexpected operation count')
    # Inspect the final pair prices, including replacements for AI variants.
    active = dict(merged[OPS])
    for key, data in files.items():
        active[Path(key).name] = list(top(masked(data)))
    costs = dict(rows(active))
    for suffix, needed in (('gather_information',10),('steal_technology',40),
            ('sabotage_starbase',45),('industrial_sabotage',50),
            ('infiltrate_fleet_command_ai',50),('discredit_envoy_ai',50)):
        value = price(costs.get('operation_'+suffix,''))
        need(value and value[1]==needed and value[0]<=300, 'Review operation price: '+suffix)

    for source,name,size,count in [(p,'00_base_strategies',16677,2),(e,'00_war_strategies',5104,2),
                                   (e,'01_federation_members',10521,1)]:
        key=STRATEGIES+'/'+name+'.txt'
        s=read(source,key,size)
        # Remove only the unresolved ID, never the neighbouring valid operation.
        pattern=r'\boperation_awaken_worm\s*=\s*\{\s*operation_policy\s*=\s*(?:spy_policy_awaken_worm|fix_chance_10)\s*target_value\s*=\s*\{\s*min\s*=\s*10\s*\}\s*\}'
        hits=list(re.finditer(pattern,masked(s)))
        need(len(hits)==count,'Unexpected worm entries')
        for m in reversed(hits):
            s=s[:m.start()]+s[m.end():]
        if name=='01_federation_members':
            a=block(s,'agro_federation_empire')
            pattern=r'\boperation_industrial_sabotage\s*=\s*\{\s*operation_policy\s*=\s*war_or_rival\s*target_value\s*=\s*\{\s*min\s*=\s*10\s*\}\s*\}'
            first,last=re.finditer(pattern,masked(a))
            need(not masked(a[first.end():last.start()]).strip(),'Nonconsecutive entries')
            s=s.replace(a,a[:last.start()]+a[last.end():],1)
        files[key]=s
        merged[STRATEGIES][name+'.txt']=list(top(masked(s)))
    selection=list(menu(rows(merged[STRATEGIES])))
    need(len({(k,a) for k,a,_ in selection})==len(selection), 'Duplicate strategy action')
    need(not {a for _,a,_ in selection}-ops, 'Missing operation')
    need(not {pol for _,_,pol in selection}-{k for k,_ in rows(merged[POLICIES])},'Missing policy')
    need(len({a for k,a,_ in selection if k=='agro_empire' and a.endswith('_ai')})==11,
         'Review changed CCO integration')
    if with_dpe:
        if dpe_fix:
            from prepare_dpefix80 import prepare as political
        else:
            from prepare_dpe46 import prepare as political
        files.update(political(game,ws))
    join_subject_actions(game,b,c,files)
    if stellar:
        stellar_profile(game,ws,files)
        from prepare_eed80 import prepare as eed
        from prepare_base80 import prepare as base
        for extra in (eed(game,ws),base(game,ws)):
            need(not files.keys() & extra.keys(),'Ambiguous overlay')
            files.update(extra)
    for name,s in files.items():
        depth=0
        for char in masked(s):
            depth+=(char=='{')-(char=='}')
            need(depth>=0,name)
        need(not depth,name)
    return files


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('game',type=Path)
    parser.add_argument('workshop',type=Path)
    parser.add_argument('--out',type=Path)
    parser.add_argument('--with-dpe',action='store_true',help='Include DPE fixes in the same local overlay')
    parser.add_argument('--stellar',action='store_true',help='Merge Stellar AI with Base, reduce military opinion swings and align difficulty')
    args=parser.parse_args()
    game,ws=(p.resolve(strict=True) for p in (args.game,args.workshop))
    files=prepare(game,ws,args.with_dpe,args.stellar)
    print('Checked 11 paired influence/infiltration prices, 5 stale entries and one duplicate.')
    print('Merged five subject actions. Includes DPE:',args.with_dpe)
    if not args.out:
        return
    dest=args.out.parent.resolve(strict=True)/args.out.name
    need(not dest.exists() and not dest.is_symlink() and not any(dest.is_relative_to(p)
         for p in [game,ws,Path(__file__).resolve().parents[1]]),'Expected new private directory')
    dest.mkdir()
    pkg=dest/'mod/sihai_cost46'
    desc='name="Sihai EED + CCO (private parity)"\nversion="0.80.10"\nsupported_version="4.6.2"\n'
    if args.stellar:
        desc=desc.replace('private parity','private parity + Stellar')
    if args.with_dpe:
        desc=desc.replace('private parity','private parity + DPE')
    for name,s in files.items():
        f=pkg/name
        f.parent.mkdir(parents=True,exist_ok=True)
        with f.open('x',encoding='utf-8',newline='\n') as w:
            w.write(s)
        need(read(pkg,name)==s,"Readback mismatch: "+name)
    (pkg/'descriptor.mod').write_text(desc,encoding='utf-8')
    (pkg.parent/'sihai_cost46.mod').write_text(desc+'path="mod/sihai_cost46"\n',encoding='utf-8')
    print('Private overlay only. Do not distribute. No game run or deployment.')


if __name__=='__main__':
    main()
