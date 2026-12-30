"""Neighbour-only, reciprocal observations. Neither radar coverage nor map ownership is logged."""
from collections import Counter, defaultdict
import re
if __package__:
    from .evidence_coverage import _pair
else:
    from evidence_coverage import _pair


_TICKET = r'([1-9]\d\d [1-9]\d\d [1-9]\d\d [1-9]\d\d)'
_VOTE = re.compile(r'SIHAI(71 PROPOSAL|39 ADVICE \w+|44 PROJECT \w+|72 HEARING \w+|'
                   r'44 (?:STEP|ENACT|SELECT) \w+|147 WINDOW last_short) '+_TICKET)
_AXIS = re.compile(r'SIHAI230 AXIS ([0-4]) ([0-4]) ([0-4]) (-?\d+) (-?\d+) / (.+)')
_POST = re.compile(r'SIHAI230 POST (open|check|last|review|close) (\w+) '+_TICKET)
_BID = re.compile(r'SIHAI230 BID '+_TICKET+r' (-?\d+) / (.+?) / (.+)')
_READ = re.compile(r'SIHAI230 (VISIT|READ) (advance|caution) '+_TICKET+r' / (.+)')
_BUILT = re.compile(r'SIHAI230 BUILT '+_TICKET+r' / (.+?) / (.+)')
_SELECT = re.compile(r'SIHAI232 SELECT '+_TICKET+r' / (.+?) / (.+)')
# The 4.6.2 script log joins a macro argument to the previous word and
# leaves a trailing dollar sign. Accept both encodings with the full payload.
_FRONT = re.compile(r'SIHAI229 FRONT(?: (claim|post)|(claim|post)\$) (-?\d+) (-?\d+) / (.+)')


_FULFILLED = re.compile(r'SIHAI264 POST fulfilled '+_TICKET+r' / (.+?) / (.+)')


def completed_waits(rows):
    """Map new release markers to uniquely witnessed completions, never infer from timing."""
    outcomes = {}
    records = defaultdict(lambda: defaultdict(list))
    receipts = defaultdict(list)
    sites = Counter()
    if not any(text.startswith('SIHAI264 POST fulfilled ') for _,text in rows):
        return outcomes
    for i,(day,text) in enumerate(rows):
        if text.startswith('SIHAI239 POST '):
            receipts[day,text.removeprefix('SIHAI239 POST ')].append(i)
        elif claim := _FULFILLED.fullmatch(text):
            key,actor,star = claim.groups()
            records[key]['release'].append((i,day,actor+' / '+star))
            outcomes[key] = None
        elif action := _BUILT.fullmatch(text) or _SELECT.fullmatch(text):
            key,actor,star = action.groups()
            field = 'built' if action.re is _BUILT else 'selected'
            records[key][field].append((i,day,actor+' / '+star))
            if field=='built':
                sites[day,actor+' / '+star]+=1
        elif vote := _VOTE.fullmatch(text):
            records[vote[2]][vote[1]].append(i)
        elif closing := _POST.fullmatch(text):
            if closing[1]=='close' and closing[2]=='expired':
                records[closing[3]]['expired'].append(i)
    for key in outcomes:
        seq = records[key]
        order = ('71 PROPOSAL','39 ADVICE edge','44 PROJECT post','selected','44 STEP annual',
                 '44 STEP input_wait','built','release')
        if any(len(seq[k])!=1 for k in order) or seq['expired']:
            continue
        selected,when,subject = seq['selected'][0]
        i,day,site = seq['built'][0]
        proposal,advice,post = (seq[k][0] for k in order[:3])
        annual,waiting = (seq[k][0] for k in order[4:6])
        if not (proposal < advice < post < selected < annual < waiting < i
                and when<=rows[waiting][0]<=day<rows[waiting][0]+280 and subject==site
                and _pair(site) and sites[day,site]==1 and seq['release']==[(i+1,day,site)]):
            continue
        seen = receipts[day,site]
        if len(seen)!=1 or seen[0]<=i+1:
            continue
        if any(seq[k] for k in ('44 STEP input_final','44 STEP input_ready','44 STEP reopened',
                                '44 STEP submitted','44 STEP input_lapsed')):
            continue
        if any(j<i for k in ('44 STEP withdrawn','44 STEP direction_ended') for j in seq[k]):
            continue
        outcomes[key] = i
    return outcomes


