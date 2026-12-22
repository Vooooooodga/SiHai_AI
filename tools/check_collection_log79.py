"""Inspect an isolated 0.79 game run. Never infer launch success from a clean exit."""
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
        'unexpected token':errors.count('Unexpected token:'),
        'including BOM at token start':errors.count('Unexpected token: \ufeff'),
        'unresolved key':errors.count('Failed to deferred read key reference'),
        'invalid zone':errors.count('num_zones trigger uses inexistent zone:'),
        'scripted NOT collision':errors.count('scripted trigger NOT is overwriting'),
    })
    print('Log lines',len(errors.splitlines()),'counts may overlap',dict(issues))
    session=bool(re.search(r'SIHAI (?:START 0\.79\.0 single player|NATIVE RESUME 0\.79\.0)',text['game']))
    print('Sihai campaign marker',session)
    for marker in ('STELLAR planning active','ANCHOR verify','ANCHOR unchanged','PARTNER proposed',
                   'PARTNER staffed at review','PARTNER watched player proposed','COUNCIL','DPE domestic shock'):
        print(marker,text['game'].count('SIHAI79 '+marker))
    print('Vassal reviews',text['game'].count('SIHAI VASSALS79 '))
    print('Registration alone is not evidence of active scripts or a completed operation.')
    return int(bool(missing or not session or any(issues.values())))


if __name__=='__main__':
    ap=ArgumentParser(description=__doc__)
    ap.add_argument('isolated_user',type=Path)
    raise SystemExit(report(ap.parse_args().isolated_user.resolve(strict=True)))
