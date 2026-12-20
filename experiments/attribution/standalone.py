"""Check Y5, comparing only its first three years to X6."""
from live import ROOT
import re,json

def check():
    folder=ROOT/'Y5'
    def read(p):
        return (folder/p).read_text(encoding='utf-8')
    for name in ['entry.txt','launch.txt']:
        assert read(name)==(ROOT/'Y1'/name).read_text(encoding='utf-8')
    assert json.loads(read('dlc_load.json'))==dict(disabled_dlcs=[],enabled_mods=['mod/sihai.mod'])
    engine,raw=read('engine.txt'),read('events.txt')
    assert 'sihaiwater' in engine and 'shlab' not in engine and 'SHLAB' not in raw
    assert 'Workshop missing-file messages (IDs omitted) = 26' in engine
    assert 'Other nonempty lines = 0' in engine
    ref=(ROOT.parent/'followup'/'X6'/'events.txt').read_text(encoding='utf-8')
    for s in [raw,ref]:
        assert 'v4.6.2' in s and 'random=1212326041' in s and 'Specified Seed: 68639441' in s
    calls=read('observations.txt').splitlines()
    assert len(calls)==19 and calls[0]==calls[2] and calls[1]=='fast_forward 1080'
    assert calls[5:9]==calls[10:14]==calls[15:] and calls[9]==calls[14]=='fast_forward 360'
    assert calls[8]=='effect log = "SHLIVE Y5 snapshot"'
    lines=re.findall(r'\[(22\d\d\.\d+\.\d+)\].*?SHLIVE Y5 (.+)',raw)
    assert len(lines)==raw.count('SHLIVE')
    assert lines[:2]==[('2200.1.1','isolated'),('2203.1.1','isolated')]
    end=lines.index(('2203.1.1','end'))
    assert all(t=='2203.1.1' for t,_ in lines[1:end])
    groups={k:[] for k in ['active','speaker','deficit','contact']}
    for _,msg in lines[2:end]:
        k,x=msg.split(' ',1)
        assert x and x not in groups[k]
        groups[k].append(x)
    assert set(groups['speaker'])<=set(groups['active'])
    assert set(groups['deficit']+groups['contact'])<=set(groups['speaker'])
    assert len(groups['active'])==7 and len(groups['speaker'])==6
    assert not groups['deficit'] and not groups['contact']
    rest=lines[end+1:]
    annual={}
    for year in [2203,2204,2205]:
        stamp=f'{year}.1.1'
        stop=rest.index((stamp,'snapshot'))
        annual[year]=data={k:dict(projects=[]) for k in groups['active']}
        for t,msg in rest[:stop]:
            assert t==stamp
            kind,value=msg.split(' ',1)
            if kind=='actor':
                country,gov=value.rsplit(' ',1)
                assert 'government' not in data[country] and gov
                data[country]['government']=gov
            elif kind in ('home','scout','bridge','guard','hold'):
                assert 'priority' not in data[value]
                data[value]['priority']=kind
            else:
                assert kind in ('site_test','frontier_fit','frontier_poor','home_fit','home_poor')
                assert kind not in data[value]['projects']
                data[value]['projects'].append(kind)
        assert all(len(v)==3 for v in data.values())
        rest=rest[stop+1:]
    assert not rest
    assert all(len({annual[y][n]['government'] for y in annual})==1 for n in data)
    transitions=[sum(a[n]['priority']!=b[n]['priority'] for n in a)
                 for a,b in zip(list(annual.values()),list(annual.values())[1:])]
    assert transitions==[5,4]
    def orders(text):
        hits=re.findall(r'\[(22\d\d\.\d+\.\d+)\].*? (SIHAI .+)',text)
        assert len(hits)==text.count(' SIHAI ')
        return hits
    actions=orders(raw)
    before=[(t,m) for t,m in actions if int(t.split('.')[0])<2203]
    old=orders(ref)
    missing=[r for r in old if r not in before]
    assert len(old)==7 and len(before)==5 and before==[r for r in old if r not in missing]
    assert missing==[('2202.6.22','SIHAI PROJECT MINING VERIFIED'),('2202.10.7','SIHAI PROJECT ORBITAL STABLE')]
    assert len(actions)==15 and sum(x=='SIHAI ORDER ACCEPT' for t,x in actions)==4
    assert sum(x.startswith('SIHAI PROJECT ') for t,x in actions)==10
    assert ('2203.12.12','SIHAI ORDER RELEASED') in actions
    return dict(days=1800,galaxy=68639441,qa=False,at_day_1080=groups,receipts=actions,
                previous_X6=old,first_1080_days=before,same_as_previous=before==old,
                only_in_X6=missing,snapshots=annual,changed_priorities=transitions)
if __name__=='__main__':
    if not __debug__:raise SystemExit('Keep Python assertions enabled')
    print(json.dumps(check(),ensure_ascii=False,indent=2))
