"""Trace inquiries in one ordered campaign. Pair labels are not operation IDs."""
from collections import Counter, defaultdict
from pathlib import Path


TOPICS = dict(fleet='军情', terms='协定', tech='科技', base='星堡',
              command='舰队指挥', industry='工业', envoy='特使')
REVIEWS = dict(unknown='仍无军情', unresolved='无法比较', protected='已有友约',
               distant='非邻国', ineligible='资格失效', recent='沿用近期判断',
               hold='军力持平或占优', defend='转入防御判断', current='已有新鲜情报',
               still_unknown='仍不清楚')
UNNAMED = dict(empty='网内没有线人', occupied='创建时已有线人',
               already_staffed='次日已有线人', unavailable='未通过驻网检查',
               invalidated='次日资格失效', no_fit='没有适用的派遣', unconfirmed='未确认分配',
               queued='排定次日复查')


def _observer_log(phase, scripted):
    """One log on every path. Do not rely on boolean short-circuiting."""
    plain = f'log = "SIHAI146 ASSET {phase}"'
    pair = '[Root.Owner.GetName] / [This.GetName]'
    if scripted:
        pair = pair.replace('[', chr(92)*2+'[')
    named = 'spynetwork.target = { '+plain[:-1]+' '+pair+'" }'
    # The invalidated branch may already have lost its network, its
    # original countries, or control of one of them. Test existence first.
    guards = (
        'exists = owner exists = spynetwork',
        'spynetwork = { exists = owner exists = target }',
        'sh86_link = yes owner = { sh_028_active = yes } '
        'has_espionage_operation_flag = sh146_owner@root.owner '
        'has_espionage_operation_flag = sh146_peer@root.spynetwork.target',
        'spynetwork.target = { is_country_type = default OR = { '
        'AND = { is_ai = yes root = { NOT = { has_espionage_operation_flag = sh146_human } } } '
        'AND = { is_ai = no root = { has_espionage_operation_flag = sh146_human } } } }',
    )
    for guard in reversed(guards):
        named = 'if = { limit = { '+guard+' }\n'+named+'\n} else = { '+plain+' }'
    return plain,named


def instrument(mod: Path):
    """Only the caller's private diagnostic tree, never the templates or the player build."""
    from prepare_dpe46 import need, read
    need(mod.name == 'sihai_collection_462' and not mod.is_symlink()
         and 'SIHAI85 ROSTER ' in read(mod, 'events/sihai_cast80.txt')
         and 'SIHAI129 POOL eligible ' in read(mod, 'common/scripted_effects/sihai_plan.txt'),
         'Require roster and conquest traces in the isolated observer')
    edits = []
    for rel,phases in (
            ('events/sihai_operation92.txt', ('queued','already_staffed','empty','unavailable','invalidated')),
            ('common/scripted_effects/sihai_assets146.txt', ('no_fit','unconfirmed'))):
        path = mod/rel
        if mod.is_symlink() or path.resolve() != mod.resolve()/rel or path.stat().st_nlink != 1:
            raise ValueError('观察副本文件不能指向其他副本')
        before = after = path.read_bytes()
        for phase in phases:
            old,new = _observer_log(phase,rel.startswith('common/'))
            if after.count(old.encode()) != 1:
                raise ValueError('线人观察日志入口有变化 '+phase)
            after = after.replace(old.encode(),new.encode(),1)
        edits.append((path,before,after))
    for path,before,after in edits:
        if path.read_bytes() != before:
            raise ValueError('观察副本在核对期间发生变化')
        path.write_bytes(after)


def _date(day):
    year, rest = divmod(day, 360)
    month, offset = divmod(rest, 30)
    return f'{year}.{month+1:02}.{offset+1:02}'


def _lifetimes(events, starts, ends, issues):
    """Discard an overlapping run, including its receipts, rather than using FIFO."""
    pending = []
    ambiguous = False
    for stamp, phase in events:
        if phase in starts:
            pending.append(stamp)
            ambiguous = len(pending) > 1
        elif phase in ends:
            if not pending:
                issues['无对应开始的结束记录'] += 1
                continue
            opened = pending.pop()
            if ambiguous:
                issues['同向重叠无法区分'] += 1
            else:
                yield opened, stamp, phase
            if not pending:
                ambiguous = False
    for opened in pending:
        if ambiguous:
            issues['同向重叠无法区分'] += 1
        else:
            yield opened, None, None


