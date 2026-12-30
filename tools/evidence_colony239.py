"""Follow surveyed sites and colony prospects through ONE new game. No orders inferred."""
from collections import Counter, defaultdict
import re

if __package__:
    from .evidence_borders import _BID, _BUILT, _SELECT, _VOTE, _TICKET
else:
    from evidence_borders import _BID, _BUILT, _SELECT, _VOTE, _TICKET


_OBS = re.compile(r'SIHAI(?:234 (CHART)|238 PROSPECT (only|also)|239 (POST|OPTION|BID|LAND|SETTLED|READ|VISIT|REVIEW|'
                  r'CHECK (?:ready|open)|SKIP (?:inactive|no_base|control|no_ship|owner|system|duplicate|no_system))) (.+)')
_OUTPOST = 'SIHAI SURVEY outpost observed in recorded system'
_FAILURES = {'inactive':'未启用', 'no_base':'未找到星站', 'control':'控制权不符',
             'no_ship':'未找到星站舰船', 'owner':'船主或所在星系不符',
             'system':'星系归属未确认', 'duplicate':'重复'}
_PRIORITY = {'SIHAI SETTLE colony priority', 'SIHAI SETTLEcolony$ priority'}
_LEGACY_LIFE = 510
_LEAD_REQUIRED = 230  # sh229_site_post requires strictly more than this reserve.
_OLD_WINDOW = _LEGACY_LIFE-_LEAD_REQUIRED
_PICK_WINDOW = 90
_BUILD_WINDOW = 359


def _chart_rules(rows):
    """Bind the observer's clock once per new game, never by a package version."""
    marks = [(i,day,msg) for i,(day,msg) in enumerate(rows) if msg.startswith('SIHAI248 CHART_DAYS')]
    if not marks:
        if any(msg.startswith(('SIHAI247 CLOCK shifted','SIHAI248 MARKET ready')) for _,msg in rows):
            raise ValueError('勘测时限标记缺失，无法核对延长期间的记录。')
        return _LEGACY_LIFE,_OLD_WINDOW
    starts = [(i,day) for i,(day,msg) in enumerate(rows) if msg.startswith('SIHAI START ')]
    i,day,msg = marks[0]
    if (len(marks)!=1 or msg!='SIHAI248 CHART_DAYS 600' or len(starts)!=1
            or not starts[0][0]<i or day!=starts[0][1]
            or any(s.startswith(('SIHAI234 CHART','SIHAI238 PROSPECT','SIHAI239 ','SIHAI230 BID',
                                 'SIHAI247 BORDER','SIHAI247 CLOCK','SIHAI247 HEARING')) for _,s in rows[:i])):
        raise ValueError('勘测时限标记错误、重复或迟到，无法确认本局规则。')
    return 600,600-_LEAD_REQUIRED


def _unique_charts(events,dates,life):
    """Repeated names within one star flag's lifetime cannot identify a chart."""
    return {i for series in events['CHART'].values() for k,i in enumerate(series)
            if (not k or dates[i]-dates[series[k-1]]>=life)
            and (k+1==len(series) or dates[series[k+1]]-dates[i]>=life)}


def _events(rows):
    """Index complete names, preserving same-day ordering and duplicate rows."""
    events = defaultdict(lambda: defaultdict(list))
    ballots = defaultdict(lambda: defaultdict(list))
    counts = Counter()
    priority = {}
    for i,(day,msg) in enumerate(rows):
        if msg in _PRIORITY:
            priority[day] = i
        elif msg==_OUTPOST:
            counts['callback'] += 1
        elif msg.startswith(('SIHAI234 CHART', 'SIHAI238 ', 'SIHAI239 ')):
            if msg.startswith(('SIHAI239 CHECK','SIHAI239 SKIP')):
                counts['deferred'] += 1
            m = _OBS.fullmatch(msg)
            if not m:
                counts['invalid'] += 1
                continue
            tag, names = m[1] or m[2] or m[3], tuple(m[4].split(' / '))
            size = 1 if tag in ('READ','VISIT','REVIEW','SKIP no_system') else 3 if tag in ('OPTION','BID','LAND','SETTLED') else 2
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
                    counts[label] += 1
                    break
            else:
                counts['invalid'] += 1
    return events, ballots, counts


