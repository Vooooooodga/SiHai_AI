"""Trace gains between two views, never infer an operation ID or payment from timing.

python3 -IB tools/check_follow289.py --self-test FIRST/game.log SECOND/game.log
"""
from argparse import ArgumentParser
from collections import Counter, defaultdict
from pathlib import Path
import re
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
from evidence_coverage import _pair
from evidence_inquiry import (_creation_receipt, _date, _gather_view, _lifetimes,
                              probe_followups, REVIEWS)
from evidence_muster import _PAIR, _SNAP
from review_decisions import read_campaign


TOPICS = ('军情', '协定')
FIELDS = ('relative_fleet', 'diplomatic_pacts')
SLASH = re.compile(r'(SIHAI(?:122 OP (?:created|finished|cancelled|chapter)_\w+'
                   r'|123 (?:relative_fleet|diplomatic_pacts) fresh|222 HIRE fleet|292 RESOLVED sh222_fleet'
                   r'|129 WAR (?:parity|stronger|weaker)|130 WINDOW \w+|120 PROBE \w+|117 (?:BID|RESULT) \w+|130 TERMS \w+|211 TERMS \w+'
                   r'|198 VOTE \w+|160 PLAN \w+ \w+ \w+|92 CREATE \w+)|'
                   + '|'.join(map(re.escape, [*_PAIR, *_SNAP])) + r') (.+)')
TARGET = re.compile(r'(SIHAI(?:166 (?:HANDOFF (?:save|push)|ANNUAL (?:save|push)|FOLLOW push|'
                    r'ALERT|WATCH|INQUIRY|REOPEN|REVIEW \w+|CLEAR|STOP \w+)|204 CONFIRM response|'
                    r'240 ASSESS (?:defend|hold)|170 BLOCK \w+|170 DONE)) country=([^=]+) target=([^=]+)')
NAMED = ('SIHAI166 HANDOFF ', 'SIHAI166 FOLLOW ', 'SIHAI166 ANNUAL ', 'SIHAI166 CLEAR',
         'SIHAI166 STOP ', 'SIHAI166 ALERT', 'SIHAI198 VOTE ', 'SIHAI160 PLAN ')
CREATE = 'SIHAI122 OP created_probe'
FINISH = 'SIHAI122 OP finished_probe'
CANCEL = 'SIHAI122 OP cancelled_probe'


def index(rows):
    events = defaultdict(list)
    for i, (day, msg) in enumerate(rows):
        if i and (day < rows[i-1][0] or msg.startswith(('SIHAI START ', 'SIHAI NATIVE RESUME '))):
            raise ValueError('跨局或时间倒退，停止配对')
        if m := SLASH.fullmatch(msg):
            names = m[2]
        elif m := TARGET.fullmatch(msg):
            names = m[2]+' / '+m[3]
        else:
            continue
        pair = _pair(names)
        if pair and ' / '.join(pair) == names:
            events[pair].append((i, m[1]))
    return events


def _review(rows, events, pair, start, finish, next_op, linked):
    """Recognise only this question's own immediate opening, close and unique day-two review."""
    names = ' / '.join(pair)
    d = rows[finish][0]
    opened = start+3+int(rows[start+1][1].startswith('SIHAI166 PROBE '))
    after = finish+3
    review = dict(source='未确认', paid_watch=False, verdict='未配对', detail='')
    # The two VIEW lines and optional WATCH have already been checked.
    def seen(i, day, line):
        return i < len(rows) and rows[i] == (day, line)
    if not seen(opened, rows[start][0], 'SIHAI120 PROBE opened '+names):
        if seen(opened, rows[start][0], 'SIHAI92 CREATE outside '+names):
            review['source'] = 'outside'
        return review
    _, source = _creation_receipt(rows, (rows[start][0],opened))
    review['source'] = source or '未确认'
    probes = [(i, tag.split()[-1]) for i, tag in events if tag.startswith('SIHAI120 PROBE ')]
    steps = [(i, step) for i, step in probes if start < i < next_op and rows[i][0] <= d+2]
    if not steps or steps[0] != (opened,'opened'):
        return review
    if sum(step=='opened' and rows[i][0]==rows[start][0] for i,step in probes) != 1:
        return review
    review['paid_watch'] = seen(opened+1, rows[start][0],
                                f'SIHAI166 INQUIRY country={pair[0]} target={pair[1]}')
    if (len(steps)!=3 or steps[1]!=(after,'finished') or rows[after][0]!=d or
            sum(step=='finished' and rows[i][0]==d for i,step in probes)!=1 or
            sum(step in REVIEWS and rows[i][0]==d+2 for i,step in probes)!=1):
        return review
    idx, verdict = steps[-1]
    if rows[idx][0]!=d+2 or verdict not in REVIEWS:
        return review
    review['verdict'] = verdict
    review['detail'] = linked.get(opened,'')
    return review


