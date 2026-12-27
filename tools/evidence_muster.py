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
                other_outer='其他会前条件', other_inner='其他初筛条件')
_SINGLE = {
    'SIHAI89 MUSTER eligible': '初筛通过',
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
_POOL = 'SIHAI129 POOL '
_BLOCK = 'SIHAI130 MUSTER blocked '
_SNAP = {'SIHAI129 WAR claim': '持有宣称', 'SIHAI129 WAR committed': '动员标记仍在'}
_LABELS = (set(_PAIR) | set(_SINGLE) | set(_SNAP) |
           {tag+reason for tag in (_POOL, _BLOCK) for reason in _REASONS} |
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
    return lines
