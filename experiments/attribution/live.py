"""Validate the local outcome tests from selected logs, without a game install."""
import json
import re
from decimal import Decimal as D
from pathlib import Path

ROOT = Path(__file__).resolve().parent
OLD = 'v0.26.0-rc.4'
NEW = 'study-local-outcomes-1'

def load(n):
    def read(name):
        return (ROOT/n/name).read_text(encoding='utf-8')
    assert read('launch.txt').splitlines()==['launcher_exit=0']
    assert read('entry.txt').splitlines()==[
        'mode=six matrix=6 ai=1 scheduler=1 threads_from_parent=0',
        'exit=0','verified=arm64-six-distance6-hooks57-clean-exit','SHUTDOWN complete']
    engine=read('engine.txt')
    assert 'shlab' in engine and 'sihaiwater' in engine
    assert 'Workshop missing-file messages (IDs omitted) = 26' in engine
    assert 'Other nonempty lines = 0' in engine
    assert json.loads(read('dlc_load.json'))==dict(disabled_dlcs=[],
        enabled_mods=['mod/sihai.mod','mod/sihai_qa.mod'])
    raw=read('events.txt')
    assert 'v4.6.2' in raw and 'random=1212325994' in raw and 'Specified Seed: 1411448905' in raw
    params=dict(x.split('=',1) for x in read('input.txt').splitlines())
    stream=[]
    for stamp,src,msg in re.findall(r'\[(22\d+\.\d+\.\d+)\] Log effect.*? (SHLAB Y|SIHAI) (.+)',raw):
        y,m,d=map(int,stamp.split('.'))
        stream.append(((y-2200)*360+(m-1)*30+d-1,src,msg))
    assert len(stream)==raw.count('SHLAB ')+raw.count(' SIHAI ')
    assert all(p[0]<=q[0] for p,q in zip(stream,stream[1:]))
    assert sum(msg=='isolated' for _,_,msg in stream)==1
    assert (3,'SHLAB Y','level4' if params['condition']=='timely' else 'level5') in stream and (3,'SHLAB Y','Nemesis') in stream
    for role in ['customer 人类联邦 军事独裁制 失落行星','partner 联合贾克雷政权 极权主义 屹于巨人之肩']:
        assert (3,'SHLAB Y',role) in stream
    groups={}
    for t,src,msg in stream:
        groups.setdefault(t,[]).append(msg if src=='SHLAB Y' else '*'+msg)
    return params,stream,groups

def selection(n):
    return {str(p.relative_to(ROOT/n)):p.read_bytes() for p in (ROOT/n).rglob('*')
        if p.is_file() and p.relative_to(ROOT/n).parts[0] in ('dlc_load.json','sihai_qa.mod','sihai_qa')}

def ledger(events):
    row,=[s for s in events if s.startswith('ledger ')]
    m,net,trade,energy,fleet=map(D,row.split()[1:])
    return dict(minerals=m,net=net,trade=trade,energy=energy,fleet=fleet)

def need(g,d,*tags):
    assert not set(tags)-set(g[d]),(d,'missing',set(tags)-set(g[d]),g[d])

def absent(g,d,*tags):
    assert not set(tags)&set(g[d]),(d,'unexpected',set(tags)&set(g[d]))

def records(g):
    return {d:{
        'ledger':ledger(g[d]),
        'observations':[v for v in dict.fromkeys(g[d]) if v.startswith('sh_') or v in (
            'expansion','cooperation','unlocked','locked','permitted','free','senderFree',
            'senderBusy','pact','defense','artificial pressure','above minus one','surplus','contact','waitPossible','canAsk','monthly','balance','short')],
        'events':[v for v in g[d] if v.startswith('*') or v in (
            'native stance changed','native cooperative','controlled SPARE','not eligible','standard answer')]
    } for d in sorted(g) if d>70 and any(v.startswith('ledger ') for v in g[d])}

def check_pair(a,b,condition):
    new,u,g=load(a)
    old,v,h=load(b)
    assert new==dict(version=NEW,condition=condition)
    assert old==dict(version=OLD,condition=condition)
    assert selection(a)==selection(b) and len(selection(a))==10
    qa='\n'.join(x.decode('utf-8-sig') for k,x in selection(a).items() if k.endswith('.txt'))
    assert re.findall(r'\bset_policy\s*=\s*{[^}]*option\s*=\s*(\w+)',qa)==['diplo_stance_expansionist']*2
    assert qa.count('reset_policy_cooldowns = yes')==3
    assert qa.count('sh_accept =')==1 and qa.count('id = sihaiwater.15')==1
    assert 'sh_consider =' not in qa and 'sh_cooperate =' not in qa
    assert not re.search(r'\bflag\s*=\s*sh_(?:missed|prompt|late_peer|unmet|useful|rx_open|scored|caution|commit|spare)(?:@|\s|})',qa)
    for z in (g,h):
        assert len([x for x in z[3] if x.startswith('register ')])==7
        need(z,70,'initial','simulated break')
        assert any(x.startswith('*ASK ') for x in z[71])
        need(z,72,'sh_wait','sh_asking','contact','surplus')
        need(z,101,'*SPARE')
        need(z,103,'sh_spare','sh_report','sh_source','sh_due','expansion','locked')
        need(z,475,'second shock')
        need(z,552,'pre','expansion','unlocked','permitted','balance','monthly','sh_loss','sh_helped',
             'canAsk','contact','senderFree','surplus','standard answer','controlled SPARE','*SPARE')
        absent(z,552,'short','lowOpinion','known','not eligible','sh_retry_local','sh_missed','pact','defense')
        need(z,553,'sh_report','sh_spare','sh_source')
        need(z,617,'*FOLLOW UP')
        need(z,618,'sh_followed','sh_scored')
        need(z,643,'sh_retry_local')
        assert ledger(z[552])['minerals']==820 and ledger(z[552])['trade']==180
        assert z[552].index('controlled SPARE')<z[552].index('*SPARE')
    assert ledger(g[552])==ledger(h[552])
    return u,v,g,h

