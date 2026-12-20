"""Offline replay of paired engine callbacks, excluding test fleets from production."""
from pathlib import Path
import json
import re
import sys

ROOT=Path(__file__).resolve().parent
sys.path.insert(0,str(ROOT.parent))
from design.check import day,audit,qa

DATES=[4,6,30,90,120,150,175,180,190,200,210,230,270,300,360,540,720]
def replay(n,stop=720):
    original=audit(n,[t for t in DATES if t<=stop],stop,ROOT)
    raw=(ROOT/n/'events.txt').read_text(encoding='utf-8')
    code=qa(n,ROOT)['sihai_qa/events/assign.txt'].decode()
    assert not re.search(r'sh_screen_learn|sihaiwater\.|set_policy|set_(timed_)?country_flag\s*=\s*(?:\{\s*flag\s*=\s*)?sh_|destroy_ship',code)
    ev=[(day(d),s) for d,s in re.findall(r'\[(\d+\.\d+\.\d+)\].*?SHLAB U ([^\n]+)',raw) if day(d)<=stop]
    assert not any(s in ('probe in completions','no arena','placed unknown') for t,s in ev)
    builds=[(t,role,pd) for t,i,role,pd in original['builds'] if i==1]
    assert [t for t,s in ev if s=='completion']==[t for t,_,_ in builds]
    waves=[t for t,s in ev if s=='1 wave 4']
    assert waves==([108,162] if n=='U2' else [108,164,220])
    if n!='U2':
        for spec in ('defenders 4','attackers 8'):
            assert [t for t,v in ev if v==spec]==waves
    payloads={t:[s for d,s in ev if t==d and s.startswith('placed ')] for t in waves}
    losses=[]
    iterator=iter(ev)
    for t,s in iterator:
        if s=='loss':
            tags=[]
            for d,tag in iterator:
                assert t==d and tag!='loss'
                if tag=='loss end': break
                tags.append(tag)
            else: raise ValueError('No end marker')
            losses.append((t,tags))
    assert len(losses)==sum(s=='loss end' for d,s in ev)
    sig=original['signals']
    reports=[d for d,s in sig if s=='witnessed']
    assert reports==[d for d,s in sig if s in ('first','review')]
    for d in reports:
        assert any(t==d and {'visible','attacker 4','war','detail','tagged attacker','tagged victim'}<=set(tags) for t,tags in losses)
    assert all('events/sihai_screen.txt' in line for line in raw.splitlines() if 'SIHAI SCREEN ' in line)
    return dict(ships=builds,losses=losses,signals=sig,callbacks=original['callbacks'],waves=payloads,
                checks={t:[s[6:] for d,s in ev if d==t and s.startswith('check ')] for t in DATES if t<=stop},
                policy={t:obs[1] for t,obs in original['observations'].items()},
                initial=original['observations'][4],hosts=original['hosts'])
