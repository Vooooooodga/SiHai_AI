"""One named missing-intel WATCH is one episode, never one per weight or scan."""
from collections import Counter, defaultdict
import re

if __package__:
    from .evidence_coverage import _pair
    from .evidence_inquiry import _lifetimes, REVIEWS
else:
    from evidence_coverage import _pair
    from evidence_inquiry import _lifetimes, REVIEWS


_EVENT = re.compile(r'SIHAI(?:166 (CLUE \w+|WATCH|PATH \w+|LOOK \w+|SIGHT|ALERT|REVIEW \w+|INQUIRY|DRY)'
                    r'|240 (LOOK fresh|ASSESS (?:defend|hold)|RECHECK \w+)) country=([^=]+) target=([^=]+)')
_PATH = dict(personnel='人手', funding='经费', energy_income='能源收入', busy='另有行动',
             context='关系条件', level='渗透等级', power='谍报能力', posting='派驻',
             closed='已结束', ready='已具备条件', unknown='未明')
_ALERTED = {'expired','rest','horizon','refresh','ambiguous','blocked','yard','priority','referred','station'}
_QUIET = {'insufficient','protected','occupied','spacing','rest_horizon','unselected'}


def _receipts(operations, named):
    """The paid question may outlive its WATCH. Do not restart its clock at completion."""
    receipts = {}
    for pair, events in operations.items():
        attempts = _lifetimes(events, {'opened'}, {'finished','cancelled'}, Counter())
        positions = {stamp:idx for idx,(stamp,_) in enumerate(events)}
        totals = Counter((d,kind if kind in ('opened','finished','cancelled') else 'review')
                         for (d,_),kind in events)
        for start,end,phase in attempts:
            d,i = start
            # Only this adjacency proves that the operation consumed a question.
            if totals[d,'opened']!=1 or named.get(i+1)!=(d,pair,'INQUIRY'):
                continue
            receipts[i+1] = None
            if phase != 'finished' or totals[end[0],'finished']!=1:
                continue
            position = positions[start]
            if positions[end]!=position+1 or position+2>=len(events):
                continue
            (day,idx),outcome = events[position+2]
            if day==end[0]+2 and outcome in REVIEWS and totals[day,'review']==1:
                receipts[i+1] = day,idx,outcome
    return receipts


def _decision(history, day, lo, hi, counts, *, direct=False):
    """Do not infer alert status from HOLD, DEFEND or a missing outcome."""
    records = [(i,k) for i,d,k in history if d==day and lo<i<hi]
    reviews = [(i,k[7:]) for i,k in records if k.startswith('REVIEW ')]
    alerts = [i for i,k in records if k=='ALERT']
    if len(reviews)!=1:
        return
    index,reason = reviews[0]
    if direct:
        # SIGHT calls sh166_report synchronously; a contested parity
        # marker may precede ALERT. A later review is not its receipt.
        contest = any(i==lo+1 and k=='CLUE contest' for i,k in records)
        if index != lo+1+int(contest)+len(alerts) or (contest and not alerts):
            return
    if reason in _ALERTED and alerts==[index-1]:
        counts['expired' if reason=='expired' else 'alert'] += 1
    elif reason in _QUIET and not alerts:
        counts['quiet'] += 1
        counts['insufficient'] += reason=='insufficient'


