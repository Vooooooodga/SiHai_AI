"""One RC26–36 campaign. Report separate observations, never inferred orders."""
from collections import Counter, defaultdict
from decimal import Decimal
import re

if __package__:
    from . import evidence_personality
else:
    import evidence_personality


def _difficulty(counts):
    levels = ('平民', '学员', '少尉', '上尉', '准将', '上将', '元帅')
    seen = {int(m[1]) for msg in counts
            if (m := re.fullmatch(r'SIHAI RULES ([0-6]) .+', msg))}
    # Only the top three ranks have a separate SETUP marker. Its absence
    # on Ensign is expected. A preset alone cannot establish the RULES used.
    setup = [counts['SIHAI85 SETUP ' + label]
             for label in ('commodore', 'admiral', 'grand_admiral')]
    if len(seen) != 1 or sum(setup) > 1:
        return '难度　未读到一致的档位记录，不能确认四海征服动员是否适用。'
    level, = seen
    if any(count and level != i for i, count in enumerate(setup, 4)):
        return '难度　星系与初始化记录不一致，不能确认四海征服动员是否适用。'
    if level >= 4 and not any(setup):
        return f'难度　初始化记录为{levels[level]}，尚无星系难度复核。请先暂停核对。'
    prefix = f'难度　{levels[level]}（{level}）。'
    # RC26 sh_w30_plan -> sh_w98_consider -> sh_w98_base.
    if level > 2:
        return prefix+'四海征服动员通过难度门槛，仍要满足其他条件。'
    rejected = sum(n for msg, n in counts.items()
                   if msg.startswith('SIHAI145 HEARING institution country='))
    return (prefix+'四海征服动员要求上尉及以上。'
            f'初筛落在制度或资格的记录共 {rejected} 次，难度已足以阻止通过，其他条件可能同时不满足。'
            '这条限制不禁止原版自行开战。')


def _pair(value):
    sides = tuple(s.strip() for s in value.split(' / '))
    if (len(sides) == 2 and sides[0] != sides[1]
            and all(s and s not in ('不明帝国', 'Unknown Empire', '<gone>')
                    and not re.search(r'[\[\]=\x00-\x1f]', s) for s in sides)):
        return sides


def _date(day):
    y, offset = divmod(day, 360)
    month, d = divmod(offset, 30)
    return f'{y}.{month+1:02}.{d+1:02}'


def _gaps(rows, intel):
    """Separate simultaneous checks from prior samples and later actions."""
    cases = defaultdict(list)
    history = {}
    actions = defaultdict(list)
    defence = defaultdict(dict)
    current = defaultdict(list)
    pending, stops = {}, {}
    texts = {'fresh':'有效', 'missing':'缺失', 'stale':'过期'}
    stages = {'WATCH':'关注', 'PROBE':'关注期间创建调查', 'ALERT':'警戒',
              'save':'防御储备', 'response':'同目标军情复核', 'push':'防御动员'}
    follow = {
        'SIHAI117 BID post': '申请派驻', 'SIHAI117 BID operation': '提名调查',
        'SIHAI122 OP created_probe': '同一对象调查创建',
        'SIHAI92 CREATE nominated': '提名匹配的调查创建', 'SIHAI92 CREATE partner': '伙伴调查创建',
        'SIHAI147 PAIR claim': '宣称回调', 'SIHAI MUSTER objective': '选定动员目标',
        'SIHAI147 PAIR conquest': '征服战开战', 'SIHAI162 VIEW tier': '新军情评估',
    }
    for pos, (day, msg) in enumerate(rows):
        # The reserve events use country=... target=..., not A / B.
        # Only a named handoff can tie a domestic SAVE or PUSH to a peer.
        if msg.startswith(('SIHAI166 ', 'SIHAI204 ')):
            named = re.fullmatch(
                r'SIHAI(?:166 (WATCH|PROBE|ALERT|(?:ANNUAL|HANDOFF) (?:save|push)|FOLLOW push)'
                r'|204 (CONFIRM response)) country=([^=]+) target=([^=]+)', msg)
            if named:
                pair = _pair(named[3]+' / '+named[4])
                if (pair == (named[3], named[4]) and pair in pending
                        and 0 <= day-rows[pending[pair]][0] < 360):
                    action = named[1] or named[2]
                    defence[pending[pair]].setdefault(action.split()[-1], day)
            continue
        parts = msg.split(' ', 3)
        if len(parts) != 4:
            continue
        tag = ' '.join(parts[:3])
        if tag == 'SIHAI162 VIEW tier':
            parts[3] = parts[3].partition(' ')[2]
        pair = _pair(parts[3])
        if not pair:
            continue
        if tag.startswith('SIHAI129 POOL ') and pair in pending:
            # Every pool verdict starts a new screening, even if it
            # failed an earlier check or the fleet report is now fresh.
            stops[pending.pop(pair)] = pos
        if msg.startswith('SIHAI123 relative_fleet ') and parts[2] in texts:
            history[pair] = day
        elif tag == 'SIHAI129 POOL no_fleet_report':
            # Only pair observations that precede this check in the log.
            a, b = history.get(pair), history.get(pair[::-1])
            prior = a if a == b and a is not None and 0 <= day-a < 360 else None
            cases[day, pair].append((pos, prior))
            pending[pair] = pos
        elif parts[0] == 'SIHAI164' and parts[1] in ('INTEL', 'REVERSE'):
            current[day, pair, parts[1]].append((pos, parts[2]))
        elif tag in follow:
            actions[pair].append((pos, day, follow[tag]))
    out = []
    if cases:
        out.append('军情与动员　逐邻国初筛时先缺军情的记录。只追踪同方向、下次初筛前且在 360 天内的首项情报或征服记录。'
                   '另列同期具名防御各阶段的首次记录。时间先后不能证明因果，未具名的国家预算不归给邻国。')
    results = []
    for (day, pair), stamps in reversed(cases.items()):
        pos, prior = stamps[0]
        stop = stops.get(pos, len(rows))
        label = f'{_date(day)}　{pair[0]} → {pair[1]}'
        if len(stamps) != 1:
            results.append(label+'　同日重复，未配对。')
            continue
        a, b = (current[day, pair, kind] for kind in ('INTEL', 'REVERSE'))
        info = '缺少同期双向记录'
        if a or b:
            if (len(a) == len(b) == 1 and a[0][0] == pos+1 and b[0][0] == pos+2
                    and a[0][1] in ('missing', 'stale') and b[0][1] in texts):
                info = f'初筛当时本方{texts[a[0][1]]}，反向{texts[b[0][1]]}，目标未通过检查'
            else:
                info = '同期记录冲突或不全，未判定'
        elif prior is not None:
            x, y = intel.get((prior, pair), set()), intel.get((prior, pair[::-1]), set())
            if len(x) == len(y) == 1:
                info = f'{day-prior} 天前快照本方{texts[next(iter(x))]}，反向{texts[next(iter(y))]}，当时的反向状态未复查'
        fallback = ('下次初筛前未见后续' if stop < len(rows) and rows[stop][0]-day < 360
                    else '观察未满 360 天' if rows[-1][0]-day < 360 else '360 天内未见后续')
        later = next((f'{_date(d)} {what}' for i, d, what in actions[pair]
                      if pos < i < stop and d-day < 360), fallback)
        timeline = '，'.join(f'{_date(stamp)} {stages[key]}' for key,stamp in defence[pos].items())
        results.append(f'{label}　{info}。情报或征服　{later}。'+('具名防御　'+timeline+'。' if timeline else ''))
    out.extend(reversed(results[:12]))
    if len(results)>12:
        out.append(f'另有 {len(results)-12} 组未展开。')
    return out


_MOBILIZATION = re.compile(
    r'SIHAI166 (WATCH|ALERT|SIGHT|ESCALATE|REUSE|RETURN|REBIND|RENEW|CLEAR|WEIGH|PROBE|INQUIRY|DRY|BID (?:security|inquiry)|'
    r'CLUE (?:local_loss|race|fleet|industry|unknown|stale|pressure|contest)|MOTIVE (?:response|hidden|frontier)|'
    r'LOOK (?:reserved|unknown|incomparable)|REVIEW [a-z_]+|REOPEN|(?:ANNUAL|HANDOFF) (?:save|push)|FOLLOW push|'
    r'DEFER (?:blocked|ambiguous|horizon|frontier_horizon|frontier_refresh)|(?:WAIT|DEFER) (?:priority|refresh)|'
    r'WAIT (?:yard|income|both)|RESUME save|RETAIN (?:save|push)|'
    r'FINAL [a-z_]+|PATH [a-z_]+|STOP (?:changed|timeout|floor|material|war|sync|capacity|yard|motive|state|shortage)|GAP|SAVE|PUSH|END|READ (?:save|push))'
    r' country=(.+?)(?: target=(.+))?')


def _confirmed_defence(rows, by_country):
    """Count named plans, not repeated confirmations or unrelated national pushes."""
    confirmed = released = unlinked = 0
    for actor, events in by_country.items():
        opened = pending = target = None
        seen = ambiguous = False
        for i, action, peer in events:
            day = rows[i][0]
            if opened is not None and (day < opened or day-opened >= 360):
                opened = pending = target = None
            if action == 'SAVE':
                ambiguous = opened is not None
                opened, pending, target, seen = day, i, None, False
            elif action in ('ANNUAL save', 'HANDOFF save'):
                if pending is None or day != opened or ambiguous or target is not None:
                    ambiguous = True
                    continue
                # An isolated observer may insert the opening snapshot.
                if (i == pending+1 or (i == pending+2 and rows[i-1][0] == day and
                        re.fullmatch(r'SIHAI169 STOCK save (alloys|food|minerals) [1-9]\d* '
                                     r'(unavailable|\d+(?:\.\d+)?) country='+re.escape(actor), rows[i-1][1]))):
                    target = peer
                else:
                    ambiguous = True
            elif action == 'CONFIRM response':
                if ambiguous or target != peer:
                    unlinked += 1
                    ambiguous = True
                elif not seen:
                    seen = True
                    confirmed += 1
            elif action == 'PUSH':
                if (seen and not ambiguous and target and i+1 < len(rows) and rows[i+1] == (
                        day, f'SIHAI166 FOLLOW push country={actor} target={target}')):
                    released += 1
                opened = pending = target = None
            elif action.startswith('MOTIVE ') and opened is not None:
                # A second purpose without an intervening release or
                # cancellation can also mean two empires share this name.
                ambiguous = True
            elif action.startswith('STOP ') or action in ('END', 'CLEAR'):
                opened = pending = target = None
    return confirmed, released, unlinked


def _reserve_stocks(rows, stocks=None):
    """Display reported balances. Never infer an order from a declining balance."""
    labels = {'alloys': '合金', 'food': '食物', 'minerals': '矿物'}
    samples = []
    bad = 0
    for i, (day, msg) in enumerate(rows):
        if not msg.startswith('SIHAI169 STOCK '):
            continue
        m = re.fullmatch(r'SIHAI169 STOCK (save|review|final) (alloys|food|minerals) ([1-9][0-9]*) '
                         r'(unavailable|[0-9]+(?:\.[0-9]+)?) country=([^\[\]=\x00-\x1f]+)', msg)
        if not m or m[5] in ('不明帝国', 'Unknown Empire', '<gone>'):
            bad += 1
            continue
        if stocks is not None:
            stocks[m[5]][i] = m.groups()[:4]
        stage = {'save':'开始储备', 'review':'月度复查', 'final':'到期前复查'}[m[1]]
        stock = '不可读' if m[4] == 'unavailable' else m[4]
        samples.append(f'{_date(day)} {m[5]}　{stage}　{labels[m[2]]} {stock}，动员线 {m[3]}。')
    if not samples and not bad:
        return []
    return [f'储备库存共 {len(samples)} 条，另有 {bad} 条无法识别。列出最近 16 条，余额不能证明支出去向。',
            *samples[-16:]]


