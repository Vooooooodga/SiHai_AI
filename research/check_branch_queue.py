"""Validate two criminal branch-office pairs on a local build.

--watch trial and --watch control are aliases for the same read-only callbacks.
Only isolated local tests receive this one-file overlay.
"""
from argparse import ArgumentParser
from pathlib import Path
import re
import sys

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'tools'))
from prepare_dpe46 import block, compact, masked, need, read
from prepare_owners80 import spans
from prepare_branch268 import FILE, PAIRS, RULES, TARGETS, verify

PHASES = ('queued', 'unqueued', 'built')


def fields_of(building):
    inner=building[building.index('{')+1:-1]
    return {k:compact(inner[i:j]) for k,i,j in spans(inner)}


def check(game,mod):
    current=read(mod,FILE)
    rules=read(mod,RULES)
    verify(game,current,rules)
    return current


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
                   help='Record SIHAI257 on both building pairs. Both options are read-only.')
    p.add_argument('--log',type=Path,help='Show actual callbacks in an isolated game.log')
    args=p.parse_args()
    src=check(args.game,args.collection)
    observed=observe(src)
    for name in (*TARGETS,*PAIRS.values()):
        definition=block(observed,name)
        for phase in PHASES:
            hook=block(definition,'on_'+phase)
            keys=set(re.findall(r'(\w+)\s*=',masked(hook)))
            need(keys=={'on_'+phase,'if','else_if','else','limit','exists','has_branch_office',
                        'branch_office_owner','is_criminal_syndicate','has_commercial_pact','log'}
                 and hook.count('SIHAI257 BRANCH '+name+' '+phase+' ')==4,
                 'Branch observation must be read-only')
    if args.watch:
        src=observed
    if args.out:
        args.out.mkdir(exist_ok=False)
        f=args.out/FILE
        f.parent.mkdir(parents=True)
        with f.open('x',encoding='utf-8') as stream:
            stream.write(src)
        print('Wrote isolated '+('read-only observation' if args.watch else 'unmodified')+' overlay.')
    print('4 branch buildings, 12 read-only callbacks checked. No in-game queue test.')
    if args.log:
        from review_decisions import read_campaign
        _,rows,_=read_campaign(args.log,require_new_trial=True)
        lines=list(observations(rows))
        if lines:
            print('分部经营国 / 东道国 / 殖民地。离队回调不能证明施工中止或退款。')
            print(*lines,sep='\n')
        else:
            print('未见分部回调，无法判定施工状态。')


if __name__=='__main__':
    main()
