"""Read one explicitly selected isolated game.log, without opening saves or starting the game."""
from argparse import ArgumentParser
from collections import Counter, defaultdict
from pathlib import Path
import re
import sys

if __name__ == '__main__' and sys.flags.isolated:
    sys.path.insert(0, str(Path(__file__).resolve().parent))

from check_collection_log79 import EFFECT
import evidence_diplomacy
import evidence_inquiry
import evidence_repeats283
import evidence_muster
import evidence_navy286
import evidence_personality
import evidence_coverage
import evidence_birth
import evidence_borders
import evidence_frontier231
import evidence_colony239
import market_receipt248
import market_control274
import evidence_alert240


# Only Sihai's optional grants are audited. Upstream exchanges, paid CCO
# actions and ordinary settlement receipts are valid in either campaign.
_STORY_ONLY = (
    'SIHAI119 FRONTIER aid_landing ', 'SIHAI119 FRONTIER aid_rebuild ',
    'SIHAI112 NETWORK grant', 'SIHAI112 AID reimbursement',
    'SIHAI129 CAPACITY confirmed', 'SIHAI122 RESERVE growth_confirmed',
    'SIHAI122 RESERVE fleet_observed', 'SIHAI122 RESERVE alloys_ordered',
    'SIHAI121 PATH perk_confirmed', 'SIHAI121 OPEN share',
)


def campaign_aid(rows):
    """Read one start/load segment. Never label an older campaign as fair."""
    switches=[(i,msg) for i,(_,msg) in enumerate(rows) if msg.startswith('SIHAI260 MODE ')]
    if not switches:
        return []
    start=rows[0][1].startswith('SIHAI START ')
    valid=('standard start',) if start else ('standard load','story load')
    first,mode=switches[0]
    if (mode not in ('SIHAI260 MODE '+choice for choice in valid)
            or rows[first][0]!=rows[0][0] or len(switches)>2):
        return ['补贴规则的开局或读档记录不完整，排除同等资源对照。']
    enabled=first if mode=='SIHAI260 MODE story load' else None
    if len(switches)==2:
        i,choice=switches[1]
        if not start or choice!='SIHAI260 MODE story chosen' or not 0<=rows[i][0]-rows[0][0]<30:
            return ['补贴选择的时间或来源有误，排除同等资源对照。']
        enabled=i
    signals=[i for i,(_,msg) in enumerate(rows) if msg.startswith(_STORY_ONLY)]
    unexpected=[i for i in signals if enabled is None or i<enabled]
    if unexpected:
        day,msg=rows[unexpected[0]]
        return [f'异常记录　未授权时出现 {len(unexpected)} 条补贴专属记录。首条在 {date(day)}，{msg}。排除同等资源对照。']
    if enabled is not None:
        return [f'本局已启用额外补贴，检测到 {len(signals)} 条相关记录。排除同等资源对照。']
    return ['本段为四海标准规则，未见补贴专属记录。'+
            ('读档不能排除早期获得过补贴。' if not start else '仍需核对其他模组、起源和真实收支。')]


def date(day):
    year, offset = divmod(day, 360)
    month, d = divmod(offset, 30)
    return f'{year}.{month+1:02}.{d+1:02}'


