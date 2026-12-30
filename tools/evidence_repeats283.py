"""Count rapid, same-direction survey restarts in one ordered campaign.

Only the two operation-local views establish report freshness. Names are
display labels, never network IDs, and a menu read is not a choice receipt.
"""
from collections import Counter, defaultdict
import re

if __package__:
    from .evidence_coverage import _pair
else:
    from evidence_coverage import _pair


_REASONS = frozenset(('war', 'pair', 'fleet_gap', 'terms_gap',
                      'rival', 'claim', 'incoming', 'watch', 'attribution', 'controller',
                      'actor_missing', 'target_missing', 'write_failed'))
_TOPICS = ('relative_fleet', 'diplomatic_pacts')


def _index(rows):
    # As in check_repeat268.history, even a different operation competing
    # for the same day's views makes that direction and phase ambiguous.
    phases = Counter()
    views = defaultdict(list)
    events = []
    previous = None
    for day, msg in rows:
        if previous is not None and day < previous:
            return None
        previous = day
        if not msg.startswith(('SIHAI122 ', 'SIHAI268 READ ', 'SIHAI283 REPEAT ')):
            continue
        parts = msg.split(' ', 3)
        if len(parts) != 4 or not (pair := _pair(parts[3])):
            continue
        key, token = ' '.join(parts[:2]), parts[2]
        if key == 'SIHAI122 OP':
            op = re.fullmatch(r'(created|finished)_(\w+)', token)
            if op:
                stage, kind = op.groups()
                phases[day, stage, pair] += 1
                if kind == 'probe':
                    events.append((day, pair, stage, kind))
        elif key == 'SIHAI122 VIEW':
            view = re.fullmatch(r'(created|finished)_(relative_fleet|diplomatic_pacts)_(\w+)', token)
            if view:
                stage, topic, state = view.groups()
                views[day, stage, pair, topic].append(state)
        elif key == 'SIHAI268 READ' and token in ('repeat', 'special_repeat'):
            events.append((day, pair, 'read', token))
        elif key == 'SIHAI283 REPEAT':
            events.append((day, pair, 'marker', token))
    return phases, views, events


def _close(tokens):
    # The observer emits exactly one main marker. Only unset may be
    # followed by distinct reason tokens, never by another verdict.
    if tokens in (['ai'], ['player']):
        return tokens[0], ()
    if tokens and tokens[0] == 'unset':
        reasons = tokens[1:]
        if len(set(reasons)) == len(reasons) and set(reasons) <= _REASONS:
            return 'unset', reasons or ('未知',)
    return '未知', ()


def _summary(episodes):
    reads, markers, reasons = Counter(), Counter(), Counter()
    for gap, menus, tokens in episodes:
        reads.update(menus)
        if not menus:
            reads['unknown'] += 1
        verdict, detail = _close(tokens)
        markers[verdict] += 1
        reasons.update(detail)

    def counts(values):
        return '、'.join(f'{k} {n}' for k, n in values.most_common())

    extra = f'unset 附加标记可多选，{counts(reasons)}。' if reasons else ''
    return (f'同向降权读取 repeat {reads["repeat"]} 次、special_repeat {reads["special_repeat"]} 次，'
            f'读取未知 {reads["unknown"]} 次。结案标记 {counts(markers)}。' + extra)


def _rechecks(rows):
    checks=set()
    opened=Counter()
    reading=Counter()
    bad=0
    for day,msg in rows:
        m=re.fullmatch(r'SIHAI(291 CHECK wait|291 START same|291 START changed|122 OP created_probe) (.+)',msg)
        if not m:
            continue
        item, pair=m[1],_pair(m[2])
        if not pair:
            bad+=int(item.startswith('291'))
            continue
        key=day,pair
        if item=='291 CHECK wait':
            checks.add(key)
        elif item=='122 OP created_probe':
            opened[key]+=1
        elif opened[key]!=1:
            bad+=1
        else:
            reading[key,item.rsplit(' ',1)[-1]]+=1
    if not (checks or reading or bad):
        return []
    valid=Counter()
    for (key,kind),count in reading.items():
        if opened[key]==1 and count==1 and (key,'same' if kind=='changed' else 'changed') not in reading:
            valid[kind]+=1
        else:
            bad+=count
    return [f'结案后 30 天内，暂缓条件按同向国名和日期去重读到 {len(checks)} 次。'
            f'同一网络标记仍在且实际重启，条件已变 {valid["changed"]} 次，条件仍成立 {valid["same"]} 次，'
            f'无法核对 {bad} 条。条件仍成立需复查引擎是否沿用早先的决定。读取次数不能当作阻止的行动数。']


def report(rows) -> list[str]:
    rows=list(rows)
    indexed = _index(rows)
    if indexed is None:
        return ['游戏日期发生倒退，已停止配对短期重复调查。']
    phases, views, events = indexed
    pending = {}
    fresh = Counter()
    directions = defaultdict(list)
    paired = 0
    for day, pair, stage, token in events:
        if stage in ('read', 'marker'):
            if pair in pending:
                end, menus, markers = pending[pair]
                if stage == 'read':
                    menus.add(token)
                elif day == end:
                    markers.append(token)
            continue
        valid = phases[day, stage, pair] == 1 and all(
            views[day, stage, pair, topic] == ['fresh'] for topic in _TOPICS)
        if valid:
            fresh[stage] += 1
        # Consume even an ambiguous or stale next start. Never reach back
        # over a newer finish or sort events sharing the same day.
        previous = pending.pop(pair, None)
        if stage == 'finished':
            if valid:
                pending[pair] = (day, set(), [])
        elif valid and previous is not None:
            paired += 1
            end, menus, markers = previous
            if 0 <= day - end <= 6:
                directions[pair].append((day - end, menus, markers))
    if not any(stage in ('created', 'finished') for _, _, stage, _ in events):
        return []
    rapid = [item for group in directions.values() for item in group]
    output = [
        f'调查结束和再启动时军力、协定情报均有效的同向配对 {paired} 次，'
        f'其中 0 至 6 天内再启动 {len(rapid)} 次，同日 {sum(gap == 0 for gap, _, _ in rapid)} 次。'
        f'单独满足双项有效的结案 {fresh["finished"]} 次、启动 {fresh["created"]} 次。'
    ]
    output.extend(_rechecks(rows))
    if rapid:
        output.append('短期再启动合计　' + _summary(rapid))
        for (actor, target), group in sorted(directions.items(), key=lambda item: -len(item[1]))[:5]:
            output.append(f'{actor} → {target}　短期再启动 {len(group)} 次。' + _summary(group))
        output.append('仅按国名方向和日志顺序配对，不能确认同一网络或再启动原因。'
                      '两事件间每个菜单每对记录只计一次，两个菜单可同时读取。缺少信号、结案主标记不唯一或附加标记有歧义时记为未知。')
    return output
