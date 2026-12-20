"""Replay and check the controlled horizon comparison. No external dependencies."""
from pathlib import Path
from decimal import Decimal as D
import json
import re
import sys

ROOT=Path(__file__).resolve().parent
sys.path.insert(0,str(ROOT.parent/'supply'))
from replay import audit, at, compare_files, financials
from runway import profile

DAYS=[*range(5,95,15), *range(95,135), *range(149,1260,15)]
def read(n,last):
    text=(ROOT/n/'events.txt').read_text(encoding='utf-8')
    assert text.count('SHLIVE scope')==1
    assert re.search(r'\[2200\.1\.4\].*SHLIVE scope',text)
    h,r,c,a,t=audit(n,last,ROOT)
    assert t==[d for d in DAYS if d<=last]
    assert all(sorted(r[d])==[1,2,3,4,5] for d in t)
    for i in h:
        assert [(d,k) for d,j,k in c if i==j and d<=97]==[(3,'picked'),(97,'unlock'),(97,'picked')]
    return h,r,c,a

def picks(c,i=4):
    return [d for d,j,k in c if j==i and k=='picked' and d>97]

def trades(c,i=4):
    return [(d,k) for d,j,k in c if j==i and k.startswith('trade')]

def balances(rows,days,i=4):
    return {d:{**at(rows[d][i]),'unity_stock':rows[d][i]['unitybank'][0]} for d in days}

def spent(rows,days):
    rec=[]
    for d in days:
        before=max(k for k in rows if k<d)
        after=min(k for k in rows if k>d)
        earlier,later=[rows[t][4]['unitybank'][0] for t in (before,after)]
        assert earlier>later
        rec.append(dict(pick=d,before_day=before,before=earlier,after_day=after,after=later))
    return rec

def pair():
    h,a,c,x=read('W1',1259)
    j,b,k,y=read('W2',1259)
    assert h==j and h[4]=='尤斯联合体'
    assert compare_files('W1','W2',ROOT)==8
    assert x==[(99,3,'switched'),(99,4,'horizon'),(174,3,'covered')]
    assert y==[(99,3,'switched'),(99,4,'switched'),(174,3,'covered'),(174,4,'covered')]
    assert trades(c)==[(101,'trade changed')]
    assert trades(k)==[(99,'trade changed'),(99,'trade goods')]
    assert picks(c)==[408,858]
    def before(n):
        raw=(ROOT/n/'events.txt').read_text(encoding='utf-8')
        lines=re.findall(r'\[(220\d\.\d+\.\d+)\].*?(SHLAB V .*)',raw)
        return lines[:lines.index(('2200.4.10','SHLAB V end'))+1]
    assert before('W1')==before('W2')
    f=profile(a[99][4])
    assert f['sensitivity']['10']['36']==['retain','wait']
    assert {'default','optional','free','legal','ready','queued','confirm'}<=set(a[99][4]['flags'])
    for d in DAYS:
        if d<=99: assert a[d]==b[d]
        if d>=100:
            assert 'lock' in b[d][4]['flags'] and 'goods' in b[d][4]['flags'] and 'free' not in b[d][4]['flags']
        if d>=102: assert 'unity' in a[d][4]['flags'] and 'free' not in a[d][4]['flags']
        if d>=100 and d<249: assert 'paused' in a[d][4]['flags'] and 'backoff' not in a[d][4]['flags']
        if d>=249: assert 'paused' not in a[d][4]['flags']
    assert at(b[121][4])['civil']-at(a[121][4])['civil']==D('20.02958')
    assert at(a[121][4])['unity']-at(b[121][4])['unity']==D('10.01479')
    assert at(b[254][4])['goods_stock']-at(a[254][4])['goods_stock']==D('100.37742')
    assert a[254][4]['unitybank'][0]-b[254][4]['unitybank'][0]==D('50.18870')
    assert picks(k)==[498,1188]
    assert len(before('W1'))==842
    assert all(picks(c,i)==picks(k,i) for i in (1,2,3,5))
    assert all(a[d][i]==b[d][i] for d in DAYS if d<314 for i in (1,2,3,5))
    sa,sb=spent(a,picks(c)),spent(b,picks(k))
    assert sa[0]['before']-sa[0]['after']==sb[0]['before']-sb[0]['after']==D('447.03608')
    assert sa[1]['before']-sa[1]['after']==sb[1]['before']-sb[1]['after']==D('605.03324')
    gaps={i:next((d for d in DAYS if a[d][i]!=b[d][i]),None) for i in h}
    sample=[99,121,254,404,419,494,509,854,869,1184,1199,1259]
    return dict(seed=1411448905,days=len(DAYS),end_day=DAYS[-1],countries=h,
        matching_before=len(before('W1')),first_difference=gaps,
        estimates_for_4=profile(a[99][4]),transactions={'W1':sa,'W2':sb},
        earlier_by_days=[m-n for n,m in zip(picks(c),picks(k))],
        policy={'W1':trades(c),'W2':trades(k)},supply={'W1':x,'W2':y},
        readings={'W1':balances(a,sample),'W2':balances(b,sample)})

