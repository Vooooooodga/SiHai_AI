"""Replay the eight peacetime investigation menus on a staffed, idle network.

python3 -IB tools/check_probe290.py PLAYER [OBSERVER] [--before OLD_PLAYER]
The original network is eligible without a nomination. We check score changes,
not which operation the engine bought or whether it produced intelligence.
"""
from argparse import ArgumentParser
from operator import ge, gt
from pathlib import Path
import sys

sys.path.insert(0,str(Path(__file__).resolve().parent))
from check_engine_scopes import named, statements
from check_envelope274 import affordability
from check_espionage_stack import STRATEGIES, menu, read, rows, top
from prepare_dpe46 import compact, need
from prepare_inquiry95 import PEACE


def replay(mod, old):
    menus = rows(read(mod,STRATEGIES))
    op = 'operation_gather_information'
    live = [s for s,o,p in menu(menus) if o==op and p=='sh106_gather']
    need(sorted(live)==sorted(sum(PEACE.values(),())), 'Changed regular selectors')
    for name in live:
        strategy = dict(menus)[name]
        need('operation_selector=weighted_random_available' in compact(strategy)
             and 'operation_gather_information={operation_policy=sh106_gathertarget_value={min=1}}'
             in compact(strategy), 'Review policy dispatch '+name)
    # A non-federated rival has a positive upstream score even when Sihai
    # cannot afford the extra network preference.
    base = dict(top(dict(menus)['default_empire']))
    need('modifier={owner={has_rival=root.target}weight=10}' in compact(base['network_weight'])
         and 'is_at_war=no' in compact(base['strategy_weight']),'Lost the independent network')
    def load(folder, file):
        return dict((k,v) for k,v,_ in statements(mod/'common'/folder,file+'.txt'))
    action = load('espionage_operation_types','operations')[op]
    price = named(action,'resources')
    need((named(named(price,'cost'),'influence'),named(named(price,'upkeep'),'energy'),
          named(action,'spy_power_cost'))==('20','4','10'),'Check upstream operation costs')
    policy = named(load('ai_espionage/operations','sihai_gather106')['sh106_gather'],'weight')
    triggers = load('scripted_triggers','sihai_partner79')
    can_pay = affordability(mod)
    funded = load('scripted_triggers','sihai_covert78')['sh78_funded']
    def charges(body):
        return [(k,v) for k,v,_ in body if k in ('has_resource','has_monthly_income','check_variable_arithmetic')]
    need(len(charges(funded))==5 and
         len(charges(named(triggers['sh114_can_probe'],'owner')))==(0 if old else 5),
         'Unexpected price checks')
    need(not charges(named(triggers['sh114_context'],'owner')),'Post-payment context reads money')

    def score(case='security', *, influence=20,energy=400,monthly=4,net=None,cost=0,upkeep=0,
              power=10,staffed=True,busy=False,exposed=False):
        flags = {'sh_incoming_claim@prev.target'} if case in ('security','asset') else set()
        network = {'sh223_fleet'} if case=='asset' else set()
        if case=='market':
            flags.add('sh_aim31_exchange')
        if case=='pause':
            flags.add('sh130_pause_fleet@prev.target')
        fresh = ('ft' if case in ('current','repeat') else 'f' if case=='market' else 't')
        fixed = dict(sh234_retry=False, sh166_blind_bid=False, sh211_pact_bid=False,
                     sh166_verify=False,sh268_repeat=case=='repeat',sh_probe28_station=staffed,
                     is_running_espionage_operation=busy,sh_028_active=True,sh_active=True,
                     sh_deficit=False,sh_mode30_alarm=False,is_at_war=False,is_militarist=False,
                     is_xenophobe=False,sh_mask80_hidden=False,always=True)

        def test(row, scope='network'):
            k,v,where = row
            if k in ('AND','OR','NOR','NOT','NAND'):
                hits = (test(t,scope) for t in v)
                return all(hits)==(k=='AND') if k in ('AND','NAND') else any(hits)==(k=='OR')
            if k in ('owner','target'):
                need(scope=='network','Unexpected country scope')
                return all(test(t,k) for t in v)
            if k=='exists':
                return v in ('owner','target')
            if k in ('has_country_flag','has_spynetwork_flag'):
                need(scope==('owner' if k=='has_country_flag' else 'network'),'Wrong flag scope')
                return v in (flags if scope=='owner' else network)
            if k=='sh_trend_fresh':
                need(scope=='owner' and named(v,'PEER')=='prev.target','Wrong observer')
                return {'relative_fleet':'f','diplomatic_pacts':'t'}[named(v,'INTEL')] in fresh
            if k in ('sh_no_reentry','sh78_focus','sh_observer28_pair','sh_mask121_invader','sh_attribution'):
                need(scope=='owner' and named(v,'PEER')=='prev.target','Wrong subject')
                return k in ('sh78_focus','sh_observer28_pair') or (k=='sh_no_reentry' and exposed)
            if k in ('has_communications','is_neighbor_of','has_rival','has_claim','has_commercial_pact'):
                return v=='prev.target' and (k in ('has_communications','is_neighbor_of')
                       or (k=='has_rival' and case in ('asset','security')))
            if k in ('has_authority','has_valid_civic'):
                return case=='market' and v=='civic_merchant_guilds'
            if k=='has_espionage_asset':
                return case=='asset' and v=='asset_junior_officer'
            if k in ('is_spynetwork_level','has_available_spy_power','num_espionage_assets'):
                actual = dict(is_spynetwork_level=30,has_available_spy_power=power,
                              num_espionage_assets=int(case=='asset'))[k]
                return {'>':gt,'>=':ge}[row.operator](actual,int(v))
            if k in ('has_resource','has_monthly_income'):
                need(scope=='owner','Wrong resource scope')
                body, = [x for x in v if x[0] in ('amount','value')]
                actual = {'energy':energy,'influence':influence}[named(v,'type')] if k=='has_resource' else monthly
                return {'>':gt,'>=':ge}[body.operator](actual,int(body[1]))
            if k=='check_variable_arithmetic':
                need(scope=='owner','Wrong payer')
                return can_pay(v,influence,monthly if net is None else net,cost,upkeep)
            if k=='log':
                return False  # Observer logging has an unconditional OR arm.
            if k in fixed:
                return fixed[k]==(v=='yes')
            need(k in triggers and v in ('yes','no'), 'Unexpected term '+str(where))
            return all(test(t,scope) for t in triggers[k])==(v=='yes')

        amount = float(named(policy,'base'))
        for key,body,_ in policy:
            if key=='base':
                continue
            need(key=='modifier' and named(body,'factor'),'Unexpected policy step')
            if all(test(row) for row in body if row[0]!='factor'):
                amount *= float(named(body,'factor'))
        return amount
    return score


