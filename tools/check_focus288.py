"""Partition country direction gates by contemporaneous surveyed sites and outpost receipts.

python3 -IB tools/check_focus288.py FIRST/game.log SECOND/game.log [--all]
Each campaign is independent. No use of the current game, saves or player configuration.
"""
import argparse
from collections import Counter, defaultdict
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
from evidence_colony239 import _events, _named, _station_receipts, _unique_charts
from review_decisions import read_campaign
from site_funnel247 import funnel, _gates, _index, _scored


REASONS = dict(type='类型或难度', absent='无登记', stale='窗口不足', plan='无扩张计划',
               settle='整合中', influence='影响力', route='无路线', risk='初筛后两年内有短缺风险',
               repeat='近期重复', scout='未选择勘探', safety='边境条件', screened='初筛未见上述限制')


def screen(rows, hearings, linked):
    """Each probe must immediately follow its matched direction gate, even on a shared day."""
    head = 'SIHAI288 FOCUS '
    found = {i for i,(_,msg) in enumerate(rows) if msg.startswith(head)}
    reasons = Counter()
    if not found:
        return reasons  # Older observers did not sample this.
    for actor, rounds in linked.items():
        for start, day, tag in rounds:
            if tag != 'direction':
                continue
            key = rows[start][1].split(' / ',1)[0].split(' ',2)[2]
            end = hearings[key]['gate'][0][0]
            if end+1 not in found:
                raise ValueError('方向复查标记缺失')
            when, msg = rows[end+1]
            reason,_,detail = msg[len(head):].partition(' ')
            if reason not in REASONS or when!=day or detail!=key+' / '+actor:
                raise ValueError('方向复查日期、票号、国家或原因不匹配')
            found.remove(end+1)
            reasons[reason] += 1
    if found:
        raise ValueError('方向复查标记重复或孤立')
    return reasons


def analyse(rows):
    stats, _, _ = funnel(rows)
    if not stats['numbered']:
        raise ValueError('缺少同日、同票的国家评议标记')
    days = [day for day,_ in rows]
    life, window = stats['life'], stats['window']
    events, ballots, counts = _events(rows)
    confirmed,_ = _station_receipts(events,counts,days)
    if confirmed is None:
        raise ValueError('没有具名次日复核，不能配对建成地点')
    sites = _unique_charts(events,days,life)
    labels = {i:pair for pair,series in events['CHART'].items() for i in series if i in sites}
    hearings,_ = _index(rows, True)
    linked = _gates(hearings,ballots,Counter())

    def find(pair, i):
        return next((j for j in events['CHART'].get(pair,()) if j in sites
                     and j<i and days[i]-days[j]<window), None)

    scored,_,_ = _scored(hearings,find,Counter())
    proposed = {find(pair,i) for seq in ballots.values() if seq.get('bid')
                for stage,i,pair in _named(seq,days) if stage=='bid'}
    proposed.discard(None)
    expired = {i for i in sites-proposed if days[-1]-days[i]>=window}
    countries = defaultdict(Counter)
    overlap, sole, not_yet_confirmed = set(), set(), set()
    for actor, rounds in linked.items():
        countries[actor]['directions'] = sum(tag=='direction' for _,_,tag in rounds)

    for i,(actor,star) in labels.items():
        c = countries[actor]
        c['unique'] += 1
        c['proposed'] += i in proposed
        active = [(j,tag) for j,d,tag in linked.get(actor,()) if i<j and d-days[i]<window]
        directions = [j for j,tag in active if tag=='direction']
        overlap.update(directions)
        # Use the same CHART life for all sites. A receipt is not a ticket,
        # and must have its own earlier CHECK after this exact registration.
        posts = [p for p in events['POST'].get((actor,star),())
                 if i<p and days[p]-days[i]<life]
        post = posts[0] if len(posts)==1 and confirmed.get(posts[0],-1)>i else None
        c['built'] += post is not None
        if i not in expired:
            continue
        c['expired'] += 1
        c['expired_built'] += post is not None
        c['expired_direction'] += bool(directions)
        c['expired_direction_built'] += bool(directions) and post is not None
        if i in scored or len(active)!=1 or not directions:
            continue
        # This narrow cohort is exactly site_funnel247.window_direction.
        # The same hearing can be in several charts' windows.
        hearing = directions[0]
        sole.add(hearing)
        c['single'] += 1
        if post is None or post>hearing:
            not_yet_confirmed.add(hearing)
        if post is None:
            c['unknown'] += 1
            c['censored'] += days[-1]-days[i]<life
        elif post<hearing:
            c['prior'] += 1
        elif confirmed[post]<hearing:
            c['in_review'] += 1
        elif days[post]-days[i]<window:
            c['later'] += 1
        else:
            c['after_window'] += 1

    total = Counter()
    for counts in countries.values():
        total.update(counts)
    for name,key in [('unique','unique'),('proposed','proposed'),('expired','expired'),
                     ('directions','gate_direction'),('single','window_direction')]:
        if total[name]!=stats[key]:
            raise ValueError('与前哨审计不一致 '+key)
    total.update(overlap=len(overlap), sole=len(sole), unconfirmed_rounds=len(not_yet_confirmed),
                 window=window, life=life,
                 raw=stats['charts'], unbound=stats['unbound'])
    total.update({'focus_'+k:v for k,v in screen(rows,hearings,linked).items()})
    return total, countries


