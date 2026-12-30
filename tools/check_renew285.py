"""Paired replay of generated gather cooldowns. No operation or expenditure is simulated.

python3 -IB tools/check_renew285.py PRIOR_PLAYER PLAYER [OBSERVER]
"""
from argparse import ArgumentParser
from collections import Counter
from itertools import product
from pathlib import Path
import sys

sys.path.insert(0,str(Path(__file__).resolve().parent))
from check_espionage_stack import menu, rows, read, STRATEGIES, POLICIES, OPS
from check_repeat268 import check as replay
from prepare_dpe46 import block, compact, need

MENUS=('sh106_gather','sh_special_probe')
STATES=(set(),{'has_claim'},{'has_rival'},{'has_claim','has_rival'})
ACTIVE=('sh_incoming_claim@prev.target','sh_watch79@prev.target','sh_attribution',
        'sh166_verify','sh_028_active','sh_joint_alert','sh_defend','sh78_nominated',
        'sh78_window','sh79_partner','is_running_espionage_operation','is_at_war',
        'contact','target','sh_probe28_station')
PATH='common/scripted_triggers/sihai_partner79.txt'


def routes(mod):
    entries=[(name,p) for name,o,p in menu(rows(read(mod,STRATEGIES))) if o=='operation_gather_information']
    need(Counter(p for _,p in entries)==Counter(sh106_gather=8,sh_special_probe=3,fix_chance_10=2,
         sh78_policy_probe=1,sh79_policy_partner=1,sihai_collect=1),'Review gather routes')
    need({n for n,p in entries if p=='fix_chance_10'}=={'war_empire','war_federation_empire'},
         'Wartime menu changed')
    source=(mod/PATH).read_text()
    # The old unresolved-question discount must never stack with the
    # two-fresh-reports discount. Other preferences are held fixed below.
    need(compact('NAND = { sh_trend_fresh = { PEER = prev.target INTEL = relative_fleet } '
                 'sh_trend_fresh = { PEER = prev.target INTEL = diplomatic_pacts } }')
         in compact(block(source,'sh223_repeat')),'Unresolved discount could stack')
    return sorted(entries)


def align_acquire(older, newer):
    """Exclude only the SiHai receipt appended after the native hiring call."""
    if older == newer:
        return older
    from prepare_operations92 import ACQUIRE
    entry=block(block(older,'operation_acquire_asset'),'on_create')
    current=block(block(newer,'operation_acquire_asset'),'on_create')
    need(current.endswith(ACQUIRE+'}') and newer.count(ACQUIRE)==1, 'Unrecognized recruitment tail')
    prefix=current[:-len(ACQUIRE)-1]
    need(entry.startswith(prefix) and older.count(entry)==1,'Upstream recruitment changed')
    previous=entry[len(prefix):-1]
    need(previous.startswith('\n        if = {\n            limit = {\n                exists = spynetwork\n')
         and previous.count('has_spynetwork_flag = sh146_vacancy')==1
         and previous.count('set_espionage_operation_flag = sh223_')==5
         and previous.count('remove_spynetwork_flag = sh')==7
         and previous.endswith('\n        }\n    '),'Unknown previous recruitment witness')
    return older.replace(entry,current)


def compare(before,after):
    need(routes(before)==routes(after),'Unexpected policy rerouting')
    for folder in (STRATEGIES,POLICIES,OPS):
        def files(mod):
            return {p.name:p.read_bytes() for p in (mod/folder).glob('*.txt')}
        expected,actual=files(before),files(after)
        if folder==OPS and expected!=actual:
            # Both the AI wait and the receipt have their own paired checks.
            from prepare_operations92 import defer_repeat
            source=defer_repeat(expected['operations.txt'].decode())
            expected['operations.txt']=align_acquire(source,actual['operations.txt'].decode()).encode()
        need(expected==actual,'Changed actions or weights in '+folder)
    source=(before/PATH).read_text()
    updated=(after/PATH).read_text()
    need('sh285_' not in source and 'sh285_claim' in updated and
         compact(block(source,'sh114_current'))==compact(block(updated,'sh114_current')),
         'Expected the old trigger, new snapshot and unchanged neutral rule')
    prior=replay(before)
    current=replay(after)
    return prior,current


def cases(prior,current):
    count=changed=0
    for policy,controller,near in product(MENUS,('ai','player'),(False,True)):
        def pair(**kwargs):
            return tuple(run(policy=policy,controller=controller,context=near,**kwargs)
                         for run in (prior,current))
        for first,now,age in product(STATES,STATES,(0,1,6,29,30,89,90)):
            # Without a dispute the existing 90-day rule can apply again.
            # Every present dispute needs its own matching 30-day stamp.
            normal=5 if near and not now and policy=='sh106_gather' else 10
            expected=(2.5 if not first and not now and age<90 else normal,
                      2.5 if now<=first and age<(30 if now else 90) else normal)
            result=pair(missing=first,later=now,age=age)
            need(result==expected,'Unexpected renewal '+repr((policy,controller,near,first,now,age,result)))
            count+=1
            changed+=int(result[0]!=result[1])
        for first in STATES[1:]:
            for stop in ACTIVE:
                need(pair(missing=first,later=first|{stop})==(10,10),'Blocked live exception '+stop)
                count+=1
            for stop in ('is_at_war','contact','sh_attribution','sh_incoming_claim@prev.target',
                         'sh_watch79@prev.target','sh86_link'):
                need(pair(missing=first|{stop},later=first)==(10,10),'Stored invalid ruling '+stop)
                count+=1
            for override in (dict(actor=False),dict(peer=False),dict(same_network=False),
                             dict(operation='operation_steal_technology'),
                             dict(at_read='ai' if controller=='player' else 'player')):
                need(pair(missing=first,**override)==(10,10),'Carried a different case '+repr(override))
                count+=1
            for initial,live in product(('','f','t','ft'),repeat=2):
                if initial==live=='ft':
                    continue
                need(pair(missing=first,close_info=initial,live_info=live)==(10,10),
                     'Incomplete report at either end')
                count+=1
        # A new completion must clear stale stamps before applying its own.
        old={'sh268_'+controller:60,'sh285_claim':24,'sh285_rival':24}
        for initial,late in ((set(),{'has_claim'}),({'has_claim'},{'has_rival'})):
            need(current(policy=policy,controller=controller,context=near,missing=initial,
                         later=late,prior=old)==10,'An older completion hid a new reason')
            count+=1
    print(count,'paired and replacement checks.',changed,'score differences across dispute transitions.',
          'Standing claim, day 6:',prior(missing='has_claim',age=6),'->',current(missing='has_claim',age=6),
          'Day 30:',current(missing='has_claim',age=30))


if __name__=='__main__':
    p=ArgumentParser(description=__doc__)
    p.add_argument('prior',type=Path)
    p.add_argument('player',type=Path)
    p.add_argument('observer',nargs='?',type=Path)
    args=p.parse_args()
    old,new=compare(args.prior,args.player)
    cases(old,new)
    if args.observer:
        need(routes(args.observer)==routes(args.player),'Observer route drift')
        cases(old,replay(args.observer))
