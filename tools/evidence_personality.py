"""Compare recorded choices within one real campaign. Never reroll a choice."""
from collections import Counter, defaultdict
import re

_ETHIC = {'military':'军国','fanatic_military':'极端军国','peace':'和平','fanatic_peace':'极端和平','other':'其他思潮'}
_AUTH = {'democracy':'民主','command':'帝制或独裁','other':'其他制度'}
_CIVIC = {'navy':'海军或民族主义理念','other':'无这两种理念'}
_TIER = {'even':'持平','behind':'落后','ahead':'领先'}
_BUDGET = {'ports':'星堡','patrol':'机动','alarm':'紧急战备','routine':'常规军备','none':'未见这四类倾向'}
_CHOICE = {'ports':'星堡','patrol':'机动','keep':'维持原安排'}
_TREND = {'prefer starbases':'ports','prefer mobile defence':'patrol','keep current defence':'keep'}
_TRAITS = dict(ethic=_ETHIC,authority=_AUTH,civic=_CIVIC)
_BOOL = ('yes','no')
_FACTORS = ('site','yard','evidence','loss','race','front','economy','breach')
_FIELDS = {
    'VIEW':dict(tier=_TIER,**_TRAITS,eligible=('pair_blocked','country_blocked','shared'),
                threat=_BOOL,free=_BOOL,country=_BUDGET),
    'YEAR':dict(baseline=('lead','even','unknown'),**_TRAITS,**dict.fromkeys(_FACTORS,_BOOL)),
}
_PART = re.compile(r'SIHAI162 (VIEW|YEAR) (\w+) (\w+) (.+?) / (.+)')
_PLAN = re.compile(r'SIHAI160 PLAN (ports|patrol|keep) (military|other) '
                   r'(eligible|at_cap|port_only|alarm|hold|blocked|no_bid) (.+?) / (.+)')


def _read(rows, pos, site):
    """Only accept complete consecutive blocks. A reset, partial log or
    another actor's record cannot supply a missing field."""
    day = rows[pos][0]
    result = {}
    pair = None
    for key, values in _FIELDS[site].items():
        if pos >= len(rows) or rows[pos][0] != day:
            return
        match = _PART.fullmatch(rows[pos][1])
        if not match or match[1]!=site or match[2]!=key or match[3] not in values:
            return
        who = match[4],match[5]
        if pair is None:
            pair = who
            if who[0]==who[1] or any(' / ' in s or '[' in s or ']' in s or not s.strip() for s in who):
                return
        elif who != pair:
            return
        result[key] = match[3]
        pos += 1
    if site == 'YEAR':
        if pos+1 >= len(rows) or rows[pos][0]!=day or rows[pos+1][0]!=day:
            return
        if not rows[pos][1].startswith('SIHAI TREND '):
            return
        pick = _TREND.get(rows[pos][1].removeprefix('SIHAI TREND '))
        plan = _PLAN.fullmatch(rows[pos+1][1])
        if (not plan or not pick or pick!=plan[1] or (plan[4],plan[5])!=pair or
                result['ethic'].endswith('military') != (plan[2]=='military') or
                (pick=='keep') != (plan[3]=='no_bid') or
                (pick!='ports' and plan[3] in ('at_cap','port_only'))):
            return
        result['pick'] = pick
        pos += 2
    return day,pair,result,pos


def _date(day):
    return f'{day//360}.{day%360//30+1:02}.{day%30+1:02}'


def _label(record):
    return '、'.join(values[record[key]] for key,values in _TRAITS.items())


