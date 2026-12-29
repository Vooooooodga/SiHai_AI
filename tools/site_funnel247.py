"""Reconstruct RC43 outpost evidence from a single observer game.log. No orders inferred."""
import argparse
from collections import Counter, defaultdict
from pathlib import Path
import re
import sys

sys.dont_write_bytecode = True
sys.path.insert(0,str(Path(__file__).resolve().parent))
from evidence_borders import _POST, _READ, _TICKET, _VOTE
from evidence_colony239 import (_events, _named, _station_receipts, _new_border, _chart_rules,
                                _unique_charts, _OLD_WINDOW, _BUILD_WINDOW, _PICK_WINDOW)
from evidence_frontier231 import _LOCAL, _local_fields, _compare, _stance


_MID = re.compile(r'SIHAI44 CHECKPOINT (\w+) '+_TICKET)
_VIA = re.compile(r'SIHAI249 VIA '+_TICKET+r' / (.+?) / (.+)')
_GATE = re.compile(r'SIHAI247 (?:HEARING|GATE ([a-z_]+)) '+_TICKET+r' / ([^\[\]=\x00-\x1f]+)')
_CAUSES = dict(context='方向冲突',incumbent='在任计划待复核',shortage='短缺分支',repeat_bill='重复提案',
               placement='殖民选址待定',skip='跳过扩张',repeat_edge='近期重复扩张',direction='方向不符',
               admission='其余国家准入条件',low='难度',bio='生物舰',no_plan='无扩张计划',
               no_mandate='无建设授权',no_route='无路线',no_lead='无勘测凭据',stale='凭据剩余不足',
               settle='殖民整合或锁定',influence='影响力库存',income='影响力收入',
               other_gate='其余地点准入条件',no_site='无可评分地点',scored='已比较地点')
BASE_DAYS = 360  # Reference duration only. Neither a lower bound nor a start timestamp.


def _index(rows, numbered):
    hearings = defaultdict(lambda: defaultdict(list))
    traces = defaultdict(lambda: defaultdict(list))
    for i,(day,msg) in enumerate(rows):
        if m := _VOTE.fullmatch(msg):
            if m[1]=='71 PROPOSAL':
                hearings[m[2]][m[1]].append((i,day))
            traces[m[2]][m[1]].append(i)
        elif m := _LOCAL.fullmatch(msg):
            tag,key,payload = m.groups()
            fields = _local_fields(tag,payload,True,numbered,len(hearings[key]['SCORES'])+1)
            if fields:
                hearings[key][tag].append((i,day,fields))
            else:
                hearings[key]['invalid'].append(i)
        elif m := _GATE.fullmatch(msg):
            tag,key,actor = m.groups()
            if (not numbered or tag and tag not in _CAUSES or int(key[:3])>549 or ' / ' in actor
                    or actor!=actor.strip() or actor in ('Unknown Empire','不明帝国','<gone>')):
                raise ValueError('评议入口字段不完整')
            hearings[key]['gate' if tag else 'start'].append((i,day,actor,tag))
        elif m := _POST.fullmatch(msg):
            traces[m[3]][m[1]+' '+m[2]].append(i)
        elif m := _READ.fullmatch(msg):
            traces[m[3]]['budget'].append((i,m[1],m[2],m[4]))
        elif m := _MID.fullmatch(msg):
            traces[m[2]]['midpoint'].append((i,m[1]))
        elif m := _VIA.fullmatch(msg):
            traces[m[1]]['via'].append((i,m.group(2,3)))
        elif msg!='SIHAI231 OBS ready' and msg.startswith(('SIHAI231 ','SIHAI230 POST ',
                                                          'SIHAI230 VISIT ','SIHAI230 READ ',
                                                          'SIHAI249 VIA',
                                                          'SIHAI247 GATE','SIHAI247 HEARING')):
            raise ValueError('前哨观测行残缺')
    return hearings,traces


