"""Replay the existing operations entry in a generated local collection.

python3 -IB tools/check_influence268.py GAME MOD [--before PRIOR_MOD]
The actor, diplomatic facts and network snapshots are controlled inputs.
A normalized weight is neither a paid operation nor an allocation receipt.
"""
from argparse import ArgumentParser
from fractions import Fraction
from itertools import product
from operator import gt, ge, le
from pathlib import Path
import sys

sys.path.insert(0,str(Path(__file__).resolve().parent))
from check_engine_scopes import named, statements
from prepare_dpe46 import need, compact, block as parsed_block
from check_envelope274 import affordability, units_formula
from prepare_influence268 import HIRE_MARKER, HIRE_BANDS
from prepare_influence268 import BONUS, BUDGET, FLOOR, MARKER, STOCK, prepare, revised, adjustment


def replay(game,mod,before=None,*,weight_only=False):
    if before:
        need((before/'common/ai_budget').is_dir(),'Missing prior mod root')
    old=(before/STOCK if before and (before/STOCK).exists() else game/STOCK)
    if before and old.read_bytes()!=(game/STOCK).read_bytes():
        # A previous player build may already have the nomination weight.
        # Replay it as well, and still compare all unrelated bytes to stock.
        prior,_=replay(game,before,weight_only=True)
        need(prior(cost=.25,minimum=True)==20 and prior(cost=.25)[1]==Fraction(3,40),
             'The prior build must have only the original preference')
        old=game/STOCK
    data=(mod/STOCK).read_bytes()
    if weight_only:
        # Archived control for the dispatch/price regression. Verify that only
        # one native weight was appended and the minimum remained unmodified.
        text=data.decode('utf-8')
        body=parsed_block(text,BUDGET)
        weight=parsed_block(body,'weight')
        first=weight.index('modifier = {\n            factor = 1.5\n            has_global_flag = sh_runtime40_ready')
        section=parsed_block(weight[first:],'modifier')
        need('sh78_live=yessh78_probe=yes' in compact(section)
             and compact(text.replace(section,'',1))==compact(old.read_text()),'Bad archived budget')
    else:
        for segment,kind in [(BONUS,'budget')]+[(adjustment(n),'min'+str(n+20)) for n in range(1,6)]:
            note=' OR = { log = "SIHAI268 READ '+kind+' [This.Owner.GetName] / [This.Target.GetName]" always = yes }'
            data=data.replace(segment.replace(MARKER,MARKER+note).encode(),segment.encode(),1)
        for segment,kind in HIRE_BANDS:
            note=' OR = { log = "SIHAI282 FUND '+kind+' [This.Owner.GetName] / [This.Target.GetName]" always = yes }'
            data=data.replace(segment.replace(HIRE_MARKER,HIRE_MARKER+note).encode(),segment.encode(),1)
        need(data==revised(game) and data.replace(BONUS.encode(),b'',1).replace(FLOOR.encode(),b'',1)==old.read_bytes(),
             'Changes outside the priority and the requested minimum')
    for key,payload in [('mod/last/'+STOCK.upper(),b''),
                        ('mod/first/common/ai_budget/z.txt',(BUDGET+' = {}').encode())]:
        try:
            prepare(game,{key:payload})
        except ValueError as error:
            need('Conflicting influence provider' in str(error),str(error))
        else:
            raise AssertionError('Accepted duplicate provider '+key)
    def budgets(path):
        return {k:v for k,v,_ in statements(path.parent,path.name)}
    original,updated=budgets(old),budgets(mod/STOCK)
    decisions=original['influence_expenditure_decisions']
    need(named(named(decisions,'potential'),'always')=='yes','Review competing decisions budget')
    competition=sum(Fraction(named(named(original[key],'weight'),'weight'))
                    for key in ('influence_expenditure_decisions','influence_expenditure_stations'))
    gates={k:v for file in ('sihai_covert78','sihai_funding','sihai_inquiry90','sihai_partner79','sihai_network')
           for k,v,_ in statements(mod/'common/scripted_triggers',file+'.txt')}

    can_pay = affordability(mod)
    price,_ = units_formula(mod)

    def run(stock=251,level=20,power=10,topic='f',fresh='',*,extra=(),omit=(),
            second=None,net=None,energy=400,rate=4,income=4,tradition=False,cost=0,upkeep=0,
            quote=False,minimum=False,**facts):
        flags={'sh78_window','sh130_pending','sh86_peer@B',*extra}
        names={'f':'fleet','t':'treaties'}
        flags.update('sh130_need_'+names[k]+'@B' for k in topic)
        flags.difference_update(omit)
        def network(peer,**overrides):
            return dict(dict(peer=peer,owner=True,leader=True,posted=True,level=level,
                             power=power,bid=True,nominated=True,busy=False,primitive=False,
                             marks=(),assets=0,limit=50,wild=False),**overrides)
        networks=[network('B',**(net or {}))]
        if second is not None:
            other=dict(level=80,power=99,bid=False,nominated=False)
            other.update(second)
            networks.append(network('C',**other))
        baseline={'sh_028_active','has_nemesis','sh_mode30_civil','sh_active','has_communications',
                  'has_rival','sh78_focus','sh130_same','sh_runtime40_ready','is_playable'}
        absent={'is_at_war','is_neighbor_of','has_overlord','is_in_federation_with','has_defensive_pact',
                'sh_no_reentry','sh_mode30_inputs','sh_d35_hold','sh_joint_alert','sh_deficit',
                'sh_mode30_alarm','sh_runway_short','is_running_espionage_operation','sh_player28',
                'is_galactic_emperor','is_homicidal','has_ascension_perk'}
        need(set(facts)<=baseline|absent,'Unused fixture')
        def block(body,scope='country',n=None):
            return all(test(row,scope,n) for row in body)
        def test(row,scope,n):
            k,v,_=row
            if k in ('log','always'):
                return k=='always' and v=='yes'
            if k=='check_variable_arithmetic':
                need(scope=='country','Foreign cost check')
                if named(v,'which')=='value:sh_operation_units|MODIFIER|operations_cost_mult|UNITS|45|':
                    need(len(v)==2 and v[1].operator=='=' and v[1][0]=='value','Bad hire band')
                    return price(cost,45)==int(v[1][1])
                return can_pay(v,stock,rate,cost,upkeep)
            if k=='check_modifier_value':
                value=next(r for r in v if r[0]=='value')
                need(named(v,'modifier') in ('operations_cost_mult','operations_upkeep_mult')
                     and value.operator in ('>','<='),'Unknown modifier')
                actual={'operations_cost_mult':cost,'operations_upkeep_mult':upkeep}[named(v,'modifier')]
                return {'>':gt,'<=':le}[value.operator](actual,float(value[1]))
            if k=='AND':
                return block(v,scope,n)
            if k in ('OR','NOR','NOT'):
                return any(test(r,scope,n) for r in v)==(k=='OR')
            if k in ('count_spynetwork','any_spynetwork'):
                need(scope=='country' and n is None,'Nested or foreign network')
                if k=='any_spynetwork':
                    return any(block(v,'network',p) for p in networks)
                count=next(r for r in v if r[0]=='count')
                need(count.operator=='>=','Unexpected comparison')
                return sum(block(named(v,'limit'),'network',p) for p in networks)>=int(count[1])
            if k in ('owner','target','leader'):
                need(scope=='network','Wrong network parent')
                return block(v,'country' if k=='owner' else k,n)
            if k=='exists':
                return n['peer'] is not None if v=='target' else n[v]
            if k in ('is_owned_by','has_envoy_task'):
                need(scope=='leader','Wrong posted agent scope')
                if k=='is_owned_by':
                    return n['owner'] and v=='prev.owner'
                return n['posted'] and named(v,'task')=='spy_network' and named(v,'target')=='prev.target'
            if k=='is_same_value':
                return n['owner'] and v in ('root','$SELF$')
            if k=='is_primitive':
                return n['primitive']==(v=='yes')
            if k=='is_wilderness_empire':
                need(scope=='target','Only the actual target can be wilderness')
                return n['wild']==(v=='yes')
            if k in ('is_spynetwork_max_level','num_espionage_assets'):
                need(scope=='network','Wrong vacancy scope')
                return n['limit']<int(v) if k=='is_spynetwork_max_level' else n['assets']==int(v)
            if k=='has_spynetwork_flag':
                need(scope=='network','Wrong network flag scope')
                if v in ('sh146_vacancy','sh222_human','sh222_fleet','sh222_terms'):
                    return v in n['marks']
                return n[{'sh86_bid_probe':'bid','sh78_nominated':'nominated'}[v]]
            if k=='has_country_flag':
                need(scope=='country','Wrong question scope')
                return (v.replace('@prev.target','@'+n['peer']).replace('@$PEER$','@'+n['peer'])
                        if n else v) in flags
            if k=='has_global_flag':
                return facts.get(v,v in baseline)
            if k=='has_tradition':
                return tradition and v=='tr_subterfuge_finish'
            if k=='sh_trend_fresh':
                need(n['peer']=='B','Wrong target for evidence')
                return {'relative_fleet':'f','diplomatic_pacts':'t'}[named(v,'INTEL')] in fresh
            if k in ('is_spynetwork_level','has_available_spy_power'):
                return {'>=':ge}[row.operator](n['level' if k=='is_spynetwork_level' else 'power'],int(v))
            if k in ('has_resource','has_monthly_income'):
                field=next(r for r in v if r[0] in ('amount','value'))
                pair=(stock,energy) if k=='has_resource' else (income,rate)
                amount=dict(zip(('influence','energy'),pair))[named(v,'type') or named(v,'resource')]
                return {'>':gt,'>=':ge}[field.operator](amount,int(field[1]))
            if k=='is_running_espionage_operation' and scope=='network':
                return n['busy']==(v=='yes')
            if k in baseline|absent:
                return facts.get(k,k in baseline)==(v!='no')
            return block(gates[k],scope,n)==(v!='no')

        def weight(budget):
            if not block(named(budget,'potential')):
                return Fraction()
            clauses=named(budget,'weight')
            total=Fraction(named(clauses,'weight'))
            for k,v,_ in clauses:
                if k=='modifier' and block([r for r in v if r[0]!='factor']):
                    total*=Fraction(named(v,'factor'))
            return total
        if quote:
            return block(gates['sh78_funded']), block(gates['sh78_live'],'network',networks[0])
        a,b=weight(original[BUDGET]),weight(updated[BUDGET])
        if minimum:
            if not b:
                return None
            request=named(updated[BUDGET],'desired_min')
            result=int(named(request,'base'))
            hits=0
            for key,terms,_ in request:
                if key=='modifier' and block([r for r in terms if r[0]!='add']):
                    hits+=1
                    result+=int(named(terms,'add'))
            need(hits<=1,'Overlapping bill bands')
            return result
        if b!=a:
            need(not block(gates['sh90_inquiry']) and not block(gates['sh_inquiry_envelope']),
                 'Two spending routes active')
        return a,b

    return run,competition


