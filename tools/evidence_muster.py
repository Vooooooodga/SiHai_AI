"""Directed, single-campaign evidence from SiHai's peacetime and war callbacks."""
from collections import Counter, defaultdict
import re

from check_collection_log79 import ship_targets


# These are the first failures of two different probes. The candidate
# census (129) and the empty draw (130) can describe the SAME attempt.
_REASONS = dict(no_claim='未持有宣称', truce='停战期', agreement='条约或承诺',
                no_fleet_report='缺少有效军情', outgunned='舰力较弱',
                equal_nonfrontier='舰力持平且方向不符', stellar_balance='未过实力评估',
                illegal='无法以征服目标宣战', motive_or_cost='动机或代价等其他条件',
                eligible='符合候选条件')
_HEARING = dict(alarm='警报或紧急前线', forecast='长期资源风险', war='已在作战',
                civil='战略状态不符', institution='制度或资格', mandate='战略方向',
                navy='已用舰容不足', yard='船厂条件', finances='财政风险',
                readiness='准备条件', stock='库存', busy='已有任务', cooldown='冷却',
                authority='缺少可用的自主外交权', other_outer='其他会前条件', other_inner='其他初筛条件')
_SINGLE = {
    'SIHAI89 MUSTER eligible': '初筛通过',
    'SIHAI201 MUSTER authority_lost': '动员取消时原授权已失效或无法确认',
    'SIHAI MUSTER declined': '放弃动员',
    'SIHAI130 MUSTER blocked no_contact': '无可查邻国',
    'SIHAI130 PREP no_case': '无后续提名',
    'SIHAI98 MUSTER interrupted': '复核中断',
    'SIHAI98 MUSTER target invalid': '复核目标失效',
    'SIHAI98 MUSTER unready': '复核时准备不足',
    'SIHAI98 MUSTER preempted': '复核被其他事项打断',
    'SIHAI MUSTER pause': '暂停动员',
    'SIHAI81 MUSTER resumed': '恢复动员',
    'SIHAI81 MUSTER expired': '动员到期',
    'SIHAI81 MUSTER interrupted': '动员中断',
    'SIHAI FRONT entered attack': '进攻方参战',
    'SIHAI FRONT entered defence': '防守方参战',
    'SIHAI FRONT unknown role': '参战角色不明',
}
_DELIVERY = {
    'after_payment':'同一优先期内先确认购买材料，随后交付',
    'no_receipt':'交付前未见本次专项采购凭据',
    'uncertain':'有交付，优先状态或付款凭据存疑',
}
_PREFLIGHT = {
    'before':'复核前尝试买入舰材',
    'preparing':'上述尝试发生在旧条件会拦截的备料阶段',
    'paid_alloys':'复核前已付费买入合金',
    'paid_food':'复核前已付费买入食物',
    'paid_minerals':'复核前已付费买入矿物',
    'resumed':'该笔采购后原提议复核通过',
    'preempted':'该笔采购后原提议被其他事项打断',
    'invalid':'该笔采购后原提议目标不再合格',
    'unready':'该笔采购后原提议仍未准备好',
}
_WINDOWS = {'muster':'战前动员','truce':'战后戒备'}
# Do not include the undirected SIHAI108 notices, or the repeat-claim
# subtype stamped alongside the .135 receipt. Neither is another claim.
_PAIR = {
    'SIHAI130 PREP observe': '提名核查',
    'SIHAI130 FOLLOW selected': '选中核查',
    'SIHAI130 FOLLOW fresh': '复核时有有效军情',
    'SIHAI130 FOLLOW unresolved': '军情仍不足',
    'SIHAI130 FOLLOW yielded': '未保留调查目标',
    'SIHAI130 PREP contest': '提名争夺',
    'SIHAI285 CLAIM proposed': '舰力高一档且未见支援的首次宣称提名',
    'SIHAI285 CLAIM accepted': '按同一条件接纳首次宣称方案',
    'SIHAI130 FOLLOW claim_bid': '提出宣称方案',
    'SIHAI130 FOLLOW claim_accepted': '接纳宣称方案',
    'SIHAI147 PAIR claim': '实际宣称回调',
    'SIHAI130 CLAIM observed': '宣称通过四海核对',
    'SIHAI98 MUSTER deferred': '延后复核',
    'SIHAI98 MUSTER resumed': '复核通过',
    'SIHAI150 FRONTIER additional': '依靠边疆利益新入选',
    'SIHAI150 FRONTIER existing': '原有理由已足以入选',
    'SIHAI145 MUSTER recent_claim': '动员时有近期宣称记录',
    'SIHAI MUSTER objective': '选定动员目标',
    'SIHAI ARM ship priority': '战后选择戒备',
    **{f'SIHAI149 PURCHASE {case} {item}': f'{why}期间为应对该国付费买入{goods}'
       for case, why in _WINDOWS.items()
       for item, goods in (('alloys','合金'),('food','食物'),('minerals','矿物'))},
    **{f'SIHAI150 DELIVERY {case} {state}': why+'期间'+label
       for case, why in _WINDOWS.items() for state,label in _DELIVERY.items()},
    **{'SIHAI150 PREFLIGHT '+state:label for state,label in _PREFLIGHT.items()},
    'SIHAI147 PAIR conquest': '征服战开战',
    'SIHAI147 PAIR total': '全面战争开战',
    'SIHAI147 PAIR proxy': '代理战争开战',
    'SIHAI147 PAIR other': '其他战争开战',
    'SIHAI WAR planned offensive bound': '开战时确认动员目标',
    'SIHAI134 WAR subject bound': '附庸开战时确认动员目标',
    'SIHAI WAR planned offensive won': '进攻获胜',
    'SIHAI WAR planned offensive lost': '进攻失败',
}
_OPEN = 'SIHAI285 CHECK '
_OPENING = dict(rest='对该国仍在冷却', relations='双边关系或战时限制', mandate='战略方向限制',
                style='性格或难度不符', fleet_unknown='军情缺失或过期', no_advantage='未占舰力优势',
                traditional='既有宿敌或压倒性优势路径', no_frontier='没有边疆目标',
                aid='受过该国援助', pacts_unknown='协定缺报或过期', support='已知有防务或从属关系',
                bilateral='双边复核未过', treasury='本国申报条件不足', eligible='新增路径可提名')
