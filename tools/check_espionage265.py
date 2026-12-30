"""Replay ordinary gather preferences and funding in a generated collection.

python3 -IB tools/check_espionage265.py [--before OLD] PLAYER [OBSERVER]
One staffed rival network. Hold diplomatic eligibility and unrelated policies
constant. A preference, a budget condition and a purchase are distinct.
"""
from argparse import ArgumentParser
from itertools import product
from operator import ge, gt
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
from check_engine_scopes import named, statements
from prepare_dpe46 import need


def replay(mod):
    def load(folder, *files):
        return {k:v for file in files for k,v,_ in statements(mod/'common'/folder, file+'.txt')}
    gates=load('scripted_triggers','sihai_covert78','sihai_inquiry90','sihai_funding')
    policies=load('ai_espionage/operations','sihai_covert78','sihai_gather106')

    if 'sh_inquiry_margin' in gates:
        from check_envelope274 import price_formula
        margin=price_formula(mod)[2]

    def run(questions='ft', miss='', fresh='', review='', pause='', stock=201, income=3,
            *, extra=(), same=True, pending=True, power=10, tier=4, cost=0):
        net={'sh78_nominated','sh86_bid_probe'}
        flags={'sh78_window','sh86_peer@B',*extra}
        if pending:
            flags.add('sh130_pending')
        for topic,name in [('f','fleet'),('t','treaties')]:
            for tag,source in [('need',questions),('miss',miss),('pause',pause)]:
                if topic in source:
                    flags.add('sh130_'+tag+'_'+name+'@B')
        if 'f' in review:
            flags.add('sh130_review_fleet@B')
        if 't' in review:
            flags.add('sh130_review@B')
        fixed=dict(sh78_pair='yes',sh78_funded='yes',sh_probe28_station='yes',
                   is_running_espionage_operation='no',has_rival='prev.target',is_neighbor_of='other',
                   is_same_value='root',is_xenophobe='no',has_valid_civic='none',always='yes',
                   sh_d35_hold='no',sh_mode30_inputs='no',sh_joint_alert='no',sh166_blind_bid='no',
                   sh114_can_probe='no',sh114_context='no',sh268_repeat='no',sh223_repeat='no',sh223_fit='no')
        def block(body,owner=False):
            return all(test(row,owner) for row in body)
        def test(row,owner):
            k,v,_=row
            if k=='sh_inquiry_margin':
                need(owner,'Wrong recovery scope')
                return margin(gates[k],named(v,'MONTHS'),stock,income,cost)
            if k=='check_modifier_value':
                value=next(r for r in v if r[0]=='value')
                need(named(v,'modifier') in ('operations_cost_mult','operations_upkeep_mult')
                     and value.operator=='<=','Unknown modifier')
                return cost<=float(value[1])
            if k in ('AND','OR','NOT','NOR'):
                if k=='AND':
                    return block(v,owner)
                return any(test(item,owner) for item in v)==(k=='OR')
            if k=='owner':
                need(not owner,'Unexpected nested owner')
                return block(v,True)
            if k=='any_spynetwork':
                need(owner,'Network search outside actor')
                return block(v)
            if k=='count_spynetwork':
                need(owner and named(v,'count')=='2','Unexpected network count')
                return False
            if k=='exists':
                return v in ('owner','target','leader')
            if k in ('has_country_flag','has_spynetwork_flag'):
                need(owner==(k=='has_country_flag'),'Wrong flag scope')
                return v.replace('@prev.target','@B').replace('@$PEER$','@B') in (flags if owner else net)
            if k=='sh_trend_fresh':
                need(owner and named(v,'PEER') in ('prev.target','$PEER$'),'Wrong evidence source')
                return {'relative_fleet':'f','diplomatic_pacts':'t'}[named(v,'INTEL')] in fresh
            if k=='sh130_same':
                return same
            if k in ('has_resource','resource_income_compare','has_monthly_income'):
                field=next(r for r in v if r[0] in ('amount','value'))
                resource=named(v,'type') or named(v,'resource')
                actual=stock if k=='has_resource' else {'influence':income,'energy':10}[resource]
                return {'>':gt,'>=':ge}[field.operator](actual,int(field[1]))
            if k in ('is_difficulty','is_spynetwork_level','has_available_spy_power'):
                n={'is_difficulty':tier,'is_spynetwork_level':10,'has_available_spy_power':power}[k]
                return {'>':gt,'>=':ge}[row.operator](n,int(v))
            if k=='log':
                return False  # observer OR includes always = yes
            if k in fixed:
                return fixed[k]==v
            if k=='sh130_open':
                need(owner and named(v,'PEER')=='prev.target','Changed question target')
            return block(gates[k],owner)==(v!='no')

        def score(policy):
            parts=named(policies[policy],'weight')
            value=float(named(parts,'base'))
            for k,v,_ in parts:
                if k=='base':
                    continue
                need(k=='modifier','Unexpected score clause')
                if block([r for r in v if r[0] not in ('weight','factor')]):
                    value=float(named(v,'weight',value))*float(named(v,'factor','1'))
            return value
        return (score('sh106_gather'),score('sh78_policy_probe'),block(gates['sh86_menu']),
                block(gates['sh90_case']),block(gates['sh90_inquiry'],True),
                block(gates['sh130_open'],True))
    return run


