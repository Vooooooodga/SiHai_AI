"""Validate the scheduled follow-up tests from selected logs, without a game install."""
import json
import re
from decimal import Decimal as D
from pathlib import Path

ROOT = Path(__file__).resolve().parent
OLD = 'v0.26.0-rc.3'
NEW = 'study-observed-followup-1'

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
    for stamp,src,msg in re.findall(r'\[(22\d+\.\d+\.\d+)\] Log effect.*? (SHLAB X|SIHAI) (.+)',raw):
        y,m,d=map(int,stamp.split('.'))
        stream.append(((y-2200)*360+(m-1)*30+d-1,src,msg))
    assert len(stream)==raw.count('SHLAB X ')+raw.count(' SIHAI ')
    assert all(p[0]<=q[0] for p,q in zip(stream,stream[1:]))
    assert sum(msg=='isolated' for _,_,msg in stream)==1
    assert (3,'SHLAB X','level4') in stream and (3,'SHLAB X','Nemesis') in stream
    for role in ['customer 人类联邦 军事独裁制 失落行星','partner 联合贾克雷政权 极权主义 屹于巨人之肩']:
        assert (3,'SHLAB X',role) in stream
    groups={}
    for t,src,msg in stream:
        groups.setdefault(t,[]).append(msg if src=='SHLAB X' else '*'+msg)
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

def initial(g,mode,new):
    need(g,3,'isolated','level4','Nemesis')
    assert len([v for v in g[3] if v.startswith('register ')])==7
    assert [v.split()[1] for v in g[3] if v.startswith(('customer ','partner '))]==['人类联邦','联合贾克雷政权']
    absent(g,70,'controlled opinion')
    assert g[70].count('initial')==1 and 'simulated break' in g[70]
    assert any(x.startswith('*ASK ') for x in g[71])
    need(g,72,'sh_wait','sh_asking','contact','surplus')
    need(g,100,'sh_wait','sh_asking','expansion','locked')
    need(g,101,'*SPARE')
    need(g,103,'sh_spare','sh_report','sh_source','sh_due','expansion','locked')
    need(g,162,'free','senderFree','contact','surplus','sh_due','sh_source','waitPossible')
    need(g,164,{'normal':'both free','receiver':'receiver busy','sender':'sender busy'}[mode])
    if mode=='normal':
        need(g,165,'free','senderFree')
        need(g,166,'*FOLLOW UP')
        need(g,167,'sh_prompt','sh_followed','sh_scored')
        absent(g,167,'sh_due')
    else:
        assert not any('*FOLLOW UP' in g[d] for d in g if d<200)
        need(g,165,'sh_pace' if mode=='receiver' else 'senderBusy','senderFree' if mode=='receiver' else 'free')
        need(g,167,'sh_due')
        absent(g,167,'sh_followed','sh_scored')
    for d in [167,190,192]:
        assert ('sh_rx_open' in g[d])==(new and mode!='receiver')
    assert any(x.startswith('*UNRESOLVED ') for x in g[191])
    absent(g,207,'sh_rx_open')
    need(g,192,'sh_retry_local','expansion','locked')
    absent(g,192,'sh_report','sh_due','sh_spare','sh_commit')
    if mode=='normal':
        need(g,192,'sh_followed','sh_unmet','sh_prompt')
        absent(g,192,'sh_missed','sh_late_peer')
    elif new and mode=='receiver':
        absent(g,192,'sh_unmet','sh_missed','sh_late_peer','sh_scored')
    else:
        need(g,192,'sh_unmet','sh_missed','sh_late_peer','sh_scored')
        absent(g,192,'sh_followed','sh_prompt')

