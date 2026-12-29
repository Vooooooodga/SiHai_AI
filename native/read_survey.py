"""核对 RC40 或 RC41 隔离新局的科研船提名、原版排序、实际首选与待办。只读两份日志。"""
from argparse import ArgumentParser
from collections import Counter
from pathlib import Path
import re
import sys

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parent))
from read_frontier import native, need, one, read_campaign
from evidence_coverage import _pair

RUN = re.compile(r'SIHAI233 RUN ([1-9][0-9]{15}) survey-(once|control)')
PAIR = re.compile(r'SIHAI237 PAIR ([1-9][0-9]{15}) ([0-9a-v]) (.+)')
IDENTITY = ('tick','run','slot','country','fleet')


def nominations(rows, run):
    slots = {}
    for i, (day,line) in enumerate(rows):
        if not line.startswith('SIHAI237 '):
            continue
        if line == 'SIHAI237 FULL':
            continue
        match = PAIR.fullmatch(line)
        need(match and match[1] == run and match[2] not in slots and _pair(match[3]),
             '国家、船或星系标记无效，或本局编号重用')
        need(i+1 < len(rows) and rows[i+1] == (day,'SIHAI234 PICK '+match[3]),
             '同日未找到对应提名')
        slots[match[2]] = (i+1, day, match[3])
    return slots


def outcome(rows, ticket):
    idx, day, names = ticket
    actor, _ = _pair(names)
    scan = False
    for d,s in rows[idx+1:]:
        if d-day >= 360:
            break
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
    need(any(s in ('SIHAI COLLECTION 1.1.0 RC40','SIHAI COLLECTION 1.1.0 RC41') for _,s in rows), '需要 RC40 或 RC41 合集新局')
    run, mode = one([m.groups() for _,s in rows if (m := RUN.fullmatch(s))], '勘测试验')
    slots = nominations(rows, run)
    reasons, gaps = Counter(), set()
    bids, returns, requests = [], [], []
    started = ready = False
    window = None
    for kind,f in events:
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
            reasons[f['pass']] += 1
        elif window and kind == 'SH_ACTION' and 'gap' in f:
            gaps.add(f['tick'])
        else:
            need(window and f.get('run') == run and int(f['tick']) >= window, '混入其他局或试验')
            if kind == 'SH_ACTION':
                need(f['after'] in ('0','1'), '缺少请求阶段')
                if f['after'] == '1' and f['kind'] == 'FleetSurveyDepositHolder':
                    requests.append(f)
                continue
            need(kind == 'SH_SURVEY' and f['slot'] in slots, '没有对应提名')
            if 'choice' in f:
                if f['choice'] in ('changed','control'):
                    bids.append(f)
                else:
                    need(f['choice'] in ('absent','agreed','too_far','stale','permit_or_shutdown')
                         and f['original'] == f['result'], '未许可的改选')
                    reasons[f['choice']] += 1
            else:
                need('return' in f and f['tested'] in ('0','1'), '缺少返回记录')
                if f['tested'] == '1':
                    returns.append(f)
                elif f['ranked'] == '0':
                    reasons['no_sort'] += 1
    need(ready and window, '没有进入原生勘测观察窗口')
    report = [f'本局已配对 {len(slots)} 个提名。跳过原因（部分只记首次） {dict(reasons)}。']
    if not bids:
        need(not returns and not requests, '有返回或待办却缺排序记录')
        return report + ['没有符合对照条件的排序，不能判为已改选。']
    f = one(bids,'唯一一次比较')
    returned = one(returns,'原版勘测函数返回')
    need(all(f[k] == returned[k] for k in IDENTITY) and returned['ranked'] == '1',
         '原生返回不属于同一次排序')
    change = mode == 'once'
    score, proposed = int(f['score']), int(f['proposed'])
    need(all(str(int(f[k])) == f[k] and 0 <= int(f[k]) < 2**32-1
             for k in ('country','fleet','original','target')) and
         2 <= int(f['rank']) <= int(f['count']) <= 256 and
         0 < proposed <= score < 2**31 and 4*proposed >= 3*score and
         f['original'] != f['target'] and f['choice'] == ('changed' if change else 'control') and
         f['result'] == (f['target'] if change else f['original']), '排序或首选读回不符合试验约定')
    ticket = slots[f['slot']]
    report.append(f"{ticket[2]}，原首选 {f['original']}（{score} 分），提名 {f['target']}（第 {f['rank']}，"
                  f"{proposed} 分），排序后首选 {f['result']}。")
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
