"""Check isolated option and pre-FTL observations, never infer payment from a draw.

python3 -IB tools/check_reports282.py PLAYER_MOD OBSERVER_MOD
"""
from pathlib import Path
import re
import sys

sys.path.insert(0,str(Path(__file__).resolve().parent))
from check_collection_log79 import EFFECT
from evidence_birth import _setbacks
from evidence_inquiry import _reports
from prepare_dpe46 import read, need
from prepare_progress282 import FLIGHT, COLLAPSE


def read_receipt(path, message):
    line='[2205.4.1] Log effect, file: '+path+' line: 23. '+message
    match=EFFECT.search(line)
    need(match and match[4]==message,message)
    for invalid in (line.replace(path,'events/other.txt'),line.replace('Log effect','Log trigger')):
        need(not EFFECT.search(invalid),'Accepted an unrelated receipt')
    return message


def check(player, observer):
    reward='events/!nemesis_operations_diplo_events.txt'
    original,observed=read(player,reward),read(observer,reward)
    pattern=(r' hidden_effect = \{ if = \{ limit = \{ exists = owner exists = from owner = \{ is_ai = yes \} \} '
             r'log = "SIHAI282 REPORT (\w+) \[Owner.GetName\] / \[From.GetName\]" \} \} ')
    labels=re.findall(pattern,observed)
    need(len(labels)==len(set(labels))==18 and re.sub(pattern,'',observed)==original,
         'Report observation touched the draw, the effects or another event')
    done='SIHAI122 OP finished_probe A / B'
    for label in labels:
        receipt=read_receipt(reward,'SIHAI282 REPORT '+label+' A / B')
        for rows in ([(0,done),(0,receipt)],[(0,receipt),(0,done)]):
            need('唯一配对 1 次' in ''.join(_reports(rows)),label)
        for extra in ([],[(1,done)],[(0,done.replace('A / B','B / A'))],[(0,done)]*2,[(0,receipt),(0,done)]):
            need('唯一配对 0 次' in ''.join(_reports([(0,receipt),*extra])),label)
    need(not list(_reports([(0,done),(0,'SIHAI282 REPORT diplomacy_4 A / B')])),'Accepted a nonexistent result')
    situations='common/situations/03_AI_empire_situations.txt'
    count=0
    for rel,n in ((FLIGHT,16),(COLLAPSE,8),(situations,2)):
        text=read(observer,rel)
        entries=re.findall(r'log = "(SIHAI282 PROGRESS [^"]+)"',text)
        need(len(entries)==n and 'SIHAI282 PROGRESS' not in read(player,rel),rel)
        for entry in entries:
            message=read_receipt(rel,entry.replace('[Owner.GetName]','A'))
            need(len(_setbacks([(3,message)]))==1,message)
        count+=len(entries)
    need(read(observer,situations).count('pre_ftl_tech_progress_situation situation failed')==1,
         'Lost upstream failure diagnostic')
    print(len(labels),'reward options and',count,'pre-FTL markers checked. Offline only.')


if __name__=='__main__':
    check(*map(Path,sys.argv[1:]))
