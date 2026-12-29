"""Summarize only dated Sihai effects from the latest live new campaign.
No country names, account data, unrelated messages or saved games are output.
"""
from collections import Counter, defaultdict
from pathlib import Path
import argparse
import re

from check_collection_log79 import EFFECT, date_text


def date(value):
    stamp = tuple(map(int, value.split('.')))
    if len(stamp) != 3 or stamp[0] < 1 or not 1 <= stamp[1] <= 12 or not 1 <= stamp[2] <= 30:
        raise ValueError('需要游戏日期 YYYY.MM.DD')
    return stamp


def score_review(rows, choices):
    """Read only logged values, never infer a score from enacted policy."""
    # Some clients format numeric variables with separators. If the format
    # cannot be read unambiguously, don't count it as a zero or a decision.
    parsed=defaultdict(list)
    unreadable=0
    names=('none','domestic','research','frontier','exchange')
    for day,msg in rows:
        if not msg.startswith('SIHAI86 SCORES '):
            continue
        fields=msg.split(maxsplit=7)
        if len(fields)!=8 or not all(re.fullmatch(r'\d{1,6}(?:\.0+)?',v) for v in fields[2:7]):
            unreadable+=1
            continue
        *scores, pick = [int(v.split('.')[0]) for v in fields[2:7]]
        if pick>4 or pick!=([99999]+scores).index(max(99999,*scores)):
            unreadable+=1
            continue
        parsed[day,fields[7]].append((scores,names[pick]))
    if not parsed and not unreadable:
        return
    results=Counter()
    # The game logs nomination and national priority on different dates.
    # Require both sides to be unique within the same/next calendar day.
    # Never join a score to a later hearing by nearest available name.
    def stamp(day, country):
        y,m,d=day
        return (y*12+m)*30+d, country
    outcomes={stamp(*k):v for k,v in choices.items()}
    nominations=Counter({stamp(*k):len(v) for k,v in parsed.items()})
    last=stamp(rows[-1][0],'')[0]
    links=Counter()
    for k,records in parsed.items():
        t,name=stamp(*k)
        found=[u for u in (t,t+1) if (u,name) in outcomes]
        if len(records)!=1 or len(found)>1:
            links['多条记录，未配对']+=1
        elif not found:
            links['等待次日' if t==last else '两日内无对应方向']+=1
        else:
            u=found[0]
            observed=outcomes[u,name]
            if len(observed)!=1 or nominations[u-1,name]+nominations[u,name]!=1:
                links['多条记录，未配对']+=1
            else:
                links[('同日' if u==t else '次日')+('一致' if records[0][1]==observed[0] else '不同')]+=1
    for key,v in parsed.items():
        if len(v)!=1 or len(choices.get(key,()))>1:
            results['同日同名歧义']+=1
            continue
        scores,pick=v[0]
        if scores[2]>=100000:
            results['边疆达到评分门槛']+=1
        if pick=='frontier':
            results['边疆评分领先']+=1
        if scores[3]>=100000:
            results['交流达到评分门槛']+=1
        if pick=='exchange':
            results['交流评分领先']+=1
        if choices.get(key)==[pick]:
            results['同日方向一致']+=1
        elif key not in choices:
            results['无同日采纳记录']+=1
        else:
            results['同日方向不同']+=1
    print('常规评分与同日记录',dict(results),'无法可靠解读',unreadable)
    print('评分与两日内唯一同名方向',dict(links),'仅按日历日期及显示名关联，不证明因果。')


