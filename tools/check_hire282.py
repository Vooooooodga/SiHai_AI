"""Replay a day-241 referral, its menu score and actual influence minimum.

python3 -IB tools/check_hire282.py GAME PLAYER OBSERVER --before PREVIOUS_PLAYER
A policy score and desired minimum are not a payment or an operation.
"""
from argparse import ArgumentParser
from itertools import product
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
from check_influence268 import replay as funding
from check_inquiry_adapt262 import replay as referral
from evidence_inquiry import _border_and_sources
from prepare_dpe46 import block, compact, need
from prepare_influence268 import BUDGET, STOCK, HIRE_BANDS


def check(game, mod, prior):
    budget, _ = funding(game,mod)
    policy, _ = referral(mod)
    if prior:
        original = (prior/STOCK).read_text()
        new = (mod/STOCK).read_text()
        for segment,_ in HIRE_BANDS:
            need(new.count(segment)==1,'Missing price band')
            new = new.replace(segment,'')
        need(original==new, 'Unexpected change to priority, competitors or other allocations')
        need('base=20' in compact(block(block(original,BUDGET),'desired_min')),'Baseline has changed')
        _, old_score, _, _ = referral(prior)[0]()
        need(old_score==90,'Recheck the original recruitment score')

    def request(*,marks=None,human=False,omit=(),net=None,**opts):
        flags = ('sh78_window','sh130_pending','sh86_peer@B')
        network = dict(nominated=False, bid=False, marks=('sh146_vacancy','sh222_terms') if marks is None else marks)
        network.update(net or {})
        inputs = dict(level=30,power=30,rate=6,stock=251,topic='',net=network,sh_active=not human,
                      sh_player28=human,omit=tuple(f for f in flags if f not in omit))
        inputs.update(opts)
        before,after = budget(**inputs)
        need(before==after,'Hiring also changed the allocation weight')
        return budget(**inputs,minimum=True)

    checked = 0
    for question,gap,known,human in product(('f','t','ft'),('','f','t','ft'),('','f','t','ft'),(False,True)):
        for cost,upkeep in ((0,0),(.25,.25)):
            base,score,marks,flags = policy(question,gap,human=human,known=known,
                                          country=dict(influence=251,monthly=8,cost=cost,upkeep=upkeep))
            ask = request(marks=marks,human=human,fresh=known,rate=8,cost=cost,upkeep=upkeep,
                          extra={k.replace('@from','@B') for k in flags})
            want = bool(set(question)&set(gap)-set(known))
            need((base,score,ask)==(60,90 if want else 60,(57 if cost else 45) if want else 20),
                 f'Mismatched referral {question}/{gap}/{known}/{human} {base,score,ask}')
            checked += 1
    for fee in [-250, *range(251), 251, 267]:
        expected = 45+(45*max(fee,0)+999)//1000
        need(request(cost=fee/1000)==(expected if expected<=57 else 20),'Fee '+str(fee))
        checked += 1
    for rejected in (dict(energy=399),dict(rate=5),dict(rate=7,upkeep=.25),dict(power=29),dict(level=29),
                     dict(net=dict(assets=1)),dict(net=dict(limit=100)),dict(net=dict(primitive=True)),
                     dict(net=dict(wild=True)),dict(net=dict(posted=False)),dict(net=dict(leader=False)),
                     dict(net=dict(busy=True)),dict(human=True),dict(marks={'sh146_vacancy','sh222_terms','sh222_human'}),
                     dict(marks={'sh222_terms'}),dict(marks={'sh146_vacancy'}),dict(fresh='t'),
                     dict(second={}),dict(second=dict(marks={'sh146_vacancy','sh222_terms'})),
                     dict(omit=('sh78_window',)),dict(omit=('sh130_pending',)),
                     dict(extra=('sh79_partner',)),dict(extra=('sh166_alert',)),dict(extra=('sh_defend',)),
                     dict(extra=('sh130_review@B',)),dict(extra=('sh_field',)),dict(is_at_war=True),
                     dict(sh_joint_alert=True),dict(has_nemesis=False),dict(is_homicidal=True),
                     dict(has_ascension_perk=True),dict(is_galactic_emperor=True),dict(sh_mode30_inputs=True),
                     dict(sh_runtime40_ready=False),dict(is_playable=False),dict(income=0)):
        need(request(**rejected)==20,'Unexpected hire allocation '+repr(rejected))
        checked += 1
    need(request(stock=250) is None and request(level=19) is None,'Bypassed the native budget gate')
    need(request(second=dict(leader=False))==45 and request(second=dict(owner=False))==45,
         'Unstaffed or foreign network blocked sole domestic source')
    need(request(fresh='f')==45 and request(extra=('sh130_review@C',))==45,
         'Another topic or observer affected the original question')
    print(checked+6, 'controls. In the shared category 20 -> 45 (57 at +25%), no change to weight or eligibility.')


if __name__=='__main__':
    p=ArgumentParser()
    p.add_argument('game',type=Path)
    p.add_argument('player',type=Path)
    p.add_argument('observer',type=Path)
    p.add_argument('--before',type=Path)
    args=p.parse_args()
    check(args.game,args.player,args.before)
    check(args.game,args.observer,None)
    rows=[(1,'SIHAI282 FUND min45 A / B')]*3+[(1,'SIHAI282 FUND policy B / A'),
        (2,'SIHAI282 FUND min57 A / B'),(3,'SIHAI282 FUND min58 A / B')]
    result='\n'.join(_border_and_sources(rows))
    need('A → B　读到招募预算下限45 1，读到招募预算下限57 1' in result and
         'B → A　读到招募加权 1' in result and '58' not in result and '招募已启动' not in result,
         'Misattribution, repetition or bad band accepted')
    changed='\n'.join(_border_and_sources([(1,'SIHAI282 SWITCH terms A / B'), (1,'SIHAI282 SWITCH fleet B / A'),
                                          (2,'SIHAI282 SWITCH unknown A / B'), (2,'SIHAI282 SWITCH fleet A / A')]))
    need('A → B　转介改查协定 1' in changed and 'B → A　转介改查舰力 1' in changed
         and 'A → A' not in changed and '招募已启动' not in changed,'Review referral switch direction')
