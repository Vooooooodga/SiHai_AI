"""Audit a generated observer, or verify actual call sites beside a single log.

python3 -IB tools/check_naval286.py OBSERVER [--before OLD] [--log game.log]
"""
from argparse import ArgumentParser
from collections import Counter
from pathlib import Path
import re
import sys

sys.path.insert(0,str(Path(__file__).resolve().parent))
from evidence_navy286 import match, report, MOTIVE, END
from observe_hold293 import HOLD, instrument as observe_wait
from observe_naval286 import (instrument, ledger, TAG, GATE, CLEAR, SNAPSHOT, OLD_BID, LIVE_BID,
                              DEFER_LINE, alternative, without_rearm)
from prepare_dpe46 import block, compact, need
from prepare_market133 import MATERIALS, NAVAL, SHIP_BUY, order_mixed_navy, reserve_targets, RESERVE_CORE, PREFLIGHT, RECOVERY
from review_decisions import read_campaign, date


def check_source(mod):
    src = (mod/NAVAL).read_text(encoding='utf-8-sig')
    s = compact(src)
    route = (mod/'common/scripted_triggers/sihai_mask80_route.txt').read_text(encoding='utf-8-sig')
    bid = LIVE_BID if 'sh290_defer = {' in route else OLD_BID
    if bid==LIVE_BID:
        need(src.count(LIVE_BID+DEFER_LINE)==src.count('SIHAI290 DEFER ')==1 and
             'sh128_pair=yesOR={prev={relative_power={who=prevcategory=fleetvalue=equivalent}}sh289_tied=no}' in
             compact(block(route,'^sh290_defer')), 'Top-up marker missing its paired gate')
    # Attribution needs the guard in the actual installed file, not the
    # current template or just the name printed next to a payment.
    need(s.startswith(SHIP_BUY+'={') and
         'NOT={OR={stellarai_opportunity_ready=yesstellarai_war_fleet_push=yes'
         'stellarai_long_war_refit=yes}}' in s and
         'check_variable={which=stellarai_market_strategic_donevalue=0}' in s and
         s.count('set_variable={which=sh142_bidvalue=7}') == 1 and
         compact(bid) in s,
         'Unexpected issuer or unguarded intelligence bid')
    need('sh_intel123_rearm=yes' in compact(block(route,'^sh128_ship_bias')) and
         'any_neighbor_country={sh128_pair=yes}' in compact(block(route,'^sh_intel123_rearm')) and
         'sh_trend_fresh={PEER=prevINTEL=relative_fleet}'
         'relative_power={who=prevcategory=fleetvalue<=equivalent}'
         'has_country_flag=sh143_navy@prev' in compact(block(route,'^sh128_pair')),
         'Review fleet report and directed assessment')
    motive = 'else_if = { limit = { '+GATE+' } log = "'+MOTIVE
    need(src.count(motive)==1 and src.index(SNAPSHOT)<src.index(motive)
         and 'check_variable={which=stellarai_market_strategic_donevalue=1}' in compact(src.split(motive)[0]),
         'Misplaced motive')
    for good in MATERIALS:
        start = 'log = "SIHAI142 NAVY paid '+good+' country='
        need(src.count(start)==1, 'No unique '+good+' payment')
        view = compact(src.split(start)[0].split(motive)[-1].split('export_resource_stockpile_to_variable')[-1])
        need(f'resource={good}variable=sh142_received' in view and
             'check_variable={which=sh142_paidvalue<sh142_old_trade}' in view and
             f'check_variable={{which=sh142_receivedvalue>sh142_old_{good}}}' in view
             and all(f'NAND={{is_variable_set=sh142_old_{other}check_variable={{which=stellarai_market_bought_{other}value=1}}}}'
                     in view for other in MATERIALS if other != good), 'Ambiguous payment')
    return src