def _timeout_stock(rows, i, material, ready, events, stocks):
    """Only a matching shortfall receipt can separate the final review and STOP."""
    day = rows[i][0]
    suffix = rows[i][1].removeprefix('SIHAI166 STOP timeout')
    if not ready and i and rows[i-1] == (day, 'SIHAI197 MISS '+material[1]+suffix):
        i -= 1
    last = stocks.get(i-1)
    if (not last or rows[i-1][0] != day or last[:3] != ('review', *material.groups())):
        return '到期复查缺少紧邻的同国同材料库存。'
    threshold = Decimal(last[2])
    final = Decimal(last[3]) if last[3] != 'unavailable' else None
    if final is None:
        summary = '到期库存不可读。'
    elif (final >= threshold) != ready:
        return '到期库存读数与达标回执有冲突，不推算缺口。'
    else:
        summary = f'到期库存 {final}，缺口 {max(0, threshold-final)}。'

    # SAVE lasts 390 days, but can release only before day 360. A new
    # motive, another opening or an intervening release breaks the chain.
    active = [(j, action) for j, action in events if j < i and day-390 < rows[j][0]]
    starts = [j for j, action in active if action == 'SAVE']
    uncertain = summary+'未能唯一核对本次储备，未合并前期库存。'
    if len(starts) != 1:
        return uncertain
    start = starts[0]
    opened = rows[start][0]
    prior = next(((j, action) for j, action in reversed(events)
                  if j < start and action in ('SAVE', 'PUSH', 'END')), None)
    if (day-opened < 360 or
            (prior and prior[1] != 'END' and opened-rows[prior[0]][0] < 390) or
            any(j > start and not action.startswith(('WAIT ', 'RESUME ')) for j, action in active)):
        return uncertain
    # The day-359 callback can coincide with a monthly pulse. Keep its
    # result separate so it cannot inflate the monthly peak or hit count.
    series = [(j, sample) for j, sample in stocks.items() if start < j < i and sample[0] != 'final']
    closing = [(j, sample) for j, sample in stocks.items() if start < j < i and sample[0] == 'final']
    # Even a temporary change breaks the comparison if the empire later
    # switches back. A closing check reports the switch before FINAL short.
    for j, sample in series + closing:
        date = rows[j][0]
        if j+1 < i and rows[j+1] == (date, 'SIHAI197 INTERRUPT material'+suffix):
            if (sample[0] == 'final' and len(closing) == 1 and date-opened == 359 and j+2 < i
                    and rows[j+2] == (date, 'SIHAI166 FINAL short'+suffix)):
                if sample[3] != 'unavailable' and Decimal(sample[3]) >= Decimal(sample[2]):
                    return summary+'第 359 天主材料改变，库存与不足回执冲突，不跨材料比较。'
                return summary+'第 359 天复查记录主材料已改变、库存不足，不跨材料比较。'
            return summary+'复查记录主材料已改变，不跨材料比较。'
    if any(sample[1:3] != last[1:3] for _, sample in closing):
        return uncertain
    if len(series) < 2:
        return uncertain
    first, opening = series[0]
    # The newer observer reports the baseline between SAVE and its stock
    # snapshot. Only this one exact same-day, same-owner row may intervene.
    first_expected = start + 1
    if rows[first_expected] in ((opened, 'SIHAI217 BASELINE save below'+suffix),
                                (opened, 'SIHAI217 BASELINE save met'+suffix)):
        first_expected += 1
    if (first != first_expected or rows[first][0] != opened or opening[:3] != ('save', *material.groups())
            or any(s[:3] != last[:3] for _, s in series[1:])
            or len({rows[j][0] for j, _ in series[1:]}) != len(series)-1
            or any(rows[j][0] >= opened+360 for j, _ in series[1:-1])):
        return uncertain

    initial = '不可读' if opening[3] == 'unavailable' else opening[3]
    reviews = [(j, Decimal(s[3])) for j, s in series[1:-1] if s[3] != 'unavailable']
    text = f'{_date(opened)} 开始储备，库存 {initial}。'+summary
    if closing:
        j, snapshot = closing[0]
        date = rows[j][0]
        k = j+1
        interrupted = k < i and rows[k] in ((date, 'SIHAI197 INTERRUPT final'+suffix),
                                             (date, 'SIHAI197 INTERRUPT priority'+suffix),
                                             (date, 'SIHAI197 INTERRUPT baseline'+suffix))
        if interrupted:
            k += 1
        reasons = {'short':'库存不足', 'refresh':'原依据不足以支持次日重算', 'paused':'仍在暂停', 'safety':'本国条件不符',
                   'state':'国家计划限制', 'income':'收入不足', 'motive':'原理由失效',
                   'yard':'船坞不可用', 'priority':'预算让位', 'ineligible':'其他条件不符'}
        key = next((key for key in reasons if k < i and rows[k] == (date, 'SIHAI166 FINAL '+key+suffix)), None)
        expected = {'priority': 'priority', 'short': 'baseline'}.get(key, 'final')
        if (len(closing) != 1 or date-opened != 359
                or not key or snapshot[3] == 'unavailable' or (interrupted and
                    rows[j+1] != (date, 'SIHAI197 INTERRUPT '+expected+suffix))):
            text += '未能独立核对第 359 天库存与暂缓原因。'
        else:
            stock = Decimal(snapshot[3])
            if (stock >= threshold and key == 'short') or (stock < threshold and key == 'refresh'):
                text += '第 359 天的库存与复查结果冲突。'
            else:
                text += f'第 359 天库存 {stock}（{"达线" if stock >= threshold else "未达线"}），当时暂缓原因为{reasons[key]}。'
    if opening[3] != 'unavailable' and final is not None:
        text += f'首末库存净变化 {final-Decimal(opening[3]):+f}。'
    if not reviews:
        return text+'期限内未见可读的月检库存。'
    peak, high = max(reviews, key=lambda item: item[1])
    text += f'期限内可读月检 {len(reviews)} 次，最高 {high}（{_date(rows[peak][0])}）。'
    hits = [j for j, value in reviews if value >= threshold]
    if not hits:
        return text+f'已记录的期内月检最少还差 {threshold-high}。'
    text += f'其中 {len(hits)} 次读数达线，首次见于 {_date(rows[hits[0]][0])}。'
    waits = Counter(action for j, action in active if action.startswith('WAIT ') and j-1 in hits
                    and rows[j][0] == rows[j-1][0])
    if waits:
        text += '达线当次紧邻的暂缓记录，'+'，'.join(
            f'{_SAVE_WAITS.get(action, "原依据不足以支持次日重算" if action == "WAIT refresh" else "预算暂缓")} {n} 次'
            for action, n in waits.items())+'。'
    return text


def _reconsiderations(rows):
    """Read explicit buyer actions and covered deficits. Never infer from silence.

    Only a single same-day national entry (motive, decision, cover, in order)
    can receive a subsequent same-stage budget read. End the association on
    any intervening mandate, suspension or ambiguous identity.
    """
    if not any(msg.startswith('SIHAI265 ') for _,msg in rows):
        return []
    reasons = {'balance':'月收支恢复', 'stock':'存量恢复', 'mild':'缺口缩小',
               'alarm':'短缺警报解除', 'cannot_wait':'不能继续等待', 'known':'已有生产情报',
               'channel':'渠道或其他条件变化'}
    buyer = Counter()
    invalid = 0
    decisions = defaultdict(list)
    events = defaultdict(list)
    for index,(day,msg) in enumerate(rows):
        if msg.startswith('SIHAI265 '):
            m = re.fullmatch(r'SIHAI265 (ASK defer_floor|WITHDRAW [a-z_]+|COVER (?:push|save)) '
                             r'(buyer|country)=(.+)',msg)
            if not m or (m[2]=='country') != m[1].startswith('COVER '):
                invalid += 1
                continue
            action,_,actor = m.groups()
        elif msg.startswith('SIHAI166 '):
            m = _MOBILIZATION.fullmatch(msg)
            if not m or m[3]:
                continue
            action,actor,_ = m.groups()
        else:
            continue
        if not actor.strip() or actor.strip()!=actor or actor in ('不明帝国','Unknown Empire','<gone>') or re.search(r'[\[\]=\x00-\x1f]',actor):
            invalid += int(msg.startswith('SIHAI265 '))
            continue
        if action.startswith(('ASK ', 'WITHDRAW ')):
            reason = action.split()[1]
            if action=='ASK defer_floor' or reason in reasons:
                buyer[reason] += 1
            else:
                invalid += 1
        elif action in ('SAVE','PUSH') or action.startswith(('MOTIVE ','COVER ')):
            decisions[actor,day].append((index,action))
            events[actor].append((index,day,action))
        elif action in ('END','CLEAR') or action.startswith(('READ ','STOP ','WAIT ','RESUME ')):
            events[actor].append((index,day,action))

    admitted, seen = Counter(),Counter()
    for actor, entries in events.items():
        watching = None
        for index,day,action in entries:
            if action.startswith('READ '):
                if watching:
                    start,stage = watching
                    if day-start < 32 and action=='READ '+stage:
                        seen[stage] += 1
                        watching = None
                continue
            watching = None
            if action.startswith('COVER '):
                stage = action.split()[1]
                seq = decisions[actor,day]
                if (len(seq)!=3 or not seq[0][1].startswith('MOTIVE ') or
                        seq[1][1]!=stage.upper() or seq[2][0]!=index):
                    invalid += 1
                    continue
                admitted[stage] += 1
                watching = day,stage
    result = []
    if buyer:
        detail = '，'.join(label+' '+str(buyer[key]) for key,label in reasons.items() if buyer[key])
        result.append(f"矿物询价　因下月预计库存不足暂缓 {buyer['defer_floor']} 次，"
                      f"买方在答复前撤回 {sum(buyer[k] for k in reasons)} 次。"
                      + ('首项原因有'+detail+'。' if detail else '')+'不计为卖方拒绝或沉默。')
    if admitted:
        result.append(f"消费品有赤字且预计可维持　开始储备 {admitted['save']} 次，其中读到预算 {seen['save']} 次。"
                      f"直接动员 {admitted['push']} 次，其中读到预算 {seen['push']} 次。"
                      "只计同名国家在本阶段首 32 天内的首次读取，不能确认已下单或付款。")
    if invalid:
        result.append(f'身份、次序或标记不完整，未归因 {invalid} 条。')
    return result