def scenario_report(rows, game=None):
    """Procedural checks only. No credit for partial or duplicated traces."""
    scenarios = {
        'PERSONA': 'baseline militarist_accept pacifist_reject insufficient_lifetime cleanup',
        'INTEL': ('initial different_question same_target_only short_hold withdrawn '
                  'no_cross_peer same_peer too_short_for_30 evidence_withdrawn cleanup'),
        'MEMORY': 'first second partial restored',
    }
    marks = [(day, line) for day, line in rows if line.startswith('SIHAI228 ')]
    if not marks:
        return []
    if sum(s == 'SIHAI228 SUITE' for _, s in marks) != 1:
        return ['受控场景标记缺失或重复，不能验收。']
    report = ['开发场景只核对条件与清理，不计为自然行为。']
    issues = defaultdict(set)
    if game is not None:
        errors = game.with_name('error.log')
        if not game.parent.is_symlink() and not errors.is_symlink() and errors.is_file():
            with errors.open(encoding='utf-8', errors='replace') as stream:
                for line in stream:
                    issue = re.search(r'Undefined event target: (sh228_\w+),.*?events/sihai_scenario_(persona|memory|intel)\.txt line: (\d+)', line)
                    if issue:
                        issues[issue[2].upper()].add((issue[1],int(issue[3])))
    for name, labels in scenarios.items():
        prefix = 'SIHAI228 '+name+' '
        trace = [(d, s[len(prefix):]) for d, s in marks if s.startswith(prefix)
                 and s != prefix+'scheduled']
        steps = []
        for _, entry in trace:
            fields = entry.split()
            if fields and fields[0] in ('step','check') and len(fields) >= 2:
                steps.append(fields[1])
            elif entry.startswith('begin ') and entry[6:].strip():
                steps.append('begin')
            else:
                steps.append(entry.lower())
        failure = next((v for v in steps if v.startswith('fail')), None)
        skipped = next((v for v in steps if v.startswith('skip')), None)
        if issues[name]:
            verdict = '未通过，同局测试事件对象引用失效 ' + '、'.join(
                f'{key}（第 {n} 行）' for key,n in sorted(issues[name]))
        elif failure:
            verdict = '未通过 '+failure
        elif skipped:
            verdict = '未覆盖 '+skipped
        elif len({d for d,_ in trace}) == 1 and steps == ['begin',*labels.split(),'pass','end']:
            verdict = '检查通过'
        else:
            verdict = '未覆盖或记录不完整'
        report.append(name+'　'+verdict)
    return report


def read_campaign(log, *, require_new_trial=False):
    if log.name != 'game.log' or log.is_symlink() or not log.is_file():
        raise ValueError('需要指定本次隔离测试的 game.log 普通文件')
    segments = 0
    records, withdrawals = [], {}
    invalid = partial = False
    memory_day = None
    with log.open('rb') as stream:
        for raw in stream:
            if not raw.endswith(b'\n'):
                partial = True
                break
            if b'. SIHAI' not in raw:
                continue
            line = raw.decode('utf-8').rstrip('\r\n')
            match = EFFECT.search(line)
            if not match:
                continue
            msg = evidence_borders.normalize_survey(match[4].strip())
            if msg.startswith(('SIHAI START ', 'SIHAI NATIVE RESUME ')):
                segments += 1
                records.clear()
                withdrawals.clear()
                invalid = False
                memory_day = None
            if not segments:
                continue
            y, m, d = map(int, match.groups()[:3])
            day = y*360+(m-1)*30+d-1
            if not 1 <= m <= 12 or not 1 <= d <= 30 or (records and day < records[-1][0]):
                invalid = True
            if msg.startswith('SIHAI228 MEMORY begin '):
                memory_day = day
            elif msg == 'SIHAI228 MEMORY end' or memory_day != day:
                memory_day = None
            elif msg.startswith('SIHAI REPUTATION '):
                # Synchronous test writes must never appear as real cooperation.
                continue
            if msg.startswith('SIHAI44 STEP withdrawn '):
                # Use the immediate caller in the engine trace. Other actors
                # can change state on the same day as this withdrawal.
                caller = re.search(r'@ scripted effect sh_bridge42_withdraw at \S+ @ scripted effect (\w+) at ', line[:match.start(4)])
                withdrawals[len(records)] = caller[1] if caller else ''
            records.append((day, msg))
    if invalid:
        raise ValueError('最近一段日志日期倒退或不合法，不能跨时间线串联事件')
    if not records:
        raise ValueError('没有可定位的开局或读档记录')
    marker = records[0][1]
    identity = re.fullmatch(r'SIHAI (?:START (\d+\.\d+\.\d+) single player|NATIVE RESUME (\d+\.\d+\.\d+))',marker)
    if not identity:
        raise ValueError('无法识别战局起点')
    version = identity[1] or identity[2]
    editions = [msg.removeprefix('SIHAI COLLECTION ') for _,msg in records if msg.startswith('SIHAI COLLECTION ')]
    if editions and (len(editions)!=1 or not re.fullmatch(re.escape(version)+r'(?: RC\d+)?',editions[0])):
        raise ValueError('合集标识重复或与开局版本不同')
    if version == '1.1.0' and not editions:
        raise ValueError('尚未读到 1.1.0 的合集候选编号')
    origin = '新局' if identity[1] else '读档'
    heading = [f'四海 {editions[0] if editions else version}　{origin}　{date(records[0][0])} 至 {date(records[-1][0])}']
    heading.extend(campaign_aid(records))
    if segments > 1 or identity[2]:
        heading.append(f'日志有 {segments} 段。仅核对最后一段，先前未完成的行动可能缺少起点。')
    if partial:
        heading.append('末行还没写完，本次未计。')
    ready = sum(s == 'SIHAI147 OBS ready' for _,s in records)
    if require_new_trial and (segments != 1 or identity[2] or partial or ready != 1):
        raise ValueError('只接受单一隔离新局。日志含读档、未完成的行或缺少唯一的观察标记')
    if ready != 1:
        heading.append('缺少唯一的逐项观察标记。新版专用观察点缺记录时，不能推断游戏里没有发生。')
    heading.append('仅供本地排查。报告含显示名，重名或改名会影响匹配。结束日期取自最后一条完整的四海记录。')
    return heading, records, withdrawals