def _older(rows):
    # The old "pacifist" record captured an ethic only. Its presence says
    # nothing about current relative fleet power. Never fill in that field.
    lines = ['缺少同场军情和性格记录，不能比较相同处境下的选择。']
    if not rows or not re.fullmatch(r'SIHAI (START 1\.0\.0 single player|NATIVE RESUME 1\.0\.0)',rows[0][1]):
        return lines
    by_name = defaultdict(Counter)
    marks = Counter()
    for _,msg in rows:
        if msg in ('SIHAI DEFEND','SIHAI HOLD'):
            marks[msg] += 1
        m = re.fullmatch(r'SIHAI123 NAVY (parity_bias|disadvantage|pacifist) ([^\[\]\r\n]+)',msg)
        if m and ' / ' not in m[2]:
            by_name[m[2]][m[1]] += 1
    lines.append(f'未标明决策国和对象的判断　警戒 {marks["SIHAI DEFEND"]}，维持 {marks["SIHAI HOLD"]}。')
    if by_name:
        lines.append('旧月度记录按国名计次。军国两列为预算倾向，和平列只登记思潮。')
        for name,count in sorted(by_name.items()):
            lines.append(f'{name}　军国常规 {count["parity_bias"]}、军国劣势 {count["disadvantage"]}、'
                         f'和平 {count["pacifist"]}。')
    return lines


def report(rows):
    ready = sum(msg == 'SIHAI162 OBS ready' for _,msg in rows)
    if not ready:
        return _older(rows)
    if ready != 1:
        return ['没有唯一的性格观察起点，无法比较同类军情下的选择。']
    groups = defaultdict(lambda:defaultdict(list))
    rejected = Counter()
    details = []
    eligible, starts, annual = Counter(), Counter(), Counter()
    active = False
    i = 0
    while i < len(rows):
        day,msg = rows[i]
        if msg == 'SIHAI162 OBS ready':
            active = True
        if active and msg.startswith('SIHAI160 PLAN '):
            rejected['缺少完整同场条件的年度选择'] += 1
        if not active or not msg.startswith(('SIHAI162 VIEW ', 'SIHAI162 YEAR ')):
            i += 1
            continue
        site = msg.split(' ',2)[1]
        record = _read(rows,i,site)
        if record is None:
            rejected['缺项、顺序或身份不符的行'] += 1
            i += 1
            continue
        day,(actor,peer),data,i = record
        starts[site] += 1
        label = _label(data)
        if site=='VIEW':
            eligible[data['eligible']] += 1
            if data['eligible'] != 'shared':
                continue
            if data['tier']=='ahead':
                rejected['领先却通过持平或落后检查'] += 1
                continue
            key = (data['tier'],data['threat'],data['free'])
            outcome = _BUDGET[data['country']]
            summary = _TIER[data['tier']]+'，全国倾向为'+outcome
        else:
            if (data['baseline']=='unknown' or data['breach']=='yes' or data['loss']==data['race']=='yes'
                    or data['site']==data['yard']=='no'):
                rejected['年度比较依据冲突或缺失'] += 1
                continue
            gate = (data['authority']=='democracy' or data['ethic'].endswith('peace')) and data['evidence']=='no'
            blocked = data['yard']=='no' or data['loss']=='yes'
            if ((data['pick']=='ports' and data['site']=='no') or
                    (data['pick']=='patrol' and (gate or blocked))):
                rejected['选择与当时资格不符'] += 1
                continue
            annual['valid'] += 1
            if gate and not blocked:
                annual['review'] += 1
            key = (data['baseline'], *(data[k] for k in _FACTORS))
            outcome = _CHOICE[data['pick']]
            before = '领先' if data['baseline']=='lead' else '持平'
            summary = f'从{before}转为落后，选择{outcome}'
            if gate and not blocked:
                summary += '，因缺少对该国的战败或重复宣称记录，机动防御未入选项'
        details.append(f'{_date(day)} {actor} → {peer}　{label}，{summary}。')
        groups[site,key][label].append((actor,outcome))
    lines = [f'邻国新军情 {starts["VIEW"]} 次。双边条件未过 {eligible["pair_blocked"]}，'
             f'本国条件未过 {eligible["country_blocked"]}，通过共同条件 {eligible["shared"]}。',
             f'年度选择核实 {annual["valid"]} 次。其中 {annual["review"]} 次机动防御仅因民主或和平要求额外证据而不可选。']
    matched = Counter()
    for (site,key), strata in groups.items():
        # Repeated reports by one empire, including after a reform, cannot
        # serve as independent examples of two different empires.
        if len(strata)<2 or len({a for samples in strata.values() for a,_ in samples})<2:
            continue
        matched[site] += 1
        if site=='VIEW':
            info = (_TIER[key[0]]+'，'+('有宣称或入侵记录' if key[1]=='yes' else '无对应威胁记录')
                    +'，'+('通过已有任务和财政检查' if key[2]=='yes' else '有任务占用或财政限制'))
        else:
            flags = ('星堡可用','机动基础条件满足','有战败或重复宣称','本国军力下降',
                     '本国军力增长','边境压力','经济相对下滑','本土受袭')
            info = ('由领先' if key[0]=='lead' else '由持平')+'转为落后，'+ '、'.join(
                flag for flag,value in zip(flags,key[1:]) if value=='yes')
        lines.append(('邻国评估' if site=='VIEW' else '年度选择')+f'第 {matched[site]} 组　'+info)
        for label,samples in sorted(strata.items()):
            outcomes = Counter(outcome for _,outcome in samples)
            lines.append(f'  {label}，{len({a for a,_ in samples})} 个国名，'
                         +'、'.join(f'{s} {n} 次' for s,n in sorted(outcomes.items())))
    for site,name in (('VIEW','邻国评估'),('YEAR','年度选择')):
        if not matched[site]:
            lines.append(name+'没有满足分组要求的不同国家，不能比较性格。')
    if rejected:
        lines.append('另行排查　'+'，'.join(f'{k} {v}' for k,v in rejected.items()))
    lines.append('按军情和相关条件分组。思潮、制度和理念可同时不同。次数含重复观察，国名可能变化或重复。'
                 '全国倾向可能受其他邻国影响。年度选择的预算读取及后续交付见动员与战争。')
    return lines+details


