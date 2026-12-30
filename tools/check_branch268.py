"""Verify a generated profile against a previous branch file and 4.6.2 scopes.

python3 -IB tools/check_branch268.py GAME MOD [--before OLD_MOD] [--docs SCRIPT_DOCUMENTATION]
No engine execution. A matching predicate does not prove when the game checks
the queue, that the historical failures came from queued orders, or a refund.
"""
from argparse import ArgumentParser
from itertools import product
from pathlib import Path
import sys

sys.path.insert(0,str(Path(__file__).resolve().parent))
from check_engine_scopes import metadata, statements
from prepare_branch268 import ABORT, FILE, PAIRS, PREFIX, RULES, prepare, verify
from prepare_dpe46 import block, compact, need, read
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


def exercise(mod, name):
    def extract(src):
        return block(block(src,name),'abort_construction_trigger')
    (key,body,_), = list(statements(mod,FILE,extract=extract))
    need(key=='abort_construction_trigger','Missing abort on '+name)
    matched = cases = 0
    for bits in product((False,True), repeat=7):
        host,office,firm,criminal,direct,other_host,other_firm = bits
        # Agreements with a previous host, a different branch operator, or
        # both, must never be substituted for the current pair's agreement.
        actors = {'owner':'H' if host else None,'branch_office_owner':'F' if firm else None}
        agreements = {pair for pair,yes in ((('F','H'),direct),(('F','X'),other_host),
                                              (('Y','H'),other_firm)) if yes}
        def evaluate(row,actor=None):
            k,v,loc = row
            need(row.operator=='=','Unexpected comparison at '+str(loc))
            if actor is None:
                if k=='exists': return actors[v] is not None
                if k=='has_branch_office' and v=='yes': return office
                if k=='branch_office_owner?':
                    owner = actors['branch_office_owner']
                    return owner is None or all(evaluate(item,owner) for item in v)
            elif k=='is_criminal_syndicate' and v=='yes': return criminal
            elif k=='has_commercial_pact' and v=='prev.owner':
                return (actor,actors['owner']) in agreements
            raise ValueError('Unexpected office condition '+k+' at '+str(loc))
        result = all(evaluate(row) for row in body)
        need(result==all(bits[:5]),name+' wrong branch owner or pact '+str(bits))
        matched += result
        cases += 1
    return cases,matched


def check(game,mod,before=None,docs=None):
    check_scopes(game,docs)
    current,rules = read(mod,FILE),read(mod,RULES)
    # Replay the upstream forum guard on an in-memory copy only.
    seed = {PREFIX+RULES:read(game,RULES).encode()}
    commercial_forum(game,seed)
    expected = seed[PREFIX+FILE].decode()
    old = read(before,FILE) if before else expected
    need(old==expected,'Previous building file differs from the staged forum guard')
    verify(game,old,rules,current)
    seed[PREFIX+RULES] = rules.encode()
    prepare(game,seed)
    need(seed[PREFIX+FILE].decode()==current and seed[PREFIX+RULES].decode()==rules and
         current.replace(ABORT,'')==old,'Unrelated building or trigger changes')
    # Generation must not silently stack a second copy.
    snapshot = seed.copy()
    try:
        prepare(game,seed)
    except ValueError:
        need(seed==snapshot,'Failed repeat run mutated inputs')
    else:
        raise ValueError('Accepted duplicate branch guards')
    for name,legal in PAIRS.items():
        total,hits = exercise(mod,name)
        need(ABORT not in block(current,legal),'Cancelled legal counterpart '+legal)
        print(name, total,'inputs,',hits,'current-pair cancellations,',legal,'unchanged')
    print('branch268: reversible delta, two legal conversions preserved. Offline, no queue timing evidence.')


if __name__=='__main__':
    p = ArgumentParser(description=__doc__)
    p.add_argument('game',type=Path)
    p.add_argument('mod',type=Path)
    p.add_argument('--before',type=Path)
    p.add_argument('--docs',type=Path)
    args = p.parse_args()
    check(args.game,args.mod,args.before,args.docs)