def control():
    a,u,g=load('X1')
    b,v,h=load('X2')
    assert a==dict(version=NEW,condition='normal') and b==dict(version=OLD,condition='normal')
    assert len(selection('X1'))==10 and selection('X1')==selection('X2')
    initial(g,'normal',True)
    initial(h,'normal',False)
    for q in (g,h):
        need(q,520,'second shock')
        need(q,552,'not eligible','balance','expansion','unlocked','permitted')
        absent(q,552,'monthly','canAsk','waitPossible')
        assert any(s.startswith('*ASK ') for s in q[570])
        assert any(s.startswith('*DECLINED ') for s in q[600])
        for d in [616,618,643,650]:
            absent(q,d,'sh_missed','sh_late_peer')
    assert [t for t,_,x in u if x=='sh_rx_open']==[167,190,192]
    assert [r for r in u if r[2]!='sh_rx_open']==v
    return dict(paired=['X1','X2'],matched=len(v),new_marker_days=[167,190,192],
        first_ask=71,answer=101,follow_up=166,review=191,second_rejected=552,next_ask=570,declined=600)

def matched(x,y,except_for):
    left,right=selection(x),selection(y)
    assert len(left)==10 and left.keys()==right.keys()
    assert sorted(k for k in left if left[k]!=right[k])==sorted(except_for)

def records(g):
    return {d:{
        'ledger':ledger(g[d]),
        'observations':[v for v in dict.fromkeys(g[d]) if v.startswith('sh_') or v in (
            'expansion','cooperation','unlocked','locked','permitted','free','senderFree',
            'senderBusy','surplus','contact','waitPossible','canAsk','monthly','balance','short')],
        'events':[v for v in g[d] if v.startswith('*') or v in (
            'native stance changed','native cooperative','controlled SPARE','not eligible','standard answer')]
    } for d in sorted(g) if d>70 and any(v.startswith('ledger ') for v in g[d])}

def check_second(g):
    need(g,475,'second shock')
    need(g,545,'sh_retry_local')
    absent(g,551,'sh_retry_local')
    need(g,552,'pre','expansion','unlocked','permitted','balance','monthly','sh_loss','sh_helped',
         'canAsk','contact','senderFree','surplus','standard answer','controlled SPARE','*SPARE')
    absent(g,552,'short','lowOpinion','known','not eligible')
    need(g,553,'sh_report','sh_spare','sh_source')
    assert ledger(g[552])['minerals']==820 and ledger(g[552])['trade']==180
    assert ledger(g[552])['net']<0
    assert ledger(g[553])==ledger(g[552])
    assert g[552].index('standard answer')<g[552].index('controlled SPARE')<g[552].index('*SPARE')

def check_qa():
    matched('X1','X3',['sihai_qa/common/scripted_effects/variant.txt','sihai_qa/events/contrast.txt'])
    matched('X3','X4',[])
    old=selection('X1')['sihai_qa/events/contrast.txt']
    setup=selection('X3')['sihai_qa/events/contrast.txt']
    assert old.count(b'shlab.11 days = 450')==1
    assert old.replace(b'shlab.11 days = 450',b'shlab.11 days = 405')==setup
    for n in ['X1','X2','X3','X4','X5']:
        qa='\n'.join(x.decode('utf-8-sig') for k,x in selection(n).items() if k.endswith('.txt'))
        assert re.findall(r'\bset_policy\s*=\s*{[^}]*option\s*=\s*(\w+)',qa)==['diplo_stance_expansionist']*2
        assert qa.count('reset_policy_cooldowns = yes')==3
        assert 'sh_consider =' not in qa and 'sh_cooperate =' not in qa
        assert qa.count('id = sihaiwater.2 ')==1 and 'id = sihaiwater.4 ' not in qa
        assert qa.count('flag = sh_helped@from days = 850')==1
        assert qa.count('sh_accept =')==1 and qa.count('id = sihaiwater.15')==1
        assert not re.search(r'flag\s*=\s*sh_(?:missed|prompt|late_peer|unmet|rx_open|scored|caution|commit|spare)(?:@|\s|})',re.sub(r'has_country_flag','condition',qa))

def switched(g):
    need(g,552,'native stance changed','native cooperative','*STANCE review opened')
    assert any(x.startswith('*COOPERATIVE ') for x in g[552])
    assert g[552].index('controlled SPARE')<g[552].index('native stance changed')<g[552].index('native cooperative')<g[552].index('*STANCE review opened')
    need(g,553,'cooperation','locked','sh_commit','sh_diplomatic_review')
    absent(g,553,'sh_caution','sh_missed','sh_unmet','sh_late_peer')
    need(g,650,'cooperation','locked','sh_commit')

