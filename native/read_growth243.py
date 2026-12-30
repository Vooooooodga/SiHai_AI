"""Replay RC43's two local rankings from an isolated pair of logs. No game access."""
from __future__ import annotations

from collections import Counter
from dataclasses import dataclass
import re

RUN = re.compile(r'SIHAI233 RUN ([1-9][0-9]{15}) ((?:survey-)?(?:once|control))')
ACTOR = re.compile(r'SIHAI243 ACTOR ([1-9][0-9]{15}) ([0-9a-v]) ([^\[\]\x00-\x1f]+)')
EMPTY = 2**32-1
IDENTITY = {'tick','run','slot','country','fleet'}
OPTION = IDENTITY | {'option','rank','own','open','traits','value'}
CHOICE = IDENTITY | {'choice','count','persona','original','leader','result','subject'}
COVERAGE = {'total','complete'}
RETURN = IDENTITY | {'return','ranked','tested'}
ACTION = {'tick','run','country','fleet','kind','after','subject'}


def _need(ok, message):
    if not ok:
        raise ValueError(message)


def _number(f, key, low=0, high=EMPTY-1):
    raw = f.get(key,'')
    _need(re.fullmatch(r'0|-?[1-9][0-9]{0,19}',raw) and low <= int(raw) <= high,
          f'字段 {key} 无效')
    return int(raw)


def score(survey, own, opened, traits, persona, *, legacy=False, immediate=False):
    """Independent integer calculation. Equal scores keep the earliest input."""
    c,e,d = persona & 1, (persona >> 1) & 1, (persona >> 2) & 1
    u,r,h = traits & 1, (traits >> 1) & 1, (traits >> 2) & 1
    if survey:
        information = (2+e)*min(opened,3)+(4+2*e)*u
        return information+(1+c+d)*min(own-1,2)-(4+2*c+2*d)*r
    opportunity = (3-2*c) if traits==8 and e and not d and not immediate else 0
    return opportunity+(6 if legacy else 10)*h-(2+c+d)*(opened-own)-(2+c-e)*u-(5+2*c+2*d-e)*r


@dataclass
class Ballot:
    choice: dict
    lines: list
    original: tuple | None
    preferred: tuple
    total: int | None
    tied: bool
    outscored: bool
    sites: tuple
    returned: bool | None = None
    requests: int = 0
    matched: bool = False

    @property
    def complete(self):
        return self.total == int(self.choice['count'])

    @property
    def comparable(self):
        return self.complete and self.original is not None

    @property
    def strict(self):
        return self.comparable and not self.tied and self.outscored

    def receipt(self, survey, gaps):
        f = self.choice
        if survey and not self.returned:
            return '缺少同一次科研船排序的有效返回，无法确认待办。'
        if f['subject']==str(EMPTY):
            return '本次没有可核对的返回目标。'
        if f['tick'] in gaps:
            return '本批记录有缺口，无法确认待办。'
        if self.requests!=1 or not self.matched:
            return '未取得唯一匹配的待办。'
        unit = '星系' if survey else '主星'
        return f'同批同国同船有一条匹配的 AI 待办，目标{unit}编号 {f["subject"]}。'