def _gates(hearings,ballots,stats):
    """Bind each gate only to its own existing civil ticket and same-day actor."""
    linked = defaultdict(list)
    for key,seq in hearings.items():
        if not (seq['start'] or seq['gate'] or seq['SCORES'] or seq['POST'] or seq['invalid']
                or seq['71 PROPOSAL'] and int(key[:3])<=549):
            continue
        if not seq['invalid'] and all(len(seq[k])==1 for k in ('71 PROPOSAL','start','gate')):
            vote,d = seq['71 PROPOSAL'][0]
            start,day,actor,_ = seq['start'][0]
            end,when,owner,tag = seq['gate'][0]
            scored = tag=='scored'
            if (vote<start<end and d==day==when and actor==owner
                    and len(seq['POST'])==int(scored) and bool(seq['SCORES'])==scored
                    and all(start<i<end and date==d and fields[-2]==actor for i,date,fields in seq['SCORES'])
                    and all(start<i<end and date==d and fields[3]==actor for i,date,fields in seq['POST'])
                    and all(end<i and scored and m[3]==actor for i,m in ballots[key]['bid'])):
                linked[actor].append((start,d,tag))
                stats['gate_'+tag] += 1
                continue
        stats['bad_gate'] += 1
        seq['invalid'].append(-1)
    return linked


def _clocks(rows,events,sites,missing,linked,scored,proposed,extended,stats):
    # Strict adjacency in the ordered trace. Do not infer a blocked period
    # from an old unnamed proposal or count two empires' similarly named stars.
    observed = Counter()
    for pair,indices in events['CHART'].items():
        for i in sites.intersection(indices):
            if i+1>=len(rows):
                continue
            msg = rows[i+1][1]
            if (rows[i+1][0]!=rows[i][0] or not msg.startswith('SIHAI247 CLOCK ')
                    or (i+2<len(rows) and rows[i+2][1].startswith('SIHAI247 CLOCK '))):
                continue
            state = msg.split(' ',3)
            if len(state)!=4 or state[2] not in ('blocked','other','shifted') or state[3]!=' / '.join(pair):
                continue
            observed[state[2]]+=1
            elapsed = [d-rows[i][0] for j,d,_ in linked.get(pair[0],())
                       if j>i and d-rows[i][0]<stats['window']]
            if state[2]=='blocked':
                if i in scored or i in proposed or elapsed:
                    stats['rest_reopened']+=1
                elif i in missing:
                    stats['rest_missing']+=1
            elif state[2]=='shifted':
                stats['shifted_hearing'] += any(d>=_OLD_WINDOW for d in elapsed)
                stats['shifted_proposed'] += i in extended
    stats['rest_blocked'] = observed['blocked']
    stats['rest_shifted'] = observed['shifted']
    stats['clock_missing'] = len(sites)-sum(observed.values())
    stats['clock_extra'] = sum(msg.startswith('SIHAI247 CLOCK ') for _,msg in rows)-sum(observed.values())


def _coverage(events,dates,missing,linked,stats):
    # A country-level exclusion is not a rejection of a specific star.
    for (actor,_),series in events['CHART'].items():
        for i in missing.intersection(series):
            tags = [tag for j,d,tag in linked.get(actor,()) if j>i and d-dates[i]<stats['window']]
            if len(tags)==1:
                stats['window_'+tags[0]] += 1
            else:
                stats['many_windows' if tags else 'no_window'] += 1


