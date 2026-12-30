"""Replay a single RC43 frontier control using only validated, complete ballots."""
from argparse import ArgumentParser
from collections import Counter, defaultdict
from pathlib import Path
import sys

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'native'))
from read_frontier import analyze
from read_growth243 import score


DIMENSIONS = ((1,'谨慎'),(2,'进取'),(4,'战败记忆'))


def _effect(before, after):
    """Two disjoint classifications: the score vector and its set of maxima."""
    shifts = {b-a for a,b in zip(before,after)}
    if len(shifts)==1:
        delta = shifts.pop()
        change = 'zero' if not delta else 'plus' if delta>0 else 'minus'
    else:
        # A positive ratio of raw scores preserves every rank. Do not
        # fit an affine map to just two points or compare rounded ratios.
        x,y = next(((a,b) for a,b in zip(before,after) if a),(0,0))
        scaled = x*y>0 and all(x*b==y*a for a,b in zip(before,after))
        change = 'scale' if scaled else 'margin'

    def top(values):
        m = max(values)
        return {i for i,v in enumerate(values) if v==m}
    old,new = top(before),top(after)
    if len(old)==len(new)==1:
        result = 'same' if old==new else 'flip'
    elif len(new)==1:
        result = 'break'
    elif len(old)==1:
        result = 'make'
    else:
        result = 'tie' if old==new else 'retie'
    return change,result


def _toggle(ballot, bit):
    """Keep every other flag and every observed system fixed."""
    actual = int(ballot.choice['persona'])
    immediate = any(v[2]&4 for _,v in ballot.sites)
    def vector(mask):
        return [score(False,*view,mask,immediate=immediate) for _,view in ballot.sites]
    return _effect(vector(actual),vector(actual ^ bit))


def _habitat_test(views, mask):
    """Paired S2.5 versus H10, both doubled to avoid fractional comparisons."""
    expand = bool(mask & 2) and not mask & 4
    protect = bool(mask & 5)
    delta = 5*(int(expand)-int(protect))
    immediate = any(v[2]&4 for v in views)
    before = [2*score(False,*v,mask,immediate=immediate) for v in views]
    after = [s+(delta if v[2]&4 else 0) for s,v in zip(before,views)]
    return _effect(before,after)


def _line(direction, effects):
    n = len(effects)
    if not n:
        return f'  {direction}没有可比局面，证据不足。'
    shifts,results = (Counter(axis) for axis in zip(*effects))
    unique = results['same']+results['flip']
    flip = f"{results['flip']}/{unique}" if unique else '无双方唯一首选，证据不足'
    return (f"  {direction}共 {n} 种局面。分数不变 {shifts['zero']}，共同加分 {shifts['plus']}，"
            f"共同减分 {shifts['minus']}，等比缩放 {shifts['scale']}，非等比改变分差 {shifts['margin']}。"
            f"唯一首选翻转 {flip}，打破并列 {results['break']}，造成并列 {results['make']}，"
            f"仍并列 {results['tie']+results['retie']}（并列成员变化 {results['retie']}）。")


def report(game, plugin):
    """Do not echo the upstream per-actor report, campaign IDs or locations."""
    if plugin.name!='plugin.log':
        raise ValueError('请选择 plugin.log')
    ballots = []
    analyze(game,plugin,validated=ballots)
    if any(b.choice['choice']!='control' for b in ballots):
        raise ValueError('只接受工程船对照组')
    groups = defaultdict(list)
    for b in ballots:
        if b.comparable:
            f = b.choice
            groups[f['country'],f['persona'],f['original'],b.sites].append(b)
    scenes = [g[0] for g in groups.values()]
    matched = sum(any(b.matched for b in g) for g in groups.values())
    full = sum(b.complete for b in ballots)
    lines = [
        f'工程船对照共 {len(ballots)} 组，候选全覆盖 {full} 组，原选可比 {sum(map(len,groups.values()))} 组。'
        f'按同国、同原选、同标记和相同候选去重后 {len(scenes)} 种局面，其中原选有待办回执 {matched} 种。'
    ]
    if not scenes:
        return lines+['缺少完整且原选可核对的对照局面，证据不足。']

    features = (('已知边界增量',lambda a,b,t:b-a), ('未知出口',lambda a,b,t:bool(t&1)),
                ('风险',lambda a,b,t:bool(t&2)), ('确认宜居',lambda a,b,t:bool(t&4)))
    def varying(feature):
        return sum(len({feature(*view) for _,view in b.sites})>1 for b in scenes)
    lines.append('同局面候选之间存在差异的次数为'+'、'.join(
        f'{name} {varying(feature)}' for name,feature in features)+'。')
    lines.append('至少一个候选有对应标记的局面为'+'、'.join(
        f'{name} {sum(any(feature(*v) for _,v in b.sites) for b in scenes)}'
        for name,feature in features[1:])+'。')
    for bit,name in DIMENSIONS:
        off,on = [],[]
        for b in scenes:
            (off if int(b.choice['persona'])&bit else on).append(_toggle(b,bit))
        lines.append(f'{name}有标记 {len(off)} 种，缺该标记 {len(on)} 种。')
        lines.append(_line('只移除该项，',off))
        lines.append(_line('假设只添加该项，',on))
    lines.append('每次只切换一项。等比缩放按正比例核对，虽改变分差大小但不改排名。'
                 '翻转分母只含前后各有唯一最高分的局面，并列不按输入顺序强判。')
    tests = [_habitat_test([v for _,v in b.sites],int(b.choice['persona'])) for b in scenes]
    lines.append(_line('离线试验，保留实际性格，只调整已知宜居价值 ±2.5 分，',tests))
    lines.append('这是对照日志中的四海评分反事实。待办回执只对应游戏原选，不能据此推断真实改派、建站或胜率。')
    return lines


def main():
    parser = ArgumentParser(description='复盘单局工程船对照，逐项切换谨慎、进取和战败记忆。')
    parser.add_argument('game',type=Path,metavar='game.log')
    parser.add_argument('plugin',type=Path,metavar='plugin.log')
    args = parser.parse_args()
    try:
        lines = report(args.game,args.plugin)
    except (ValueError,OSError):
        parser.exit(1,'需要同一局完整的工程船对照日志，无法通过校验。\n')
    print('\n'.join(lines))


if __name__=='__main__':
    main()
