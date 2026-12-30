"""Replay the generated sh146_report referral branch without running Stellaris.

python3 -IB tools/check_retarget282.py [PLAYER_MOD ...] [--before PRIOR_MOD]
The terminal investigation, network identity and its intel are inputs. Nothing
here implies that a paid recruit operation started, or that an asset was won.
"""
from argparse import ArgumentParser
from collections import defaultdict
from itertools import product
from pathlib import Path
import sys
from tempfile import TemporaryDirectory

sys.path.insert(0,str(Path(__file__).resolve().parent))
from check_engine_scopes import named, statements
from prepare_dpe46 import block, need
from prepare_operations92 import staff_assets

FILE=Path('common/scripted_effects/sihai_assets146.txt')
TOPICS={'f':'fleet','t':'terms'}
QUESTIONS={'f':'sh222_fleet','t':'sh146_treaty'}
PAIR=r'\\[Root.Owner.GetName] / \\[This.GetName]'


def read_branch(path):
    raw=path.read_text(encoding='utf-8-sig')
    lines=raw.splitlines()
    body,=[b for k,b,_ in statements(path.parent,path.name) if k=='sh146_report']
    first=body[0]
    need(first[0]=='if' and named(named(first[1],'limit'),'has_espionage_operation_flag')=='sh146_vacant',
         'Review the terminal referral site')

    def run(old='f',asked='t',fresh='f',human=False,*,prior_human=None,changed=False,
            receipt='sh188_valid',missing=(),other_action=False,link=True,contact=True,
            operation_assets=0,network_assets=0,orphan=False):
        flags={'sh146_vacant','sh146_owner@root.owner','sh146_peer@root.spynetwork.target',
               receipt,*(QUESTIONS[x] for x in asked)}
        if human:
            flags.add('sh146_human')
        flags.difference_update(missing)
        net={'sh222_'+TOPICS[x]:279 for x in old}
        if old or orphan:
            net['sh146_vacancy']=279
            if human if prior_human is None else prior_human:
                net['sh222_human']=279
        emitted=[]

        def test(row,scope):
            k,v,where=row
            if k in ('AND','OR','NOT'):
                hits=(test(item,scope) for item in v)
                return all(hits) if k=='AND' else any(hits)==(k=='OR')
            if k in ('spynetwork','owner','root.spynetwork.target'):
                need(scope=='operation','Unexpected scope '+str(where))
                return all(test(item,k) for item in v)
            if k=='num_espionage_assets':
                need(row.operator=='=' and v=='0','Unexpected asset check')
                return {'operation':operation_assets,'spynetwork':network_assets}[scope]==0
            if scope=='operation':
                if k=='has_espionage_operation_flag':
                    return v in flags
                if k=='sh86_link':
                    return link==(v=='yes')
                if k=='has_espionage_type':
                    return not other_action and v=='operation_gather_information'
            if scope=='spynetwork' and k=='has_spynetwork_flag':
                return v in net
            if scope=='owner':
                need(named(v,'PEER')=='root.spynetwork.target','Wrong target')
                if k=='sh_observer28_pair':
                    return contact
                if k=='sh_trend_fresh':
                    return {'relative_fleet':'f','diplomatic_pacts':'t'}[named(v,'INTEL')] in fresh
            if scope=='root.spynetwork.target':
                return {'sh_player28':human!=changed,'sh_active':human==changed}[k]==(v=='yes')
            raise AssertionError(row)

        def execute(row,scope='operation'):
            k,v,where=row
            if k=='if':
                if all(test(item,scope) for item in named(v,'limit')):
                    for item in v:
                        if item[0]!='limit':
                            execute(item,scope)
            elif k in ('spynetwork','spynetwork.target') and scope=='operation':
                for item in v:
                    execute(item,k)
            elif k=='remove_espionage_operation_flag' and scope=='operation':
                flags.discard(v)
            elif k=='remove_spynetwork_flag' and scope=='spynetwork':
                net.pop(v,None)
            elif k=='set_timed_spynetwork_flag' and scope=='spynetwork':
                key=named(v,'flag')
                need(key not in net,'Extended an existing clock '+key)
                net[key]=int(named(v,'days'))
            elif k=='log':
                msg=lines[where[1]-1].split('"')[1]
                if scope=='spynetwork.target':
                    need(msg.endswith(' '+PAIR),'Missing direction')
                    msg=msg[:-len(PAIR)-1]
                emitted.append(msg)
            else:
                raise AssertionError(row)
        execute(first)
        return net,emitted
    return run


def check(path,before=None):
    run=read_branch(path)
    if before:
        need(read_branch(before/FILE)()==({'sh146_vacancy':279,'sh222_fleet':279},[]),
             'Prior package did not reproduce the blocked handoff')
    cases=switches=0
    variants=('','f','t','ft')
    for old,asked,fresh,human in product(variants,variants,variants,(False,True)):
        remaining=set(asked)-set(fresh)
        switch=len(old)==1 and old in fresh and bool(remaining)
        expected,logs={},[]
        if old and not switch:
            expected={'sh222_'+TOPICS[x]:279 for x in old}
        elif remaining:
            for x in sorted(remaining):
                expected['sh222_'+TOPICS[x]]=1080
                logs.append('SIHAI222 HIRE '+TOPICS[x])
                if switch:
                    logs.append('SIHAI282 SWITCH '+TOPICS[x])
                    switches+=1
            logs.append('SIHAI146 HIRE considered')
        if expected:
            expected['sh146_vacancy']=next(iter(expected.values()))
            if human:
                expected['sh222_human']=expected['sh146_vacancy']
        for receipt in ('sh188_valid','sh79_observed'):
            need(run(old,asked,fresh,human,receipt=receipt)==(expected,logs),
                 'Unexpected handoff '+repr((old,asked,fresh,human,receipt)))
            cases+=1
    for human in (True,False):
        for override in (dict(prior_human=not human),dict(changed=True),dict(link=False),
                         dict(operation_assets=1),dict(network_assets=1),dict(contact=False),
                         dict(receipt=''),dict(other_action=True),dict(missing=['sh146_vacant']),
                         dict(missing=['sh146_owner@root.owner']),dict(missing=['sh146_peer@root.spynetwork.target'])):
            old={'sh146_vacancy':279,'sh222_fleet':279}
            if override.get('prior_human',human):
                old['sh222_human']=279
            need(run(human=human,**override)==(old,[]),'Invalid replacement '+repr(override))
            cases+=1
    need(run(old='',orphan=True)==({'sh146_vacancy':279},[]),'Replaced unknown prior topic')
    print(cases+1,'terminal referral checks passed,',switches*2,'eligible switches.')


if __name__=='__main__':
    parser=ArgumentParser()
    parser.add_argument('mods',nargs='*',type=Path)
    parser.add_argument('--before',type=Path)
    args=parser.parse_args()
    # Asset group names only affect sh146_select, never this terminal branch.
    generated=staff_assets(defaultdict(lambda:['fixture']))
    if args.mods:
        for mod in args.mods:
            path=mod/FILE
            need(block(path.read_text(),'sh146_report')==block(generated,'sh146_report'),
                 'Package differs from generated terminal script')
            check(path,args.before)
    else:
        with TemporaryDirectory() as d:
            path=Path(d)/FILE.name
            path.write_text(generated,encoding='utf-8')
            check(path,args.before)
