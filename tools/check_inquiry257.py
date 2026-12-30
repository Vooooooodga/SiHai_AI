"""Replay the actual ordinary dual-question budget and observer rules.

python3 -IB tools/check_inquiry257.py [PLAYER_COLLECTION] [OBSERVER_COLLECTION]
Local scripts only. Diplomatic legitimacy and current staffing are supplied
inputs. A positive budget potential never implies allocation or a paid order.
"""
from collections import Counter, defaultdict
from itertools import product
from operator import ge, gt
from pathlib import Path
import sys

sys.path.insert(0,str(Path(__file__).resolve().parent))
from check_collection_log79 import EFFECT
from check_engine_scopes import DEFAULT, named, statements
from evidence_inquiry import _inquiry_handoff
from prepare_dpe46 import need

ADAPTER=DEFAULT.parents[1]/'integrations/espionage/mod/sihai_espionage'


def check(player=None):
    core,mod=(player,player) if player else (DEFAULT,ADAPTER)
    def load(root, name):
        return {k:v for k,v,_ in statements(root/'common/scripted_triggers',name)}
    triggers=load(mod,'sihai_inquiry90.txt')
    triggers.update(load(core,'sihai_funding.txt'))
    def run(stock=201, income=3, energy=10, tier=4, *, target='B', extra=(), omit=(),
            fresh=(), other=False, pair=True, level=20, power=10, funded=True,
            busy=False, station=True):
        flags={'sh78_window','sh130_pending','sh86_peer@B','sh130_need_fleet@B',
               'sh130_need_treaties@B','sh78_nominated','sh86_bid_probe'}
        flags.update(extra)
        flags.difference_update(omit)
        def check_block(body, scope):
            return all(evaluate(row,scope) for row in body)
        def evaluate(row,scope):
            k,v,loc=row
            if k=='check_modifier_value':  # unmodified operations prices in this fixture
                value=next(r for r in v if r[0]=='value')
                need(named(v,'modifier') in ('operations_cost_mult','operations_upkeep_mult')
                     and value.operator=='<=','Unknown modifier')
                return 0<=float(value[1])
            if k in ('AND','OR','NOR','NOT'):
                hits=(evaluate(r,scope) for r in v)
                if k=='AND':
                    return all(hits)
                return any(hits)==(k=='OR')
            if k in ('sh_inquiry_margin','sh_inquiry_payback','sh90_case','sh90_dual_repay','sh_grant28_native'):
                return check_block(triggers[k],scope)==(v!="no")
            if k=='owner':
                need(scope in ('N','M'),'Wrong owner scope')
                return check_block(v,scope+'A')
            if k in ('any_spynetwork','count_spynetwork'):
                need(scope=='A','Foreign or nested network search')
                networks=('N','M') if other else ('N',)
                if k=='any_spynetwork':
                    return any(check_block(v,n) for n in networks)
                return sum(check_block(named(v,'limit'),n) for n in networks)>=int(named(v,'count'))
            if k=='exists':
                return v!='leader' or station
            if k=='is_same_value':
                return v in ('root','$SELF$')
            if k in ('has_country_flag','has_spynetwork_flag'):
                if '@prev.target' in v:
                    need(scope in ('NA','MA'),'Missing network reference')
                    v=v.replace('prev.target',target if scope=='NA' else 'C')
                return v in flags
            if k=='sh_trend_fresh':
                need(named(v,'PEER')=='prev.target' and scope=='NA','Wrong evidence owner')
                return named(v,'INTEL') in fresh
            if k in ('has_resource','resource_income_compare','has_monthly_income'):
                amount=next(x for x in v if x[0] in ('amount','value'))
                resource=named(v,'type') or named(v,'resource')
                actual=stock if k=='has_resource' else {'energy':energy,'influence':income}[resource]
                return {'>':gt,'>=':ge}[amount.operator](actual,float(amount[1]))
            if k in ('is_difficulty','is_spynetwork_level','has_available_spy_power'):
                return {'>':gt,'>=':ge}[row.operator](
                    {'is_difficulty':tier,'is_spynetwork_level':level,'has_available_spy_power':power}[k],int(v))
            if k in ('sh78_funded','is_running_espionage_operation','sh_probe28_station',
                     'sh78_pair','sh78_probe','sh_d35_hold','sh_mode30_inputs',
                     'sh_joint_alert','sh114_can_probe'):
                return {'sh78_funded':funded,'is_running_espionage_operation':busy,
                        'sh_probe28_station':station,'sh78_pair':pair,'sh78_probe':pair}.get(k,False)==(v=='yes')
            raise AssertionError((k,loc))
        return check_block(triggers['sh90_inquiry'],'A')

    changed=0
    total=0
    for stock,inc,energy,tier,level in product((180,200,201,249,250,251),(2,3,4),(9,10),(3,4),(9,10,19,20)):
        native=stock>250 and level>=20
        old=stock>250 or (tier>3 and stock>200 and inc>=4 and energy>9)
        common=not native and level>=10
        base=run(stock,inc,energy,tier,level=level,omit=['sh130_need_fleet@B'])
        both=run(stock,inc,energy,tier,level=level)
        expected=common and (old or (tier>3 and stock>200 and inc>=3 and energy>9))
        need(base==(common and old) and both==expected,'Budget boundary changed unexpectedly')
        changed+=int(both and not base)
        total+=1
    for flag in ('sh78_nominated','sh86_bid_probe','sh130_pending','sh86_peer@B',
                 'sh130_need_fleet@B','sh130_need_treaties@B','sh78_window'):
        need(not run(omit=[flag]),'Missing stamp still eligible '+flag)
    for args in [dict(extra=[key]) for key in ('sh_hazard','sh130_pause_fleet@B',
              'sh130_pause_treaties@B','sh_defend')]+[dict(fresh=[key]) for key in
              ('relative_fleet','diplomatic_pacts')]+[dict(target='C'),dict(other=True),
              dict(pair=False),dict(power=9),dict(station=False),dict(busy=True),dict(funded=False)]:
        need(not run(**args),'Unsafe mandate '+str(args))
    print(f'{total} paired local budget cases. Dual mandate alone newly eligible in {changed}. '
          'Missing, stale, diverted and conflicting mandates rejected.')