def frontier(rows):
    """Only correlate one campaign, one unique ballot, one actor and surveyed site."""
    records = defaultdict(lambda: defaultdict(list))
    reasons = defaultdict(set)
    stats = Counter()
    bound = any(line in ('SIHAI COLLECTION 1.1.0 RC38', 'SIHAI COLLECTION 1.1.0 RC39', 'SIHAI COLLECTION 1.1.0 RC40', 'SIHAI COLLECTION 1.1.0 RC41', 'SIHAI COLLECTION 1.1.0 RC42', 'SIHAI COLLECTION 1.1.0 RC43') for _,line in rows)
    for i,(day,line) in enumerate(rows):
        if not line.startswith(('SIHAI230 ', 'SIHAI232 SELECT ', 'SIHAI71 ', 'SIHAI44 ', 'SIHAI39 ', 'SIHAI72 ', 'SIHAI147 ')):
            continue
        if v := _VOTE.fullmatch(line):
            records[v[2]][v[1]].append((i,day))
        elif q := _AXIS.fullmatch(line):
            if any(abs(int(delta))>1000 for delta in q.group(4,5)):
                stats['invalid'] += 1
                continue
            stats['axis'] += 1
            stats['margin'] += q[4] != q[5]
            stats['direction'] += q[1] != q[3]
            stats['identity'] += q[2] != q[3]
        elif f := _POST.fullmatch(line):
            reasons[f[3]].add(f[2])
        elif b := _BID.fullmatch(line):
            records[b[1]]['bid'].append((i,day,int(b[2]),b[3],b[4]))
        elif m := _READ.fullmatch(line):
            records[m[3]][m[1].lower()].append((i,day,m[2],m[4]))
        elif c := _BUILT.fullmatch(line):
            records[c[1]]['built'].append((i,day,c[2],c[3]))
        elif c := _SELECT.fullmatch(line):
            records[c[1]]['selected'].append((i,day,c[2],c[3]))
        elif line.startswith(('SIHAI230 ','SIHAI232 SELECT ')):
            stats['invalid'] += 1
    causes = Counter()
    for key,seq in records.items():
        if not seq.get('44 PROJECT post'):
            if any(seq.get(k) for k in ('bid','selected','read','visit','built')):
                stats['unbound'] += 1
            continue
        start = ['71 PROPOSAL','39 ADVICE edge','44 PROJECT post']
        if (any(len(seq[tag])!=1 for tag in start)
                or any(sum(len(xs) for tag,xs in seq.items() if tag.startswith(prefix))!=1
                       for prefix in ('39 ADVICE ', '44 PROJECT '))
                or not seq[start[0]][0][0] < seq[start[1]][0][0] < seq[start[2]][0][0]
                or seq[start[0]][0][1]!=seq[start[2]][0][1]):
            stats['unbound'] += 1
            continue
        pos,day = seq[start[2]][0]
        stats['total'] += 1
        for tag in ('72 HEARING permitted','44 SELECT edge','44 STEP prerequisites','44 STEP input_wait',
                    '147 WINDOW last_short','44 STEP submitted','44 ENACT site'):
            stats[tag] += len(seq[tag])==1 and pos<seq[tag][0][0] and 0<=seq[tag][0][1]-day<359
        causes.update(reasons[key])
        if len(seq['bid'])!=1:
            stats['unbound'] += any(seq[k] for k in ('bid','selected','read','visit','built'))
            continue
        rank,dt,score,actor,star=seq['bid'][0]
        if (not seq[start[1]][0][0]<rank<pos or dt!=day or score%250 or abs(score)>1000 or
                any(not name.strip() or ' / ' in name or '[' in name for name in (actor,star))):
            stats['unbound'] += 1
            continue
        stance='advance' if score>0 else 'caution' if score<0 else 'neutral'
        stats['bid'] += 1
        stats[stance] += 1
        if bound:
            selected = seq['selected']
            if not selected:
                stats['missing_selection'] += 1
                stats['unbound'] += bool(seq['read'] or seq['built'])
                continue
            pick, when, name, target = selected[0]
            if (len(selected) != 1 or pick <= pos or not 0 <= when-day < 90
                    or (name,target) != (actor,star)):
                stats['unbound'] += 1
                continue
            stats['selected'] += 1
            pos = pick
        def matching(kind):
            hits = [j for j,t,mode,who in seq[kind] if who==actor and mode==stance and j>pos and 0<=t-day<90]
            stats['mismatch'] += len(seq[kind])-len(hits)
            stats[kind] += bool(hits)
            return hits
        visits,reads = matching('visit'),matching('read')
        stats['gated'] += bool(visits and not reads)
        if not seq['built']:
            continue
        if len(seq['built'])!=1:
            stats['unbound'] += 1
            continue
        j,t,who,site=seq['built'][0]
        if j<=pos or not 0<=t-day<359 or (actor,star)!=(who,site):
            stats['unbound'] += 1
            continue
        stats['built'] += 1
        stats['chain'] += bool(reads and min(reads)<j)
        approvals = seq['44 ENACT site']
        if len(approvals)==1 and pos < approvals[0][0] < j:
            stats['approved_chain'] += any(approvals[0][0] < r < j for r in reads)
    out = []
    if stats['axis']:
        out.append(f"固定已选项目与同分抽签后比较 {stats['axis']} 次，新增性格项改变边疆分差 {stats['margin']} 次。"
                   f"最终方向相对原评分改变 {stats['direction']} 次，相对中性评估改变 {stats['identity']} 次。")
    if stats['total']:
        out.append(f"可核前哨提案 {stats['total']} 份，初审允许 {stats['72 HEARING permitted']}，"
                   f"新选边疆 {stats['44 SELECT edge']}，前置未齐 {stats['44 STEP prerequisites']}，"
                   f"进入补资等待 {stats['44 STEP input_wait']}，等到末次仍缺 {stats['147 WINDOW last_short']}，"
                   f"已提交 {stats['44 STEP submitted']}，同票批准建设 {stats['44 ENACT site']}。各项可重叠。")
    if causes:
        out.append('前哨复查按票去重，同票可有多个原因。'+'，'.join(f'{k} {v}' for k,v in sorted(causes.items()))+'。')
    if bound and stats['bid']:
        out.append(f"国家选中同票同星目标 {stats['selected']} 份，未见选定记录 {stats['missing_selection']} 份。"
                   "预算读取和建成只计选定后的记录。")
    if stats['visit']:
        out.append(f"预算求值命中有效偏好 {stats['visit']} 份，其中尚未通过全部加权条件 {stats['gated']} 份。")
    if stats['bid']:
        out.append(f"具名前哨 {stats['bid']} 份，加权 {stats['advance']}，中性 {stats['neutral']}，降权 {stats['caution']}。"
                   f"90 天内同票同国同方向预算读取 {stats['read']} 份，期限内同星系建成 {stats['built']} 份，"
                   f"先读后建 {stats['chain']} 份，其中同票先批准建设再读取并建成 {stats['approved_chain']} 份。"
                   "读取可能只是预览。这些记录没有工程船订单来源，不能据此认定四海决定了选址。")
    if stats['invalid'] or stats['unbound'] or stats['mismatch']:
        out.append(f"未归因的边境记录　格式或数值异常 {stats['invalid']}，无法绑定 {stats['unbound']} 组，预算读取不符 {stats['mismatch']} 次。")
    return out


