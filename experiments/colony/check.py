"""Check the isolated trials' selected events. No game access or launches."""
import collections
import json
from pathlib import Path
import re
import sys

def day(s):
    y,m,d=map(int,s.split('.'))
    return (y-2200)*360 + (m-1)*30 + d-1

def audit(folder):
    def read(f): return (folder/f).read_text(encoding='utf-8')
    events=read('events.txt')
    cfg=json.loads(read('dlc_load.json'))['enabled_mods']
    engine=read('engine.txt')
    assert 'launcher_exit=0' in read('launch.txt')
    assert 'SHUTDOWN complete' in read('entry.txt') and 'exit=0' in read('entry.txt').splitlines()
    assert 'Other nonempty lines = 0' in engine
    assert ('sihaiwater' in engine)==('mod/sihai.mod' in cfg)
    assert 'shlab' in engine and 'mod/sihai_qa.mod' in cfg
    assert 'v4.6.2' in events and 'random=1212325994' in events and 'Specified Seed: 1411448905' in events
    subjects=int(re.search(r'SHLAB S subjects (\d+)',events)[1])
    expected={(t,i) for t in range(5,666,15) for i in range(1,subjects+1)}
    labor,finance,queue,delays,pending={},{},[],[],{}
    counts=collections.Counter()
    signals=collections.defaultdict(list)
    ends=[]
    after=0
    capital=[]
    for date,body in re.findall(r'\[(\d+\.\d+\.\d+)\].*?SHLAB S ([^\n]+)',events):
        t=day(date)
        if t>665:
            after+=1
            continue
        if body=='end': ends.append(t)
        if not body[0].isdigit(): continue
        i,op,*a=body.split()
        key=(t,int(i))
        if op in ('home','local','pause','hold'):
            signals[op].append(key)
        if op=='finances':
            assert len(a)==10 and key not in finance
            finance[key]=list(map(float,a))
        if op=='labor':
            assert len(a)==19 and a[4]=='districts' and a[13]=='jobs' and key not in labor
            labor[key]=list(map(float,a[:4]+a[5:13]+a[14:]))
        if op=='capital' and a[1]=='district':
            capital.append((t,int(i),a[0]))
        if op in ('queued','unqueued','complete') and a[0].startswith('district_'):
            k=(i,a[0])
            queue.append([t,int(i),op,a[0]])
            counts[op]+=1
            if op=='queued':
                assert k not in pending,'ambiguous orders'
                pending[k]=t
            else:
                start=pending.pop(k)
                delays.append((op,t-start))
    assert ends==list(range(5,666,15))
    assert set(labor)==set(finance)==expected
    for k in signals.get("pause",[]):
        assert k in signals["local"] and k in signals["hold"] and k in signals["home"]
        assert labor[k][2]>0 and labor[k][0]<1 and min(finance[k][::2])>0
    assert [tuple(x[:3]) for x in queue]==capital
    return dict(hold=signals.get('hold',[]),pause=signals.get('pause',[]),mods=cfg,excludedLaterLogs=after,subjects=subjects,observations=len(labor),first=[finance[5,i]+labor[5,i] for i in range(1,subjects+1)],
                counts=dict(counts),durations=sorted(collections.Counter(delays).items()),openAtEnd=len(pending),sequence=queue,
                zeroUnemployedAndVacant=sum(v[:2]==[0,0] for v in labor.values()))

if __name__=='__main__':
    if not __debug__: raise SystemExit('requires enabled assertions')
    tests={n:audit(Path(__file__).parent/n) for n in sys.argv[1:] or ['S2','S3','S4','S5']}
    if 'S2' in tests and 'S3' in tests:
        tests['sameInitialReadings']=tests['S2']['first']==tests['S3']['first']
        tests['sameDistrictSequence']=tests['S2']['sequence']==tests['S3']['sequence']
    if 'S4' in tests and 'S5' in tests:
        def normalized(n):
            raw=(Path(__file__).parent/n/'events.txt').read_text(encoding='utf-8')
            return [(d,b) for d,b in re.findall(r'\[(\d+\.\d+\.\d+)\].*?SHLAB S ([^\n]+)',raw) if day(d)<=665]
        a,b=map(normalized,['S4','S5'])
        tests['sameProbeReadingsS4S5']=a==b
        tests['countProbeReadingsS4S5']=[len(a),len(b)]
        tests['initialS4S5']=tests['S4']['first']==tests['S5']['first']
        tests['sequenceS4S5']=tests['S4']['sequence']==tests['S5']['sequence']
        tests['sampledPauseS4S5']=tests['S4']['pause']==tests['S5']['pause']
        assert tests['S4']['pause'] and tests['S5']['pause']
        assert tests['initialS4S5']
    print(json.dumps(tests,ensure_ascii=False,indent=2))