def _station_receipts(events, counts, dates):
    """Legacy observations have no actor. Never assign one to a POST by date."""
    notes = [f"已登记星系的匿名建站回调 {counts['callback']} 次，具名归属回执 POST {counts['POST']} 条，"
             f"带票建成记录 BUILT {counts['built']} 条。三者范围不同，不能相加或用匿名回调认定具体站点。"]
    if counts['callback'] and not counts['POST']:
        notes.append("建站观测覆盖异常。已有建站回调，但未取得有效的星站归属回执，实际建成数量未知。")
    if not counts['deferred']:
        if counts['callback']:
            notes.append("旧日志未区分初次归属检查和次日复核，无法追溯缺失原因。")
        return None,notes

    # Only the two named fields can link a next-day result. A missing
    # system has no pair and cannot close an arbitrary country's CHECK.
    checks, outcomes = defaultdict(list), defaultdict(list)
    for tag in ('CHECK ready','CHECK open','POST',*('SKIP '+reason for reason in _FAILURES)):
        initial = tag.startswith('CHECK ')
        for pair, indices in events[tag].items():
            for i in indices:
                if initial:
                    checks[pair,dates[i]+1].append((tag,i))
                else:
                    outcomes[pair,dates[i]].append((tag,i))
    linked = {}
    stats = Counter()
    for key, starts in checks.items():
        results = outcomes.get(key,())
        if len(starts)!=1 or len(results)>1:
            stats['ambiguous'] += len(starts)
        elif not results:
            stats['pending' if dates[-1]<key[1] else 'missing'] += 1
        else:
            tag,j = results[0]
            if tag=='POST':
                first_tag,first_index = starts[0]
                linked[j] = first_index
                stats['recovered'] += first_tag=='CHECK open'
            else:
                stats['failed'] += 1
    unmatched = sum(map(len,outcomes.values()))-len(linked)-stats['failed']
    reasons = '、'.join(f"{label} {counts['SKIP '+reason]}" for reason,label in _FAILURES.items()
                       if counts['SKIP '+reason])
    notes.extend([
        f"初次检查已归属 {counts['CHECK ready']} 次、尚未归属 {counts['CHECK open']} 次。"
        f"同国同星次日复核通过 {len(linked)} 次（其中初次未归属后确认 {stats['recovered']} 次），"
        f"复核未通过 {stats['failed']} 次，待次日 {stats['pending']} 次，到期缺记录 {stats['missing']} 次，"
        f"重名或重复歧义 {stats['ambiguous']} 次。",
        f"具名跳过记录按原始行计，{reasons or '无'}。另有无法定位星系 {counts['SKIP no_system']} 次，"
        f"未唯一关联的具名复核结果 {unmatched} 条。"
    ])
    if stats['missing'] or stats['ambiguous'] or unmatched or counts['SKIP no_system'] or stats['failed']:
        notes.append("部分星站未确认归属或无法唯一关联，缺回执不能判定为未建成。")
    return linked,notes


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
    if not c < j or dates[j]-dates[i]>=_PICK_WINDOW or pick.group(2,3)!=bid.group(3,4):
        return
    yield 'selected', j, bid.group(3,4)
    if len(seq['44 ENACT site'])==1:
        k = seq['44 ENACT site'][0]
        if j<k and dates[k]-dates[i]<_BUILD_WINDOW and all(k<u for u,_ in seq['built']):
            yield 'approved', k, bid.group(3,4)
    if len(seq['built'])==1:
        k,built = seq['built'][0]
        if j<k and dates[k]-dates[i]<_BUILD_WINDOW and built.group(2,3)==bid.group(3,4):
            yield 'built', k, bid.group(3,4)


def _chart_report(sites, prospects, progress, dates, recorded, life, window):
    """One denominator per cohort. Keep unfinished windows out of expired counts."""
    def group(label, cohort):
        proposals = cohort & progress['bid']
        selected = cohort & progress['selected']
        built = cohort & progress['built']
        fresh = sum(dates[-1]-dates[c]<window for c in cohort-proposals)
        picking = len((proposals-selected) & progress['can_select'])
        building = len((selected-built) & progress['can_build'])
        return (f"{label} {len(cohort)} 处，合格提案 {len(proposals)}，同票选中 {len(selected)}，同票同星建成回执 {len(built)}。"
                f"未提案在窗 {fresh}、过窗 {len(cohort-proposals)-fresh}，"
                f"未选中在窗 {picking}、过窗 {len(proposals-selected)-picking}，"
                f"未收建成回执在窗 {building}、过窗 {len(selected-built)-building}。")

    return [
        f"具名勘测登记 {recorded} 条，剔除同国同星记忆重叠 {recorded-len(sites)} 条。"
        "未见适居记录不能证明没有宜居行星。普通勘测和自然建站不计为四海发令。",
        group('全部可核对勘测',sites),
        group('已记录适居机会',prospects),
        group('未见有效适居记录',sites-prospects),
        f"截至最后一条四海记录，提案距勘测须不足 {window} 天，选中距同票提案不足 {_PICK_WINDOW} 天，"
        f"建成距同票提案不足 {_BUILD_WINDOW} 天且距勘测不足 {life} 天。按每处最远进度分组，"
        "同阶段任一合格票仍有效即为在窗。"
    ]


