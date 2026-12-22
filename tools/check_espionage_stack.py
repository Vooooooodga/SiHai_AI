"""Read installed Stellaris definitions only. Never download, enable or edit a mod."""
from argparse import ArgumentParser
from collections import Counter
from itertools import combinations
from pathlib import Path
import re
from check_save_surface import blocks, code

STRATEGIES = 'common/ai_espionage/spynetworks'
POLICIES = 'common/ai_espionage/operations'
OPS = 'common/espionage_operation_types'
IDS = {'Base':'2994821528', 'EED':'2574175110', 'CCO':'3496262792'}


def top(body):
    for name, data, depth in blocks(body):
        if depth == 0 and name:
            yield name, data


def read(root, folder):
    result = {}
    for p in sorted((root/folder).glob('*.txt')):
        if p.is_symlink() or not p.resolve().is_relative_to(root.resolve()):
            raise ValueError('Unexpected script link')
        result[p.name] = list(top(code(p.read_bytes())))
    return result


def rows(files):
    return [pair for pairs in files.values() for pair in pairs]


def menu(entries):
    for strategy, body in entries:
        for key, actions in top(body):
            if key == 'operations':
                for action, rule in top(actions):
                    policy = re.search(r'\boperation_policy\s*=\s*(\w+)',rule)
                    yield strategy, action, policy[1] if policy else '<unresolved>'


def price(body):
    values=[]
    for expr in (r'\bcost\s*=\s*\{\s*influence', r'\bspy_power_cost'):
        found = re.findall(expr+r'\s*=\s*(\d+)\b(?!\.)', body)
        if len(found)!=1:
            return None
        values.append(int(found[0]))
    return values


def inventory(root):
    paths, keys, events = set(), set(), set()
    for folder in ('common','events'):
        for f in sorted((root/folder).rglob('*.txt')):
            if f.is_symlink() or not f.resolve().is_relative_to(root.resolve()):
                raise ValueError('Unexpected script link')
            rel=f.relative_to(root)
            paths.add(rel.as_posix())
            try:
                body=code(f.read_bytes())
            except UnicodeDecodeError:
                print('Skipped undecodable script keys',rel)
                continue
            for key, raw in top(body):
                if folder=='events':
                    ident=re.search(r'\bid\s*=\s*([\w.]+)', raw)
                    if key.endswith('_event') and ident:
                        events.add(ident[1])
                elif rel.parts[1]=='defines':
                    for leaf in re.findall(r'(?m)^\s*(\w+)\s*=',raw):
                        keys.add((rel.parent.as_posix(), key+'.'+leaf))
                elif rel.parts[1] not in ('on_actions','inline_scripts','scripted_variables','scripted_loc','special_projects'):
                    keys.add((rel.parent.as_posix(), key))
    return paths, keys, events