def report(rows, show_all=False):
    c,by_country = analyse(rows)
    lines = [
        f"登记 {c['raw']}，可唯一关联 {c['unique']} 处，合格提案 {c['proposed']} 处，另有未绑定票 {c['unbound']}。"
        f"登记后 {c['life']} 天内同国同星确认建成 {c['built']} 处。",
        f"国家方向不符 {c['directions']} 轮，其中与本国至少一处登记的 {c['window']} 天提案窗口重叠 {c['overlap']} 轮。",
        f"过窗无合格提案 {c['expired']} 处，确认建成 {c['expired_built']} 处。"
        f"其中窗口内至少一次方向不符 {c['expired_direction']} 处，确认建成 {c['expired_direction_built']} 处。",
        f"过窗无提案、无具名评分且仅有一轮评议并为方向不符 {c['single']} 处，对应 {c['sole']} 轮，"
        f"其中当时至少一处尚无建成确认 {c['unconfirmed_rounds']} 轮。"
        f"评议前已建 {c['prior']}，当时正复核 {c['in_review']}，评议后窗内确认 {c['later']}，"
        f"窗后确认 {c['after_window']}，无唯一回执 {c['unknown']}（其中登记观察期未满 {c['censored']}）。",
        '国家 | 方向不符轮 | 唯一登记 | 已建 | 提案 | 过窗无提案 | 其中已建 | 单轮方向不符地点 | 其中评议前已建 | 其中无唯一回执',
    ]
    reasons = [f"{label} {c['focus_'+k]}" for k,label in REASONS.items() if c['focus_'+k]]
    lines.insert(2, '沿用本轮资料检查其他限制。'+'、'.join(reasons)+'。未重新检查具体地点。'
                 if reasons else '无方向复查样本，不能推断解除任期后有多少可行提案。')
    ranked = sorted(by_country.items(), key=lambda row: (-row[1]['single'], -row[1]['unique'], row[0]))
    for name,counts in ranked if show_all else ranked[:5]:
        lines.append(' | '.join([name]+[str(counts[k]) for k in
                   ('directions','unique','built','proposed','expired','expired_built','single','prior','unknown')]))
    return lines


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('logs',nargs='*',type=Path)
    parser.add_argument('--log',action='append',type=Path,default=[])
    parser.add_argument('--all',action='store_true',help='列出全部国家，默认仅列前五')
    args=parser.parse_args()
    if not (args.logs or args.log):
        parser.error('需要 game.log 路径')
    for path in args.logs+args.log:
        _,rows,_=read_campaign(path,require_new_trial=True)
        print(path, *report(rows,args.all), sep='\n')
    print('方向只记录国家评议的首个未过条件，不能归因为某星系被否决。建成可来自原版，缺回执不证明未建。')
