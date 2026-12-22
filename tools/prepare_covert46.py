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


def prepare(game, ws, with_dpe=False):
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
        from prepare_dpe46 import prepare as political
        files.update(political(game,ws))
    join_subject_actions(game,b,c,files)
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
    args=parser.parse_args()
    game,ws=(p.resolve(strict=True) for p in (args.game,args.workshop))
    files=prepare(game,ws,args.with_dpe)
    print('Checked 11 paired influence/infiltration prices, 5 stale entries and one duplicate.')
    print('Merged five subject actions. Includes DPE:',args.with_dpe)
    if not args.out:
        return
    dest=args.out.parent.resolve(strict=True)/args.out.name
    need(not dest.exists() and not dest.is_symlink() and not any(dest.is_relative_to(p)
         for p in [game,ws,Path(__file__).resolve().parents[1]]),'Expected new private directory')
    dest.mkdir()
    pkg=dest/'mod/sihai_cost46'
    desc='name="Sihai EED + CCO (private parity)"\nversion="0.78.0"\nsupported_version="4.6.2"\n'
    if args.with_dpe:
        desc=desc.replace('private parity','private parity + DPE')
    for name,s in files.items():
        f=pkg/name
        f.parent.mkdir(parents=True,exist_ok=True)
        with f.open('x',encoding='utf-8-sig',newline='\n') as w:
            w.write(s)
    (pkg/'descriptor.mod').write_text(desc,encoding='utf-8')
    (pkg.parent/'sihai_cost46.mod').write_text(desc+'path="mod/sihai_cost46"\n',encoding='utf-8')
    print('Private overlay only. Do not distribute. No game run or deployment.')


if __name__=='__main__':
    main()
