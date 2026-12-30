"""Read an isolated RC38–43 game.log and Mac plugin.log. Never open a save."""
from argparse import ArgumentParser
from collections import Counter
from pathlib import Path
import re
import sys

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
from review_decisions import read_campaign
from evidence_borders import _TICKET, _BID, _BUILT, _SELECT

RUN = re.compile(r'SIHAI233 RUN ([1-9][0-9]{15}) ((?:claim-)?(?:once|control))')
SITE = re.compile(r'SIHAI233 SITE ([1-9][0-9]{15}) ([0-9a-v]) '+_TICKET+r' / (.+?) / (.+)')
LINE = re.compile(r'\b(SH_GROW|SH_SITE|SH_SURVEY|SH_CLAIM|SH_ACTION|SH_TRIAL|SH_MUSTER|SIHAI BATCH) (.*)$')


def need(condition, why):
    if not condition:
        raise ValueError(why)


def one(rows, what):
    need(len(rows) == 1, f'{what} 需要唯一记录，实际 {len(rows)} 条')
    return rows[0]


def native(path):
    need(path.is_file() and not path.is_symlink(), '请指定本轮插件日志普通文件')
    with path.open(encoding='utf-8-sig', newline='') as stream:
        for i, line in enumerate(stream, 1):
            if not (m := LINE.search(line.rstrip())):
                continue
            if m[1] == 'SIHAI BATCH' and not m[2].startswith('mode='):
                continue
            parts = m[2].split()
            need(line.endswith('\n') and all(x.count('=') == 1 for x in parts),
                 f'插件记录第 {i} 行不完整')
            fields = dict(x.split('=') for x in parts)
            need(len(fields) == len(parts), f'第 {i} 行字段重复')
            yield m[1], fields


def witness(rows, run, slot, claim, treatment):
    sites = [(i, day, site) for i, (day, msg) in enumerate(rows)
             if (site := SITE.fullmatch(msg)) and site[2] == slot]
    i, day, site = one(sites, '本局目标编号')
    _, _, ticket, actor, star = site.groups()
    need(site[1] == run and all(x.strip() and ' / ' not in x and '[' not in x for x in (actor,star)),
         '目标编号或显示名无效')
    kind = 'claim' if claim else 'post'
    pr = one([j for j, (_, msg) in enumerate(rows) if msg == f'SIHAI44 PROJECT {kind} {ticket}'], '同一提案')
    if claim:
        need(i < pr and rows[pr][0] == day, '宣称编号登记顺序不符')
        return actor, star, None
    def events(pattern):
        return [(j, d, m) for j, (d, line) in enumerate(rows)
                if (m := pattern.fullmatch(line)) and m[1] == ticket]
    b, date, bid = one(events(_BID), '前哨提案')
    s, select_day, select = one(events(_SELECT), '国家选址')
    # The council can choose a day or more after the proposal. Preserve
    # the original lifetime rather than starting a second 90-day period.
    need(b < pr < s < i and date == rows[pr][0] and select_day == day and 0 <= day-date < 90
         and bid.group(3,4) == select.group(2,3) == (actor,star)
         and 0 <= int(bid[2]) <= 1000 and int(bid[2]) % 250 == 0, '选址未通过同一提案核对')
    results = events(_BUILT)
    if results:
        k, end, built = one(results, '目标建成')
        need(k > i and 0 <= end-date < 359 and built.group(2,3) == (actor,star), '建成对象或时间不一致')
    return actor, star, bool(results) if treatment else None


