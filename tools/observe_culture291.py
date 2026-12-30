"""Observe the common pre-FTL species switch. Never change the selected culture or designs."""
from pathlib import Path
import re

from prepare_dpe46 import block, compact, need, read


FILE = 'common/scripted_effects/pre_ftl_scripted_effects.txt'
EFFECT = 'set_species_graphical_culture'
HULLS = ('any','science','constructor','corvette')
SETTERS = re.compile(r'(?m)^[ \t]*(\w+)\s*=\s*\{\s*(set_graphical_culture\s*=\s*(\w+))\s*\}$')


def log(key):
    return 'log = "SIHAI291 '+key+r' country=\\[This.GetName]"'


def designs(phase):
    lines=[]
    for hull in HULLS:
        test='always = yes' if hull=='any' else 'is_ship_size = '+hull
        key='DESIGN '+phase+' '+hull
        lines.append('if = { limit = { any_owned_design = { '+test+' } } '+log(key+' yes')+
                     ' } else = { '+log(key+' no')+' }')
    return ' '.join(lines)


def branches(source):
    body=block(source,EFFECT)
    pairs=[(m[1],m[3]) for m in SETTERS.finditer(body)]
    expected=EFFECT+'={switch={trigger=is_species_class'+''.join(
        key+'={set_graphical_culture='+value+'}' for key,value in pairs)+'}}'
    need(len(pairs)==len(dict(pairs))==14 and dict(pairs).get('HUM')=='humanoid_01'
         and pairs[-1][0]=='default' and compact(body)==expected, 'Review FTL graphical culture switch')
    return dict(pairs)


def trace(source):
    """Use ordinary country scope, even before standard ship sizes become available."""
    need('SIHAI291 ' not in source, 'Already instrumented graphical culture')
    table=branches(source)
    body=block(source,EFFECT)
    switch=block(body,'switch')
    before=[]
    for value in ('industrial_01','preindustrial_01','humanoid_01'):
        before.append(('else_' if before else '')+'if = { limit = { graphical_culture = '+
                      value+' } '+log('CULTURE before '+value)+' }')
    before.append('else = { '+log('CULTURE before other')+' }')
    prefix=' '.join(before)+' '+designs('before')+' '
    suffix=' '+designs('after')
    additions=[prefix,suffix]

    def observe(m):
        key,command,value=m.groups()
        start=log('CULTURE set '+key+' '+value)+' '
        finish=(' if = { limit = { graphical_culture = '+value+' } '+log('CULTURE readback '+value)+
                ' } else = { '+log('CULTURE readback mismatch')+' }')
        additions.extend((start,finish))
        return m[0].replace(command,start+command+finish)

    watched,n=SETTERS.subn(observe,switch)
    # Each setter is still in its original switch arm. Duplicate target classes
    # can share a readback. Retain source line numbers for other diagnostics.
    result=source.replace(body,body.replace(switch,prefix+watched+suffix,1),1)
    restored=result
    for addition in additions:
        restored=restored.replace(addition,'')
    need(n==len(table) and restored==source and result.count('\n')==source.count('\n')
         and result.count('{')==result.count('}'), 'Non-additive culture witness')
    return result


def instrument(game: Path, mod: Path):
    path=mod/FILE
    need(mod.name=='sihai_collection_462' and not mod.is_symlink()
         and path.resolve()==mod.resolve()/FILE and path.stat().st_nlink==1
         and 'SIHAI85 ROSTER ' in read(mod,'events/sihai_cast80.txt')
         and 'SIHAI122 DESIGN after_graphics ' in read(mod,'common/scripted_effects/zz_diplo_vanilla_scripted_effects.txt'),
         'Require private transition observer')
    src=read(mod,FILE)
    need(block(src,EFFECT)==block(read(game,FILE),EFFECT), 'Unexpected non-stock species switch')
    changed=trace(src)
    need(path.read_bytes()==src.encode('utf-8'), 'Review encoding of isolated age observer')
    path.write_bytes(changed.encode('utf-8'))