def _blocked_details(rows, labels):
    """Do not ascribe a detached diagnostic to a nearby country or year."""
    stages = {'DEFER blocked':'年度评议有备战理由，未通过申请条件',
              'REVIEW insufficient':'防御复议时未确认威胁',
              'REVIEW blocked':'防御复议时预算未通过', 'REVIEW priority':'防御复议时另有优先任务或预算不适用',
              'REVIEW yard':'防御复议时船坞不可用', **_SAVE_WAITS,
              'REFRESH ineligible':'次日动员条件已变', 'REFRESH priority':'次日造舰预算让位',
              'FINAL safety':'到期前本国状况不允许动员', 'FINAL yard':'到期前船坞不可用',
              'FINAL income':'到期前收入不足', 'FINAL priority':'到期前预算让位',
              'WAIT priority':'预算暂不允许恢复储备或转入动员', 'DEFER priority':'未开启新储备或动员'}
    out = []
    for i, (day, message) in enumerate(rows):
        start = _MOBILIZATION.fullmatch(message)
        if not start and message.startswith('SIHAI199 REFRESH '):
            start = re.fullmatch(r'SIHAI199 (REFRESH (?:priority|ineligible)) country=(.+?)(?: target=(.+))?', message)
        if not start or start[1] not in stages:
            continue
        stage, actor, peer = start.groups()
        if (bool(peer) != stage.startswith('REVIEW ') or actor == peer or
                any(not v.strip() or v.strip() != v or v in ('不明帝国', 'Unknown Empire', '<gone>')
                    or re.search(r'[\[\]=\x00-\x1f]', v) for v in (actor, peer) if v)):
            continue
        suffix = ' country='+actor+(' target='+peer if peer else '')
        prefix = _date(day)+' '+actor+(' → '+peer if peer else '')+'　'+stages[stage]+'。'
        j = i+1
        if (stage in ('REVIEW yard', 'REVIEW insufficient', 'REFRESH ineligible', 'REFRESH priority')
                and (j >= len(rows) or not rows[j][1].startswith('SIHAI170 '))):
            # Older observer packages did not inspect these branches.
            continue
        failed = []
        while j < len(rows) and rows[j][0] == day:
            m = re.fullmatch(r'SIHAI170 BLOCK ([a-z0-9_]+)'+re.escape(suffix), rows[j][1])
            if (not m or m[1].startswith('route_') != stage.endswith('priority')
                    or m[1].startswith('view_') != (stage == 'REVIEW insufficient')
                    or (stage == 'REVIEW insufficient' and m[1] not in labels)):
                break
            failed.append(m[1])
            j += 1
        yard = [k for k in failed if k.startswith('yard_')]
        income = [k for k in failed if k == 'energy_income' or k.startswith('primary_')]
        detailed = stage in _SAVE_WAITS or stage in ('REVIEW yard', 'FINAL yard', 'FINAL income')
        if (not failed or len(failed) != len(set(failed)) or j == len(rows)
                or (detailed and (len(yard) != int(not stage.endswith(' income'))
                                  or bool(income) != (stage in ('WAIT income', 'WAIT both', 'FINAL income'))
                                  or len(yard)+len(income) != len(failed)))
                or rows[j] != (day, 'SIHAI170 DONE'+suffix)):
            out.append(prefix+'证据不完整，不作归因。')
        else:
            out.append(prefix+'、'.join(labels.get(k, k) for k in failed)+'。')
    return ([f'威胁或预算评议未通过、暂缓共 {len(out)} 次，列出最近 16 次。同一天可能有多个原因。']
            +out[-16:] if out else [])


def _stop_details(rows, reserve=None, stocks=None):
    """No nearest-neighbour joins. A witness must be inside the same STOP/END."""
    labels = {
        'sh_mask80_orders':'潜伏备战占用', 'task_live':'其他项目执行中',
        'sh_debate':'已有议案在复议或等候签批',
        'rest':'上轮计划结束后还在冷却',
        'prepare_short':'准备期有资源缺口', 'policy':'常规和边境例外两条储备路径均未通过',
        'mode_invalid':'战略状态未确认', 'not_develop':'当前不在发展阶段',
        'gap_not_prepare':'边境例外要求处于准备期', 'gap_not_edge':'当前没有选择边境方向',
        'gap_treasury':'边境例外所需能源或矿物的库存或月收入未过线',
        'gap_risk':'未来 12 个月有资源风险', 'gap_missing':'未能识别主要舰材',
        'gap_alloys':'合金超过 450，不适用缺料例外',
        'gap_food':'食物超过 650，不适用缺料例外',
        'gap_minerals':'矿物超过 650，不适用缺料例外',
        'primary_missing':'主舰材类型未确认', 'hold':'决策暂缓', 'peace':'未通过和平发展检查',
        'sh_aim31_lab':'科研方向优先', 'sh_course48_stalled':'现有计划停滞',
        'sh_military_call':'已有军事需求', 'sh_wear_limit':'战争负担过高',
        'timeout':'期限已到，旧记录未区分阶段', 'floor':'动员库存已到停止线',
        'material':'造舰材料改变或缺少原动员材料记录',
        'no_push':'动员已撤销', 'no_deadline':'动员已过期', 'paused':'仍处于暂缓期',
        'save_elapsed':'储备到期仍未达到动员线', 'push_elapsed':'动员期正常结束',
        'save_elapsed_ready':'复查时已达标，但储备期限已过',
        'sync':'经济更新缺失', 'motive':'原动机失效', 'yard':'船坞条件不满足',
        'yard_module':'无满足等级和所需造舰模块的基地', 'yard_control':'适用基地均不受本国控制',
        'yard_objects':'受控船坞缺少基地舰队或星系记录', 'yard_disabled':'可核对的受控船坞均已瘫痪',
        'yard_combat':'未瘫痪的船坞都在交战', 'yard_relief':'其余合格船坞均有协防标记',
        'yard_sensor':'其余合格船坞的星系均不在传感范围内', 'yard_system':'未通过其余星系安全或控制条件',
        'capacity':'舰容占用过高', 'overlap':'同时储备和动员',
        'at_war':'战争中', 'energy_stock':'能源库存不足',
        'energy_income':'能源收入不足', 'minerals_income':'矿物收入不足',
        'fauna_minerals':'兽群舰队矿物储备不足', 'mixed_minerals':'双材料舰队矿物储备不足',
        'mixed_mineral_income':'双材料舰队矿物收入不足',
        'primary_alloys_income':'合金收入不足',
        'primary_food_income':'造舰用食物收入不足', 'primary_minerals_income':'造舰用矿物收入不足',
        'food_income':'食物赤字', 'consumer_goods_income':'消费品赤字',
        'consumer_goods_runway':'按当前消费品净流量预计无法保住 300 库存',
        'recently_lost_war':'近期战败', 'is_subject':'附庸', 'is_nomadic':'游牧政体',
        'sh_trend_patrol':'已安排巡逻', 'sh_trend_ports':'已安排港口防御',
        'sh_rationing':'正在配给', 'sh_special_danger':'特殊威胁',
        'route_ai':'已非电脑国家', 'route_war':'已经参战', 'route_response':'潜伏者暴露应对优先',
        'route_material':'两套预算的造舰材料不一致', 'route_managed':'不适用 Stellar 计划',
        'route_secondary':'缺少配套的矿物造舰预算',
        'route_energy':'能源告急', 'route_crisis':'经济危机',
        'route_war_fleet':'战时造舰优先', 'route_alarm':'既有军情警报优先',
        'view_strength':'军力变化、落后时的外部压力或势均力敌时的领土争端均未达到警戒条件',
        'view_dated':'缺少可用于海军预算的近期判断',
        'view_loss':'近期本国战损干扰比较', 'view_peace':'互不侵犯条约',
        'view_trade':'商业协定', 'view_research':'科研协定',
        'view_reasons':'宣称、入侵史和本国性格等理由均未达要求',
    }
    out = _blocked_details(rows, labels) if any(m.startswith('SIHAI170 ') for _,m in rows) else []
    if not any(msg.startswith('SIHAI168 ') for _, msg in rows):
        return out
    materials = {'alloys':'合金', 'food':'食物', 'minerals':'矿物'}
    out.append('逐次中止原因　同一行可有多个条件。缺料例外只适用于边境方向，材料高于例外门槛仍可能低于动员线。')
    if stocks:
        out.append('储备到期只比较同一显示名、同一材料与动员线的记录。月检之间的库存未知，达线不能证明通过预算评议或下单。')
    for i, (day, message) in enumerate(rows):
        stop = _MOBILIZATION.fullmatch(message)
        if not stop or not stop[1].startswith('STOP ') or stop[1] == 'STOP war':
            continue
        name = stop[2]
        suffix = ' country='+name
        j = i + 1
        evidence = []
        while j < len(rows) and rows[j][0] == day and rows[j][1].startswith('SIHAI168 '):
            msg = rows[j][1]
            if not msg.endswith(suffix):
                break
            evidence.append(msg[9:-len(suffix)])
            j += 1
        prefix = _date(day)+' '+name+'　'
        ready = evidence[:1]
        material = re.fullmatch(r'MATERIAL (alloys|food|minerals) (\d+)', evidence[1] if len(evidence)>1 else '')
        failures = [s[5:] for s in evidence[2:] if re.fullmatch(r'FAIL \w+', s)]
        if (stop[3] or not name.strip() or re.search(r'[\[\]=\x00-\x1f]', name)
                or name in ('不明帝国', 'Unknown Empire', '<gone>')
                or j >= len(rows) or rows[j] != (day, 'SIHAI166 END'+suffix)
                or ready not in (['READY yes'], ['READY no']) or not material
                or not failures or len(set(failures)) != len(evidence)-2
                or (stop[1] == 'STOP material') != (failures == ['material'])
                or (stop[1] == 'STOP timeout' and (
                    failures not in (['timeout'], ['save_elapsed'], ['save_elapsed_ready'], ['push_elapsed'])
                    or (failures == ['save_elapsed'] and ready != ['READY no'])
                    or (failures == ['save_elapsed_ready'] and ready != ['READY yes'])))
                or (stop[1] != 'STOP timeout' and
                    any(k in ('timeout', 'save_elapsed', 'save_elapsed_ready', 'push_elapsed') for k in failures))):
            out.append(prefix+'中止记录缺失或有冲突，不作归因。')
            continue
        out.append(prefix+materials[material[1]]+('达到动员线 ' if ready == ['READY yes'] else '未达动员线 ')+
                   material[2]+'。'+ '、'.join(labels.get(k, k) for k in failures)+'。')
        if stocks and reserve is not None and failures in (['save_elapsed'], ['save_elapsed_ready']):
            out[-1] += _timeout_stock(rows, i, material, ready == ['READY yes'],
                                     reserve.get(name, ()), stocks.get(name, {}))
    return out


_SAVE_WAITS = {'WAIT yard':'储备暂缓，船坞不可用', 'WAIT income':'储备暂缓，净收入偏低',
               'WAIT both':'储备暂缓，船坞与净收入均未达标'}