def check(current,before):
    run=replay(current)
    # Previous selector awarded a preference to the only question after
    # the retry ceased to be affordable and during review of a fresh report.
    if before:
        old=replay(before)
        for case in (dict(questions='t',miss='t'), dict(questions='f',review='f')):
            need(old(**case)[:2]==(40,30) and run(**case)[:2]==(10,0),'Stale probe still preferred')
        for case in (dict(miss='t'),dict(review='f')):
            need(old(**case)[:5]==(40,30,True,True,True) and
                 run(**case)[:5]==(40,30,True,True,False),'Dual repayment leaked to one topic')

    topics=('','f','t','ft')
    count=0
    for need_set,miss,fresh,review,pause in product(topics[1:],topics,topics,topics,topics):
        free=set(need_set)-set(fresh)-set(pause)
        for stock,income in ((200,4),(201,3),(250,3),(201,4),(251,3)):
            standard=stock>250 or (stock>200 and income>=4)
            eligible=free-set(review)-(set() if standard else set(miss))
            active=bool(eligible)
            retry=1.75 if eligible&set(miss) else 1
            funded=active and (standard or (stock>200 and len(eligible)==2))
            expected=(40*retry if active else 10,30*retry if active else 0,
                      active,active,funded,bool(free))
            case=(need_set,miss,fresh,review,pause,stock,income)
            actual=run(*case)
            need(actual==expected,f'{case}: got {actual}, expected {expected}')
            count+=1
    need(run('t','t',stock=251)[:2]==(70,52.5) and run('t','t',stock=231)[-1],
         'Rechecked pre-debit threshold in a paid receipt')
    need(run('',pending=False)[:2]==(40,30),'Pre-snapshot nomination lost')
    need(run('',pending=True)[:2]==(10,0),'Missing both questions')
    need(run('ft',miss='f',review='f',stock=251)[:2]==(40,30),'Borrowed retry from blocked topic')
    need(run('ft',extra=['sh130_review@C','sh130_miss_fleet@C'])[4],'Other target leaked')
    need(run('ft',extra=['sh120_review@B'])[:5]==(40,30,True,True,False),'Fleet review ignored')
    for case in (dict(same=False),dict(power=9),dict(extra=['sh79_defer@B']),
                 dict(questions='f',extra=['sh120_review@B'])):
        need(run(**case)[:5]==(10,0,False,False,False),f'Eligibility bypass {case}')
    print(count,'paired question, fresh evidence, review, pause and cost checks passed')


if __name__=='__main__':
    parser=ArgumentParser(description=__doc__)
    parser.add_argument('collection',type=Path,nargs='+')
    parser.add_argument('--before',type=Path)
    args=parser.parse_args()
    for path in args.collection:
        check(path,args.before)