_POOL = 'SIHAI129 POOL '
_BLOCK = 'SIHAI130 MUSTER blocked '
_SNAP = {'SIHAI129 WAR claim': '持有宣称', 'SIHAI129 WAR committed': '动员标记仍在'}
_LABELS = (set(_PAIR) | set(_SINGLE) | set(_SNAP) |
           {tag+reason for tag in (_POOL, _BLOCK) for reason in _REASONS} |
           {_OPEN+reason for reason in _OPENING} |
           {'SIHAI145 HEARING '+reason for reason in _HEARING})
_RECORD = re.compile('('+'|'.join(map(re.escape, sorted(_LABELS)))+r')(?: (.*))?')
_BOUND = {'SIHAI WAR planned offensive bound', 'SIHAI134 WAR subject bound'}


def _date(day):
    year, rem = divmod(day, 360)
    month, offset = divmod(rem, 30)
    return f'{year}.{month+1:02}.{offset+1:02}'


def _counts(counter):
    return '，'.join(f'{label} {n}' for label, n in counter.items())


def _valid(name):
    return name and not any(c in name for c in '[]\r\n') and ' / ' not in name


def _prewar_votes(rows):
    """One ordered assessment and vote per directed pair and game day."""
    assessments = dict(caution='谨慎降权', opening='机会加权', neutral='未调整', unknown='协定情报不明')
    votes = dict(commit='确认动员计划', defer='延后复核', decline='放弃')
    categories = {'ASSESS': assessments, 'VOTE': votes}
    terms, groups = {}, defaultdict(list)
    invalid = 0
    for i, (day, msg) in enumerate(rows):
        if i and msg.startswith(('SIHAI START ', 'SIHAI NATIVE RESUME ')):
            # The normal reader already selects the last campaign segment.
            terms.clear()
            groups.clear()
            invalid = 0
            continue
        if not msg.startswith(('SIHAI198 ', 'SIHAI130 TERMS ')):
            continue
        fields = msg.split(' ', 3)
        pair = tuple(fields[-1].split(' / '))
        if (len(fields) != 4 or len(pair) != 2 or pair[0] == pair[1] or
                any(not _valid(n) or n.strip() != n or n in ('<gone>', '不明帝国', 'Unknown Empire') for n in pair)):
            invalid += msg.startswith('SIHAI198 ')
            continue
        source, kind, state, _ = fields
        if source == 'SIHAI130':
            if state == 'current':
                terms[pair] = day, i
            elif state in ('still_unknown', 'ineligible', 'deferred', 'cancelled'):
                terms.pop(pair, None)
            continue
        # Snapshot before assessment. A later same-day review must not be
        # attributed backwards, or replace a withdrawn report mid-vote.
        groups[day, pair].append((kind, state, terms.get(pair)))
    if not groups and not invalid:
        return []
    results = defaultdict(Counter)
    missing_assess = missing_vote = ambiguous = 0
    recent, examples = Counter(), {}
    for (day, pair), records in groups.items():
        kinds = [kind for kind, _, _ in records]
        if any(state not in categories.get(kind, ()) for kind,state,_ in records):
            ambiguous += 1
        elif kinds == ['ASSESS']:
            missing_vote += 1
        elif kinds == ['VOTE']:
            missing_assess += 1
        elif kinds != ['ASSESS', 'VOTE']:
            ambiguous += 1
        else:
            (_, assessment, before), (_, vote, after) = records
            results[assessment][vote] += 1
            reviewed = before and before == after and 0 <= day-before[0] < 360
            if reviewed:
                recent[assessment] += 1
            # Keep the first example of each condition, preferring one
            # with a recent named review over one with an unknown source.
            if assessment not in examples or (reviewed and recent[assessment] == 1):
                notes = f'，{_date(before[0])} 有同向调查复核' if reviewed else ''
                examples[assessment] = f'{_date(day)} {pair[0]} → {pair[1]}，{votes[vote]}{notes}'
    lines = [f'战前表决按同日同向唯一记录配对。缺评估 {missing_assess} 组，缺表决 {missing_vote} 组，'
             f'重复、顺序或类别有歧义 {ambiguous} 组，格式或身份不明 {invalid} 条。']
    for key, label in assessments.items():
        if key in results:
            lines.append('战前评估　'+label+'　'+_counts({v: results[key][k] for k,v in votes.items()})
                         +f'。其中近期复核 {recent[key]} 次。例　{examples[key]}。')
    if results:
        lines.append('近期复核指评估前不足 360 天，同向调查曾确认协定情报有效。国名可能重复或更改。'
                     '表决时情报可能已过期。不能据此确认情报来源、调查改变了表决结果或实际开战。')
    return lines


