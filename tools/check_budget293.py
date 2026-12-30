"""Trace a delayed military assessment to sampled navy budgets in one observer game.

python3 -IB tools/check_budget293.py OBSERVER [--log game.log]
No causal inference from display names, a later trigger or the absence of a sample.
"""
from argparse import ArgumentParser
from collections import Counter
from pathlib import Path
import re
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
from check_collection_log79 import EFFECT
from check_engine_scopes import statements
from check_follow289 import analyse
from check_naval286 import check_source
from check_trial293 import ASSESS, MIL, candidate, validate_assessments
from observe_hold293 import ANCHOR, HOLD, instrument
from prepare_dpe46 import compact, need
from prepare_market133 import NAVAL
from review_decisions import date, read_campaign

READ = re.compile(r'SIHAI155 READ intel_(alloys|minerals|food_base|food) country=(.+)')
PAID = re.compile(r'SIHAI142 NAVY paid (alloys|minerals|food) country=(.+)')
FILES = dict(alloys='01_alloys_budget', minerals='00_minerals_budget',
             food='stellarai_strategy_budgets', food_base='00_food_budget')
OP = 'events/sihai_operation92.txt'
EVAL = re.compile(re.escape(MIL)+r':(\d+) @ scripted effect sh_assess_visible at file: '+
                  re.escape(OP)+r' line: (\d+)\. ')
HOLD_SITE = r' @ scripted effect stellarai_ship_resource_market_purchase at '


def gates(mod):
    """Evaluate the actual diagnostic if/else chain at every bid and gate mask."""
    src = check_source(mod)
    need(src.count(ANCHOR+HOLD)==1 and instrument(src.replace(HOLD,''))==src,
         'Misplaced naval diagnostic')
    body = re.sub(r'log = "SIHAI293 HOLD (\w+) country=[^"]+"', r'log = \1', HOLD)
    root, = statements(mod, NAVAL, extract=lambda _:body)
    pre, *branches = root[1]
    (bid,) = pre[1]
    need(root[0]=='if' and pre[0]=='limit' and bid[0]=='check_variable' and
         [s[0] for s in branches]==['if']+['else_if']*4+['else'], 'Changed bid check')
    which, value = bid[1]
    need(which[:2]==('which','sh142_bid') and value[0]=='value' and value.operator=='=', 'Bid equality')
    labels = ('yard','foundation','upkeep','recovery','rare')
    for mask in range(128):
        facts = dict(sh150_muster_yard=not (mask & 1), stellarai_foundation_ready=not (mask & 2),
                     stellarai_war_economy_sustainable=not (mask & 4),
                     stellarai_basic_econ_recovery_needed=bool(mask&8))
        deficits = {k for j,k in enumerate(('volatile_motes','exotic_gases','rare_crystals'),4)
                    if mask & (1<<j)}
        def passes(row):
            k,v,_ = row
            if k=='limit': return all(map(passes,v))
            if k=='OR': return any(map(passes,v))
            if k=='has_deficit': return v in deficits
            return facts[k]==(v=='yes')
        first = next((k for k,bits in zip(labels,(1,2,4,8,112)) if mask & bits), 'unknown')
        for motive in range(1,11):
            reason = None
            if motive==int(value[1]):
                for k,items,_ in branches:
                    if k=='else' or passes(items[0]):
                        tag,reason,_ = items[-1]
                        need(tag=='log', 'Missing wait reason')
                        break
            need(reason==(first if motive==7 else None), str((mask,motive,reason)))
    line = ('[2225.5.9] Log effect, '+NAVAL+':759'+HOLD_SITE+'file: events/example.txt line: 215. '
            'SIHAI293 HOLD foundation country=A')
    need(EFFECT.search(line) and not EFFECT.search(line.replace(NAVAL,'wrong.txt')) and
         not EFFECT.search(line.replace('Log effect','Log trigger')), 'Bad log filter')
    print('128 种经济条件 × 10 类申请。仅普通军情申请记录首个不满足的条件。')


