"""Compare one RC38+ ballot with and without its local feedback."""
from collections import Counter, defaultdict
import re

if __package__:
    from .evidence_borders import _BID, _READ, _SELECT, _TICKET, _VOTE
else:
    from evidence_borders import _BID, _READ, _SELECT, _TICKET, _VOTE


_LOCAL = re.compile(r'SIHAI231 (SITE|SCORES|POST|PROJECT|AXIS) '+_TICKET+r' (.+)')
_WIDTH = re.compile(r'SIHAI257 WIDTH '+_TICKET+r' (\d{1,4}) (yes|no) / (.+?) / (.+)')
_FIELDS = {
    'SITE': r'(-?\d{1,4}) (-?\d{1,4}) / (.+?) / (.+)',
    'SCORES': r'(-?\d{1,4}) (-?\d{1,4}) (-?\d{1,4}) (-?\d{1,4}) / (.+?) / (.+)',
    'POST': r'(-?\d+) (-?\d+) / (.+?) / (.+?) / (.+)',
    'POST40': r'(-?\d+) (-?\d+) ([1-9]\d*) / (.+?) / (.+?) / (.+)',
    'PROJECT': r'([1-4]) ([1-4]) (-?\d+) (-?\d+) / (.+)',
    'AXIS': r'([0-4]) ([0-4]) / (.+)',
}


def _local_fields(kind, body, full, numbered, ordinal):
    """New logs distinguish adjacent identical approaches by consecutive ordinal."""
    if numbered and kind == 'SCORES':
        rank = re.fullmatch(r'N=([1-9]\d{0,5}) (.+)',body)
        if not rank or int(rank[1]) != ordinal:
            return None
        body = rank[2]
    hit = re.fullmatch(_FIELDS['POST40' if full and kind == 'POST' else kind], body)
    if hit and all(part.strip() and ' / ' not in part and '[' not in part for part in hit.groups()):
        return hit.groups()


def _cap(score):
    return max(-4, min(4, score))*250


def _stance(score):
    return 'advance' if score > 0 else 'caution' if score < 0 else 'neutral'


def _compare(seq, full=False):
    """Require a unique proposal and an ordered, self-consistent comparison."""
    if (any(len(seq[tag]) != 1 for tag in ('71 PROPOSAL', 'POST', 'PROJECT'))
            or len(seq['AXIS']) > 1 or seq['invalid']):
        return None
    start, day = seq['71 PROPOSAL'][0]
    pos, dt, fields = seq['POST'][0]
    if full:
        before, after, count, who, old, new = fields
    else:
        before, after, who, old, new = fields
    end, when, (first, last, base, final, actor) = seq['PROJECT'][0]
    before, after, base, final = map(int, (before, after, base, final))
    if (not start < pos < end or day != dt or day != when or who != actor
            or max(map(abs, (before, after, base, final))) > 1000
            or before % 250 or after % 250 or abs(after-before) > 250):
        return None

    scores = Counter()
    changes = seq['SITE']
    if full:
        # RC40 logs *all* approaches, including unchanged ones. Match the
        # game's first-wins-on-ties comparison before applying its cap.
        if changes or len(seq['SCORES']) != int(count):
            return None
        candidates = {}
        changes = []
        for i, d, (geo, viewed, learned_geo, final_view, country, name) in seq['SCORES']:
            values = tuple(map(int, (geo, viewed, learned_geo, final_view)))
            step = values[2]-values[0]
            if (not start < i < pos or d != day or country != who
                    or abs(step) > 1 or step != values[3]-values[1]
                    or candidates.setdefault(name, values) != values):
                return None
            if step:
                changes.append((i,d,(viewed, final_view, country, name)))
        plain, personal, neutral, actual = (
            max(candidates, key=lambda site: candidates[site][col]) for col in range(4))
        if ((personal, actual) != (old, new) or _cap(candidates[old][1]) != before
                or _cap(candidates[new][3]) != after):
            return None
        scores = Counter(sites=len(candidates), multi=len(candidates) > 1,
                         persona=plain != personal, learned_persona=neutral != actual,
                         net=plain != actual, combined=personal != actual and plain == actual)
    elif seq['SCORES']:
        return None
    # A system can be visited from more than one adjacent base. Report
    # one observation per ballot and display name, excluding disagreements.
    sites = {}
    for i, d, (raw, revised, country, name) in changes:
        shift = int(revised)-int(raw)
        pair = _cap(int(raw)), _cap(int(revised))
        if (abs(shift) != 1 or not start < i < pos or d != day or country != who
                or sites.setdefault(name, (shift, pair)) != (shift, pair)
                or pair[0] > before or pair[1] > after
                or (name == old and pair[0] != before) or (name == new and pair[1] != after)):
            return None
    if ((after > before and new not in sites) or (after < before and old not in sites)
            or (old != new and old not in sites and new not in sites)):
        return None
    # Only project 2 receives this adjustment. A close substitute can
    # absorb part of the change but cannot amplify or reverse it.
    change = after-before
    if first == last:
        if final-base != (change if first == '2' else 0):
            return None
    elif not ((first == '2' and change < 0 and change <= final-base <= 0)
              or (last == '2' and change > 0 and 0 <= final-base <= change)):
        return None
    result = Counter(ballots=1, target=old != new, post=before != after,
                     project=first != last, margin=base != final)
    result.update(scores)
    for shift, (a, b) in sites.values():
        result['gain' if shift > 0 else 'loss'] += 1
        result['effective'] += a != b

    if not seq['AXIS']:
        return result
    axis, d, (prior, actual, country) = seq['AXIS'][0]
    if (axis <= end or day != d or country != who
            or (prior != actual and not ((actual == '3' and final > base)
                                         or (prior == '3' and final < base)))):
        return None
    result['axis'] = 1
    result['direction'] = prior != actual
    # A sign in a losing bid is not a budget change. Exclude the cases
    # where the comparison would have selected a different project or axis.
    if not seq['bid'] or not (first == last == '2' and prior == actual == '3'):
        return result
    if (len(seq['bid']) != 1 or len(seq['selected']) != 1
            or len(seq['39 ADVICE edge']) != 1 or len(seq['44 PROJECT post']) != 1
            or any(sum(len(xs) for tag,xs in seq.items() if tag.startswith(prefix)) != 1
                   for prefix in ('39 ADVICE ', '44 PROJECT '))):
        result['unbound'] = 1
        return result
    i, t, score, payer, site = seq['bid'][0]
    j, u = seq['39 ADVICE edge'][0]
    k, v = seq['44 PROJECT post'][0]
    # National approval may follow the proposal by several days. It does
    # not restart the original 90-day budget window.
    pick, when, owner, target = seq['selected'][0]
    if not (axis < j < i < k < pick and day == t == u == v and 0 <= when-day < 90
            and score == after and (payer,site) == (who,new) == (owner,target)):
        result['unbound'] = 1
        return result
    # Repeated monthly reads are normal. A mismatched party, date or
    # weight on the same ticket makes the whole attribution ambiguous.
    if any(idx <= pick or not when <= date < day+90 or label != _stance(after) or name != who
           for idx,date,label,name in seq['read']):
        result['unbound'] = 1
        return result
    result['budget'] = 1
    if _stance(before) != _stance(after):
        result['shift'] = 1
        result['read'] = bool(seq['read'])
    return result