def energy():
    h,r,c,a=read('W3',254)
    assert a==[(99,3,'switched'),(99,4,'reserve'),(99,5,'switched'),(174,3,'covered'),(174,5,'covered')]
    f4,f5=[financials(r[99][i]) for i in (4,5)]
    assert f4['after_energy']==D('15.35562') and f5['after_energy']==D('27.45420')
    for i in (4,5):
        assert {'ready','free','legal','optional','queued','default'}<=set(r[99][i]['flags'])
    assert profile(r[99][5])['sensitivity']['10']['36']==['retain','retain']
    assert 'unity' in r[102][4]['flags'] and 'goods' in r[102][5]['flags']
    assert trades(c,4)==[(101,'trade changed')] and trades(c,5)==[(99,'trade changed'),(99,'trade goods')]
    a1=(ROOT/'W1/sihai_qa/common/static_modifiers/qa.txt').read_text()
    a3=(ROOT/'W3/sihai_qa/common/static_modifiers/qa.txt').read_text()
    assert a3==a1.replace('-20 }','-20 country_base_energy_produces_add = -18 }')
    assert (ROOT/'W1/sihai_qa/events/assign.txt').read_bytes()==(ROOT/'W3/sihai_qa/events/assign.txt').read_bytes()
    return dict(four=f4,five=f5,orders=a)

def historical():
    # The previous runs lack the new permission and unity stock fields.
    matched={}
    for w,v in [('W1','V5'),('W2','V4'),('W3','V6')]:
        h,r,c,_=read(w,254)
        prev,obs,events,_,dates=audit(v)
        assert h==prev and c==events and len(dates)==54
        for d in dates:
            for i in h:
                for name in ['stocks','net','work','outside','policy']:
                    assert r[d][i][name]==obs[d][i][name],(w,v,d,i,name)
        matched[w]=v
    return matched

def residual(rows,i=4,start=99,end=599):
    events=[]
    last=start
    for d in sorted(rows):
        if not start<d<=end: continue
        new=(d-1)//30-(last-1)//30
        assert new in (0,1)
        a,b=rows[last][i],rows[d][i]
        diff=[t-s-u*new for s,t,u in zip(a['stocks'],b['stocks'],b['net'])]
        if any(k for k in diff):
            events.append(dict(start=last,through=d,monthly_count=new,goods=diff[0],energy=diff[1],
                          trade=diff[2],minerals=diff[3],alloys=diff[4]))
        last=d
    return events


