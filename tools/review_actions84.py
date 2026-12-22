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


def inspect(log, version, observation):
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
        print('人工报告的观察起点',date_text(observation),'，同日记录不能区分切换前后。')
    if observation:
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
    master = Counter()
    campaigns = defaultdict(list)
    modes = defaultdict(list)
    for day, msg in rows:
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
    for series in modes.values():
        for idx, ((then, old), (now, new)) in enumerate(zip(series, series[1:])):
            edge=old+'→'+new
            edges[edge]+=1
            if ordinal(now)-ordinal(then)<=90:
                short[edge]+=1
                if idx and series[idx-1][1]==new and old!=new:
                    back[edge]+=1
    print('按显示名关联主状态（不含初次写入）',dict(edges))
    print('持续至多90天的已结束状态',dict(short),'其中回到前一种状态',dict(back))
    print('危机与战争允许中断，仅凭时间间隔不能认定决策冲突。')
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
    print('同日匹配标记（可重叠）',dict(signals),'多次选择无法配对',sum(len(v)!=1 for v in choices.values()))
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
    repeated=Counter()
    for series in campaigns.values():
        repeated.update('延续' if a==b else '换向' for a,b in zip(series,series[1:]))
    print('按显示名关联，重名或更名会影响统计',dict(repeated))
    print('选项只证明记录的条件相同，不证明情境相同或某项特质导致选择。')
    # A signing callback may be emitted from both ends. Do not count it
    # as a unique treaty or as proof of a four-seas decision.
    for message,n in sorted(counts.items()):
        if re.fullmatch(r'SIHAI(?:73 PACT signed [a-z_]+|85 (?:ROSTER|SETUP|MASK|PREFTL|GARRISON|RATIFY|DPE|VER) [A-Za-z0-9_ ]+)', message):
            print(message,n)
        if re.fullmatch(r'SIHAI85 (?:COVERT (?:candidate (?:probe|tech|muster|industry|infiltrate|envoy)|no new allocation|matching chapter|outside menu finished)|PACT reciprocal research passage observed)',message):
            print(message,n)
        if re.fullmatch(r'SIHAI(?:85 (?:EMPTY (?:lab|frontier|business|pact|contact eligible)|PEACE (?:war principals dispatched|country pair dispatched|unresolved principals skipped))| PEACE (?:settled|lost|won) recorded|78 COVERT observed finished (?:probe|tech|muster|industry|infiltrate|envoy))',message):
            print(message,n)
    for label in ('SIHAI ASK','SIHAI SILENT','SIHAI SPARE','SIHAI TIGHT','SIHAI RESERVE','SIHAI TRUST', 'SIHAI REPORT stale answer discarded','SIHAI CONTACT attack matched to an active project',
                  'SIHAI WAR strategic review requested','SIHAI76 FRONT','SIHAI79 SUPPLY','SIHAI79 STANCE',
                  'SIHAI ACCORD no options','SIHAI REVIEW option','SIHAI44 ENACT', 'SIHAI79 STELLAR planning active','SIHAI79 DPE domestic shock',
                  'SIHAI84 DPE interspecies crisis observed','SIHAI84 VER domestic priority considered',
                  'SIHAI VASSALS79','SIHAI VASSALS80','SIHAI79 COUNCIL','SIHAI83 TRANSIT','SIHAI80 RATIFY',
                  'SIHAI79 ANCHOR','SIHAI80 ANCHOR','SIHAI80 INTEL','SIHAI78 COVERT nominated',
                  'SIHAI78 COVERT observed chapter','SIHAI78 COVERT observed finished','SIHAI78 COVERT observed cancelled','SIHAI79 PARTNER','SIHAI80 MASK',
                  'SIHAI MASK80','SIHAI ACCORD','SIHAI AID','SIHAI PASS','SIHAI82 RESIDENCE complete_callback'):
        matches=[d for d,m in rows if m==label or m.startswith(label+' ')]
        if matches:
            print(label, len(matches), '观察起点后',sum(d>observation for d in matches) if observation else '未知')


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('log',type=Path)
    parser.add_argument('version')
    parser.add_argument('--observer',type=date)
    args=parser.parse_args()
    if args.log.name!='game.log' or args.log.is_symlink() or not args.log.is_file():
        parser.error('需要本轮游戏日志')
    inspect(args.log,args.version,args.observer)
