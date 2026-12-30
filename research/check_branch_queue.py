"""Check the two reported criminal branch-office queue cases on an isolated local build.

Never installed by the generator. --watch control adds only observations.
--watch trial adds the same observations plus the two abort conditions.
Both are local one-file overlays for isolated matches, not redistributable mods.
"""
from argparse import ArgumentParser
from itertools import product
from pathlib import Path
import re
import sys

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'tools'))
from prepare_dpe46 import block, compact, masked, need, read
from prepare_owners80 import spans

RULES = 'common/scripted_triggers/00_scripted_triggers.txt'
FILE = 'common/buildings/14_branch_office_buildings.txt'
TARGETS = ('building_smuggling_rings','building_pirate_haven')
PAIRS = dict(zip(TARGETS, ('building_commercial_forum','building_military_contractors')))
PHASES = ('queued', 'unqueued', 'built')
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


def fields_of(building):
    inner=building[building.index('{')+1:-1]
    return {k:compact(inner[i:j]) for k,i,j in spans(inner)}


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
        fields=fields_of(b)
        need('owner_type=corporate' in compact(b)
             and fields.get('potential')=='potential={has_branch_office=yesbranch_office_owner={is_illegal_criminal=yes}}'
             and fields.get('destroy_trigger')=='destroy_trigger={exists=ownerbranch_office_owner={is_legit_or_legal_criminal=yes}}'
             and fields.get('convert_to') == 'convert_to={'+PAIRS[name]+'}'
             and 'abort' not in masked(b),
             'Review build, abort and conversion rules for '+name)
        other=fields_of(block(old, PAIRS[name]))
        need(other.get('convert_to') == 'convert_to={'+name+'}' and
             'branch_office_owner={is_legit_or_legal_criminal=yes}' in other.get('potential','') and
             'branch_office_owner={is_illegal_criminal=yes}' in other.get('destroy_trigger',''),
             'Review reverse conversion for '+PAIRS[name])
        before=block(b,'destroy_trigger')
        trial=trial.replace(b,b.replace(before,ABORT+before,1),1)
    need(trial.count(ABORT)==2 and trial.replace(ABORT,'')==old,'Unrelated building change')
    return trial


def marker(name, phase):
    # Only player-isolated tests see this marker. The country, host and colony
    # are display names, never an order identifier or evidence of cancellation.
    tag = 'SIHAI257 BRANCH '+name+' '+phase+' '
    return '''\ton_@PHASE@ = {
\t\tif = {
\t\t\tlimit = { exists = owner has_branch_office = yes exists = branch_office_owner }
\t\t\tbranch_office_owner = {
\t\t\t\tif = {
\t\t\t\t\tlimit = { is_criminal_syndicate = no }
\t\t\t\t\tlog = "@TAG@other @LABELS@"
\t\t\t\t}
\t\t\t\telse_if = {
\t\t\t\t\tlimit = { has_commercial_pact = prev.owner }
\t\t\t\t\tlog = "@TAG@pact @LABELS@"
\t\t\t\t}
\t\t\t\telse = { log = "@TAG@no_pact @LABELS@" }
\t\t\t}
\t\t}
\t\telse = { log = "@TAG@missing_context" }
\t}
'''.replace('@TAG@',tag).replace('@PHASE@',phase).replace('@LABELS@',
         '[This.GetName] / [Prev.Owner.GetName] / [Prev.GetName]')


def observe(source):
    """Pair each illegal building with the legal counterpart, retaining both conversion rules."""
    additions=[]
    observed=source
    for name in (*TARGETS,*PAIRS.values()):
        old=block(source,name)
        fields=fields_of(old)
        need(not any('on_'+phase in fields for phase in PHASES),
             'Will not replace existing branch callback in '+name)
        extra=''.join(marker(name,phase) for phase in PHASES)
        additions.append(extra)
        observed=observed.replace(old,old[:-1]+extra+'}',1)
    stripped=observed
    for extra in additions:
        need(stripped.count(extra)==1,'Missing or duplicate branch callback')
        stripped=stripped.replace(extra,'',1)
    need(stripped==source,'Observation altered a building rule')
    return observed


