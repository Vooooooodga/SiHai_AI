"""核对 RC40 至 RC43 隔离新局的科研船提名、原版排序、实际首选与待办。只读两份日志。"""
from argparse import ArgumentParser
from collections import Counter
from pathlib import Path
import re
import sys

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parent))
from read_frontier import native, need, one, read_campaign
from evidence_coverage import _pair
from evidence_borders import normalize_survey

RUN = re.compile(r'SIHAI233 RUN ([1-9][0-9]{15}) survey-(once|control)')
PAIR = re.compile(r'SIHAI237 PAIR ([1-9][0-9]{15}) ([0-9a-v]) (.+)')
UNPAIRED = re.compile(r'SIHAI237 UNPAIRED ([1-9][0-9]{15}) ([0-9a-v])')
IDENTITY = ('tick','run','slot','country','fleet')
OPTION_FIELDS = set(IDENTITY) | {'option','score','rank','traits'}
SKIP = {'absent','agreed','too_far','stale','permit_or_shutdown'}


def _int(fields, key, low=0, high=2**32-2):
    raw = fields.get(key,'')
    need(re.fullmatch(r'0|-?[1-9][0-9]{0,9}',raw) and low <= int(raw) <= high,
         f'字段 {key} 缺失、越界或格式错误')
    return int(raw)


def _bonus(traits, persona):
    if not traits & 1:
        return 0
    # Separate local evidence from the extra contribution of personality.
    base = 2 if traits & 2 else 1
    shelter = bool(traits & 2 and persona & 5)
    outlet = bool(traits & 4 and persona & 2 and not persona & 4)
    return min(4,base+2*shelter+2*outlet)


def verify_options(f, options):
    """Recompute both rankings from the same unmodified, sparsely logged shortlist."""
    count = _int(f,'count',2,256)
    need(len(options) == _int(f,'locals',1,count), '地形候选记录缺失或重复')
    persona = _int(f,'persona',0,7)
    original, target = _int(f,'original'), _int(f,'target')
    # Unmarked entries keep their native score. None can outrank rank 1
    # without a bonus, even where the original list contains a tie.
    best = _int(f,'score',1,2**31-1)
    ranks, systems = {}, set()
    for row in options:
        need(set(row)==OPTION_FIELDS and all(row[k]==f.get(k) for k in IDENTITY),
             '地形候选不属于同一次排序')
        rank = _int(row,'rank',1,count)
        system = _int(row,'option')
        score = _int(row,'score',-2**31,best)
        traits = _int(row,'traits',1,7)
        need(rank not in ranks and system not in systems and traits & 1, '重复名次、重复星系或无效地形')
        need((rank==1)==(system==original) and (rank!=1 or score==best), '原版第一名不一致')
        ranks[rank] = (system,score,traits)
        systems.add(system)
    ranks.setdefault(1,(original,best,0))
    ordered = [ranks[rank] for rank in sorted(ranks)]
    need(all(a[1]>=b[1] for a,b in zip(ordered,ordered[1:])), '原版名次和得分冲突')
    nominated = ranks.get(_int(f,'rank',2,count))
    need(nominated and nominated[:2]==(target,_int(f,'proposed',1,best)), '提名缺少对应地形与原分')

    def winner(context):
        # max keeps the first equal key, in original rank order.
        return max((r for r in ordered if r[1]>0),key=lambda r:r[1]*(8+_bonus(r[2],context)))[0]

    neutral, leader = winner(0), winner(persona)
    need(neutral==_int(f,'neutral') and leader==_int(f,'leader')==target and leader!=original,
         '去除性格或计入性格的首选未通过重算')
    prior = winner(persona & ~4)
    memory = (f'保留性格、去掉战败记忆时首选 {prior}。'
              + ('战败记忆改变了首选。' if prior != leader else '战败记忆未改变首选。')
              if persona & 4 else '')
    return (f"局部候选 {len(options)} 个，只有地形时首选 {neutral}，加入性格后首选 {prior}。"
            + ('重算时性格改变了首选。' if neutral!=prior else '重算时性格未改变首选。')
            + memory + ('本次只看地形也会选中提名。' if neutral==leader else ''))


