"""Separate the military market's intelligence motive, charge and paired check."""
from collections import Counter
from decimal import Decimal
import re

MOTIVE = 'SIHAI142 NAVY reason intel country='
END = 'SIHAI286 NAVAL end country='
PAID = re.compile(r'SIHAI142 NAVY paid (alloys|food|minerals) country=(.+)')
SINGLE = re.compile(r'SIHAI286 NAVAL (parity|behind) (.+) / (.+)')
OTHER = re.compile(r'SIHAI286 NAVAL (multiple|alternative|inconsistent) country=(.+)')


VALUE = r' ([0-9]{1,12}(?:\.[0-9]{1,8})?)'
BUFFER = re.compile('SIHAI287 BUFFER'+VALUE*2+r' country=(.+)')
STOCK = re.compile('SIHAI287 STOCK (alloys|food|minerals)'+VALUE*4+r' country=(.+)')
ITEM = {'alloys':'合金', 'food':'食物', 'minerals':'矿物'}


def read_lot(rows, i, day, actor, good):
    """Read only the two lines enclosing this exact motive and charge."""
    if i < 2 or i+3 >= len(rows) or rows[i-1][0]!=day or rows[i+2][0]!=day:
        return None
    before = BUFFER.fullmatch(rows[i-1][1])
    after = STOCK.fullmatch(rows[i+2][1])
    if not before or not after or before[3]!=actor or after[6]!=actor or after[1]!=good:
        return None
    buffer, cap = map(Decimal, before.groups()[:2])
    start, end, cash, balance = map(Decimal, after.groups()[1:5])
    target = buffer if good=='alloys' else 2*buffer
    if ((buffer,cap) not in ((500,100),(1500,250),(3000,500)) or
            end-start not in (25,50,100,250,500) or end-start > cap or end > target or cash <= balance):
        return None
    return start, end, target, cash-balance


def valid(s):
    return (s and s == s.strip() and ' / ' not in s and
            s not in ('<gone>', '不明帝国', 'Unknown Empire') and
            not re.search(r'[\[\]=\x00-\x1f]',s))


def _match(rows):
    """The intake, motive, settlement and exit all belong to one synchronous call.
    Old named payments can attest to the motive, never to the hypothetical.
    """
    counts = Counter()
    payments, lots = [], {}
    if any(a[0] > b[0] for a,b in zip(rows,rows[1:])):
        counts['reversed'] = 1
        return counts,payments,lots
    motives = Counter((day,msg[len(MOTIVE):]) for day,msg in rows if msg.startswith(MOTIVE))
    paid = Counter((day,m[2]) for day,msg in rows if (m:=PAID.fullmatch(msg)))
    starts = Counter((day,m[2]) for day,msg in rows if (m:=SINGLE.fullmatch(msg) or OTHER.fullmatch(msg)))
    ends = Counter((day,msg[len(END):]) for day,msg in rows if msg.startswith(END))
    counts['checks'] = sum(starts.values())
    detail = Counter((day,msg.rpartition(' country=')[2]) for day,msg in rows
                     if msg.startswith(('SIHAI287 BUFFER ', 'SIHAI287 STOCK ')))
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
        # Old logs contain neither detail. Never splice a partial or duplicated
        # observation into a shorter, apparently valid old receipt.
        lot = read_lot(rows,i,day,actor,m[1]) if detail[key]==2 else None
        left,right = (i-2,i+3) if lot else (i-1,i+2)
        if ((lot or not detail[key]) and left >= 0 and right < len(rows) and rows[left][0] == day
                and starts[key] == ends[key] == 1 and rows[right] == (day,END+actor)):
            if lot:
                lots[key] = lot
            start = rows[left][1]
            single,other = SINGLE.fullmatch(start),OTHER.fullmatch(start)
            if single and single[2] == actor and valid(single[3]) and single[3] != actor:
                kind,peer = single[1],single[3]
            elif other and other[2] == actor:
                kind = other[1]
        counts[kind] += 1
        payments.append((day,actor,m[1],kind,peer))
    return counts,payments,lots


def match(rows):
    return _match(rows)[:2]


def report(rows):
    c, receipts, lots = _match(rows)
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
    last = {}
    for day,actor,good,kind,peer in receipts:
        stamp = f'{day//360}.{day%360//30+1:02}.{day%30+1:02}'
        item = ITEM[good]
        if peer:
            out.append(f"{stamp} {actor} → {peer}　舰力{'持平' if kind=='parity' else '落后'}，已付款买入{item}。")
        prev = last.pop((actor,good), None)
        lot = lots.get((day,actor))
        if lot:
            old,new,target,paid = lot
            line = f"{stamp} {actor}　{item}库存 {old} → {new}，该档目标 {target}，支付贸易 {paid}。"
            if prev and day-prev[0] == 180:
                line += f"距上笔同类军情采购 180 天，期间库存净变化 {old-prev[1]:+}，目标变化 {target-prev[2]:+}。"
            last[actor,good] = day,new,target
            out.append(line)
    if lots:
        out.append('库存差含产出、其他交易与消耗。单靠间隔不能确认沿用同一份报告。')
    return out