def _ranking(f, options, survey, trial):
    _need(set(f) in (CHOICE,CHOICE | COVERAGE,CHOICE | COVERAGE | {'site'})
          and f['choice']==('rule' if trial else 'control'),
          '选择场景或字段不一致')
    # Control ballots can omit systems outside the observer's local view.
    # Earlier RC43 receipts never recorded the denominator.
    limit = 256 if survey else 64
    count = _number(f,'count',2,limit)
    _need(len(options)==count, '可评分候选数量不符')
    total = _number(f,'total',count,limit) if 'total' in f else None
    complete = total==count
    if total is not None:
        _need(f['complete']==str(int(complete)), '完整性与原候选数量不符')
        _need(not trial or complete, '试验组不得使用不完整视野')
    persona = _number(f,'persona',0,7)
    sites = {}
    immediate = not survey and any(_number(row,'traits',0,8)&4 for row in options)
    def points(facts,bits):
        return score(survey,*facts,bits,legacy=total is None,immediate=immediate)

    for rank,row in enumerate(options,1):
        _need(set(row)==OPTION and all(row[k]==f[k] for k in IDENTITY)
              and _number(row,'rank',1,count)==rank, '候选批次、对象或次序不一致')
        key = _number(row,'option')
        facts = (_number(row,'own',1,31), _number(row,'open',0,31),
                 _number(row,'traits',0,3 if survey else 7 if total is None else 8))
        _need(facts[2]!=8 or facts[1] in (1,2),'间接宜居机会与已知出口不符')
        _need(key not in sites and _number(row,'value',-256,256)==points(facts,persona),
              '星系重复或局部评分重算不符')
        sites[key] = facts

    ties = []
    def best(bits, label):
        scores = {k:points(facts,bits) for k,facts in sites.items()}
        leader = max(scores,key=scores.get)
        if sum(v==scores[leader] for v in scores.values())>1:
            ties.append(label)
        return leader

    base = best(0,'局部信息')
    traits = best(persona & 3,'加入性格后') if persona & 3 else base
    winner = best(persona,'计入战败记忆后') if persona & 4 else traits
    original = _number(f,'original',0,EMPTY)
    result, subject = (_number(f,k,0,EMPTY) for k in ('result','subject'))
    if 'site' in f:
        _number(f,'site',0,0 if survey or result==EMPTY else 1023)
    _need(winner==_number(f,'leader') and result==(winner if trial else original),
          '四海首选或实际返回不符')
    _need((result==EMPTY)==(subject==EMPTY) and (not survey or subject==result),
          '返回对象与目标不符')
    _need(not complete or original==EMPTY or original in sites, '完整候选集合缺失原选')
    values = {key:points(facts,persona) for key,facts in sites.items()}
    tied = sum(v==values[winner] for v in values.values())>1
    if total is not None:
        if survey:
            _need((original==EMPTY)==trial, '科研船原选与场景不一致')
        if trial:
            _need(not tied and (survey or original in sites and original!=winner),
                  '试验组必须有唯一首选，工程船必须实际改选')
    context = '、'.join(name for mask,name in ((1,'谨慎'),(2,'开拓'),(4,'战败记忆')) if persona & mask)
    coverage = f'{count}/{total}' if total is not None else f'{count}（未记录原候选总数）'
    lines = [f'可评分星系 {coverage}，本次标记为{context or "无"}。',
             f'重算局部信息首选 {base}，加入性格后 {traits}，'
             + (f'计入战败记忆后 {winner}。' if persona & 4 else '无战败记忆。')]
    if ties:
        lines.append('、'.join(ties)+'的最高分并列，按输入顺序取首项，不能认定严格优胜。')
    if original == EMPTY:
        lines.append(('科研船没有记录原版首选' if survey else '工程船原选为空')+'，无法判断是否改选。')
    elif original not in sites:
        lines.append(f'原选 {original} 在可评分集合外，双方不可比。')
    elif not complete:
        lines.append(f'原选 {original} 可评分，但无法确认已覆盖全部候选，不作直接比较。')
    else:
        lines.append(f'原选 {original}，四海首选 {winner}，'
                     + ('两者相同。' if original==winner else '两者不同。'))
    actual = str(result) if result!=EMPTY else '空'
    lines.append(('试验组使用规则' if trial else '对照组保留原选')+f'，返回 {actual}。')
    outscored = original in sites and values[original]<values[winner]
    return Ballot(f, lines, sites.get(original), sites[winner], total, tied, outscored,
                  tuple(sorted(sites.items())))


