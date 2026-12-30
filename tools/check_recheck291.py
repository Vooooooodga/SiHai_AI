"""Exercise the effective gather operation, from a receipt through eligibility.

python3 -IB tools/check_recheck291.py PLAYER OBSERVER [--before PRIOR_PLAYER]
The decision to use a legal operation remains with the game. The replay never
predicts a transaction from a network preference or a target_value.
"""
from argparse import ArgumentParser
from itertools import product
from pathlib import Path
import sys

sys.path.insert(0,str(Path(__file__).resolve().parent))
from check_collection_log79 import EFFECT
from check_engine_scopes import statements, named
from check_repeat268 import check
from check_renew285 import routes, align_acquire
from evidence_repeats283 import report
from observe_repeats283 import ACCESS_MARK
from prepare_dpe46 import need, compact, block
from prepare_operations92 import RECHECK, FOLDER

OPS=FOLDER+'operations.txt'


def controls(mod, old=False, observe=False):
    data=(mod/OPS).read_text()
    allow=block(block(data,'operation_gather_information'),'allow')
    base='allow={custom_tooltip={is_running_espionage_operation=nofail_text=operation_one_at_a_time}}'
    need(allow.count(ACCESS_MARK)==data.count(ACCESS_MARK)==int(observe),'Misplaced check log')
    stripped=allow.replace(ACCESS_MARK,'')
    need(stripped.count(RECHECK)==int(not old) and compact(stripped.replace(RECHECK,''))==base,
         'Unexpected change to game allow block')
    gate,=[named(body,'allow') for k,body,_ in statements(mod/FOLDER,'operations.txt')
           if k=='operation_gather_information']
    run=check(mod)
    def legal(**args):
        return run(gate=gate,**args)
    checked=waited=0
    for tier,controller,ai,day,close,live in product(range(7),('ai','player'),(False,True),
                  (0,1,6,29,30,31,89,90),('','f','t','ft'),('','f','t','ft')):
        wait = not old and tier>2 and ai and day<30 and close==live=='ft'
        accepted=legal(level=tier,controller=controller,auto=ai,age=day,close_info=close,live_info=live)
        need(accepted!=wait,str((tier,controller,ai,day,close,live,accepted)))
        checked+=1
        waited+=int(not accepted)
    # A worker can inspect the same entry over and over. It never extends
    # the existing 90-day intelligence receipt.
    need([i for i in range(100) if not legal(age=i)]==([] if old else list(range(30))),'Ratcheting deadline')
    need(run(age=29)==run(age=30)==2.5 and run(age=90)==10,'Replaced upstream scoring')
    for change in ('sh78_nominated','sh78_window','sh79_partner','sh_defend','sh_joint_alert',
                   'sh_probe28_station','is_at_war','sh166_verify','has_claim','has_rival','sh_attribution',
                   'sh_incoming_claim@prev.target','sh_watch79@prev.target','sh_028_active','contact','target'):
        need(legal(later=change),'Ignored new signal '+change)
    for status in ('has_claim','has_rival'):
        need(legal(missing=status,age=29)==old and legal(missing=status,age=30),'Standing dispute')
    for change in (dict(same_network=False),dict(actor=False),dict(peer=False),
                   dict(at_read='player'),dict(controller='player',at_read='ai'),
                   dict(operation='operation_steal_technology')):
        need(legal(**change),'Applied a different receipt')
    for level,auto in product(range(7),(False,True)):
        need(not legal(level=level,auto=auto,later='is_running_espionage_operation'),
             'A native restriction was weakened')
    print('Earlier' if old else 'Current',checked,'controlled cases,',waited,'temporary waits.',
          'First permitted day', next(d for d in range(91) if legal(age=d)))
    return data.replace(ACCESS_MARK,'').replace(RECHECK,'')


def receipts():
    # A stubbed message must be harmless if it did not come from the exact gate or receipt.
    def record(day,tag,kind='trigger',src=OPS):
        msg='SIHAI291 '+tag+' A / B'
        line=f'[2211.4.3] Log {kind}, file: {src} line: 44. {msg}'
        match=EFFECT.search(line)
        need(match and match[4]==msg and not EFFECT.search(line.replace(src,'other.txt'))
             and not EFFECT.search(line.replace('Log '+kind,'Log '+('effect' if kind=='trigger' else 'trigger'))),
             'Invalid read site '+tag)
        return day,msg
    wait=record(4,'CHECK wait')
    started=(5,'SIHAI122 OP created_probe A / B')
    actual=record(5,'START same','effect','events/sihai_operation92.txt')
    override=record(5,'START changed','effect','events/sihai_operation92.txt')
    report1='\n'.join(report([wait,wait,started,actual]))
    need('去重读到 1 次' in report1 and '条件仍成立 1 次' in report1,'Repeated reads counted')
    need('条件已变 1 次' in '\n'.join(report([wait,started,override])),'Changed data')
    for rows in ([started,started,actual],[started,actual,override],[actual,started],
                 [(5,started[1].replace('A / B','B / A')),actual]):
        need('条件仍成立 0 次' in '\n'.join(report(rows)),'False receipt')
    need('暂缓条件' not in '\n'.join(report([started])),'Claimed old coverage')


if __name__=='__main__':
    parser=ArgumentParser(description=__doc__)
    parser.add_argument('player',type=Path)
    parser.add_argument('observer',type=Path)
    parser.add_argument('--before',type=Path)
    args=parser.parse_args()
    receipts()
    normal=controls(args.player)
    need(normal==controls(args.observer,observe=True),'Observer changed upstream actions')
    if args.before:
        need(normal==align_acquire(controls(args.before,old=True),normal),'Another action, price or callback changed')
        need(routes(args.before)==routes(args.player)==routes(args.observer),'Menu routing changed')
    print('Controller, native vetoes, changing evidence and read-site controls passed.')