def _save_waits(rows, events, totals):
    """Only an explicit RESUME can close a wait as recovered."""
    waits = sum(totals[k] for k in _SAVE_WAITS)
    if not waits and not totals['RESUME save']:
        return []
    recovered = released = ended = 0
    for country, track in events.items():
        opened = waiting = None
        suffix = ' country='+country
        for i, action in track:
            day = rows[i][0]
            # A SAVE has a 360-day deadline and 30 more days for cleanup.
            # Overlapping openings under one display name are ambiguous.
            if action == 'SAVE':
                opened = day if opened is None or day >= opened+390 else None
                waiting = None
            elif action in _SAVE_WAITS:
                if opened is None or waiting is not None or day >= opened+360:
                    opened = waiting = None
                else:
                    waiting = day
            elif action == 'RESUME save':
                if waiting is not None and waiting < day < opened+360:
                    recovered += 1
                    if i+1 < len(rows) and rows[i+1] == (day, 'SIHAI166 PUSH'+suffix):
                        released += 1
                opened = waiting = None
            elif action.startswith('STOP '):
                # STOP can interpose diagnostics before END. A detached
                # END or a later activation is not evidence for this wait.
                if waiting is not None and day < opened+390 and action != 'STOP floor':
                    j = i+1
                    while (j < len(rows) and rows[j][0] == day and
                           re.fullmatch(r'SIHAI168 [^=]+'+re.escape(suffix), rows[j][1])):
                        j += 1
                    if j < len(rows) and rows[j] == (day, 'SIHAI166 END'+suffix):
                        ended += 1
                opened = waiting = None
            elif action not in ('WAIT priority', 'WAIT refresh'):
                opened = waiting = None
    return [f"储备短暂延后 {waits} 次，船坞不可用 {totals['WAIT yard']}，净收入偏低 {totals['WAIT income']}，"
            f"两者兼有 {totals['WAIT both']}。恢复回执 {totals['RESUME save']} 条。",
            f"从同国储备开始核对，暂缓后确认恢复 {recovered} 次，其中当次转动员 {released} 次。"
            f"未见恢复即结束 {ended} 次，结果未确认 {waits-recovered-ended} 次。"]


def reserve_lots(rows):
    """Match a market invocation in the original stream, before filtering by topic."""
    hold_reason = {'runtime':'四海未就绪', 'budget':'预算通道不符', 'safety':'安全或财政限制',
                   'policy':'国家任务冲突', 'income':'收入余量不足', 'motive':'原动机失效',
                   'yard':'船坞不可用', 'plan':'储备状态或时限不符'}
    held = Counter()
    reason = re.compile(r'SIHAI142 NAVY reason reserve(?: country=([^\[\]=\x00-\x1f]+))?')
    detail = re.compile(r'SIHAI227 LOT (alloys|food|minerals)' + r' ([0-9]+(?:\.[0-9]+)?)'*4 + r' country=(.+)')
    paid = re.compile(r'SIHAI142 NAVY paid (alloys|food|minerals) country=([^\[\]=\x00-\x1f]+)')
    decision = re.compile(r'SIHAI195 LOT (promote|short|held) country=(.+)')
    observed = any(msg == 'SIHAI147 OBS ready' for _, msg in rows)
    # A second receipt for the same display name and day cannot be
    # disambiguated. The market's supply cooldown precludes a second lot.
    receipts = Counter((day, msg.partition(' country=')[2]) for day, msg in rows
                       if msg.startswith('SIHAI195 LOT '))
    starts = [(i, day, m[1]) for i, (day, msg) in enumerate(rows) if (m := reason.fullmatch(msg))]
    if not starts and not receipts:
        return []
    counts = Counter()
    lots = Counter()
    for i, day, buyer in starts:
        if i+1 >= len(rows) or rows[i+1][0] != day:
            continue
        payment = paid.fullmatch(rows[i+1][1])
        if not payment:
            continue
        good, country = payment.groups()
        if buyer is not None and buyer != country:
            continue
        if country.strip() != country or country in ('不明帝国', 'Unknown Empire', '<gone>'):
            continue
        counts['paid'] += 1
        suffix = ' country='+country
        j = i+2
        if j < len(rows) and rows[j][1].startswith('SIHAI227 LOT '):
            record = detail.fullmatch(rows[j][1])
            if not record or rows[j][0] != day or record[1] != good or record[6] != country:
                continue
            delta = Decimal(record[3])-Decimal(record[2])
            if delta not in (25, 50, 100) or Decimal(record[4]) <= Decimal(record[5]):
                continue
            lots[good, int(delta)] += 1
            j += 1
        snapshot = None
        if j < len(rows) and rows[j][1].startswith('SIHAI142 NAVY reserve '):
            snapshot = rows[j]
            j += 1
        if j >= len(rows) or rows[j][0] != day or receipts[day, country] != 1:
            continue
        lot = decision.fullmatch(rows[j][1])
        if not lot or lot[2] != country:
            continue
        action = lot[1]
        result = 'short' if action == 'short' else 'reached'
        if (observed or snapshot) and snapshot != (day, 'SIHAI142 NAVY reserve '+result+suffix):
            continue
        if action == 'held':
            cause = next((label for key, label in hold_reason.items()
                          if j+1 < len(rows) and rows[j+1] == (day, 'SIHAI195 HOLD '+key+suffix)), '未定位')
            held[cause] += 1
        if action == 'promote':
            if j+1 >= len(rows) or rows[j+1] != (day, 'SIHAI166 PUSH'+suffix):
                continue
            counts[good] += 1
            if j+2 < len(rows) and rows[j+2][0] == day:
                prefix = 'SIHAI166 FOLLOW push'+suffix+' target='
                note = rows[j+2][1]
                if note.startswith(prefix) and _pair(country+' / '+note[len(prefix):]):
                    counts['defence'] += 1
        counts[action] += 1
    linked = sum(counts[k] for k in ('promote', 'short', 'held'))
    out = [f"储备补缺记录 {len(starts)} 条，紧邻同日付款 {counts['paid']} 条。"
           f"付款后立即转动员 {counts['promote']} 次（合金 {counts['alloys']}、食物 {counts['food']}、矿物 {counts['minerals']}），"
           f"其中具名防御回读 {counts['defence']} 次。仍未达线 {counts['short']} 次，达线暂缓 {counts['held']} 次。",
           f"补缺记录中证据不全或冲突 {len(starts)-linked} 条，另有未配对的购后复核回执 {sum(receipts.values())-linked} 条。"
           "两项可能重合。旧版可能没有购后复核记录。转动员已计入动员总数，不能证明下单或造舰。"]
    if lots:
        goods = {'alloys':'合金','food':'食物','minerals':'矿物'}
        out.append('贸易余额减少并核实入库数量　'+'，'.join(
            f'{goods[g]}每笔 {amount} 单位共 {n} 笔' for (g,amount),n in sorted(lots.items()))+'。')
    if held:
        out.append('购后暂缓，首个记录的限制　'+'，'.join(f'{label} {n}' for label,n in held.items())+'。')
    return out


def _reserve_retries(rows, observed):
    """A SAVE or direct PUSH consumes the previous lesson, even on a mismatch."""
    if not any(msg.startswith('SIHAI197 ') for _, msg in rows):
        return []
    tag = re.compile(r'SIHAI197 (MISS|RETRY|READ) (alloys|food|minerals) country=([^\[\]=\x00-\x1f]+)')
    interrupt = re.compile(r'SIHAI197 INTERRUPT (pause|priority|refresh|final|material|baseline) country=([^\[\]=\x00-\x1f]+)')
    memory, active, plans = {}, {}, {}
    counts = Counter()
    evaluated, detached = set(), set()
    for i, (day, msg) in enumerate(rows):
        if msg.startswith('SIHAI197 '):
            held = interrupt.fullmatch(msg)
            if held:
                if held[2].strip() != held[2] or held[2] in ('不明帝国', 'Unknown Empire', '<gone>'):
                    continue
                # A material switch also breaks attribution to the prior
                # retry, even in a player log without STOCK observations.
                if held[1] == 'material':
                    active.pop(held[2], None)
                if held[2] in plans and 0 <= day-plans[held[2]][0] < 390:
                    plans.pop(held[2])
                    counts[held[1]] += 1
                else:
                    counts['unlinked'] += 1
                continue
            m = tag.fullmatch(msg)
            if not m or m[3].strip() != m[3] or m[3] in ('不明帝国', 'Unknown Empire', '<gone>'):
                continue
            action, good, country = m.groups()
            suffix = ' country='+country
            if action == 'MISS':
                memory.pop(country, None)
                if i+1 < len(rows) and rows[i+1] == (day, 'SIHAI166 STOP timeout'+suffix):
                    counts['miss'] += 1
                    original = plans.get(country)
                    if original and 360 <= day-original[0] < 390:
                        memory[country] = day, good, original[1]
            elif action == 'READ':
                run = active.get(country)
                if run and good == run[1] and 0 <= day-run[0] < 32:
                    evaluated.add(run[2])
                else:
                    detached.add((day, country, good))
            else:
                prior = memory.pop(country, None)
                active.pop(country, None)
                j = i+1
                if j < len(rows) and rows[j] == (day, 'SIHAI166 GAP'+suffix):
                    j += 1
                if j >= len(rows) or rows[j] != (day, 'SIHAI166 SAVE'+suffix):
                    continue
                counts['start'] += 1
                if (prior and prior[1] == good and 360 <= day-prior[0] < 1080 and i > 0
                        and rows[i-1] == (day, prior[2]+suffix)):
                    active[country] = day, good, j
                    counts[good] += 1
            continue
        if msg.startswith('SIHAI169 STOCK '):
            sample, _, country = msg.partition(' country=')
            if country in active and sample.split()[3:4] != [active[country][1]]:
                del active[country]
            continue
        if not msg.startswith(('SIHAI166 SAVE ', 'SIHAI166 PUSH ', 'SIHAI166 STOP ',
                               'SIHAI166 MOTIVE ', 'SIHAI166 END ')):
            continue
        action, _, country = msg.partition(' country=')
        plans.pop(country, None)
        if action == 'SIHAI166 SAVE':
            # Require the original decision even in a log segment that
            # starts midway through a reserve. No guessing across reloads.
            k = i-1
            suffix = ' country='+country
            if k >= 0 and rows[k] == (day, 'SIHAI166 GAP'+suffix):
                k -= 1
            if k >= 0 and rows[k][0] == day and rows[k][1].startswith('SIHAI197 RETRY '):
                retry = tag.fullmatch(rows[k][1])
                if retry and retry[3] == country:
                    k -= 1
            if k >= 0 and rows[k][0] == day:
                motive, _, payer = rows[k][1].partition(' country=')
                if payer == country and motive in ('SIHAI166 MOTIVE hidden', 'SIHAI166 MOTIVE frontier',
                                                  'SIHAI166 MOTIVE response'):
                    plans[country] = day, motive
        if action in ('SIHAI166 SAVE', 'SIHAI166 PUSH'):
            memory.pop(country, None)
        run = active.get(country)
        if not run or i == run[2]:
            continue
        # The 180-day modifier can end before the underlying SAVE. Follow
        # only that plan, stopping on a new motive, opening or cancellation.
        del active[country]
        age = day-run[0]
        if action == 'SIHAI166 PUSH' and 0 <= age < 360:
            counts['push'] += 1
            counts['read_then_push'] += run[2] in evaluated
        elif (action.startswith('SIHAI166 STOP ') and action not in ('SIHAI166 STOP floor','SIHAI166 STOP material')
              and age < 390 and (action != 'SIHAI166 STOP timeout' or age >= 360)):
            counts['stop'] += 1
    linked = counts['alloys']+counts['food']+counts['minerals']
    out = [f"储备到期未达线并留下记录 {counts['miss']} 次，再次启动储备加权 {counts['start']} 次。"
           f"能核对上次同国、同动机、同材料记录 {linked} 次（合金 {counts['alloys']}、食物 {counts['food']}、矿物 {counts['minerals']}）。"]
    if any(counts[k] for k in ('pause', 'priority', 'refresh', 'final', 'material', 'baseline', 'unlinked')):
        out.append(f"本次储备不再用于推断下次加权。因船坞或收入暂停 {counts['pause']} 次，"
                   f"因预算让位 {counts['priority']} 次，到期前资格失效 {counts['final']} 次，"
                   f"月检依据不足以支持次日重算 {counts['refresh']} 次，"
                   f"舰容使用率低于和平期目标 {counts['baseline']} 次，"
                   f"主材料改变 {counts['material']} 次，未对应到储备起点 {counts['unlinked']} 条。"
                   "原计划仍可继续。")
    if linked:
        out.append(f"已配对的储备转动员 {counts['push']} 笔，再次中止 {counts['stop']} 笔，"
                   f"结果未确认 {linked-counts['push']-counts['stop']} 笔。")
    if evaluated or detached or (observed and linked):
        out.append(f"已配对的储备中，前 32 天读到加权 {len(evaluated)} 笔，其中随后转入动员 {counts['read_then_push']} 笔。"
                   f"未配对求值按同国同材料同日去重后 {len(detached)} 条。求值可能来自预览，不能证明付款或造舰。")
    return out


