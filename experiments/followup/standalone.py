"""Compare 3 years of the preview-only galaxy with earlier W6 receipts."""
from live import ROOT
import re,json

def check():
    folder=ROOT/'X6'
    def read(p):
        return (folder/p).read_text(encoding='utf-8')
    for name in ['entry.txt','launch.txt']:
        assert read(name)==(ROOT/'X1'/name).read_text(encoding='utf-8')
    assert json.loads(read('dlc_load.json'))==dict(disabled_dlcs=[],enabled_mods=['mod/sihai.mod'])
    engine,raw=read('engine.txt'),read('events.txt')
    assert 'sihaiwater' in engine and 'shlab' not in engine and 'SHLAB' not in raw
    assert 'Workshop missing-file messages (IDs omitted) = 26' in engine
    assert 'Other nonempty lines = 0' in engine
    ref=(ROOT.parent/'horizon'/'W6'/'events.txt').read_text(encoding='utf-8')
    for s in [raw,ref]:
        assert 'v4.6.2' in s and 'random=1212326041' in s and 'Specified Seed: 68639441' in s
    calls=read('observations.txt').splitlines()
    assert len(calls)==5 and calls[0]==calls[2] and calls[1]=='fast_forward 1080'
    lines=re.findall(r'\[(22\d\d\.\d+\.\d+)\].*?SHLIVE X6 (.+)',raw)
    assert len(lines)==raw.count('SHLIVE')
    assert lines[:2]==[('2200.1.1','isolated'),('2203.1.1','isolated')]
    assert lines[-1][1]=='end' and all(t=='2203.1.1' for t,_ in lines[1:])
    groups={k:[] for k in ['active','speaker','deficit','contact']}
    for _,msg in lines[2:-1]:
        k,x=msg.split(' ',1)
        assert x and x not in groups[k]
        groups[k].append(x)
    assert set(groups['speaker'])<=set(groups['active'])
    assert set(groups['deficit']+groups['contact'])<=set(groups['speaker'])
    assert len(groups['active'])==7 and len(groups['speaker'])==6
    assert not groups['deficit'] and not groups['contact']
    def orders(text):
        return [(t,m) for t,m in re.findall(r'\[(220[012]\.\d+\.\d+)\].*? (SIHAI .+)',text)]
    actions=orders(raw)
    assert len(actions)==raw.count(' SIHAI ')==7
    assert sum(x=='SIHAI ORDER ACCEPT' for t,x in actions)==2
    assert sum(x.startswith('SIHAI PROJECT ') for t,x in actions)==5
    assert actions==orders(ref)
    return dict(days=1080,galaxy=68639441,qa=False,at_end=groups,receipts=actions,
                previous_W6=orders(ref),same_as_previous=actions==orders(ref))
if __name__=='__main__':
    if not __debug__:raise SystemExit('Keep Python assertions enabled')
    print(json.dumps(check(),ensure_ascii=False,indent=2))