def compare(src,before,mod):
    # Accept either the uninstrumented control or the previous paired trace.
    # Replay the player-side reorder independently of the observer. All other
    # purchase code must be identical, including the unmodified default arm.
    if src.count('script = stellarai/market_ship_resource')==5 and before.count('script = stellarai/market_ship_resource')==3:
        before = order_mixed_navy(before,reserve_targets((mod/RESERVE_CORE).read_text(encoding='utf-8-sig')))
    if LIVE_BID in src and OLD_BID in before:
        before=before.replace(OLD_BID,LIVE_BID+(DEFER_LINE if TAG in before else ''))
    if 'SIHAI287 BUFFER ' in before:
        expected = before
    else:
        render = ledger if TAG in before else instrument
        expected = render(before,mod)
    old = 'OR = { AND = { '+alternative(PREFLIGHT)+' } AND = { '+alternative(RECOVERY)+' } }'
    new = without_rearm(mod)
    if old in expected and new in src:
        need(expected.count(old)==1, 'Duplicated historical alternative check')
        expected = expected.replace(old,new)
    need(src.count(new)==1,'Observer must test both replacement routes without the intelligence veto')
    if HOLD in src and HOLD not in expected:
        expected = observe_wait(expected)
    need(expected==src, 'Existing naval call or instrumentation changed')
    need(src.count(SNAPSHOT)==1 and src.count(DEFER_LINE)==int(LIVE_BID in src),
         'Review snapshot or extra diagnostic')
    delta = src.partition(SNAPSHOT)[2]
    entry = delta[:delta.index('   if = {\n    limit = { check_variable = { which = sh142_bid value = 8 } }')]
    tail = src.split(CLEAR)[0].splitlines()[-1]
    audit = [line for line in src.splitlines() if 'SIHAI287 ' in line]
    need(len(audit)==4 and src.index('SIHAI287 BUFFER ') < src.index('clear_variable = stellarai_market_buffer')
         and all(GATE in line for line in audit), 'Lost amount or motive')
    for good in MATERIALS:
        paid = src.index('SIHAI142 NAVY paid '+good)
        need('SIHAI287 STOCK '+good+' ' in src[paid:].splitlines()[1], 'Misplaced stock observation')
    for statement in (entry,tail,DEFER_LINE,HOLD,*audit):
        need(not re.search(r'\b(?:set|change|clear|remove|add|export|buy|random)_\w+\s*=|inline_script|country_event',statement),
             'Side effect inside observer')
    need(src.count(TAG)==6 and 'count_neighbor_country={count=1limit={sh128_pair=yes}}' in compact(entry)
         and 'has_country_flag=sh_w98_wait' in compact(entry)
         and 'has_country_flag=sh_refit28_due' in compact(entry) and END in tail, 'Incomplete paired check')
    print('Verified player ordering and read-only diagnostics, including exact prior call sites.')


def validate(rows,log,src):
    labels = re.compile(r'SIHAI(?:290 DEFER topup|142 NAVY (?:reason intel|paid (?:alloys|food|minerals))'
                        r'|287 (?:STOCK (?:alloys|food|minerals)|BUFFER)'
                        r'|286 NAVAL (?:parity|behind|multiple|alternative|inconsistent|end)) ')
    sites = {}
    for n,line in enumerate(src.splitlines(),1):
        if 'log = "' in line and (tag:=labels.match(line.split('log = "')[1])):
            sites[n] = tag[0].strip()
    records = Counter()
    for line in log.read_text(encoding='utf-8-sig').splitlines():
        if '. SIHAI' not in line or not (tag:=labels.match('SIHAI'+line.partition('. SIHAI')[2])):
            continue
        slot = re.search(re.escape(NAVAL)+r':(\d+) @ scripted effect '+SHIP_BUY+r' at ',line)
        need(slot and ' @ scripted effect stellarai_run_monthly_market at ' in line and
             sites.get(int(slot[1])) == tag[0].strip(), 'Mismatched game call site')
        records[sites[int(slot[1])]] += 1
    counts,payments=match(rows)
    need(records['SIHAI142 NAVY reason intel'] == counts['motive'], 'History mismatch')
    for day,actor,good,status,peer in payments:
        print(date(day),actor,good,status,peer)
    print('Confirmed named military intelligence purchases:',len(payments),'of',counts['motive'])