def analyse(rows, *, late_reviews=None):
    grouped = index(rows)
    links = probe_followups(rows)
    counts, issues = Counter(), Counter()
    records = []
    for pair, events in grouped.items():
        names = ' / '.join(pair)
        ops = [((rows[i][0], i),tag) for i,tag in events if tag in (CREATE, FINISH, CANCEL)]
        for first,last,kind in _lifetimes(ops,{CREATE},{FINISH,CANCEL},issues):
            if kind!=FINISH:
                counts['cancelled' if kind==CANCEL else 'open'] += 1
                continue
            before = _gather_view(rows, first, 'created', names)
            after = _gather_view(rows, last, 'finished', names)
            if before is None or after is None:
                issues['快照不全'] += 1
                continue
            counts['paired'] += 1
            counts['fleet_gap'] += not before[0]
            counts['terms_gap'] += not before[1]
            gain = [k for k in range(2) if not before[k] and after[k]]
            # Never infer a gain from a missing close. A day-two result
            # is a separate observation, not a second paid operation.
            if not before[0] and not after[0]:
                counts['fleet_unanswered'] += 1
                end_day, finish = last
                next_op = next((i for i,t in events if i>finish and t.startswith('SIHAI122 OP created_')),len(rows))
                check = _review(rows, events, pair, first[1], finish, next_op, links)
                verdict = check['verdict']
                # The event checks for a fresh report BEFORE these branches.
                if verdict in ('hold','defend','recent','distant','protected','unresolved'):
                    counts['later'] += 1
                    if late_reviews is not None:
                        late_reviews.append((pair,finish,next_op,verdict))
                    counts['later_'+verdict] += 1
                    counts['later_overlap'] += bool(gain)
                    counts['later_watch'] += check['paid_watch']
                    referrals=[i for i,t in events if finish<i<next_op and rows[i][0]==end_day
                               and t=='SIHAI222 HIRE fleet']
                    if len(referrals)==1:
                        counts['later_referral'] += 1
                        closed=[i for i,t in events if referrals[0]<i<next_op and rows[i][0]==end_day+2
                                and t=='SIHAI292 RESOLVED sh222_fleet']
                        if len(closed)==1:
                            counts['later_retired'] += 1
                elif verdict=='unknown':
                    counts['later_unknown'] += 1
                else:
                    counts['later_unconfirmed'] += 1
            if not gain:
                continue
            start_day, start = first
            end_day, finish = last
            next_op = next((i for i,t in events if i>finish and t.startswith('SIHAI122 OP created_')),len(rows))
            earlier, chapters = {}, {}
            series = [_gather_view(rows,(rows[i][0],i),'chapter',names)
                      for i,t in events if start<i<finish and t=='SIHAI122 OP chapter_probe']
            for k in gain:
                counts[TOPICS[k]] += 1
                fresh = [i for i,t in events if start<i<finish and t=='SIHAI123 '+FIELDS[k]+' fresh']
                if fresh:
                    earlier[TOPICS[k]] = rows[fresh[0]][0]-end_day
                if len(series)==1 and series[0] is not None:
                    chapters[TOPICS[k]] = series[0][k]
            review = _review(rows, events, pair, start, finish, next_op, links)
            actions, snapshots, context = [], [], []
            for i,tag in events:
                day = rows[i][0]
                offset = day-end_day
                if tag in _PAIR or tag.startswith(NAMED):
                    region = ('此前' if day < start_day-360 else '创建前' if i<start else
                              '调查中' if i<finish else '同向再开后' if i>=next_op else
                              '一年后' if offset>=360 else '结案后')
                    actions.append((region, offset, tag))
                if not start_day-360<=day<end_day+360:
                    continue
                if tag in _SNAP:
                    snapshots.append((offset, _SNAP[tag]))
                if tag.startswith(('SIHAI117 BID ', 'SIHAI117 RESULT ', 'SIHAI92 CREATE ', 'SIHAI130 WINDOW ',
                                   'SIHAI166 WATCH', 'SIHAI166 REVIEW ', 'SIHAI170 BLOCK ',
                                   'SIHAI240 ASSESS ', 'SIHAI130 TERMS ', 'SIHAI211 TERMS ',
                                   'SIHAI122 OP created_', 'SIHAI122 OP finished_', 'SIHAI122 OP cancelled_')) and i not in (start,finish):
                    context.append((offset,tag.removeprefix('SIHAI')))
            # If a defence order appears much later, expose the intervening changes,
            # not just dates which could make the earlier check look decisive.
            late = next((offset for region,offset,tag in actions if region=='一年后'
                         and tag.startswith(('SIHAI166 HANDOFF ','SIHAI166 ANNUAL '))), None)
            intervening = [(rows[i][0]-end_day, tag.removeprefix('SIHAI'))
                           for i,tag in events if late is not None and 360<=rows[i][0]-end_day<=late
                           and tag.startswith(('SIHAI129 WAR parity','SIHAI129 WAR stronger','SIHAI129 WAR weaker',
                                               'SIHAI240 ASSESS ','SIHAI130 WINDOW ','SIHAI166 REOPEN'))]
            counts['prior_fresh'] += bool(earlier)
            counts['chapter_fresh'] += any(chapters.values())
            counts['watch'] += review['paid_watch']
            counts['action'] += any(region=='结案后' for region,_,_ in actions)
            records.append(dict(pair=pair, start=start_day, finish=end_day,
                                gain=[TOPICS[k] for k in gain], earlier=earlier,
                                chapter=chapters, actions=actions, context=context,
                                snapshot=snapshots, intervening=intervening, span=rows[-1][0]-end_day,
                                next_day=rows[next_op][0]-end_day if next_op<len(rows) else None,
                                **review))
    return counts, sorted(records,key=lambda rec:rec['finish']), issues