def evidence(observer=None):
    for kind,name in [('shared','sihai_gather106'),('dedicated','sihai_covert78')]:
        source='common/ai_espionage/operations/'+name+'.txt'
        marker='SIHAI257 READ '+kind+' A / B'
        example='[2202.3.5] Log trigger, file: '+source+' line: 4. '+marker
        need(EFFECT.search(example)[4]==marker,'Missing operation policy read')
        for forged in [example.replace('trigger','effect'),example.replace(name,'other')]:
            need(not EFFECT.search(forged),'Wrong policy witness')
        if observer:
            content=(observer/source).read_text(encoding='utf-8-sig')
            need(content.count('SIHAI257 READ '+kind+' ')==1,'Missing isolated observer')
    case=defaultdict(list,{'SIHAI117 BID':[((1,1),'operation')],
                           'SIHAI257 OPEN':[((1,2),'ordinary')],
                           'SIHAI257 READ':[((2,3),'shared'),((2,4),'shared'),
                                            ((3,5),'dedicated'),((3,7),'shared'),((241,8),'shared')],
                           'SIHAI92 CREATE':[((3,6),'outside')]})
    issues=Counter()
    result,=_inquiry_handoff(case,300,issues,240)
    need('通用菜单读到提名 1 天，专用菜单 1 天' in result and '同向行动已创建' in result,
         'Read order or deduplication failed')
    case['SIHAI117 BID'].append(((24,9),'operation'))
    need(not list(_inquiry_handoff(case,300,issues,240)) and sum(issues.values())==1,
         'Ambiguous windows accepted')
    print('Separate operation policy witnesses, event order and duplicate controls passed.')


if __name__=='__main__':
    check(Path(sys.argv[1]) if len(sys.argv)>1 else None)
    evidence(Path(sys.argv[2]) if len(sys.argv)>2 else None)
