"""Verify the private observer and correlate exact pre-FTL switch receipts.

python3 -IB tools/check_culture291.py GAME PLAYER_MOD OBSERVER_MOD [--log .../game.log]
Only use complete game/error logs from the corresponding isolated campaign.
"""
from argparse import ArgumentParser
from collections import Counter
from pathlib import Path
import re
import sys

sys.path.insert(0,str(Path(__file__).resolve().parent))
from check_engine_scopes import statements
from evidence_birth import STAMP, _rows
from observe_culture291 import EFFECT, FILE, HULLS, branches, trace
from observer_collection118 import trace_machine_age
from prepare_dpe46 import block, masked, need, read

CALLERS = {
    'common/scripted_effects/zz_diplo_vanilla_scripted_effects.txt':'achieve_ftl_effect',
    'common/scripted_effects/first_contact_dlc_effects.txt':'uplift_pre_ftl_with_origin_effect',
    'events/first_contact_dlc_situation_events.txt':None,
    'events/origin_events_3.txt':None,
}
ENTRY = re.compile(r'\[(\d\d:\d\d:\d\d)\]\[effect_impl\.cpp:\d+\]: \[(\d+\.\d+\.\d+)\] Log effect, '+
                   re.escape(FILE)+r':(\d+) @ scripted effect '+EFFECT+
                   r' at (.+?)\. SIHAI291 (.+?) country=([^\[\]\ufffd]+)')
WARNING = re.compile(r"\[(\d\d:\d\d:\d\d)\]\[country\.cpp:\d+\]: Changing from GfxCulture "
                     r"'(\w+)' to '(\w+)' that will invalidate ship designs")


def check_actions(game,observer,table):
    """Independently parse the generated switch. Only the stock setters may mutate state."""
    row,=statements(observer,FILE,extract=lambda source:block(source,EFFECT))
    cultures=masked(read(game,'common/graphical_culture/00_graphical_culture.txt'))
    seen=[]
    def inspect(body):
        for key,value,_ in body:
            if key=='log':
                continue
            if key=='set_graphical_culture':
                seen.append(value)
            elif key=='limit':
                continue
            elif key=='switch':
                selector,*arms=value
                need(selector[:2]==('trigger','is_species_class') and
                     [x[0] for x in arms]==list(table),'Unexpected species selector')
                for arm,commands,_ in arms:
                    need([x[0] for x in commands]==['log','set_graphical_culture','if','else']
                         and commands[1][1]==table[arm],arm)
                    inspect(commands)
            else:
                need(key in ('if','else_if','else'),'Unexpected effect '+key)
                inspect(value)
    inspect(row[1])
    need(seen==list(table.values()),'Unexpected setter order or count')
    for key in set(seen)|{'industrial_01','preindustrial_01'}:
        need(re.search(r'(?m)^'+key+r'\s*=\s*\{',cultures),'Undefined culture '+key)


def check(game,player,observer):
    src=read(player,FILE)
    need('SIHAI291 ' not in src and block(src,EFFECT)==block(read(game,FILE),EFFECT),'Player switch drift')
    expected=trace(trace_machine_age(game,src))
    need((observer/FILE).read_bytes()==expected.encode('utf-8'),'Observer changed outside approved insertion')
    check_actions(game,observer,branches(src))
    lines={}
    for i,line in enumerate(expected.splitlines(),1):
        for key in re.findall(r'log = "SIHAI291 (.+?) country=',line):
            lines.setdefault(key,set()).add(str(i))
    need(sum(map(len,lines.values()))==62,'Unexpected marker count')
    # Check call sites against the observer, whose line numbers differ from the player.
    paths=[]
    for path,fn in CALLERS.items():
        for mod in (player,observer):
            text=masked(read(mod,path))
            calls=list(re.finditer(r'\b'+EFFECT+r'\s*=\s*yes\b',text))
            need(len(calls)==1,path)
        i=text.count('\n',0,calls[0].start())+1
        paths.append(f'{path}:{i} @ scripted effect {fn} at ' if fn else f'file: {path} line: {i}')
    return branches(src),lines,paths


