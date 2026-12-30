"""Replay the public TIGHT reply's day-90 review, day-91 choice and real market scripts.

python3 -IB tools/check_exchange276.py GENERATED_MOD [OBSERVER_MOD] [--before OLD_MOD]
A fixed quantile compares the two choices. No engine RNG or live trade is modeled.
"""
from argparse import ArgumentParser
from decimal import Decimal as D
from inspect import getclosurevars
from pathlib import Path
import sys

sys.path.insert(0,str(Path(__file__).resolve().parent))
from check_engine_scopes import DEFAULT, named, statements
from check_market_priority import check, GOODS
from check_sources274 import Sources
from prepare_dpe46 import need


def draws(rows,test):
    result = []
    for base, arm, _ in rows:
        weight = D(base)
        for k,v,_ in arm:
            if k=='modifier' and all(test(r,{}) for r in v if r[0]!='factor'):
                weight *= D(named(v,'factor'))
        result.append(weight)
    need(len(result)==2, 'Review the two TIGHT choices')
    return tuple(result)


def exercise(mod, replay, slots, effects, watching, old):
    events = {named(v,'id'):v for f in ('sihai','sihai_minerals')
              for k,v,_ in statements(mod/'events',f+'.txt') if k=='country_event'}
    review, pivot = (events[k] for k in ('sihaiwater.5','sihaiwater.440'))
    actions = {k:v for k,v,_ in statements(mod/'common/scripted_effects','sihai.txt')}
    effects['sh_forget'] = actions['sh_forget']
    relation = named(actions['sh_approach'],'random_relation')
    mail = [int(named(named(v,'country_event'),'days')) for k,v,_ in relation if k in ('if','else_if')]
    need(min(mail)==30,'Earliest mineral response changed')
    phase = named(pivot,'immediate')
    choice = named(phase,'if')
    options = named(choice,'random_list')
    need([k for k,_,_ in options]==['25','15'],'Review TIGHT arms')

    def trial(slot, lead=True, draw='0.58', bias='', drain=30, **kwargs):
        def hear(flags,facts,income,run,test):
            scope=getclosurevars(run).nonlocals
            stock=getclosurevars(test).nonlocals['stock']
            stock.update(minerals=300,consumer_goods=600)
            income.update(minerals=-drain,consumer_goods=0)
            facts.update(exists='from',is_megacorp='no',is_xenophile='no',is_xenophobe='no')
            flags.update(sh_report=90,sh_tight=90,sh_short=44,sh_confirmed_short=44,sh_out=240)
            flags['sh_source@prev']=90
            if lead:
                flags.update(sh_hint=630,sh_tip_lock=655)
                flags.update({'sh_via@prev':630,'sh_pick@other':630})
            if bias: flags[bias]=180
            live=lambda body: all(test(r,{}) for r in body)
            need(live(named(review,'trigger')),'Unaddressed day-90 report')
            run(named(review,'immediate'))
            need(scope['delayed']==[('sihaiwater.440',1)] and 'sh_report' not in flags,
                 'Expected one deferred decision from this TIGHT reply')
            flags.update({k:v-1 for k,v in flags.items()})
            need(live(named(pivot,'trigger')) and live(named(choice,'limit')),'Ineligible .440')
            need(flags['sh_retry_local']==359 and flags['sh_retry_local']+min(mail)>360,
                 'A new answer now fits inside twelve months')
            pay,wait = draws(options,test)
            if not bias:
                need((pay,wait)==(25,D('22.5') if lead and old else 15),'Unexpected weight')
            arm = options[0 if D(draw)*(pay+wait)<pay else 1][1]
            run([row for row in arm if row[0]!='modifier'])
            run(phase[1:])
            need(('sh_hint' in flags)==lead and flags['sh_retry_local']==359 and
                 'sh_pivot28_due' not in flags,'Lost the lead, shortened a lock or leaked the decision')
        return replay(supplier=hear,tight=True,elapsed=slot,**kwargs)

    normal = (GOODS,[('trade',-260),('food',200)],255)
    priority = (('minerals','food','consumer_goods','energy'),
                [('trade',-130),('minerals',100),('trade',-130),('food',100)],255)
    for slot in slots:
        need(trial(slot,False)==priority,'Changed the control')
        need(trial(slot)==(normal if old else priority),'Lead changed the wrong order')
    need(trial(8,draw='0.01')==priority and trial(8,draw='0.99')==normal,'Forced one arm')
    need(trial(8,bias='sh_self_supply')==normal,'Lost self-supply preference')
    need(trial(8,bias='sh_open_trade')==priority,'Lost trade preference')
    need(trial(8,draw='0.01',connected=False)==normal,'Lost source still purchased')
    # The 12-month boundary admits the hearing, but Stellar's own purchase
    # conditions still withhold the priority at this lower burn rate.
    need(trial(8,draw='0.01',drain=25)==normal,'Twelve-month purchase veto lost')
    print('Prior' if old else 'Current', len(slots),'slots. TIGHT + lead at 0.58:',trial(8))


def reopen(mod):
    buyer=Sources(mod)
    buyer.reset()
    buyer.flags.update(sh_retry_local=359,sh_hint=629,sh_tip_lock=654,sh_out=239)
    buyer.flags.update({'sh_pick@root':629,'sh_via@broker':629,'sh_tip45_useful@broker':700})
    # Hold a mild, still-relevant shortage the following year. Leave the
    # other terms eligible so only the one remaining day blocks a new query.
    buyer.flags={k:v-358 for k,v in buyer.flags.items() if v>358}
    buyer.flags.update(sh_short=44,sh_confirmed_short=44)
    buyer.ask()
    need(not buyer.orders and 'sh_hint' in buyer.flags,'Early consumption of referral')
    del buyer.flags['sh_retry_local']
    buyer.ask()
    need(buyer.orders==1 and buyer.weight()==D('1.68'),'Later use of valid lead lost')


if __name__=='__main__':
    parser=ArgumentParser(description=__doc__)
    parser.add_argument('mods',type=Path,nargs='+')
    parser.add_argument('--before',type=Path)
    args=parser.parse_args()
    reopen(DEFAULT)
    for mod in ([args.before] if args.before else [])+args.mods:
        reopen(mod)
        check(mod,supplier_cases=lambda *a: exercise(mod,*a,old=mod==args.before))