def check(game,mod,before):
    run,competition=replay(game,mod,before)
    topics=('','f','t','ft')
    count=0
    for args in product((250,251),(19,20,40,60,80),(9,10),topics,topics,(False,True)):
        stock,level,power,topic,fresh,tradition=args
        a,b=run(*args[:-1],tradition=tradition)
        active=stock>250 and level>=20 and power>=10 and bool(set(topic)-set(fresh))
        need(b==a*(Fraction(3,2) if active else 1),f'Wrong native weight {args}: {a} -> {b}')
        count+=1
    blocked=[dict(extra=[key]) for key in ('sh78_rest','sh130_review_fleet@B','sh120_review@B',
        'sh130_pause_fleet@B','sh79_partner','sh_hit_unknown','sh_observing','sh_gathering','sh_defend',
        'sh_watch79@B','sh_probe_spacing','sh_field','sh_cancel@B')]
    blocked.extend(dict(omit=[key]) for key in ('sh78_window','sh130_pending','sh86_peer@B'))
    blocked.extend(dict(net={key:False}) for key in ('owner','posted','leader','bid','nominated'))
    blocked.extend([dict(net={'busy':True}),dict(net={'primitive':True}),dict(second={}),
                    dict(level=19,second={'leader':False}),dict(power=9,second={'leader':False}),
                    dict(topic='',extra=['sh130_need_fleet@C'],second={'leader':False}),
                    dict(omit=['sh86_peer@B'],extra=['sh86_peer@C'],second={'leader':False}),
                    dict(net={'leader':False},second={}),dict(net={'posted':False},second={'leader':False}),
                    dict(stock=250,second={'leader':False}),dict(energy=399),dict(rate=3),dict(income=0)])
    for key in ('sh_runtime40_ready','sh_028_active','sh_active','has_nemesis','sh130_same','has_communications'):
        blocked.append({key:False})
    for key in ('is_at_war','sh_joint_alert','sh_mode30_inputs','sh_d35_hold','sh_deficit',
                'is_running_espionage_operation','sh_mode30_alarm','has_defensive_pact'):
        blocked.append({key:True})
    for case in blocked:
        a,b=run(**case)
        need(b==a,'Added preference despite '+repr(case))
        need(run(**case,minimum=True,cost=.25)==(20 if a else None),'Wrong minimum despite '+repr(case))
    a,b=run()
    need((a,b)==(Fraction(1,20),Fraction(3,40)),'Wrong basic priority')
    need(run(second={'leader':False})[1]==b*Fraction(9,2),'Unstaffed network changed the new factor')
    for permille,topic,fresh in product((-250,0,1,49,50,51,99,100,101,149,150,151,199,200,201,249,250),topics,topics):
        price=20+(max(permille,0)+49)//50 if set(topic)-set(fresh) else 20
        ask=run(minimum=True,cost=permille/1000,topic=topic,fresh=fresh)
        need(ask==price,f'Wrong minimum at {permille}/1000: {topic}/{fresh} {ask} vs {price}')
    need(competition==1,'Review decision and station baseline')
    print(count,'native cases, 272 minimums and',len(blocked),'veto cases. Against basic decisions and stations:',
          f'{float(a/(competition+a)):.2%} -> {float(b/(competition+b)):.2%} of the three weights. No spend inferred.')


if __name__=='__main__':
    cli=ArgumentParser(description=__doc__)
    cli.add_argument('game',type=Path)
    cli.add_argument('mod',type=Path)
    cli.add_argument('--before',type=Path)
    args=cli.parse_args()
    check(args.game,args.mod,args.before)