def _defence(rows):
    """Pair decisions only within this campaign. Reads identify the country,
    not the neighbour. They cannot be assigned when its windows overlap."""
    mode = {'ports':'星堡', 'patrol':'机动', 'keep':'维持原安排'}
    why = {'eligible':'当时预算条件通过', 'alarm':'紧急军情优先',
           'at_cap':'已到或超过舰容，星堡预算条件通过',
           'port_only':'未过舰队财力要求，星堡预算条件通过',
           'hold':'财政暂缓', 'blocked':'当时其他条件未过', 'no_bid':'未申请预算'}
    reasons = {'unknown':'缺少当前军情','rest':'仍在复查间隔内','not_behind':'当前未落后','lead':'从领先转为落后',
               'even':'从持平转为落后','no_baseline':'落后但没有可用的领先或持平记录',
               'means':'财力或国家状态不符','busy':'有其他事务',
               'commitment':'主状态或既有承诺优先','no_site':'船坞和星堡都缺乏条件',
               'expires':'同一邻国的军情或警戒不足以维持 55 天',
               'peer':'未见同一邻国仍符合条件','eligible':'可选防御方案'}
    signals, hearings = Counter(), Counter()
    plans, results, built, reads = [], defaultdict(list), defaultdict(list), defaultdict(list)
    overlaps = defaultdict(list)
    review_counts = Counter()
    bad = 0
    for i,(day,msg) in enumerate(rows):
        if msg.startswith('SIHAI155 READ '):
            m = re.fullmatch(r'SIHAI155 READ (ports_alloys|patrol_(?:alloys|minerals|food|food_base)) country=(.+)',msg)
            if m and _valid(m[2]):
                reads[m[2],m[1].partition('_')[0]].append((day,i))
            elif msg.startswith(('SIHAI155 READ ports_', 'SIHAI155 READ patrol_')):
                bad += 1
            continue
        if not msg.startswith('SIHAI160 '):
            continue
        m = re.fullmatch(r'SIHAI160 SIGNAL (unknown|rest|not_behind|lead|even|no_baseline) (.+?) / (.+)',msg)
        if m and _valid(m[2]) and _valid(m[3]):
            signals[reasons[m[1]]] += 1
            continue
        m = re.fullmatch(r'SIHAI160 HEARING (means|busy|commitment|no_site|peer|expires|eligible) (.+)',msg)
        if m and _valid(m[2]):
            hearings[reasons[m[1]]] += 1
            continue
        m = re.fullmatch(r'SIHAI160 BUILT patrol country=(.+)',msg)
        if m and _valid(m[1]):
            built[m[1]].append((day,i))
            continue
        m = re.fullmatch(r'SIHAI160 PLAN (ports|patrol|keep) (military|other) '
                         r'(eligible|at_cap|port_only|alarm|hold|blocked|no_bid) (.+?) / (.+)',msg)
        if (m and _valid(m[4]) and _valid(m[5]) and (m[1]=='keep') == (m[3]=='no_bid')
                and (m[3] not in ('at_cap','port_only') or m[1]=='ports')):
            plans.append((day,i,*m.groups()))
            continue
        m = re.fullmatch(r'SIHAI160 END (ports|patrol) (raised|delivered|lost|overlap|unseen) (.+?) / (.+)',msg)
        if (m and _valid(m[3]) and _valid(m[4])
                and (m[2] in ('lost','overlap','unseen') or
                     (m[1],m[2]) in (('ports','raised'),('patrol','delivered')))
                and (m[4] != '<gone>' or m[2]=='lost')):
            # A new PLAN may overlap on the exact date of the previous
            # review. Only the immediate overlap belongs to today's PLAN.
            key = day,m[3],m[4],m[1]
            if m[2]=='overlap':
                overlaps[key].append(i)
            else:
                results[key].append(m[2])
                review_counts[day,m[3],m[1]] += 1
        else:
            bad += 1
    if not (signals or hearings or plans or results or overlaps or built or bad):
        return []
    lines = ['军情比较　'+(_counts(signals) or '未见记录'),
             '进入防御评估时仍有军力变化记录　'+(_counts(hearings) or '未见记录'),
             '年度防御选择按发起国和邻国核对。预算只观察前 32 天，同国重复读取合并。']
    windows = defaultdict(list)
    patrols = defaultdict(list)
    counts = Counter((d,actor,peer,kind) for d,_,kind,_,_,actor,peer in plans)
    for day,i,kind,_,_,actor,peer in plans:
        if kind != 'keep':
            windows[actor].append(day)
            if kind == 'patrol':
                key = day,actor,peer,kind
                duplicate = overlaps.get(key, ())
                if counts[key]!=1 or len(duplicate)!=1 or duplicate[0] <= i:
                    patrols[actor].append((day,i))
    linked = 0
    for day,i,kind,persona,gate,actor,peer in plans:
        trait = '军国' if persona == 'military' else '非军国'
        line = f'{_date(day)} {actor} → {peer}　{trait}，{mode[kind]}，{why[gate]}'
        if kind == 'keep':
            lines.append(line)
            continue
        if actor == peer or sum(abs(d-day) < 55 for d in windows[actor]) != 1:
            lines.append(line+'。同名或时间窗重叠，不配对。')
            continue
        duplicate = overlaps.get((day,actor,peer,kind), ())
        if len(duplicate)>1 or (duplicate and duplicate[0] <= i):
            lines.append(line+'。重复追踪记录不唯一或早于选择，不配对。')
            continue
        if duplicate:
            lines.append(line+'。已有追踪，本次未另计。')
            linked += 1
            continue
        # The clock is in game days, not line numbers. A same-day callback
        # before PLAN belongs to an earlier decision.
        observed = [d for d,j in reads[actor,kind] if (d,j) > (day,i) and d < day+32]
        line += '。首次读到该预算 '+_date(observed[0]) if observed else '。未见对应预算读取'
        end = results.get((day+300,actor,peer,kind), [])
        if not end and review_counts[day+300,actor,kind] == 1:
            # A disappeared peer cannot supply a name. Only assign the loss
            # when this is the sole same-day plan and the only review.
            end = results.get((day+300,actor,'<gone>',kind), [])
        if len(end) != 1:
            outcome = '未到复查日' if rows[-1][0] < day+300 else '缺少唯一的同对复查'
        elif end[0] == 'lost':
            outcome = '复查对象或追踪已失效'
        elif kind == 'ports':
            outcome = {'raised':'原候选星堡有升档','unseen':'未确认原星堡升档'}.get(end[0],'复查结果有冲突')
        else:
            deliveries = [(d,j) for d,j in built[actor] if (d,j) > (day,i) and d < day+300]
            # BUILT names only the owner. The 55-day preference window
            # cannot disambiguate a callback in the 300-day follow-up.
            ambiguous = any(sum(start < (d,j) and d < start[0]+300 for start in patrols[actor]) != 1
                            for d,j in deliveries)
            if ambiguous:
                outcome = '军舰交付对应多个同名追踪窗口，不归因'
            elif end == ['delivered'] and len(deliveries)==1:
                outcome = '首艘合格军舰交付 '+_date(deliveries[0][0])
            elif end == ['unseen'] and not deliveries:
                outcome = '未见合格军舰交付'
            else:
                outcome = '交付与复查未能互证'
        linked += int(len(end)==1)
        lines.append(line+'。'+outcome+'。')
    missing = sum(map(len,results.values()))+sum(map(len,overlaps.values()))-linked
    if bad or missing:
        lines.append(f'格式或身份不明 {bad} 条，未能配对的复查或重叠记录 {missing} 条。')
    lines.append('星堡升档与军舰交付都可能来自旧订单。资格、读取、交付三者分别记录，无法确定下单动机。')
    return lines


