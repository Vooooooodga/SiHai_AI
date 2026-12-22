"""Specialize only unused, non-stock modifier-generation requests in the 15-entry profile."""
from collections import defaultdict
from pathlib import Path
import re

from prepare_dpe46 import masked, need, read
from prepare_owners80 import spans, PREFIX

# Reviewed game.log/error.log inventory, 4.6.2 (9281). Keep even when all
# consumers are indirect. The remaining 516 added tables were diagnosed by
# the engine as unused; no stock generation request can be removed.
KEEP={
    ('planet_districts_hab_energy','mult','upkeep'),
    ('planet_experiment_engineer','add','produces'),
    ('planet_jobs_robotic','mult','produces'),
    ('planet_mentors','add','produces'),
    ('planet_telepaths','add','upkeep'),
}
# 27 specific extra flat adjustments. Do NOT trim other types such as
# triggered resource output for space fauna, or change triggers and parents.
TRIGGERED={
    ('ships','cost'):range(2,18),
    ('ships','upkeep'):range(1,7),
    ('starbases','cost'):[1],
    ('starbase_arkship_upgrades','cost'):[1],
    ('specimens','produces'):range(1,4),
}
TABLE=re.compile(r'\bgenerate_(add|mult)_modifiers\s*=\s*\{([^{}]*)\}')
TYPES=re.compile(r'\bmodifier_types\s*=\s*\{([^{}]*)\}')
NAME=re.compile(r'\bkey\s*=\s*(\w+)')
USED=re.compile(r'\b\w+_(?:cost|upkeep|produces|logistics)_(?:add|mult)\b')


def adjust(cat,stock,source,removed,extras):
    old=masked(stock)
    new=masked(source)
    original={(t[1],v) for t in TABLE.finditer(old) for v in t[2].split()}
    edits=[]
    for t in TABLE.finditer(new):
        values=t[2].split()
        keep=[]
        for v in values:
            key=(cat,t[1],v)
            if (t[1],v) in original:
                keep.append(v)
                continue
            extras.append(key)
            if key in KEEP:
                keep.append(v)
            else:
                removed.append(key)
        if keep!=values:
            edits.append((*t.span(2),' '+' '.join(keep)+' ') if keep else (*t.span(),''))
    for (target,kind),numbers in TRIGGERED.items():
        if target!=cat:
            continue
        # Keep indices relative to the block interior. Validate the named
        # trigger and the complete type list in both versions before editing.
        def records(s):
            start=s.index('{')+1
            body=s[start:s.rindex('}')]
            return [(start+i,body[i:j]) for name,i,j in spans(body)
                    if name=='triggered_'+kind+'_modifier']
        before,after=records(old),records(new)
        need(len(before)==len(after),'Review trigger count: '+cat)
        for num in numbers:
            _,prev=before[num-1]
            start,item=after[num-1]
            key,=NAME.findall(item)
            values,=TYPES.finditer(item)
            need(NAME.findall(prev)==[key] and [v.split() for v in TYPES.findall(prev)]==[['mult']]
                 and values[1].split()==['mult','add'], 'Changed cost or upkeep: '+key)
            edits.append((start+values.start(1),start+values.end(1),' mult '))
            removed.append((key,'add',kind))
    for i,j,replacement in sorted(edits,reverse=True):
        source=source[:i]+replacement+source[j:]
    rest=masked(source)
    need(original<={(t[1],v) for t in TABLE.finditer(rest) for v in t[2].split()},'Lost stock table: '+cat)
    def other(s):
        return re.sub(r'\s+','',TABLE.sub('',TYPES.sub('',s)))
    need(other(new)==other(rest),'Changed unrelated economy logic: '+cat)
    return source


def prepare(game,entries,order):
    # Match the actual 15-entry profile only. Check the live game data and
    # selected mod scripts for new direct users before discarding anything.
    if len(order)!=15:
        return
    files={}
    for folder in ('common','events'):
        for f in (game/folder).rglob('*.txt'):
            files[f.relative_to(game).as_posix()]=f
    layers=defaultdict(dict)
    for name,raw in entries.items():
        if name.count('/')>=3 and name.endswith('.txt'):
            _,pkg,rel=name.split('/',2)
            if rel.startswith(('common/','events/')):
                layers[pkg][rel]=raw
    for desc in order:
        files.update(layers[Path(desc).stem])
    used=set()
    removed=[]
    extras=[]
    resources=set()
    pending={}
    for path,data in files.items():
        src=read(game,path) if isinstance(data,Path) else data.decode('utf-8-sig')
        used.update(USED.findall(re.sub(r'#[^\n]*','',src)))
        if path.startswith('common/strategic_resources/'):
            resources.update(k for k,_,_ in spans(masked(src)))
        if not path.startswith('common/economic_categories/') or isinstance(data,Path):
            continue
        if not (game/path).is_file():
            continue
        stock=read(game,path)
        standard={k:stock[i:j] for k,i,j in spans(masked(stock))}
        for cat,i,j in reversed(list(spans(masked(src)))):
            if cat not in standard:
                continue
            body=adjust(cat,standard[cat],src[i:j],removed,extras)
            src=src[:i]+body+src[j:]
        pending[PREFIX+path]=src.encode()
    need({'energy','minerals','alloys'}<=resources,'Review resources')
    need(len(extras)==len(set(extras))==521 and KEEP<=set(extras),'Review new table requests')
    need(len(removed)==543 and len({k for k,t,v in set(extras)-KEEP})==150,'Review unused tables')
    for k,t,v in removed:
        for res in ['']+['_'+r for r in resources]:
            key=k+res+'_'+v+'_'+t
            need(key not in used,'New modifier use: '+key)
    entries.update(pending)
    print('Unused non-stock generation requests:',len(removed),'retained additional tables:',len(KEEP))
