"""Inspect installed overlays; optionally stage two narrow AI automation guards.

Python 3.9+. Never deploy. Output incorporates private game files; regenerate
after an update, do not publish it or combine with full Ariphaos. Input order:
Stellaris root, Steam workshop/content/281990, --out NEW_PRIVATE_DIR (optional).
"""
import argparse
from collections import Counter
import json
from pathlib import Path
import re
from prepare_dpe46 import block, masked, need, read, subscription

ROOT = Path(__file__).resolve().parents[1]
OTHERS = {'Base':'2994821528','EED':'2574175110','CCO':'3496262792',
          'EED+CCO':'3571310683','StarNet':'1712760331'}
FOCUS = {'common/game_rules', 'common/ai_espionage/operations',
         'common/ai_espionage/spynetworks', 'common/buildings',
         'common/ai_budget', 'common/war_goals', 'common/scripted_triggers',
         'common/scripted_effects', 'common/diplomatic_actions','common/policies',
         'common/colony_automation','common/resolutions','common/ascension_perks',
         'common/traditions', 'common/colony_types'}
B = re.compile(r'(?:\b([\w.]+)\s*=\s*)?\{|\}')


def paths(root):
    return {p.relative_to(root).as_posix() for area in ('common','events')
            for p in (root/area).rglob('*.txt') if p.is_file()}


def keys(root, path):
    # Count named outer blocks, not repeated container keys. Event IDs must
    # be first-level properties. Only the named rule folders above are audited.
    area=path.rsplit('/',1)[0]
    if area not in FOCUS and area!='events':
        return set()
    try:
        s=masked(read(root,path))
    except UnicodeDecodeError:
        # A legacy event file has non-UTF8 comments. Inspect ASCII keys only;
        # never use this fallback to construct an output file.
        need(path=='events/leviathans_events_1.txt', 'Check script encoding: '+path)
        s=masked((root/path).read_bytes().decode('latin-1'))
        print('ASCII identifiers in legacy file:',path)
    depth=0
    result=set()
    for token in B.finditer(s):
        if token[0]=='}':
            depth-=1
            need(depth>=0, 'Unexpected closing brace: '+path)
            if not depth and key:
                if area=='events':
                    if key=='event' or key.endswith('_event'):
                        ident=re.match(r'\s*id\s*=\s*([\w.]+)',s[start:token.start()])
                        if ident:
                            result.add((area,ident[1]))
                elif key!='inline_script':
                    result.add((area,key))
        else:
            if not depth:
                key,start=token[1],token.end()
            depth+=1
    need(not depth,'Missing brace: '+path)
    return result


def inventory(root, paths):
    result=set()
    for path in sorted(paths):
        try:
            result.update(keys(root,path))
        except (UnicodeError,ValueError) as e:
            print('Not counted:',path,type(e).__name__)
    return result


def audit(game,ws,patch):
    print('Static paths in common/events; selected named rules and first-field event IDs.')
    pp=paths(patch)
    gp=paths(game)
    replaced=inventory(game,pp & gp)
    kept=inventory(game,gp-pp)
    gk=replaced|kept
    pk=inventory(patch,pp)
    missing=replaced-pk-kept
    print('Ariphaos files',len(pp),'same path as game',len(pp & gp),
          'shared keys',len(gk & pk))
    print('Keys at risk if patch files replace stock files (not a load test):',len(missing))
    for area,n in sorted(Counter(k[0] for k in missing).items()):
        print(area,n,sorted(k for scope,k in missing if scope==area)[:5])
    peers={'Sihai':ROOT/'mod/sihai',
           'Sihai-espionage':ROOT/'integrations/espionage/mod/sihai_espionage',
           'Sihai-council':ROOT/'integrations/council/mod/sihai_council'}
    for name,ident in OTHERS.items():
        p=ws/ident
        if not (p/'descriptor.mod').is_file():
            print(name,'missing descriptor')
            continue
        desc=read(p,'descriptor.mod')
        need(not p.is_symlink() and re.search(r'(?m)^\s*remote_file_id\s*=\s*"'+ident+'"',desc),
             'Check workshop subscription '+ident)
        print(name,ident,re.findall(r'(?m)^\s*(?:supported_version|version)\s*=\s*"([\w.*]+)"',desc))
        peers[name]=p
    for name,p in peers.items():
        op=paths(p)
        overlap=inventory(p,op) & pk
        print(name,'same paths',len(pp & op),sorted(pp & op)[:12],
              'same selected keys',len(overlap), sorted(overlap)[:4])
    # Direct dependencies can break even without competing for filenames.
    # Do not count keys already provided by other components in this set.
    threatened={key for folder,key in missing if folder=='common/scripted_triggers'}
    for name,root in peers.items():
        if name!='StarNet':
            replacements=inventory(root,{f for f in paths(root) if f.startswith('common/scripted_triggers/')})
            threatened.difference_update(k for scope,k in replacements)
    sihai=peers['Sihai']
    references=set()
    for path in paths(sihai):
        invoked=set(re.findall(r'\b(\w+)\s*=',masked(read(sihai,path))))
        references.update(threatened & invoked)
    print('Potential missing trigger names used in Sihai (without StarNet):',sorted(references))
    for name in ('farming','generator'):
        path=f'common/colony_automation/00_{name}_automation.txt'
        tokens=lambda root:set(re.findall(r'\b(?:district|zone)_\w+',masked(read(root,path))))
        print(name,'missing priorities',sorted(tokens(game)-tokens(patch)))
    shared=keys(game,'common/ai_budget/02_exotic_gases_budget.txt') & keys(patch,'common/ai_budget/00_exotic_gases_budget.txt')
    print('Budget keys shared across differently named gas files',len(shared),sorted(k for _,k in shared))