def _scenes(pairs, survey):
    """Repeated ticks and extra ships do not create new strategic evidence."""
    groups = {}
    for b in pairs:
        f = b.choice
        key = (f['country'], f['persona'], f['original'], b.sites)
        groups.setdefault(key, []).append(b)
    first = [g[0] for g in groups.values()]
    matches = [g[0] for g in groups.values() if any(b.matched for b in g)]
    result = [f'同国、同原选、同倾向与相同可见候选合并后，{len(first)} 种局面，'
              f'其中严格不同 {sum(b.strict for b in first)} 种，并列 {sum(b.tied for b in first)} 种。'
              f'有匹配待办 {len(matches)} 种，其中严格不同 {sum(b.strict for b in matches)} 种。']
    if not first:
        return result
    if not survey:
        routed=[b for b in first if any(site[2]==8 for _,site in b.sites)]
        if routed:
            # Strip exactly the extra fact. Never substitute a different
            # country, break a tie, or count the control request as a change.
            changed=ties=0
            for b in routed:
                costs={k:score(False,a,o,t & 7,int(b.choice['persona'])) for k,(a,o,t) in b.sites}
                top=max(costs.values())
                if b.tied or list(costs.values()).count(top)>1:
                    ties+=1
                else:
                    changed+=costs[int(b.choice['leader'])]<top
            result.append(f'有已勘测两跳机会 {len(routed)} 种。只撤去该机会后，唯一首选改变 {changed} 种，'
                          f'任一侧并列 {ties} 种。这里仅比较局部规则。')
    # Compare unique maxima only. A tie broken by input order is not a personality effect.
    def unique(b, mask):
        p = int(b.choice['persona']) & mask
        immediate = any(data[2]&4 for _,data in b.sites)
        values = [(score(survey, *data, p, immediate=immediate), k) for k, data in b.sites]
        top = max(v for v,_ in values)
        best = [k for v,k in values if v == top]
        return best[0] if len(best)==1 else None
    def changes(a, z):
        ranked = [(unique(b,a),unique(b,z)) for b in first if int(b.choice['persona']) & (a^z)]
        both = [(i,j) for i,j in ranked if i is not None and j is not None]
        return f'{sum(i!=j for i,j in both)}/{len(both)}' if both else '无可比样本'
    result.append(f'只统计加入该因素前后都有唯一最高分的局面，性格改变首选 {changes(0,3)}，'
                  f'保留性格再加入战败记忆改变首选 {changes(3,7)}。')
    result.append(f'单个局面最多重复评估 {max(map(len,groups.values()))} 次。局面数不等于订单数。')
    # Tied leaders can change with the input order even if the map is unchanged.
    # Keep those scenes in the denominator above, not in the benefit estimate.
    clean = [b for b in matches if not b.tied]
    if clean:
        def metrics(which):
            facts = [getattr(b,which) for b in clean]
            delta = sum(opened-own for own,opened,_ in facts)/len(facts)
            value = sum(bool(t & (1 if survey else 4)) for _,_,t in facts)
            risk = sum(bool(t & 2) for _,_,t in facts)
            feature = '未知出口' if survey else '确认宜居'
            return f'平均已知 ΔE {delta:+.2f}，{feature} {value}，风险 {risk}'
        result.extend([f'去重且有匹配待办、无并列的 {len(clean)} 种局面，原选'+metrics('original')+'。',
                       '相同局面四海重算首选'+metrics('preferred')+'。'])
    return result