def decode(rows,table,lines,paths):
    """Accept a single uninterrupted, same-frame switch only. Never join across calls."""
    if len(rows)!=11:
        return
    parts=[ENTRY.fullmatch(row) for row in rows]
    if not all(parts) or len({(m[1],m[2],m[4],m[6]) for m in parts})!=1:
        return
    clock,date,_,stack,_,name=parts[0].groups()
    if not any(stack==p if p.startswith('file: ') else stack.startswith(p) and
               re.search(r'\bfile: [^ ]+\.txt line: \d+$',stack) for p in paths):
        return
    if any(m[3] not in lines.get(m[5],()) for m in parts):
        return
    keys=[m[5] for m in parts]
    selected=re.fullmatch(r'CULTURE set (\w+) (\w+)',keys[5])
    if (not keys[0].startswith('CULTURE before ') or not selected or
        table.get(selected[1])!=selected[2] or keys[6]!='CULTURE readback '+selected[2]):
        return
    masks=[]
    for phase,first in [('before',1),('after',7)]:
        bits=''
        for hull,key in zip(HULLS,keys[first:first+4]):
            if not key.startswith(f'DESIGN {phase} {hull} '):
                return
            bits+='1' if key.endswith(' yes') else '0'
        if bits[0]=='0' and '1' in bits:
            return
        masks.append(bits)
    return (clock,keys[0].split()[-1],selected[2]),(date,name,selected[1],*masks,stack)


def report(game,config):
    error=game.with_name('error.log')
    need(game.name=='game.log' and not game.parent.is_symlink() and
         all(p.is_file() and not p.is_symlink() for p in (game,error)),'Expected paired isolated logs')
    warnings=Counter(m.groups() for line in _rows(error) if (m:=WARNING.fullmatch(line)))
    starts=0
    previous=''
    pending=[]
    results=[]
    counts=Counter()
    valid=True
    for line in _rows(game):
        if stamp:=STAMP.match(line):
            valid &= stamp[1]>=previous
            previous=stamp[1]
        starts+=int('. SIHAI START ' in line)
        valid &= '. SIHAI NATIVE RESUME ' not in line
        if '. SIHAI291 ' not in line:
            pending=[]
            continue
        counts[previous]+=1
        pending.append(line)
        if len(pending)==11:
            if hit:=decode(pending,*config):
                results.append(hit)
            pending=[]
    print('完整切换',len(results),'未配对标记',sum(counts.values())-11*len(results),'外观警告',sum(warnings.values()))
    for key,(date,name,arm,before,after,stack) in results:
        print(key[0],date,name,arm,key[1],'→',key[2],'设计存在位（全部中任一、科研、工程、护卫）',before,'→',after,stack)
    for key,n in warnings.items():
        candidate=(valid and starts==1 and n==1 and counts[key[0]]==11 and key[1]!='other'
                   and sum(k==key for k,_ in results)==1)
        print(*key,'×',n,'仅同秒同值候选' if candidate else '未能唯一关联')
    print('警告无国家编号。设计存在不证明可建造。')


def controls(table,lines,paths):
    for p in paths:
        caller=p+('file: events/test.txt line: 5' if p.endswith(' at ') else '')
        for arm,value in table.items():
            keys=['CULTURE before industrial_01',*('DESIGN before '+h+' no' for h in HULLS),
                  'CULTURE set '+arm+' '+value,'CULTURE readback '+value,*('DESIGN after '+h+' yes' for h in HULLS)]
            rows=[]
            for k in keys:
                line=next(iter(lines[keys[5] if k==keys[6] else k]))
                rows.append('[10:20:30][effect_impl.cpp:1]: [2202.2.2] Log effect, '+FILE+':'+line+
                            ' @ scripted effect '+EFFECT+' at '+caller+'. SIHAI291 '+k+' country=A')
            result=decode(rows,table,lines,paths)
            need(result and result[1][3:5]==('0000','1111'),arm)
            need(not decode(rows[1:],table,lines,paths),'Partial switch')
            for old,new in [('country=A','country=B'),('2202.2.2','2202.2.3'),('10:20:30','10:20:31'),
                            (caller,'file: events/unknown.txt line: 9'),('readback '+value,'readback mismatch')]:
                bad=rows.copy()
                bad[6]=bad[6].replace(old,new)
                need(not decode(bad,table,lines,paths),'Mixed receipt '+old)
    print('逐字节核对通过，',len(paths)*len(table),'条合成对照及缺行、错国、错日、错时、错源、回读不符反例通过。')


if __name__=='__main__':
    args=ArgumentParser(description=__doc__)
    for name in ('game','player','observer','--log'):
        args.add_argument(name,type=Path)
    opt=args.parse_args()
    cfg=check(opt.game,opt.player,opt.observer)
    controls(*cfg)
    if opt.log:
        report(opt.log,cfg)