def observations(rows):
    """Show named phases, without attempting to infer a linked order or refund."""
    from review_decisions import date
    stages = dict(queued='入队',unqueued='离队',built='建成回调')
    states = dict(other='非犯罪集团',pact='犯罪集团有商业协议',
                  no_pact='犯罪集团无商业协议',missing_context='主体缺失')
    for day,msg in rows:
        if not msg.startswith('SIHAI257 BRANCH '):
            continue
        parts=msg.split(' ',5)
        need(len(parts)>=5 and parts[2] in (*TARGETS,*PAIRS.values()) and
             parts[3] in stages and parts[4] in states, 'Unexpected branch marker')
        labels=parts[5].split(' / ') if len(parts)==6 else []
        if parts[4]=='missing_context' or len(labels)!=3 or any(
                not s.strip() or '[' in s or ']' in s for s in labels):
            label='主体不完整，不能核对'
        else:
            label=' / '.join(labels)
        yield f'{date(day)} {parts[2]}　{stages[parts[3]]}　{states[parts[4]]}　{label}'


def main():
    p=ArgumentParser(description=__doc__)
    p.add_argument('game',type=Path)
    p.add_argument('collection',type=Path)
    p.add_argument('--out',type=Path,help='New local test directory only')
    p.add_argument('--watch',choices=('control','trial'),
                   help='Record SIHAI257 on both building pairs. Only trial includes abort gates.')
    p.add_argument('--log',type=Path,help='Show actual callbacks in an isolated game.log')
    args=p.parse_args()
    src=check(args.game,args.collection)
    control=observe(read(args.collection,FILE))
    trial=observe(src)
    need(trial.replace(ABORT,'')==control and ABORT not in control,
         'Control and trial have different observations')
    for name in (*TARGETS,*PAIRS.values()):
        definition=block(control,name)
        for phase in PHASES:
            hook=block(definition,'on_'+phase)
            keys=set(re.findall(r'(\w+)\s*=',masked(hook)))
            need(keys=={'on_'+phase,'if','else_if','else','limit','exists','has_branch_office',
                        'branch_office_owner','is_criminal_syndicate','has_commercial_pact','log'}
                 and hook.count('SIHAI257 BRANCH '+name+' '+phase+' ')==4,
                 'Branch observation must be read-only')
    # Exercise the actual parsed gate. Conditions use the local building
    # and planet context only, no opinions or assumptions about other deals.
    import tempfile
    from check_engine_scopes import statements,named
    with tempfile.TemporaryDirectory() as d:
        gates={block(block(trial,n),'abort_construction_trigger') for n in TARGETS}
        need(gates=={ABORT.rstrip()},'Different cancellation predicates')
        (Path(d)/'test.txt').write_text(gates.pop(),encoding='utf-8')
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
    if args.watch:
        src = control if args.watch=='control' else trial
    if args.out:
        args.out.mkdir(exist_ok=False)
        f=args.out/FILE
        f.parent.mkdir(parents=True)
        with f.open('x',encoding='utf-8') as stream:
            stream.write(src)
        print('Wrote isolated '+(args.watch or 'unobserved trial')+' overlay.')
    print('2 predicates, 2 illegal buildings, 2 reverse conversions, 32 modeled inputs. '
          'No engine loading or queue test.')
    if args.log:
        from review_decisions import read_campaign
        _,rows,_=read_campaign(args.log,require_new_trial=True)
        lines=list(observations(rows))
        if lines:
            print('分部经营国 / 东道国 / 殖民地。离队回调不能证明施工中止或退款。')
            print(*lines,sep='\n')
        else:
            print('未见分部回调，无法判定是否有施工或中止。')


if __name__=='__main__':
    main()