def check(mod,old=False):
    score = replay(mod,old)
    for case, funded in [('security',30),('market',20),('gap',15),('asset',37.5)]:
        for args in ({},{'cost':0.05,'influence':21},{'upkeep':0.25,'monthly':5},
                     {'cost':-0.1,'upkeep':-0.1}):
            need(score(case,**args)==funded,'Affordable '+case+repr(args))
        for args in ({'energy':399},{'monthly':2},{'net':3},{'influence':19},
                     {'cost':0.01},{'upkeep':0.01},{'cost':-0.5,'influence':19}):
            need(score(case,**args)==(funded if old else 10),'Cost '+case+repr(args))
        for args in ({'power':9},{'staffed':False},{'busy':True},{'exposed':True}):
            need(score(case,**args)==10, 'Illegal emphasis '+case+repr(args))
    for case, expected in [('current',5),('repeat',2.5),('pause',2.5)]:
        need(score(case)==score(case,monthly=2)==expected,'Changed retry penalty '+case)
    print('Prior' if old else 'Updated',mod,'net +2 / +4:',score(monthly=2),score(),
          '| +1% cost / enough influence:',score(cost=0.01),score(cost=0.01,influence=21))


if __name__=='__main__':
    parser=ArgumentParser(description=__doc__)
    parser.add_argument('mods',nargs='+',type=Path)
    parser.add_argument('--before',type=Path)
    args=parser.parse_args()
    if args.before:
        check(args.before,True)
    for mod in args.mods:
        check(mod)