def _summary(ballots, survey, trial):
    role = '科研船' if survey else '工程船'
    n = len(ballots)
    pairs = [b for b in ballots if b.comparable]
    strict = [b for b in pairs if b.strict]
    tie_with = sum(b.tied and not b.outscored for b in pairs)
    tie_without = sum(b.tied and b.outscored for b in pairs)
    ticks = len({b.choice['tick'] for b in ballots})
    countries = len({b.choice['country'] for b in ballots})
    empty = sum(b.choice['original']==str(EMPTY) for b in ballots)
    uncovered = sum(b.original is None for b in ballots)
    complete = sum(b.complete for b in ballots)
    scope = '科研船排序输入' if survey else '工程船通过两次检查的候选'
    if ballots[0].total is None:
        coverage = '旧收据未记录原候选总数，所有组的覆盖范围未知。'
    else:
        visible = sum(int(b.choice['count']) for b in ballots)
        total = sum(b.total for b in ballots)
        coverage = (f'{scope}中可评分 {visible}/{total} 项，完整 {complete} 组，'
                    f'视野不全 {n-complete} 组。')
    report = [
        f'{role}共 {n} 组，覆盖 {countries} 国、{ticks} 个批次。'
        + coverage,
        f'可比 {len(pairs)} 组，原选不可比 {uncovered} 组（空 {empty} 组，集合外 {uncovered-empty} 组），'
        f'原选在内但未证实全覆盖 {n-uncovered-len(pairs)} 组。',
        f'可比组中，原选独占最高 {len(pairs)-tie_with-tie_without-len(strict)} 组，平分含原选 {tie_with} 组，'
        f'严格不同 {len(strict)} 组，平分不含原选 {tie_without} 组。',
    ]
    if any(b.tied for b in ballots):
        report.append('最高分并列时按输入顺序取首项，不能认定严格优胜。')
    if pairs:
        report.extend(_scenes(pairs,survey))
        def metrics(which):
            facts = [getattr(b,which) for b in pairs]
            delta = sum(opened-own for own,opened,_ in facts)/len(facts)
            def share(mask):
                return sum(bool(t & mask) for _,_,t in facts)/len(facts)
            return (f'已知 ΔE {delta:+.2f}，风险标记 {share(2):.1%}，'
                    + (f'不明出口 {share(1):.1%}' if survey else f'确认宜居 {share(4):.1%}'))
        report += [f'可比组逐次等权，原选平均{metrics("original")}。',
                   f'四海重算首选平均{metrics("preferred")}。',
                   '已知 ΔE 按本国已知的外连数减自有邻接数计算，实际边界变化与战局收益未测量。']
    report.append(f'匹配待办 {sum(b.matched for b in ballots)} 组，'
                  f'其中可比 {sum(b.matched for b in pairs)} 组、严格不同 {sum(b.matched for b in strict)} 组。')
    if not trial:
        report.append('对照组只重算四海首选，未改选。匹配待办指向游戏实际返回的原选。')
    return report


def _scenario(rows):
    version = 'SIHAI COLLECTION 1.1.0 RC43'
    seen = False
    run = arm = None
    actors = {}
    for _,line in rows:
        if line.startswith('SIHAI COLLECTION '):
            _need(not seen and line==version, '需要唯一 RC43 合集标记')
            seen = True
        elif line.startswith('SIHAI233 RUN'):
            match = RUN.fullmatch(line)
            _need(not run and match, '局号重复或场景无效')
            run,arm = match.groups()
        elif line.startswith('SIHAI243 ACTOR'):
            m = ACTOR.fullmatch(line)
            _need(m and run==m[1] and m[2] not in actors and m[3].strip(),
                  '国家登记局号、编号或名称无效')
            # Anonymous names may coincide. Only the slot identifies the actor.
            actors[m[2]] = m[3]
    _need(seen and run, '缺少合集或场景标记')
    return run,arm,actors