_WAIT = {'no_ship':'无科研船','no_leader':'缺科学家','busy':'船忙碌或不可用',
         'no_border':'无可见安全边境','no_body':'无可见待查天体','no_access':'不可达',
         'reserved':'正在调查','cooldown':'目标暂缓'}
_RELEASE = {'policy':'战略变化','missing':'对象消失','vessel':'船不再适用',
            'site':'星系不再适用','diverted':'改道','idle':'仍空闲',
            'no_scan':'未见到场勘测','timeout':'期限届满'}
_JOINED_RELEASE = re.compile(r'SIHAI234 RELEASE([a-z_]+)\$ (.+?) / (.+)')


def normalize_survey(line):
    """4.6.2 can emit 'RELEASEidle$' for 'RELEASE $WHY$'. Preserve names verbatim."""
    if line.startswith('SIHAI234 RELEASE') and (m := _JOINED_RELEASE.fullmatch(line)):
        if m[1] in _RELEASE and ' / ' not in m[3]:
            return f'SIHAI234 RELEASE {m[1]} {m[2]} / {m[3]}'
    return line


def survey(rows):
    """The game verifies the actor/ship/star. Cross-check its event sequence."""
    if not any(line.startswith(('SIHAI234 ','SIHAI242 RETRY ')) for _, line in rows):
        return []
    if (sum(line.startswith('SIHAI COLLECTION ') for _, line in rows) != 1
            or sum(line.startswith(('SIHAI START ', 'SIHAI NATIVE RESUME ')) for _,line in rows)>1
            or any(b[0] < a[0] for a, b in zip(rows, rows[1:]))):
        return ['多局或日期倒退，未跨时间线关联科研船记录。']
    if any(line=='SIHAI COLLECTION 1.1.0 RC43' for _,line in rows):
        # The ordinary callback records useful survey completions, not a
        # source order. Ship nomination messages mean a mixed installation.
        charts=changed=same=invalid=legacy=0
        for _,line in rows:
            if not line.startswith(('SIHAI234 ', 'SIHAI242 RETRY ')):
                continue
            if line.startswith('SIHAI234 CHART '):
                if _pair(line.removeprefix('SIHAI234 CHART ')):
                    charts+=1
                else:
                    invalid+=1
            elif m:=re.fullmatch(r'SIHAI234 COMPARE (same|changed) (.+)',line):
                fields=m[2].split(' / ')
                if len(fields)!=3 or not all(_pair(fields[0]+' / '+name) for name in fields[1:]):
                    invalid+=1
                elif m[1]=='changed':
                    changed+=1
                else:
                    same+=1
            elif line.startswith(('SIHAI234 PICK ','SIHAI234 WAIT ','SIHAI234 SCAN ',
                                  'SIHAI234 DONE ','SIHAI234 RELEASE','SIHAI242 RETRY ')):
                legacy+=1
            else:
                invalid+=1
        if legacy:
            return [f'仍有旧派船流程的记录 {legacy} 条，请核对加载目录。本局不归因。']
        return [f'自然完成整星勘测后，登记前哨候选 {charts} 次，格式或名称异常 {invalid} 条。'
                f'同批多星系比较 {changed+same} 次，性格和经历改变四海内部首选 {changed} 次。'
                '未统计全部勘测，也未据此认定实际建站位置。']
    c, pending, waits, closed, unbound = Counter(), {}, Counter(), Counter(), Counter()
    idle, repeated = {}, set()
    for day, line in rows:
        if not line.startswith('SIHAI234 '):
            continue
        line = normalize_survey(line)
        if m := re.fullmatch(r'SIHAI234 WAIT (\w+) (.+)', line):
            if m[1] in _WAIT:
                waits[_WAIT[m[1]]] += 1
            else:
                c['invalid'] += 1
            continue
        if m := re.fullmatch(r'SIHAI234 RELEASE (\w+) (.+?) / (.+)', line):
            record = pending.pop(m[2], None)
            repeated.discard(m[2])
            if (not record or not record[1] or m[1] not in _RELEASE or
                    m[3] not in (record[1][1], '<gone>') or
                    (day - record[0] >= 360) != (m[1] == 'timeout')):
                c['invalid'] += 1
                if not record and m[1] in _RELEASE:
                    unbound['无具名起点的释放'] += 1
            else:
                closed[_RELEASE[m[1]]] += 1
                if m[1] == 'idle' and m[3] != '<gone>':
                    idle[record[1]] = day
            continue
        if m := re.fullmatch(r'SIHAI234 COMPARE (same|changed) (.+)', line):
            names = m[2].split(' / ')
            if len(names) == 3 and all(_pair(names[0]+' / '+x) for x in names[1:]):
                # The flag compares object identity. Two stars can share a name.
                c[m[1]] += 1
            else:
                c['invalid'] += 1
            continue
        m = re.fullmatch(r'SIHAI234 (PICK|SCAN|DONE assigned|DONE other|CHART) (.+)', line)
        if not m or not (pair := _pair(m[2])):
            c['invalid'] += 1
            if m and m[1]=='PICK' and m[2].startswith(('不明帝国 / ','Unknown Empire / ')):
                unbound['帝国名未显示的提名'] += 1
            continue
        action, country = m[1], pair[0]
        if action == 'CHART':
            c[action] += 1
            continue
        record = pending.get(country)
        if action == 'PICK':
            c[action] += 1
            overlap = record is not None and day < record[0] + 360
            repeated.discard(country)
            prior = idle.pop(pair, None)
            if not overlap and prior is not None and day-prior == 120:
                c['again'] += 1
                repeated.add(country)
            pending[country] = (day, None if overlap else pair, False)
            if overlap:
                c['invalid'] += 1
        elif not record or record[1] != pair or not 0 <= day - record[0] < 360:
            c['invalid'] += 1
            if not record:
                unbound['无具名起点的到场' if action=='SCAN' else '无具名起点的完成'] += 1
        elif action == 'SCAN':
            if not record[2]:
                c[action] += 1
                pending[country] = (record[0], pair, True)
        else:
            c[action] += 1
            c['confirmed'] += int(record[2] and action == 'DONE assigned')
            if country in repeated and action == 'DONE assigned':
                c['again_done'] += 1
            repeated.discard(country)
            del pending[country]
    out = [
        f"具名勘测提名 {c['PICK']} 次，到场且有勘测命令 {c['SCAN']} 次，提名船完成整星 {c['DONE assigned']} 次，"
        f"其中同时见到命令 {c['confirmed']} 次。其他船完成 {c['DONE other']} 次，未归因 {c['invalid']} 条。"
        "月度抽查可能错过短命令，不能据此判定下令来源。",
        f"各船新登记候选 {c['CHART']} 次。多星系比较 {c['changed']+c['same']} 次，"
        f"加入性格与经历后改变首选 {c['changed']} 次。这是四海内部比较，未测原版落点。"
    ]
    if c['again']:
        out.append(f"因船空闲释放后恰好 120 天，同国同名星系再次提名 {c['again']} 次，"
                   f"其中本次提名船完成整星 {c['again_done']} 次。重名或改名会影响计数。")
    if unbound:
        out.append('未归因记录中，' + '，'.join(f'{k} {v}' for k,v in unbound.items())
                   + '。不从星系名倒推帝国。')
    for title, counts in (('未提名提示（限频）', waits), ('提前释放或到期', closed)):
        if counts:
            out.append(title + '，' + '，'.join(f'{k} {v}' for k,v in counts.most_common()) + '。')
    return out