def report(rows):
    c, records, issues = analyse(rows)
    out = [f"有效配对 {c['paired']} 次，取消 {c['cancelled']} 次，未结案 {c['open']} 次。"
           f"创建时缺报至结案有效 {len(records)} 次（军情补齐 {c['军情']} 次，原缺 {c['fleet_gap']} 次，"
           f"协定补齐 {c['协定']} 次，原缺 {c['terms_gap']} 次）。"
           f"调查期间同向年度快照已有效 {c['prior_fresh']}，结案前章节已有效 {c['chapter_fresh']}，"
           f"创建时确认采用该国关注目标 {c['watch']}，结案后窗内具名行动 {c['action']}。"]
    if c['fleet_unanswered']:
        out.append(f"开工和结案时军情都缺失 {c['fleet_unanswered']} 次，结案两天后可见 {c['later']} 次"
                   f"（远方 {c['later_distant']}，持平或占优 {c['later_hold']}，落后 {c['later_defend']}，"
                   f"与结案时协定补齐重叠 {c['later_overlap']}）。仍缺报 {c['later_unknown']} 次，"
                   f"未确认 {c['later_unconfirmed']} 次。两天后可见的样本中，结案日曾考虑招募军事线人 "
                   f"{c['later_referral']} 次，读到撤销理由 {c['later_retired']} 次。旧日志没有撤销记录。"
                   "可见性变化不能证明来源，也不代表实际招募。")
    if issues:
        out.append('未配对　'+str(dict(issues)))

    def show(seq):
        return '，'.join(f'{d:+} {label}' for d,label in seq)

    for rec in records:
        label=' → '.join(rec['pair'])
        chapter = '，'.join(k+('有效' if value else '缺') for k,value in rec['chapter'].items())
        when = '，'.join(f'{k}{off:+}天' for k,off in rec['earlier'].items())
        end = rec['next_day']
        out.append(f"{_date(rec['start'])} 至 {_date(rec['finish'])}　{label}　{'、'.join(rec['gain'])}　"
                   f"创建 {rec['source']}，关注回执 {'有' if rec['paid_watch'] else '未见'}，"
                   f"此前年度有效 {when or '未见'}，章节 {chapter or '未核实'}，"
                   f"+2 天 {rec['verdict']}{rec['detail']}。"
                   + (f"下次同向创建 +{end} 天。" if end is not None else "未见下次同向创建。")
                   + ('后续不足一年。' if rec['span']<360 else ''))
        if rec['context']:
            out.append('  同向记录　'+show(rec['context']))
        if rec['snapshot']:
            out.append('  年度快照　'+show(rec['snapshot']))
        if rec['intervening']:
            out.append('  跨年后首笔防御交接前后　'+show(rec['intervening']))
        for region in ('此前', '创建前', '调查中', '结案后', '一年后', '同向再开后'):
            marks = [(d,_PAIR.get(tag, tag)) for key,d,tag in rec['actions'] if key==region]
            if marks:
                out.append('  '+region+'　'+show(marks))
    out.append('以结案当日为 0，按日志顺序。同向记录和快照自创建前 360 天起至结案后第 359 天。'
               '结案后具名行动截至同向下次创建或第 360 天，以先到者为准。'
               '仅能确认时间关系，非同一网络或因果证据。未具名付款、年度宣称快照和评估均不计为行动。')
    return out