def trace(rows, pair, finish, stop, verdict):
    """Stop at a new operation on this pair, another assessment or expiration."""
    actor,peer = pair
    names = ' / '.join(pair)
    day = rows[finish][0]+2
    matches = []
    for j in range(finish+1,stop):
        when,line = rows[j]
        if when>day: break
        m=ASSESS.fullmatch(line)
        if when==day and m and m.groups()[1:]==pair:
            matches.append((j,m[1]))
    if len(matches)!=1 or matches[0][1]!=verdict: return None
    idx=matches[0][0]
    tier=idx+1
    if tier<stop and rows[tier][1].startswith('SIHAI160 SIGNAL '): tier+=1
    if tier+1>=stop: return None
    attrs=[]
    for at,kind in ((tier,'tier'),(tier+1,'ethic')):
        when,line=rows[at]
        m=re.fullmatch('SIHAI162 VIEW '+kind+r' (\w+) '+re.escape(names),line)
        if when!=day or not m: return None
        attrs.append(m[1])
    reads,paid=[],[]
    for i in range(tier+2,stop):
        when,line=rows[i]
        if when>=day+240 or line.startswith('SIHAI228 INTEL '): break
        m=ASSESS.fullmatch(line)
        if m and m[2]==actor: break
        for rx,records in ((READ,reads),(PAID,paid)):
            entry=rx.fullmatch(line)
            if entry and entry[2]==actor and candidate(rows,i,actor)==(idx,peer,verdict):
                records.append((when,entry[1]))
    return (idx,tier,tier+1),attrs,reads,paid


def verify(mod,log,rows,chains):
    """Require the actual operation callback for the trio and the actual budget row."""
    n=validate_assessments(mod,log)
    need(n==sum(bool(ASSESS.fullmatch(line)) for _,line in rows),'Unparsed assessment')
    wanted={}
    for indices,_,_,_ in chains:
        for i in indices:
            need(rows[i] not in wanted, 'Overlapping assessments')
            wanted[rows[i]]=indices[0]
    sites={MIL:(mod/MIL).read_text(encoding='utf-8-sig').splitlines(),
           OP:(mod/OP).read_text(encoding='utf-8-sig').splitlines(),
           NAVAL:check_source(mod).splitlines()}
    for name in FILES.values():
        path='common/ai_budget/'+name+'.txt'
        sites[path]=(mod/path).read_text(encoding='utf-8-sig').splitlines()
    def source(path,num):
        need(0<int(num)<=len(sites[path]),'Invalid line number')
        return sites[path][int(num)-1]
    callers={}
    seen=Counter()
    for raw in log.read_text(encoding='utf-8-sig').splitlines():
        if not any(k in raw for k in ('. SIHAI155 READ intel_', '. SIHAI142 NAVY paid ',
                                      '. SIHAI240 ASSESS ', '. SIHAI162 VIEW ')): continue
        mark=EFFECT.search(raw)
        need(mark, 'Unparsed record')
        y,m,d=map(int,mark.groups()[:3])
        line=mark[4].strip()
        key=(360*y+(m-1)*30+d-1,line)
        if key in wanted:
            call=EVAL.search(raw)
            need(call and 'sh_assess_visible=yes' in compact(source(OP,call[2])),
                 'Wrong visibility callback')
            tag=' '.join(line.split()[:3 if line.startswith('SIHAI240') else 4])
            need('log = "'+tag+' ' in source(MIL,call[1]), 'View site mismatch')
            need(callers.setdefault(wanted[key],call[2])==call[2], 'Mixed calls')
        elif (read:=READ.fullmatch(line)):
            path='common/ai_budget/'+FILES[read[1]]+'.txt'
            call=re.search(r'Log trigger, file: '+re.escape(path)+r' line: (\d+)\. ',raw)
            need(call,'Unexpected budget file')
            src=source(path,call[1])
            need(all(s in src for s in ('factor = 1.10','sh128_ship_bias = yes',
                 'flag = sh_any_assessment value > 703',
                 'log = "SIHAI155 READ intel_'+read[1]+' country=[This.GetName]"')), 'Wrong budget line')
        elif (paid:=PAID.fullmatch(line)):
            call=re.search(re.escape(NAVAL)+r':(\d+)'+HOLD_SITE,raw)
            need(call and ' @ scripted effect stellarai_run_monthly_market at ' in raw and
                 'log = "SIHAI142 NAVY paid '+paid[1]+' country=' in source(NAVAL,call[1]), 'Wrong payment')
        else:
            need(not line.startswith(('SIHAI155 READ intel_', 'SIHAI142 NAVY paid ')), 'Unknown item')
            continue
        seen[key]+=1
    need(all(seen[key]==1 for key in wanted) and
         seen==Counter(r for r in rows if r in wanted or READ.fullmatch(r[1]) or PAID.fullmatch(r[1])),
         'Inconsistent timestamps or duplicate view')


