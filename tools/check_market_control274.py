"""Offline only. python3 -IB tools/check_market_control274.py OBSERVER_MOD

Tests the generated observer, or instruments an older 248 observer in memory.
No game file writes, market orders, launch or game-state access.
"""
from argparse import ArgumentParser
from inspect import getclosurevars
from pathlib import Path
from tempfile import TemporaryDirectory
import re
import sys
from unittest.mock import patch

sys.path.insert(0,str(Path(__file__).resolve().parent))
from check_market_priority import check
from check_market270 import exercise
from market_control274 import instrument, report
from market_receipt248 import report as receipts
from prepare_dpe46 import need
from prepare_market133 import MARKET
from review_decisions import read_campaign


def samples():
    opening = [(0,'SIHAI248 MARKET ready')]
    row = [(3,'SIHAI133 MARKET signal consumer_goods'),
           (3,'SIHAI248 BUY consumer_goods verified / A'),
           (3,'SIHAI133 MARKET marked consumer_goods')]
    def pair(nums, who='A'):
        return (3,'SIHAI274 PAIR '+nums+' / '+who)
    changed = pair('515 200 255 50 125 60 160 255 600 600 255 100 255 0 255')
    result = report(opening+row+[changed])
    setup = [(0,'SIHAI START 1.1.0 single player'), (0,'SIHAI COLLECTION 1.1.0'),
             (0,'SIHAI147 OBS ready')]
    with TemporaryDirectory() as tmp:
        log = Path(tmp)/'game.log'
        log.write_text(''.join(
            f'[12:00:00][test]: [2200.1.{day+1}] Log effect, file: {MARKET} line: 7. {msg}\n'
            for day,msg in setup+opening+row+[changed]), encoding='utf-8')
        _,raw,_ = read_campaign(log,require_new_trial=True)
    expected = [(2200*360+day,msg) for day,msg in setup+opening+row+[changed]]
    need(raw == expected and report(raw) == report(expected),
         'Market receipt lost between game.log and the purchase report')
    need('同源复核，总额改变 1 次' in result[0] and '预计支出 390' in result[1] and '两项实付 260' in result[1],
         'Missing comparison')
    need(receipts(opening+row)==receipts(opening+row+[changed]), 'Existing three-record receipt disturbed')
    local = [(d,msg.replace('signal','quote').replace('verified','rescue')) for d,msg in row]
    same = pair('1300 400 780 200 260 60 260 780 600 1000 260 200 780 400 260')
    tied = pair('640 200 380 50 250 60 160 380 600 700 250 100 380 100 250')
    need('本地询价，两项相同 1 次' in report(opening+local+[same])[0], 'Unchanged order attributed')
    need('总额相同 1 次' in report(opening+row+[tied])[0], 'Payment and composition conflated')
    # Old receipts cannot establish that the priority forecast matched.
    # Synthetic counterexamples that still satisfy directional balance checks.
    legacy = pair('515 200 255 50 125 60 160 255 600 600 255')
    underpaid = pair('515 200 255 50 125 60 160 505 600 600 505 100 255 0 255')
    cheap_food = pair('515 200 255 50 125 60 160 255 600 700 252 100 255 0 255')
    precise = pair('515.98352 200 255.98352 50 125.98352 60.19256 160.19256 255.98352 '
                   '600.035 600.035 255.98352 100 255.98352 0 255.98352')
    need('总额改变 1 次' in report(opening+row+[precise])[0], 'Five-place values lost')
    for candidate in (legacy,underpaid,cheap_food):
        need('未归因 1 次' in report(opening+row+[candidate])[0], 'Bad payment attributed')
    for idx in (11,12,13,14):
        fields = precise[1].split()
        fields[2+idx] = '1'
        need('未归因 1 次' in report(opening+row+[(3,' '.join(fields))])[0], 'Unverified forecast')
    for wrong in (row[1:]+[changed],row[:-1]+[changed],row+[changed,changed],row+row+[changed],
                  row+[(4,changed[1])],row+[(3,changed[1][:-1]+'B')],
                  row+[(3,'SIHAI OTHER'),changed],row+[(3,changed[1].replace('255','[This.x]'))],
                  row+[(3,changed[1].replace('160','60'))],row+[(3,changed[1].replace('200','300'))],
                  row+[(3,changed[1].replace('255','515'))],row+[(3,changed[1].replace('600 600','600 700'))],
                  [local[0],*row[1:],changed],row+[changed]+row+[changed]):
        need(all('总额' not in s for s in report(opening+wrong)), 'Incomplete or conflicting pair attributed')
    need(report(opening+row)==[] and '不归因' in report(row+[changed])[0], 'No marker')