def _push_refresh(rows, reserve):
    """Keep raw read order: the first read of the day may precede the request."""
    if not any(msg.startswith('SIHAI199 ') for _, msg in rows):
        return []
    trace = defaultdict(list)
    invalid = observers = 0
    for i, (day, msg) in enumerate(rows):
        if msg == 'SIHAI199 OBS ready':
            observers += 1
            continue
        if not msg.startswith(('SIHAI199 ', 'SIHAI166 READ push ')):
            continue
        m = re.fullmatch(r'(?:SIHAI199 (REFRESH (?:requested|expired|ineligible|priority)|'
                         r'HULL completed|EXEMPT (?:ordinary|machine|militant))|SIHAI166 READ push) country=([^\[\]=\x00-\x1f]+)', msg)
        if not m or m[2].strip() != m[2] or m[2] in ('不明帝国', 'Unknown Empire', '<gone>'):
            invalid += msg.startswith('SIHAI199 ')
            continue
        trace[m[2]].append((i, m[1] or 'READ push'))
    counts, exemptions = Counter(), defaultdict(set)
    deferred = defaultdict(Counter)
    reads, same_day, detached = set(), set(), set()
    delivered = set()
    if observers > 1:
        return ['本局动员观察标记重复，不按国名关联重算、求值与完工。']
    if not trace and not invalid and not any(
            action == 'PUSH' for events in reserve.values() for _, action in events):
        return []
    for name in sorted(trace.keys() | reserve.keys()):
        events = trace[name]
        events.extend((i, a) for i,a in reserve.get(name, ())
                      if a in ('PUSH', 'SAVE', 'END') or a.startswith(('MOTIVE ', 'STOP ')))
        pushes = Counter(rows[i][0] for i,a in events if a == 'PUSH')
        decisions = Counter(rows[i][0] for i,a in events if a.startswith('REFRESH '))
        for day, n in pushes.items():
            if not decisions[day+1]:
                counts['pending' if rows[-1][0] <= day+1 else 'missing'] += n
        opened = request = previous_push = None
        for i, action in sorted(events):
            day = rows[i][0]
            if action.startswith('REFRESH '):
                request = None
                if opened == day-1 and decisions[day] == 1:
                    counts[action.split()[1]] += 1
                    if i and rows[i-1][0] == day:
                        due = re.fullmatch(r'SIHAI207 DUE (market|monthly|final) country='+re.escape(name), rows[i-1][1])
                        if due:
                            deferred[due[1]][action.split()[1]] += 1
                    if action == 'REFRESH requested':
                        request = i
                else:
                    counts['unmatched'] += 1
            elif action == 'HULL completed':
                # Count a launch only after a real observed budget read,
                # never an earlier ship on the same day or in another plan.
                counts['hulls'] += 1
                if request in reads and day-opened < 150:
                    delivered.add(request)
            elif action == 'READ push' or action.startswith('EXEMPT '):
                if request is not None and day-opened < 32:
                    if action == 'READ push':
                        reads.add(request)
                        if day == rows[request][0]:
                            same_day.add(request)
                    else:
                        exemptions[request].add(action.split()[1])
                elif action.startswith('EXEMPT '):
                    detached.add((day, name))
            else:
                # A new motive, SAVE, STOP or END closes this observation.
                request = None
                opened = None
                if action == 'PUSH':
                    if pushes[day] == 1 and (previous_push is None or day-previous_push >= 180):
                        opened = day
                    previous_push = day
                elif action == 'END' or action.startswith('STOP '):
                    previous_push = None
    out = [f"同国动员次日核对　请求战略重算 {counts['requested']} 次，已过期 {counts['expired']} 次，"
           f"条件失效 {counts['ineligible']} 次，预算让位 {counts['priority']} 次。"
           f"未能唯一配对的复核 {counts['unmatched']} 条，格式或身份不明 {invalid} 条。"]
    for source, title in (('market','市场补买'), ('monthly','月检'), ('final','到期前复查')):
        if source in deferred:
            stats = deferred[source]
            out.append(f"{title}转入动员后，Mac 延后评估遇到的次日重算结果　请求 {stats['requested']}，"
                       f"过期 {stats['expired']}，条件失效 {stats['ineligible']}，预算让位 {stats['priority']}。"
                       "是否获得原生许可另看同日编号样本。")
    if counts['pending'] or counts['missing']:
        out.append(f"未见次日复核的动员中，记录尚未越过复核日 {counts['pending']} 次，"
                   f"已过复核日 {counts['missing']} 次。无法仅凭缺失判断原因。")
    if not observers:
        out.append("未见本局动员观察标记，无法判断扩张降权、造舰预算求值或军舰完工。")
        return out
    if counts['requested'] or detached:
        kinds = Counter(next(iter(s)) if len(s) == 1 else 'mixed' for s in exemptions.values())
        out.append(f"动员开始后的首 32 天内，请求后读到造舰预算 {len(reads)} 笔（其中请求当天 {len(same_day)} 笔），"
                   f"读到扩张期合金豁免 {len(exemptions)} 笔"
                   f"（普通 {kinds['ordinary']}、智械 {kinds['machine']}、强硬 {kinds['militant']}、多类 {kinds['mixed']}），"
                   f"两者均有 {len(reads.intersection(exemptions))} 笔。每个计划只计一次，未配对豁免按同国同日计 {len(detached)} 条。"
                   "请求不能证明引擎已重算，求值可能来自预览，不能证明已经下单造舰。")
    if counts['hulls'] or reads:
        out.append(f"动员期观察到本国军舰完工 {counts['hulls']} 次。有 {len(delivered)} 个计划依次出现"
                   "次日重算请求、造舰预算求值和期内完工。旧订单也可能在此时完工。")
    return out