_MODES = dict(develop='发展', mobilize='动员', recover='休整', emergency='应急', war='作战')
_REASONS = dict(minerals='缺矿', energy='缺电', consumer_goods='缺消费品', food='缺粮',
                breach='本土遇袭', ground='地面警报', crisis='危机', relapse='重建期再度短缺')


def _counts(counts):
    return '、'.join(f'{k} {v}' for k,v in counts.most_common()) or '无记录'


def stability(rows):
    # Count returns to a previously recorded state. Exclude ambiguous days.
    modes = defaultdict(list)
    reasons, bands = defaultdict(list), defaultdict(list)
    local = defaultdict(list)
    goods = {'food':'食物', 'energy':'能量币', 'minerals':'矿物', 'consumer_goods':'消费品'}
    # 4.6.2 can consume the separator before a log macro and leave its
    # closing dollar, e.g. repeatenergy$ instead of repeat=energy.
    # Accept the joined spelling only with that suffix, never edit names.
    repeated = re.compile(r'SIHAI264 SHORTAGE repeat(?:=|(?=[a-z_]+\$ ))(energy|minerals|food|consumer_goods)\$? country=(.+)')
    cancelled = re.compile(r'SIHAI270 VOID (inquiry|hearing|muster|standby)(?: |(?=\d\$ ))([03456])\$? (.+)')
    repeats, renewed = Counter(), 0
    watched, lost, voids = False, Counter(), Counter()
    pending={'inquiry':'等待情报的复议','hearing':'一般审议','muster':'动员复查','standby':'潜伏待命复查'}
    target={'0':'发展','3':'休整','4':'动员','5':'作战','6':'应急'}
    for_recovery = (('SIHAI78 DOMESTIC recovery ', '国内危机'),
                    ('SIHAI117 DPE consumed ', '政治冲击'),
                    ('SIHAI RECOVERY sustained shortage ', '连续两个月出现短缺或耗尽风险'),
                    ('SIHAI RECOVERY warning interrupted calm ', '短缺打断恢复'))
    for day, msg in rows:
        if msg=='SIHAI270 WATCH ready':
            watched=True
        if event:=cancelled.fullmatch(msg):
            voids[event[3],day,target[event[2]],pending[event[1]]]+=1
        if hit := repeated.fullmatch(msg):
            if hit[2] not in ('Unknown Empire','<gone>','不明帝国') and not re.search(r'[\[\]\x00-\x1f]',hit[2]):
                repeats[goods[hit[1]]]+=1
                local[hit[2],day].append(goods[hit[1]]+'连续告警')
        elif msg.startswith('SIHAI264 CRISIS renewed country='):
            renewed+=1
        for prefix, label in for_recovery:
            if msg.startswith(prefix):
                local[msg[len(prefix):],day].append(label)
                break
        if not msg.startswith(('SIHAI MASTER ', 'SIHAI118 FSM ', 'SIHAI147 BAND ')):
            continue
        parts = msg.split(' ',3)
        if len(parts) != 4 or not parts[3] or '[' in parts[3]:
            continue
        tag, actor = parts[2:]
        if msg.startswith('SIHAI MASTER ') and tag in _MODES:
            modes[actor].append((day,tag))
        elif msg.startswith('SIHAI118 FSM '):
            reasons[actor,day].append(_REASONS.get(tag,'未识别警报'))
        elif msg.startswith('SIHAI147 BAND '):
            bands[actor,day].append(tag)
    # Do not infer an interruption from a stray line or from same-day
    # transitions colliding under one display name.
    destinations = defaultdict(list)
    for actor, entries in modes.items():
        for day, mode in entries:
            destinations[actor,day].append(_MODES[mode])
    unmatched = 0
    for (actor,day,dest,task), count in voids.items():
        if (not watched or count != 1 or destinations.get((actor,day)) != [dest]
                or actor in ('Unknown Empire','<gone>','不明帝国') or re.search(r'[\[\]\x00-\x1f]',actor)):
            unmatched += count
            continue
        lost[task+'转入'+dest]+=1
        local[actor,day].append('撤销'+task)
    changes, returns, uncertain = Counter(), [], 0
    short = []
    alarms, margin, initial = Counter(), Counter(), Counter()
    for actor, entries in modes.items():
        per_day = Counter(day for day,_ in entries)
        for (start,first),(mid,second),(end,last) in zip(entries,entries[1:],entries[2:]):
            if first != last or first == second or end-mid > 90:
                continue
            if any(per_day[t] != 1 for t in (start, mid, end)):
                uncertain += 1
                continue
            path = _MODES[first]+'→'+_MODES[second]+'→'+_MODES[last]
            changes[path] += 1
            seen = []
            for day in (mid, end):
                notes = reasons.get((actor,day), []) + local.get((actor,day), [])
                if notes:
                    seen.append(date(day)+' '+'、'.join(notes))
            short.append((mid,actor,end,path,'，'.join(seen) or '两次切换当天未记录具名警报'))
            if (first,second) == ('emergency','war'):
                cause = '、'.join(reasons[actor,end]) or '未见警报原因'
                alarms[actor, cause] += 1
                band = bands[actor,mid]
                margin[{('exit_thin',):'三个月内有耗尽风险',('exit_clear',):'未见三个月风险'}.get(tuple(band),'无法确认')] += 1
                prior = tuple(bands[actor,mid-30])
                initial[{('first_thin',):'三个月内有耗尽风险',('first_clear',):'未见三个月风险'}.get(prior,'无法确认')] += 1
                returns.append((actor,cause,mid,end))
    output = ['90 天内回到前一状态，按中间状态的持续天数统计　'+_counts(changes)]
    if watched:
        output.append('主状态切换时撤销的在办资格　'+(_counts(lost) if lost else '未记录到撤销')+
                      '。按资格计数，同一次切换可撤销多项。未包含原版在建订单。')
    if unmatched:
        output.append(f'另有 {unmatched} 条撤销记录缺少观察标记或无法与同日同国的唯一状态变更配对，排除。')
    if repeats:
        output.append('同一资源连续告警（同月只记第一项）　'+_counts(repeats)+'。告警本身不代表主状态已改变。')
    if renewed:
        output.append(f'新损失使原危机警戒补足至 60 天 {renewed} 次。')
    if uncertain:
        output.append(f'另有 {uncertain} 段同日多次写入，排除。')
    if short:
        output.append('最近的短期返回。日期为进入及离开中间状态的时间，同行警报只作同日核对。')
        for mid,actor,end,path,note in sorted(short)[-12:]:
            output.append(f'{date(mid)} 至 {date(end)}　{actor}　{path}，持续 {end-mid} 天。{note}。')
    if alarms:
        focus = alarms.most_common(1)[0][0]
        days = [f'{date(mid)} 至 {date(end)}' for a,c,mid,end in returns if (a,c)==focus]
        output.append('解除应急前一个月的战时资源情况　'+_counts(initial))
        output.append(f'应急转常规作战后再次应急共 {sum(alarms.values())} 次。解除应急时的资源情况　'+_counts(margin))
        output.append(f'同国同类警报最多的一组为 {focus[0]}，{focus[1]}，'+ '、'.join(days)+'。')
    return output+['两种战时状态都能进行防御。切换次数不能证明舰队掉头或订单被取消。']