def _review(events, finish, delay, last, issues):
    due = finish[0] + delay
    results = [p for (day,_),p in events if day == due and p in REVIEWS]
    if len(results) > 1:
        issues['同日多条复查'] += 1
        verdict = '复查有歧义'
    elif results:
        verdict = REVIEWS[results[0]]
    elif due > last:
        verdict = '未到复查日'
    else:
        verdict = '未见该日复查'
    return f'，{_date(due)} {verdict}'


def _bids(pair, data, created, last, issues, days):
    # The offer may close early. Only the game's nominated
    # stamp identifies an actual match, never a name or date alone.
    bids = [t for t,p in data['SIHAI117 BID'] if p == 'operation']
    results = Counter()
    for start in bids:
        limit = start[0] + days
        hits = [(t,peer,p) for t,peer,p in created[pair[0]] if start < t and t[0] < limit]
        matches = [t for t,peer,p in hits if peer == pair[1] and p == 'nominated']
        if len(matches) > 1 or (matches and sum(t < matches[0] and matches[0][0]-t[0] < days for t in bids) != 1):
            issues['提名窗口有歧义'] += 1
        elif matches:
            results['同对获提名标记'] += 1
        elif any(peer == pair[1] for _,peer,_ in hits):
            stamp,_,phase = next(hit for hit in hits if hit[1] == pair[1])
            status = {'outside':'无同对提名标记','pair_only':'仅对象吻合','partner':'另匹配伙伴调查'}
            detail = f'{_date(start[0])} 提名，{_date(stamp[0])} 见同对行动，{status.get(phase,"未匹配")}'
            results[detail+('，未满观察期' if last < limit else '')] += 1
        elif last < limit:
            results['未满观察期'] += 1
        elif hits:
            results['只见对别国行动'] += 1
        else:
            results['未见该国创建受监测的六类行动'] += 1
    return '，'.join(f'{k} {v} 次' for k,v in results.items())


def _appointments(data, last, issues):
    # The sole .7 callback runs one day after scheduling. Its TRY and
    # unconfirmed result, if both present, describe the same attempt.
    bookings,checks,tries = Counter(),defaultdict(list),Counter()
    for (day,_),phase in data['SIHAI146 ASSET']:
        if phase == 'queued':
            bookings[day+1] += 1
        elif phase != 'occupied':
            checks[day].append(phase)
    for (day,_),topic in data['SIHAI146 TRY']:
        tries[day] += 1
    for day in sorted(bookings.keys() | checks.keys() | tries.keys()):
        count,states,attempts = bookings[day],checks[day],tries[day]
        if count > 1 or len(states) > 1 or attempts > 1 or (attempts and states and states != ['unconfirmed']):
            issues['同对次日派遣有歧义'] += 1
            yield f'{_date(day)} 多份派遣或复查，无法逐次对应'
            continue
        if states:
            outcome = UNNAMED[states[0]]
        elif attempts:
            outcome = '已到派遣尝试'
        elif day > last:
            outcome = '未到复查日'
        else:
            outcome = '未见具名复查或尝试'
        start = _date(day-1)+' 已排期' if count else '未见前一天的具名排期'
        yield f'{start}，{_date(day)} {outcome}'