def compare(mod, replay, slots, effects, watching):
    # Use the existing .196 verified partner fixture and the same generated
    # market worker. The offline interpreter ignores logs, so retain copies
    # of precisely the logged variables, only in this in-memory test.
    suppliers = []
    def capture(**kw):
        suppliers.append(kw['supplier'])
        return replay(**kw)
    exercise(mod,capture,slots,effects,watching,False)

    snapshots = []
    def watch(flags,facts,income,run,test):
        suppliers[0](flags,facts,income,run,test)
        snapshots.append(getclosurevars(run).nonlocals['variables'])

    examined = changed = same = ambiguous = 0
    for trade in (351,379,380,390,400,509,510,515,640,769,770,900,1029,1030,1300,2000):
        for price in (230,260,275):
            options = dict(supplier=watch,changed={'trade':trade},price=price)
            original = replay(remove=['sh_vendor_fresh'],**options)
            current = replay(**options)
            old,new = snapshots[-2:]
            need(not any(k.startswith('sh274_') for v in (old,new) for k in v),'Scratch state leaked')
            need(not any(k.startswith('copy274_') for k in old),'Unexpected control purchase')
            if current[0][0]!='consumer_goods':
                continue
            def buys(result):
                tx = result[1]
                return {tx[i+1][0]:(tx[i+1][1],-tx[i][1]) for i in range(0,len(tx),2)}
            base,actual = buys(original),buys(current)
            food,cost = base.get('food',(0,0))
            goods,second = base.get('consumer_goods',(0,0))
            real,paid = actual['consumer_goods']
            final,extra = actual.get('food',(0,0))
            wanted = [trade,food,trade-cost,goods,trade-cost-second,60,60+real,trade-paid,
                      600,600+final,trade-paid-extra,real,trade-paid,final,trade-paid-extra]
            got = [new.get('copy274_'+str(i)) for i in range(len(wanted))]
            need(wanted==got, f'Control disagrees with replay {trade}, {price}: {got} vs {wanted}')
            rows = [(0,'SIHAI248 MARKET ready'),(1,'SIHAI133 MARKET signal consumer_goods'),
                    (1,'SIHAI248 BUY consumer_goods verified / A'),(1,'SIHAI133 MARKET marked consumer_goods'),
                    (1,'SIHAI274 PAIR '+' '.join(map(str,got))+' / A')]
            verdict = report(rows)[0]
            if base==actual:
                need('两项相同 1 次' in verdict, 'Same purchase misclassified')
            elif trade-paid-cost>=249:
                need('未归因 1 次' in verdict, 'Near-boundary formatted prices require caution')
                ambiguous += 1
            else:
                status = '总额相同' if paid+extra==cost+second else '总额改变'
                need(status+' 1 次' in verdict, f'Incorrect payment assessment {got}')
            examined += 1
            changed += final<food
            same += base==actual
    need(examined==48 and changed and same and ambiguous, 'Need changed, unchanged and uncertain outcomes')
    print('Offline projected and actual lots checked against ordinary and priority replays:',examined,
          'food reduced:',changed,'same purchases:',same,'rounded boundary withheld:',ambiguous)


def main():
    parser = ArgumentParser(description=__doc__)
    parser.add_argument('observer',type=Path)
    mod = parser.parse_args().observer
    samples()
    src = (mod/MARKET).read_text(encoding='utf-8-sig')
    if 'SIHAI274 PAIR' not in src:
        src = instrument(src,mod)
    line, = [line for line in src.splitlines() if 'SIHAI274 PAIR' in line]
    keys = re.findall(r'\\\\\[This\.(sh274_\w+)\]',line)
    need(len(keys)==15 and line.endswith(r' / \\[Root.GetName]"'),'Broken log fields')
    read = Path.read_text
    with patch.object(Path,'read_text',lambda f,*a,**kw: src if f==mod/MARKET else read(f,*a,**kw)):
        check(mod)
        src = src.replace(line,line+'\n'+'\n'.join(
            f'set_variable = {{ which = copy274_{i} value = {key} }}' for i,key in enumerate(keys)))
        check(mod,supplier_cases=lambda *args:compare(mod,*args))


if __name__=='__main__':
    main()