_LEARN = re.compile(r'SIHAI245 LEARN '+_TICKET+r' / ([^\[\]\x00-\x1f]+)')
_REUSE = re.compile(r'SIHAI245 REUSE '+r'(\d{1,6}) '*5+r'([0-4]) / [^\[\]\x00-\x1f]+')
_WATCH = re.compile(r'SIHAI245 WATCH (open|risk) '+_TICKET+r' / (.+?) / (.+)')
_END = re.compile(r'SIHAI245 (LATE|DROP) (\w+) (.+?) / (.+)')
_JOINED = re.compile(r'^SIHAI245 (WATCH|DROP)(open|risk|expired|invalid|replaced|renewed)\$ ')


def _late_receipts(rows, approved, confirmed):
    """An expired project has no spending authority. Link its later observation
    only through a unique WATCH on the exact earlier ticket and next-day POST."""
    active, received, stats = {},{},Counter()
    watches, duplicates = Counter(),set()
    outcomes = Counter((day,m[3],m[4]) for day,line in rows
                       if (m := _END.fullmatch(line)) and m[1]=='LATE')
    for i,(day,line) in enumerate(rows):
        if not line.startswith(('SIHAI245 WATCH','SIHAI245 DROP','SIHAI245 LATE')):
            continue
        line = _JOINED.sub(r'SIHAI245 \1 \2 ',line)
        if m := _WATCH.fullmatch(line):
            climate,ticket,name,system = m.groups()
            watches[ticket]+=1
            old = active.pop(name,None)
            if old:
                duplicates.update((old[0],ticket))
            source = approved.get(ticket)
            if not source or source[1]!=(name,system) or day-rows[source[0]][0]!=150:
                stats['invalid']+=1
                continue
            active[name] = ticket,climate,system,day
            stats['opened']+=1
            continue
        m = _END.fullmatch(line)
        if not m:
            stats['invalid']+=1
            continue
        kind,reason,name,system = m.groups()
        pending = active.pop(name,None)
        if not pending or system!=pending[2]:
            stats['invalid']+=1
            if pending:
                duplicates.add(pending[0])
            continue
        ticket,climate,_,start = pending
        if kind=='DROP' and reason in ('renewed','expired','invalid','replaced'):
            stats['drop_invalid' if reason=='invalid' else reason]+=1
            continue
        # A private site-number receipt, if enabled, sits between the two logs.
        j = i-1
        if j>=0 and re.match(r'^SIHAI246 POST(?: |[0-9a-v]_)',rows[j][1]):
            j-=1
        if (kind!='LATE' or reason!=climate or outcomes[day,name,system]!=1 or not 0<=day-start<360
                or (confirmed or {}).get(j,-1)<=approved[ticket][0]
                or rows[j]!=(day,'SIHAI239 POST '+name+' / '+system)):
            stats['invalid']+=1
            continue
        received[ticket] = j
    if not stats:
        return {},[]
    valid = {p:approved[t][2] for t,p in received.items() if t not in duplicates and watches[t]==1}
    expired = sum(rows[-1][0]-day>=360 for _,_,_,day in active.values())
    return valid,[
        f"批准后第 150 天保留观察 {stats['opened']} 份，随后同国同星复核并记入经验 {len(valid)} 份。"
        f"新提案取消 {stats['renewed']}，替换 {stats['replaced']}，到期 {stats['expired']}，条件失效 {stats['drop_invalid']}。"
        f"窗口内未见结果 {len(active)-expired}，过窗缺结果 {expired}，记录待核 {stats['invalid']+len(received)-len(valid)}。"
        "控制权转移等清理可能不留结案记录。"
        "旧提案到期后不再占用预算。晚到的结果与原票内建成可能重叠，不相加。"]