def stayed(g):
    need(g,552,'*RESERVE')
    need(g,553,'expansion','unlocked','sh_caution','sh_missed','sh_unmet','sh_late_peer')
    assert all('native cooperative' not in q and 'native stance changed' not in q for q in g.values())
    need(g,650,'expansion','unlocked')

def busy():
    check_qa()
    a,u,g=load('X3')
    b,v,h=load('X4')
    assert a==dict(version=NEW,condition='receiver') and b==dict(version=OLD,condition='receiver')
    x=[r for r in u if r[0]<=190]
    assert x==[r for r in v if r[0]<=190] and len(x)==210
    assert not any(r[2]=='sh_rx_open' for r in x)
    initial(g,'receiver',True)
    initial(h,'receiver',False)
    check_second(g)
    check_second(h)
    switched(g)
    stayed(h)
    need(h,191,'*NO UPDATE')
    absent(g,191,'*NO UPDATE')
    need(g,597,'*STANCE first strain')
    need(g,657,'*STANCE lasting strain')
    # Elide only messages or flags specifically caused by a debit. Compare all
    # other recorded state up to and including delivery of the second message.
    def prior(z):
        p=z.index((552,'SHLAB X','controlled SPARE'))
        return [r for r in z[:p+1] if r[2] not in ('NO UPDATE','sh_missed','sh_late_peer','sh_unmet','sh_scored')]
    assert len(prior(u))==384 and prior(u)==prior(v)
    absent(g,618,'sh_unmet')
    need(h,618,'sh_unmet')
    for q in (g,h):
        need(q,617,'*FOLLOW UP')
        need(q,618,'sh_followed','sh_scored')
        absent(q,618,'sh_missed','sh_late_peer','sh_caution')
        need(q,643,'sh_unmet','sh_retry_local')
    assert ledger(g[552])==ledger(h[552])
    assert ledger(g[553])==ledger(h[553])
    assert all(records(g)[d]['ledger']==records(h)[d]['ledger'] for d in records(g))
    return dict(paired=['X3','X4'],identical_to_190=len(x),same_excluding_memory_to_second_answer=len(prior(u)),
                loss_day=70,receiver_busy_day=164,first_divergence=191,second_answer=552,
                observed_at=553,stance={'X3':'cooperative','X4':'expansionist'},
                first_review=597,follow_up=617,unresolved=642,lasting_strain=657)

def sender():
    matched('X3','X5',['sihai_qa/common/scripted_effects/variant.txt'])
    a,u,g=load('X5')
    assert a==dict(version=NEW,condition='sender')
    initial(g,'sender',True)
    check_second(g)
    stayed(g)
    need(g,191,'*NO UPDATE')
    need(g,617,'*FOLLOW UP')
    need(g,618,'sh_followed','sh_scored','sh_rx_open')
    absent(g,618,'sh_missed','sh_late_peer','sh_caution')
    need(g,643,'sh_unmet','sh_retry_local')
    _,v,h=load('X3')
    assert len([r for r in u if r[0]<164])==134
    assert [r for r in u if r[0]<164]==[r for r in v if r[0]<164]
    need(g,618,'sh_unmet')
    return dict(paired=['X3','X5'],busy_day=164,missed_day=191,second_answer=552,
        observed_at=553,stance={'X3':'cooperative','X5':'expansionist'})

def run():
    results=dict(free=control(),receiver=busy(),sender=sender())
    results['records']={n:records(load(n)[2]) for n in ['X1','X2','X3','X4','X5']}
    rows=results['records']
    assert all(len(x)==19 and x.keys()==rows['X3'].keys() for x in rows.values())
    for d in rows['X3']:
        assert rows['X3'][d]['ledger']==rows['X4'][d]['ledger']==rows['X5'][d]['ledger']
    return results

if __name__=='__main__':
    if not __debug__:raise SystemExit('Use Python without -O to keep the checks on')
    print(json.dumps(run(),default=str,ensure_ascii=False,indent=2))