def shock():
    assert compare_files('W4','W5',ROOT)==8
    _,left,_,_=read('W4',599)
    _,right,_,_=read('W5',599)
    assert all(left[d]==right[d] for d in left if d<=99)
    summaries={}
    for n,baseline in [('W4','W1'),('W5','W2')]:
        h,r,c,a=read(n,599)
        j,b,k,_=read(baseline,599)
        assert h==j
        for d in r:
            if d>99: continue
            for i in h:
                for field in ['stocks','net','unitybank','work','outside','policy']:
                    assert r[d][i][field]==b[d][i][field],(n,d,i,field)
        assert trades(c)==trades(k) and picks(c)==picks(k)
        raw=(ROOT/n/'events.txt').read_text()
        assert raw.count('SHLIVE shock')==1 and re.search(r'\[2200\.4\.11\].*SHLIVE shock 尤斯联合体',raw)
        for d in r:
            for i in h:
                flags=set(r[d][i]['flags'])
                if i!=4:assert 'shock' not in flags
                if d<=99:
                    assert {z:v for z,v in r[d][i].items() if z!='flags'}=={z:v for z,v in b[d][i].items() if z!='flags'}
                    assert flags-{'econfree','civil','military'}==set(b[d][i]['flags'])
            flags=set(r[d][4]['flags'])
            if d>=102:
                assert 'free' not in flags and 'optional' in flags and 'legal' in flags
                assert ('unity' if n=='W4' else 'goods') in flags
            if 101<=d<400: assert 'shock' in flags
            if d>400: assert 'shock' not in flags
            if n=='W5' and d>=179:assert 'costly' in flags
            if n=='W4' or d<174:assert 'costly' not in flags
        assert r[121][4]['net'][0]==b[121][4]['net'][0]-28
        assert r[164][4]['net'][0]<0 and r[599][4]['net'][0]>0
        assert a==([(99,3,'switched'),(99,4,'horizon'),(174,3,'covered')] if n=='W4' else
                   [(99,3,'switched'),(99,4,'switched'),(174,3,'covered'),(174,4,'exposed')])
        diffs=[e for e in residual(r) if e['goods']!=0]
        assert [(e['through'],e['goods']) for e in diffs]==[(179,100),(194,50)]+([(299,50)] if n=='W4' else [])
        if n=='W4':
            assert diffs[-1]['trade']==D('-134.74059') and diffs[-1]['monthly_count']==0
        def low(i):return min((q[4]['stocks'][i],d) for d,q in r.items() if d>99)
        summaries[n]=dict(actions=a,pick=picks(c),min_goods_and_day=low(0),min_trade_and_day=low(2),
                         unsourced_stock_movements=diffs,
                         samples=balances(r,[99,121,164,179,194,254,284,299,404,599]))
    assert summaries['W4']['min_goods_and_day']==(D('38.14832'),164)
    assert summaries['W5']['min_goods_and_day']==(D('78.23043'),164)
    return summaries

def standalone():
    """Require a new seed, production package only and scope receipts ten years apart."""
    def load(name):
        return (ROOT/'W6'/name).read_text(encoding='utf-8')
    events=load('events.txt')
    assert 'v4.6.2' in events and 'random=1212326041' in events
    assert 'Specified Seed: 68639441' in events
    assert json.loads(load('dlc_load.json'))==dict(disabled_dlcs=[],enabled_mods=['mod/sihai.mod'])
    engine=load('engine.txt')
    assert 'sihaiwater' in engine and 'shlab' not in engine and 'SHLAB' not in events
    assert 'Workshop missing-file messages (IDs omitted) = 26' in engine
    assert 'Other nonempty lines = 0' in engine
    for name in ['launch.txt','entry.txt']:
        assert load(name)==(ROOT/'W1'/name).read_text(encoding='utf-8')
    calls=load('observations.txt').splitlines()
    assert len(calls)==5 and calls[0]==calls[2] and calls[1]=='fast_forward 3600'
    logs=re.findall(r'\[(22\d\d\.\d+\.\d+)\].*?SHLIVE W6 (.+)',events)
    assert len(logs)==events.count('SHLIVE')
    assert logs[:2]==[('2200.1.1','isolated'),('2210.1.1','isolated')]
    assert all(d=='2210.1.1' for d,_ in logs[1:]) and logs[-1][1]=='end'
    end=[s for _,s in logs[2:-1]]
    hosts=[x[7:] for x in end if x.startswith('active ')]
    options=[x[7:] for x in end if x.startswith('option ')]
    assert hosts and all(hosts) and len(hosts)==len(set(hosts))
    assert set(options)<=set(hosts) and len(options)==len(set(options))
    assert len(end)==len(hosts)+len(options)+end.count('needs')+end.count('locked')
    assert len(hosts)==7 and not options and 'needs' not in end and 'locked' not in end
    assert 'SIHAI SUPPLY' not in events
    assert events.count('SIHAI ORDER ACCEPT')==14 and events.count('SIHAI PROJECT ')==39
    return dict(days=3600,seed=68639441,qa=False,active_at_end=hosts,unlocked_at_end=options,
                any_need_at_end='needs' in end,any_lock_at_end='locked' in end,
                supply_log_lines=events.count('SIHAI SUPPLY'),
                order_accept_lines=events.count('SIHAI ORDER ACCEPT'),
                project_lines=events.count('SIHAI PROJECT '))

def run():
    patch=(ROOT/'no-unity-cost.patch').read_text().splitlines()[2:]
    delta=[s for s in patch if s.startswith(('+','-'))]
    assert len(delta)==2 and delta[1].count('always = no ')==1
    assert delta[1][1:].replace('always = no ','')==delta[0][1:]
    return dict(pair=pair(),energy=energy(),repeated=historical(),shock=shock(),standalone=standalone())

if __name__=='__main__':
    if not __debug__:raise SystemExit('Assertions required')
    print(json.dumps(run(),ensure_ascii=False,indent=2,default=str))
