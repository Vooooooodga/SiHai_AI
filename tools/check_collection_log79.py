"""Inspect an isolated 0.79 or 0.80 game run. Never infer launch success from a clean exit."""
from argparse import ArgumentParser
from pathlib import Path
from collections import Counter
import re


def report(user):
    text={}
    for name in ('setup','error','game'):
        p=user/'logs'/(name+'.log')
        if p.is_symlink() or not p.resolve().is_relative_to(user) or not p.is_file():
            raise ValueError('Missing isolated log '+name)
        text[name]=p.read_text(encoding='utf-8-sig',errors='replace')
    markers=('sihai45_online','stellarai_diplomatic_capacity','cco_support_logistics_low')
    missing=[]
    for tag in markers:
        seen=bool(re.search(r'\btag = '+tag+r'\b',text['setup']))
        print('Registered static modifier',tag,seen)
        if not seen:
            missing.append(tag)
    errors=text['error']
    issues=Counter({
        'Workshop path not found':errors.count('Could not find files for mod:'),
        'unavailable building in zone':errors.count('section contains unknown building type key'),
        'unavailable holding':errors.count('has_holding trigger uses inexistent holding'),
        'empty conditional':errors.count('Empty if/else_if'),
        'unused economic table':errors.count('is never used from script.'),
        'missing inline':errors.count('Unknown inline_script'),
        'unknown trigger':errors.count('Error in scripted trigger, cannot find:'),
        'duplicate event':errors.count('an event with id ['),
        'invalid effect':errors.count('Invalid scripted effect:'),
        'missing on-action event':errors.count('is referencing an invalid event:'),
        'invalid policy':errors.count('Invalid policy ['),
        'missing policy flag':errors.count('referencing an inexistent policy flag'),
        'missing trait':errors.count('cannot find trait with key:'),
        'unavailable government':errors.count('is referencing invalid government '),
        'invalid modifier':errors.count('Invalid modifier '),
        'script error':errors.count('Script Error:'),
        'missing direct reference':errors.count('Failed to read key reference'),
        'unknown event':errors.count('could not find event:'),
        'unexpected token':errors.count('Unexpected token:'),
        'including BOM at token start':errors.count('Unexpected token: \ufeff'),
        'unresolved key':errors.count('Failed to deferred read key reference'),
        'invalid zone':errors.count('num_zones trigger uses inexistent zone:'),
        'scripted NOT collision':errors.count('scripted trigger NOT is overwriting'),
    })
    print('Log lines',len(errors.splitlines()),'counts may overlap',dict(issues))
    descriptor=(user/'mod/sihai.mod').read_text(encoding='utf-8-sig')
    version=re.findall(r'(?m)^version="(0\.79\.0|0\.80\.[012])"',descriptor)
    if len(version)!=1:
        raise ValueError('Unknown test version')
    session=any(marker in text['game'] for marker in
                (f'SIHAI START {version[0]} single player',f'SIHAI NATIVE RESUME {version[0]}'))
    print('Sihai campaign marker',session)
    for marker in ('STELLAR planning active','ANCHOR verify','ANCHOR unchanged','PARTNER proposed',
                   'PARTNER staffed at review','PARTNER watched player proposed','COUNCIL','DPE domestic shock'):
        print(marker,text['game'].count('SIHAI79 '+marker))
    print('Vassal reviews',text['game'].count('SIHAI VASSALS79 '))
    for prefix in ('SIHAI VASSALS80 ', 'SIHAI MASK80 ', 'SIHAI80 '):
        print(prefix, text['game'].count(prefix))
    stamps=[]
    for line in text['game'].splitlines():
        m=re.search(r'\[(\d+)\.(\d+)\.(\d+)\] Log effect, .*?\. SIHAI(?:\d+)? (.+)$',line)
        if not m:
            continue
        date=tuple(map(int,m.groups()[:3]))
        if m[4].startswith(('START ','NATIVE RESUME ')):
            stamps=[]
            if m[4]=='START '+version[0]+' single player':
                stamps.append(date)
        elif stamps:
            if date<stamps[-1]:
                stamps=[]
            else:
                stamps.append(date)
    span=bool(stamps and stamps[-1]>=(stamps[0][0]+50,*stamps[0][1:]))
    print('New game dated evidence spans 50 years without detected reload or reversal:',span)
    print('Dates alone do not prove continuous observer mode, normal exit or a specific outcome.')
    for tag in ('SIHAI80 RATIFY democracy queued 75d','SIHAI80 RATIFY democracy approved after review',
                'SIHAI80 CAST new game draw completed','SIHAI80 CAST assigned',
                'SIHAI80 MASK preparation window opened','SIHAI80 INTEL qualified network sampled',
                'SIHAI MASK80 preparations exposed','SIHAI79 PARTNER observed matching chapter',
                'SIHAI79 PARTNER observed matching finished','SIHAI79 PARTNER observed matching cancelled'):
        print(tag,text['game'].count(tag))
    print('Registration alone is not evidence of active scripts or a completed operation.')
    return int(bool(missing or not session or not span or errors.strip()))


if __name__=='__main__':
    ap=ArgumentParser(description=__doc__)
    ap.add_argument('isolated_user',type=Path)
    raise SystemExit(report(ap.parse_args().isolated_user.resolve(strict=True)))