def _mobilization(rows, observed):
    """Keep directed evidence and domestic decisions separate, even on the same day."""
    labels = {
        'WATCH':'观察', 'ALERT':'警戒', 'SAVE':'储备', 'PUSH':'动员', 'END':'结束',
        'PROBE':'同一对象已启动调查',
        'SIGHT':'本国可见军力触发复议',
        'ESCALATE':'原有关注转为威胁复议',
        'LOOK reserved':'已有调查或回执',
        'LOOK unknown':'仍缺有效军情',
        'LOOK incomparable':'仍无法比较军力',
        'TREND':'趋势关注定期复查', 'COMPARE':'调查结案后重查较早判断', 'QUIET':'重新比较后威胁依据不足',
        'WEIGH':'间谍网评分读到关注条件',
        'BID security':'调查行动评分读到安全背景 ×4',
        'BID inquiry':'调查行动评分读到缺报或兼有贸易背景 ×2.5',
        'INQUIRY':'缺报关注与实际调查对象一致',
        'DRY':'结案复查仍缺军情，暂停追问该目标舰力',
        'GAP':'为边境计划补足材料', 'STOP sync':'未见近期经济更新', 'STOP yard':'失去可用船坞',
        'STOP capacity':'舰容接近用满', 'STOP motive':'原理由失效', 'STOP state':'国家计划限制',
        'STOP shortage':'财政或物资不足',
        'STOP material':'原动员舰材不符或未记录',
        'SELECT span':'储备不足，优先选择依据尚可维持一个月的邻国',
        'SELECT refresh':'库存达线，优先选择依据能覆盖次日的邻国',
        'DEFER refresh':'年审时防御依据不足以支持次日重算',
        'DEFER frontier_refresh':'年审时边疆依据不足以支持次日重算',
        'DEFER ambiguous':'年审时警戒对象不唯一',
        'REVIEW ambiguous':'防御复议时警戒对象不唯一',
        'REVIEW refresh':'防御复议时原依据不足以支持次日重算',
        'WAIT refresh':'储备月检时原依据不足以支持次日重算',
        'FINAL refresh':'到期前原依据不足以支持次日重算',
        'CONFIRM response':'新军情继续支持同一邻国的防御储备',
        'FINAL short':'到期前库存不足', 'FINAL promote':'到期前通过动员复核',
        'FINAL priority':'到期前预算让位', 'FINAL paused':'到期前仍暂停',
        'FINAL safety':'到期前本国条件不满足', 'FINAL state':'到期前国家计划限制',
        'FINAL income':'到期前收入不足', 'FINAL motive':'到期前原理由失效',
        'FINAL yard':'到期前船坞不可用', 'FINAL ineligible':'到期前其他限制',
        'MOTIVE response':'应对威胁', 'MOTIVE hidden':'潜伏备战', 'MOTIVE frontier':'边境竞争',
        'STOP changed':'条件变化', 'STOP timeout':'到期', 'STOP floor':'库存见底', 'STOP war':'参战',
        'CLUE local_loss':'本国战损', 'CLUE race':'军备竞争迹象',
        'CLUE fleet':'相对军力变化', 'CLUE industry':'相对经济变化',
        'CLUE unknown':'未掌握邻国军情', 'CLUE stale':'邻国军情过期',
        'CLUE pressure':'军力劣势且有宣称压力或未缓和的宿敌关系',
        'CLUE contest':'军国帝国与同一邻国舰力相当且存在领土争端',
        'REUSE':'沿用结案后已有的同一邻国判断', 'CLEAR':'新判断撤销原警戒',
        'RETURN':'原关注结束后因调查复议转入新警戒', 'REVIEW spacing':'尚在两次选择的最短间隔内',
        'REBIND':'原关注仍有效，依据核实报告重新选定同一邻国',
        'RENEW':'年审保留同一警戒对象，军情有效期不变',
        'REVIEW horizon':'库存未达线，警戒依据剩余有效期不超过 30 天',
        'REVIEW rest':'休整中，已记录警戒，未提交预算',
        'REVIEW rest_horizon':'休整期覆盖剩余军情有效期，未新增警戒',
        'DEFER horizon':'年度评议时库存未达线，警戒依据剩余有效期不超过 30 天',
        'blocked horizon':'警戒依据剩余有效期不超过 30 天，未选储备补缺',
        'DEFER frontier_horizon':'边疆目标或宣称时限不足，暂缓储备',
        'blocked frontier_horizon':'边疆目标或宣称时限不足，未选储备补缺',
        'blocked refresh':'警戒依据不足以维持到次日，未选储备补缺',
        'blocked frontier_refresh':'边疆依据不足以维持到次日，未选储备补缺',
        'CHECK reserved':'已有调查或待处理的回执', 'CHECK unknown':'缺少有效军情',
        'CHECK incomparable':'军力不可比', 'CHECK lapsed':'原警戒依据已失效',
        'CHECK blocked':'储备或预算不可用，或警戒目标有歧义',
        'CHECK retained':'新判断仍支持原警戒', 'CHECK unconfirmed':'重读后未确认原警戒',
        'RETAIN save':'秘密备战让位，保留现有储备',
        'RETAIN push':'秘密备战让位，保留现有动员',
        'REVIEW unselected':'非本期关注邻国', 'REVIEW occupied':'已有任务或当前不适用',
        'REVIEW protected':'关系或情报条件不符', 'REVIEW insufficient':'证据不足以追加防御',
        'REVIEW expired':'警戒未通过复核', 'REVIEW blocked':'财政或计划未通过',
        'REVIEW yard':'船坞不可用', 'REVIEW referred':'交由现有预算评议',
        'REVIEW priority':'已有优先任务或预算不适用',
        'DEFER blocked':'年度评议有动机但未通过申请条件',
        'DEFER priority':'暂不接受新计划', 'WAIT priority':'预算暂不允许恢复储备或转入动员',
        **_SAVE_WAITS, 'RESUME save':'储备恢复',
        'REOPEN':'月检重新提交同一警戒对象',
        'ANNUAL save':'年审批准针对该邻国的防御储备', 'ANNUAL push':'年审批准针对该邻国直接动员',
        'HANDOFF save':'针对该邻国进入储备', 'HANDOFF push':'针对该邻国直接动员',
        'FOLLOW push':'对该邻国的防御储备转入动员',
        'READ save':'储备预算求值', 'READ push':'造舰预算求值',
        'PATH closed':'关注已撤销或消耗', 'PATH paused':'军情调查暂停',
        'PATH changed':'对象或依据已改变', 'PATH reserved':'同一目标已有调查或等待复查',
        'PATH busy':'已有行动',
        'PATH influence':'影响力不足', 'PATH energy':'能量或月收入不足',
        'PATH energy_both':'能量币不足 400 且月收入低于 4',
        'PATH energy_stock':'仅能量币库存低于 400',
        'PATH energy_income':'仅能量币月收入低于 4',
        'PATH funding':'经费或国内条件未通过', 'PATH absent':'未见对应网络',
        'PATH context':'另有任务或限制', 'PATH personnel':'无驻员且无可用特使',
        'PATH excluded':'其他选网条件未通过', 'PATH posting':'符合派驻条件',
        'PATH level':'渗透等级不足', 'PATH power':'可用谍报点不足',
        'PATH ready':'符合调查条件', 'PATH unknown':'原因未明',
    }
    histories = defaultdict(list)
    reserve = defaultdict(list)
    defence = defaultdict(list)
    totals, reads = Counter(), set()
    invalid = 0
    for i, (day, msg) in enumerate(rows):
        if msg.startswith(('SIHAI142 NAVY blocked horizon ', 'SIHAI142 NAVY blocked frontier_horizon ',
                           'SIHAI142 NAVY blocked refresh ', 'SIHAI142 NAVY blocked frontier_refresh ')):
            match = re.fullmatch(r'SIHAI142 NAVY (blocked (?:frontier_)?(?:horizon|refresh)) country=(.+?)(?: target=(.+))?', msg)
        elif msg.startswith('SIHAI202 SELECT '):
            match = re.fullmatch(r'SIHAI202 (SELECT (?:span|refresh)) country=(.+?) target=(.+)', msg)
        elif msg.startswith('SIHAI204 CONFIRM '):
            match = re.fullmatch(r'SIHAI204 (CONFIRM response) country=(.+?) target=(.+)', msg)
        elif msg.startswith('SIHAI205 '):
            match = re.fullmatch(r'SIHAI205 (COMPARE|TREND|QUIET) country=(.+?) target=(.+)', msg)
        elif msg.startswith('SIHAI206 CHECK '):
            match = re.fullmatch(r'SIHAI206 (CHECK [a-z_]+) country=(.+?) target=(.+)', msg)
        elif msg.startswith('SIHAI166 ') and not msg.startswith('SIHAI166 SKIP '):
            match = _MOBILIZATION.fullmatch(msg)
        else:
            continue
        if not match:
            invalid += 1
            continue
        action, country, target = match.groups()
        directed = action.startswith(('WATCH', 'ALERT', 'SIGHT', 'ESCALATE', 'LOOK ', 'REUSE', 'RETURN', 'REBIND', 'RENEW', 'CLEAR', 'WEIGH', 'PROBE', 'INQUIRY', 'DRY', 'BID ', 'CLUE ', 'PATH ',
                                      'REVIEW ', 'REOPEN', 'ANNUAL ', 'HANDOFF ', 'FOLLOW ', 'SELECT ', 'CONFIRM ', 'COMPARE', 'TREND', 'QUIET', 'CHECK '))
        if (action not in labels or directed != bool(target) or target == country or
                any(name.strip() != name or name in ('不明帝国', 'Unknown Empire', '<gone>') or
                    re.search(r'[\[\]=\x00-\x1f]', name) for name in (country, target) if name)):
            invalid += 1
            continue
        if action.startswith(('READ ', 'BID ')) or action in ('WEIGH', 'DRY'):
            # A trigger may be evaluated repeatedly. Count actor-days, not executions.
            key = (country, target, action, day)
            if key in reads:
                continue
            reads.add(key)
        totals[action] += 1
        if (action in ('SAVE','ANNUAL save','HANDOFF save','CONFIRM response','PUSH','CLEAR','END')
                or action.startswith(('MOTIVE ', 'STOP '))):
            defence[country].append((i, action, target))
        if action == 'FINAL promote' and i+1 < len(rows) and rows[i+1] == (
                day, f'SIHAI166 PUSH country={country}'):
            totals['final_confirmed'] += 1
        if action == 'CLUE contest' and i+1 < len(rows) and rows[i+1] == (
                day, f'SIHAI166 ALERT country={country} target={target}'):
            totals['contest_alert'] += 1
        if (action.startswith(('MOTIVE ', 'STOP ', 'WAIT ')) or
                action in ('SAVE', 'RESUME save', 'END', 'PUSH', 'ANNUAL push', 'HANDOFF push', 'FOLLOW push')):
            reserve[country].append((i, action))
        track = histories[country]
        # Do not let many read-days hide the decision. Bound the range by
        # the same 32-day gate and break it at any intervening country event.
        if (action.startswith('READ ') and track and track[-1][2] == action
                and day-track[-1][0] < 32):
            first, _, _, _, count = track[-1]
            track[-1] = (first, day, action, None, count+1)
        else:
            track.append((day, day, action, target, 1))
    lots = reserve_lots(rows)
    lots.extend(_reserve_retries(rows, observed))
    lots.extend(_push_refresh(rows, reserve))
    if not histories and not invalid:
        return ['动员跟踪　未见具名计划记录，无法判断是否启用或触发。'] + lots

    out = ['动员跟踪　'+'，'.join(f'{labels[k]} {totals[k]}' for k in
                            ('WATCH','ALERT','SAVE','PUSH','END'))+'。']
    if totals['SELECT span']:
        out.append(f"年审库存不足时优先选中可持续到下月的威胁 {totals['SELECT span']} 次。选择后还要核对预算。")
    if totals['SELECT refresh']:
        out.append(f"年审库存达线时优先选中可持续到次日的威胁 {totals['SELECT refresh']} 次。选择后还要核对预算。")
    deferred = [f"{labels[k]} {totals[k]} 次" for k in ('DEFER refresh', 'DEFER frontier_refresh',
                'REVIEW refresh', 'WAIT refresh', 'FINAL refresh', 'DEFER ambiguous', 'REVIEW ambiguous') if totals[k]]
    if deferred:
        out.append('未转入动员的检查记录，'+'，'.join(deferred)+'。同一计划可能被多次检查。')
    checks = [f'{labels[k]} {totals[k]}' for k in labels if k.startswith('CHECK ') and totals[k]]
    if checks:
        out.append('防御储备期内，军情或警戒将到期时复查原邻国　'+'，'.join(checks)+
                   '。同一次复查可能也有警戒续期记录，不合计为两次。')
    if totals['CONFIRM response']:
        plans, releases, detached = _confirmed_defence(rows, defence)
        out.append(f"新军情维持原警戒 {totals['CONFIRM response']} 次，按双方显示名可关联防御储备 {plans} 笔，"
                   f"其中在原期限内转入同目标动员 {releases} 笔。未配对的确认记录 {detached} 条。"
                   "同名、改名或缺行会影响关联，不能据此判断造舰或推断没有这次情报就不会动员。")
    closing = sum(n for act, n in totals.items() if act.startswith('FINAL '))
    if closing:
        out.append(f"到期前复查 {closing} 次。库存仍不足 {totals['FINAL short']}，"
                   f"优先任务或其他条件不符 {closing-totals['FINAL short']-totals['FINAL promote']}，"
                   f"通过 {totals['FINAL promote']}，其中紧接同日同国动员记录 {totals['final_confirmed']}。"
                   "转入动员不代表已下单。")
    if totals['CLUE unknown'] or totals['CLUE stale'] or totals['INQUIRY']:
        out.append(f"缺报关注　未知 {totals['CLUE unknown']}，过期 {totals['CLUE stale']}，"
                   f"有效期内同对象开启调查 {totals['INQUIRY']}。与观察记录可能重合，不相加。")
    if totals['WEIGH']:
        out.append(f"关注前 32 天内间谍网评分读到条件 {totals['WEIGH']} 对次，同方向同日只计一次。"
                   "评分可能来自预览，不能证明已派出特使或成功获取情报。")
    if totals['BID security'] or totals['BID inquiry']:
        bids = {(actor, peer, day) for actor,peer,action,day in reads if action.startswith('BID ')}
        out.append(f"调查行动评分按同日同方向去重 {len(bids)} 对次，其中安全背景 ×4 有 {totals['BID security']}，"
                   f"缺报或兼有贸易背景 ×2.5 有 {totals['BID inquiry']}。两类可能重合。"
                   "与间谍网评分、调查创建分别统计，不能据此认定行动由加权促成。")
    if totals['DRY']:
        out.append(f"缺报调查结案两天后，因仍无军情而暂停对同一目标的舰力调查 {totals['DRY']} 对次。"
                   "同日同方向只计一次，不含已暂停者，不能据此统计全部调查失败。")
    paths = [f'{labels[k]} {totals[k]}' for k in labels if k.startswith('PATH ') and totals[k]]
    if paths:
        out.append('关注后第 30 天　'+'，'.join(paths)+'。每次仅列当日首项，不能推断整个期间的情况。')
    pending = [f'{labels[k]} {totals[k]}' for k in labels if k.startswith('LOOK ') and totals[k]]
    if pending:
        out.append('缺报第 120 天或趋势第 241 天未独立比较　'+'，'.join(pending)+'。')
    if totals['TREND'] or totals['COMPARE']:
        out.append(f"趋势关注第 241 天重新比较 {totals['TREND']} 次，调查结案后复查较早判断 {totals['COMPARE']} 次。"
                   "仅计军力比较，是否改变计划须另查同一目标的复议。")
    decisions = [f'{labels[k]} {totals[k]}' for k in labels if k.startswith('REVIEW ') and totals[k]]
    if totals['SIGHT']:
        out.append(f"缺报关注期间，本国可见军力触发复议 {totals['SIGHT']} 次，不代表谍报结案。配对结果见调查与派遣。")
    if totals['ESCALATE']:
        out.append(f"已关注邻国的新军情触发威胁复议 {totals['ESCALATE']} 次。是否进入储备或动员见调查与派遣。")
    if totals['QUIET']:
        out.append(f"关注期间重新比较军力后，威胁依据不足 {totals['QUIET']} 次。包含提前取得情报的情况。")
    if decisions:
        out.append('防御复议（各来源合计）　'+'，'.join(decisions)+'。')
    if totals['RETURN']:
        out.append(f"原关注结束后因调查复议转入新警戒 {totals['RETURN']} 次。")
    if totals['RETAIN save'] or totals['RETAIN push']:
        out.append(f"潜伏者暂缓新一轮秘密备战，保留储备 {totals['RETAIN save']} 次，"
                   f"保留动员 {totals['RETAIN push']} 次。仅计申请让位，不计为新订单。")
    if totals['REBIND']:
        out.append(f"原关注仍有效，原选择将在 30 天内到期，间隔满 193 天后按核实报告重新选定同一邻国 {totals['REBIND']} 次。")
    if totals['CLUE contest']:
        out.append(f"军国帝国在舰力相当时因领土争端复议 {totals['CLUE contest']} 次，"
                   f"紧接同一邻国警戒记录 {totals['contest_alert']} 次。警戒不代表获批造舰。")
    if totals['RENEW']:
        out.append(f"年度复议沿用同一警戒对象 {totals['RENEW']} 次。没有延长旧军情有效期。")
    if totals['DEFER horizon'] or totals['DEFER frontier_horizon']:
        out.append(f"依据无法覆盖 30 天，年审暂缓防御储备 {totals['DEFER horizon']} 次，"
                   f"暂缓边疆储备 {totals['DEFER frontier_horizon']} 次。")
    for gate, duration in (('horizon', '下次月检（旧规则）'), ('refresh', '次日重算')):
        defence_lot, border_lot = totals['blocked '+gate], totals['blocked frontier_'+gate]
        if defence_lot or border_lot:
            out.append(f"依据无法覆盖{duration}，未选末批补缺。防御 {defence_lot} 次，"
                       f"边疆 {border_lot} 次。其他采购仍可能发生。")
    if totals['REUSE'] or totals['CLEAR']:
        out.append(f"复议沿用结案后已有判断 {totals['REUSE']} 次，来源可能是其他渠道。"
                   f"新判断撤销原警戒 {totals['CLEAR']} 次，含调查之外的复核。")
    if totals['DEFER blocked']:
        out.append(f"年度评议有备战理由，未通过冷却、财政、计划或船坞条件 {totals['DEFER blocked']} 次。")
    if totals['DEFER priority'] or totals['WAIT priority']:
        out.append(f"预算让位或不适用　未新开计划 {totals['DEFER priority']} 次，"
                   f"恢复储备或动员仍需等待预算 {totals['WAIT priority']} 次。")
    out.extend(lots)
    out.extend(_save_waits(rows, reserve, totals))
    if totals['ANNUAL save'] or totals['ANNUAL push']:
        out.append(f"年审具名防御回执　批准储备 {totals['ANNUAL save']}，直接动员 {totals['ANNUAL push']}。"
                   "回执不另计入国家总数。预算求值只记录本国，无法确认针对哪个邻国。")
    if decisions or totals['REOPEN'] or totals['HANDOFF save'] or totals['HANDOFF push'] or totals['FOLLOW push']:
        out.append(f"月检重新提交仍有效的警戒 {totals['REOPEN']} 次，不代表已获预算。"
                   f"复议及月检合计回读具名防御计划　储备 {totals['HANDOFF save']}，直接动员 {totals['HANDOFF push']}。"
                   f"防御储备转入动员回读 {totals['FOLLOW push']}，含月检、到期前复查和购后复核。"
                   "与国家总数重复，不代表已下单。")
    if observed or totals['READ save'] or totals['READ push']:
        if observed:
            out.append(f"观察期间对同一邻国实际发起调查 {totals['PROBE']} 次。无法据此确定是哪项权重促成，也不代表行动成功。")
        out.append(f"前 32 天预算求值　储备 {totals['READ save']}，造舰 {totals['READ push']}。"
                   "同国同类同日只列首次，可能来自预览，不代表实际支出或造舰。")
    else:
        out.append('未确认预算观测已开启，不统计求值次数。')
    if invalid:
        out.append(f'未识别或对象不明 {invalid} 条，已排除。')
    stocks = defaultdict(dict)
    out.extend(_reserve_stocks(rows, stocks))
    out.extend(_stop_details(rows, reserve, stocks))
    if histories:
        out.append('按显示名列出最近八组记录。只有带目标的回读能指明防御对象。不能把其他预算归给前一邻国。')
    for country, events in sorted(histories.items()):
        recent = events[-8:]
        earlier = f'前 {len(events)-len(recent)} 组略。' if len(events)>len(recent) else ''
        notes = []
        for first,last,action,target,count in recent:
            when = _date(first) if count == 1 else f'{_date(first)} 至 {_date(last)} 记录 {count} 天'
            notes.append(when+' '+labels[action]+('→'+target if target else ''))
        out.append(country+'　'+earlier+'，'.join(notes))
    return out