def holding_review(rows):
    """Count only complete callback blocks. Never equate completion with placement."""
    record=None
    pending=defaultdict(Counter)
    stats=Counter()
    sites=Counter()
    engine=Counter()
    for day,msg in rows:
        if not msg.startswith('SIHAI86 HOLDING '):
            continue
        text=msg[len('SIHAI86 HOLDING '):]
        start=re.fullmatch(r'(queued|unqueued|complete_callback) (.+ / .+)',text)
        if start or text=='agreement accepted':
            if record:
                stats['未闭合记录']+=1
            record=(day,start[1],start[2],[]) if start else None
        elif record and text=='end':
            then,phase,scope,lines=record
            record=None
            kinds=[v for v in lines if re.fullmatch(r'holding_\w+',v)]
            if then!=day or len(kinds)!=1:
                stats['跨日或类型不明']+=1
                continue
            if lines.count('sites begin')==lines.count('sites end')==1:
                a=lines.index('sites begin')
                b=lines.index('sites end')
                places=sum(x.startswith('occupied colony ') for x in lines[a+1:b])
                reads=sum(x.startswith('site built ') for x in lines[a+1:b])
                if a<b and places==reads:
                    sites[places]+=1
                else:
                    stats['殖民地统计不完整']+=1
            kind=kinds[0]
            queue=pending[scope]
            overlap=any(k!=kind and n>0 for k,n in queue.items())
            # Historical runs and unguarded buildings have no direct read.
            # Never turn their missing field into evidence of an empty queue.
            labels={'queue peer':'异类在建','queue self':'仅见同类在建','queue neither':'五类未见施工',
                    'finish present':'同类已建','finish not_seen':'未见同类已建'}
            marks=[v for v in lines if v in labels]
            if marks:
                if len(marks)!=1 or phase!={'queue':'queued','finish':'complete_callback'}[marks[0].split()[0]]:
                    stats['施工快照不一致']+=1
                elif phase=='queued':
                    engine[('有异类未收尾记录，' if overlap else '无异类未收尾记录，')+labels[marks[0]]]+=1
                else:
                    engine[labels[marks[0]]]+=1
            if phase=='queued':
                if overlap:
                    stats['同名地点另有异类未收尾记录']+=1
                if queue[kind]:
                    stats['同名地点同类未收尾']+=1
                queue[kind]+=1
            elif queue[kind]:
                queue[kind]-=1
                stats['已见入队及完工回调' if phase=='complete_callback' else '已见撤销']+=1
            else:
                stats['无对应入队']+=1
        elif record:
            record[3].append(text)
    if record:
        stats['末条未收齐']+=1
    if stats or pending:
        print('地产记录按国名和地点名关联',dict(stats),'未收尾',sum(sum(c.values()) for c in pending.values()))
        print('不同名、漏报或同名均可影响统计。完工回调本身不证明建造成功。')
    if engine:
        print('受监测的电脑地产在同一地点的施工与完工快照',dict(engine))
    if sites:
        print('每次完整回调中有地产的殖民地数及频次',dict(sites))


