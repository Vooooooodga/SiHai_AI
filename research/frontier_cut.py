"""Finite graph identities and exhaustive counterexamples. No game data or RNG."""
from itertools import combinations
from functools import lru_cache
from fractions import Fraction
import json


def graph(n, edges):
    g = [0] * n
    for i, j in edges:
        g[i] |= 1 << j
        g[j] |= 1 << i
    return tuple(g)


def size(x):
    return bin(x).count("1")


def connected(g, mask):
    seen = mask & -mask
    while True:
        before = seen
        for i, neighbours in enumerate(g):
            if seen & (1 << i):
                seen |= neighbours & mask
        if seen == before:
            return seen == mask


def examine(g, target):
    """Fixed origin 0. Report best and worst cuts over ALL local tie breaks."""
    n = len(g)
    assert 1 < target < n and connected(g, (1 << n) - 1)
    degree = list(map(size, g))

    @lru_cache(None)
    def cut(mask):
        return sum(size(adj & ~mask) for i, adj in enumerate(g) if mask & (1 << i))

    @lru_cache(None)
    def posts(mask):
        return sum(1 for i, adj in enumerate(g) if mask & (1 << i) and adj & ~mask)

    @lru_cache(None)
    def choices(mask):
        result = []
        for i, adj in enumerate(g):
            if adj & mask and not mask & (1 << i):
                child = mask | (1 << i)
                delta = degree[i] - 2 * size(adj & mask)
                assert cut(child) - cut(mask) == delta
                # Every owned neighbour losing its last crossing edge retires
                # one exposed site. A new site is exposed iff it has exits.
                retired = sum(1 for j, row in enumerate(g)
                              if adj & mask & (1 << j) and not row & ~child)
                sites = int(bool(adj & ~child)) - retired
                assert posts(child) - posts(mask) == sites
                result.append((child, delta, degree[i] <= 2, sites))
        return result

    # Independent reference: enumerate vertex subsets, not growth sequences.
    exact = min(cut(bits) for bits in range(1, 1 << n, 2)
                if size(bits) == target and connected(g, bits))

    @lru_cache(None)
    def bounds(mask, rule):
        if size(mask) == target:
            return cut(mask), cut(mask), int(cut(mask) == exact)
        options = []
        for child, delta, narrow, sites in choices(mask):
            if rule == 'narrow':
                key = (delta, not narrow)  # 0 < beta < alpha
            elif rule == 'posts':
                key = (delta, sites)
            elif rule == 'two' and size(child) < target:
                # Either site at the next frontier, including the original
                # frontier. Only the first step is committed. Break two-step
                # ties by the one-step cut, keeping all remaining ties.
                key = (delta + min(d for _, d, _, _ in choices(child)), delta)
            else:
                key = (delta,)
            options.append((key, child))
        best = min(k for k, _ in options)
        outcomes = [bounds(b, rule) for k, b in options if k == best]
        if len(outcomes) == 1:
            return outcomes[0]
        probability = Fraction(sum(c for _, _, c in outcomes), len(outcomes))
        return min(a for a, _, _ in outcomes), max(b for _, b, _ in outcomes), probability

    result = {rule: bounds(1, rule) for rule in ('delta', 'narrow', 'posts', 'two')}
    assert all(exact <= lo <= hi and (p == 1) == (exact == hi) and
               (p == 0) == (exact < lo) for lo, hi, p in result.values())
    return exact, result


def census(n):
    pairs = list(combinations(range(n), 2))
    result = {'vertices': n, 'target': 4, 'connected': 0}
    for count in range(n - 1, len(pairs) + 1):
        for edges in combinations(pairs, count):
            g = graph(n, edges)
            if not connected(g, (1 << n) - 1):
                continue
            result['connected'] += 1
            optimum, rules = examine(g, 4)
            for name, (lo, hi, probability) in rules.items():
                row = result.setdefault(name, dict(always=0, tie_sensitive=0, never=0, max_gap=0,
                                                    uniform_hit=0, better=0, worse=0))
                row['always' if hi == optimum else 'never' if lo > optimum else 'tie_sensitive'] += 1
                row['max_gap'] = max(row['max_gap'], hi - optimum)
                row['uniform_hit'] += probability
                row['better'] += probability > rules['delta'][2]
                row['worse'] += probability < rules['delta'][2]
    assert result['connected'] == {5: 728, 6: 26704}[n]
    for row in result.values():
        if isinstance(row, dict):
            row['uniform_hit'] = str(Fraction(row['uniform_hit'], result['connected']))
    return result


if __name__ == '__main__':
    # Z--X--H--Y with U,V both adjacent to Y. H is the starting country.
    fork = graph(6, [(0, 1), (1, 2), (0, 3), (3, 4), (3, 5)])
    best, methods = examine(fork, 4)
    assert best == 1 and methods['delta'] == methods['narrow'] == (2, 2, 0)
    assert methods['two'] == (2, 2, 0)
    print(json.dumps([census(5), census(6)], indent=2))