def _dispatch(data, issues):
    # Assignment and the type/count check occur in one effect. A route,
    # slot, or report line without names cannot be joined by proximity.
    for topic,label in TOPICS.items():
        tries = defaultdict(list)
        verified = defaultdict(list)
        for key,index in [('SIHAI146 TRY', tries), ('SIHAI146 VERIFIED', verified)]:
            for stamp,p in data[key]:
                if p == topic:
                    index[stamp[0]].append(stamp)
        events = [(t,'verified') for stamps in verified.values() for t in stamps]
        events += [(t,p[len(topic)+1:]) for t,p in data['SIHAI146 END'] if p.startswith(topic+'_')]
        for day, attempts in tries.items():
            if not verified[day]:
                yield f'{_date(day)} {label}尝试 {len(attempts)} 次，未见同日同题回读'
        for start,finish,phase in _lifetimes(sorted(events), {'verified'}, {'finished','cancelled'}, issues):
            day = start[0]
            if not tries[day]:
                proof = '仅见回读'
            elif len(tries[day]) != 1 or len(verified[day]) != 1 or tries[day][0] >= start:
                issues['派遣与回读顺序或数量有歧义'] += 1
                proof = '尝试无法对应回读'
            else:
                proof = '尝试后当日回读确认'
            if finish:
                end = '同题行动结案' if phase == 'finished' else '同题行动取消'
                result = f'{_date(finish[0])} {end}'
                # Some independent reviews are optional. Their scheduling
                # notices have no names, so report only a dated observation.
                if phase == 'finished' and topic in ('fleet','terms'):
                    keys = ['SIHAI92 GAP'] if topic == 'fleet' else ['SIHAI130 TERMS','SIHAI103 TERMS']
                    following = [p for k in keys for (d,_),p in data[k]
                                 if d == finish[0]+1 and p in REVIEWS]
                    if len(following) == 1:
                        result += '，次日同对另见'+REVIEWS[following[0]]
                    elif following:
                        issues['次日多份同题记录'] += 1
            else:
                result = '未见同题结束，时限未知'
            yield f'{_date(day)} {label}{proof}，{result}'


def _inquiries(data, last, issues):
    probes = data['SIHAI120 PROBE']
    due = Counter(t[0]+2 for t,p in probes if p == 'finished')
    for stamp,p in probes:
        if p in REVIEWS and not due[stamp[0]]:
            yield f'{_date(stamp[0])} 军情复查{REVIEWS[p]}，未见两天前的同对结案'
    for start,finish,phase in _lifetimes(probes, {'opened'}, {'finished','cancelled'}, issues):
        same_day = [p for (d,_),p in data['SIHAI92 CREATE'] if d == start[0]]
        source = {'nominated':'提名匹配', 'partner':'伙伴匹配', 'outside':'提名外', 'pair_only':'仅对象吻合'}
        route = source.get(same_day[0],'未明') if len(same_day) == 1 else '来源未明'
        text = f'{_date(start[0])} 军情调查（{route}）'
        if not finish:
            yield text+'，未见结束，时限未知'
        elif phase == 'cancelled':
            yield text+f'，{_date(finish[0])} 已取消'
        else:
            yield text+f'，{_date(finish[0])} 结案'+_review(probes,finish,2,last,issues)

    # TERMS has its own opening and ordinary cancellation, but the only
    # named successful terminal callback is shared by six operation types.
    # Require the same-day CREATE and a unique matched lifetime as well.
    creates = [(t,p) for t,p in data['SIHAI92 CREATE'] if p in ('nominated','partner')]
    matched = sorted(creates+data['SIHAI117 RESULT'])
    windows = list(_lifetimes(matched, {'nominated','partner'}, {'finished','cancelled'}, issues))
    direct = [(t,p) for t,p in data['SIHAI130 TERMS'] if p == 'cancelled']
    # Direct cancellation and RESULT normally refer to the same callback.
    # Retain direct evidence when the generic line alone was dropped.
    for stamp,_ in direct:
        if not any(t[0] == stamp[0] and p == 'cancelled' for t,p in matched):
            yield f'{_date(stamp[0])} 协定调查取消，缺少通用回执'
    for label,source,phase,kind,reviews in (
            ('协定调查','SIHAI130 TERMS','opened','nominated','SIHAI130 TERMS'),
            ('伙伴协定调查','SIHAI103 START','terms','partner','SIHAI103 TERMS')):
        opened = [t for t,p in data[source] if p == phase]
        for t in opened:
            text = f'{_date(t[0])} {label}'
            candidates = [s for s,p in creates if t < s and t[0] == s[0] and p == kind]
            if len(candidates) != 1 or sum(s[0]==t[0] for s in opened) != 1:
                issues['协定开始与创建无法唯一对应'] += 1
                yield text+'，缺少唯一创建记录'
                continue
            life = [(end,p) for s,end,p in windows if s == candidates[0]]
            if not life:
                yield text+'，结案有歧义'
            else:
                end,phase = life[0]
                if not end:
                    yield text+'，未见匹配的通用回执，时限未知'
                elif phase == 'cancelled':
                    yield text+f'，{_date(end[0])} 已取消'
                elif kind == 'nominated' and any(t < s <= end for s,_ in direct):
                    yield text+'，通用结案与同对取消记录冲突'
                else:
                    yield text+f'，{_date(end[0])} 同对结案'+_review(data[reviews],end,1,last,issues)
        possible = {t[0]+1 for t,p in data['SIHAI117 RESULT'] if p == 'finished'}
        possible.update(t[0]+1 for t,p in data['SIHAI146 END'] if p == 'terms_finished')
        for stamp,p in data[reviews]:
            if p in REVIEWS and stamp[0] not in possible:
                yield f'{_date(stamp[0])} {label}复查{REVIEWS[p]}，未见前一天的同对结案'