_KEY = re.compile(r'SIHAI(71 PROPOSAL|39 ADVICE \w+|44 (?:STEP|ENACT|REVIEW) \w+|147 WINDOW \w+|194 CIVIL (?:save|push)) (\d+ \d+ \d+ \d+)')
_CHECK = dict(election='选举', succession='换届', project='项目在办', supply='供给优先',
              energy='能量币不高于 350', minerals='矿物不高于 250',
              defence='防御优先', stage='未在筹备或执行阶段', treasury='能量币或矿物月收入不为正',
              reserve='执行期需保留储备', occupied='项目或岗位复查占用', admission='未满足其他首审条件',
              short='仍有投入缺口', civil='内政状态不符', term='任期结束', front='前线紧急',
              opportunity='现有方向缺少机会', naval='军备预算仍有效', unknown='未定位')


def _wait_conflict(records, pos):
    """A delayed vote is single-use. Check even the lines beyond day 279.

    The approval itself can come later. Only resumption, reopening and
    submission must be in the live first-vote window.
    """
    start = records[pos][0]
    path = ('44 STEP input_ready', '44 STEP reopened', '44 STEP submitted')
    step = 0
    revoked = False
    for day, tag, _ in records[pos+1:]:
        if tag in ('44 STEP input_lapsed', '44 STEP withdrawn', '44 STEP direction_ended',
                   '147 WINDOW election', '147 WINDOW succession'):
            revoked = True
        elif tag in path:
            if day-start >= 280:
                return '逾期后出现恢复、复议或提交'
            if revoked:
                return '原案中断后仍有恢复、复议或提交'
            if step == len(path) or tag != path[step]:
                return '恢复、复议或提交有重复或次序不明'
            step += 1
    return None


