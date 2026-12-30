"""Verify a generated profile against a previous branch file and 4.6.2 scopes.

python3 -IB tools/check_branch268.py GAME MOD [--before OLD_MOD] [--docs SCRIPT_DOCUMENTATION]
Checks the forum baseline, office conversions and a read-only validation pass.
No engine execution, queue timing or refund evidence.
"""
from argparse import ArgumentParser
from pathlib import Path
import re
import sys

sys.path.insert(0,str(Path(__file__).resolve().parent))
from check_engine_scopes import metadata
from prepare_branch268 import FILE, PAIRS, PREFIX, RULES, prepare, verify
from prepare_dpe46 import block, compact, masked, need, read
from prepare_scope122 import commercial_forum


def check_scopes(game, docs):
    # This vanilla event uses a nested colony. Its root is NOT the colony.
    crime = compact(read(game,'events/crime_events.txt'))
    need('id=crime.1000' in crime and
         'branch_office_owner={is_criminal_syndicate=yesNOT={has_commercial_pact=prev.owner}'
         in crime.split('id=crime.1000',1)[1].split('id=crime.1001',1)[0],
         'Review the stock criminal office scope')
    if docs:
        scopes,out = metadata(docs/'scopes.log')
        triggers,_ = metadata(docs/'triggers.log')
        for k in ('branch_office_owner','owner'):
            need({'colony','planet'} <= scopes[k] and out[k]=='country','Scope changed: '+k)
        need({'colony','planet'} <= triggers['has_branch_office'] and
             'all' in scopes['prev'] and 'all' in triggers['exists'],'Review host checks')
        for k in ('is_criminal_syndicate','has_commercial_pact'):
            need('country' in triggers[k],'Trigger scope changed: '+k)


def check_buildings(mod):
    # The commented stock example is not a supported 4.6.2 building key.
    for path in sorted((mod/'common/buildings').rglob('*.txt')):
        name = path.relative_to(mod)
        active = masked(read(mod,name))
        lines = [str(active.count('\n',0,m.start())+1)
                 for m in re.finditer(r'\babort_construction_trigger\s*=',active)]
        need(not lines,f"{name}:{','.join(lines)}: unsupported abort_construction_trigger in 4.6.2 buildings")


def check(game,mod,before=None,docs=None):
    check_scopes(game,docs)
    check_buildings(mod)
    current,rules = read(mod,FILE),read(mod,RULES)
    # Independent reconstruction of the staged forum guard, no installed edits.
    seed = {PREFIX+RULES:read(game,RULES).encode()}
    commercial_forum(game,seed)
    expected = seed[PREFIX+FILE].decode()
    if before:
        need(read(before,FILE)==expected,'Previous building file differs from the staged forum guard')
    verify(game,current,rules)
    need(current==expected,'Unexpected changes after the staged forum guard')
    seed[PREFIX+RULES] = rules.encode()
    snapshot = seed.copy()
    for _ in range(2):
        prepare(game,seed)
        need(seed==snapshot,'Branch validation mutated the staged profile')
    for name,legal in PAIRS.items():
        # A stale generated package must be refused, not silently rewritten.
        old = block(current,name)
        invalid = old.replace('{','{\n\tabort_construction_trigger = { always = yes }',1)
        stale = dict(seed)
        stale[PREFIX+FILE] = current.replace(old,invalid,1).encode()
        snapshot = stale.copy()
        try:
            prepare(game,stale)
        except ValueError as error:
            need('abort_construction_trigger' in str(error),'Unexpected rejection: '+str(error))
            need(stale==snapshot,'Rejected profile was altered')
        else:
            raise ValueError('Accepted unsupported cancellation key on '+name)
        print(name, 'and',legal,'conversion unchanged, invalid building key rejected')
    print('branch268: forum guard preserved, no unsupported building key. Offline only.')


if __name__=='__main__':
    p = ArgumentParser(description=__doc__)
    p.add_argument('game',type=Path)
    p.add_argument('mod',type=Path)
    p.add_argument('--before',type=Path)
    p.add_argument('--docs',type=Path)
    args = p.parse_args()
    check(args.game,args.mod,args.before,args.docs)
