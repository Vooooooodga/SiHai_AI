"""Paired script replays. Compare the candidate pool and a fixed-seed draw.
The draw is a test sampler, not a reconstruction of the engine RNG.

python3 -IB tools/check_fog264.py [--before OLD_MOD] [MOD ...]
"""
import argparse
from itertools import product
from operator import eq, ge, gt, lt
from pathlib import Path
from random import Random
import sys

sys.path.insert(0,str(Path(__file__).resolve().parent))
from check_engine_scopes import DEFAULT, named, statements
from prepare_dpe46 import need


def invitation(mod):
    """Locate the real inner neighbour draw by its target-scoped cooldown."""
    def draws(body):
        for k,v,_ in body:
            if isinstance(v,list):
                if k=='random_neighbor_country' and named(named(v,'set_timed_global_flag',[]),'flag')=='sh_coal77_invite@prevprev':
                    yield v
                yield from draws(v)
    rules=list(statements(mod/'common/scripted_effects','sihai_containment.txt'))
    draw,=draws(named(rules,'sh_coal35_review'))
    return draw


def checks(mod, old=None):
    rules={k:v for f in ('sihai','sihai_plan','sihai_containment','sihai_trend','sihai_warning166')
           for k,v,_ in statements(mod/'common/scripted_triggers',f+'.txt')}
    expand={'sh_coal35_room','sh_treasury','sh_diplomatic_capacity','sh_free','sh_speaker',
            'sh_coal77_listener','sh_coal38_contact','sh240_motive','sh222_unpledged','sh_trend_fresh'}
    ops={'=':eq,'>':gt,'>=':ge,'<':lt}
    def test(body, who, args=None):
        def evaluate(row):
            key,val,loc=row
            if key in ('OR','AND','NOR','NOT'):
                hits=map(evaluate,val)
                return all(hits) if key=='AND' else any(hits)==(key=='OR')
            if key in ('root','prev'):
                return test(val,who[key],args)
            if key in expand:
                return test(rules[key],who,val if isinstance(val,list) else [])==(val!='no')
            if key in ('has_resource','has_monthly_income','check_variable'):
                field,value=val
                return ops[value.operator](who[(key,field[1])],int(value[1]))
            if key=='is_difficulty':
                return ops[row.operator](who[key],int(val))
            if key in ('has_intel','has_stale_intel'):
                need(named(args,'PEER')=='prev' and named(args,'INTEL')=='relative_fleet','Wrong intel')
                return who['report']!='unknown' if key=='has_intel' else who['report']=='stale'
            if key=='relative_power':
                need(who['report']=='fresh' and named(val,'who')=='prev','Unseen strength used')
                return ops[val[-1].operator](who['strength'],0)
            if key=='factor':
                return True
            if key in ('sh_bond28_wary','sh_role44_stake'):
                return who[key]
            if isinstance(val,str) and val=='$PEER$':
                val=named(args,'PEER')
            if key not in who:
                raise ValueError((key,loc))
            if isinstance(who[key],set):
                return val in who[key]
            return who[key]==val
        return all(map(evaluate,body))

    draw=invitation(mod)
    need([k for k,v,_ in draw]==['limit','weights','set_timed_global_flag','if','else']
         and named(named(draw,'set_timed_global_flag'),'days')=='270'
         and [k for k,_,_ in named(draw,'else')]==['log'],'Retry, charge or retaliation on silence')
    gate=named(named(draw,'if'),'limit')
    answer=named(named(draw,'if'),'if')
    need(named(named(answer,'limit'),'sh_coal35_known') and
         named(named(answer,'limit'),'sh_coal35_danger'),'Tip bypasses independent evidence')
    def contacts(**facts):
        actor=dict(has_communications={'prev'},is_at_war_with=set(),is_hostile=set(),has_rival=set(),
                   has_truce=set(),sh_bond28_wary=False,has_defensive_pact=set(),is_in_federation_with=set(),
                   sh_role44_stake=False)
        actor[('check_variable','sihai_opportunism_prob')]=85
        peer=dict(root=actor,prev=actor,is_country_type='default',is_ai='yes',is_same_value='other',
                  has_communications={'root','prevprev','prev'},has_country_flag={'sh_d35_ready'},
                  sh_active='yes',sh_028_active='yes',sh_mode30_civil='yes',sh_rationing='no',
                  is_at_war='no',is_subject='no',is_nomadic='no',is_homicidal='no',has_valid_civic='none',
                  sh_bond28_wary=False,is_neighbor_of={'prevprev'},has_truce=set(),has_rival=set(),
                  is_hostile=set(),has_defensive_pact={'root'},has_research_agreement=set(),
                  has_commercial_pact=set(),is_in_federation_with=set(),is_overlord_to=set(),
                  has_non_aggression_pact=set(),sh_role44_stake=False)
        peer.update({('has_resource','energy'):351,('has_resource','minerals'):251,
                     ('has_monthly_income','energy'):1,('has_monthly_income','minerals'):1,
                     ('check_variable','sihai_opportunism_prob'):85})
        peer.update(facts)
        return peer

    def pool(script, candidates):
        weights=named(script,'weights',[])
        result=[]
        for peer in candidates:
            score=0
            if test(named(script,'limit'),peer):
                score=float(named(weights,'base',1))
                for k,v,_ in weights:
                    if k=='modifier' and test(v,peer):
                        score*=float(named(v,'factor'))
            result.append(score)
        return result
    def pick(scores,seed):
        return Random(seed).choices(range(len(scores)),weights=scores,k=1)[0] if any(scores) else None

    # Two possible recipients. Only the first one's private state changes.
    reference=[contacts(),contacts()]
    baseline=pool(draw,reference)
    need(baseline==[1,1] and test(gate,reference[0]),'Positive control failed')
    previous=invitation(old) if old else None
    moved=cases=0
    for cash,ore,busy,other,fleet in product((350,351),(250,251),(False,True),(False,True),(-1,1)):
        peer=contacts(fleet_power=fleet)
        peer[('has_resource','energy')]=cash
        peer[('has_resource','minerals')]=ore
        if busy:
            peer['has_country_flag'].add('sh_watch')
        if other:
            peer['has_country_flag'].add('sh_coal77_tracking')  # already watching a different target
        scores=pool(draw,[peer,reference[1]])
        need(scores==baseline,'Hidden state changed eligible listeners or invitation weight')
        need(test(gate,peer)==(cash>350 and ore>250 and not busy and not other),
             'Recipient lost local veto or accepted a second target')
        prior=pool(previous,[peer,reference[1]]) if previous else None
        for seed in range(64):
            need(pick(scores,seed)==pick(baseline,seed),'Draw changed')
            if previous:
                moved+=pick(prior,seed)!=pick(pool(previous,reference),seed)
            cases+=1

    for fact,val in [('has_communications',set()),('is_hostile',{'prev'}),('has_rival',{'prev'}),
                     ('is_at_war_with',{'prev'}),('sh_bond28_wary',True),('has_defensive_pact',{'prev'})]:
        peer=contacts()
        peer['root'][fact]=val
        need(pool(draw,[peer])==([1.5] if fact=='has_defensive_pact' else [0]),'Public '+fact)
    for facts in (dict(is_ai='no'),dict(is_same_value='prevprev'),dict(has_communications=set())):
        need(pool(draw,[contacts(**facts)])==[0],'Invalid recipient')
    for facts in (dict(is_at_war='yes'),dict(is_subject='yes'),dict(sh_bond28_wary=True),
                  dict(has_communications={'root'}),dict(has_defensive_pact=set())):
        peer=contacts(**facts)
        need(pool(draw,[peer])==[1] and not test(gate,peer),'Private veto became a sender filter')

    # A known local claim can motivate a question. A missing or stale
    # assessment cannot pass the peaceful border comparison.
    for status,power in product(('unknown','stale','fresh'),(-1,0,1)):
        peer=contacts(sh_w130_open='yes',sh_pressure='no')
        peer['root'].update(report=status,strength=power,is_difficulty=5,sh_028_active='yes',
                            has_country_flag={'sh_incoming_claim@prev','sh_stellar79'},has_overlord=set(),
                            is_overlord_to=set(),has_non_aggression_pact=set())
        need(test(rules['sh166_uncertain'],peer)==(status!='fresh'),'Unknown contact control')
        need(test(rules['sh236_quiet'],peer)==(status=='fresh'),'Quiet contact visibility')
    print(cases,'paired draws, no changes; 9 border controls passed')
    if previous:
        need(moved>0,'Previous build did not reproduce the prefilter')
        print('Previous invitation recipient changes:',moved)


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--before',type=Path)
    parser.add_argument('mod',type=Path,nargs='*')
    opts=parser.parse_args()
    for path in opts.mod or [DEFAULT]:
        checks(path,opts.before)