def plans(rows, withdrawals):
    # The game generates four proposal fields. Do not merge a reused key,
    # invent a recipient for an anonymous line or pair different playthroughs.
    by_key = defaultdict(list)
    for index,(day,msg) in enumerate(rows):
        match = _KEY.fullmatch(msg)
        if match:
            by_key[match[2]].append((day, match[1], index))
    calls = Counter(withdrawals.values())
    result = [f'撤回建议记录 {len(withdrawals)} 条，其中 {calls["sh_mode30_enter"]} 条来自进入或重建主状态的代码。']
    stages, causes, missing = Counter(), Counter(), Counter()
    pending, declined = Counter(), Counter()
    deadlines, elections, released = Counter(), Counter(), Counter()
    naval = Counter()
    enacted = 0
    settled = evidence_borders.completed_waits(rows)
    for key,records in by_key.items():
        tags = [s for _,s,_ in records]
        if '44 STEP annual' not in tags and '44 STEP withdrawn' not in tags:
            continue
        if (len(tags) == 3 and tags[0] == '71 PROPOSAL' and tags[1].startswith('39 ADVICE ')
                and tags[2] == '44 STEP withdrawn' and withdrawals.get(records[-1][2]) == 'sh_mode30_enter'):
            stages['年度评议记录前已撤回'] += 1
            continue
        if tags.count('71 PROPOSAL') != 1 or tags[0] != '71 PROPOSAL' or tags.count('44 STEP annual') != 1:
            missing['提案或年度记录不唯一'] += 1
            continue
        annual = tags.index('44 STEP annual')
        if sum(t.startswith('39 ADVICE ') for t in tags[:annual]) != 1:
            missing['未核实同一建议'] += 1
            continue
        votes = [i for i,s in enumerate(tags) if s.startswith('44 ENACT ')]
        if len(votes)>1 or (votes and votes[0]<annual) or tags.count('44 STEP withdrawn')>1:
            missing['表决或撤回有歧义'] += 1
            continue
        holds = [i for i,t in enumerate(tags) if t.startswith('194 CIVIL ')]
        reason = ''
        if holds:
            hold = holds[0]
            if (len(holds) != 1 or hold <= annual or tags[hold-1] != '44 STEP prerequisites'
                    or records[hold][0] != records[annual][0]):
                missing['军备与首审记录不一致'] += 1
                continue
            reason = '舰材储备' if tags[hold] == '194 CIVIL save' else '集中动员'
            naval[reason+'优先'] += 1
        if '44 REVIEW no_enactment' in tags:
            history = tags[annual:tags.index('44 REVIEW no_enactment')]
            for marker,label in (('hold','已有暂缓标记'), ('reserve_choice','选择保留储备'),
                                 ('defence','防御优先'), ('submitted','已提交未立即通过')):
                if '44 STEP '+marker in history:
                    declined[label] += 1
                    break
            else:
                declined[reason+'优先' if reason else '其他'] += 1
        if '44 STEP withdrawn' in tags:
            at = tags.index('44 STEP withdrawn')
            if withdrawals.get(records[at][2]) == 'sh_mode30_enter':
                if votes and votes[0]<at:
                    stages['撤回前已通过'] += 1
                elif votes:
                    stages['撤回后才见通过'] += 1
                elif '44 STEP submitted' in tags[:at]:
                    stages['已提交未见通过'] += 1
                else:
                    stages['撤回前未见提交'] += 1
        if '44 STEP election_held' in tags:
            held = tags.index('44 STEP election_held')
            if '44 STEP election_review' in tags[held+1:]:
                considered = tags.index('44 STEP election_review', held+1)
                if '44 STEP submitted' in tags[considered+1:]:
                    elections['同一议案提交时仍有换届审查依据'] += 1
                else:
                    elections['未见对应提交'] += 1
            elif '44 STEP reserve_choice' in tags[held+1:]:
                elections['同案选择保留储备'] += 1
            else:
                elections['尚未见同案换届审查'] += 1
        elif '44 STEP election_review' in tags:
            missing['未见换届来源'] += 1
        if '44 STEP input_wait' not in tags:
            continue
        pos = tags.index('44 STEP input_wait')
        start = records[pos][0]
        if tags.count('44 STEP input_wait') > 1 or pos < annual:
            missing['等待记录有歧义'] += 1
            continue
        if reason and (pos != holds[0]+1 or start != records[annual][0]):
            missing['军备与等待记录不一致'] += 1
            continue
        conflict = _wait_conflict(records, pos)
        if conflict:
            missing[conflict] += 1
            continue
        signals = [s for day,s,_ in records[pos+1:] if day-start < 280]
        if reason:
            naval['同案保留首审'] += 1
        if key in settled:
            built = settled[key]
            if built is None or votes or any(i < built and s in ('147 WINDOW election', '147 WINDOW succession')
                                             for _,s,i in records[pos+1:]):
                missing['建站结清依据冲突或不全'] += 1
            else:
                pending['同一前哨已建成，结清等待'] += 1
            continue
        if '44 STEP input_final' in signals:
            at = pos+1+signals.index('44 STEP input_final')
            same_day = [s for d,s,_ in records[at+1:] if d == records[at][0]]
            if signals.count('44 STEP input_final') > 1 or tags.count('44 STEP submitted') > 1:
                missing['重复末次复查或提交'] += 1
                continue
            path = ['44 STEP input_ready','44 STEP reopened','44 STEP submitted']
            steps = [s for s in same_day if s in path]
            if steps == path:
                deadlines['同日提交'] += 1
                if votes and votes[0] > at+1+same_day.index('44 STEP submitted'):
                    deadlines['提交后内部通过'] += 1
            elif steps == path[:2]:
                saved = '44 STEP reserve_choice' in same_day[same_day.index('44 STEP reopened')+1:]
                deadlines['重审选择保留储备' if saved else '重审但未见提交'] += 1
            elif steps == path[:1]:
                deadlines['恢复后未见重审'] += 1
            else:
                missing['末次复查次序不明'] += 1
        checks = [s.split()[-1] for s in signals if s.startswith('147 WINDOW ')]
        if '44 STEP input_ready' in signals and '44 STEP input_lapsed' in signals:
            pending['恢复与失效记录冲突'] += 1
        elif '44 STEP input_ready' in signals:
            ready = signals.index('44 STEP input_ready')
            if '44 STEP reopened' not in signals[ready+1:]:
                pending['恢复后未见重审'] += 1
            else:
                reopened = signals.index('44 STEP reopened', ready+1)
                if '44 STEP submitted' in signals[reopened+1:]:
                    pending['恢复并提交'] += 1
                    if reason:
                        naval['后续同案提交'] += 1
                    # Count at most one earlier hold per proposal. A final
                    # snapshot on the day of the vote is not a prior delay.
                    ready_day = records[pos + 1 + ready][0]
                    earlier = [s.split()[-1] for d,s,_ in records[pos+1:pos+1+ready]
                               if start <= d < ready_day and s in (
                                   '147 WINDOW occupied','147 WINDOW reserve','147 WINDOW admission','147 WINDOW naval')]
                    if earlier:
                        released[_CHECK[earlier[-1]]] += 1
                    submitted = pos + 1 + signals.index('44 STEP submitted', reopened+1)
                    if votes and votes[0] > submitted:
                        enacted += 1
                elif '44 STEP reserve_choice' in signals[reopened+1:]:
                    pending['重审选择保留储备'] += 1
                else:
                    pending['重审未见提交'] += 1
        elif '44 STEP input_lapsed' in signals:
            pending['复查已失效'] += 1
        elif '44 STEP withdrawn' in signals or '44 STEP direction_ended' in signals:
            pending['等待时撤回或换方向'] += 1
        elif {'election','succession'}.intersection(checks):
            pending['选举或继任中止'] += 1
        elif rows[-1][0]-start < 280:
            pending['尚未到期'] += 1
        else:
            # last_* is the final eligible monthly pulse during cooldown.
            # A later routine snapshot may already lack time for a debate.
            final = [s[5:] for s in checks if s.startswith('last_')]
            if not final:
                final = [s.split()[-1] for d,s,_ in records[pos+1:]
                         if 250 <= d-start < 280 and s.startswith('147 WINDOW ')]
            if len(final) == 1 and final[0] in _CHECK and final[0] != 'unknown':
                pending['末月复查受阻，满期未见提交'] += 1
                causes[_CHECK[final[0]]] += 1
            else:
                pending['满期未见提交，末月条件不明'] += 1
    result.append('按同一提案编号核对主状态撤回　'+_counts(stages))
    if declined:
        result.append(f'年度复核时尚未通过 {sum(declined.values())} 项　'+_counts(declined)+'。后续仍可能通过。')
    result.append(f'等候首审的议案 {sum(pending.values())} 项　'+_counts(pending))
    if naval:
        result.append('内政首审为军备让位（各阶段可重叠）　'+_counts(naval)+'。不代表舰船已下单。')
    if pending['恢复并提交']:
        result.append(f'其中提交后见同一提案内部通过 {enacted} 项。不能据此认定建造完成或协议已签。')
    if released:
        result.append('首审条件一度不符，后续同案提交（按最近一次受阻计）　'+_counts(released))
    if deadlines:
        result.append('常规复查间隔内的到期补查（各阶段可重叠）　'+_counts(deadlines))
    if elections:
        result.append('换届时延后首次表决　'+_counts(elections)+'。审查依据仍在不代表改变了投票结果。')
    if causes:
        result.append('末月复查受阻时的首项条件　'+_counts(causes)+'。优先取最后可补查月，否则取等待期最后 30 天的常规复查。不能推断到期当天的情况。')
    if missing:
        result.append('排除的记录组　'+_counts(missing))
    return result


