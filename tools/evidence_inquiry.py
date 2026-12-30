"""Trace inquiries in one ordered campaign. Pair labels are not operation IDs."""
from collections import Counter, defaultdict
from pathlib import Path
import re

if __package__:
    from .evidence_coverage import _pair
else:
    from evidence_coverage import _pair


# Conditions are replayed at creation only, while THIS is the actual
# network. They cannot explain the engine's earlier choice or its cost.
_EXCLUSIONS = {
    'nominated':'网络已有提名', 'inactive':'四海未管理该国', 'contact':'未建立通信',
    'war':'正在交战', 'link':'没有接壤、宿敌或对方宣称记录', 'focus':'另有主要军事目标',
    'window':'本国已有行动提名', 'partner':'本国已有伙伴调查', 'defer':'这对国家暂缓调查',
    'cancel':'本对调查处于取消冷却', 'empty':'本对调查处于空档期', 'rest':'行动冷却中',
    'spacing':'未过调查间隔', 'reentry':'不允许重新进入', 'other':'未能识别',
}


def trace_context(mod, event):
    from observe_reserve166 import _terms
    from prepare_dpe46 import block, need, read
    terms = _terms(block(read(mod, 'common/scripted_triggers/sihai_partner79.txt'), 'sh114_context'))
    need(terms[:3] == ['exists = owner', 'exists = target', 'NOT = { has_spynetwork_flag = sh78_nominated }']
         and len(terms) == 4 and terms[3].startswith('owner = {'), 'Review direct survey scope')
    positive = _terms(terms[3])
    need(len(positive) == 6 and positive[-1].startswith('NOR = {'), 'Review direct survey tests')
    negative = _terms(positive.pop())
    keys = ['sh_028_active', 'has_communications', 'is_at_war', 'OR', 'sh78_focus']
    flags = ['sh78_window', 'sh79_partner', 'sh79_defer@prev.target', 'sh_cancel@prev.target',
             'sh_empty@prev.target', 'sh78_rest', 'sh_probe_spacing']
    need([s.split()[0] for s in positive] == keys and
         negative == ['has_country_flag = '+f for f in flags]+['sh_no_reentry = { PEER = prev.target }'],
         'Review exclusions before reporting survey reasons')
    tests = ['has_spynetwork_flag = sh78_nominated']
    tests.extend('owner = { NOT = { '+term+' } }' for term in positive)
    tests.extend('owner = { '+term+' }' for term in negative)
    marker = 'log = "SIHAI114 CONTEXT excluded"'
    need(event.count(marker) == 1 and len(tests)+1 == len(_EXCLUSIONS), 'Review context marker')
    lines = [marker]
    for i,(name,test) in enumerate(zip(_EXCLUSIONS,tests)):
        lines.append(('else_' if i else '')+'if = { limit = { '+test+' } '
                     'log = "SIHAI211 EXCLUDE '+name+' [This.Owner.GetName] / [This.Target.GetName]" }')
    lines.append('else = { log = "SIHAI211 EXCLUDE other [This.Owner.GetName] / [This.Target.GetName]" }')
    return event.replace(marker, '\n                    '.join(lines))


TOPICS = dict(fleet='军情', terms='协定', tech='科技', base='星堡',
              command='舰队指挥', industry='工业', envoy='特使')
