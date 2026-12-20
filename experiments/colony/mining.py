"""Compare the two single-change mineral focus trials. Use first coextensive dates only."""
from collections import Counter
from pathlib import Path
import json
import re
import sys
from itertools import zip_longest
from check import day, audit

def read(n,stop):
    e=(Path(__file__).resolve().parent/n/'events.txt').read_text(encoding='utf-8')
    rows=[(day(d),v) for d,v in re.findall(r'\[(\d+\.\d+\.\d+)\].*?SHLAB S ([^\n]+)',e) if day(d)<=stop]
    ends=[t for t,v in rows if v=='end']
    assert ends==list(range(5,stop+1,15))
    priorities=Counter()
    orders=[]
    occupied={}
    expected={(t,str(i)) for t in ends for i in range(1,6)}
    jobs,finance,active=set(),set(),set()
    raw,capital,typed=[],[],[]
    assert len([1 for t,v in rows if v=='subjects 5'])==1
    assert all(sum(v.startswith(f'{i} host ') for t,v in rows)==1 for i in range(1,6))
    for t,v in rows:
        if not v[0].isdigit(): continue
        i,op,*fields=v.split()
        if op in ('priority','finances','labor'):
            table={'priority':active,'finances':finance,'labor':jobs}[op]
            assert (t,i) in expected and (t,i) not in table
            table.add((t,i))
            if op=='finances': assert len(list(map(float,v.split()[2:])))==10
            if op=='labor':
                assert fields[4]=='districts' and fields[13]=='jobs'
                assert len(list(map(float,fields[:4]+fields[5:13]+fields[14:])))==17
        if op=='capital': capital.append((t,i,fields[0],fields[1]))
        if op in ('queued','unqueued','complete'):
            kind=fields[0].split('_')[0]
            assert kind in ('district','building')
            (typed if '_' in fields[0] else raw).append((t,i,op,kind))
        if re.match(r'^\d+ priority$',v): priorities[v.split()[0]]+=1
        if re.match(r'^\d+ (?:queued|unqueued|complete) (?:district|building)_',v): orders.append([t,v])
        if ' labor ' in v:
            items=v.split()
            occupied.setdefault(items[0],[]).append([t,int(items[7]),float(items[16])])
    assert jobs==finance==expected and raw==capital==typed and len(orders)==len(typed)
    return rows,dict(pairs=len(jobs),capitalCallbacks=len(capital),priority=dict(priorities),orders=orders,mining={k:[v[0]]+[y for x,y in zip(v,v[1:]) if x[1:]!=y[1:]] for k,v in occupied.items()})
if __name__=='__main__':
    if not __debug__: raise SystemExit('requires enabled assertions')
    a,b=sys.argv[1:3] or ('S6','S7')
    limit=int(sys.argv[3]) if len(sys.argv)>3 else 1205
    folder=Path(__file__).resolve().parent
    left,right=[audit(folder/n) for n in (a,b)]
    assert left['first']==right['first'] and left['mods']==right['mods']==['mod/sihai.mod','mod/sihai_qa.mod']
    assert left['subjects']==right['subjects']==5
    def qa(n):
        root=folder/n
        return {p.relative_to(root):p.read_bytes() for p in root.glob('sihai_qa*/**/*') if p.is_file()}
    assert qa(a) and qa(a)==qa(b)
    assert (folder/a/'sihai_qa.mod').read_bytes()==(folder/b/'sihai_qa.mod').read_bytes()
    x,case=read(a,limit)
    y,base=read(b,limit)
    mismatches=[[i,u,v] for i,(u,v) in enumerate(zip_longest(x,y),1) if u!=v]
    print(json.dumps(dict(end=limit,differences=mismatches,readings=[len(x),len(y)],sameReadings=x==y,sameOrders=case['orders']==base['orders'],case=case,base=base),ensure_ascii=False,indent=2))
