"""Run the generated referral retirement and both paid recruitment callbacks.

python3 -IB tools/check_late292.py PLAYER OBSERVER [--before PRIOR_PLAYER]
No resource, operation or asset is created in a game. The unresolved report
can come from anywhere. Test the same menu again after the report expires.
"""
from argparse import ArgumentParser
from itertools import product
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
from check_collection_log79 import EFFECT
from check_engine_scopes import named, statements
from check_inquiry_adapt262 import replay
from prepare_dpe46 import need

TOPICS={'fleet':('relative_fleet','asset_junior_officer'), 'terms':('diplomatic_pacts','asset_clerk')}


def fixture(mod, previous):
    def table(folder,file):
        return dict((k,v) for k,v,_ in statements(mod/'common'/folder,file+'.txt'))
    scripts=table('scripted_effects','sihai_covert78')
    resolve=scripts.get('sh292_resolved')
    need(bool(resolve)!=previous,'Wrong profile')
    events={named(v,'id'):v for k,v,_ in statements(mod/'events','sihai_operation92.txt') if k.endswith('_event')}
    def immediate(no):
        return named(events['sihaioperation92.'+str(no)],'immediate')
    hire=table('espionage_operation_types','operations')['operation_acquire_asset']
    create,=[r for r in named(hire,'on_create') if r[0]=='if' and named(r[1],'spynetwork')]
    finish=events['sihaioperation92.8']
    gather=table('ai_espionage/operations','sihai_gather106')['sh106_gather']
    fit,=[v for k,v,_ in named(gather,'weight') if k=='modifier' and named(v,'sh223_fit')=='yes']
    menu,_=replay(mod)
    if resolve:
        for number,topic in ((3,'terms'),(4,'fleet'),(5,'terms')):
            gate,=[body for key,body,_ in immediate(number) if key in ('if','else_if')
                   and named(body,'sh292_resolved')]
            argument=named(gate,'sh292_resolved')
            field=named(named(gate,'limit'),'sh_trend_fresh')
            need(named(argument,'TOPIC')=='sh222_'+topic and named(field,'PEER')=='from'
                 and named(field,'INTEL')==TOPICS[topic][0],'Wrong retirement site')
        day_two=[row for row in immediate(4) if row[0]=='if' and named(row[1],'sh292_resolved')]
        need(len(day_two)==1,'Missing day-two check')

    def run(topics, human, *, answer='', actor=True, peer=True, contact=True, switched=False,
            start='', end='', receipt=False):
        # One current referral, one directed country pair. Empty start/end
        # means a legal, independent paid hire with both reports missing.
        net={'sh146_vacancy',*('sh222_'+t for t in topics)}
        if human:
            net.add('sh222_human')
        op=set()
        fresh=answer
        def test(r,scope,topic=''):
            k,v,where=r
            if k in ('AND','OR','NOT','NOR'):
                tests=(test(q,scope,topic) for q in v)
                return all(tests) if k=='AND' else any(tests)==(k=='OR')
            if k in ('owner','target','spynetwork','spynetwork.target'):
                return all(test(q,k.split('.')[-1]) for q in v)
            if k=='exists':
                return v in ('owner','target','spynetwork','spynetwork.target')
            if k=='is_same_value':
                need((scope,v) in (('owner','root'),('owner','root.owner'),('target','from')),where)
                return actor if scope=='owner' else peer
            if k in ('sh_player28','sh_active'):
                return (human!=switched)==(k=='sh_player28')
            if k=='has_spynetwork_flag':
                need(scope=='spynetwork','Wrong network scope')
                return v.replace('$TOPIC$',topic) in net
            if k=='has_espionage_operation_flag':
                return v in op
            if k=='has_country_flag':
                return contact and v=='sh120_contact@from'
            if k=='sh130_same':
                need(named(v,'HUMAN')=='sh120_human' and named(v,'PEER')=='from',where)
                return not switched
            if k=='sh_trend_fresh':
                need(named(v,'PEER')==('from' if scope=='country' else 'root.spynetwork.target'),where)
                return named(v,'INTEL') in {TOPICS[t][0] for t in fresh}
            if k=='has_espionage_type':
                return v=='operation_acquire_asset'
            if k=='sh_observer28_pair':
                need(scope=='owner' and named(v,'PEER')=='root.spynetwork.target',where)
                return contact
            if k in ('sh86_link','sh_028_active'):
                return v=='yes' and contact
            if k=='num_espionage_assets':
                return (v=='0')!=completed
            raise ValueError((scope,k,where))

        def apply(rows,scope='op',topic=''):
            for row in rows:
                k,v,where=row
                if k in ('limit','log'):
                    continue
                if k in ('if','every_spynetwork'):
                    current='spynetwork' if k=='every_spynetwork' else scope
                    if all(test(q,current,topic) for q in named(v,'limit')):
                        apply(v,current,topic)
                elif k=='sh292_resolved':
                    apply(resolve,scope,named(v,'TOPIC'))
                elif k in ('spynetwork','spynetwork.target'):
                    apply(v,k,topic)
                elif k=='remove_spynetwork_flag':
                    need(scope=='spynetwork',where)
                    net.discard(v.replace('$TOPIC$',topic))
                elif k=='set_timed_spynetwork_flag':
                    need(scope=='spynetwork' and named(v,'days')=='540',where)
                    net.add(named(v,'flag'))
                elif k in ('set_espionage_operation_flag','remove_espionage_operation_flag'):
                    (op.add if k.startswith('set_') else op.discard)(v)
                else:
                    raise ValueError((k,where))

        completed=False
        if resolve:
            apply(day_two,'country')
            if 'terms' in answer and contact and not switched:
                # The fresh treaty arm and its expiry are tested by check_terms280.
                apply(resolve,'country','sh222_terms')
        if receipt:
            return net
        # Keep costs, policy, owner and station fixed when current intel expires.
        score=menu('', '',human=human,carry=net)[0]
        fresh=start
        apply([create])
        fresh=end
        completed=True
        if all(test(row,'op') for row in named(finish,'trigger')):
            apply(immediate(8))
        factors={t:menu('', '',post_hire=fit,carry=net,human=human,num_espionage_assets=1,
                        has_espionage_asset=a,sh166_blind_bid='no',sh211_pact_bid='no')
                 for t,(_,a) in TOPICS.items()}
        return score,factors
    return run