def invitations(rows):
    outcomes = Counter(msg for _,msg in rows if msg.startswith(('SIHAI CONTAINMENT ', 'SIHAI264 INVITATION ')))
    silent = outcomes['SIHAI264 INVITATION unanswered']
    if not silent:
        return []
    return [f"防御邀约未获响应 {silent} 次，另有未找到可询对象 {outcomes['SIHAI CONTAINMENT no eligible partner']} 次。"
            "前者已选定对象，不推断对方的动机或库存。"]


def main():
    parser = ArgumentParser(description=__doc__)
    parser.add_argument('log',type=Path)
    parser.add_argument('--design-errors', action='store_true',
                        help='同时核对该隔离新局同目录的 error.log、受控场景与建国观察时间')
    parser.add_argument('--bid-days',type=int,choices=(120,240),help='按该局实际脚本指定普通谍报提名天数')
    args = parser.parse_args()
    try:
        header,rows,withdrawals = read_campaign(args.log)
        days = args.bid_days
        if any(re.fullmatch(r'SIHAI COLLECTION 1\.1\.0 RC(?:1[6789]|[23][0-9]|4[0123])',s) for _,s in rows):
            if days not in (None,240):
                raise ValueError('RC16 至 RC43 的普通调查提名期限为 240 天')
            days = 240
        print(*header,sep='\n')
        checks = scenario_report(rows, args.log if args.design_errors else None)
        if checks:
            print('\n受控条件', *checks, sep='\n')
        for result in market_receipt248.report(rows) + market_control274.report(rows):
            print('\n市场成交核对',result,sep='\n')
        if any(msg=='SIHAI247 OBS ready' for _,msg in rows):
            import site_funnel247
            try:
                print('\n前哨选址与资金复核', *site_funnel247.report(rows),sep='\n')
            except ValueError as exc:
                print('\n前哨选址与资金复核未通过校验。',exc)
        for title, group in [('决策与执行覆盖', evidence_coverage.report(rows)),
                             ('建国和临时设计', evidence_birth.report(rows, args.log if args.design_errors else None)),
                             ('主状态',stability(rows)), ('计划',plans(rows,withdrawals)),
                             ('外交与记忆',evidence_diplomacy.report(rows)+invitations(rows)),
                             ('调查与派遣',evidence_inquiry.report(rows, days)),
                             ('同向调查复查',evidence_repeats283.report(rows)),
                             ('接壤后的情报',evidence_borders.report(rows)),
                              ('邻国军情的取得与应对',evidence_alert240.report(rows)),
                             ('邻近开发经验',evidence_frontier231.report(rows)),
                             ('前哨与殖民',evidence_colony239.report(rows)),
                             ('性格与军情',evidence_personality.report(rows)),
                             ('军情与舰材实付',evidence_navy286.report(rows)),
                             ('动员与战争',evidence_muster.report(rows))]:
            print('\n'+title)
            if not group:
                print('未见可配对的具名记录。')
            print(*(s.replace('\x1b','').replace('\r','') for s in group), sep='\n')
    except (ValueError,OSError) as exc:
        parser.error(str(exc))


if __name__ == '__main__':
    main()
