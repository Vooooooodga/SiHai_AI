"""只读复核 MINING.zh.md 的 S6/S7 共同窗口。仅统计旧 QA 实际输出。"""
from collections import Counter, defaultdict
from decimal import Decimal
from pathlib import Path
import re

ROOT = Path(__file__).resolve().parents[1] / 'experiments' / 'colony'
DAYS = range(5, 1206, 15)
EXPECTED = {(i, d) for i in range(1, 6) for d in DAYS}
# 4.6.2 common/defines/00_defines.txt NAI.AI_FREE_JOBS_{DISTRICT,BUILDING}_BUILD_CAP
DISTRICT_CAP, BUILDING_CAP = 200, 1000
# common/districts/02_rural_districts.txt district_mining @base_cost，未计修正和预算
BASE = 300


def read(run):
    rows = defaultdict(dict)
    ends, orders = [], Counter()
    tail = 0
    for line in (ROOT / run / 'events.txt').read_text(encoding='utf8').splitlines():
        if 'SHLAB S ' not in line:
            continue
        y, m, d = map(int, re.search(r'\[(\d+)\.(\d+)\.(\d+)\]', line).groups())
        day = (y - 2200) * 360 + (m - 1) * 30 + d - 1
        fields = line.split('SHLAB S ')[1].split()
        if day > DAYS[-1]:
            tail += fields == ['end']
            continue
        if fields == ['end']:
            ends.append(day)
        if not fields[0].isdigit():
            continue
        country, op, *v = fields
        if op in ('queued', 'unqueued', 'complete') and v == ['district_mining']:
            orders[op] += 1
        if op not in ('labor', 'finances', 'priority'):
            continue
        key = int(country), day
        if key not in EXPECTED or op in rows[key]:
            raise ValueError((run, key, op, '意外或重复记录'))
        # S6、S7 sihai_qa/events/assign.txt 的导出顺序
        if op == 'labor':
            if len(v) != 19 or v[4] != 'districts' or v[13] != 'jobs':
                raise ValueError(line)
            v = v[:4] + v[5:13] + v[14:]
        elif len(v) != (10 if op == 'finances' else 0):
            raise ValueError(line)
        rows[key][op] = tuple(map(Decimal, v))
    missing = [k for k in sorted(EXPECTED) if not {'labor', 'finances'} <= rows[k].keys()]
    if ends != list(DAYS) or missing:
        raise ValueError((run, '采样结束标记或成对记录不全', ends, missing))
    print(run, '日期数', len(ends), '国家日对数', len(rows), '截点后另有日期', tail,
          '采矿入队/移出/完工', [orders[x] for x in ('queued', 'unqueued', 'complete')])
    return rows


def intervals(days):
    spans = []
    for d in days:
        if spans and d == spans[-1][1] + DAYS.step:
            spans[-1][1] = d
        else:
            spans.append([d, d])
    return spans


def report(rows):
    active = {k for k, r in rows.items() if 'priority' in r}
    print('旧 priority', len(active), '/', len(rows), '覆盖日期', len({d for i, d in active}))
    for i in range(1, 6):
        dates = sorted(d for c, d in active if c == i)
        pairs = {(str(r['labor'][4]), str(r['labor'][12]))
                 for (c, d), r in rows.items() if c == i}
        print(i, '采矿区划/矿工全窗', sorted(pairs), 'priority', len(dates), '每15天，含首尾', intervals(dates))
    print('全窗空岗超过区划上限的国家/天', sorted(k for k, r in rows.items()
                                            if r['labor'][1] > DISTRICT_CAP))
    print('priority 矿存低于基础成本的国家/天', sorted(k for k in active
                                                 if rows[k]['finances'][1] < BASE))
    profiles = Counter()
    for k in active:
        u, vacant, housing, slots, built, free, *_ = rows[k]['labor']
        f = rows[k]['finances']
        profiles[(u == 0, vacant == 0, vacant > DISTRICT_CAP, vacant > BUILDING_CAP,
                  housing > 0, slots > 0, free > 0, f[1] < BASE, f[0] <= 0,
                  min(f[2::2]) <= 0)] += 1
    print('priority 交叉计数，1 为真。无失业/零空岗/超区划上限/超建筑上限/住房正/'
          '总槽正/可用采矿区划正/矿存<300/矿收入非正/其余四项任一收入非正')
    for flags, count in sorted(profiles.items()):
        print(*map(int, flags), '次数', count)
    if active:
        for idx, name in enumerate(('矿收入', '矿存', '能收入', '能存', '粮收入', '粮存',
                                    '消费品收入', '消费品存', '合金收入', '合金存')):
            values = [rows[k]['finances'][idx] for k in active]
            print(name, min(values), max(values))
    return active


if __name__ == '__main__':
    a, b = [report(read(run)) for run in ('S6', 'S7')]
    print('旧 priority 国家日对称差', sorted(a ^ b))
    print('同种子干预局，天从 2200.1.1 的 0 起算。无标记仅表示未记录。'
          '未记录计划采纳、可用预算、修正后成本、具体职业空缺及采样间变化。')