def self_test():
    """Synthetic records only. Test direction, order and exact boundaries."""
    def check(ok):
        if not ok:
            raise AssertionError('调查回查反例失败')
    def block(day,stage,value):
        return [(day,f'SIHAI122 {msg} A / B') for msg in (
            'OP '+stage+'_probe', 'VIEW '+stage+'_relative_fleet_'+value,
            'VIEW '+stage+'_diplomatic_pacts_unknown')]
    start = block(1,'created','unknown')
    finish = block(101,'finished','fresh')
    active = start+[(1,'SIHAI120 PROBE opened A / B'), (1,'SIHAI166 INQUIRY country=A target=B'),
                    (1,'SIHAI92 CREATE partner A / B')]
    ended = finish+[(101,'SIHAI120 PROBE finished A / B')]
    verdict = [(103,'SIHAI120 PROBE distant A / B')]
    claim = 'SIHAI147 PAIR claim A / B'
    c, records, _ = analyse(active+[(50,'SIHAI123 relative_fleet fresh A / B')]+
                            block(101,'chapter','fresh')+ended+verdict+[(460,claim)])
    r, = records
    check(c['prior_fresh']==c['chapter_fresh']==c['action']==c['watch']==1
          and r['source']=='partner' and r['verdict']=='distant')
    for bad in (start+start+finish+finish,start+[(2,'SIHAI122 OP cancelled_probe A / B')]+finish,
                start+finish[:1]+finish[2:], start+[(101,x.replace('A / B','B / A')) for _,x in finish],
                start+finish+finish[-1:],start+finish[:1]+[(102,x) for _,x in finish[1:]]):
        check(not analyse(bad)[1])
    fake = [(102,'SIHAI147 PAIR claim B / A'), (102,'SIHAI147 PAIR claim XA / B'),
            (102,'SIHAI129 WAR claim A / B'), (102,'SIHAI166 PUSH country=A'),
            (102,'SIHAI149 PURCHASE muster alloys A'), (102,'SIHAI166 HANDOFF save country=A target=C')]
    c, records,_ = analyse(active+ended+fake+verdict+verdict+[(461,claim)])
    check(c['action']==0 and records[0]['verdict']=='未配对' and len(records[0]['actions'])==1)
    reopen = block(101,'created','fresh')
    c,records,_ = analyse(active+ended+reopen+[(101,claim)]+verdict)
    check(not c['action'] and records[0]['next_day']==0 and records[0]['verdict']=='未配对')
    check(analyse(active+ended+[(101,claim)]+reopen+verdict)[0]['action']==1)
    check(not analyse(start+[(1,'SIHAI120 PROBE opened A / B'), (1,'SIHAI166 INQUIRY country=B target=A')]
                      +ended+verdict)[0]['watch'])
    for msg in ('SIHAI166 HANDOFF push', 'SIHAI166 CLEAR'):
        check(analyse(active+ended+[(102,msg+' country=A target=B')])[0]['action']==1)
    no_view = block(101,'finished','unknown') + ended[-1:]
    late = active+no_view+[(101,'SIHAI222 HIRE fleet A / B')]
    marker = (103,'SIHAI292 RESOLVED sh222_fleet A / B')
    seen = []
    batch = late+verdict+[marker]
    c, records, _ = analyse(batch,late_reviews=seen)
    check(seen==[(('A','B'),len(active),len(batch),'distant')])
    check(not records and c['later']==c['later_referral']==c['later_retired']==1 and c['later_watch']==1)
    for unrelated in ([],verdict*2,[(103,'SIHAI120 PROBE hold B / A')],[(104,verdict[0][1])],
                      reopen+verdict,[(103,'SIHAI120 PROBE ineligible A / B')]):
        check(not analyse(late+unrelated)[0]['later'])
    check(not analyse(late+verdict+[marker,marker])[0]['later_retired'])
    check(analyse(late+[(103,'SIHAI120 PROBE unknown A / B')])[0]['later_unknown']==1)
    try:
        analyse(finish+start)
    except ValueError:
        pass
    else:
        raise AssertionError('日期倒退应拒绝配对')


if __name__=='__main__':
    parser=ArgumentParser(description=__doc__)
    parser.add_argument('logs', nargs='*', type=Path)
    parser.add_argument('--log', action='append', default=[], type=Path)
    parser.add_argument('--self-test', action='store_true')
    args=parser.parse_args()
    if args.self_test:
        self_test()
        print('调查回查反例通过')
    elif not args.logs and not args.log:
        parser.error('请指定隔离测试的 game.log')
    for path in args.logs+args.log:
        _,rows,_=read_campaign(path,require_new_trial=True)
        print(path,*report(rows),sep='\n')
