"""Follow an observed colony prospect through ONE new game. No orders inferred."""
from collections import Counter, defaultdict
import re

if __package__:
    from .evidence_borders import _BID, _BUILT, _SELECT, _VOTE
else:
    from evidence_borders import _BID, _BUILT, _SELECT, _VOTE


_OBS = re.compile(r'SIHAI(?:234 (CHART)|238 PROSPECT (only|also)|239 (POST|OPTION|BID|LAND|SETTLED|READ|VISIT|REVIEW)) (.+)')
_PRIORITY = {'SIHAI SETTLE colony priority', 'SIHAI SETTLEcolony$ priority'}


def _events(rows):
    """Index complete names, preserving same-day ordering and duplicate rows."""
    events = defaultdict(lambda: defaultdict(list))
    ballots = defaultdict(lambda: defaultdict(list))
    counts = Counter()
    priority = {}
    for i,(day,msg) in enumerate(rows):
        if msg in _PRIORITY:
            priority[day] = i
        elif msg.startswith(('SIHAI234 CHART', 'SIHAI238 ', 'SIHAI239 ')):
            m = _OBS.fullmatch(msg)
            if not m:
                counts['invalid'] += 1
                continue
            tag, names = m[1] or m[2] or m[3], tuple(m[4].split(' / '))
            size = 1 if tag in ('READ','VISIT','REVIEW') else 3 if tag in ('OPTION','BID','LAND','SETTLED') else 2
            if (len(names)!=size or names[0] in names[1:] or
                    any(not name or name!=name.strip() or name in ('不明帝国','Unknown Empire','<gone>')
                        or re.search(r'[\[\]=\x00-\x1f]',name) for name in names)):
                counts['invalid'] += 1
                continue
            events[tag][names].append(i)
            counts[tag] += 1
            if tag == 'BID':
                events['decision'][i] = priority.get(day, -1)
        elif v := _VOTE.fullmatch(msg):
            if v[1] in ('71 PROPOSAL','44 ENACT site') or v[1].startswith(('39 ADVICE ','44 PROJECT ')):
                ballots[v[2]][v[1]].append(i)
        elif msg.startswith(('SIHAI230 BID ', 'SIHAI232 SELECT ', 'SIHAI230 BUILT ')):
            for label, pattern in (('bid',_BID),('select',_SELECT),('built',_BUILT)):
                if hit := pattern.fullmatch(msg):
                    ballots[hit[1]][label].append((i,hit))
                    break
            else:
                counts['invalid'] += 1
    return events, ballots, counts


def _named(seq, dates):
    """Respect the original ticket clock, including zero and negative preferences."""
    start = ('71 PROPOSAL','39 ADVICE edge','44 PROJECT post')
    if (any(len(seq[t]) != 1 for t in (*start, 'bid')) or
            any(sum(len(q) for t,q in seq.items() if t.startswith(p))!=1 for p in ('39 ADVICE ','44 PROJECT '))):
        return
    a,b,c = (seq[t][0] for t in start)
    i, bid = seq['bid'][0]
    if (not a < b < i < c or dates[a] != dates[c] or len(bid[2])>5 or
            abs(int(bid[2]))>1000 or int(bid[2])%250):
        return
    yield 'bid', i, bid.group(3,4)
    if len(seq['select'])!=1:
        return
    j,pick = seq['select'][0]
    if not c < j or dates[j]-dates[i]>=90 or pick.group(2,3)!=bid.group(3,4):
        return
    yield 'selected', j, bid.group(3,4)
    if len(seq['44 ENACT site'])==1:
        k = seq['44 ENACT site'][0]
        if j<k and dates[k]-dates[i]<359 and all(k<u for u,_ in seq['built']):
            yield 'approved', k, bid.group(3,4)
    if len(seq['built'])==1:
        k,built = seq['built'][0]
        if j<k and dates[k]-dates[i]<359 and built.group(2,3)==bid.group(3,4):
            yield 'built', k, bid.group(3,4)