def _reversals(rows, by_pair):
    """Match observed reversals only, without inferring changes in unseen power."""
    marks = defaultdict(list)
    for i,(day,msg) in enumerate(rows):
        if m := re.fullmatch(r'SIHAI281 BORDER (first|repeat) country=([^=]+) target=([^=]+)',msg):
            pair = _pair(m[2]+' / '+m[3])
            if pair and pair==(m[2],m[3]):
                marks[pair].append((i,day,m[1]))
    if not marks:
        return []
    registered = Counter(s.split(' ',4)[-1] for _,s in rows if s.startswith('SIHAI243 ACTOR '))
    counts = Counter()
    for pair, history in marks.items():
        records = by_pair[pair]
        per_day = Counter(d for _,d,_ in history)
        previous = None
        for index,day,kind in history:
            counts[kind] += 1
            reads = [(i,k) for i,d,k in records if d==day and k.startswith('ASSESS ')]
            if (per_day[day]!=1 or len(reads)!=1 or reads[0][1]!='ASSESS defend'
                    or reads[0][0]>=index or any(registered[n]>1 for n in pair)):
                previous = None
                continue
            if (previous is not None and kind=='repeat' and 480<=day-previous<1080
                    and any(previous<d<day and k=='ASSESS hold' for _,d,k in records)):
                counts['linked'] += 1
                events = [k for _,d,k in records if d==day and (k=='ALERT' or k.startswith('REVIEW '))]
                if (len(events)==2 and events[0]=='ALERT'
                        and any(i>index and d==day and k=='ALERT' for i,d,k in records)
                        and events[1][7:] in _ALERTED-{'expired'}):
                    counts['alert'] += 1
            previous = day
    return [f"边境反超记录　首次 {counts['first']}，再次 {counts['repeat']}。同方向且中间追平 {counts['linked']}，"
            f"其中同日随后出现有效警报 {counts['alert']}。只能确认先后，无法据此认定唯一动因或实际造舰。"]