def report(rows):
    readings = defaultdict(lambda: defaultdict(list))
    axes = {'EDGE': {'near','far'}, 'relative_fleet': {'fresh','stale','missing'},
            'diplomatic_pacts': {'fresh','stale','missing'}}
    for day, msg in rows:
        if not msg.startswith('SIHAI123 '):
            continue
        parts = msg.split(' ', 3)
        if len(parts) != 4 or parts[2] not in axes.get(parts[1], set()):
            continue
        pair = _pair(parts[3])
        if pair and pair[0] != pair[1]:
            readings[day,pair][parts[1]].append(parts[2])

    bins = defaultdict(Counter)
    for (day,(a,b)), left in readings.items():
        right = readings.get((day,(b,a)))
        if a >= b or not right:
            continue
        if any(len(record.get(axis,())) != 1 for record in (left,right) for axis in axes):
            continue
        if left['EDGE'] != ['near'] or right['EDGE'] != ['near']:
            continue
        year = day//360
        c = bins[year-year%10]
        c['sample'] += 1
        for axis in ('relative_fleet','diplomatic_pacts'):
            n = int(left[axis]==['fresh']) + int(right[axis]==['fresh'])
            c[axis,n] += 1
        for record in (left,right):
            if record['relative_fleet']==['fresh']:
                c['view'] += 1
                if record['diplomatic_pacts'] != ['fresh']:
                    c['blind'] += 1
    out = ['每行只计同日双方均确认接壤、两项记录均唯一的国名对。军力与条约各按双方有效、仅一方有效、均未确认有效排列。']
    for start,c in sorted(bins.items()):
        def triplet(axis):
            return '/'.join(str(c[axis,n]) for n in (2,1,0))
        out.append(f"{start} 年代　接壤 {c['sample']} 对次　相对军力 {triplet('relative_fleet')}　"
                   f"外交条约 {triplet('diplomatic_pacts')}　军力有效但条约缺失或过期 {c['blind']}/{c['view']} 个方向。")
    if bins:
        out.append('按实际记录日期分组，末段可能不足十年。同一对可重复出现，不能由此推断雷达覆盖或判断正确率。')
    else:
        out = ['未取得同日可核对的接壤双方记录。']
    front = Counter(m[1] or m[2] for _,s in rows if (m := _FRONT.fullmatch(s))
                    and all(abs(int(x)) <= 1000 for x in m.group(3,4)))
    changed = sum(s.startswith('SIHAI229 SWITCH ') for _, s in rows)
    identity = sum(s.startswith('SIHAI229 PERSONA ') for _, s in rows)
    if front or changed or identity:
        out.append(f"局部压力评估　前哨 {front['post']} 次，宣称 {front['claim']} 次。"
                   f"同候选同抽签，最终首选与原评分不同 {changed} 次，与中性地理评分不同 {identity} 次。"
                   "两种比较有重叠。不能视为国家已通过或在对应星系执行。")
    return out + survey(rows) + frontier(rows)