def analyze(game, plugin, *, validated=None, joint=False):
    _, rows, _ = read_campaign(game, require_new_trial=True)
    need(any(s in ('SIHAI COLLECTION 1.1.0 RC38', 'SIHAI COLLECTION 1.1.0 RC39', 'SIHAI COLLECTION 1.1.0 RC40', 'SIHAI COLLECTION 1.1.0 RC41', 'SIHAI COLLECTION 1.1.0 RC42', 'SIHAI COLLECTION 1.1.0 RC43') for _,s in rows), '仅支持 RC38 至 RC43 新局')
    run, arm = one([m.groups() for _,s in rows if (m := RUN.fullmatch(s))], '隔离场景')
    if joint:
        from read_growth243 import compare
        need(not arm.startswith('claim-'), '联合测试只接受工程船场景')
        # A partial or foreign native record must never count as a result.
        # Preserve independent game.log evidence and keep the CLI failure.
        try:
            engineering = compare(rows, native(plugin), validated=validated)
        except (OSError, KeyError, ValueError) as error:
            engineering = [f'本项无法验收。{error}']
        return joint_report(rows, game, run, engineering)
    claim = arm.startswith('claim-')
    if not claim and any(s=='SIHAI COLLECTION 1.1.0 RC43' for _,s in rows):
        from read_growth243 import compare
        return compare(rows, native(plugin), validated=validated)
    trial = arm.endswith('once')
    mode = 'once' if trial else 'control'
    tag = 'SH_CLAIM' if claim else 'SH_SITE'
    header = arm if claim else 'frontier-'+arm
    reasons = Counter()
    actions, decisions, gaps = [], [], set()
    started = ready = False
    window = None
    for kind, f in native(plugin):
        if kind == 'SIHAI BATCH':
            need(not started and f == dict(mode=header, version='9281', schema='6'), '插件场景重复或不一致')
            started = True
            continue
        need(started and kind not in ('SH_TRIAL','SH_MUSTER') and f.get('run', run) == run,
             '插件未启动、局号不符或混有其他试验')
        if kind == tag and 'ready' in f:
            need(not ready and f == dict(ready='1',run=run,mode=mode), '试验未就绪或重复加载')
            ready = True
        elif ready and kind == 'SH_SITE' and 'window' in f:
            need(window is None and int(f['window']) > 0, '批次起点无效')
            window = int(f['window'])
        elif ready and kind == 'SH_SITE' and 'pass' in f:
            reasons[f['pass']] += 1
        elif window and kind == 'SH_ACTION' and 'gap' in f:
            gaps.add(f['tick'])
        else:
            need(window and f['run'] == run and int(f['tick']) >= window, '试验批次不完整')
            if kind == 'SH_ACTION':
                if f['after'] == '1':
                    actions.append(f)
            elif kind == tag and (claim or f['choice'] in ('changed','control')):
                decisions.append(f)
            elif kind == tag and not claim and f['old'] == f['returned']:
                reasons[f['choice']] += 1
            else:
                raise ValueError('未识别的选择或不同场景')
    need(ready and window, '缺少插件就绪记录或 AI 批次起点')
    if not decisions:
        need(not actions, '有后续请求，缺少对应选择')
        return [f'未取得可比较的选择。记录到的原因标记 {dict(reasons)}，不推算发生频率。']
    f = one(decisions, '本轮比较')
    actor, star, built = witness(rows,run,f['slot'],claim,trial)
    def handle(field):
        need(f[field].isdecimal() and 0 <= int(f[field]) < 0xffffffff, '无效对象编号')
        return f[field]
    country = handle('country')
    report = [f'本局 {arm}，{actor} → {star}，批次 {f["tick"]}。']
    if claim:
        before = int(f['old'])
        step = min(10,max(1,before//400000))*100000 if trial else 0
        need(f['mode'] == mode and 100000 <= before <= 100000000000
             and int(f['returned']) == before+step, '宣称增量不符')
        report.append(f'宣称评分原始单位 {before} → {before+step}。未比较最终名次。')
        kind, subject, fleet = 'AddSystemClaim',handle('system'),str(0xffffffff)
    else:
        old, wanted = handle('old'), handle('wanted')
        need(f['choice'] == ('changed' if trial else 'control') and old != wanted
             and f['returned'] == (wanted if trial else old)
             and 2 <= int(f['finalists']) <= min(64,int(f['open'])) and int(f['open']) <= int(f['checked'])
             and f['seen'] == f['admitted'] == f['qualified'] == '1', '原选址、目标或候选资格不一致')
        report.append(f'游戏原选 {old}，四海提名 {wanted}，实际返回 {f["returned"]}。')
        kind, subject, fleet = 'FleetBuildOrbitalStation',handle('planet'),handle('fleet')
    matches = [a for a in actions if a['tick'] == f['tick'] and a['kind'] == kind
               and a['country'] == country and a['subject'] == subject and a['fleet'] == fleet]
    if len(matches) == 1 and f['tick'] not in gaps:
        report.append('同批同线程在比较后收到一条同对象的 AI 待办。')
    else:
        report.append('缺少唯一、完整的同对象待办证据。')
    if built is not None:
        report.append('同票同星有建成记录。' if built else '尚未见同票同星建成。')
    report.append('未核对实际扣款、正式派遣或唯一订单归属。')
    return report


def joint_report(rows, game, run, engineering):
    """Reuse a single observation stream. Never turn missing coverage into a pass."""
    import review_decisions as review
    import site_funnel247
    counts = Counter(s for _, s in rows)
    markers = ('SIHAI228 SUITE', 'SIHAI246 READY '+run, 'SIHAI247 OBS ready',
               'SIHAI248 MARKET ready', 'SIHAI248 CHART_DAYS 600', 'SIHAI249 OBS ready')
    missing = [' '.join(m.split()[:2]) for m in markers if counts[m] != 1]
    report = [f'联合观察　{review.date(rows[0][0])} 至 {review.date(rows[-1][0])}。'
              '受控检查、自然选择与实际结果分别统计。']
    if missing:
        report.append('标记缺失或重复，相关项目不能验收。'+'、'.join(missing))
    # A missing display name can invalidate a named proposal. It should
    # not erase an independently verified engineering receipt with IDs.
    for name, read in (
        ('开局检查', lambda: review.scenario_report(rows, game)),
        ('工程船', lambda: engineering),
        ('各国自然行为', lambda: review.evidence_coverage.report(rows)),
        ('军情与常规造舰预算', lambda: review.evidence_personality.navy_reads(rows)),
        ('前哨评议与预算', lambda: site_funnel247.report(rows)),
        ('建成和殖民', lambda: review.evidence_colony239.report(rows)),
        ('开发经验', lambda: review.evidence_frontier231.report(rows)),
        ('市场', lambda: review.market_receipt248.report(rows)),
        ('情报与谍报', lambda: review.evidence_inquiry.report(rows, 240)),
    ):
        try:
            lines = read()
        except ValueError as error:
            lines = [f'本项无法验收。{error}']
        report.extend(['',name,*(lines or ['未见可核对的记录。'])])
    return report


def joint_failed(lines):
    return any(s.startswith(('本项无法验收。','标记缺失或重复，',
                             'PERSONA　未通过','INTEL　未通过','MEMORY　未通过')) for s in lines)


if __name__ == '__main__':
    p = ArgumentParser(description=__doc__)
    p.add_argument('game', type=Path)
    p.add_argument('plugin', type=Path)
    p.add_argument('--joint', action='store_true', help='按同一局工程对照或单次改选记录核对其他项目')
    args = p.parse_args()
    try:
        lines = analyze(args.game,args.plugin,joint=args.joint)
        print(*lines,sep='\n')
        if args.joint and joint_failed(lines):
            p.exit(1)
    except (OSError, ValueError, KeyError) as error:
        p.exit(1, f'无法归因。{error}\n')