def audit(game, workshop):
    roots={'Game':game, 'Sihai':Path(__file__).resolve().parents[1]/'mod/sihai'}
    if not (game/STRATEGIES/'00_base_strategies.txt').is_file():
        raise ValueError('Expected the Stellaris root')
    ids = dict(IDS)
    if (workshop/'3571310683'/'descriptor.mod').is_file():
        ids['Patch']='3571310683'
    else:
        print('Patch descriptor not found, skipping merged-file audit.')
    for label, ident in [('DPE','1227620643'), ('VER','1813104049')]:
        if (workshop/ident/'descriptor.mod').is_file():
            ids[label]=ident
    for label, ident in ids.items():
        path=workshop/ident
        desc=path/'descriptor.mod'
        if not desc.is_file():
            raise ValueError('Missing subscription '+label)
        if path.is_symlink() or desc.is_symlink():
            raise ValueError('Expected local directories and descriptors')
        raw=desc.read_text(encoding='utf-8-sig')
        if not re.search(r'(?m)^\s*remote_file_id\s*=\s*"'+ident+'"',raw):
            raise ValueError('Subscription ID mismatch: '+label)
        if re.search(r'(?m)^\s*replace_path\s*=',raw):
            raise ValueError('Manual replace_path review required: '+label)
        version=re.search(r'(?m)^\s*version\s*=\s*"([\d.*]+)"',raw)
        support=re.search(r'(?m)^\s*supported_version\s*=\s*"([^"]+)"',raw)
        print(label,ident,'version',version[1] if version else 'unknown','game',support[1] if support else 'unknown')
        roots[label]=path
    adapter=Path(__file__).resolve().parents[1]/'integrations/espionage/mod/sihai_espionage'
    if 'Patch' in ids and adapter.is_dir():
        roots['Adapter']=adapter
    items={label:inventory(path) for label,path in roots.items() if label!='Game'}
    for a,b in combinations(items,2):
        for field, left, right in zip(['paths','named definitions (selected folders)','event IDs'],items[a],items[b]):
            if left & right:
                print('Overlap',a,b,field,len(left & right),sorted(left & right)[:12])
    data={k:{f:read(p,f) for f in [STRATEGIES,POLICIES,OPS]} for k,p in roots.items()}
    print('Static inventory only. No playset, DLC, actual dispatch or load-order verification.')
    stock={k for k,_ in rows(data['Game'][OPS])}
    for label, folders in data.items():
        strategy=rows(folders[STRATEGIES])
        actions={k for k,_ in rows(folders[OPS])}
        listed={op for _,op,_ in menu(strategy)}
        print(label,'strategies',len(strategy),'operations',len(actions),'new',len(actions-stock),
              'new listed here',len((actions-stock)&listed))
        if label=='EED':
            print('New without local strategy',sorted(actions-stock-listed))
        if label=='Sihai':
            print('Sihai candidates',sorted(listed))
        if label=='CCO':
            paired=dict(rows(folders[OPS]))
            for op in sorted(actions):
                if not op.endswith('_ai'):
                    continue
                human=price(paired.get(op[:-3],''))
                ai=price(paired[op])
                print(op,'listed',op in listed,'base influence/infiltration',human,'AI',ai)
    for a,b in combinations([*ids,'Sihai'],2):
        for folder in data[a]:
            for name in sorted(data[a][folder].keys() & data[b][folder].keys()):
                print('Same relative path',a,b,folder+'/'+name)
    # Compare literal file inventories. This makes no assumption that same-key
    # declarations in different paths are merged or selected in this order.
    orders=[('EED','CCO'),('CCO','EED')]
    if 'Patch' in ids:
        orders.append(('EED','CCO','Patch'))
    for pair in orders:
        files={f:{} for f in (STRATEGIES,POLICIES,OPS)}
        for layer in ['Game','Base',*pair,'Sihai']:
            for f in files:
                files[f].update(data[layer][f])
        if 'Patch' in pair and 'Adapter' in data:
            for folder in files:
                files[folder].update(data['Adapter'][folder])
        print('If the same path comes from',pair[-1])
        selection=list(menu(rows(files[STRATEGIES])))
        actions={k for k,_ in rows(files[OPS])}
        policies={k for k,_ in rows(files[POLICIES])}
        listed={op for _,op,_ in selection}
        if 'Patch' in pair:
            cco_ai={o for o,_ in rows(data['CCO'][OPS]) if o.endswith('_ai')}
            print('CCO AI operations included', sorted(cco_ai & listed & actions))
            for label in ['CCO','Patch']:
                print(label,'AI entries by strategy',Counter(s for s,o,_ in menu(rows(data[label][STRATEGIES])) if o in cco_ai))
            for label in ['EED','CCO']:
                original=rows(data[label][STRATEGIES])
                print(label,'strategy names lost',sorted({k for k,_ in original}-{k for k,_ in rows(files[STRATEGIES])}))
                delta=set(menu(original))-set(selection)
                print(label,'missing strategy/action/policy triples',len(delta),Counter(s for s,_,_ in delta))
        for label in pair:
            local={op for _,op,_ in menu(rows(data[label][STRATEGIES]))}
            print(label,'candidates absent from all surviving lists',sorted(local-listed))
        print('Unresolved operation IDs',sorted(listed-actions))
        print('Unresolved policy IDs',sorted({p for _,_,p in selection}-policies))
        print('Repeated in one strategy',[k for k,n in Counter((s,o) for s,o,_ in selection).items() if n>1])


if __name__=='__main__':
    parser=ArgumentParser(description=__doc__)
    parser.add_argument('game',type=Path)
    parser.add_argument('workshop',type=Path,help='Steam workshop/content/281990 directory')
    opt=parser.parse_args()
    audit(opt.game,opt.workshop)