def report(rows):
    if not any(s.startswith(('SIHAI166 ','SIHAI240 ')) for _,s in rows):
        return []
    starts = [s for _,s in rows if s.startswith(('SIHAI START ','SIHAI NATIVE RESUME ','SIHAI COLLECTION '))]
    if (len(starts)!=2 or starts[0]!='SIHAI START 1.1.0 single player'
            or not re.fullmatch(r'SIHAI COLLECTION 1\.1\.0 RC[1-9]\d{0,3}',starts[1])
            or any(b[0]<a[0] for a,b in zip(rows,rows[1:]))):
        return ['军情观察需单一有序新局，不跨读档、重复开局或倒退日期配对。']
    by_pair, watches, operations = defaultdict(list), defaultdict(list), defaultdict(list)
    named = {}
    for i,(day,msg) in enumerate(rows):
        if msg.startswith('SIHAI120 PROBE '):
            action, _, names = msg[len('SIHAI120 PROBE '):].partition(' ')
            if pair := _pair(names):
                operations[pair].append(((day,i),action))
        elif m := _EVENT.fullmatch(msg):
            pair = _pair(m[3]+' / '+m[4])
            if not pair or pair!=(m[3],m[4]):
                continue
            kind = m[1] or m[2]
            named[i] = day,pair,kind
            by_pair[pair].append((i,day,kind))
            if kind=='WATCH':
                watches[pair[0]].append(i)

    paid = _receipts(operations,named)
    c, paths, seen = Counter(), Counter(), set()
    for stream in watches.values():
        dates = Counter(named[i][0] for i in stream)
        for n,index in enumerate(stream):
            day,pair,_ = named[index]
            clue = named.get(index-1)
            if not clue or clue[:2]!=(day,pair) or clue[2] not in ('CLUE unknown','CLUE stale'):
                continue
            if dates[day]!=1:
                c['ambiguous'] += 1
                continue
            c['watch'] += 1
            c['stale'] += clue[2]=='CLUE stale'
            seen.add(pair)
            history = by_pair[pair]
            stop = stream[n+1] if n+1<len(stream) else len(rows)
            active = [(i,t,k) for i,t,k in history if index<i<stop and t-day<385]
            path = [k[5:] for _,t,k in active if t-day==30 and k.startswith('PATH ')]
            if len(path)==1:
                paths[path[0]] += 1
            if rows[-1][0]>=day+120:
                c['due'] += 1
                looks = [(j,k[5:]) for j,t,k in active if t-day==120 and k.startswith('LOOK ')]
                if len(looks)==1 and looks[0][1] in ('fresh','unknown','reserved','incomparable'):
                    c['look'] += 1
                    j,look = looks[0]
                    c['look_'+look] += 1
                    # This retry exists only after day 120's unknown result.
                    # A day 241 trend review is a different question.
                    if look=='unknown' and any(i>j and t-day==120 and k=='RECHECK pending'
                                                for i,t,k in active):
                        c['later_pending'] += 1
                        results = {k[8:] for _,t,k in active if t-day==300 and k.startswith('RECHECK ')}
                        if len(results)>1:
                            c['ambiguous'] += 1
                        elif results and results <= {'unknown','reserved','incomparable','fresh'}:
                            c['later_'+results.pop()] += 1

            # Only one route can consume the original missing-fleet question.
            uses = [(i,t,k) for i,t,k in active if k in ('INQUIRY','SIGHT')]
            if len(uses)!=1:
                c['ambiguous'] += bool(uses)
                continue
            i,t,kind = uses[0]
            if kind=='SIGHT':
                c['sight'] += 1
                assessment = [k[7:] for j,d,k in active if j<i and d==t and k.startswith('ASSESS ')]
                if len(assessment)==1:
                    c[assessment[0]] += 1
                _decision(history,t,i,stop,c,direct=True)
            elif i in paid:
                c['paid'] += 1
                if not paid[i]:
                    continue
                d,j,result = paid[i]
                c['receipt'] += 1
                c['paid_'+result] += 1
                if result in ('hold','defend','recent'):
                    # A different direct observation on this day invalidates
                    # attributing its alert to the paid answer.
                    if not any(tick==d and k=='SIGHT' for _,tick,k in history):
                        _decision(history,d,i,j,c)

    reversals = _reversals(rows,by_pair)
    if not c['watch'] and not c['ambiguous']:
        return reversals+['没有具名缺报关注，不能用其他军力观察或匿名判断代替。']
    out = [f"缺报关注 {c['watch']} 次，涉及 {len(seen)} 个有向对象组合，过期 {c['stale']} 次。"
           f"满 120 天 {c['due']} 次，仍缺军情 {c['look_unknown']}，可比较 {c['look_fresh']}，"
           f"不可比较 {c['look_incomparable']}，已有调查 {c['look_reserved']}，无唯一复查记录 {c['due']-c['look']}。"]
    if paths:
        out.append('第 30 天的调查条件　'+'，'.join(f'{_PATH.get(k,k)} {n}' for k,n in paths.most_common())
                   +'。这是当天的检查结果，不能推断以后仍不具备条件。')
    if any(c['later_'+k] for k in ('pending','fresh','unknown','incomparable','reserved')):
        out.append(f"同对象第 300 天复查，登记等待 {c['later_pending']}，可比较 {c['later_fresh']}，仍未知 {c['later_unknown']}，"
                   f"不可比较 {c['later_incomparable']}，已有调查 {c['later_reserved']}。按每次关注去重，各阶段可重叠。")
    out.extend([
        f"独立读到同对象军情 {c['sight']} 次，其中具名防御判断 {c['defend']}，持平或占优 {c['hold']}。"
        f"同对象调查实际启动 {c['paid']} 次，结案后第 2 天有唯一复查 {c['receipt']} 次，"
        f"仍无军情 {c['paid_unknown']}，防御判断 {c['paid_defend']}，持平或占优 {c['paid_hold']}，沿用 {c['paid_recent']}。",
        f"同一观察链写入并通过初核的警戒 {c['alert']} 次，立即失效 {c['expired']} 次，"
        f"明确暂不追加警戒 {c['quiet']} 次，其中证据不足 {c['insufficient']} 次。冲突记录 {c['ambiguous']} 组。"
        "按国名和对象的方向匹配，重名、改名或缺行可能中断归因。没有记录不算拒绝。"
    ])
    return reversals+out