def _relief_stage(msg):
    # The engine checks identity. Require complete roles, but do not infer
    # contracts from matching names, or echo any of these names in the report.
    fields = re.split(r' (issuer|operator|enemy)=', msg.removeprefix('SIHAI151 RELIEF '))
    stage = fields[0]
    roles = ['issuer']
    if stage in ('request', 'issued', 'hired_and_joined', 'home_battle'):
        roles.append('operator')
        if stage == 'home_battle':
            roles.append('enemy')
    elif stage not in ('loss', 'issue_unknown', 'cost_unknown', 'trade_delta_minus_10000',
                       'additional_war', 'ended_unconfirmed'):
        return 'invalid'
    if fields[1::2] != roles or not all(_valid(value.strip()) for value in fields[2::2]):
        return 'invalid'
    return stage


def _history(events, last):
    # A binding is itself a game-side target check. A join to a dated
    # objective is weaker and must be unique, ordered and inside 350 days.
    pending = []
    last_seen = {tag: i for i, (_, tag) in enumerate(events)}
    bound_days = {day for day, tag in events if tag in _BOUND}
    dates = defaultdict(list)
    for i, (day, tag) in enumerate(events):
        label = _PAIR[tag]
        if tag == 'SIHAI MUSTER objective':
            pending.append(day)
        elif tag in _BOUND:
            choices = [d for d in pending if 0 <= day-d < 350]
            if len(choices) == 1:
                pending.remove(choices[0])
                label += f'，距同名动员 {day-choices[0]} 天'
            elif choices:
                pending = [d for d in pending if d not in choices]
                label += '，此前动员不唯一'
            else:
                label += '，缺少窗口内对应动员记录'
        elif tag == 'SIHAI147 PAIR conquest' and day not in bound_days:
            label += '，当天未见同目标动员绑定'
        elif tag == 'SIHAI130 FOLLOW claim_bid' and i == last_seen[tag]:
            if last_seen.get('SIHAI130 FOLLOW claim_accepted', -1) < i:
                label += '，后续未见同目标接纳记录'
        elif tag == 'SIHAI130 FOLLOW claim_accepted' and i == last_seen[tag]:
            if last_seen.get('SIHAI130 CLAIM observed', -1) < i:
                label += '，后续未见通过四海核对的宣称回调'
        elif tag == 'SIHAI98 MUSTER deferred' and i == last_seen[tag]:
            if last_seen.get('SIHAI98 MUSTER resumed', -1) < i:
                label += '，复核未到期' if last-day < 180 else '，未见同目标复核通过'
        dates[day].append(label)
    parts = [f'{_date(day)} '+'，'.join(k if v == 1 else f'{k} {v} 次'
                                      for k, v in Counter(labels).items())
             for day, labels in dates.items()]
    for day in pending:
        state = '观察不足 350 天' if last-day < 350 else '观察已满 350 天'
        parts.append(f'{_date(day)} 动员未见同目标开战确认，{state}')
    return '。'.join(parts)