def report(rows, bid_days=None) -> list[str]:
    """Developer diagnostics for already filtered, chronological game-day messages."""
    if not rows:
        return []
    groups = defaultdict(lambda: defaultdict(list))
    created = defaultdict(list)
    issues, unnamed = Counter(), Counter()
    tags = {'SIHAI117 BID', 'SIHAI117 RESULT', 'SIHAI92 CREATE', 'SIHAI92 GAP', 'SIHAI120 PROBE',
            'SIHAI130 TERMS', 'SIHAI103 START', 'SIHAI103 TERMS',
            'SIHAI146 ASSET', 'SIHAI146 TRY', 'SIHAI146 VERIFIED', 'SIHAI146 END'}
    for i,(day,msg) in enumerate(rows):
        parts = msg.split(' ',3)
        if len(parts) < 3:
            continue
        key,phase = ' '.join(parts[:2]),parts[2]
        if key == 'SIHAI146 ASSET':
            if phase not in UNNAMED:
                continue
            if len(parts) == 3:
                unnamed[UNNAMED[phase]] += 1
                continue
        if key not in tags:
            continue
        if key == 'SIHAI92 GAP' and phase not in REVIEWS:
            continue
        if key == 'SIHAI146 END' and phase.startswith('unverified_'):
            unnamed['结束时身份未确认'] += 1
            continue
        if key == 'SIHAI92 CREATE' and phase == 'unresolved':
            issues['创建目标未知'] += 1
            continue
        pair = tuple(n.strip() for n in parts[3].split(' / ')) if len(parts)==4 else ()
        if not pair or not all(pair):
            issues['国名缺失'] += 1
        elif len(pair)!=2 or pair[0]==pair[1] or any('[' in n or ']' in n for n in pair):
            issues['国名有歧义'] += 1
        else:
            groups[pair][key].append(((day,i),phase))
            if key == 'SIHAI92 CREATE':
                created[pair[0]].append(((day,i),pair[1],phase))
    last = rows[-1][0]
    # Before and after build 129 both logs could identify as 1.0.0.
    # Without a verified period, describe a search interval only.
    days = bid_days or 240
    title_days = f'提名后 {days} 天内' if bid_days else '向后查 240 天（未核对提名期限）'
    if bid_days == 240:
        output.append('按普通提名最长 240 天查找。收集情报可保持 240 天，另外五类的专项偏好只保持 120 天。')
    output = []
    for pair,data in groups.items():
        title = ' → '.join(pair)+'　'
        bids = _bids(pair,data,created,last,issues,days)
        if bids:
            output.append(title+title_days+'，'+bids)
        output.extend(title+line for line in _appointments(data,last,issues))
        output.extend(title+line for line in _dispatch(data,issues))
        output.extend(title+line for line in _inquiries(data,last,issues))
    for heading,counts in [('未署名线人记录，不能归到某国',unnamed), ('未能对应的记录',issues)]:
        if counts:
            output.append(heading+'　'+'，'.join(f'{k} {v}' for k,v in counts.items()))
    if output:
        output.insert(0,'按行动国 → 目标国核对。同名同日只作关联，结案不证明取得情报，复查也可能反映其他来源。')
    return output
