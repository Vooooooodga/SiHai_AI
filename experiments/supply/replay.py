"""Reassemble dated policy callbacks and country accounts. No live game access."""
from pathlib import Path
from decimal import Decimal as D
import json
import re
ROOT=Path(__file__).resolve().parent
def stamp(value):
    y,m,d=map(int,value.split('.'))
    return (y-2200)*360+(m-1)*30+d-1

def extract(n,root=ROOT):
    def read(name): return (root/n/name).read_text(encoding='utf-8')
    raw=read('events.txt')
    assert read('launch.txt').splitlines()==['launcher_exit=0']
    assert read('entry.txt').splitlines()==[
        'mode=six matrix=6 ai=1 scheduler=1 threads_from_parent=0','exit=0',
        'verified=arm64-six-distance6-hooks57-clean-exit','SHUTDOWN complete']
    mods=['mod/sihai.mod'] if n=='V7' else ['mod/sihai.mod','mod/sihai_qa.mod']
    assert json.loads(read('dlc_load.json'))==dict(disabled_dlcs=[],enabled_mods=mods)
    assert 'v4.6.2' in raw
    engine=read('engine.txt')
    assert 'sihaiwater' in engine and ('shlab' in engine)==(n!='V7')
    assert 'Workshop missing-file messages (IDs omitted) = 26' in engine
    if n=='V2':
        assert 'Invalid macro entry in sh_sup_assess' in engine and 'Other nonempty lines = 1' in engine
        assert 'Specified Seed' not in raw and 'SHLAB V' not in raw
        return
    assert 'Other nonempty lines = 0' in engine
    assert 'random=1212325994' in raw and 'Specified Seed: 1411448905' in raw
    if n=='V7':
        assert 'SHLAB' not in raw and 'SIHAI SUPPLY' not in raw
        lines=[(stamp(d),s) for d,s in re.findall(r'\[(220\d\.\d+\.\d+)\].*?SHLIVE V7 (.*)',raw)]
        assert lines[:2]==[(0,'isolated'),(1800,'isolated')] and lines[-1]==(1800,'end')
        countries=[s[7:] for d,s in lines if d==1800 and s.startswith('active ')]
        assert len(lines)==10 and len(set(countries))==len(countries)==7
        assert all(countries)
        assert raw.count('SHLIVE')==len(lines)
        return dict(days=1800,qa=False,active_at_end=countries,
            unlocked_at_end=0,need_at_end=False,lock_at_end=False,supply_log_lines=0,
            order_accept_lines=raw.count('SIHAI ORDER ACCEPT'),project_lines=raw.count('SIHAI PROJECT '))
    return [(stamp(d),src,s) for d,src,s in re.findall(r'\[(220\d\.\d+\.\d+)\].*?(SHLAB V|SIHAI SUPPLY) (.*)',raw)]

def audit(n,last=254,root=ROOT):
    log=extract(n,root)
    rows,hosts,changes,actions,ends={},{},[],[],[]
    current=None
    for d,src,s in log:
        if d>last:continue
        if src=='SIHAI SUPPLY':
            country,act=s.rsplit(' ',1)
            actions.append((d,next(k for k,v in hosts.items() if v==country),act))
            continue
        if s in ('level4','subjects 5'): continue
        if s=='end':
            assert current is None and len(rows[d])==5
            ends.append(d)
            continue
        index,payload=s.split(' ',1)
        i=int(index)
        if payload.startswith('host '):
            assert d==3 and i not in hosts
            hosts[i]=payload[5:]
        elif payload=='read':
            assert current is None and i not in rows.setdefault(d,{})
            current=(d,i)
            r=rows[d][i]={'flags':[]}
        elif payload=='done':
            assert current==(d,i)
            for k,w in [('net',5),('stocks',5),('policy',4),('work',5)]+([] if n=='V3' else [('outside',3)]):
                assert k in r and len(r[k])==w,(n,d,i,k)
            if n.startswith('W'): assert len(r['unitybank'])==1
            current=None
        elif payload in ('trade changed','trade goods','picked','unlock'):
            changes.append((d,i,payload))
        else:
            assert current==(d,i),(n,d,i,payload)
            bits=payload.split()
            k=bits[0]
            if k in ('net','stocks','policy','work','outside','unitybank'):
                assert k not in r
                r[k]=list(map(D,bits[1:]))
            else:
                assert len(bits)==1 and k not in r['flags']
                r['flags'].append(k)
    assert len(hosts)==5 and (3,'SHLAB V','level4') in log and (3,'SHLAB V','subjects 5') in log
    assert len(rows)==len(ends) and current is None and set(rows)==set(ends)
    return hosts,rows,changes,actions,ends

def compare_files(a,b,root=ROOT):
    def inputs(n):
        folder=root/n
        return {str(p.relative_to(folder)):p.read_bytes() for p in folder.rglob('*')
            if p.is_file() and (p.name=='dlc_load.json' or p.relative_to(folder).parts[0].startswith('sihai_qa'))}
    aa,bb=inputs(a),inputs(b)
    assert aa==bb and len(aa)>=8 and 'sihai_qa/events/assign.txt' in aa
    code=aa['sihai_qa/events/assign.txt'].decode()
    assert not re.search(r'\b(?:set_policy|set_trade_conversions|set_policy_cooldown|reset_policy_cooldowns|sh_sup_assess|sh_sup_schedule|sh_sup_forget)\s*=|sihaiwater\.|\b(?:flag|set_country_flag|remove_country_flag) = sh_',code)
    return len(aa)

def financials(r):
    g,e,*_=r['net']
    cost=r['outside'][0]
    energy=r['policy'][1]
    return dict(net_goods=g, net_energy=e, goods_in_store=r['stocks'][0], spending=cost,
        six_months=cost*6, policy_energy=energy, after_energy=e-energy, gain=energy/2,
        stress_before=g-cost/10, stress_after=g+energy/2-cost/10)