def nominations(rows, run):
    slots, rejected = {}, set()
    for i, (day,line) in enumerate(rows):
        if not line.startswith('SIHAI237 '):
            continue
        if line == 'SIHAI237 FULL':
            continue
        if (miss := UNPAIRED.fullmatch(line)):
            need(miss[1] == run and miss[2] not in rejected and miss[2] not in slots,
                 '未配对记录局号不符或编号重复')
            rejected.add(miss[2])
            continue
        match = PAIR.fullmatch(line)
        need(match and match[1] == run and match[2] not in slots and match[2] not in rejected and _pair(match[3]),
             '国家、船或星系标记无效，或本局编号重用')
        need(i+1 < len(rows) and rows[i+1] == (day,'SIHAI234 PICK '+match[3]),
             '同日未找到对应提名')
        slots[match[2]] = (i+1, day, match[3])
    return slots, len(rejected)


def outcome(rows, ticket):
    idx, day, names = ticket
    actor, _ = _pair(names)
    scan = False
    for d,s in rows[idx+1:]:
        if d-day >= 360:
            break
        s = normalize_survey(s)
        if s.startswith('SIHAI234 PICK '+actor+' / '):
            return '同国出现新提名，后续无法归因。'
        if s == 'SIHAI234 SCAN '+names:
            scan = True
        if s == 'SIHAI234 DONE assigned '+names:
            return '提名船完成整星勘测。' + ('另有到场命令记录。' if scan else '月度抽查未见到场命令。')
        if s == 'SIHAI234 DONE other '+names:
            return '其他船完成勘测。'
        if s.startswith('SIHAI234 RELEASE ') and (' '+actor+' / ') in s:
            return '提名已释放，原因 '+s.split()[2]+'。'
    return '见同船到场勘测，未见整星完成。' if scan else '没有足够的同船到场证据。'


def analyze(game, plugin):
    _, rows, _ = read_campaign(game, require_new_trial=True)
    return compare(rows, native(plugin))