def compare(rows,events, *, validated=None) -> list[str]:
    run,arm,actors = _scenario(rows)
    survey,trial = arm.startswith('survey-'), arm.endswith('once')
    mode = 'once' if trial else 'control'
    tag = 'SH_SURVEY' if survey else 'SH_SITE'
    header = arm if survey else 'frontier-'+arm
    command = 'FleetSurveyDepositHolder' if survey else 'FleetBuildOrbitalStation'
    started = ready = False
    window = 0
    pending, ballots = {}, {}
    sampled = set()
    has_totals = None
    limit = 1 if trial else 256
    gaps, owners, slots, reasons = set(), {}, {}, Counter()
    for kind,f in events:
        if kind=='SIHAI BATCH':
            _need(not started and f==dict(mode=header,version='9281',schema='6'), '插件场景重复或不一致')
            started = True
            continue
        _need(started and f.get('run',run)==run, '缺少插件启动或混入异局')
        if kind==tag and 'ready' in f:
            _need(not ready and f==dict(ready='1',run=run,mode=mode), '插件未就绪或重复加载')
            ready = True
            continue
        _need(ready, '试验窗口早于就绪记录')
        if kind=='SH_SITE' and 'window' in f:
            _need(not window and set(f)=={'window'}, '批次起点重复或格式错误')
            window = _number(f,'window',1,2**64-1)
            continue
        if kind in ('SH_SITE','SH_SURVEY') and 'pass' in f:
            _need(set(f)=={'pass'} and f['pass'], '跳过原因格式不符')
            reasons[f['pass']] += 1
            continue
        _need(window and _number(f,'tick',window,2**64-1), '缺少有效批次')
        if kind=='SH_ACTION' and 'gap' in f:
            _need(set(f)=={'tick','gap'} and _number(f,'gap',1,EMPTY), '缺口记录无效')
            gaps.add(f['tick'])
            continue
        _need(f.get('run')==run, '批次缺少本局标记')
        if kind=='SH_ACTION':
            _need(set(f) in (ACTION,ACTION|{'domain'}) and f['after'] in ('0','1'), '请求记录不完整')
            for key in ('country','fleet','subject'):
                _number(f,key,0,EMPTY)
            if f['after']=='1' and f['kind']==command:
                # The inbox omits slot. Resolve it only by the verified
                # country mapping, never by display name or subject.
                key = (f['tick'], slots.get(f['country']), f['country'], f['fleet'])
                b = ballots.get(key)
                if b:
                    b.requests += 1
                    b.matched = (b.requests==1 and f.get('domain')=='frontier'
                                 and (not survey or b.returned is True)
                                 and f['subject']!=str(EMPTY) and f['subject']==b.choice['subject'])
            continue
        _need(kind=='SH_GROW' or (survey and kind=='SH_SURVEY'), '混入其他试验')
        _need(f.get('slot') in actors, '缺少本局国家登记')
        _number(f,'country')
        _number(f,'fleet')
        _need(owners.setdefault(f['slot'],f['country'])==f['country']
              and slots.setdefault(f['country'],f['slot'])==f['slot'], '国家和编号并非一一对应')
        key = (f['tick'],f['slot'],f['country'],f['fleet'])
        if kind=='SH_SURVEY':
            _need(set(f)==RETURN and all(f[k] in ('0','1') for k in ('return','tested','ranked')),
                  '科研船返回记录无效')
            if f['tested']=='1':
                b = ballots.get(key)
                _need(b and b.returned is None, '科研船返回重复或不属于本次比较')
                b.returned = f['ranked']==f['return']=='1'
        elif 'option' in f:
            _need(key not in ballots and (key in pending or len(ballots)+len(pending)<limit),
                  '同一批次同国同船重复比较或超过本局限额')
            options = pending.setdefault(key,[])
            _need(len(options)<(256 if survey else 64), '候选过多')
            options.append(f)
        else:
            _need(key in pending, '选择重复或没有同批候选')
            if has_totals is None:
                has_totals = 'total' in f
            _need(has_totals==('total' in f), '同局混入不同版本的候选收据')
            # evidence243::take permits only one group per tick and slot.
            if has_totals:
                _need(key[:2] not in sampled, '同一国家在同一批次重复采样')
                sampled.add(key[:2])
            ballots[key] = _ranking(f,pending.pop(key),survey,trial)

    _need(window and not pending, '缺少观察窗口或候选记录被截断')
    report = [f'本局 {arm}，登记 {len(actors)} 国，跳过标记 {dict(reasons)}。标记仅提示原因，不代表跳过次数。']
    from read_site246 import check_site
    # Gaps are flushed last and invalidate every receipt in that tick.
    for b in ballots.values():
        if b.choice['tick'] in gaps:
            b.matched = False
    joined = check_site(rows, run, survey, list(ballots.values()))
    if not ballots:
        return report+['没有完整的候选比较，无法归因。']
    report.extend(_summary(list(ballots.values()),survey,trial))
    if len(ballots)==1:
        b, = ballots.values()
        slot = b.choice['slot']
        report.append(f'{actors[slot]}（编号 {slot}），批次 {b.choice["tick"]}，舰队 {b.choice["fleet"]}。')
        report.extend(b.lines)
        report.append(b.receipt(survey,gaps))
    if validated is not None:
        validated.extend(ballots.values())
    return report+(joined or ['排序和待办分别核对，未验证实际派遣、勘测或建成。'])