def prepare(game,patch):
    # Generate from the live 4.6.2 text only. Keep every vanilla priority,
    # including nomadic entries. Do not import the legacy hydroponics change.
    result={}
    resources=read(game,'common/buildings/03_resource_buildings.txt')
    for kind,stock_len,patch_len in [('farming',604,821),('generator',706,768)]:
        path=f'common/colony_automation/00_{kind}_automation.txt'
        orig=read(game,path,stock_len)
        peer=masked(read(patch,path,patch_len))
        name='building_'+kind+'_districts_1'
        trigger='num_free_districts = { type = district_'+kind+' value < 1 }'
        expected='building = '+name+' available = { free_district_slots > 0 '+trigger+' }'
        need(' '.join(peer.split()).count(expected)==1,'Review upstream guard for '+kind)
        effect=block(block(resources,name),'planet_modifier')
        need(' '.join(masked(effect).split())=='planet_modifier = { district_'+kind+'_max_add = @b1_max_districts_add }',
             'Reassess expansion benefit for '+kind)
        entry=block(block(orig,'buildings'),'3')
        need(' '.join(masked(entry).split())=='3 = { building = '+name+' }',
             'Review original eligibility for '+kind)
        check=('\n\t\t\tavailable = {\n\t\t\t\tOR = {\n'
               '\t\t\t\t\tNOT = { owner = { is_ai = yes is_country_type = default is_multiplayer = no } }\n'
               '\t\t\t\t\tAND = { free_district_slots > 0 '+trigger+' }\n'
               '\t\t\t\t}\n\t\t\t}')
        out=orig.replace(entry,entry[:-1].rstrip()+check+'\n\t\t}',1)
        need(out.count(check)==1 and out.replace(check,'')==orig,'Unexpected change beyond the guard')
        result[path]=out
    return result


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('game',type=Path)
    parser.add_argument('workshop',type=Path)
    parser.add_argument('--out',type=Path)
    args=parser.parse_args()
    game,ws=(p.resolve(strict=True) for p in (args.game,args.workshop))
    meta=json.loads(read(game,'launcher-settings.json'))
    need(meta.get('gameId')=='stellaris' and meta.get('rawVersion')=='v4.6.2'
         and '(9281)' in meta.get('version',''),'Expected Stellaris 4.6.2 (9281)')
    patch=subscription(ws,'1995601384','4.2.4','v4.2.4')
    audit(game,ws,patch)
    files=prepare(game,patch)
    print('Two district cap guards checked. No installation or runtime test.')
    if not args.out:
        return
    dest=args.out.parent.resolve(strict=True)/args.out.name
    need(not dest.exists() and not dest.is_symlink() and not any(dest.is_relative_to(p)
         for p in (game,ws,ROOT)),'Use a private new directory outside sources')
    dest.mkdir()
    pkg=dest/'mod/sihai_district46'
    for path,body in files.items():
        fp=pkg/path
        fp.parent.mkdir(parents=True,exist_ok=True)
        with fp.open('x',encoding='utf-8',newline='\n') as f:
            f.write(body)
        need(read(pkg,path)==body,'Unexpected private output')
    desc='name="Sihai AI District Cap Guards (private)"\nversion="0.80.13"\nsupported_version="4.6.2"\n'
    (pkg/'descriptor.mod').write_text(desc,encoding='utf-8')
    (pkg.parent/'sihai_district46.mod').write_text(desc+'path="mod/sihai_district46"\n',encoding='utf-8')
    print('Staged two private rule files. Use without full Ariphaos. Do not redistribute.')


if __name__=='__main__':
    main()