def ledger_cases():
    def call(day=1, good='alloys', buffer='500 100', stock='300 400 3000 2480'):
        return [(day,line) for line in [
            TAG+'parity A / B','SIHAI287 BUFFER '+buffer+' country=A', MOTIVE+'A',
            'SIHAI142 NAVY paid '+good+' country=A',
            'SIHAI287 STOCK '+good+' '+stock+' country=A', END+'A']]
    def confirmed(rows):
        return match(rows)[1]==[(1,'A','alloys','parity','B')]
    first=call()
    need(confirmed(first),'Missing purchase')
    for good in MATERIALS:
        for buffer,cap in ((500,100),(1500,250),(3000,500)):
            target=buffer*(1 if good=='alloys' else 2)
            for n in (25,50,100,250,500):
                ok=call(good=good,buffer=f'{buffer} {cap}',stock=f'{target-n} {target} 3400.25 1000')
                need(('支付贸易 2400.25' in ''.join(report(ok)))==(n<=cap),'Bad lot or target')
    for stock in ('400 600 5000 4520','480 505 5000 4950','275 330 5000 4700',
                  '200 250 5000 5000','0 100 100 120','0 100 [This.foo] 0'):
        need(not confirmed(call(stock=stock)),'Invalid stock observation')
    for i in (1,4):
        for changed in ((2,first[i][1]), (1,first[i][1].replace('=A','=B'))):
            need(not confirmed(first[:i]+[changed]+first[i+1:]),'Mixed calls')
        need(not confirmed(first[:i]+first[i+1:]) and not confirmed(first[:i]+first[i:]+[first[i]]),
             'Partial or duplicate observation')
    text=''.join(report(first+call(181,stock='350 450 2000 1480')))
    need('库存净变化 -50，目标变化 +0' in text,'Missing intervening stock change')
    text=''.join(report(first+call(181,buffer='1500 250',stock='400 650 2000 700')))
    need('库存净变化 +0，目标变化 +1000' in text,'Changed target misread')
    for second in (call(182),call(181,good='food'),call(181,stock='0 100 0 0')):
        need('库存净变化' not in ''.join(report(first+second)), 'Separated purchases merged')
    print('Price, lot, balance, size threshold and 180-day material comparisons passed.')


def cases():
    ledger_cases()
    def paid(actor='A',good='alloys'):
        return 'SIHAI142 NAVY paid '+good+' country='+actor
    baseline=[(1,TAG+'parity A / B'),(1,MOTIVE+'A'),(1,paid()),(1,END+'A')]
    def test(rows, expected):
        _,receipts = match(rows)
        need([p[3] for p in receipts]==expected,(rows,receipts))
    test(baseline,['parity'])
    for kind in ('alternative','inconsistent','multiple'):
        test([(1,TAG+kind+' country=A')]+baseline[1:],[kind])
    for good in MATERIALS:
        test([(1,TAG+'behind A / B'),(1,MOTIVE+'A'),(1,paid(good=good)),(1,END+'A')],['behind'])
    test(baseline[1:3],['unknown'])
    test(baseline[:-1],['unknown'])
    test([(1,TAG+'behind A / A')]+baseline[1:],['unknown'])
    for i,line in enumerate(baseline):
        test(baseline[:i]+[line]+baseline[i:],[] if i in (1,2) else ['unknown'])
    for wrong in [(2,paid()),(1,paid('B')),(1,paid().replace('paid','unconfirmed'))]:
        test([baseline[1],wrong],[])
    test([(2,MOTIVE+'A'),(1,paid())],[])
    test([baseline[1],(1,MOTIVE+'B'),baseline[2]],[])
    print('Named motive, payment, timing, stale/doubled and missing control checks passed.')


if __name__ == '__main__':
    parser=ArgumentParser(description=__doc__)
    parser.add_argument('observer',type=Path)
    parser.add_argument('--before',type=Path)
    parser.add_argument('--log',type=Path)
    args=parser.parse_args()
    source=check_source(args.observer)
    cases()
    if args.before:
        compare(source,check_source(args.before),args.observer)
    if args.log:
        validate(read_campaign(args.log,require_new_trial=True)[1],args.log,source)