def verify():
    fault=ROOT/'U1'
    assert 'Unexpected token: always' in (fault/'engine.txt').read_text()
    assert 'launcher_exit=0' in (fault/'launch.txt').read_text()
    assert 'exit=0' in (fault/'entry.txt').read_text().splitlines()
    assert 'SHLAB' not in (fault/'events.txt').read_text()
    orig=qa('U3',ROOT)
    for n in ['U4','U5','U6']:
        expected=orig.copy()
        f='sihai_qa/events/assign.txt'
        if n=='U4':
            assert expected[f].count(b'add_intel')==1
            expected[f]=expected[f].replace(b'add_intel = { who = event_target:tq_other amount = 100 }',b'# No additional intel for this control.')
        if n=='U5':
            assert expected[f].count(b'design = "NAME_SHLAB_rocket"')==8
            expected[f]=expected[f].replace(b'design = "NAME_SHLAB_rocket"',b'design = "NAME_SHLAB_beam"')
        assert qa(n,ROOT)==expected, n
    cases={n:replay(n) for n in ('U2','U3','U4','U5','U6')}
    positive=cases['U3']
    assert positive['signals']==[(164,'first'),(164,'witnessed'),(228,'review'),(228,'witnessed'),(252,'policy locked')]
    assert positive['callbacks']==[(252,1)]
    assert positive['ships']==[(113,'gunship','unobserved'),(233,'gunship','unobserved')]+[(t,'screen','found') for t in (413,473,533)]
    assert [t for t,tags in positive['losses']]==[164,228,234]
    assert set(positive['losses'][-1][1])>={'quiet','pending'}
    assert cases['U2']['signals']==[(185,'first'),(185,'witnessed')]
    assert len(cases['U4']['losses'])==6
    assert len(cases['U5']['losses'])==2
    for n,r in cases.items():
        assert r['hosts']==positive['hosts'] and r['initial']==positive['initial']
        for t,tags in r['losses']:
            assert {'tagged victim','attacker 4','attacker exists','tagged attacker','visible'}<=set(tags)
            if n!='U2': assert 'same system' in tags
            assert ('detail' in tags)==('war' in tags)==(n!='U4')
        for t,items in r['waves'].items():
            # Consecutive identical log lines are not reliable counters.
            assert set(items)=={'placed probe','placed beam' if n=='U5' else 'placed missile'}
        if n!='U3':
            if n!='U2': assert r['signals']==[]
            assert r['callbacks']==[] and r['ships']
            assert all(g=='gunship' and c=='unobserved' for d,g,c in r['ships'])
        for d,state in r['policy'].items():
            changed=(n=='U3' and d>=270)
            assert state['policy']==('strike_wing' if changed else 'battleline')
            assert state['lock']==('locked' if changed else 'unlocked')
            assert state['plan']==(['screen'] if changed else ['gunship'])
    # Match actual observed casualties, not just scheduled encounters or first-day state.
    def external(r):
        return [(t,[k for k in fields if k not in ('quiet','pending','seen')]) for t,fields in r['losses']]
    ablated=cases['U6']
    assert external(positive)==external(ablated)
    assert [x for x in positive['ships'] if x[0]<252]==[x for x in ablated['ships'] if x[0]<252]
    for t in DATES:
        if t<252:
            assert positive['policy'][t]==ablated['policy'][t]
    assert positive['waves']==ablated['waves']
    patch=(ROOT/'U6/disable.patch').read_text()
    assert [r for r in patch.splitlines()[2:] if r.startswith(('+','-'))]==[
        '-on_ship_destroyed_victim = { events = { sihaiwater.112 sihaiwater.114 } }',
        '+on_ship_destroyed_victim = { events = { sihaiwater.112 } }']
    assert ablated['ships']==[(d,'gunship','unobserved') for d,_,_ in positive['ships']]
    for name,days,count in [('U2',[185],6),('U4',[181,196,208,226,244,247],4),('U5',[177,199],4)]:
        assert [d for d,_ in cases[name]['losses']]==days
        assert len(cases[name]['ships'])==count
    for name in ['U1',*cases,'U7']:
        folder=ROOT/name
        assert (folder/'launch.txt').read_text().splitlines()==['launcher_exit=0']
        assert (folder/'entry.txt').read_text().splitlines()==[
            'mode=six matrix=6 ai=1 scheduler=1 threads_from_parent=0',
            'exit=0','verified=arm64-six-distance6-hooks57-clean-exit','SHUTDOWN complete']
        errors=(folder/'engine.txt').read_text().splitlines()
        extra=4 if name=='U1' else 0
        assert f'Other nonempty lines = {extra}' in errors
        assert 'Workshop missing-file messages (IDs omitted) = 26' in errors
    smoke=ROOT/'U7'
    assert json.loads((smoke/'dlc_load.json').read_text())==dict(disabled_dlcs=[],enabled_mods=['mod/sihai.mod'])
    engine=(smoke/'engine.txt').read_text()
    events=(smoke/'events.txt').read_text()
    assert 'sihaiwater' in engine and 'shlab' not in (engine+events).lower()
    assert all(k in events for k in ['v4.6.2','random=1212325994','Specified Seed: 1411448905'])
    assert re.findall(r'\[(220\d\.\d+\.\d+)\].*?SHLIVE U7 (.+)',events)==[
        ('2201.8.30','loaded'),('2201.12.15','player_out ai_in'),('2202.2.4','specials_out'),
        ('2202.3.27','eligible'),('2202.3.27','level4')]
    assert re.findall(r'\[(220\d\.\d+\.\d+)\].*?file: (events/\S+) line: \d+\. SIHAI (.+)',events)==[
        ('2201.10.8','events/sihai_orders.txt','ORDER ACCEPT'),
        ('2202.6.17','events/sihai_projects.txt','PROJECT MINING VERIFIED')]
    return cases

if __name__=='__main__':
    if not __debug__: raise SystemExit('requires assertions')
    print(json.dumps(verify(),ensure_ascii=False,indent=2))