REVIEWS = dict(unknown='无有效军情', unresolved='无法比较', protected='已有友约',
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


def _review(events, finish, delay, last, issues, *, treaties=False):
    due = finish[0] + delay
    results = [(i,p) for (day,i),p in events if day == due and p in REVIEWS]
    if len(results) > 1:
        issues['同日多条复查'] += 1
        verdict = '复查有歧义'
    elif results:
        i, phase = results[0]
        verdict = REVIEWS[phase]
        if treaties and phase == 'still_unknown' and ((due,i+1),'deferred') in events:
            verdict += '，同一对象的协定问题暂缓 540 天'
    elif due > last:
        verdict = '未到复查日'
    else:
        verdict = '未见该日复查'
    return f'，{_date(due)} {verdict}'


def _bids(pair, data, created, last, issues, days, mode='operation'):
    # The offer may close early. Only the game's nominated
    # stamp identifies an actual match, never a name or date alone.
    # RC24 separates hostile-only bids from menus containing a probe.
    # Older "operation" records keep the campaign's original search period.
    bids = [(t,p,t[0]+(120 if p == 'hostile' else days))
            for t,p in data['SIHAI117 BID'] if p in ('operation','hostile')]
    results = Counter()
    for start,kind,limit in bids:
        if kind != mode:
            continue
        hits = [(t,peer,p) for t,peer,p in created[pair[0]] if start < t and t[0] < limit]
        matches = [t for t,peer,p in hits if peer == pair[1] and p == 'nominated']
        if len(matches) > 1 or (matches and sum(t < matches[0] and matches[0][0] < end for t,_,end in bids) != 1):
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


def _menu_progress(data, start, end, created, reads, issues):
    """Only compare stages for the same directed pair, menu and game day."""
    def inside(t):
        return start<t and t[0]<end and (not created or t<created[0])
    opened=[t for t,k in data['SIHAI282 OPEN'] if k=='ordinary' and t[0]==start[0]]
    if not opened:  # Older logs have no pre-gate observation.
        return ''
    if len(opened)!=1 or not inside(opened[0]):
        issues['菜单检查窗口有歧义']+=1
        return ''
    visits=defaultdict(set)
    for t,k in data['SIHAI282 CHECK']:
        if opened[0]<t and inside(t):
            visits[k].add(t[0])
    detail=[]
    for menu,label in (('shared','通用'),('special','特殊'),('dedicated','专用')):
        entry,live=visits[menu+'_entry'],visits[menu+'_live']
        passed={day for k,day in reads if k==menu}
        if not (passed<=live<=entry):
            detail.append(label+'菜单记录不全')
            continue
        if entry:
            # Only count a day as blocked if no evaluation in this menu
            # reached the next gate that day. Duplicated previews are common.
            detail.append(f'{label}菜单入口 {len(entry)} 天（未见通过 sh78_live {len(entry-live)} 天、'
                          f'未见通过 sh78_probe {len(live-passed)} 天）')
    return ('，'.join(detail) if detail else '未见同向提名的三个菜单入口求值')+'，'


def _inquiry_handoff(data, last, issues, days):
    """Read the qualified modifier only in the stamped pair and offer lifetime."""
    bids = [t for t,k in data['SIHAI117 BID'] if k=='operation']
    for start,kind in data['SIHAI257 OPEN']:
        if kind!='ordinary':
            continue
        linked=[t for t in bids if t<start and start[0]-t[0]<days]
        if len(linked)!=1 or linked[0][0]!=start[0] or any(
                start<t and t[0]-start[0]<days for t in bids) or sum(
                t[0]==start[0] for t,_ in data['SIHAI257 OPEN'])!=1:
            issues['普通调查观察窗口有歧义']+=1
            continue
        end=start[0]+days
        receipts=[(t,k) for t,k in data['SIHAI92 CREATE'] if start<t and t[0]<end]
        created=[t for t,k in receipts]
        # A mixed offer also allows e.g. technology theft. The pair stamp
        # alone does not identify which bill the engine actually incurred.
        # Stop counting reads at the first creation; never join two events
        # from the same pair and day without a unique, preceding type.
        state='观察未满' if last<end else '未见同向创建'
        if receipts:
            first,stamp=receipts[0]
            typed=[(t,k) for t,k in data['SIHAI122 OP'] if k.startswith('created_') and t[0]==first[0]]
            if (len(typed)!=1 or not start<typed[0][0]<first
                    or sum(t[0]==first[0] for t,_ in data['SIHAI92 CREATE'])!=1):
                state='同向行动已创建，类型未唯一核实'
            elif typed[0][1]!='created_probe':
                state='同向行动已创建，首笔为其他行动'
            elif stamp=='nominated':
                state='同向收集情报已创建，匹配本次提名'
            else:
                state='同向收集情报已创建，未匹配本次提名'
        # No assumption about which strategy caused a choice. Never count
        # reads after an operation already started, including the same day.
        reads={(k,t[0]) for t,k in data['SIHAI257 READ']
               if start<t and t[0]<end and k in ('shared','dedicated','special')
               and (not created or t<min(created))}
        count=Counter(k for k,_ in reads)
        routes={(k,t[0]) for t,k in data['SIHAI268 READ'] if k in ('budget','supplement')
                and start<t and t[0]<end and (not created or t<min(created))}
        note=''.join(f'{title}预算读到提名 {n} 天，'
                     for k,title in [('budget','原有行动'),('supplement','补充调查')]
                     if (n:=sum(kind==k for kind,_ in routes)))
        if count['special']:
            note=f"特殊菜单 {count['special']} 天，"+note
        note+=_menu_progress(data,start,end,created,reads,issues)
        targets={(k[4:],t[0]) for t,k in data['SIHAI268 READ'] if k.startswith('net_')
                 and start<t and t[0]<end and (not created or t<min(created))}
        if targets:
            buckets=Counter(k for k,day in targets)
            note+='目标网络评分读到提名（'+'、'.join(f'{k} {n} 天' for k,n in sorted(buckets.items()))+'），'
        prices={(t[0],int(k[3:])) for t,k in data['SIHAI268 READ'] if re.fullmatch(r'min2[1-5]',k)
                and start<t and t[0]<end and (not created or t<min(created))}
        if prices:
            bands=Counter(fee for day,fee in prices)
            note+='原有预算最低申请额 '+'、'.join(f'{fee} 影响力（{n} 天）' for fee,n in sorted(bands.items()))+'，'
        yield (f"{_date(start[0])} 普通调查提名，通用菜单读到提名 {count['shared']} 天，"
               f"专用菜单 {count['dedicated']} 天，{note}{state}。评分求值可能来自预览，不能用来确认支出或归因。")


def _posting_history(data, start, last, issues):
    """Names are labels. Don't merge observations across two plausible mandates."""
    starts = [s for s, p in data['SIHAI117 BID'] if p == 'post']
    planned = [(s,p) for s,p in data['SIHAI158 POST']
               if s[0] == start[0] and p in ('planned','planned300')]
    if not planned:
        return ''
    extended = planned[0][1] == 'planned300'
    if (len(planned) != 1 or planned[0][0] <= start or
            sum(abs(s[0] - start[0]) < (300 if extended else 145) for s in starts) != 1):
        issues['派驻观察对象或日期重复'] += 1
        return '，派驻观察无法唯一配对'
    presence = dict(ready='驻员在岗，等级和可用渗透力均达到10', staffed='驻员在岗但未过10点条件',
                    low_level='驻员在岗，网络等级不足10', low_power='驻员在岗，等级达标但可用渗透力不足10',
                    assigned='有同目标任务，未确认驻网', leader_only='有领袖，未确认任务',
                    missing='未见同向网络', reserve='未见驻员且人手受限', vacant='未见驻员，仍有人可派')
    conditions = dict(closed='派驻偏好已结束', withdrawn='伙伴提名已撤', inactive='伙伴提名已失效或已使用', changed='目标不符',
                      war='战争', busy='有行动在办', deficit='赤字或储备风险', influence='影响力不足',
                      energy='能源不足', state='其他国家条件不符', conflict='有事务冲突',
                      resolved_or_changed='问题已解决或前提改变', clear='通过国家和目标检查',
                      not_ready='国家与目标条件满足，网络尚未就绪',
                      native='符合原版预算条件', supplement='符合四海补充预算条件',
                      no_allocation='原版和四海的预算申请条件均未满足')
    timeline = []
    for delay in ((30, 90, 144, 240, 299) if extended else (30, 90, 144)):
        due = start[0]+delay
        if due > last:
            break
        here = [(s,p) for s,p in data['SIHAI158 POST'] if s[0] == due]
        gate = [(s,p) for s,p in data['SIHAI158 POSTCHECK'] if s[0] == due]
        if (len(here) == len(gate) == 1 and here[0][0] < gate[0][0]
                and here[0][1] in presence and gate[0][1] in conditions):
            status = presence[here[0][1]]+'，'+conditions[gate[0][1]]
        else:
            issues['派驻期内取样缺失或重复'] += 1
            status = '无唯一完整记录'
        timeline.append((delay, status))
    for stamp, phase in data['SIHAI158 NETWORK']:
        if start < stamp and stamp[0] < start[0]+145:
            status = '形成间谍网，'+('当时驻员在岗' if phase == 'staffed' else '当时未确认驻员')
            timeline.append((stamp[0]-start[0], status))
    return ''.join('，第'+str(day)+'天'+label for day,label in sorted(timeline))


def _partner_bids(data, windows, last, issues):
    # .1 gives a staffed case 120 days, a posting request 300. The latter
    # schedules .5 on day 150. A staffing check is never an operation receipt.
    bids = [(s, p, s[0] + (300 if p == 'post' else 120))
            for s,p in data['SIHAI117 BID'] if p in ('post','staffed')]
    # A staffed but immature station is a retention preference only. Never
    # promote it to a ready nomination; require the separate CREATE receipt.
    bids += [(s, p, s[0] + 180) for s,p in data['SIHAI218 VERIFY'] if p == 'growing']
    bids.sort()
    states = {'absent':'当日未见合格驻员', 'superseded':'原调查问题已失效',
              'assigned':'特使有同目标任务，驻网未确认',
              'leader_only':'同一网络有领袖，派驻任务未确认',
              'reserve':'无可调派特使，未追加调查冷却',
              'ready':'有人驻网且符合调查条件', 'blocked':'有人驻网但未过调查条件'}
    reviews = defaultdict(list)
    for stamp,phase in data['SIHAI117 REVIEW']:
        reviews[stamp[0]].append(phase)
    receipts = {start:(end,status) for start,end,status in windows}
    for start,kind,limit in bids:
        text = _date(start[0]) + {'post':' 申请派驻特使', 'staffed':' 提名已驻员伙伴调查',
                                  'growing':' 保留已驻员的 8–9 级网络偏好 180 天，尚未达到调查门槛'}[kind]
        hits = [s for s,p in data['SIHAI92 CREATE'] if p=='partner' and start<s and s[0]<limit]
        unique = len(hits)==1 and sum(s<hits[0] and hits[0][0]<end for s,_,end in bids)==1
        if kind == 'post':
            text += _posting_history(data, start, last, issues)
            due = start[0]+150
            check = reviews[due]
            text += '，'+_date(due)+' '
            # Creation consumes sh79_partner. The day-150 hearing requires
            # that same flag. Same-day callbacks cannot prove their order.
            if unique and hits[0][0] < due:
                if check:
                    issues['派驻提前创建与复查记录冲突'] += 1
                    text += '提前创建后仍见复查，无法确认是否同一次申请'
                else:
                    text += '已在复查日前创建，按规则不再复查'
            elif not check:
                text += '未到复查日' if due > last else '未见同对复查'
            elif (len(check) != 2 or check[0] != 'pair' or check[1] not in states or
                  sum(s[0]==start[0] and p=='post' for s,p,_ in bids) != 1):
                issues['派驻复查不完整或有歧义'] += 1
                text += '缺少唯一复查结果'
            else:
                text += states[check[1]]
        if not hits:
            yield text+'，未见匹配的伙伴调查创建'+('，未满最长观察期' if last<limit else '')
            continue
        if not unique:
            issues['伙伴调查提名有歧义'] += 1
            yield text+'，创建无法唯一对应'
            continue
        text += '，'+_date(hits[0][0])+' 同对创建带伙伴标记'
        if hits[0] not in receipts:
            yield text+'，回执有歧义'
            continue
        end,status = receipts[hits[0]]
        if end:
            yield text+'，'+_date(end[0])+(' 已取消' if status=='cancelled' else ' 同对结案')
        else:
            yield text+'，未见同对回执'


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


def _gather_view(rows, stamp, stage, names, after=None):
    """Two adjacent views emitted by ONE callback. Only WATCH can intervene."""
    day, i = stamp
    if not 0 <= i < len(rows) or rows[i] != (day, f'SIHAI122 OP {stage}_probe {names}'):
        return None
    j = i+1
    if (stage == 'created' and j < len(rows) and
            rows[j] == (day, 'SIHAI166 PROBE country='+names.replace(' / ', ' target=', 1))):
        j += 1
    values = []
    for field in ('relative_fleet', 'diplomatic_pacts'):
        prefix = f'SIHAI122 VIEW {stage}_{field}_'
        if j >= len(rows) or rows[j] not in ((day, prefix+'fresh '+names), (day, prefix+'unknown '+names)):
            return None
        values.append(rows[j][1] == prefix+'fresh '+names)
        j += 1
    if after is not None and j != after:
        return None
    if j < len(rows) and rows[j][0] == day and rows[j][1].startswith(f'SIHAI122 VIEW {stage}_'):
        return None
    return tuple(values)


def _probe_snapshot(rows, stamp, stage):
    day, i = stamp
    names = rows[i][1].split(' ', 3)[3]
    op = i-3
    if stage == 'created' and op >= 0 and rows[op][1].startswith('SIHAI166 PROBE '):
        op -= 1
    view = _gather_view(rows, (day, op), stage, names, after=i)
    if not view:
        return ''
    fleet, terms = ('有效' if v else '无有效记录' for v in view)
    return f'（军力{fleet}、协定{terms}）'


def _gather_changes(rows, groups):
    # The engine can finish and restart on the same date. Keep log order.
    # Do not count chapters or infer a gain from an eligible investigation.
    changes, issues = Counter(), Counter()
    for pair, data in groups.items():
        events = [(stamp,p) for stamp,p in data['SIHAI122 OP']
                  if p in ('created_probe','finished_probe','cancelled_probe')]
        names = ' / '.join(pair)
        for start,end,phase in _lifetimes(events, {'created_probe'}, {'finished_probe','cancelled_probe'}, issues):
            if not end or phase == 'cancelled_probe':
                changes['unclosed' if not end else 'cancelled'] += 1
                continue
            before = _gather_view(rows, start, 'created', names)
            after = _gather_view(rows, end, 'finished', names)
            if before is None or after is None:
                issues['缺少成对快照'] += 1
                continue
            changes['paired'] += 1
            changes['already'] += all(before)
            changes['any'] += any(not x and y for x,y in zip(before,after))
            for key,x,y in zip(('fleet','terms'),before,after):
                changes[key+'_gap'] += not x
                changes[key+'_gain'] += not x and y
                changes[key+'_loss'] += x and not y
    return changes,issues


def _reports(rows):
    """Keep the option result distinct from a finished operation or an intel gain."""
    categories={'government':'政体','diplomacy':'外交','military':'军事','economy':'经济',
                'technology':'科技','intel':'通用情报'}
    chosen=defaultdict(list)
    ended=Counter()
    for day,msg in rows:
        if msg.startswith('SIHAI122 OP finished_probe '):
            if pair:=_pair(msg.split(' ',3)[3]):
                ended[day,pair]+=1
        elif result:=re.fullmatch(r'SIHAI282 REPORT ((?:government|diplomacy|military|economy|technology)_[123]|intel_(?:5|10|15)) (.+)',msg):
            if pair:=_pair(result[2]):
                chosen[day,pair].append(result[1])
    if not chosen:
        return
    grouped=Counter(values[0] for key,values in chosen.items() if len(values)==1 and ended[key]==1)
    ignored=sum(map(len,chosen.values()))-sum(grouped.values())
    fields=[]
    for key,n in sorted(grouped.items()):
        area,tier=key.split('_')
        fields.append(categories[area]+(' +' if area=='intel' else ' ')+tier+' ×'+str(n))
    yield ('调查发放选项与结案按同日同向唯一配对 '+str(sum(grouped.values()))+' 次，'
           +('、'.join(fields)+'。' if fields else '')+'无法唯一配对 '+str(ignored)
           +' 条。选项执行后仍需独立核对情报是否有效。')


def _gather_summary(rows, groups):
    c, issues = _gather_changes(rows, groups)
    if c['paired']:
        def ratio(key):
            count = c[key+'_gap']
            return f"{c[key+'_gain']}/{count}" if count else '无待补记录'
        yield (f"收集情报按同向国名和先后顺序配对，{c['paired']} 次结案可比较。"
               f"创建时两项均有效 {c['already']} 次，结案时至少一项由缺报转为有效 {c['any']} 次。"
               f"军力补齐 {ratio('fleet')}，协定补齐 {ratio('terms')}，"
               f"分母各为创建时该项缺报的次数。原有效报告失效分别为 {c['fleet_loss']}、{c['terms_loss']} 次。"
               "只比较两端可见性，其他来源也可能带来新情报。")
    if issues or c['cancelled'] or c['unclosed']:
        other = '，'.join(f'{k} {v}' for k,v in issues.items())
        yield (f"收集情报未计入比较的记录有取消 {c['cancelled']} 次、未见结案 {c['unclosed']} 次"
               + ('，'+other if other else '')+'。')


_PROBE_REASONS = {
    'spacing':'新一轮目标评议间隔尚未结束',
    'unselected':'本期未关注该邻国', 'occupied':'已有任务或当前状态不允许追加防御',
    'protected':'关系或情报条件不符', 'insufficient':'证据不足以追加防御',
    'expired':'警戒未通过复核', 'blocked':'财政或计划条件不符',
    'horizon':'库存未达线，警戒依据无法覆盖下次月检所需的完整 30 天',
    'refresh':'库存达线，警戒依据无法维持到次日重算',
    'ambiguous':'无法确定唯一的警戒对象，未提交预算',
    'rest':'休整中，已记录警戒，未提交预算',
    'rest_horizon':'休整期覆盖剩余军情有效期，未新增警戒',
    'yard':'没有可用船坞', 'priority':'另有优先任务或预算不适用',
}


def _probe_decision(rows, pair, day, review, verdict, handoffs, alerts):
    """Only recognize complete, consecutive branches of sh166_report and .16601."""
    j, reason = review
    actor, peer = pair
    address = actor+' target='+peer
    if (j >= verdict or handoffs > 1 or
            rows[j] != (day, 'SIHAI166 REVIEW '+reason+' country='+address)):
        return ''
    if reason in ('expired','rest','horizon','refresh','ambiguous','blocked','yard','priority','referred'):
        if alerts != 1 or not j or rows[j-1] != (day, 'SIHAI166 ALERT country='+address):
            return ''
    elif alerts:
        return ''
    steps = []
    numbered = False
    for d, msg in rows[j+1:verdict]:
        step, _, recipient = msg.partition(' country=')
        directed = step.startswith(('SIHAI166 HANDOFF ', 'SIHAI170 '))
        if d != day or recipient != (address if directed else actor):
            return ''
        # An idle annual probe may be reused by the first actual plan
        # later that day. Only the native report can verify its slot.
        slot = re.fullmatch(r'SIHAI NATIVE (?:PROBE1|ACTIVATE1) slot=([0-5][0-9]|6[0-4])', step)
        if slot:
            numbered = slot[1] != '00'
            step = 'SIHAI NATIVE PROBE1'
        steps.append(step)
    if reason != 'referred':
        # The isolated observer can interpose a complete set of vetoes.
        if steps:
            if (reason not in ('blocked','priority','yard','insufficient') or steps[-1] != 'SIHAI170 DONE'
                    or (reason == 'yard' and (len(steps) != 2 or not steps[0].startswith('SIHAI170 BLOCK yard_')))
                    or len(steps) < 2 or len(set(steps)) != len(steps)
                    or any(not re.fullmatch(r'SIHAI170 BLOCK [a-z0-9_]+', s)
                           or s.startswith('SIHAI170 BLOCK route_') != (reason == 'priority')
                           or s.startswith('SIHAI170 BLOCK view_') != (reason == 'insufficient')
                           for s in steps[:-1])):
                return ''
        return '' if handoffs else _PROBE_REASONS.get(reason, '')
    if not steps and not handoffs:
        return '已交预算评议，未见同次决定'
    # SAVE or PUSH alone has no target. The named HANDOFF must agree.
    if handoffs != 1 or not steps or steps[0] != 'SIHAI166 MOTIVE response':
        return ''
    # RETRY belongs only to a new SAVE. The observer can verify its
    # material here, while the player profile omits the STOCK sample.
    retry = re.fullmatch(r'SIHAI197 RETRY (alloys|food|minerals)', steps[1]) if len(steps) > 1 else None
    if retry:
        steps.pop(1)
    gap = steps[1:2] == ['SIHAI166 GAP']
    if gap:
        steps.pop(1)
    if (retry or gap) and steps[1:2] != ['SIHAI166 SAVE']:
        return ''
    if len(steps) > 2 and steps[1] == 'SIHAI166 SAVE':
        stock = re.fullmatch(r'SIHAI169 STOCK save (alloys|food|minerals) [1-9]\d* (unavailable|\d+(?:\.\d+)?)', steps[2])
        if stock:
            if retry and stock[1] != retry[1]:
                return ''
            steps.pop(2)
    if steps[1:3] == ['SIHAI166 SAVE','SIHAI166 HANDOFF save']:
        if steps[3:] in ([], ['SIHAI NATIVE PROBE1','SIHAI NATIVE SAVE1','SIHAI NATIVE DEADLINE1']):
            if retry:
                material = {'alloys':'合金', 'food':'食物', 'minerals':'矿物'}[retry[1]]
                return f'已交预算评议，进入储备，采用上次{material}储备不足的经验'
            return '已交预算评议，进入储备'
    if steps[1:3] != ['SIHAI166 PUSH','SIHAI166 HANDOFF push']:
        return ''
    # Native probes are optional diagnostics. They never prove an order.
    tail = steps[3:]
    if tail:
        if tail[:2] != ['SIHAI NATIVE PROBE1','SIHAI NATIVE PUSH1']:
            return ''
        after = tail[2:]
        if after[:1] == ['SIHAI NATIVE PASSIVE1']:
            if 'SIHAI169 HOLD refit_handoff' in after:
                return ''
            after = after[1:]
        # The current script stamps the controller and A/B selection only
        # on a defensive approval. The value is not a country identifier.
        if (len(after) == 3 and after[0] == 'SIHAI NATIVE DEADLINE1'
                and re.fullmatch(r'SIHAI169 PURPOSE response peer=[1256]', after[1])
                and after[2] == 'SIHAI NATIVE AUTHORIZE1'):
            if numbered:
                return '已交预算评议，进入动员，脚本已批准防御评估，原生调用待另核'
            return '已交预算评议，进入动员，无法按编号核对原生样本'
        if after == ['SIHAI NATIVE DEADLINE1','SIHAI169 HOLD ticket']:
            return '已交预算评议，进入动员，未能签发防御许可'
        if after not in (['SIHAI NATIVE DEADLINE1','SIHAI NATIVE AUTHORIZE1'],
                         ['SIHAI NATIVE DEADLINE1','SIHAI169 PURPOSE response','SIHAI NATIVE AUTHORIZE1']):
            if (not after or after[-1] != 'SIHAI NATIVE DEADLINE1' or len(set(after)) != len(after)
                    or any(not re.fullmatch(r'SIHAI169 HOLD [a-z0-9_]+', s) for s in after[:-1])):
                return ''
    return '已交预算评议，进入动员'


def _direct_push_end(rows, day, actor, end):
    """Extend a named PUSH only through its immediately adjacent numbered receipt."""
    def step(index):
        if index >= len(rows) or rows[index][0] != day:
            return ''
        label, _, country = rows[index][1].partition(' country=')
        return label if country == actor else ''

    deadline = end+3 if step(end+2) == 'SIHAI NATIVE PASSIVE1' else end+2
    if (not re.fullmatch(r'SIHAI NATIVE (?:PROBE1|ACTIVATE1) slot=(?:0[1-9]|[1-5][0-9]|6[0-4])', step(end))
            or step(end+1) != 'SIHAI NATIVE PUSH1'
            or step(deadline) != 'SIHAI NATIVE DEADLINE1'):
        return end
    if step(deadline+1) == 'SIHAI169 HOLD ticket':
        stop = deadline+2
    elif (re.fullmatch(r'SIHAI169 PURPOSE response peer=[1256]', step(deadline+1))
          and step(deadline+2) == 'SIHAI NATIVE AUTHORIZE1'):
        stop = deadline+3
    else:
        return end
    # A second adjacent result or sample leaves only the scripted handoff certain.
    if step(stop).startswith(('SIHAI NATIVE PROBE1', 'SIHAI NATIVE ACTIVATE1', 'SIHAI NATIVE PUSH1',
                              'SIHAI NATIVE PASSIVE1', 'SIHAI NATIVE DEADLINE1', 'SIHAI NATIVE AUTHORIZE1',
                              'SIHAI169 PURPOSE ', 'SIHAI169 HOLD ')):
        return end
    return stop


def _contest(rows, pair, day, review, alerts):
    """One same-peer clue immediately before the alert and review."""
    address = ' country='+pair[0]+' target='+pair[1]
    return (alerts == 1 and review >= 2
            and rows[review-2] == (day, 'SIHAI166 CLUE contest'+address)
            and rows[review-1] == (day, 'SIHAI166 ALERT'+address))


def _named_releases(rows):
    """Follow a directed SAVE only through the same country's dated alert.

    An unlabelled PUSH may belong to a different plan. The script emits
    FOLLOW immediately after PUSH only for one live defence target.
    The caller separately verifies the review that originated the SAVE.
    """
    active, candidates = {}, {}
    reuse = set()
    counts = Counter()
    for i, (day, msg) in enumerate(rows):
        if i and day < rows[i-1][0]:
            return {}
        if msg.startswith(('SIHAI START ', 'SIHAI NATIVE RESUME ')):
            active.clear()
            reuse.clear()
        if not msg.startswith(('SIHAI166 ', 'SIHAI204 ')):
            continue
        action, _, address = msg.partition(' country=')
        actor, _, peer = address.partition(' target=')
        if action in ('SIHAI166 SAVE', 'SIHAI166 HANDOFF save', 'SIHAI166 PUSH', 'SIHAI166 FOLLOW push'):
            counts[day, actor, action] += 1
        if action == 'SIHAI166 REUSE':
            reuse.add((day, actor, peer))
        if action == 'SIHAI166 HANDOFF save':
            # The day-two check can reuse a day-one reading with only
            # 239 days left. Don't silently grant the missing day back.
            span = 239 if (day, actor, peer) in reuse else 240
            active[actor] = i, peer, day, day + span
            continue
        if actor not in active:
            continue
        start, target, confirmed, expiry = active[actor]
        opened = rows[start][0]
        # Neither a monthly assessment nor an additional military report
        # may grant a new 360-day savings period.
        if day-opened >= 360 or day >= expiry:
            active.pop(actor)
        elif action == 'SIHAI204 CONFIRM response':
            # A confirmation requires fewer than 240 days remaining.
            # Another confirmation that same day is inconsistent.
            if peer == target and day > confirmed:
                active[actor] = start, target, day, day + 240
            else:
                active.pop(actor)
        elif action == 'SIHAI166 PUSH':
            active.pop(actor)
            if (address == actor and i+1 < len(rows) and rows[i+1] == (
                    day, f'SIHAI166 FOLLOW push country={actor} target={target}')):
                candidates[start] = actor, opened, confirmed, day
        elif action.startswith(('SIHAI166 STOP ', 'SIHAI166 MOTIVE ', 'SIHAI166 ANNUAL ',
                                'SIHAI166 HANDOFF ', 'SIHAI166 FOLLOW ')) or action in (
                'SIHAI166 SAVE', 'SIHAI166 END', 'SIHAI166 CLEAR', 'SIHAI166 ALERT',
                'SIHAI166 WATCH', 'SIHAI166 RENEW', 'SIHAI166 REOPEN', 'SIHAI166 REBIND',
                'SIHAI166 RETURN'):
            active.pop(actor)
    notes = {}
    for start, (actor, opened, confirmed, released) in candidates.items():
        if (counts[opened, actor, 'SIHAI166 SAVE'] != 1
                or counts[opened, actor, 'SIHAI166 HANDOFF save'] != 1
                or counts[released, actor, 'SIHAI166 PUSH'] != 1
                or counts[released, actor, 'SIHAI166 FOLLOW push'] != 1):
            continue
        timing = '当天' if released == opened else f'{released-opened} 天后'
        reread = '，期间再次确认同一目标的威胁' if confirmed > opened else ''
        notes[start] = reread+f'。{timing}对该邻国的储备转为防御动员，尚不能证明造舰下单'
    return notes


def probe_followups(rows, sight_notes=None):
    """Index by opening row, only for one unambiguous run through the day-two review."""
    probes, reviews = defaultdict(list), defaultdict(list)
    first_bid, pauses = defaultdict(dict), defaultdict(list)
    ambiguous = set()
    handoffs, alerts, reused = defaultdict(list), Counter(), defaultdict(list)
    sights = defaultdict(list)
    selections = defaultdict(list)
    comparisons = defaultdict(list)
    for i, (day,msg) in enumerate(rows):
        if msg.startswith('SIHAI120 PROBE '):
            phase, _, names = msg[len('SIHAI120 PROBE '):].partition(' ')
            pair = tuple(n.strip() for n in names.split(' / '))
            if ' / '.join(pair) != names:
                ambiguous.add(pair)
            probes[pair].append(((day,i),phase))
        elif msg.startswith('SIHAI205 '):
            m = re.fullmatch(r'SIHAI205 (COMPARE|TREND|QUIET) country=([^=]+) target=([^=]+)', msg)
            if m:
                bucket = sights if m[1] == 'QUIET' else comparisons
                bucket[(m[2], m[3]), day].append((i, m[1]))
        elif msg.startswith(('SIHAI166 BID ', 'SIHAI166 DRY ')):
            m = re.fullmatch(r'SIHAI166 (BID security|BID inquiry|DRY) country=([^=]+) target=([^=]+)', msg)
            if m:
                key = ((m[2], m[3]), day)
                if m[1] == 'DRY':
                    pauses[key].append(i)
                else:
                    first_bid[key].setdefault(m[1], i)
        elif msg.startswith('SIHAI166 '):
            m = re.fullmatch(r'SIHAI166 (REVIEW \w+|HANDOFF \w+|ALERT|REUSE|RETURN|REBIND|SIGHT|ESCALATE) country=([^=]+) target=([^=]+)', msg)
            if m:
                key = ((m[2].strip(),m[3].strip()),day)
                if m[1].startswith('REVIEW '):
                    reviews[key].append((i,m[1].split()[1]))
                elif m[1] == 'ALERT':
                    alerts[key] += 1
                elif m[1] == 'REUSE':
                    reused[key].append(i)
                elif m[1] in ('RETURN', 'REBIND'):
                    selections[key].append((i, m[1]))
                elif m[1] in ('SIGHT', 'ESCALATE'):
                    sights[key].append((i, m[1]))
                else:
                    handoffs[key].append(i)
    releases = _named_releases(rows)
    # A direct reading has no SIHAI120 terminal marker. Only a named
    # immediate PUSH can carry a receipt beyond its own HANDOFF.
    if sight_notes is not None:
        for key, starts in sights.items():
            (actor, peer), day = key
            if actor == peer or any(not s or s in ('不明帝国','Unknown Empire','<gone>') or
                                    re.search(r'[\[\]=\x00-\x1f]', s) for s in (actor, peer)):
                sight_notes.append('可见军力复议对象不明，未配对。')
                continue
            note = ''
            first, kind = starts[0]
            label = {'SIGHT':'可见军力复议', 'ESCALATE':'原有关注转为威胁复议',
                     'QUIET':'原有关注下的军力复查'}[kind]
            prefix = 'SIHAI205' if kind == 'QUIET' else 'SIHAI166'
            if len(starts) != 1:
                label = '同日多次军力复议'
            if (len(starts) == len(reviews[key]) == 1 and not selections[key] and not reused[key]
                    and rows[first][1] == f'{prefix} {kind} country={actor} target={peer}'):
                j, reason = reviews[key][0]
                contest = _contest(rows, (actor, peer), day, j, alerts[key])
                if (j == first+1+alerts[key]+int(contest)
                        and (kind != 'QUIET' or (reason == 'insufficient' and not alerts[key]))):
                    end = handoffs[key][0]+1 if reason == 'referred' and handoffs[key] else j+1
                    if (kind in ('SIGHT', 'ESCALATE') and reason == 'referred' and len(handoffs[key]) == 1
                            and rows[end-1] == (day, f'SIHAI166 HANDOFF push country={actor} target={peer}')):
                        end = _direct_push_end(rows, day, actor, end)
                    note = _probe_decision(rows, (actor, peer), day, (j, reason), end,
                                           len(handoffs[key]), alerts[key])
                    source = comparisons.get(key, [])
                    if (note and kind in ('ESCALATE', 'QUIET') and len(source) == 1
                            and source[0][1] == 'TREND' and source[0][0] < first
                            and not any(t[0] == day for t, _ in probes.get(key[0], ()))):
                        label = ('第 241 天重新比较后，同日转为威胁复议' if kind == 'ESCALATE'
                                 else '第 241 天重新比较后，同日复议')
                    if note and handoffs[key]:
                        note += releases.get(handoffs[key][0], '')
                    if contest and note:
                        note = '军国帝国在舰力相当时因领土争端警戒，'+note
            sight_notes.append(f'{actor} → {peer}　{_date(day)} {label}，'+(note or '记录缺失或有歧义，未配对'))
    out = {}
    for pair, events in probes.items():
        if (pair in ambiguous or len(pair) != 2 or pair[0] == pair[1] or
                any(not s or s in ('不明帝国','Unknown Empire','<gone>') or
                    re.search(r'[\[\]=\x00-\x1f]', s) for s in pair)):
            continue
        runs = {start:end for start,end,phase in _lifetimes(events, {'opened'}, {'finished','cancelled'}, Counter())
                if phase == 'finished'}
        counts = Counter((t[0],p if p in ('opened','finished','cancelled') else 'review') for t,p in events)
        # Another start during the two-day delay also breaks the association.
        for (start,_),(end,_),((day,i),result) in zip(events,events[1:],events[2:]):
            if (runs.get(start) != end or day != end[0]+2 or result not in REVIEWS
                    or counts[start[0],'opened'] != 1 or counts[end[0],'finished'] != 1
                    or counts[day,'review'] != 1):
                continue
            # Only the creation effect consumes the question. An operation
            # on the same day alone cannot identify a scored WATCH.
            address = ' country='+pair[0]+' target='+pair[1]
            consumed = rows[start[1]+1] == (start[0], 'SIHAI166 INQUIRY'+address)
            if consumed:
                before = {k for k,pos in first_bid.get((pair, start[0]), {}).items() if pos < start[1]}
                if before:
                    label = ('两档' if len(before) > 1 else '安全 ×4' if 'BID security' in before else '调查 ×2.5')
                    out[start[1]] = '。启动当天稍早读到同一目标的'+label+'权重，未证明因果'
                if result == 'unknown' and pauses.get((pair,day)) == [i+1]:
                    out[start[1]] = out.get(start[1], '')+'。复查后新增 540 天舰力调查暂停'
            if (result not in ('defend','hold','recent') or len(reviews[pair,day]) != 1
                    or (pair,day) in sights):
                continue
            review = reviews[pair,day][0]
            contest = _contest(rows, pair, day, review[0], alerts[pair,day])
            origin = review[0]-1-alerts[pair,day]-int(contest)
            if (origin >= 0 and rows[origin][0] == day and
                    rows[origin][1].startswith(('SIHAI166 SIGHT', 'SIHAI166 ESCALATE', 'SIHAI205 QUIET'))):
                # Even a damaged or contradictory address prevents attribution.
                continue
            late = selections[pair,day]
            selection = ''
            if late:
                pos, kind = late[0]
                if (len(late) != 1 or alerts[pair,day] != 1 or pos != origin or
                        not consumed or
                        rows[pos] != (day, 'SIHAI166 '+kind+address)):
                    continue
                selection = ('原关注结束后按新证据复议，' if kind == 'RETURN' else
                             '原关注仍有效，原选择将在 30 天内到期，按核实报告重新选定该邻国，')
            source = comparisons.get((pair,day), [])
            if result == 'recent':
                # Only the exact REUSE [RETURN or REBIND] [CLUE] [ALERT] REVIEW sequence can credit
                # the review. Earlier recent readings can have no handoff.
                slot = origin - len(late)
                if (source or slot < 0 or alerts[pair,day] > 1 or reused[pair,day] != [slot] or
                        rows[slot] != (day, 'SIHAI166 REUSE country='+pair[0]+' target='+pair[1])):
                    continue
            elif reused[pair,day]:
                continue
            elif source and (len(source) != 1 or source[0][1] != 'COMPARE'
                             or not end[1] < source[0][0] <= origin-len(late)):
                continue
            note = _probe_decision(rows, pair, day, review, i, len(handoffs[pair,day]), alerts[pair,day])
            if note:
                if handoffs[pair,day]:
                    note += releases.get(handoffs[pair,day][0], '')
                link = '。复查沿用结案后已有的判断，情报来源未定，' if result == 'recent' else '。同次复查显示，'
                if source:
                    link = '。结案第 2 天用当时可见军情重查较早判断，情报来源未定，'
                if contest:
                    link += '军国帝国在舰力相当时因领土争端警戒，'
                out[start[1]] = out.get(start[1], '')+link+selection+note
    return out


def _creation_receipt(rows, start):
    """Only cross optional stamps inside the same operation92 creation effect."""
    day, i = start
    parts = rows[i][1].split(' ', 3)
    if len(parts) != 4 or parts[3].count(' / ') != 1:
        return None, None
    opening, names = ' '.join(parts[:3]), parts[3]
    actor, peer = names.split(' / ')
    gap = 'SIHAI92 GAP recorded '+actor
    terms = 'SIHAI130 TERMS opened '+names
    partner = 'SIHAI103 START terms '+names
    optional = {
        'SIHAI120 PROBE opened': ('SIHAI166 INQUIRY country='+actor+' target='+peer, gap, terms, partner, gap),
        'SIHAI130 TERMS opened': (partner, gap),
        'SIHAI103 START terms': (),
    }
    j = i+1
    seen = set()
    if opening not in optional:
        return None, None
    for stamp in optional[opening]:
        if j < len(rows) and rows[j] == (day, stamp):
            if stamp in seen or (stamp == gap and partner in seen):
                return None, None
            seen.add(stamp)
            j += 1
    for phase in ('nominated', 'partner', 'outside', 'pair_only'):
        if j < len(rows) and rows[j] == (day, f'SIHAI92 CREATE {phase} {names}'):
            return (day, j), phase
    return None, None


def _independent_terms(data, last, issues):
    """Separate engine scoring from paid independent treaty investigations."""
    for t,reason in data['SIHAI211 EXCLUDE']:
        yield f'{_date(t[0])} 调查已创建，未获独立调查加权资格，首项未过条件为{_EXCLUSIONS.get(reason, "未知")}（创建时快照）'
    reads = {t[0] for t,p in data['SIHAI211 BID'] if p == 'claim'}
    if reads:
        yield f'宣称对象的协定调查有 {len(reads)} 个评分日，不代表发起'
    events = data['SIHAI211 TERMS']
    creates = {t for t,p in data['SIHAI92 CREATE'] if p == 'outside'}
    scheduled = Counter(t[0] for t,p in events if p == 'scheduled')
    reviews = data['SIHAI130 TERMS']
    for start,end,phase in _lifetimes(events, {'opened'}, {'scheduled','skipped','cancelled'}, issues):
        day, i = start
        text = f'{_date(day)} 独立协定调查'
        if (day,i-1) not in creates:
            issues['独立协定调查缺紧邻的同对创建记录'] += 1
            yield text+'，创建记录不完整'
            continue
        if not end:
            yield text+'，未见结束记录'
            continue
        text += '，'+_date(end[0])
        if phase != 'scheduled':
            yield text+(' 已取消' if phase == 'cancelled' else ' 未排复查')
            continue
        if scheduled[end[0]] != 1 or end[0]-day >= 1800:
            issues['独立协定调查时限或归属不明'] += 1
            yield text+' 已排复查，未归因'
            continue
        line = text+' 已排复查'+_review(reviews,end,1,last,issues,treaties=True)
        # The effect checks the specific debt immediately before consumption.
        # A fresh report alone does not prove that there was anything to clear.
        due = end[0]+1
        receipts = [i for (d,i),p in reviews if d==due and p in REVIEWS]
        cleared = [i for (d,i),p in data['SIHAI280 DEBT'] if d==due and p=='cleared']
        if len(receipts)==len(cleared)==1 and receipts[0]==cleared[0]+1 and ((due,receipts[0]),'current') in reviews:
            line += '，解除对该国上次协定调查未匹配的记录'
        yield line


def _inquiries(data, last, issues, rows, followups):
    yield from _independent_terms(data, last, issues)
    probes = data['SIHAI120 PROBE']
    due = Counter(t[0]+2 for t,p in probes if p == 'finished')
    for stamp,p in probes:
        if p in REVIEWS and not due[stamp[0]]:
            yield f'{_date(stamp[0])} 军情复查{REVIEWS[p]}，未见两天前的同对结案'
    for start,finish,phase in _lifetimes(probes, {'opened'}, {'finished','cancelled'}, issues):
        _, receipt = _creation_receipt(rows, start)
        source = {'nominated':'提名匹配', 'partner':'伙伴匹配', 'outside':'提名外', 'pair_only':'仅对象吻合'}
        route = source.get(receipt, '来源未明')
        text = f'{_date(start[0])} 军情调查（{route}）'
        # The in-game receipt is adjacent to the opening, on this operation.
        # This says the same peer was being watched, not why the engine chose it.
        day, i = start
        pair = rows[i][1].split(' ', 3)[3].replace(' / ', ' target=', 1)
        if i+1 < len(rows) and rows[i+1] == (day, 'SIHAI166 INQUIRY country='+pair):
            text += '，与缺报关注对象一致'
        snapshot = _probe_snapshot(rows, start, 'created')
        if snapshot:
            text += '，创建时'+snapshot
        if not finish:
            yield text+'，未见结束，时限未知'
        elif phase == 'cancelled':
            yield text+f'，{_date(finish[0])} 已取消'
        else:
            snapshot = _probe_snapshot(rows, finish, 'finished')
            later = _review(probes,finish,2,last,issues) if due[finish[0]+2] == 1 else '，同日多次结案，未分配复查'
            yield text+f'，{_date(finish[0])} 结案'+snapshot+later+followups.get(i,'')

    # TERMS has its own opening and ordinary cancellation, but the only
    # named successful terminal callback is shared by six operation types.
    # Require the same-day CREATE and a unique matched lifetime as well.
    creates = [(t,p) for t,p in data['SIHAI92 CREATE'] if p in ('nominated','partner')]
    matched = sorted(creates+data['SIHAI117 RESULT'])
    windows = list(_lifetimes(matched, {'nominated','partner'}, {'finished','cancelled'}, issues))
    yield from _partner_bids(data, windows, last, issues)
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
            candidate, receipt = _creation_receipt(rows, t)
            if receipt != kind:
                issues['协定开始与创建无法唯一对应'] += 1
                yield text+'，缺少唯一创建记录'
                continue
            life = [(end,p) for s,end,p in windows if s == candidate]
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
                    yield text+f'，{_date(end[0])} 同对结案'+_review(
                        data[reviews],end,1,last,issues,treaties=kind == 'nominated')
        possible = {t[0]+1 for t,p in data['SIHAI117 RESULT'] if p == 'finished'}
        possible.update(t[0]+1 for t,p in data['SIHAI146 END'] if p == 'terms_finished')
        if kind == 'nominated':
            possible.update(t[0]+1 for t,p in data['SIHAI211 TERMS'] if p == 'scheduled')
        for stamp,p in data[reviews]:
            if p in REVIEWS and stamp[0] not in possible:
                yield f'{_date(stamp[0])} {label}复查{REVIEWS[p]}，未见前一天的同对结案'


def _border_and_sources(rows):
    """Keep voluntary caution, unresolved questions and a real hiring start separate."""
    reasons = {'existing':'已有核查', 'verify_xenophobe':'排外暂缓',
               'verify_council':'影子内阁暂缓', 'verify_military_command':'军事统治暂缓',
               'inquire':'普通核查', 'unanswered':'上次仍缺报，本次跳过'}
    topics = {'fleet':'军情仍缺', 'terms':'协定仍缺', 'opened':'招募已启动',
              'finished':'招募结案', 'staffed':'结案时已有线人', 'cancelled':'招募取消',
              'available':'后续行动时有线人', 'empty':'后续行动时无线人',
              'relevant':'专长与未解问题相符', 'gather':'后续为调查', 'other':'后续为其他行动'}
    referrals = {'offered_fleet':'连续缺军情转介招募', 'offered_treaties':'连续缺协定转介招募'}
    traces = defaultdict(Counter)
    reads = set()
    for day, message in rows:
        if hit := re.fullmatch(r'SIHAI282 FUND (min(?:4[5-9]|5[0-7])|policy) (.+?) / (.+)',message):
            kind,actor,target = hit.groups()
            if _pair(actor+' / '+target)==(actor,target):
                reads.add((actor,target,day,kind))
            continue
        if hit := re.fullmatch(r'SIHAI282 SWITCH (fleet|terms) (.+?) / (.+)',message):
            kind, actor, target = hit.groups()
            if _pair(actor+' / '+target)==(actor,target):
                traces[actor,target]['转介改查'+('舰力' if kind=='fleet' else '协定')] += 1
            continue
        if not message.startswith(('SIHAI222 ', 'SIHAI223 ', 'SIHAI262 SOURCE ')):
            continue
        border = re.fullmatch(r'SIHAI22[23] BORDER (\w+) country=(.+?) target=(.+)', message)
        hiring = re.fullmatch(r'SIHAI22[23] (?:HIRE|SOURCE|NEXT) (\w+) (.+?) / (.+)', message)
        referral = re.fullmatch(r'SIHAI262 SOURCE (\w+) (.+?) / (.+)', message)
        if not (border or hiring or referral):
            continue
        kind, actor, target = (border or hiring or referral).groups()
        label = (reasons if border else referrals if referral else topics).get(kind)
        if (not label or actor == target or any(
                not n.strip() or n!=n.strip() or n in ('不明帝国','Unknown Empire','<gone>') or ' / ' in n or re.search(r'[\[\]=\x00-\x1f]', n)
                for n in (actor, target))):
            continue
        traces[actor,target][label] += 1
    for actor,target,_,kind in sorted(reads):
        label = '读到招募加权' if kind=='policy' else '读到招募预算下限'+kind[3:]
        traces[actor,target][label] += 1
    if not traces:
        return []
    out = ['边境核查和招募按方向、显示国名分列。暂缓只涉及新的自愿通行承诺。'
           '同次调查可缺两项情报。已启动不代表招到线人，也不能证明加权决定了选择。']
    if reads:
        out.append('招募预算下限与行动加权按同向同日同项去重。预算下限是申请额，不能证明已拨款或付款。')
    if any(name in counts for counts in traces.values() for name in referrals.values()):
        out.append('转介按缺报议题计数，同一网络可有两项。未将转介计为启动、付款或获取情报。')
    if any(msg.startswith('SIHAI223 HIRE ') for _, msg in rows):
        out.append('结案、后来拥有线人及下一次行动分别统计。未确认线人的来源或其具体贡献。')
    for (actor,target), counts in traces.items():
        out.append(actor+' → '+target+'　'+'，'.join(f'{key} {value}' for key,value in counts.items()))
    return out


def report(rows, bid_days=None) -> list[str]:
    """Developer diagnostics for already filtered, chronological game-day messages."""
    if not rows:
        return []
    groups = defaultdict(lambda: defaultdict(list))
    created = defaultdict(list)
    issues, unnamed = Counter(), Counter()
    blocked, gaps = Counter(), Counter()
    levels = {'target':'无目标','leader':'有目标但无领袖','level':'有领袖但等级不足 10',
              'power':'等级够但可用谍报能力不足 10','changed':'复核时条件已变化'}
    tags = {'SIHAI122 OP', 'SIHAI282 OPEN', 'SIHAI282 CHECK', 'SIHAI268 READ', 'SIHAI257 READ', 'SIHAI257 OPEN', 'SIHAI117 BID', 'SIHAI117 REVIEW', 'SIHAI117 RESULT', 'SIHAI92 CREATE', 'SIHAI92 GAP', 'SIHAI120 PROBE',
            'SIHAI158 POST','SIHAI158 POSTCHECK','SIHAI158 NETWORK','SIHAI218 VERIFY',
            'SIHAI130 TERMS', 'SIHAI103 START', 'SIHAI103 TERMS', 'SIHAI211 BID', 'SIHAI211 TERMS', 'SIHAI211 EXCLUDE', 'SIHAI280 DEBT',
            'SIHAI146 ASSET', 'SIHAI146 TRY', 'SIHAI146 VERIFIED', 'SIHAI146 END'}
    for i,(day,msg) in enumerate(rows):
        if i and day < rows[i-1][0]:
            return ['游戏日期发生倒退，已停止配对调查记录，避免混入其他时间线。']
        parts = msg.split(' ',3)
        if len(parts) < 3:
            continue
        key,phase = ' '.join(parts[:2]),parts[2]
        if key == 'SIHAI122 OP' and phase not in ('finished_probe','cancelled_probe') and (
                not phase.startswith('created_') or phase=='created_unresolved'):
            continue
        if key == 'SIHAI128 BLOCK':
            blocked[phase] += 1
        if key == 'SIHAI217 NETWORK' and phase in levels and i and rows[i-1][0] == day:
            # Incomplete logs, mixed countries or intervening records do
            # not explain a specific denial, even on the same game date.
            who = msg.partition(' country=')[2]
            if who and rows[i-1][1] == 'SIHAI128 BLOCK no_ready_network '+who:
                gaps[phase] += 1
        if key == 'SIHAI101 VERIFY' and len(parts) == 4:
            if phase == 'posted':
                phase,_,parts[3] = parts[3].partition(' ')
                if phase not in ('ready','blocked'):
                    continue
            elif phase != 'superseded':
                continue
            key = 'SIHAI117 REVIEW'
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
        elif (len(pair)!=2 or pair[0]==pair[1] or
              any(n in ('不明帝国','Unknown Empire','<gone>') or re.search(r'[\[\]=\x00-\x1f]', n) for n in pair)):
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
    output = []
    followups = probe_followups(rows, output)
    if output:
        output.insert(0, '本国可见军力触发的复议单列，不代表谍报结案或已下单。')
    if blocked['no_network'] or blocked['no_ready_network']:
        unavailable = blocked['no_ready_network']
        detail = [f'{label} {gaps[k]}' for k,label in levels.items() if gaps[k]]
        if unavailable > sum(gaps.values()):
            detail.append(f'无配对明细 {unavailable-sum(gaps.values())}')
        output.append(f"谍报筛选中无己方网络 {blocked['no_network']} 次，有网络但未就绪 {unavailable} 次。"
                      + ('，'.join(detail)+'。' if detail else '')+'按检查次数统计，同一次只记首个不满足的条件。')
    output.extend(_gather_summary(rows, groups))
    output.extend(_reports(rows))
    for pair,data in groups.items():
        title = ' → '.join(pair)+'　'
        bids = _bids(pair,data,created,last,issues,days)
        if bids:
            output.append(title+title_days+'，'+bids)
        output.extend(title+line for line in _inquiry_handoff(data,last,issues,days))
        for kind,menu in (('repeat','通用'),('special_repeat','特殊')):
            repeat={t[0] for t,k in data['SIHAI268 READ'] if k==kind}
            if repeat:
                output.append(title+f'{menu}菜单读到重复降权 {len(repeat)} 天。按日期去重，不能据此确认节省了经费。')
        hostile = _bids(pair,data,created,last,issues,days,'hostile')
        if hostile:
            output.append(title+'只含敌对行动，提名后 120 天内，'+hostile)
        output.extend(title+line for line in _appointments(data,last,issues))
        output.extend(title+line for line in _dispatch(data,issues))
        output.extend(title+line for line in _inquiries(data,last,issues,rows,followups))
    for heading,counts in [('未署名线人记录，不能归到某国',unnamed), ('未能对应的记录',issues)]:
        if counts:
            output.append(heading+'　'+'，'.join(f'{k} {v}' for k,v in counts.items()))
    if output:
        if followups:
            output.insert(0,'同次复查只列连续且能核对双方的记录。储备和动员是预算决定，不能据此确认下单。')
        if any(p=='planned300' for data in groups.values() for _,p in data['SIHAI158 POST']):
            output.insert(0,'派驻偏好持续 145 天。第 240、299 天仍核对原对象。符合预算条件不证明拨款或行动。')
        if any(p in ('post','staffed') for data in groups.values() for _,p in data['SIHAI117 BID']):
            output.insert(0,'伙伴调查按派驻申请后 300 天、已有驻员提名后 120 天查找。第 150 天未见驻员不能证明先前从未派出。')
        if bid_days == 240 and any(p=='operation' for data in groups.values() for _,p in data['SIHAI117 BID']):
            output.insert(0,'按普通提名最长 240 天查找。收集情报可保持 240 天，另外五类的专项偏好只保持 120 天。')
        output.insert(0,'按行动国 → 目标国核对。同名同日只作关联。军力和协定指当时的情报有效性。结案不证明取得情报，复查也可能反映其他来源。')
    return output + _border_and_sources(rows)