def navy_reads(rows):
    """The observer emits READ for the first 32 days of sh_any_assessment.
    It has a payer, no target. Pair only in time and never infer an order.
    """
    if not any(s.startswith('SIHAI155 READ intel_') for _,s in rows):
        return []
    if (sum(s=='SIHAI162 OBS ready' for _,s in rows)!=1 or
            any(a[0]>b[0] for a,b in zip(rows,rows[1:])) or
            any(s.startswith(('SIHAI START ', 'SIHAI NATIVE RESUME ')) for _,s in rows[1:])):
        return ['军情与海军预算缺少唯一连续的观察记录，不跨读档。']
    kinds={'alloys':'合金','minerals':'矿物','food':'食物','food_base':'基础食物'}
    registered=Counter(s.split(' ',4)[-1] for _,s in rows if s.startswith('SIHAI243 ACTOR '))
    evidence=defaultdict(list)
    annotated=Counter()
    issues=Counter()
    active=False
    for i,(day,msg) in enumerate(rows):
        if msg=='SIHAI162 OBS ready':
            active=True
        start=re.fullmatch(r'SIHAI162 VIEW tier \w+ (.+?) / (.+)',msg)
        if start:
            view=_read(rows,i,'VIEW') if active else None
            evidence[start[1]].append((day,view))
        m=re.fullmatch(r'SIHAI155 READ intel_(\w+) country=([^=\[\]]+)',msg)
        if not m or m[1] not in kinds:
            continue
        kind,actor=m.groups()
        recent=[v for d,v in evidence[actor] if 0<=day-d<32]
        if (registered[actor]>1 or actor in ('不明帝国','Unknown Empire') or
                len(recent)!=1 or not recent[0] or recent[0][3]>i):
            issues['unresolved']+=1
            continue
        observed,(_,peer),view,_=recent[0]
        annotated[actor,peer,observed,view['tier'],view['ethic'],day,kind]+=1
    lines=[f"常规造舰权重按国名和材料逐日合并。此前 32 天内只有一组完整军情的读取 {len(annotated)} 项，"
           f"另有 {issues['unresolved']} 条不能唯一核对。预算不含目标，先后顺序不能证明由某国引起，也不能当成扣款。"]
    for actor,peer,observed,tier,ethic,day,kind in list(annotated)[-12:]:
        lines.append(f'{_date(observed)} {actor}（{_ETHIC[ethic]}）评估{peer}，军力{_TIER[tier]}。'
                     f'{_date(day)} 同国读取{kinds[kind]}造舰权重，间隔 {day-observed} 天。')
    return lines