def at(r):
    return dict(civil=r['net'][0],energy=r['net'][1],unity=r['outside'][2],goods_stock=r['stocks'][0],
                energy_stock=r['stocks'][1],from_goods=r['policy'][0],from_energy=r['policy'][1],from_unity=r['outside'][1])

def report():
    pilot=extract('V1')
    assert sorted(d for d,_,v in pilot if v.endswith('trade changed'))==[30,31,32,35,35]
    extract('V2')
    hosts,rows,cb,act,times=audit('V3')
    assert times==[*range(5,95,15),*range(95,135),*range(149,255,15)]
    assert act==[] and (100,3,'trade goods') in cb
    assert all('confirm' in rows[65][i]['flags'] for i in (2,3))
    assert 'queued' in rows[98][3]['flags'] and 'goods' in rows[101][3]['flags']
    identical=compare_files('V4','V5')
    delta=(ROOT/'V5/disable-forecast.patch').read_text()
    assert [s for s in delta.splitlines()[2:] if s.startswith(('+','-'))]==['+            always = no']
    h,a,ca,aa,ta=audit('V4')
    k,b,cb,ab,tb=audit('V5')
    assert hosts==h==k and ta==tb==times
    assert aa==[(99,3,'switched'),(99,4,'switched'),(174,3,'covered'),(174,4,'covered')]
    assert ab==[(99,3,'switched'),(99,4,'reserve'),(174,3,'covered')]
    assert [(d,s) for d,i,s in ca if i==4 and s.startswith('trade')]==[(99,'trade changed'),(99,'trade goods')]
    assert [(d,s) for d,i,s in cb if i==4 and s.startswith('trade')]==[(101,'trade changed')]
    assert [ev for ev in ca if ev[1]!=4]==[ev for ev in cb if ev[1]!=4]
    for d in times:
        if d<=99: assert a[d]==b[d]
        for i in hosts:
            if i!=4: assert a[d][i]==b[d][i],(d,i)
    base=financials(a[99][4])
    assert 0<base['net_goods']<1 and base['goods_in_store']<base['six_months']
    assert base['stress_before']<0<base['stress_after'] and base['after_energy']>25
    assert financials(a[99][3])['net_goods'] < -1
    for d in times:
        x,y=a[d][4],b[d][4]
        ux,uy=at(x),at(y)
        if d>=100:
            assert {'goods','lock'}<=set(x['flags']) and 'free' not in x['flags']
        if d>=102: assert 'unity' in y['flags'] and 'free' not in y['flags']
        if d<=120: assert ux==uy
        assert ux['energy']==uy['energy'] and ux['energy_stock']==uy['energy_stock']
        assert x['work']==y['work'] and x['net'][2:]==y['net'][2:] and x['stocks'][1:]==y['stocks'][1:]
        if d>=121:
            assert ux['civil']-uy['civil']==ux['from_goods']>0
            assert uy['unity']-ux['unity']==uy['from_unity']>0
            assert ux['from_energy']==uy['from_energy']==ux['from_unity']==uy['from_goods']==0
    assert at(a[121][4])['from_goods']==D('20.02958') and at(b[121][4])['from_unity']==D('10.01479')
    assert at(a[254][4])['goods_stock']-at(b[254][4])['goods_stock']==D('100.37742')
    assert all('pressure' in q[209][4]['flags'] and 'pressure' not in q[224][4]['flags'] for q in [a,b])

    # A separate energy constraint. Spending can change stocks independently of income.
    def qa(n):
        return {str(p.relative_to(ROOT/n)):p.read_bytes() for p in (ROOT/n).rglob('*')
                if p.is_file() and (p.name=='dlc_load.json' or p.relative_to(ROOT/n).parts[0].startswith('sihai_qa'))}
    expect=qa('V4')
    f='sihai_qa/common/static_modifiers/qa.txt'
    expect[f]=expect[f].replace(b'-20 }',b'-20 country_base_energy_produces_add = -18 }')
    assert expect==qa('V6') and expect!=qa('V4')
    h6,r6,c6,a6,t6=audit('V6')
    assert h6==hosts and times==t6
    assert a6==[(99,3,'switched'),(99,4,'reserve'),(99,5,'switched'),(174,3,'covered'),(174,5,'covered')]
    assert (101,4,'trade changed') in c6 and 'unity' in r6[102][4]['flags']
    limited=financials(r6[99][4])
    for key in base:
        assert base[key]-limited[key]==(18 if key in ('net_energy','after_energy') else 0),key
    assert 10<limited['after_energy']<25
    assert r6[99][4]['flags']==a[99][4]['flags'] and r6[99][4]['work']==a[99][4]['work']
    assert at(a[99][5])['energy_stock']<180<at(r6[99][5])['energy_stock']
    assert financials(r6[99][5])['after_energy']>25
    return dict(environment='4.6.2, controlled single-player, one galaxy seed, 5 observed AI',dates=times,
        unforced_V7=extract('V7'),matched_inputs=identical,matched_other_countries=[1,2,3,5],observed=hosts,
        cases={n:dict(trade=[e for e in changes if e[2].startswith('trade')],supply=actions,
            forecast_day99=financials(rows[99][4]),
            country4={day:at(rows[day][4]) for day in (99,100,102,109,120,121,164,179,209,254)},
            country5_day99=at(rows[99][5])) for n,rows,changes,actions in
            [('V4',a,ca,aa),('V5',b,cb,ab),('V6',r6,c6,a6)]})

if __name__=='__main__':
    if not __debug__: raise SystemExit('assertions required')
    print(json.dumps(report(),ensure_ascii=False,default=str,indent=2))