def compare(rows, events):
    version = one([s for _,s in rows if s.startswith('SIHAI COLLECTION ')],'合集标记')
    need(re.fullmatch(r'SIHAI COLLECTION 1\.1\.0 RC4[0123]',version), '需要 RC40 至 RC43 合集新局')
    if version.endswith('RC43'):
        from read_growth243 import compare as growth
        return growth(rows, events)
    current = version.endswith('RC42')
    skips = SKIP | {'local_tie','other_local','missing_map'} if current else SKIP
    run, mode = one([m.groups() for _,s in rows if (m := RUN.fullmatch(s))], '勘测试验')
    slots, rejected = nominations(rows, run)
    reasons, gaps = Counter(), set()
    bids, returns, requests = [], [], []
    unsorted_success, ordinary = Counter(), Counter()
    def same_ship(event):
        return tuple(event[k] for k in ('tick', 'country', 'fleet'))
    options, comparison = [], None
    started = ready = False
    window = None
    for kind,f in events:
        if options:
            need(kind=='SH_SURVEY' and ('option' in f or f.get('choice') in ('changed','control')),
                 '地形记录与最终比较没有连续出现')
        if kind == 'SIHAI BATCH':
            need(not started and f == dict(mode='survey-'+mode,version='9281',schema='6'),
                 '插件模式重复或不一致')
            started = True
        elif kind == 'SH_SURVEY' and 'ready' in f:
            need(started and not ready and f == dict(ready='1',run=run,mode=mode), '勘测试验未就绪')
            ready = True
        elif ready and kind == 'SH_SITE' and 'window' in f:
            need(window is None and int(f['window']) > 0, '批次起点无效')
            window = int(f['window'])
        elif ready and kind == 'SH_SURVEY' and 'pass' in f:
            need(set(f)=={'pass'}, '勘测跳过记录格式不符')
            reasons[f['pass']] += 1
        elif window and kind == 'SH_ACTION' and 'gap' in f:
            gaps.add(f['tick'])
        else:
            tick = f.get('tick','')
            need(window and f.get('run')==run and re.fullmatch(r'[1-9][0-9]*',tick)
                 and int(tick)>=window, '混入其他局或试验')
            if kind == 'SH_ACTION':
                need(f['after'] in ('0','1'), '缺少请求阶段')
                if f['after'] == '1' and f['kind'] == 'FleetSurveyDepositHolder':
                    need(not current or returns, '勘测待办缺少此前的原生比较返回')
                    requests.append(f)
                elif f['kind'] == 'FleetSurveyDepositHolder' and f.get('subject','') not in ('',str(2**32-1)):
                    ordinary[same_ship(f)] += 1
                continue
            need(kind == 'SH_SURVEY' and f.get('slot') in slots, '没有对应提名')
            if 'option' in f:
                need(current and len(options)<256 and not bids and set(f)==OPTION_FIELDS,
                     '地形候选数量、格式或版本不符')
                options.append(f)
            elif 'choice' in f:
                if f['choice'] in ('changed','control'):
                    if current:
                        comparison = verify_options(f, options)
                        options.clear()
                    bids.append(f)
                else:
                    need(f['choice'] in skips
                         and f['original'] == f['result'], '未许可的改选')
                    reasons[f['choice']] += 1
            else:
                need('return' in f and f['tested'] in ('0','1'), '缺少返回记录')
                if f['tested'] == '1':
                    need(not current or bids, '原生返回缺少此前的比较记录')
                    returns.append(f)
                elif f['ranked'] == '0':
                    reasons['no_sort'] += 1
                    if f['return']=='1':
                        unsorted_success[same_ship(f)] += 1
    need(ready and window and not options, '没有进入原生勘测观察窗口或候选记录被截断')
    report = [f'本局已配对 {len(slots)} 个提名，未配对 {rejected} 个。跳过原因（部分只记首次） {dict(reasons)}。']
    if unsorted_success:
        pairs = sum(n == ordinary[key] == 1 and key[0] not in gaps
                    for key,n in unsorted_success.items())
        report.append(f'有 {sum(unsorted_success.values())} 次返回 1 却未记录排序，'
                      f'其中 {pairs} 次同批次同国同船有唯一普通勘测待办。未计入四海改选。')
    if not bids:
        need(not returns and not requests, '有返回或待办却缺排序记录')
        return report + ['没有符合对照条件的排序，不能判为已改选。']
    f = one(bids,'唯一一次比较')
    returned = one(returns,'原版勘测函数返回')
    need(all(k in f and f[k] == returned.get(k) for k in IDENTITY) and returned.get('ranked') == '1',
         '原生返回不属于同一次排序')
    change = mode == 'once'
    score, proposed = int(f['score']), int(f['proposed'])
    need(all(str(int(f[k])) == f[k] and 0 <= int(f[k]) < 2**32-1
             for k in ('country','fleet','original','target')) and
         2 <= int(f['rank']) <= int(f['count']) <= 256 and
         0 < proposed <= score < 2**31 and (current or 4*proposed >= 3*score) and
         f['original'] != f['target'] and f['choice'] == ('changed' if change else 'control') and
         f['result'] == (f['target'] if change else f['original']), '排序或首选读回不符合试验约定')
    ticket = slots[f['slot']]
    report.append(f"{ticket[2]}，原首选 {f['original']}（{score} 分），提名 {f['target']}（第 {f['rank']}，"
                  f"{proposed} 分），排序后首选 {f['result']}。")
    if comparison:
        report.append(comparison + ('试验组已调整一次顺序。' if change else '对照组保留了原版顺序。'))
    if f['tick'] in gaps or len(requests) != 1:
        report.append('缺少唯一、完整的勘测待办。')
    else:
        a = requests[0]
        need(all(a[k] == f[k] for k in ('tick','run','country','fleet')), '待办属于其他批次、国家或船')
        if a['subject'] == f['result']:
            report.append('同次调用提交了指向排序后首选的同船待办。')
        elif a['subject'] == str(2**32-1):
            report.append('待办没有有效的整星编号，不能确认目标。')
        else:
            report.append(f"同船待办指向 {a['subject']}，与排序后首选不符。")
    return report + [outcome(rows,ticket), '待办、实际勘测和前哨建成分别验收。原首选也可能在后续校验时被淘汰。']


if __name__ == '__main__':
    parser = ArgumentParser(description=__doc__)
    parser.add_argument('game', type=Path)
    parser.add_argument('plugin', type=Path)
    args = parser.parse_args()
    try:
        print(*analyze(args.game,args.plugin),sep='\n')
    except (OSError, ValueError, KeyError) as error:
        parser.exit(1, f'无法归因。{error}\n')