def report(mod,log):
    rows=read_campaign(log,require_new_trial=True)[1]
    late=[]
    counts,_,issues=analyse(rows,late_reviews=late)
    chains=[]
    for pair,finish,stop,verdict in sorted(late,key=lambda item:item[1]):
        if verdict not in ('hold','defend'): continue
        result=trace(rows,pair,finish,stop,verdict)
        need(result, 'Missing or ambiguous day-two assessment')
        chains.append(result)
    verify(mod,log,rows,chains)
    print('结案后两天才观察到新军情',counts['later'],'其中本轮邻国评估',len(chains),
          '有同名预算读取',sum(bool(r) for _,_,r,_ in chains),'同名舰材付款',sum(len(p) for _,_,_,p in chains))
    if issues: print('询问配对另有未确认记录', dict(issues))
    for (j,_,_),attrs,reads,paid in chains:
        day,tag=rows[j]
        _,actor,peer=ASSESS.fullmatch(tag).groups()
        print(date(day),actor,'→',peer,*attrs, '预算读取',
              [(date(d),k,d-day) for d,k in reads], '付款', [(date(d),k) for d,k in paid])
    print('按显示名限单一候选，预算仅在前段采样。未记录不代表未评估，读取也不能证明造舰。')


def cases():
    a='SIHAI240 ASSESS hold country=A target=B'
    read='SIHAI155 READ intel_alloys country=A'
    paid='SIHAI142 NAVY paid food country=A'
    base=[(1,'close'),(3,a),(3,'SIHAI162 VIEW tier even A / B'),(3,'SIHAI162 VIEW ethic military A / B')]
    def check(*extra,stop=None):
        seq=base+list(extra)
        return trace(seq,('A','B'),0,stop or len(seq),'hold')
    need(check((11,read),(242,paid),(243,read))[2:]==([(11,'alloys')],[(242,'food')]),'Expiration')
    need(check((3,a)) is None, 'Multiple matching callbacks')
    need(not trace([(0,a)]+base+[(4,read)],('A','B'),1,6,'hold')[2], 'Older report')
    need(check((4,a.replace('=A','=Z')),(5,read))[2]==[(5,'alloys')], 'Another observer')
    for other in (a, a.replace('=B','=C'),'SIHAI228 INTEL begin A'):
        need(not check((4,other),(8,read))[2],'New evidence')
    need(not check((4,'new'),(8,read),stop=4)[2] and
         not check((8,read.replace('=A','=Z')))[2], 'Wrong operation or actor')


if __name__=='__main__':
    p=ArgumentParser(description=__doc__)
    p.add_argument('observer',type=Path)
    p.add_argument('--log',type=Path)
    opts=p.parse_args()
    cases()
    if opts.log: report(opts.observer,opts.log)
    else: gates(opts.observer)
