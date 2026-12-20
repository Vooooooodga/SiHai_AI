"""Recompute the two-year corvette experiment from redacted events only."""
import json
import re
from pathlib import Path

ROOT=Path(__file__).resolve().parent
DATES=[4,6,30,90,180,360,540,720]
def day(stamp):
    year,month,d=map(int,stamp.split('.'))
    return 360*(year-2200)+30*(month-1)+d-1

def audit(n,dates=DATES,stop=720,folder=ROOT):
    def read(f): return (folder/n/f).read_text(encoding='utf-8')
    events=read('events.txt')
    assert read('launch.txt').splitlines()==['launcher_exit=0']
    assert {'exit=0','SHUTDOWN complete','verified=arm64-six-distance6-hooks57-clean-exit'}<=set(read('entry.txt').splitlines())
    assert json.loads(read('dlc_load.json'))['enabled_mods']==['mod/sihai.mod','mod/sihai_qa.mod']
    assert all(k in read('engine.txt') for k in ['sihaiwater','shlab','Other nonempty lines = 0'])
    assert all(k in events for k in ['v4.6.2','random=1212325994','Specified Seed: 1411448905'])
    seq=[(day(d),v) for d,v in re.findall(r'\[(\d+\.\d+\.\d+)\].*?SHLAB T ([^\n]+)',events) if day(d)<=stop]
    assert [t for t,v in seq if v=='end']==dates[1:]
    assert (4,'level4') in seq and (4,'subjects 7') in seq
    diagnostics=[]
    hosts={}
    eligible=[]
    callbacks=[]
    snapshots={}
    builds=[]
    q=iter(seq)
    for t,v in q:
        if v in ('level4','subjects 7','end'): continue
        i,op,*args=v.split()
        i=int(i)
        if op=='host':
            assert i not in hosts and t==4
            hosts[i]=' '.join(args)
        elif op=='eligible':
            assert t==5
            eligible.append(i)
        elif op=='callback': callbacks.append((t,i))
        elif op=='inspect':
            assert (t,i) not in snapshots
            r=dict(allowed=[],plan=[])
            for u,s in q:
                assert t==u and s.startswith(f'{i} ')
                _,k,*data=s.split()
                if k=='end': break
                if k in ['locked','unlocked']:
                    assert 'lock' not in r
                    r['lock']=k
                elif k=='policy':
                    assert 'policy' not in r
                    r[k]=data[0]
                else: r[k].append(data[0])
            else: raise ValueError("truncated inspection")
            assert r.get('policy') and r.get('lock') and r['plan']
            snapshots[t,i]=r
        elif op=='completed':
            u,role=next(q)
            w,part=next(q)
            assert t==u==w and role.startswith(f'{i} as ') and part in (f'{i} pd found',f'{i} pd unobserved')
            builds.append((t,i,role.split()[2],part.split()[2]))
        elif op=='resetting' and n.startswith('U'):
            diagnostics.append((t,i,op))
        elif op in ('simulate','later','preflight','ok','resetting','qualified','identifiable','destroyers','sneak') and n in ('T3','T4','T5'):
            diagnostics.append((t,i,' '.join([op]+args)))
        else: raise ValueError(v)
    assert set(hosts)==set(range(1,8))
    assert set(snapshots)=={(t,i) for t in dates for i in hosts}
    if n in ('T1','T2'): assert sorted(eligible)==[i for i in sorted(hosts) if snapshots[4,i]['policy']!='strike_wing' and snapshots[4,i]['lock']=='unlocked']
    assert all(i in hosts for _,i,_,_ in builds)
    out=dict(hosts=hosts,eligible=sorted(eligible),callbacks=callbacks,observations={d:{i:snapshots[d,i] for i in hosts} for d in dates},builds=builds)
    if n in ("T3","T4","T5") or n.startswith("U"):
        out["diagnostics"]=diagnostics
        out["signals"]=[(day(d),v) for d,v in re.findall(r"\[(\d+\.\d+\.\d+)\].*?SIHAI SCREEN ([^\n]+)",events) if day(d)<=stop]
    return out

def qa(n,folder=ROOT):
    base=folder/n
    return {str(p.relative_to(base)):p.read_bytes() for p in base.glob("sihai_qa*") if p.is_file()} | {str(p.relative_to(base)):p.read_bytes() for p in (base/"sihai_qa").rglob('*') if p.is_file()}

def compare(a,b):
    assert a['hosts']==b['hosts'] and a['eligible']==b['eligible']
    assert a['observations'][4]==b['observations'][4]
    assert sorted(a['callbacks'])==[(5,i) for i in a['eligible']] and not b['callbacks']
    for i in a['eligible']:
        for t in DATES[1:]:
            assert a['observations'][t][i]['policy']=='strike_wing'
            assert a['observations'][t][i]['lock']=='locked'
            assert b['observations'][t][i]['policy']==b['observations'][4][i]['policy']
    def compare_country(i):
        def detail(v):
            ships=[(t,r,c) for t,j,r,c in v['builds'] if j==i]
            return dict(newPlan=v['observations'][6][i]['plan'],first=ships[0] if ships else None,completed=len(ships),pd=sum(c=='found' for _,_,c in ships))
        return dict(eligible=i in a['eligible'],initial=a['observations'][4][i]['plan'],on=detail(a),off=detail(b))
    return {i:compare_country(i) for i in a['hosts']}

if __name__=='__main__':
    if not __debug__: raise SystemExit('requires assertions')
    q=qa('T1')
    code='sihai_qa/events/assign.txt'
    assert q[code].count(b'limit = { always = yes }')==1
    q[code]=q[code].replace(b'limit = { always = yes }',b'limit = { always = no }')
    assert q==qa('T2')
    a,b=audit('T1'),audit('T2')
    print(json.dumps(dict(paired=compare(a,b),T1=a,T2=b),ensure_ascii=False,indent=2))