def inspect(log, version, observation, mid=None, end=None, bounded=False):
    segments = 0
    stamps = {}
    rows = []
    fresh = False
    previous = None
    with log.open(encoding='utf-8-sig', errors='replace') as f:
        for line in f:
            if not line.endswith('\n'):
                continue  # ignore a live write still in progress
            match = EFFECT.search(line.rstrip())
            if not match:
                continue
            day = tuple(int(x) for x in match.groups()[:3])
            msg = match[4].strip()
            # 0.80.4 used a substitution in a log string. The live client
            # printed PEACEwon$ and PEACElost$ without a separator.
            msg = re.sub(r'^SIHAI PEACE(settled|won|lost)\$ recorded$',r'SIHAI PEACE \1 recorded',msg)
            msg = re.sub(r'^SIHAI VASSALS80 requested(autonomy|shield|ballot|market|survey)\$$',
                         r'SIHAI VASSALS80 requested \1',msg)
            if msg.startswith(('SIHAI START ', 'SIHAI NATIVE RESUME ')):
                segments += 1
                fresh = msg == f'SIHAI START {version} single player'
                rows.clear()
                stamps.clear()
                previous = day
                backwards = False
            if fresh:
                if day < previous:
                    backwards = True
                rows.append((day, msg))
                # Fixed calendar checkpoints only. Don't extrapolate missing Jan 1s.
                timer = re.match(r'^\[(\d\d):(\d\d):(\d\d)\]', line)
                if timer and day[1:]==(1,1):
                    h,m,sec=map(int,timer.groups())
                    stamps.setdefault(day[0],h*3600+m*60+sec)
                previous = day
    if not fresh or backwards or not rows:
        raise ValueError('最近一段未确认是指定版本新局，或日期倒退')
    print('起止标记', date_text(rows[0][0]), date_text(rows[-1][0]), '进程内战局起点数',segments)
    if segments != 1:
        print('多战局进程，只作行为观察，不能验收独立新局。')
    if observation:
        if observation < rows[0][0] or observation > rows[-1][0]:
            raise ValueError('观察起点不在已记录的日期区间')
        if bounded:
            print('保守统计起点',date_text(observation),'，已在此前切换，实际切换日期不详。')
            print('此前四海记录数',sum(d < observation for d,_ in rows),'，全局汇总仍含这些记录。')
        else:
            print('人工报告的观察起点',date_text(observation),'，同日记录不能区分切换前后。')
        print('观察满50年的目标日期',date_text((observation[0]+50,*observation[1:])))
    for year, begin in sorted(stamps.items()):
        if (year-rows[0][0][0])%5 or year+5 not in stamps:
            continue
        if observation and (year,1,1)<=observation:
            continue
        elapsed=stamps[year+5]-begin
        if elapsed>0:
            print(f'{year} 至 {year+5} 年元旦日志间隔 {elapsed} 秒，包含暂停和切出时间')
    counts = Counter(m for _,m in rows)
    print('抽签完成 / 身份分配', counts['SIHAI80 CAST new game draw completed'], counts['SIHAI80 CAST assigned'])
    # Compare logged options for the same displayed name on the same day.
    # A repeated decision is ambiguous. Never join by row proximity alone.
    profiles = defaultdict(set)
    bilateral = set()
    choices = defaultdict(list)
    basis = defaultdict(set)
    options = defaultdict(set)
    first_clear = defaultdict(list)
    execution = defaultdict(list)
    master = Counter()
    campaigns = defaultdict(list)
    modes = defaultdict(list)
    for day, msg in rows:
        if msg.startswith('SIHAI EMERGENCY first clear '):
            first_clear[msg[len('SIHAI EMERGENCY first clear '):]].append(day)
        enacted=re.fullmatch(r'SIHAI PLAN ENACT (CIVIC|FIRM|LAB|PACT|SITE|CLAIM) (.+)',msg)
        if enacted:
            execution[enacted[2]].append((day,enacted[1]))
        parts = msg.split(maxsplit=3)
        if len(parts) != 4 or parts[0]!='SIHAI':
            continue
        _,kind,label,subject=parts
        key=day,subject
        if kind=='PROFILE' and re.fullmatch(r'[a-z_]+',label):
            profiles[key].add(label)
        if kind=='OPTION' and label=='bilateral':
            bilateral.add(key)
        if kind=='OPTION' and label in ('research','frontier','exchange'):
            options[key].add(label)
        if kind=='PRIORITY' and label in ('research','frontier','exchange','domestic'):
            choices[key].append(label)
        if kind=='BASIS' and label in ('ethic','authority','civic'):
            basis[key].add(label)
        if kind=='MASTER' and label in ('develop','recover','emergency','mobilize','war'):
            master[label]+=1
            modes[subject].append((day, label))
    print('主状态写入（含首次设定）',dict(master))
    # Use calendar days. An emergency can legitimately interrupt an earlier order.
    # This tracks recorded changes only, not the lifetime of queued engine tasks.
    def ordinal(d):
        return (d[0]*12+d[1])*30+d[2]
    edges, short, back = Counter(), Counter(), Counter()
    clear_windows=Counter()
    for actor,series in modes.items():
        for idx, ((then, old), (now, new)) in enumerate(zip(series, series[1:])):
            edge=old+'→'+new
            edges[edge]+=1
            if old=='emergency' and new!='emergency':
                evidence=[t for t in first_clear.get(actor,[]) if then <= t < now]
                clear_windows['前一月有首次平稳记录' if evidence and ordinal(now)-ordinal(evidence[-1])==30
                              else '缺少相邻记录或日期不符']+=1
            if ordinal(now)-ordinal(then)<=90:
                short[edge]+=1
                if idx and series[idx-1][1]==new and old!=new:
                    back[edge]+=1
    print('按显示名关联主状态（不含初次写入）',dict(edges))
    print('持续至多90天的已结束状态',dict(short),'其中回到前一种状态',dict(back))
    if clear_windows:
        print('已结束紧急状态',dict(clear_windows))
    # Count adjacent approvals only. These are not construction completions.
    approval_counts=Counter()
    for sequence in execution.values():
        for (d1,k1),(d2,k2) in zip(sequence,sequence[1:]):
            days=ordinal(d2)-ordinal(d1)
            if days==0:
                approval_counts['同日多次，无法区分重名']+=1
            elif days<151:
                approval_counts['151天内重复同类' if k1==k2 else '151天内换类']+=1
            else:
                approval_counts['间隔至少151天']+=1
    print('相邻项目批准记录',dict(approval_counts),'含初次批准合计',sum(map(len,execution.values())))
    print('危机与战争允许中断，仅凭时间间隔不能认定决策冲突。')
    # Require a reversed, unambiguous same-day pair. An unmatched receipt
    # is legitimate if only one participant is an eligible AI.
    receipts=Counter()
    unreadable=0
    mirror={'won':'lost','lost':'won','settled':'settled'}
    for day,message in rows:
        if not message.startswith('SIHAI86 PEACE '):
            continue
        m=re.fullmatch(r'SIHAI86 PEACE (won|lost|settled) (.+) / (.+)',message)
        if not m or message.count(' / ')!=1 or m[2]==m[3] or any(
                token in message for token in ('[Root.', '[From.')):
            unreadable+=1
            continue
        receipts[day,m[1],m[2],m[3]]+=1
    if receipts or unreadable:
        paired=sum(n==1 and receipts[day,mirror[result],b,a]==1
                   for (day,result,a,b),n in receipts.items())//2
        print('议和同日双向显示名吻合',paired,'对，其他单侧或重复记录',
              sum(receipts.values())-2*paired,'无法解读',unreadable)
        print('仅按显示名比对，不证明各对均有唯一战争，也不要求玩家一侧写入。')
    # A same-focus refresh is not a new strategic direction.
    relief=defaultdict(lambda:defaultdict(list))
    for day,message in rows:
        m=re.fullmatch(r'SIHAI86 RELIEF (monthly|review) (before|after) (energy|minerals|food|consumer_goods|none) (.+)',message)
        if m:
            relief[day,m[1],m[4]][m[2]].append(m[3])
    if relief:
        outcomes=Counter()
        for (_,source,_),pair in relief.items():
            a,b=pair['before'],pair['after']
            if len(a)!=1 or len(b)!=1:
                label='缺项或重名'
            elif b[0]=='none':
                label='无新重点'
            elif a[0]=='none':
                label='新增'
            else:
                label='保持' if a==b else '改选'
            outcomes[source,label]+=1
        print('紧急供给的复查来源与当日变化',dict(outcomes))
    score_review(rows,choices)
    holding_review(rows)
    groups=defaultdict(Counter)
    signals=Counter()
    for key, selected in choices.items():
        if len(selected)!=1:
            continue
        day,subject=key
        campaigns[subject].append(selected[0])
        # Keep a comparable first-eight-year window across public and diagnostic runs.
        if day[0] < rows[0][0][0]+8:
            groups[tuple(sorted(options[key]))][selected[0]]+=1
            signals.update(basis[key])
    for pool, totals in sorted(groups.items()):
        print('前八年同日另有记录的选项',pool,'所选方向',dict(totals))
    print('同日匹配标记（可重叠）',dict(sorted(signals.items())),'多次选择无法配对',sum(len(v)!=1 for v in choices.values()))
    late_gates=Counter()
    for key,selected in choices.items():
        if key[0][0]>=rows[0][0][0]+8 and len(selected)==1 and 'exchange' in options[key]:
            late_gates[selected[0]]+=1
    if late_gates:
        print('第九年起明确有交流选项时所选方向',dict(late_gates))
    if profiles:
        sample=defaultdict(Counter)
        for key,names in profiles.items():
            if len(names)!=1 or len(choices[key])!=1:
                continue
            group=(next(iter(names)),tuple(sorted(options[key])))
            sample[group][choices[key][0]]+=1
        for group, outcomes in sorted(sample.items()):
            print('预设出身与同日选项',group,'采纳',dict(outcomes))
        print('符合双边入口的记录',len(bilateral),'其中有交流选项且采纳交流',
              sum('exchange' in options[k] and choices[k]==['exchange'] for k in bilateral))
        print('出身不代表当前制度。相同的当日选项不能排除国力和局势差异。')
    print('各方向采纳次数', dict(Counter(x for series in campaigns.values() for x in series)))
    if mid is not None:
        start = observation or rows[0][0]
        if not start[0] < mid < end:
            raise ValueError('需要观察起始年 < 中期年 < 末期年')
        print('按人工设置年份统计，含起点当日，仅为日志记录，不能证明危机已发生。')
        for phase,lo,hi in [('前期', start, (mid,1,1)),('中期',(mid,1,1),(end,1,1)),('末期',(end,1,1),None)]:
            if rows[-1][0] < lo:
                continue
            def covers(day):
                return lo <= day and (hi is None or day < hi)
            decisions=Counter(v[0] for (d,_),v in choices.items() if covers(d) and len(v)==1)
            print(phase,date_text(lo),'至',date_text(hi)+'（不含）' if hi and hi <= rows[-1][0] else date_text(rows[-1][0])+'（截至）',
                  '方向',dict(decisions))
            phase_counts=Counter()
            for d,m in rows:
                if not covers(d): continue
                for marker in ('79 STELLAR planning active','85 VER subject review',' VASSALS80 requested',
                               ' VASSALS80 closed without settlement','79 DPE domestic shock','84 DPE interspecies crisis observed',
                               '79 COUNCIL','86 COVERT matched','78 COVERT nominated','78 COVERT observed finished',' WAR strategic review requested',
                               ' PEACE',' FRONT entered attack',' FRONT entered defence',' FRONT national hull lost',
                               ' FRONT exit',' REVIEW option','80 RATIFY','80 CAST assigned'):
                    prefix='SIHAI'+marker
                    if m==prefix or m.startswith(prefix+' '):
                        phase_counts[marker.strip()]+=1
            print(phase,'分类记录',dict(phase_counts))
    repeated=Counter()
    for series in campaigns.values():
        repeated.update('延续' if a==b else '换向' for a,b in zip(series,series[1:]))
    print('按显示名关联，重名或更名会影响统计',dict(repeated))
    print('选项只证明记录的条件相同，不证明情境相同或某项特质导致选择。')
    # A signing callback may be emitted from both ends. Do not count it
    # as a unique treaty or as proof of a four-seas decision.
    holding = Counter()
    for message,n in counts.items():
        match = re.fullmatch(r'SIHAI86 HOLDING (queued|unqueued|complete_callback)(?: .+)?', message)
        if match:
            holding[match[1]] += n
        if re.fullmatch(r'SIHAI86 PERSONALITY (?:created|separatist) (?:has_valid_ai_personality|is_gestalt|is_hive_empire|is_machine_empire) (?:yes|no)',message):
            print(message,n)
    if holding:
        print('宗主地产回调次数，不能单独证明建造成功',dict(holding))
    if counts.get('SIHAI86 CAST scheduled once'):
        print('首日潜伏者选角授权',counts['SIHAI86 CAST scheduled once'])
    for message,n in sorted(counts.items()):
        if re.fullmatch(r'SIHAI86 HIVE (?:colony|annex) [a-z_ ]+',message):
            print(message,n)
        if re.fullmatch(r'SIHAI87 WEIGHT (?:home|lab|edge|exchange) (?:ethic|civic|authority)',message):
            print(message,n,'候选加分次数，含落选')
        if re.fullmatch(r'SIHAI87 (?:BUDGET (?:influence|energy|income)|POST (?:occupied|unavailable|reserve|no_matching_relation))',message):
            print(message,n)
        if re.fullmatch(r'SIHAI86 EDGE (?:admitted|scout|expansion|colonization|scored)',message):
            print(message,n)
        if re.fullmatch(r'SIHAI86 (?:HOLDING (?:agreement accepted|end)|COVERT (?:(?:matched|unmatched) (?:chapter|finished|cancelled)|skipped [a-z_]+))',message):
            print(message,n)
        if re.fullmatch(r'SIHAI86 ASSIMILATION (?:insufficient (?:after|before) creation|positive growth below one)',message):
            print(message,n)
        if re.fullmatch(r'SIHAI(?: VASSALS80 (?:requested (?:autonomy|shield|ballot|market|survey)|closed without settlement)|86 (?:CAST scheduled once|IMPERIAL colony lab (?:present|missing) after validation))',message):
            print(message,n)
        if re.fullmatch(r'SIHAI(?:73 PACT signed [a-z_]+|85 (?:ROSTER|SETUP|MASK|PREFTL|GARRISON|RATIFY|DPE|VER) [A-Za-z0-9_ ]+)', message):
            print(message,n)
        if re.fullmatch(r'SIHAI(?:86 REPORT (?:update intended|closed (?:balance|need|cannot wait|direct intel|other))| REPORT update promised| REVIEW option [a-z_]+)',message):
            print(message,n)
        if re.fullmatch(r'SIHAI85 (?:COVERT (?:candidate (?:probe|tech|muster|industry|infiltrate|envoy)|no new allocation|native allocation unavailable|matching chapter|outside menu finished)|PACT reciprocal research passage observed)',message):
            print(message,n)
        if re.fullmatch(r'SIHAI(?:85 (?:EMPTY (?:lab|frontier|business|pact|contact eligible)|PEACE (?:war principals dispatched|country pair dispatched|unresolved principals skipped))| PEACE (?:settled|lost|won) recorded|78 COVERT observed finished (?:probe|tech|muster|industry|infiltrate|envoy))',message):
            print(message,n)
    for label in ('SIHAI BALANCE urgent','SIHAI86 ALARM breach','SIHAI86 ALARM ground','SIHAI86 ALARM crisis','SIHAI86 ALARM reserve',
                  'SIHAI FRONT entered attack','SIHAI FRONT entered defence','SIHAI FRONT unknown role',
                  'SIHAI FRONT national hull lost','SIHAI FRONT launch during priority','SIHAI FRONT no launch observed',
                  'SIHAI FRONT ship priority','SIHAI FRONT revisit once','SIHAI FRONT exit',
                  'SIHAI ASK','SIHAI SILENT','SIHAI SPARE','SIHAI TIGHT','SIHAI RESERVE','SIHAI TRUST', 'SIHAI REPORT stale answer discarded','SIHAI CONTACT attack matched to an active project','SIHAI86 CONTACT survey skipped no visible contact system',
                  'SIHAI WAR strategic review requested','SIHAI76 FRONT','SIHAI79 SUPPLY','SIHAI79 STANCE',
                  'SIHAI85 PACT bilateral partner bound','SIHAI ACCORD study started','SIHAI ACCORD open at two checks',
                  'SIHAI86 ACCORD visible at review','SIHAI ACCORD civilian sighted during study','SIHAI ACCORD study no sighting',
                  'SIHAI ACCORD no options','SIHAI REVIEW option','SIHAI44 ENACT', 'SIHAI79 STELLAR planning active','SIHAI79 DPE domestic shock',
                  'SIHAI84 DPE interspecies crisis observed','SIHAI84 VER domestic priority considered',
                  'SIHAI VASSALS79','SIHAI VASSALS80','SIHAI79 COUNCIL','SIHAI83 TRANSIT','SIHAI80 RATIFY',
                  'SIHAI79 ANCHOR','SIHAI80 ANCHOR','SIHAI80 INTEL','SIHAI78 COVERT nominated',
                  'SIHAI78 COVERT observed chapter','SIHAI78 COVERT observed finished','SIHAI78 COVERT observed cancelled','SIHAI79 PARTNER','SIHAI80 MASK',
                  'SIHAI MASK80','SIHAI ACCORD','SIHAI AID','SIHAI PASS','SIHAI82 RESIDENCE complete_callback'):
        matches=[d for d,m in rows if m==label or m.startswith(label+' ')]
        if matches:
            print(label, len(matches), '观察起点后',sum(d>observation or (bounded and d==observation) for d in matches) if observation else '未知')


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('log',type=Path)
    parser.add_argument('version')
    timing=parser.add_mutually_exclusive_group()
    timing.add_argument('--observer',type=date)
    timing.add_argument('--observer-by',type=date,help='已在该日之前切换，统计包含当日')
    parser.add_argument('--mid-year',type=int)
    parser.add_argument('--end-year',type=int)
    args=parser.parse_args()
    if (args.mid_year is None)!=(args.end_year is None):
        parser.error('请同时指定中期年和末期年')
    if args.log.name!='game.log' or args.log.is_symlink() or not args.log.is_file():
        parser.error('需要本轮游戏日志')
    inspect(args.log,args.version,args.observer or args.observer_by,args.mid_year,args.end_year,bounded=args.observer_by is not None)