def _scored(hearings, find, stats):
    """A surviving score row proves consideration, not a complete choice set."""
    scored, replayed, witnesses = set(),set(),set()
    for key,seq in hearings.items():
        if not seq['SCORES']:
            continue
        stats['rounds'] += 1
        if seq['invalid'] or len(seq['71 PROPOSAL'])!=1 or len(seq['POST'])!=1:
            continue
        start,day = seq['71 PROPOSAL'][0]
        end,when,post = seq['POST'][0]
        if day!=when or start>=end:
            continue
        if int(post[2])!=len(seq['SCORES']):
            stats['short_record'] += 1
        seen = set()
        for idx,d,fields in seq['SCORES']:
            site = find(fields[-2:],idx)
            if start<idx<end and day==d and fields[-2]==post[3] and site is not None:
                seen.add(site)
                witnesses.add((key,site))
        scored.update(seen)
        if _compare(seq,full=True) is not None and len(seq['AXIS'])==1:
            stats['replayed'] += 1
            replayed.update(seen)
    return scored,replayed,witnesses


def _budget(records, dates, bid, selected, actor, stance, stats):
    """A VISIT may legitimately precede SELECT. It cannot witness a later READ."""
    visits, reads = set(),[]
    invalid = False
    for i,kind,mode,who in records:
        if mode!=stance or who!=actor or not bid<i or dates[i]-dates[bid]>=_PICK_WINDOW:
            invalid = True
        elif i<selected and kind=='VISIT':
            stats['before_selection'] += 1
        elif i<=selected:
            invalid = True
        elif kind=='VISIT':
            visits.add(dates[i])
        elif dates[i] in visits:
            reads.append(i)
        else:
            invalid = True
    if invalid:
        stats['ambiguous_budget'] += 1
        return []
    if reads:
        stats['read_rows'] += len(reads)
        return reads
    stats['visit_only' if visits else 'neutral' if stance=='neutral' else 'unseen'] += 1
    return []