def report(rows):
    """Counts are per prospect, per domestic funding window, or raw event, never mixed."""
    if not any(s.startswith(('SIHAI238 ','SIHAI239 ')) for _,s in rows):
        return []
    starts = [s for _,s in rows if s.startswith(('SIHAI START ','SIHAI NATIVE RESUME ','SIHAI COLLECTION '))]
    dates = [day for day,_ in rows]
    if (len(starts)!=2 or starts[0]!='SIHAI START 1.1.0 single player'
            or not re.fullmatch(r'SIHAI COLLECTION 1\.1\.0 RC[1-9]\d{0,3}',starts[1])
            or int(starts[1].split('RC')[1])<41 or any(x>y for x,y in zip(dates,dates[1:]))):
        return ['殖民前景需单一 RC41 及以后新局，未跨局、读档或日期倒退关联。']
    events, ballots, count = _events(rows)

    def recent(indices, end, span):
        matches = [i for i in indices if i<end and dates[end]-dates[i]<span]
        return matches[0] if len(matches)==1 else None

    def unique_link(source, target, span):
        """Each planet flag can be consumed once. Reject duplicate receipts."""
        joined = defaultdict(list)
        for world,series in events[target].items():
            for i in series:
                prior = recent(events[source][world],i,span)
                if prior is not None:
                    joined[prior].append(i)
        return ((a,bs[0]) for a,bs in joined.items() if len(bs)==1)

    charts, progress = {}, defaultdict(set)
    for tag in ('only','also'):
        for pair, series in events[tag].items():
            for i in series:
                history = events['CHART'][pair]
                if (i+1 not in history or dates[i+1]!=dates[i] or
                        sum(abs(dates[i]-dates[j])<510 for j in history)!=1):
                    count['invalid'] += 1
                    continue
                charts[i+1] = tag
    posts = defaultdict(list)
    for seq in ballots.values():
        if not seq.get('bid'):
            continue
        chart = None
        for stage,i,pair in _named(seq,dates):
            if stage == 'bid':
                chart = recent(events['CHART'][pair],i,510)
                if chart not in charts or dates[i]-dates[chart]>=280:
                    break
            if dates[i]-dates[chart]>=510:
                break
            progress[stage].add(chart)
            if stage=='built':
                # POST is emitted for ordinary game construction too.
                same_day = [p for p in events['POST'][pair] if i<p and dates[i]==dates[p]]
                if len(same_day)==1:
                    posts[same_day[0]].append(chart)
    links = {p:c[0] for p,c in posts.items() if len(c)==1}
    progress['post'].update(links.values())

    # Different worlds at the same outpost can lead to one and the same
    # priority decision. Do not pick a planet from a country-only READ.
    eligible, bids, landed = {}, {}, {}
    for world, series in events['OPTION'].items():
        for i in series:
            p = recent(events['POST'][world[:2]],i,1080)
            if p is not None:
                eligible[i] = p
                if p in links:
                    progress['option'].add(links[p])
    windows, decisions, voters = defaultdict(dict), defaultdict(set), defaultdict(set)
    for world, series in events['BID'].items():
        for i in series:
            vote = events['decision'][i]
            by_actor = windows[world[0]]
            by_actor[vote] = min(i,by_actor.get(vote,i))
            voters[vote].add(world[0])
            option = recent(events['OPTION'][world],i,1)
            if option in eligible and option<vote and sum(dates[j]==dates[i] for j in series)==1:
                decisions[vote].add(world)
                bids[i] = eligible[option]
    valid = {vote for vote in decisions if len(voters[vote])==1}
    bids = {i:p for i,p in bids.items() if events['decision'][i] in valid}
    progress['bid_world'].update(links[p] for p in bids.values() if p in links)
    reads = set()
    for (actor,),series in events['READ'].items():
        for i in series:
            live = [vote for vote,first in windows[actor].items() if first<i and dates[i]-dates[first]<110]
            if len(live)==1 and live[0] in valid:
                reads.add(live[0])
            else:
                count['unmatched_read'] += 1
    for bid,land in unique_link('BID','LAND',495):
        if bid in bids:
            landed[land] = bids[bid]
            if landed[land] in links:
                progress['land'].add(links[landed[land]])
    for land,_ in unique_link('LAND','SETTLED',1800):
        if land in landed:
            count['matched'] += 1
            if landed[land] in links:
                progress['settled'].add(links[landed[land]])

    n = Counter({key:len(items) for key,items in progress.items()})
    only = sum(tag=='only' for tag in charts.values())
    return [
        f"适居前景勘测 {len(charts)} 处，其中仅靠适居入选 {only} 处，兼有矿区或补缺 {len(charts)-only} 处。"
        f"未关联前哨提案 {len(charts)-n['bid']} 处，同票提案 {n['bid']}，国家选中 {n['selected']}，"
        f"获准建设 {n['approved']}，同星建成 {n['built']}，同日新站记录 {n['post']}。审批与建成分开核对。",
        f"沿同国同星新站，出现殖民选项 {n['option']} 处，殖民类获批 {n['bid_world']} 处，"
        f"同球开始殖民 {n['land']} 处，完成 {n['settled']} 处。每个勘测点每步至多计一次。",
        f"已立项的新站殖民优先复核 {count['REVIEW']} 次。全局新站殖民类获批 {len(valid)} 个本国窗口，110 天内有预算读取 {len(reads)} 个，"
        f"未能唯一绑定的读取 {count['unmatched_read']} 条。入口访问 {count['VISIT']} 次单列。多球和重复读取不叠加。读取可能为预览，不能证明扣款、派船或指定哪颗星球。",
        f"全部落地标记 {count['LAND']} 条，完成标记 {count['SETTLED']} 条，"
        f"按同名链关联完成 {count['matched']} 条，格式或配对异常 {count['invalid']} 条。重名、改名、记录缺失可能影响归因。"
    ]
