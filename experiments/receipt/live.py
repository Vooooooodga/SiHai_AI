"""Validate the passive update tests from selected logs, without a game install."""
import json
import re
from decimal import Decimal as D
from pathlib import Path

ROOT = Path(__file__).resolve().parent

def load(n):
    def read(name):
        return (ROOT/n/name).read_text(encoding='utf-8')
    assert read('launch.txt').splitlines()==['launcher_exit=133']
    assert read('entry.txt').splitlines()==[
        'mode=six matrix=6 ai=1 scheduler=1 threads_from_parent=0',
        'exit=133','verified=no']
    summary=read('exit-summary.txt').splitlines()
    assert all(key in summary for key in ['game_signal=5','shutdown_complete=absent',
        'guard_after_exit=pending','cause=undetermined','game_arch=arm64','hooks=57'])
    engine=read('engine.txt')
    assert 'shlab' in engine and 'sihaiwater' in engine
    assert 'Workshop missing-file messages (IDs omitted) = 26' in engine
    assert 'Other nonempty lines = 0' in engine
    assert json.loads(read('dlc_load.json'))==dict(disabled_dlcs=[],
        enabled_mods=['mod/sihai.mod','mod/sihai_qa.mod'])
    raw=read('events.txt')
    assert 'v4.6.2' in raw and 'random=1212325994' in raw and 'Specified Seed: 1411448905' in raw
    stream=[]
    for stamp,src,msg in re.findall(r'\[(22\d+\.\d+\.\d+)\] Log effect.*? (SHLAB Z|SIHAI) (.+)',raw):
        y,m,d=map(int,stamp.split('.'))
        stream.append(((y-2200)*360+(m-1)*30+d-1,src,msg))
    assert len(stream)==raw.count('SHLAB ')+raw.count(' SIHAI ')
    assert all(p[0]<=q[0] for p,q in zip(stream,stream[1:]))
    assert sum(msg=='isolated' for _,_,msg in stream)==1
    assert (3,'SHLAB Z','level5') in stream and (3,'SHLAB Z','Nemesis') in stream
    for role in ['customer 人类联邦 军事独裁制 失落行星','partner 联合贾克雷政权 极权主义 屹于巨人之肩']:
        assert (3,'SHLAB Z',role) in stream
    groups={}
    for t,src,msg in stream:
        groups.setdefault(t,[]).append(msg if src=='SHLAB Z' else '*'+msg)
    return stream,groups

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


def check(n):
    rows,g=load(n)
    assert n=='Z1'
    duration=12
    qa='\n'.join(x.decode('utf-8-sig') for k,x in selection(n).items() if k.endswith('.txt'))
    assert len(selection(n))==10
    assert re.findall(r'\bset_policy\s*=\s*{[^}]*option\s*=\s*(\w+)',qa)==['diplo_stance_expansionist']*2
    assert qa.count('sh_accept =')==1 and qa.count('id = sihaiwater.15')==1
    assert 'sh_consider =' not in qa and 'sh_cooperate =' not in qa
    assert 'sihaiwater.120' not in qa
    assert re.findall(r'\bflag\s*=\s*sh_pace\s+days\s*=\s*(\d+)',qa)==['75','12']
    assert not re.search(r'\bflag\s*=\s*sh_(?:rx_open|rx_attempt|deferred|followed|scored|received|commit|caution|report|source|due)(?:@|\s|})',qa)
    assert f'receiver slot {duration}' in qa
    assert 'no slot' not in g.get(615,[])
    assert sum(x.startswith('register ') for x in g[3])==7
    need(g,70,'initial','simulated break')
    assert any(x.startswith('*ASK ') for x in g[71])
    need(g,101,'*SPARE','*RESERVE')
    assert any(x.startswith('*RECOVERED ') for x in g[150])
    need(g,475,'second shock','hold to day 550')
    need(g,552,'expansion','unlocked','canAsk','contact','senderFree','surplus','standard answer','controlled SPARE','*SPARE','*RESERVE')
    need(g,615,f'receiver slot {duration}')
    need(g,616,'sh_report','sh_spare','sh_due','sh_caution','senderFree','expansion','unlocked')
    need(g,643,'sh_retry_local')
    if duration:
        need(g,616,'sh_pace')
    else:
        need(g,616,'free')
    for d in [618,628,636,638,643,650,656]:
        absent(g,d,'sh_missed','sh_late_peer')
    need(g,617,'*FOLLOW UP','*UPDATE HELD')
    for d in (618,626,628,636):
        need(g,d,'sh_report','sh_source','sh_spare','sh_followed','sh_prompt','sh_scored',
             'sh_deferred','sh_deferred@from','sh_rx_attempt','expansion','unlocked')
        absent(g,d,'sh_caution','sh_rx_open','sh_commit','sh_due','cooperation')
        if d<627:
            need(g,d,'sh_pace')
            absent(g,d,'free')
        else:
            need(g,d,'free')
            absent(g,d,'sh_pace')
    assert g[637][:4]==['*UPDATE REVIEW','native stance changed','native cooperative','*STANCE review opened']
    assert g[637][4].startswith('*COOPERATIVE ')
    for d in [638,641,643,650,656]:
        need(g,d,'sh_pace','sh_followed','sh_prompt','sh_scored','cooperation','locked','sh_commit')
        absent(g,d,'sh_deferred','sh_deferred@from','free','sh_due','sh_two_prompt')
    absent(g,643,'sh_report','sh_rx_attempt')
    for marker,day in (('*UPDATE HELD',617),('*FOLLOW UP',617),('*UPDATE REVIEW',637),
                       ('native stance changed',637),('native cooperative',637)):
        assert [d for d,_,m in rows if m==marker.lstrip('*')]==[day]
    assert max(g)==656 and sum(x=='no slot' for _,_,x in rows)==0
    return rows,g

def report():
    rows,g=check('Z1')
    raw=(ROOT.parent/'attribution/Y3/events.txt').read_text(encoding='utf-8')
    previous=[]
    for stamp,src,msg in re.findall(r'\[(22\d+\.\d+\.\d+)\] Log effect.*? (SHLAB Y|SIHAI) (.+)',raw):
        y,m,d=map(int,stamp.split('.'))
        previous.append(((y-2200)*360+(m-1)*30+d-1,src.replace('SHLAB Y','SHLAB Z'),msg))
    assert (617,'SHLAB Z','native cooperative') in previous
    def before(s):return [x for x in s if x[0]<615]
    assert before(rows)==before(previous)
    def accounts(s):return {d:m for d,_,m in s if m.startswith('ledger ')}
    old,new=accounts(previous),accounts(rows)
    assert len(old)==25 and old.keys()<=new.keys()
    assert len(before(rows))==495
    delta=[d for d in old if old[d]!=new[d]]
    assert not delta
    return dict(scope='Isolated controlled run. Exit FAILED. Historical Y3 differs in both QA and version.',
        exit_code=133,clean_exit=False,game_signal=5,shutdown_verified=False,
        historical_identical_before_slot=len(before(rows)),shared_ledger_days=len(old),
        differing_ledger_days=delta,comparison={'Y3_without_slot':617,'Z1_short_slot':637},
        observed=records(g),not_run=['Z2','Z3','Z4'])

if __name__=='__main__':
    if not __debug__:raise SystemExit('Keep Python assertions enabled')
    print(json.dumps(report(),default=str,ensure_ascii=False,indent=2))