def _frontage(seq):
    """Replay the one-quarter charge only on an already verified ballot."""
    sites = {}
    if len(seq['width']) != len(seq['SCORES']):
        return None
    for (i, day, exits, paid, actor, site), (j, when, fields) in zip(seq['width'], seq['SCORES']):
        item = int(fields[3]), exits, paid
        if (i+1 != j or day != when or (actor,site) != fields[-2:] or paid and exits <= 2
                or sites.setdefault(site,item) != item):
            return None
    def winner(with_charge):
        scores = {site:v if with_charge else v+paid for site,(v,_,paid) in sites.items()}
        high = max(scores.values())
        best = [s for s in sites if scores[s] == high]
        return best[0], len(best), _stance(high)
    original, n, old_band = winner(False)
    selected, m, new_band = winner(True)
    # Integer scores differ by at least a quarter. One quarter can
    # create or resolve a tie, never replace one strict lead by another.
    return Counter(checked=1, charged=sum(v[2] for v in sites.values()),
                   charge_order=original != selected, charge_band=old_band != new_band,
                   charge_breaks=n>1 and m==1, charge_makes=n==1 and m>1)


def report(rows):
    """No experiment section for older, regular, resumed or unmarked games."""
    if not any(msg == 'SIHAI231 OBS ready' for _,msg in rows):
        return []
    starts = [s for _,s in rows if s.startswith(('SIHAI START ', 'SIHAI NATIVE RESUME ', 'SIHAI COLLECTION '))]
    if len(starts) != 2 or starts[0] != 'SIHAI START 1.1.0 single player':
        return []
    edition = re.fullmatch(r'SIHAI COLLECTION 1\.1\.0 RC([1-9]\d{0,3})', starts[1])
    if not edition or int(edition[1]) < 38:
        return []
    full = int(edition[1]) >= 40
    numbered = sum(s == 'SIHAI247 OBS ready' for _,s in rows)
    if numbered > 1 or numbered and int(edition[1]) < 43:
        return ['候选行号观察标记无效，无法核对局部反馈。']
    if any(sum(s == mark for _,s in rows) != 1 for mark in ('SIHAI147 OBS ready', 'SIHAI231 OBS ready')):
        return ['观察标记缺失或重复，无法核对局部反馈。']

    records = defaultdict(lambda: defaultdict(list))
    active = set()
    stats = Counter()
    width = sum(s=='SIHAI257 OBS ready' for _,s in rows)
    missing = 0
    for i,(day,msg) in enumerate(rows):
        if msg.startswith('SIHAI257 WIDTH '):
            if marker := _WIDTH.fullmatch(msg):
                records[marker[1]]['width'].append((i,day,int(marker[2]),marker[3]=='yes',marker[4],marker[5]))
            else:
                missing += 1
        elif msg.startswith('SIHAI231 ') and msg != 'SIHAI231 OBS ready':
            m = _LOCAL.fullmatch(msg)
            if not m:
                stats['malformed'] += 1
                continue
            kind, key, body = m.groups()
            active.add(key)
            fields = _local_fields(kind,body,full,numbered,len(records[key]['SCORES'])+1)
            if not fields:
                records[key]['invalid'].append(i)
            else:
                records[key][kind].append((i,day,fields))
        elif msg.startswith(('SIHAI71 PROPOSAL ', 'SIHAI39 ADVICE ', 'SIHAI44 PROJECT ')):
            if vote := _VOTE.fullmatch(msg):
                records[vote[2]][vote[1]].append((i,day))
        elif msg.startswith('SIHAI230 BID ') and (bid := _BID.fullmatch(msg)):
            records[bid[1]]['bid'].append((i,day,int(bid[2]),bid[3],bid[4]))
        elif msg.startswith('SIHAI232 SELECT ') and (selected := _SELECT.fullmatch(msg)):
            records[selected[1]]['selected'].append((i,day,selected[2],selected[3]))
        elif msg.startswith('SIHAI230 READ ') and (read := _READ.fullmatch(msg)):
            records[read[3]]['read'].append((i,day,read[2],read[4]))
    for key in active:
        result = _compare(records[key], full)
        if result is None:
            stats['excluded'] += 1
        else:
            stats.update(result)
            if width == 1 and full and numbered:
                extra = _frontage(records[key])
                if extra is None:
                    missing += 1
                else:
                    stats.update(extra)
    out = [f"同票保留性格、地理和抽签，只移除近期开发反馈，核实 {stats['ballots']} 轮前哨评估。"]
    if full and stats['ballots']:
        out.append(f"共 {stats['sites']} 个候选次，{stats['multi']} 轮有多个不同地点。"
                   f"以地理和已知资源为起点，加入性格后有 {stats['persona']} 轮改选，"
                   f"再加入开发经验后有 {stats['target']} 轮改选，其中 {stats['combined']} 轮回到原地点。"
                   f"最终与起点不同 {stats['net']} 轮。固定开发经验只改变性格时，有 {stats['learned_persona']} 轮改选。"
                   "比较范围仅限四海内部提案，无法证明工程船去向已被改变。")
    if width:
        if (width != 1 or not numbered or not full or missing or
                any(records[k]['width'] for k in records.keys()-active)):
            out.append('枢纽守备记录缺失或不一致，不能分离其影响。')
        else:
            out.append(f"对照枢纽守备成本，核对 {stats['checked']} 轮，按票号和地点去重有 {stats['charged']} 处减分。"
                       f"加入这项成本后打破并列 {stats['charge_breaks']} 轮，产生并列 {stats['charge_makes']} 轮。"
                       f"按原遍历顺序首选变化 {stats['charge_order']} 轮，最高分正负或中性分档变化 {stats['charge_band']} 轮。"
                       "只核对前哨排序，不推断实际支出。")
    if stats['ballots']:
        out.extend([
            f"按票号和候选星系去重，发展加分 {stats['gain']} 次，殖民受挫减分 {stats['loss']} 次。"
            f"封顶后候选得分仍有变化 {stats['effective']} 次。",
            f"最优前哨得分改变 {stats['post']} 轮，首选星系改变 {stats['target']} 轮。"
            f"边疆项目首选改变 {stats['project']} 轮，最佳项目分差改变 {stats['margin']} 轮。",
            f"保留实际项目带来的其他加分，可核对国家方向 {stats['axis']} 轮，改变 {stats['direction']} 轮。",
            f"两种评分都首选前哨且国家选中同票同星的有 {stats['budget']} 份，预算分档改变 {stats['shift']} 份，"
            f"其中 90 天内读取新权重 {stats['read']} 份。中性档无专用读取记录。读取不能证明下单。"
        ])
    if stats['excluded'] or stats['malformed'] or stats['unbound']:
        out.append(f"排除不完整、重复或矛盾的比较 {stats['excluded']} 组，格式异常 {stats['malformed']} 条，"
                   f"未绑定预算 {stats['unbound']} 组。")
    return out