def report(rows: list[tuple[int, str]]) -> list[str]:
    """Read ordered rows from one campaign. Never join participants by date alone."""
    if not rows:
        return []
    actors = defaultdict(Counter)
    hearings = defaultdict(Counter)
    pairs = defaultdict(list)
    evidence = defaultdict(lambda: defaultdict(Counter))
    invalid = 0
    last = rows[0][0]
    for day, message in rows:
        if day < last:
            return ['游戏日期倒退，已停止核对动员与开战记录。']
        last = day
        match = _RECORD.fullmatch(message.strip())
        if not match:
            continue
        tag, raw = match.groups()
        raw = (raw or '').strip()
        if tag in _SINGLE:
            if _valid(raw):
                actors[raw][_SINGLE[tag]] += 1
            else:
                invalid += 1
            continue
        if tag.startswith('SIHAI145 HEARING '):
            name = raw.removeprefix('country=').strip()
            if raw.startswith('country=') and _valid(name):
                hearings[name][_HEARING[tag.split()[-1]]] += 1
            else:
                invalid += 1
            continue
        pair = tuple(n.strip() for n in raw.split(' / '))
        if len(pair) != 2 or not all(map(_valid, pair)) or pair[0] == pair[1]:
            invalid += 1
            continue
        if tag in _PAIR:
            pairs[pair].append((day, tag))
        elif tag.startswith(_OPEN):
            evidence[pair]['年度方向确定后，首次宣称复核'][_OPENING[tag.split()[-1]]] += 1
        elif tag in _SNAP:
            evidence[pair]['年度快照'][_SNAP[tag]] += 1
        else:
            label = '逐邻国初检' if tag.startswith(_POOL) else '未选中目标后复查'
            evidence[pair][label][_REASONS[tag.split()[-1]]] += 1

    lines = []
    for name in sorted(actors.keys() | hearings.keys()):
        parts = []
        if actors[name]:
            parts.append(_counts(actors[name]))
        if hearings[name]:
            parts.append('初筛首项未过，'+_counts(hearings[name]))
        lines.append(name+'　'+'。'.join(parts))
    for pair in sorted(pairs.keys() | evidence.keys(), key=lambda p: (p not in pairs, p)):
        parts = []
        if pair in pairs:
            parts.append(_history(pairs[pair], last))
        for label, counts in evidence.get(pair, {}).items():
            parts.append(label+'　'+_counts(counts))
        lines.append(' → '.join(pair)+'　'+'。'.join(parts))
    if invalid:
        lines.append(f'{invalid} 条记录缺少有效国名或双方无法区分，未配对。')
    unknown=sum(msg.startswith('SIHAI149 PURCHASE unbound ') for _,msg in rows)
    if unknown or any(tag.startswith('SIHAI149 PURCHASE ') for series in pairs.values() for _,tag in series):
        lines.append(f'采购按实际扣费、材料增加及同一时刻的目标记录。目标不唯一或已不可查 {unknown} 次。'
                     '目标是备战对象，不代表交易对手。买入材料不能证明已下单造舰。')
    # The script supplies the binding at the moment of delivery. Do not
    # reconstruct it from two names, nearby dates or a market purchase total.
    confirmed=Counter(tag for series in pairs.values() for _,tag in series if tag.startswith('SIHAI150 '))
    extra=confirmed['SIHAI150 FRONTIER additional']
    existing=confirmed['SIHAI150 FRONTIER existing']
    if extra or existing:
        lines.append(f'已抽中的动员候选中，依靠边疆利益才合格 {extra} 次，原条件已合格 {existing} 次。'
                     '同一时点核对目标资格，尚不能据此判断动员或开战。')
    unbound=Counter(msg for _,msg in rows if msg.startswith('SIHAI150 ') and ' unbound' in msg)
    for case, label in _WINDOWS.items():
        prefix = 'SIHAI150 DELIVERY '+case+' '
        tally = Counter({k:confirmed[prefix+k] for k in _DELIVERY})
        lost = unbound[prefix+'unbound']
        if sum(tally.values()) or lost:
            lines.append(f'{label}期间首艘合格军舰交付　同目标采购后 {tally["after_payment"]}，'
                         f'未见专项采购凭据 {tally["no_receipt"]}，状态或付款存疑 {tally["uncertain"]}，'
                         f'原目标无法核实 {lost}。完工可能来自旧订单，不能推断新下单、船厂扣费或归队。')
    pending = {k:confirmed['SIHAI150 PREFLIGHT '+k] for k in _PREFLIGHT}
    unmatched = sum(unbound['SIHAI150 PREFLIGHT unbound_'+k] for k in ('before','paid'))
    if sum(pending.values()) or unmatched:
        purchases=sum(value for k,value in pending.items() if k.startswith('paid_'))
        lines.append(f'推迟动员期间，复核前尝试采购 {pending["before"]} 次，确认支付且目标一致 {purchases} 次，'
                     f'尝试中处于备料阶段 {pending["preparing"]} 次，'
                     f'无法绑定的买前或成交记录 {unmatched} 条。付费后复核通过 {pending["resumed"]}，'
                     f'被打断 {pending["preempted"]}，目标不再合格 {pending["invalid"]}，'
                     f'仍未准备好 {pending["unready"]}。不计入正式动员付款，未到复核日或失联可能缺少结果。')
    exemptions = defaultdict(Counter)
    relief = Counter()
    for _, msg in rows:
        sampled = re.fullmatch(r'SIHAI157 MUSTER (ordinary|machine|militant) country=(.+)',msg)
        if sampled and _valid(sampled[2]):
            exemptions[sampled[2]][sampled[1]] += 1
        if msg.startswith('SIHAI151 RELIEF '):
            relief[_relief_stage(msg)] += 1
    for country, kinds in sorted(exemptions.items()):
        lines.append(f'{country} 动员时符合取消扩张降权的条件，普通 {kinds["ordinary"]}、'
                     f'智械 {kinds["machine"]}、强硬 {kinds["militant"]} 次。未由此确认重算、花费或订单。')
    if relief:
        lines.append(f'游牧援军，防御战损记录 {relief["loss"]} 条，申请 {relief["request"]}，'
                     f'已发布 {relief["issued"]}，发布未确认 {relief["issue_unknown"]}。'
                     f'同次贸易库存减少一万 {relief["trade_delta_minus_10000"]}，扣费未确认 {relief["cost_unknown"]}。'
                     f'确认受雇并加入原防守方 {relief["hired_and_joined"]}，结束未确认 {relief["ended_unconfirmed"]}，'
                     f'观察到多场战争并存 {relief["additional_war"]}，本土目击受雇舰队对原战敌方接战 {relief["home_battle"]}。'
                     '本土接战可能同时确认参战，两项不可相加。未目击不等于未出兵。')
        if relief['invalid']:
            lines.append(f'另有 {relief["invalid"]} 条援军记录缺少角色或格式无法核实，未计入上述统计。')
    if lines:
        lines.insert(0, '按发起国 → 目标国核对。单国参战记录不能用来推断对手。国名可能重复或变更。')
        if not pairs:
            lines.append('未见可配对的动员、宣称或开战明细，不能据此判断本局没有发生。')
        else:
            lines.append('同一次宣称或开战可同时留下回调与四海核对记录，不能相加。时间先后不能证明四海促成行动。')
    if any(tag.startswith('SIHAI147 ') for series in pairs.values() for _, tag in series):
        lines.append('宣称按双方已通信且难度高于学员的电脑帝国之间的回调计，不按星系数计。'
                     '开战只记已核实的电脑主攻国与已通信常规主防国。代理战争不推断出资方。')
    if evidence:
        lines.append('年度快照仅表示当时状态。逐邻国初检和复查各记首项障碍，同一次筛选可在两处出现。')
    lines.extend(ship_targets(msg for _, msg in rows))
    lines.extend(_prewar_votes(rows))
    lines.extend(_defence(rows))
    floors = defaultdict(Counter)
    for _, msg in rows:
        hit = re.fullmatch(r'SIHAI217 BASELINE (?:save|review|final) (below|met) country=(.+)', msg)
        if hit:
            floors[hit[2]][hit[1]] += 1
    for name, samples in sorted(floors.items()):
        lines.append(f"{name} 合金储备复核时舰容使用率低于和平目标 {samples['below']} 次，达标 "
                     f"{samples['met']} 次。仅记录复核当日，未据此认定有预算读取或扣款。")
    return lines
