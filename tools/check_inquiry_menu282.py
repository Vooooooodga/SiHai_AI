"""Replay directed, pre-selection inquiry traces. No game, save or player edits.

python3 -IB tools/check_inquiry_menu282.py PLAYER_MOD [OBSERVER_MOD]
"""
from pathlib import Path
import sys

sys.path.insert(0,str(Path(__file__).resolve().parent))
from check_collection_log79 import EFFECT
from evidence_inquiry import report
from observer_collection118 import inquiry_menu_witnesses
from prepare_dpe46 import block, need

GATHER='common/ai_espionage/operations/sihai_gather106.txt'
COVERT='common/ai_espionage/operations/sihai_covert78.txt'
BUDGET='common/ai_budget/04_influence_budget.txt'


def witness(source,tag,pair='A / B'):
    msg='SIHAI'+tag+' '+pair
    row=f'[2200.1.3] Log trigger, file: {source} line: 6. {msg}'
    need(EFFECT.search(row) and EFFECT.search(row)[4]==msg,'Lost '+tag)
    for forged in (row.replace(source,'events/other.txt'),row.replace('Log trigger','Log effect')):
        need(not EFFECT.search(forged),'Unverified trace '+tag)
    return msg


def check(player,observer):
    for name,source,policy,after in (('shared',GATHER,'sh106_gather','factor = 4'),
                                    ('special',GATHER,'sh_special_probe','factor = 3'),
                                    ('dedicated',COVERT,'sh78_policy_probe','weight = 30')):
        source_text=block((player/source).read_text(),policy)
        before=source_text.split('modifier = { ',1)[1].split(' '+after+' }',1)[0]
        marked=inquiry_menu_witnesses(name,before,after)
        if observer:
            observed=block((observer/source).read_text(),policy)
            need(observed.count(marked)==1,'Wrong menu or gate '+name)
        guard=('OR = { AND = { has_spynetwork_flag = sh78_nominated '
               'has_spynetwork_flag = sh86_bid_probe exists = owner exists = target '
               'owner = { has_country_flag = sh86_peer@prev.target } ')
        for stage in ('entry','live'):
            key='282 CHECK '+name+'_'+stage
            stamp=guard+'log = "SIHAI'+key+' [This.Owner.GetName] / [This.Target.GetName]" } always = yes } '
            need(marked.count(stamp)==1 and stamp not in source_text,'Unguarded or non-isolated trace')
            witness(source,key)
        order=('CHECK '+name+'_entry','sh78_live = yes','CHECK '+name+'_live',
               'sh78_probe = yes','READ '+name,after)
        indices=[marked.index(term) for term in order]
        need(indices==sorted(indices) and marked.count('sh78_live =')==marked.count('sh78_probe =')==1,
             'Repeated or rearranged eligibility checks')
    for cost in range(45,58):
        witness(BUDGET,'282 FUND min'+str(cost))
    witness(GATHER,'282 FUND policy')
    for file,key in ((GATHER,'CHECK dedicated_entry'),(COVERT,'CHECK shared_live'),
                     (GATHER,'FUND min45'),(BUDGET,'FUND min44'),(BUDGET,'FUND min58')):
        need(not EFFECT.search(f'[2200.1.3] Log trigger, file: {file} line: 6. SIHAI282 {key} A / B'),
             'Wrong witness accepted '+key)
    legacy=[(1,'SIHAI117 BID operation A / B'),(1,'SIHAI257 OPEN ordinary A / B')]
    opened=legacy+[(1,'SIHAI282 OPEN ordinary A / B')]
    def text(rows):
        return '\n'.join(report(rows+[(300,'SIHAI END')],240))
    need('菜单入口' not in text(legacy),'Older observer treated as a zero')
    entry=witness(GATHER,'282 CHECK shared_entry')
    live=witness(GATHER,'282 CHECK shared_live')
    read=witness(GATHER,'257 READ shared')
    reversed_entry=witness(GATHER,'282 CHECK shared_entry','B / A')
    none='未见同向提名的三个菜单入口求值'
    need(none in text(opened+[(3,reversed_entry),(241,entry)]),'Wrong direction or end date')
    sample=opened+[(2,entry),(2,entry),(3,entry),(3,live),(4,entry),(4,live),(4,read),
                   (4,witness(COVERT,'282 CHECK dedicated_entry')),
                   (4,witness(GATHER,'282 CHECK special_entry')),
                   (4,witness(GATHER,'282 CHECK special_live')),
                   (4,'SIHAI122 OP created_probe A / B'),(4,'SIHAI92 CREATE nominated A / B'),
                   (4,witness(GATHER,'257 READ special')),(5,entry)]
    result=text(sample)
    for label,n,first,second in [('通用',3,1,1),('专用',1,1,0),('特殊',1,0,1)]:
        need(f'{label}菜单入口 {n} 天（未见通过 sh78_live {first} 天、未见通过 sh78_probe {second} 天）'
             in result,'Crossed policy, day or creation cutoff '+label)
    need('通用菜单记录不全' in text(opened+[(2,read)]),'Partial positive counted as no entry')
    need('匹配本次提名' in result and '通用菜单读到提名 1 天' in result,'Lost positive observation')
    print('Three menu gates, bid direction, legacy logs, duplicates, payment sources and creation cutoff passed.')


if __name__=='__main__':
    if len(sys.argv) not in (2,3):
        raise SystemExit('Usage: check_inquiry_menu282.py PLAYER_MOD [OBSERVER_MOD]')
    check(Path(sys.argv[1]),Path(sys.argv[2]) if len(sys.argv)>2 else None)
