"""Neighbour-only, reciprocal observations. Neither radar coverage nor map ownership is logged."""
from collections import Counter, defaultdict
if __package__:
    from .evidence_coverage import _pair
else:
    from evidence_coverage import _pair


def report(rows):
    readings = defaultdict(lambda: defaultdict(list))
    axes = {'EDGE': {'near','far'}, 'relative_fleet': {'fresh','stale','missing'},
            'diplomatic_pacts': {'fresh','stale','missing'}}
    for day, msg in rows:
        if not msg.startswith('SIHAI123 '):
            continue
        parts = msg.split(' ', 3)
        if len(parts) != 4 or parts[2] not in axes.get(parts[1], set()):
            continue
        pair = _pair(parts[3])
        if pair and pair[0] != pair[1]:
            readings[day,pair][parts[1]].append(parts[2])

    bins = defaultdict(Counter)
    for (day,(a,b)), left in readings.items():
        right = readings.get((day,(b,a)))
        if a >= b or not right:
            continue
        if any(len(record.get(axis,())) != 1 for record in (left,right) for axis in axes):
            continue
        if left['EDGE'] != ['near'] or right['EDGE'] != ['near']:
            continue
        year = day//360
        c = bins[year-year%10]
        c['sample'] += 1
        for axis in ('relative_fleet','diplomatic_pacts'):
            n = int(left[axis]==['fresh']) + int(right[axis]==['fresh'])
            c[axis,n] += 1
        for record in (left,right):
            if record['relative_fleet']==['fresh']:
                c['view'] += 1
                if record['diplomatic_pacts'] != ['fresh']:
                    c['blind'] += 1
    out = ['每行只计同日双方均确认接壤、两项记录均唯一的国名对。军力与条约各按双方有效、仅一方有效、均未确认有效排列。']
    for start,c in sorted(bins.items()):
        def triplet(axis):
            return '/'.join(str(c[axis,n]) for n in (2,1,0))
        out.append(f"{start} 年代　接壤 {c['sample']} 对次　相对军力 {triplet('relative_fleet')}　"
                   f"外交条约 {triplet('diplomatic_pacts')}　军力有效但条约缺失或过期 {c['blind']}/{c['view']} 个方向。")
    if bins:
        out.append('按实际记录日期分组，末段可能不足十年。同一对可重复出现，不能由此推断雷达覆盖或判断正确率。')
    else:
        out = ['未取得同日可核对的接壤双方记录。']
    front = Counter(s.split()[2] for _, s in rows if s.startswith(('SIHAI229 FRONT post ', 'SIHAI229 FRONT claim ')))
    changed = sum(s.startswith('SIHAI229 SWITCH ') for _, s in rows)
    identity = sum(s.startswith('SIHAI229 PERSONA ') for _, s in rows)
    if front or changed or identity:
        out.append(f"局部压力评估　前哨 {front['post']} 次，宣称 {front['claim']} 次。"
                   f"同候选同抽签，最终首选与原评分不同 {changed} 次，与中性地理评分不同 {identity} 次。"
                   "两种比较有重叠。不能视为国家已通过或在对应星系执行。")
    return out