def funnel(rows):
    markers = [m for _,m in rows if m.startswith(('SIHAI START ','SIHAI NATIVE RESUME ','SIHAI COLLECTION '))]
    dates = [d for d,_ in rows]
    if (markers!=['SIHAI START 1.1.0 single player','SIHAI COLLECTION 1.1.0 RC43']
            or any(sum(s==mark for _,s in rows)!=1 for mark in ('SIHAI147 OBS ready','SIHAI231 OBS ready'))
            or any(a>b for a,b in zip(dates,dates[1:]))):
        raise ValueError('仅支持一局日期连续的 RC43 观察新局')
    life,window = _chart_rules(rows)
    events,ballots,count = _events(rows)
    if count['invalid']:
        raise ValueError('国家、星系或建站记录不完整')
    confirmed,notes = _station_receipts(events,count,dates)
    numbered = sum(m=='SIHAI247 OBS ready' for _,m in rows)
    if numbered>1:
        raise ValueError('入口标记重复')
    hearings,traces = _index(rows,numbered)
    via_ready = [i for i,(_,msg) in enumerate(rows) if msg=='SIHAI249 OBS ready']
    via_rows = [i for t in traces.values() for i,_ in t.get('via',())]
    if (len(via_ready)>1 or (via_ready and not numbered)
            or (via_rows and (not via_ready or min(via_rows)<=via_ready[0]))):
        raise ValueError('两跳提案观测标记缺失、重复或顺序不符')
    sites = _unique_charts(events,dates,life)
    def find(pair,i):
        return next((j for j in events['CHART'].get(pair,()) if j in sites and j<i
                     and dates[i]-dates[j]<window),None)

    stats = Counter(charts=count['CHART'],unique=len(sites),numbered=numbered,life=life,window=window)
    linked = _gates(hearings,ballots,stats) if numbered else {}
    stats['invalid_records'] = sum(bool(s['invalid']) for s in hearings.values())
    stats.update(via_ready=len(via_ready),via_rows=len(via_rows))
    scored,verified,witnesses = _scored(hearings,find,stats)
    stats.update(scored=len(scored),verified=len(verified))
    proposed, scored_bids, selected_sites, extended = set(),set(),set(),set()
    clocks = defaultdict(list)
    for key,seq in ballots.items():
        if not seq.get('bid'):
            continue
        stages = {stage:i for stage,i,_ in _named(seq,dates)}
        bid = stages.get('bid')
        if bid is None:
            stats['unbound'] += 1
            continue
        m = seq['bid'][0][1]
        pair = m.group(3,4)
        site = find(pair,bid)
        if site is None:
            stats['unbound'] += 1
            continue
        proposed.add(site)
        if dates[bid]-dates[site]>=_OLD_WINDOW:
            extended.add(site)
        if (key,site) in witnesses:
            scored_bids.add(site)
        stats['tickets'] += 1
        # One marker immediately before the matching BID. Registration alone
        # says nothing about either a later decision or a ship's destination.
        via = (int(m[2])==250 and traces[key].get('via')==[(bid-1,pair)]
               and dates[bid-1]==dates[bid])
        stats['via'] += via
        sel = stages.get('selected')
        if sel is None:
            continue
        selected_sites.add(site)
        stats['selected'] += 1
        stats['via_selected'] += via
        t = traces[key]
        reads = _budget(t['budget'],dates,bid,sel,pair[0],_stance(int(m[2])),stats)
        read = reads[0] if reads else None
        # Distinguish formal enactment, a weight read, and actual construction.
        deadline = min(dates[site]+life,dates[bid]+_BUILD_WINDOW)
        approved = stages.get('approved')
        if approved is not None and dates[approved]>=deadline:
            approved = None
        built = stages.get('built')
        if built is not None and dates[built]>=deadline:
            built = None
        if built is not None and (numbered or confirmed is not None):
            posts = [j for j in events['POST'][pair] if j>built and dates[j]==dates[built]]
            if len(posts)!=1 or (confirmed or {}).get(posts[0],-1)<=sel:
                built = None
        for stage,anchor in [('selected',sel),('read',read),('approved',approved)]:
            if anchor is not None:
                clocks[stage].append((dates[-1]-dates[anchor],deadline-dates[anchor]))
        stats['built'] += built is not None
        if via:
            stats['via_read'] += read is not None
            stats['via_built'] += built is not None
            stats['via_read_built'] += read is not None and built is not None and read<built
        stats['awaiting'] += built is None and dates[-1]<deadline
        stats['read_built'] += read is not None and built is not None and read<built
        if approved is not None:
            stats['approved_read'] += any(approved<r for r in reads)
            if len(t['midpoint'])==1:
                j,signal = t['midpoint'][0]
                stats['no_signal'] += dates[j]-dates[approved]==150 and signal=='no_tracked_signal'

        def after(tag, prior=sel):
            hits = t[tag]
            if len(hits)==1 and prior<hits[0] and dates[hits[0]]<deadline:
                return hits[0]
        short = after('open short')
        opening = short or after('open not_short')
        if opening and not (t['open short'] and t['open not_short']):
            stats['below150'] += bool(after('open below_150',opening))
        # One material exception may coexist with other fiscal blockers.
        # Count each ticket once, and isolate the cases in which this
        # exception actually removed the plan's shortfall before approval.
        cleared = []
        used = False
        for stage in ('open','check','last','review'):
            def key_for(reason):
                return stage+' '+reason
            marker = after(key_for('margin_used'))
            if not t[key_for('margin_used')]:
                continue
            first = t[key_for('short')]+t[key_for('not_short')]
            low = after(key_for('below_200'))
            if (not numbered or marker is None or len(first)!=1 or not low
                    or not sel<first[0]<low<marker or dates[marker]-dates[bid]>=_PICK_WINDOW
                    or dates[first[0]]!=dates[marker] or dates[low]!=dates[marker]
                    or int(m[2])<=0 or any(t[key_for(x)] for x in
                    ('machine_cost','material_alloys','low_net','has_colony_plan','below_150'))):
                stats['bad_margin'] += 1
                continue
            used = True
            if t[key_for('not_short')]:
                cleared.append(marker)
        stats['margin'] += used
        stats['relieved'] += bool(cleared)
        stats['relieved_approved'] += approved is not None and any(x<approved for x in cleared)
        if short and not t['open not_short']:
            stats['short'] += 1
            stats['alloy200'] += bool(after('open material_alloys',short) and after('open below_200',short))
        elif after('open not_short') and not t['open short']:
            stats['clear'] += 1
        stats['reserve'] += bool(after('44 STEP reserve_choice'))
        wait = after('44 STEP input_wait')
        if wait:
            stats['wait'] += 1
            stats['wait_read'] += any(wait<r for r in reads)
            again = after('check short',wait)
            if again and not t['check not_short']:
                stats['check_short'] += 1
                stats['check_alloy'] += bool(after('check material_alloys',again) and after('check below_200',again))
            end = after('close expired',wait)
            if end:
                stats['closed'] += 1
                stats['early_close'] += dates[end]-dates[bid]<_PICK_WINDOW
    unproposed = sites-proposed
    mature = {i for i in unproposed if dates[-1]-dates[i]>=window}
    stats['extended'] = len(extended)
    if numbered:
        _coverage(events,dates,mature-scored,linked,stats)
        _clocks(rows,events,sites,mature-scored,linked,scored,proposed,extended,stats)
    notes += _new_border(rows,events,confirmed,{'bid':proposed,'selected':selected_sites},sites)
    stats.update(proposed=len(proposed),pending=len(unproposed-mature),expired=len(mature),
                 scored_expired=len(scored&mature),unscored_expired=len(mature-scored),
                 proposed_scored=len(scored_bids))
    return stats,clocks,notes