def _combat(rows):
    names = Counter()
    unresolved = count = 0
    for _,msg in rows:
        if not msg.startswith('SIHAI167 LOSS '):
            continue
        count += 1
        parts=msg.removeprefix('SIHAI167 LOSS ').split(' / ')
        if (len(parts)!=3 or parts[0]==parts[1] or
                any(not v.strip() or v in ('不明帝国','Unknown Empire','<gone>') or
                    '[' in v or ']' in v for v in parts)):
            unresolved+=1
        else:
            names[tuple(parts)]+=1
    if not count:
        return []
    return [f'潜伏者损失回调 {count} 次，对手或地点不明 {unresolved} 次。按显示名列出最多八组，交战不代表宣战。']+[
        f'{victim} 在 {system} 与 {other} 交战时损失 {n} 艘。'
        for (victim,other,system),n in names.most_common(8)]


def _wartime_front(rows):
    """Match an isolated priority to nearby reads, never infer a ship order."""
    if not any(msg.startswith(('SIHAI208 FRONT ', 'SIHAI155 READ front_', 'SIHAI209 ')) for _, msg in rows):
        return []
    actor = r'([^\[\]=\x00-\x1f]+)'
    pick = re.compile('SIHAI FRONT ship priority '+actor)
    snapshot = re.compile('SIHAI208 FRONT (sync|unmanaged|energy|economy|no_push|open) country='+actor)
    read = re.compile('SIHAI155 READ front_(alloys|food|food_war|minerals) country='+actor)
    # .491 logs a generic exit for *each* war. Only the extra witness
    # under the original war flag may close this particular observation.
    close = re.compile('(?:SIHAI FRONT (launch during priority|no launch observed|review uncertain) '
                       '|SIHAI209 FRONT watched exit country=)'+actor)
    decision_log = re.compile('SIHAI209 (BLOCK|FRONT) ([a-z_ ]+) country='+actor)
    reasons = {
        'interest':'本土或同盟依据', 'exhaustion':'停止进攻', 'mode':'战时姿态',
        'recovery':'休整期', 'inactive':'四海未接管', 'nomadic':'游牧', 'war':'战争结束',
        'difficulty':'难度', 'capacity':'舰容占用', 'energy_income':'能源收入',
        'energy_stock':'能源库存', 'fatigue':'厌战', 'rationing':'配给', 'runway':'库存续航',
        'reserve':'已有任务或重置', 'alloys':'合金', 'food':'食物', 'minerals':'矿物',
        'front':'原战事失效', 'yard':'船坞', 'busy':'另有行动', 'cooldown':'战略冷却',
        'delivered':'已有交付', 'need':'未满足战损或舰容条件', 'sync':'未同步',
        'unmanaged':'Stellar 未接管', 'energy':'能源告急', 'economy':'经济危机',
        'no_push':'未启动战时增产',
    }
    decisions, rejected = Counter(), Counter()
    last_block = None
    orphan = 0
    pending, starts, gates = {}, {}, Counter()
    observed, delivered = set(), set()
    missing = unmatched = overlap = 0
    for i, (day, msg) in enumerate(rows):
        if msg.startswith('SIHAI209 '):
            marker = decision_log.fullmatch(msg)
            if marker:
                section, key, country = marker.groups()
                if section == 'FRONT':
                    decisions[key] += 1
                elif key in ('initial', 'revisit'):
                    decisions[key] += 1
                    last_block = (day, country, i)
                elif key.startswith('reason_'):
                    reason = key[7:]
                    if last_block != (day, country, i-1) or reason not in reasons:
                        orphan += 1
                    else:
                        rejected[reasons[reason]] += 1
                        last_block = (day, country, i)
        if not msg.startswith(('SIHAI FRONT ', 'SIHAI155 READ front_', 'SIHAI209 FRONT watched exit ')):
            continue
        decision = pick.fullmatch(msg)
        lookup = read.fullmatch(msg)
        terminal = close.fullmatch(msg)
        if not (decision or lookup or terminal):
            continue
        name = (decision or lookup or terminal).groups()[-1]
        if name.strip() != name or name in ('不明帝国', 'Unknown Empire', '<gone>'):
            missing += int(bool(decision))
            unmatched += int(bool(lookup))
            continue
        if decision:
            # A second decision within the same flag lifetime may mean
            # two empires share a display name. Don't join either episode.
            previous = starts.get(name)
            starts[name] = (day, i)
            pending.pop(name, None)
            snap = (snapshot.fullmatch(rows[i+1][1])
                    if i+1 < len(rows) and rows[i+1][0] == day else None)
            if snap and snap[2] == name:
                gates[snap[1]] += 1
            else:
                missing += 1
            if previous and day-previous[0] < 150:
                overlap += 1
                observed.discard(previous[1])
                delivered.discard(previous[1])
            elif snap and snap[2] == name:
                pending[name] = (day, i)
        elif lookup:
            current = pending.get(name)
            if current and day-current[0] < 32:
                observed.add(current[1])
            else:
                unmatched += 1
        elif terminal:
            current = pending.pop(name, None)
            if (current and day-current[0] < 150 and current[1] in observed
                    and terminal[1] == 'launch during priority'):
                delivered.add(current[1])
    lines = []
    if decisions or orphan:
        lines.append(f"战场归属　参战回调匹配唯一战场 {decisions['joined']}，无法唯一确认 {decisions['unbound']}。战损提前复议 {decisions['loss review']}，提前检查仍需等待 {decisions['still waiting']}。太空生物成长或完工难区分 {decisions['ambiguous fauna']}。")
        lines.append(f"未进入选择　首议 {decisions['initial']}，复查 {decisions['revisit']}。各项原因可重合，未关联 {orphan} 条。")
        if rejected:
            lines.append('未满足条件　'+'、'.join(f'{label} {n}' for label,n in rejected.most_common())+'。')
    return lines + [
        f"战时补舰　决定时可随 Stellar 增产 {gates['open']}，未见战时增产 {gates['no_push']}，能源或经济告急 {gates['energy']+gates['economy']}，未同步或未接管 {gates['sync']+gates['unmanaged']}，缺少相邻记录 {missing}。",
        f"按国名关联　前 32 天读到预算的决定 {len(observed)} 次，其中随后在优先期内有军舰完工 {len(delivered)} 次。同名窗口重叠 {overlap} 次，未关联读取 {unmatched} 条。完工可能来自旧订单。"
    ]


