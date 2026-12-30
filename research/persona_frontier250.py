"""Anonymous upper bounds for engineering choices with the local survey held fixed."""
from argparse import ArgumentParser
from collections import Counter, defaultdict
from pathlib import Path
import sys

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "native"))
from read_frontier import native, read_campaign
from read_growth243 import RUN, compare, score


def scenes(game, plugin):
    """Use the trial validator and discard all identifiers immediately after grouping."""
    if game.name != "game.log" or plugin.name != "plugin.log":
        raise ValueError
    _, rows, _ = read_campaign(game, require_new_trial=True)
    if [m[2] for _, line in rows if (m := RUN.fullmatch(line))] != ["control"]:
        raise ValueError
    ballots = []
    compare(rows, native(plugin), validated=ballots)
    groups = defaultdict(list)
    for b in ballots:
        if b.comparable:
            f = b.choice
            groups[f["country"], f["persona"], f["original"], b.sites].append(b)
    if not groups:
        raise ValueError
    return len(ballots), [(tuple(v for _, v in group[0].sites), int(group[0].choice["persona"]),
                           any(b.matched for b in group), len(group)) for group in groups.values()]


def features(view):
    """Each coordinate is oriented so that larger is better."""
    own, opened, flags = view
    return ((flags >> 2) & 1, own - opened, -(flags & 1), -((flags >> 1) & 1))


def top(scores):
    best = max(scores)
    return frozenset(i for i, value in enumerate(scores) if value == best)


def vectors(views, mask):
    return {p: tuple(score(False, *v, (mask & 4) | p) for v in views) for p in range(4)}


def transitions(rows, bit):
    """Toggle one bit at both values of the other, count each effect at most once."""
    effects = set()
    for p in (0, 3 ^ bit):  # other personality bit off, then on
        low, high = rows[p], rows[p | bit]
        if len({b - a for a, b in zip(low, high)}) > 1:
            effects.add("分差")
        a, b = top(low), top(high)
        if a != b:
            effects.add("首位集合")
            if len(a) > 1 and len(b) == 1:
                effects.add("破平")
            elif len(b) > 1 and len(a) == 1:
                effects.add("造平")
            elif len(a) == len(b) == 1:
                effects.add("换首")
    return effects


def examine(views, mask):
    if any(v[2] & 8 for v in views):
        raise ValueError("This four-factor analysis predates measured routes")
    rows = vectors(views, mask)
    actual = top(rows[mask & 3])
    alternatives = set(map(top, rows.values()))
    strict = {s for s in alternatives if len(s) == 1}
    changed = len(actual) == 1 and bool(strict - {actual})
    data = list(map(features, views))
    # Coordinate-wise maxima attained by one option imply dominance for
    # every strictly increasing aggregation. Identical winners stay tied.
    ideal = tuple(map(max, zip(*data)))
    fixed = data.count(ideal)
    kind = "占优" if fixed == 1 else "同值" if fixed else "权衡"
    # A lower-bound witness, not a proposed game coefficient. If it reaches
    # the dominance upper bound, the bound is tight for this particular sample.
    witness = top([h + 3 * edge + u + r for h, edge, u, r in data])
    reached = len(actual) == len(witness) == 1 and actual != witness
    gaps = [sorted(row, reverse=True) for row in rows.values()]
    return (kind, len(alternatives), len(strict), changed, reached,
            min(row[0] - row[1] for row in gaps), transitions(rows, 1), transitions(rows, 2))


def checks():
    def check(views, bit, expected):
        for order in (views, views[::-1]):
            rows = vectors(order, 0)
            if expected not in transitions(rows, bit) or top(rows[0]) == top(rows[bit]):
                raise ValueError
    check(((2, 0, 0), (1, 3, 4)), 1, "换首")
    check(((1, 1, 0), (1, 3, 7)), 2, "换首")
    check(((2, 0, 0), (1, 4, 4)), 1, "破平")
    check(((1, 1, 0), (2, 1, 1)), 2, "破平")
    check(((1, 1, 0), (3, 1, 2)), 2, "造平")
    if examine(((1, 1, 0), (1, 1, 0)), 0)[:3] != ("同值", 1, 0):
        raise ValueError
    if examine(((1, 1, 4), (2, 0, 0)), 0)[:5] != ("权衡", 1, 1, False, True):
        raise ValueError


def report(n, groups):
    print(f"对照 {n} 批，可比 {sum(g[3] for g in groups)} 批，去重 {len(groups)} 种。"
          f"有原选待办 {sum(g[2] for g in groups)} 种，有战败记忆 {sum(bool(g[1] & 4) for g in groups)} 种。")
    counts, caution, expansion = Counter(), Counter(), Counter()
    for j, name in enumerate(("宜居", "已知净增", "未知", "风险")):
        n_varied = sum(len({features(v)[j] for v in views}) > 1 for views, *_ in groups)
        print(f"{name}有差异 {n_varied}")
    print("序号 批数 待办 标签 结构 首位集合数 可达单胜数 最小领先 谨慎改分差 进取改分差")
    for i, (views, mask, receipt, repeats) in enumerate(groups, 1):
        kind, sets, singles, changed, witness, gap, c, e = examine(views, mask)
        counts[kind] += 1
        counts["换首"] += changed
        counts["有回执权衡"] += receipt and kind == "权衡"
        counts["见证"] += witness
        caution.update(c)
        expansion.update(e)
        print(f"{i:02}", repeats, int(receipt), mask, kind, sets, singles, gap,
              int("分差" in c), int("分差" in e))
        if kind == "权衡":
            print("  候选（宜居，已知边界净增，未知，风险）",
                  [(h, -edge, -u, -r) for h, edge, u, r in map(features, views)])
    for name, effects in (("谨慎", caution), ("进取", expansion)):
        print(name, "，".join(f"{k} {effects[k]}" for k in ("分差", "破平", "造平", "换首", "首位集合")))
    print(f"任意组合替换实际唯一首选 {counts['换首']}。占优 {counts['占优']}，"
          f"最优同值 {counts['同值']}，有权衡 {counts['权衡']}（有待办 {counts['有回执权衡']}）。"
          f"正权重严格换首上界 {counts['权衡']}，极端权重实际达到 {counts['见证']}。")


if __name__ == "__main__":
    parser = ArgumentParser(description="工程船对照局面中谨慎和进取能改变多少首选")
    parser.add_argument("game", type=Path, metavar="game.log", nargs="?")
    parser.add_argument("plugin", type=Path, metavar="plugin.log", nargs="?")
    args = parser.parse_args()
    checks()
    if args.game is None and args.plugin is None:
        print("合成阳性和阴性对照通过，未读取实测。")
    else:
        if not args.game or not args.plugin:
            parser.error("请同时提供游戏与插件对照日志。")
        try:
            report(*scenes(args.game, args.plugin))
        except (OSError, ValueError, KeyError):
            parser.exit(1, "需要同一局有完整候选的工程船只读对照日志。\n")