def report(rows):
    c,clocks,notes = funnel(rows)
    lines = [
        f"勘测登记 {c['charts']} 条，可唯一关联 {c['unique']} 处。有具名评分 {c['scored']} 处，"
        f"有合格提案 {c['proposed']} 处，同票有具名评分 {c['proposed_scored']} 处。",
        f"未提案尚在 {c['window']} 天窗口 {c['pending']} 处，过窗 {c['expired']} 处。"
        f"过窗中见过同国同星评分 {c['scored_expired']} 处，缺可核对评分 {c['unscored_expired']} 处。",
        f"前哨候选比较 {c['rounds']} 轮，候选行数与声明不符 {c['short_record']} 轮。"
        f"完整复算 {c['replayed']} 轮、覆盖 {c['verified']} 处，字段、行号或入口异常 {c['invalid_records']} 票。",
        f"按票统计，提案 {c['tickets']}，另有未绑定 {c['unbound']}，选中 {c['selected']}。"
        f"开场短缺 {c['short']}，其中合金条件未过且库存低于 200 的有 {c['alloy200']}。"
        f"不缺 {c['clear']}，选择保留 {c['reserve']}，正式批准 {len(clocks['approved'])}。",
        f"进入补资等待 {c['wait']} 票，单次复查仍短缺 {c['check_short']} 票，其中合金未过且低于 200 的有 {c['check_alloy']}。"
        f"路线或勘测凭据失效关闭 {c['closed']} 票，"
        f"其中偏好 {_PICK_WINDOW} 天内提前关闭 {c['early_close']} 票。失效原因未逐项记录。",
        f"选中后同票同国同方向合格读取 {len(clocks['read'])} 票、{c['read_rows']} 次。"
        f"只有访问 {c['visit_only']} 票，中性无乘数 {c['neutral']} 票，非中性未见访问 {c['unseen']} 票，"
        f"歧义剔除 {c['ambiguous_budget']} 票。另有选中前访问 {c['before_selection']} 次。",
        f"等待后有读取 {c['wait_read']} 票，正式批准后有读取 {c['approved_read']} 票，"
        f"批准后第 150 天中审无追踪信号 {c['no_signal']} 票。",
        f"同票同星建成回执 {c['built']} 份，其中先读后建 {c['read_built']} 份。"
        f"未收回执仍在窗 {c['awaiting']} 票，已过窗 {c['selected']-c['built']-c['awaiting']} 票。"
    ]
    if c['via_ready']:
        lines.append(f"两跳机会决定正向预算的提案 {c['via']} 票，无法绑定 {c['via_rows']-c['via']} 条。"
                     f"选中 {c['via_selected']} 票，有读取 {c['via_read']} 票，同星建成 {c['via_built']} 票，"
                     f"先读后建 {c['via_read_built']} 票。仅能确认事件顺序。")
    if c['numbered']:
        def reasons(prefix):
            return '、'.join(f'{label} {c[prefix+k]}' for k,label in _CAUSES.items() if c[prefix+k]) or '无'
        lines[2:2] = [
            f"同票国家评议分支（每轮只记首个原因）有 {reasons('gate_')}。缺失或冲突 {c['bad_gate']} 票。",
            f"未见评分的过窗登记中，同国窗口内仅有一轮可核对评议的分布为 {reasons('window_')}。"
            f"多轮 {c['many_windows']} 处，未见有效评议 {c['no_window']} 处。国家分支不证明具体星系被否决。",
            f"登记时评议冷却覆盖全部 {c['window']} 天的有 {c['rest_blocked']} 处，"
            f"其中过窗仍未见评议或评分 {c['rest_missing']} 处，窗内仍出现评议、评分或提案 {c['rest_reopened']} 处。"
            f"未配对的登记 {c['clock_missing']} 处、时钟标记 {c['clock_extra']} 条。只核对登记时的剩余冷却。",
            f"开场合金低于 150 的标记 {c['below150']} 票。各阶段用到 150 至不足 200 合金条件 {c['margin']} 票，"
            f"其中同期已无短缺 {c['relieved']} 票，随后同票批准 {c['relieved_approved']} 票。"
            f"矛盾或不完整标记 {c['bad_margin']} 条。这只核对四海的规划条件。"]
        if c['window']>_OLD_WINDOW:
            lines.insert(5,f"登记保留 {c['life']} 天，间隔 {_OLD_WINDOW} 至 {c['window']-1} 天见合格提案 {c['extended']} 处。"
                           f"登记时冷却只覆盖旧窗 {c['rest_shifted']} 处，其中延长期间见同国评议 {c['shifted_hearing']} 处、"
                           f"见同星提案 {c['shifted_proposed']} 处。不能据此推断提案由延长直接导致。")
    else:
        lines.insert(2,'旧日志无具名评议入口，不能区分未轮到、资格不符和记录缺失，也不能倒推合金是否低于 150。')
    for tag,name in [('selected','选中'),('read','首次读取'),('approved','批准')]:
        if clocks[tag]:
            follow,remaining = zip(*clocks[tag])
            lines.append(f"{name}后跟踪 {min(follow)} 至 {max(follow)} 天，旧回执窗口剩余 "
                         f"{min(remaining)} 至 {max(remaining)} 天（不含到期日）。按 {BASE_DAYS} 天基准，"
                         f"日志可覆盖 {sum(x>=BASE_DAYS for x in follow)}/{len(follow)}，"
                         f"旧回执可覆盖 {sum(x>BASE_DAYS for x in remaining)}/{len(remaining)}。")
    return lines+notes+['假设从各节点开始计算基准工期。实际开工日与修正未知，基准并非最短工期。'
                        '预算读取可能是预览，无法证明扣款、派船或因果。']


if __name__=='__main__':
    from review_decisions import read_campaign
    parser = argparse.ArgumentParser(description='按同一局 RC43 观察记录复盘前哨候选和窗口')
    parser.add_argument('game',type=Path,metavar='game.log')
    try:
        _,records,_ = read_campaign(parser.parse_args().game,require_new_trial=True)
        print('\n'.join(report(records)))
    except (ValueError,OSError):
        parser.exit(1,'请提供单局、完整且带两项观察标记的 RC43 日志。\n')