def _mutual_views(intel):
    """One unordered pair per date, with an unambiguous view in each direction."""
    for (day, pair), statuses in intel.items():
        reverse = intel.get((day, pair[::-1]), set())
        if pair[0] < pair[1] and len(statuses) == len(reverse) == 1:
            yield day, pair, statuses, reverse


def _view_periods(fleets, treaties):
    """Do not let a large late-game census hide a change in report availability."""
    table = defaultdict(Counter)
    pairs = defaultdict(set)
    days = defaultdict(set)
    for title, data in [('相对军力', fleets), ('外交协定', treaties)]:
        for day, pair, left, right in _mutual_views(data):
            key = (day // 3600 * 10, title)
            pairs[key].add(pair)
            days[key].add(day)
            table[key]['total'] += 1
            table[key]['different' if left != right else next(iter(left))] += 1
    if not table:
        return []
    lines = ['按十年分组，仅计实际采样日。每个日期的每对国名只计一次。两边都有有效情报，也可能作出不同判断。']
    for key, n in sorted(table.items()):
        year, title = key
        lines.append(f'{year} 年代{title}　{len(days[key])} 个采样日，{len(pairs[key])} 对国名，'
                     f'{n["total"]} 对次。状态不同 {n["different"]}，双方有效 {n["fresh"]}，'
                     f'双方缺报 {n["missing"]}，双方过期 {n["stale"]}。')
    return lines


def report(rows) -> list[str]:
    """Use only the segment selected by review_decisions.read_campaign."""
    if not rows:
        return ['未收到可核对的战局记录。']
    counts = Counter(msg for _, msg in rows)
    if sum(counts[f'SIHAI COLLECTION 1.1.0 RC{rc}'] for rc in range(26, 44)) != 1:
        return ['本项只核对 1.1.0 RC26 至 RC43，未对其他版本套用计数规则。']
    if (sum(n for msg, n in counts.items()
            if msg.startswith(('SIHAI START ', 'SIHAI NATIVE RESUME '))) != 1
            or any(a[0] > b[0] for a, b in zip(rows, rows[1:]))):
        return ['起点不唯一或日期倒退，不跨战局汇总。']
    observed = counts['SIHAI147 OBS ready'] == 1
    mobilization = _mobilization(rows, observed) if any(counts[f'SIHAI COLLECTION 1.1.0 RC{rc}'] for rc in range(28, 44)) else []
    if not observed:
        return ['未确认逐项观察已开启，不能从日志空白判断各领域的表现。'] + mobilization
    mobilization.extend(_combat(rows))
    if any(counts[f'SIHAI COLLECTION 1.1.0 RC{rc}'] for rc in (35,36)):
        floor = {(day, msg) for day, msg in rows if msg.startswith('SIHAI223 READ floor country=')}
        mobilization.append(f'动员前 32 天内，早期合金造舰最低目标被读取 {len(floor)} 个国名日。'
                            '同国名同日去重，不能由此推算实际可用经费或新订单。')

    def hits(*prefixes):
        return sum(n for msg, n in counts.items() if msg.startswith(prefixes))

    # Compare opposing views only on the same game date. A duplicate
    # observation with different freshness makes that direction ambiguous.
    intel = defaultdict(set)
    treaties = defaultdict(set)
    reviews = Counter()
    agreements = Counter()
    claims = set()
    bids = Counter()
    starters = Counter()
    totals = Counter()
    live = False
    for i, (day, msg) in enumerate(rows):
        if msg == 'SIHAI162 OBS ready':
            live = counts[msg] == 1
        if live and msg.startswith(('SIHAI162 VIEW tier ', 'SIHAI162 YEAR baseline ')):
            site = msg.split(' ', 2)[1]
            record = evidence_personality._read(rows, i, site)
            if record:
                totals[site] += 1
                if site == 'VIEW' and record[2]['eligible'] == 'shared':
                    totals['eligible'] += 1
        if not msg.startswith(('SIHAI123 relative_fleet ', 'SIHAI123 diplomatic_pacts ',
                               'SIHAI117 VER ', 'SIHAI117 BID operation ',
                               'SIHAI147 PAIR ', 'SIHAI92 CREATE ')):
            continue
        fields = msg.split(' ', 3)
        if len(fields) != 4:
            continue
        source, domain, action, names = fields
        pair = _pair(names)
        if not pair:
            continue
        if source == 'SIHAI123' and action in ('fresh', 'missing', 'stale'):
            reports = intel if domain == 'relative_fleet' else treaties
            reports[day, pair].add(action)
        elif domain == 'BID':
            bids[pair[0]] += 1
        elif source == 'SIHAI117':
            if action == 'review':
                reviews[day, pair] += 1
            elif action == 'agreement':
                agreements[day, pair] += 1
        elif source == 'SIHAI147':
            if action == 'claim':
                totals['claim'] += 1
                claims.add(pair)
            elif action in ('proxy', 'total', 'conquest', 'other'):
                totals['war'] += 1
                totals['claim_before'] += int(pair in claims)
        elif source == 'SIHAI92' and action in ('nominated', 'partner', 'pair_only', 'outside'):
            starters[pair[0]] += 1
            totals['created'] += 1
            totals['matched'] += int(action in ('nominated', 'partner'))

    mutual = 0
    differences = Counter()
    pairs = set()
    for _, pair, statuses, reverse in _mutual_views(intel):
        mutual += 1
        if statuses != reverse:
            differences[frozenset(statuses | reverse)] += 1
            pairs.add(pair)
    fresh_missing = differences[frozenset(('fresh', 'missing'))]
    fresh_stale = differences[frozenset(('fresh', 'stale'))]
    stale_missing = differences[frozenset(('stale', 'missing'))]
    checked = sum(n == agreements[key] == 1 for key, n in reviews.items())
    lines = [_difficulty(counts), '按本段日志条数统计。0 表示未记录。同名或改名会影响配对，各阶段不相加，先后发生也不能证明因果。']
    if live:
        lines.append(f"性格　完整军情评估 {totals['VIEW']}，通过共同条件 {totals['eligible']}，完整年度防御选择 {totals['YEAR']}。独立影响需比较同等条件下的不同文明。")
    else:
        lines.append('性格　未确认专用观察起点，不能比较选择差异。')
    lines.extend([
        f"信息差　同日可核对双向相对军力情报 {mutual} 对次。状态不同 {sum(differences.values())} 对次，涉及 {len(pairs)} 对国名。"
        f"有效与缺失 {fresh_missing}，有效与过期 {fresh_stale}，过期与缺失 {stale_missing}。不能据此判断谁误判。",
        *_view_periods(intel, treaties),
        f"记忆与外交　凭贸易或科研记录送审 {hits('SIHAI118 GATE memory_trade_submit ', 'SIHAI118 GATE memory_research_submit ')}，具名内部批准 {hits('SIHAI118 RESULT hearing_democracy_approved_after_review ')}。另有签约回调 {hits('SIHAI73 PACT signed ')}，无法据此归给复议。",
        f"战争　宣称回调 {totals['claim']}，已知双方的开战记录 {totals['war']}，其中此前同方向有宣称记录 {totals['claim_before']}。另计开战时确认动员目标 {hits('SIHAI WAR planned offensive bound ', 'SIHAI134 WAR subject bound ')}。",
        f"谍报　具名创建 {totals['created']}，其中游戏标为匹配提名或伙伴调查 {totals['matched']}。匹配结案记录 {hits('SIHAI92 MATCH finished ')}，不能据此认定取得情报。",
        f"行动国　普通调查提名 {sum(bids.values())} 次，来自 {len(bids)} 个国名。受监测行动由 {len(starters)} 个国名发起，与提名方重合 {len(bids.keys() & starters.keys())} 个。这里只比较发起方，目标和时限另见调查与派遣。",
        f"附庸　具名复核 {sum(reviews.values())}，其中同日同方向唯一对应协议检查 {checked}。待议标记 {hits('SIHAI117 VER petition ')}，不能当成改约。",
        f"国内政治　DPE 基线 {hits('SIHAI117 DPE baseline ')}，四海记录政治冲击 {hits('SIHAI117 DPE shock ')}。仍需确认后续政策。",
        f"经济与扩张　Stellar 启用或恢复 {hits('SIHAI79 STELLAR planning active ')}，常规海军预算读取（另计和平储备和动员） {hits('SIHAI155 READ intel_', 'SIHAI155 READ commit_', 'SIHAI155 READ refit_', 'SIHAI155 READ patrol_', 'SIHAI155 READ ports_')}。另有殖民开始 {hits('SIHAI119 FRONTIER started ')}、原国登陆标记仍在时定居 {hits('SIHAI119 FRONTIER settled ')}。预算读取不等于支出。",
        f"潜伏者新增造舰　开放预算窗口 {counts['SIHAI80 MASK preparation window opened']}，储备检查未过 {counts['SIHAI115 PREP reserves']}，其中记录合金库存不足 {counts['SIHAI129 STOCK alloy_balance']}。窗口内首次观察到本国军舰完工 {counts['SIHAI99 MASK own launch observed']}，可能来自旧订单。",
        f"潜伏者军舰记录　完工 {hits('SIHAI120 NAVY built ')}，被毁 {hits('SIHAI120 NAVY lost ')}。不包含开局存量，不能相减估算现役舰数，也不能用完工数倒推新订单。",
        f"潜伏者现役待命　舰容使用率至少 85% 时选中 {hits('SIHAI99 MASK standby selected ')}，放弃 {counts['SIHAI99 MASK standby declined']}，无合适舰队 {counts['SIHAI99 MASK standby no available line']}。90 天复查仍符合 {hits('SIHAI99 MASK standby line observed ')}，条件改变 {hits('SIHAI99 MASK standby conditions changed ')}，舰队不可用 {hits('SIHAI99 MASK standby line unavailable ')}，中断 {counts['SIHAI99 MASK standby interrupted']}。待命不计作造舰或出击。",
        f"补舰　请求合编 {hits('SIHAI156 JOIN request country=')}，回读合编命令 {hits('SIHAI156 JOIN order country=')}，复查确认归队 {hits('SIHAI156 JOIN returned country=')}。游戏日志无法串起原生请求、订单和付款。",
    ])
    return lines + _reconsiderations(rows) + mobilization + _wartime_front(rows) + _gaps(rows, intel)