def check(mod,previous=False):
    run=fixture(mod,previous)
    options=[set(),{'fleet'},{'terms'},set(TOPICS)]
    total=0
    for topics,human,answer,start,end in product(options[1:],(False,True),options,options,options):
        score,boost=run(topics,human,answer=answer,start=start,end=end)
        pending=topics if previous else topics-answer
        relevant=pending if previous else pending-start-end
        need(score==(90 if pending else 60),str(('Reported topic after expiry',topics,human,answer,score)))
        need(boost=={k:1.25 if k in relevant else 1 for k in TOPICS},str((topics,answer,start,end,human,boost)))
        total+=1
    for human in (False,True):
        for change in (dict(actor=False),dict(peer=False),dict(contact=False),dict(switched=True)):
            before=run(set(TOPICS),human,receipt=True)
            need(run(set(TOPICS),human,answer=set(TOPICS),receipt=True,**change)==before,'Leaked '+str(change))
        need(bool(run(set(TOPICS),human,answer=set(TOPICS),receipt=True))==previous,'Leftover network markers')
    print('Earlier' if previous else 'Current',total,'menu and asset comparisons. One late answer, then expiry:',
          run({'fleet'},False,answer={'fleet'}))


if __name__=='__main__':
    caller=('common/scripted_effects/sihai_covert78.txt:28 @ scripted effect sh292_resolved '
            'at file: events/sihai_operation92.txt line: 622')
    line=f'[2200.1.3] Log effect, {caller}. SIHAI292 RESOLVED sh222_fleet A / B'
    need(EFFECT.search(line) and not EFFECT.search(line.replace('operation92','other')),'Unverified log source')
    p=ArgumentParser(description=__doc__)
    p.add_argument('mods',type=Path,nargs='+')
    p.add_argument('--before',type=Path)
    args=p.parse_args()
    if args.before:
        check(args.before,True)
    for mod in args.mods:
        check(mod)
