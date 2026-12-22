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
            if msg.startswith(('SIHAI START ', 'SIHAI NATIVE RESUME ')):
                segments += 1
                fresh = msg == f'SIHAI START {version} single player'
                rows.clear()
                previous = day
                backwards = False
            if fresh:
                if day < previous:
                    backwards = True
                rows.append((day, msg))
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
    counts = Counter(m for _,m in rows)
    print('抽签完成 / 身份分配', counts['SIHAI80 CAST new game draw completed'], counts['SIHAI80 CAST assigned'])
    # Compare logged options for the same displayed name on the same day.
    # A repeated decision is ambiguous. Never join by row proximity alone.
    choices = defaultdict(list)
    basis = defaultdict(set)
    options = defaultdict(set)
    master = Counter()
    campaigns = defaultdict(list)
    for day, msg in rows:
        parts = msg.split(maxsplit=3)
        if len(parts) != 4 or parts[0]!='SIHAI':
            continue
        _,kind,label,subject=parts
        key=day,subject
        if kind=='OPTION' and label in ('research','frontier','exchange'):
            options[key].add(label)
        if kind=='PRIORITY' and label in ('research','frontier','exchange','domestic'):
            choices[key].append(label)
        if kind=='BASIS' and label in ('ethic','authority','civic'):
            basis[key].add(label)
        if kind=='MASTER' and label in ('develop','recover','emergency','mobilize','war'):
            master[label]+=1
    print('主状态写入（含首次设定）',dict(master))
    groups=defaultdict(Counter)
    signals=Counter()
    for key, selected in choices.items():
        if len(selected)!=1:
            continue
        day,subject=key
        campaigns[subject].append(selected[0])
        # OPTION and BASIS are instrumented only in the first 8 years.
        if day[0] < rows[0][0][0]+8:
            groups[tuple(sorted(options[key]))][selected[0]]+=1
            signals.update(basis[key])
    for pool, totals in sorted(groups.items()):
        print('前八年同日另有记录的选项',pool,'所选方向',dict(totals))
    print('同日匹配标记（可重叠）',dict(signals),'多次选择无法配对',sum(len(v)!=1 for v in choices.values()))
    repeated=Counter()
    for series in campaigns.values():
        repeated.update('延续' if a==b else '换向' for a,b in zip(series,series[1:]))
    print('按显示名关联，重名或更名会影响统计',dict(repeated))
    print('选项只证明记录的条件相同，不证明情境相同或某项特质导致选择。')
    for label in ('SIHAI ASK', 'SIHAI REPORT stale answer discarded','SIHAI CONTACT attack matched to an active project',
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
