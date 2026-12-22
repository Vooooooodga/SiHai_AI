"""Stage a private test profile. Never register, install, start or distribute it."""
from argparse import ArgumentParser
from pathlib import Path
from collections import defaultdict
import json
import re

from check_collection79 import Inventory, WORKSHOP
from check_stellar79 import audit
from package import ROOT, sources
from package_integrations import ADDONS, assemble
from prepare_dpe46 import need, read, subscription
from prepare_covert46 import prepare as combined
from prepare_council46 import prepare as council
from prepare_ariphaos46 import prepare as districts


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
        if kind=='economic_plans' and len(names[kind,key])==2:
            continue  # additive plans checked in check_stellar79
        if kind=='defines' and key=='NAI.PEACE_RELATIVE_NAVY_STRENGTH_FACTOR':
            need(len(set.union(*(scans[i].scalars[kind,key] for i in names[kind,key])))==1,
                 'Divergent peace weights')
            continue
        raise ValueError('Unresolved cross-package identifier: '+kind+'/'+key)
    print('Effective TXT paths:',len(providers),'shared names:',len(shared))


def stage(game,ws,dest):
    need(not dest.exists() and not dest.is_symlink() and
         not any(dest.is_relative_to(p) for p in (game,ws,ROOT)),'New private directory required')
    audit(game,ws)
    parts=[combined(game,ws,stellar=True),council(game,ws),
           districts(game,subscription(ws,'1995601384','4.2.4','v4.2.4'))]
    paths={k for part in parts for k in part}
    need(len(paths)==sum(map(len,parts)),'Overlapping private overlays')
    version,entries=sources()
    order=[]
    roots=[]
    def register(name,folder):
        order.append('mod/'+name+'.mod')
        roots.append(folder)
    for kind in ('Base','Stellar','EED','CCO','Patch'):
        name='ugc_'+WORKSHOP[kind]
        folder=ws/WORKSHOP[kind]
        register(name,folder)
        s=read(folder,'descriptor.mod')
        need(not re.search(r'(?m)^\s*(path|archive|replace_path)\s*=',s)
             and not re.search(r'["\r\n]',folder.as_posix()),'Unexpected descriptor')
        entries[order[-1]]=(s.rstrip()+'\npath="'+folder.as_posix()+'"\n').encode()
    register('sihai',dest/'mod/sihai')
    for folder,name in ADDONS.items():
        if folder=='politics':  # Requires a separate DPE test, never activate it here.
            continue
        addon=assemble(folder,name,version)
        need(not entries.keys() & addon.keys(),'Duplicate package files')
        entries.update(addon)
        register(name,dest/'mod'/name)
    register('sihai_local79',dest/'mod/sihai_local79')
    desc=f'name="Sihai local collection (private)"\nversion="{version}"\nsupported_version="v4.6.2"\n'
    entries[order[-1]]=(desc+'path="mod/sihai_local79"\n').encode()
    entries['mod/sihai_local79/descriptor.mod']=desc.encode()
    for part in parts:
        for name,s in part.items():
            entries['mod/sihai_local79/'+name]=s.encode('utf-8')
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
    effective(roots)
    manifest={'disabled_dlcs':[],'enabled_mods':order}
    for name in order:
        need((dest/name).is_file(),'Missing descriptor')
    with (dest/'dlc_load.json').open('x',encoding='utf-8') as f:
        json.dump(manifest,f,indent=2)
    need(json.loads(read(dest,'dlc_load.json'))==manifest,'Unexpected manifest')
    print('Private profile:',len(order),'descriptors, local TXT files by source:',list(map(len,parts)))
    print('No launcher changes or game test. Rebuild if Workshop files change.')


if __name__=='__main__':
    parser=ArgumentParser(description=__doc__)
    parser.add_argument('game',type=Path)
    parser.add_argument('workshop',type=Path)
    parser.add_argument('--out',required=True,type=Path)
    args=parser.parse_args()
    stage(args.game.resolve(strict=True),args.workshop.resolve(strict=True),
          args.out.parent.resolve(strict=True)/args.out.name)