def _new_border(rows,events,confirmed,progress,sites):
    """A chart that only became relevant after an adjacent station finished."""
    registered, ignored = set(),0
    for i,(day,line) in enumerate(rows):
        if not line.startswith('SIHAI247 BORDER '):
            continue
        names = line[len('SIHAI247 BORDER '):].split(' / ')
        chart = i+1
        if chart<len(rows) and rows[chart][1].startswith('SIHAI238 PROSPECT '):
            if (rows[chart][0]!=day or
                    not any(chart in events[tag][tuple(names[:2])] for tag in ('only','also'))):
                ignored+=1
                continue
            chart+=1
        if len(names)!=3 or len(set(names))!=3 or chart not in sites or rows[chart][0]!=day:
            ignored+=1
            continue
        actor,star,source = names
        matches = [p for p in events['POST'][actor,source] if p<i and rows[p][0]==day]
        if (chart not in events['CHART'][actor,star] or len(matches)!=1
                or matches[0] not in (confirmed or {})):
            ignored+=1
            continue
        registered.add(chart)
    if not registered and not ignored:
        return []
    return [f"新站邻接后补登已有勘测 {len(registered)} 处，后续提案 {len(registered & progress['bid'])} 处，"
            f"选中 {len(registered & progress['selected'])} 处，未能配对 {ignored} 条。"
            "补登已计入总登记，不能当成科研船又完成一次勘测。"]


def _preference(rows, verified):
    """Replay the country ballot only. No guesses across repeated actor names."""
    learned, seen = Counter(),Counter()
    for i,(day,line) in enumerate(rows):
        if not line.startswith(('SIHAI245 LEARN','SIHAI245 REUSE')):
            continue
        note = _LEARN.fullmatch(line)
        if note:
            ticket,name = note.groups()
            seen[ticket]+=1
            entry = verified.get((ticket,name))
            if entry is not None and entry[0]<i and day-rows[entry[1]][0]==150:
                learned[ticket]+=1
            continue
        vote = _REUSE.fullmatch(line)
        if not vote:
            seen[None]+=1
            continue
        raw,home,lab,post,trade,actual = map(int,vote.groups())
        def pick(edge):
            # Strict > in sh_c71_compare. The first maximum wins even at 99999.
            scores = (99999,home,lab,edge,trade)
            return scores.index(max(scores))
        # A point is worth 1000 before the margin. If removing it drops
        # the base below 100, the script clears it and skips that margin.
        if (pick(post)!=actual or (raw==0 and post!=0) or (0<raw<100000)
                or abs(post-raw)>1000 or (post-raw)%250):
            seen[None]+=1
            continue
        learned['read']+=1
        learned['flip']+=int(pick(post-1000 if raw>=101000 else 0)!=actual)
    if not seen and not learned:
        return []
    valid = sum(seen[k]==1 and learned[k]==1 for k in seen if k is not None)
    return [f"前哨经验与同票建成核对通过 {valid} 次，未能核对或格式异常 {sum(seen.values())-valid} 条。"
            f"后续应用经验的国家比较 {learned['read']} 次，固定其余分数后撤去经验会改变首选 {learned['flip']} 次。"
            "两项分别计数，不按国名串联。国家首选不代表工程船改选。"]