def switched(z,d):
    need(z,d,'native stance changed','native cooperative','*STANCE review opened')
    assert any(x.startswith('*COOPERATIVE ') for x in z[d])
    assert z[d].index('controlled SPARE' if d==552 else '*FOLLOW UP')<z[d].index('native stance changed')<z[d].index('native cooperative')
    need(z,d+1,'cooperation','locked','sh_commit','sh_diplomatic_review')
    need(z,650,'cooperation','locked','sh_commit')
    assert [i for i,q in z.items() if 'native cooperative' in q]==[d]
def timely():
    u,v,g,h=check_pair('Y1','Y2','timely')
    for z in [g,h]:
        need(z,164,'both free')
        need(z,166,'*FOLLOW UP')
        need(z,167,'sh_followed','sh_prompt','sh_rx_open')
        assert any(m.startswith('*UNRESOLVED ') for m in z[191])
        need(z,192,'sh_retry_local','sh_followed','sh_prompt')
        need(z,545,'sh_retry_local')
        absent(z,551,'sh_retry_local')
        need(z,618,'sh_two_prompt')
        absent(z,552,'*RESERVE')
    absent(g,192,'sh_unmet')
    need(h,192,'sh_unmet')
    need(h,552,'sh_unmet')
    switched(g,552)
    for d in [553,618,650]:
        need(h,d,'expansion','unlocked','sh_unmet')
    assert all('native stance changed' not in x for x in h.values())
    need(g,597,'*STANCE first strain')
    need(g,657,'*STANCE lasting strain')
    return compare(u,v,g,h,191,'sh_unmet',[552,None])

def recovered():
    u,v,g,h=check_pair('Y3','Y4','recovered')
    for z in [g,h]:
        need(z,101,'*RESERVE')
        need(z,103,'artificial pressure','sh_caution')
        absent(z,105,'artificial pressure')
        need(z,149,'sh_report','sh_due')
        assert any(m.startswith('*RECOVERED ') for m in z[150])
        need(z,151,'above minus one')
        absent(z,151,'sh_due','sh_report','artificial pressure')
        assert not any('*FOLLOW UP' in q for d,q in z.items() if d<552)
        need(z,475,'hold to day 550')
        need(z,545,'sh_pace')
        absent(z,551,'sh_pace')
        absent(z,552,'sh_followed','sh_corrected','sh_missed','sh_unmet','sh_late_peer')
    need(h,151,'sh_useful')
    need(h,552,'sh_useful')
    absent(g,151,'sh_useful')
    absent(g,552,'sh_useful')
    need(g,552,'*RESERVE')
    need(g,553,'sh_caution','expansion','unlocked')
    absent(h,552,'*RESERVE')
    switched(g,617)
    switched(h,552)
    return compare(u,v,g,h,150,'sh_useful',[617,552])

def compare(u,v,g,h,last,marker,days):
    common=[x for x in u if x[0]<=last]
    assert common==[x for x in v if x[0]<=last]
    def through(s):
        return [x for x in s[:s.index((552,'SHLAB Y','controlled SPARE'))+1] if x[2]!=marker]
    assert through(u)==through(v)
    left,right=records(g),records(h)
    assert left.keys()==right.keys()
    different=[d for d in left if left[d]['ledger']!=right[d]['ledger']]
    changes={d:{field:v-right[d]['ledger'][field]
                for field,v in left[d]['ledger'].items() if v!=right[d]['ledger'][field]}
             for d in different}
    expected={} if marker=='sh_unmet' else {d:{'energy':D('-769')} for d in [616,618,643,650]}
    assert changes==expected,changes
    return dict(ledger_delta_new_minus_old=changes,rows=[len(u),len(v)],through_day=last,identical=len(common),omit=marker,
                matched_before_decision=len(through(u)),cooperative=days,
                sampled=len(left),ledger_differences=different,
                active_orders=[[d for d,src,m in s if src=='SIHAI' and m=='ORDER ACCEPT'] for s in (u,v)])

if __name__=='__main__':
    if not __debug__:raise SystemExit('Keep assertions enabled')
    summary=dict(timely=timely(),recovered=recovered())
    summary['records']={key:records(load(key)[2]) for key in ['Y1','Y2','Y3','Y4']}
    print(json.dumps(summary,default=str,ensure_ascii=False,indent=2))
