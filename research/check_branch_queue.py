"""Check the two reported criminal branch-office queue cases on an isolated local build.

Never installed by the generator. The optional test output needs a separate
loading test before using the building abort field from 4.6.2's example.
"""
from argparse import ArgumentParser
from itertools import product
from pathlib import Path
import sys

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'tools'))
from prepare_dpe46 import block, compact, masked, need, read
from prepare_owners80 import spans

RULES = 'common/scripted_triggers/00_scripted_triggers.txt'
FILE = 'common/buildings/14_branch_office_buildings.txt'
TARGETS = ('building_smuggling_rings','building_pirate_haven')
# A contract before completion makes the old illicit order illegal.
# Never create the legal counterpart, edit the price or grant a refund.
ABORT = '''\tabort_construction_trigger = {
\t\texists = owner
\t\thas_branch_office = yes
\t\texists = branch_office_owner
\t\tbranch_office_owner? = {
\t\t\tis_criminal_syndicate = yes
\t\t\thas_commercial_pact = root.owner
\t\t}
\t}
'''


def check(game,mod):
    base,current = read(game,RULES),read(mod,RULES)
    for name in ('is_legit_or_legal_criminal','is_illegal_criminal'):
        guarded=block(current,name)
        need(guarded.count('overlord? = {')==2 and
             guarded.replace('overlord? = {','overlord = {')==block(base,name),
             'Unexpected subject check in '+name)
    need('abort_construction_trigger' in read(game,'common/buildings/00_example.txt'),
         'Review 4.6.2 building example')
    old=read(mod,FILE)
    trial=old
    for name in TARGETS:
        b=block(old,name)
        need(b==block(read(game,FILE),name),'Different provider for '+name)
        inner=b[b.index('{')+1:-1]
        fields={k:compact(inner[i:j]) for k,i,j in spans(inner)}
        need('owner_type=corporate' in compact(b)
             and fields.get('potential')=='potential={has_branch_office=yesbranch_office_owner={is_illegal_criminal=yes}}'
             and fields.get('destroy_trigger')=='destroy_trigger={exists=ownerbranch_office_owner={is_legit_or_legal_criminal=yes}}'
             and 'convert_to' in fields and 'abort' not in masked(b),
             'Review build, abort and conversion rules for '+name)
        before=block(b,'destroy_trigger')
        trial=trial.replace(b,b.replace(before,ABORT+before,1),1)
    need(trial.count(ABORT)==2 and trial.replace(ABORT,'')==old,'Unrelated building change')
    return trial


def main():
    p=ArgumentParser(description=__doc__)
    p.add_argument('game',type=Path)
    p.add_argument('collection',type=Path)
    p.add_argument('--out',type=Path,help='New local test directory only')
    args=p.parse_args()
    src=check(args.game,args.collection)
    # Exercise the actual parsed gate. Conditions use the local building
    # and planet context only, no opinions or assumptions about other deals.
    import tempfile
    from check_engine_scopes import statements,named
    with tempfile.TemporaryDirectory() as d:
        (Path(d)/'test.txt').write_text(ABORT,encoding='utf-8')
        (key,body,_),=list(statements(Path(d)))
    need(key=='abort_construction_trigger','Missing queue guard')
    for flags in product((False,True),repeat=5):
        host,office,firm,criminal,commercial=flags
        exists={'owner':host,'branch_office_owner':firm}
        def test(k,v):
            if k=='exists':return exists[v]
            if k=='has_branch_office' and v=='yes':return office
            need(k=='branch_office_owner?' and named(v,'is_criminal_syndicate')=='yes'
                 and named(v,'has_commercial_pact')=='root.owner' and len(v)==2,'Unexpected condition')
            return not firm or (criminal and commercial)
        need(all(test(k,v) for k,v,_ in body)==all(flags),'Unexpected queue cancellation')
    if args.out:
        args.out.mkdir(exist_ok=False)
        f=args.out/FILE
        f.parent.mkdir(parents=True)
        with f.open('x',encoding='utf-8') as stream:
            stream.write(src)
    print('2 predicates, 2 buildings, 32 modeled inputs. No engine loading or queue test.')


if __name__=='__main__':
    main()
