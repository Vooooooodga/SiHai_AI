"""Compare local outpost rules on every connected labelled six-vertex graph.

Run with python3 -IB research/check_frontier243.py. This is a fixed-size
topology experiment, not a game replay. All lanes are known, all risks and
habitable-site bonuses are zero. The policies cannot read the final metrics.
"""
from collections import Counter
from fractions import Fraction
from itertools import combinations
from math import lcm, prod
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
from frontier_cut import connected, graph, size


N, TARGET = 6, 4
FULL = (1 << N)-1
BITS = tuple(1 << i for i in range(N))
COUNT = tuple(size(m) for m in range(FULL+1))
# There are at most 5, 4 and 3 tied neighbours on successive steps.
# Give every graph the same mass. Split it exactly, uniformly at each tie.
MASS = prod(lcm(*range(1,n+1)) for n in range(N-1,N-TARGET,-1))


def initial(cautious=0, outward=0, setback=0, corridor=True):
    """Freeze the original RC43 candidate for comparison across revisions."""
    def priority(delta, sites, own, opened):
        return -(2+cautious+setback)*delta + (3+outward)*(corridor and opened==1)
    return priority


# Higher wins. A tuple uses its second term only on equal border deltas.
RULES = {
    '仅最小化 ΔE': lambda de,db,k,o: -de,
    '初版工程，普通': initial(),
    '初版工程，谨慎': initial(cautious=1),
    '初版工程，进取': initial(outward=1),
    '取消固定走廊奖励': initial(corridor=False),
    '同 ΔE 优先较小 ΔB': lambda de,db,k,o: (-de,-db),
    '同 ΔE 优先更多己方邻居（上限 3）': lambda de,db,k,o: (-de,min(k,3)),
}


def boundary(g, owned):
    return sum(bit for bit,row in zip(BITS,g) if bit & owned and row & ~owned)


def metrics(g, owned):
    """Evaluation only. Removing exposed vertices peels one hop per round."""
    edges = sum(COUNT[row & ~owned] for bit,row in zip(BITS,g) if bit & owned)
    exposed = COUNT[boundary(g,owned)]
    hops = 0
    while owned:
        border = boundary(g,owned)
        if not border:
            raise ValueError('A component has no external neighbour')
        hops += COUNT[owned]
        owned ^= border
    return edges,exposed,hops


def options(g, owned):
    for bit,row in zip(BITS,g):
        if bit & owned or not row & owned:
            continue
        child = owned | bit
        k,o = COUNT[row & owned],COUNT[row & ~owned]
        # A neighbouring friendly system retires from the border when
        # this star closes its last external lane. Requires at most two hops.
        retired = sum(1 for b,r in zip(BITS,g) if b & row & owned and not r & ~child)
        yield child,(o-k, int(o>0)-retired, k, o)


def trial(rule, moves, finals, optimum):
    weights, tied = {1:MASS}, 0
    for _ in range(TARGET-1):
        expanded = Counter()
        for mask,mass in weights.items():
            scored = [(rule(*facts),child) for child,facts in moves[mask]]
            best = max(value for value,_ in scored)
            winners = [child for value,child in scored if value==best]
            if len(winners)>1:
                tied += mass
            part,rem = divmod(mass,len(winners))
            assert not rem
            for child in winners:
                expanded[child] += part
        weights = expanded
    assert sum(weights.values())==MASS
    hits = edges = sites = hops = 0
    for mask,mass in weights.items():
        e,b,h = finals[mask]
        hits += mass*(e==optimum)
        edges += mass*e
        sites += mass*b
        hops += mass*h
    return dict(hits=hits,edges=edges,sites=sites,hops=hops,tied=tied,never=int(hits==0))


def census():
    totals = {name: Counter() for name in RULES}
    pairs = list(combinations(range(N),2))
    masks = [m for m in range(1,FULL,2) if COUNT[m]<=TARGET]
    graphs = 0
    for count in range(N-1,len(pairs)+1):
        for edges in combinations(pairs,count):
            g = graph(N,edges)
            if not connected(g,FULL):
                continue
            graphs += 1
            moves,finals = {},{}
            # Every connected set containing the origin is reachable by
            # adding adjacent stars. Enumerate these independently of policy.
            for m in masks:
                if not connected(g,m):
                    continue
                if COUNT[m]==TARGET:
                    finals[m] = metrics(g,m)
                else:
                    moves[m] = tuple(options(g,m))
            optimum = min(row[0] for row in finals.values())
            for name,rule in RULES.items():
                totals[name].update(trial(rule,moves,finals,optimum))
    assert graphs==26704
    # Independent results from frontier_cut.py and frontier_cut.json.
    baseline = totals['仅最小化 ΔE']
    assert baseline==totals['取消固定走廊奖励']
    assert Fraction(baseline['hits'],MASS*graphs)==Fraction(68237,80112)
    assert Fraction(totals['同 ΔE 优先较小 ΔB']['hits'],MASS*graphs)==Fraction(68917,80112)
    return graphs,totals


if __name__=='__main__':
    graphs,totals = census()
    denominator = graphs*MASS
    print(f'穷举 {graphs:,} 张六点连通有标号无向简单图，从 0 号点扩张到四点。'
          '每图等权，每一步在同分最高的邻点间均分概率。')
    print('全部航道已知，无威胁、宜居收益差异或对手。此处只比较拓扑，不代表游戏实测或胜率。')
    print('| 局部规则 | 跨界边最少命中率 | 平均跨界边 | 平均暴露星系 | 平均到外界跳数 | 最高分平局步数占比 | 必然错过的图数 |')
    print('|---|---:|---:|---:|---:|---:|---:|')
    for name,c in totals.items():
        print(f"| {name} | {c['hits']/denominator:.3%} | {c['edges']/denominator:.4f} | "
              f"{c['sites']/denominator:.4f} | {c['hops']/(TARGET*denominator):.4f} | "
              f"{c['tied']/((TARGET-1)*denominator):.2%} | {c['never']} |")
    print('暴露星系指至少有一条对外航道的己方星系。跳数按每个己方星系到最近外部星系的最短距离平均，边境算 1 跳。')