def report(rows):
    """Counts are per prospect, per domestic funding window, or raw event, never mixed."""
    if not any(s==_OUTPOST or s.startswith(('SIHAI234 CHART','SIHAI238 ','SIHAI239 ','SIHAI245 ','SIHAI262 READ ')) for _,s in rows):
        return []
    starts = [s for _,s in rows if s.startswith(('SIHAI START ','SIHAI NATIVE RESUME ','SIHAI COLLECTION '))]
    dates = [day for day,_ in rows]
    if (len(starts)!=2 or starts[0]!='SIHAI START 1.1.0 single player'
            or not re.fullmatch(r'SIHAI COLLECTION 1\.1\.0 RC[1-9]\d{0,3}',starts[1])
            or int(starts[1].split('RC')[1])<41 or any(x>y for x,y in zip(dates,dates[1:]))):
        return ['殖民前景需单一 RC41 及以后新局，未跨局、读档或日期倒退关联。']
    try:
        life,window = _chart_rules(rows)
    except ValueError as error:
        return [str(error)]
    events, ballots, count = _events(rows)
    confirmed, station_report = _station_receipts(events,count,dates)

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

    sites = _unique_charts(events,dates,life)
    charts, progress = {}, defaultdict(set)
    for tag in ('only','also'):
        for pair, series in events[tag].items():
            for i in series:
                history = events['CHART'][pair]
                if i+1 not in history or i+1 not in sites or dates[i+1]!=dates[i]:
                    count['invalid'] += 1
                    continue
                charts[i+1] = tag
    posts = defaultdict(list)
    learned_posts, approvals = {},{}
    for ticket,seq in ballots.items():
        if not seq.get('bid'):
            continue
        chart = approved = None
        for stage,i,pair in _named(seq,dates):
            if stage == 'bid':
                chart = recent(events['CHART'][pair],i,life)
                if chart not in sites or dates[i]-dates[chart]>=window:
                    break
                bid_day = dates[i]
                if dates[-1]-bid_day<_PICK_WINDOW:
                    progress['can_select'].add(chart)
            if dates[i]-dates[chart]>=life:
                break
            if stage=='selected':
                selected_at = i
                if dates[-1]<min(bid_day+_BUILD_WINDOW,dates[chart]+life):
                    progress['can_build'].add(chart)
            if stage=='approved':
                approved = i
                approvals[ticket] = i,pair,chart
            if stage=='built':
                # POST is emitted for ordinary game construction too.
                same_day = [p for p in events['POST'][pair] if i<p and dates[i]==dates[p]]
                # Deferred receipts must follow a unique CHECK that already
                # had the matching ticket. A later selection cannot claim it.
                if confirmed is not None and (len(same_day)!=1 or confirmed.get(same_day[0],-1)<=selected_at):
                    count['invalid'] += 1
                    break
                if len(same_day)==1:
                    posts[same_day[0]].append(chart)
                    if confirmed is not None and approved is not None and approved<confirmed[same_day[0]]:
                        learned_posts[ticket,pair[0]] = same_day[0],approved
            progress[stage].add(chart)
    links = {p:c[0] for p,c in posts.items() if len(c)==1}
    eligible_posts = {k:v for k,v in learned_posts.items() if v[0] in links}
    late,late_report = _late_receipts(rows,approvals,confirmed)
    for post,entry in late.items():
        if post not in posts:
            links[post] = entry
    progress['post'].update(links.values())

    # Different worlds at the same outpost can lead to one and the same
    # priority decision. Do not pick a planet from a country-only READ.
    eligible, bids, landed = {}, {}, {}
    for world, series in events['OPTION'].items():
        for i in series:
            p = recent(events['POST'][world[:2]],i,1080)
            if p is not None and (confirmed is None or p in confirmed):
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

    prospects = set(charts)
    n = Counter({key:len(items & prospects) for key,items in progress.items()})
    only = sum(tag=='only' for tag in charts.values())
    border = _new_border(rows,events,confirmed,progress,sites)
    if late_report:
        late_report.append("以下旧票期限内建成统计不补入后续观察。殖民进度可沿后续确认的唯一新站继续核对。")
    # The ordinary budget has neither a project ticket nor a planet.
    # Repeated engine reads on one day must not inflate the number of plans.
    ordinary = [(day,s.removeprefix('SIHAI262 READ ')) for day,s in rows if s.startswith('SIHAI262 READ ')]
    if ordinary:
        known = [(day,name) for day,name in ordinary if name and name.strip()==name
                 and name not in ('不明帝国','Unknown Empire','<gone>') and ' / ' not in name
                 and not re.search(r'[\[\]=\x00-\x1f]',name)]
        late_report.append(f'已有计划的普通殖民预算读取 {len(known)} 次，按显示国名和日期去重 {len(set(known))} 个国家日，'
                           f'排除异常 {len(ordinary)-len(known)} 条。未计入四海审批、派船或同星殖民。')
    return station_report + border + late_report + _preference(rows,eligible_posts) + _chart_report(sites,prospects,progress,dates,count['CHART'],life,window) + [
        f"适居前景勘测 {len(charts)} 处，其中仅靠适居入选 {only} 处，兼有矿区或补缺 {len(charts)-only} 处。"
        f"未关联前哨提案 {len(charts)-n['bid']} 处，同票提案 {n['bid']}，国家选中 {n['selected']}，"
        f"获准建设 {n['approved']}，同星建成回执 {n['built']}，同日新站记录 {n['post']}。审批与建成分开核对。",
        f"沿同国同星新站，出现殖民选项 {n['option']} 处，殖民类获批 {n['bid_world']} 处，"
        f"同球开始殖民 {n['land']} 处，完成 {n['settled']} 处。每个勘测点每步至多计一次。",
        f"已立项的新站殖民优先复核 {count['REVIEW']} 次。全局新站殖民类获批 {len(valid)} 个本国窗口，110 天内有预算读取 {len(reads)} 个，"
        f"未能唯一绑定的读取 {count['unmatched_read']} 条。入口访问 {count['VISIT']} 次单列。多球和重复读取不叠加。读取可能为预览，不能证明扣款、派船或指定哪颗星球。",
        f"全部落地标记 {count['LAND']} 条，完成标记 {count['SETTLED']} 条，"
        f"按同名链关联完成 {count['matched']} 条，格式或配对异常 {count['invalid']} 条。重名、改名、记录缺失可能影响归因。"
    ]
