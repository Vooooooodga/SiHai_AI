"""Separate the military market's intelligence motive, charge and paired check."""
from collections import Counter
import re

MOTIVE = 'SIHAI142 NAVY reason intel country='
END = 'SIHAI286 NAVAL end country='
PAID = re.compile(r'SIHAI142 NAVY paid (alloys|food|minerals) country=(.+)')
SINGLE = re.compile(r'SIHAI286 NAVAL (parity|behind) (.+) / (.+)')
OTHER = re.compile(r'SIHAI286 NAVAL (multiple|alternative|inconsistent) country=(.+)')


def valid(s):
    return (s and s == s.strip() and ' / ' not in s and
            s not in ('<gone>', '不明帝国', 'Unknown Empire') and
            not re.search(r'[\[\]=\x00-\x1f]',s))


def match(rows):
    """The intake, motive, settlement and exit all belong to one synchronous call.
    Old named payments can attest to the motive, never to the hypothetical.
    """
    counts = Counter()
    payments = []
    if any(a[0] > b[0] for a,b in zip(rows,rows[1:])):
        counts['reversed'] = 1
        return counts,payments
    motives = Counter((day,msg[len(MOTIVE):]) for day,msg in rows if msg.startswith(MOTIVE))
    paid = Counter((day,m[2]) for day,msg in rows if (m:=PAID.fullmatch(msg)))
    starts = Counter((day,m[2]) for day,msg in rows if (m:=SINGLE.fullmatch(msg) or OTHER.fullmatch(msg)))
    ends = Counter((day,msg[len(END):]) for day,msg in rows if msg.startswith(END))
    counts['checks'] = sum(starts.values())
    for i,(day,msg) in enumerate(rows):
        if not msg.startswith(MOTIVE):
            continue
        counts['motive'] += 1
        actor = msg[len(MOTIVE):]
        key = (day,actor)
        if not valid(actor) or motives[key] != 1 or paid[key] != 1 or i+1 >= len(rows):
            continue
        d,line = rows[i+1]
        m = PAID.fullmatch(line)
        if not m or d != day or m[2] != actor:
            continue
        counts[m[1]] += 1
        kind,peer = 'unknown',''
        if (i and i+2 < len(rows) and rows[i-1][0] == day and starts[key] == ends[key] == 1
                and rows[i+2] == (day,END+actor)):
            start = rows[i-1][1]
            single,other = SINGLE.fullmatch(start),OTHER.fullmatch(start)
            if single and single[2] == actor and valid(single[3]) and single[3] != actor:
                kind,peer = single[1],single[3]
            elif other and other[2] == actor:
                kind = other[1]
        counts[kind] += 1
        payments.append((day,actor,m[1],kind,peer))
    return counts,payments


def report(rows):
    c, receipts = match(rows)
    if c['reversed']:
        return ['日期倒退，未合并军情采购。']
    if not c['motive'] and not c['checks']:
        return ['未见具名的常规军情采购依据或同次对照。']
    out = [
        f"常规军情是本次舰材采购的依据 {c['motive']} 次。相邻同日同国实付 {len(receipts)} 笔"
        f"（合金 {c['alloys']}、食物 {c['food']}、矿物 {c['minerals']}），"
        f"未核实 {c['motive']-len(receipts)} 次。贸易减少且舰材增加，不证明下单或交舰。",
        f"实付中只剩一份有效邻国军情且无其他采购依据，持平 {c['parity']}、落后 {c['behind']}。"
        f"多名邻国 {c['multiple']}，另有备料或补损依据 {c['alternative']}，"
        f"复核不一致 {c['inconsistent']}，未记录完整对照 {c['unknown']}。",
        "仅对本次舰材采购入口作只读比较。未关闭真实军情，不能推断其他订单、情报来源或整局胜负。"
    ]
    for day,actor,good,kind,peer in receipts:
        if peer:
            stamp = f'{day//360}.{day%360//30+1:02}.{day%30+1:02}'
            item = {'alloys':'合金', 'food':'食物', 'minerals':'矿物'}[good]
            out.append(f"{stamp} {actor} → {peer}　舰力{'持平' if kind=='parity' else '落后'}，已付款买入{item}。")
    return out
