"""Offline replay of a partner inquiry. No game, writes or simulated orders.

python3 -IB tools/check_partner_post251.py [GENERATED_MOD]
The economic mandate and initial diplomatic motive are supplied facts.
Replay country, target, envoy and network scopes of the actual selectors.
"""
from pathlib import Path
import sys

sys.path.insert(0,str(Path(__file__).resolve().parent))
from check_engine_scopes import DEFAULT, named, statements, subst
from check_espionage_stack import STRATEGIES, POLICIES
from prepare_dpe46 import need
from prepare_inquiry95 import PEACE, network_preference, partner_terms

ADAPTER=DEFAULT.parents[1]/'integrations/espionage/mod/sihai_espionage'
FILE='sihai_partner79.txt'


def check(generated=None, adapter=ADAPTER):
    core,partner=(generated,generated) if generated else (DEFAULT,adapter)
    def load(mod,folder,name):
        return {k:v for k,v,_ in statements(mod/folder,name)}
    triggers=load(partner,'common/scripted_triggers',FILE)
    for file,key in [('sihai_network.txt','sh_probe28_station'),('sihai_field.txt','sh_dispatch_available')]:
        triggers[key]=load(core,'common/scripted_triggers',file)[key]
    strategy=load(partner,STRATEGIES,FILE)['sh79_partner_inquiry']
    policy=load(partner,POLICIES,FILE)['sh79_policy_partner']
    terms=partner_terms((partner/STRATEGIES/FILE).read_text(encoding='utf-8-sig'))
    pair='exists = owner exists = target owner = { has_country_flag = sh79_partner has_country_flag = sh79_peer@prev.target } '
    menus=[]
    for file,names in PEACE.items():
        for name in names:
            if generated:
                body=named(load(generated,STRATEGIES,file)[name],'network_weight')
            else:
                # Disable unrelated bids. Run the generator's real partner branch.
                body=list(statements(partner/STRATEGIES,FILE,
                                     extract=lambda _:network_preference(name,'always = no',pair+terms)))
            match,=[v for k,v,_ in body if k=='modifier' and named(v,'weight')=='10'
                    and any(named(arm,'sh79_network') for op,arm,_ in named(v,'OR',[]) if op=='AND')]
            menus.append(match)

    def score(*, task=None, leader=None, alternate=False, post=True, fresh=False,
              spare=1, contact=False, switched=False, target='B', power=10, diverted=False):
        # A nominated B. A second contact C and its own network can also exist.
        flags={'sh79_partner','sh79_peer@B'}
        if post:
            flags.add('sh79_post')
        nets={'N':dict(owner='A',target=target)}
        if leader:
            nets['N']['leader']=leader
        if alternate:
            nets['M']=dict(owner='A',target='C',leader='second')
        envoys={'second':'C'} if alternate else {}
        if task:
            envoys['first']=task
        envoys.update({'idle'+str(i):None for i in range(spare)})
        def ref(path,stack):
            base,*parts=path.split('.')
            obj='A' if base=='root' else stack[len(base)//4]
            for part in parts:
                obj=nets[obj][part]
            return obj
        def holds(body,stack,env):
            return all(test(row,stack,env) for row in body)
        def test(row,stack,env):
            k,v,where=row
            k=subst(k,env)
            here=stack[0]
            if k in ('weight','base'):
                return True
            if k in ('OR','NOR','NOT','AND','NAND'):
                hits=(test(r,stack,env) for r in v)
                return all(hits)==(k=='AND') if k in ('AND','NAND') else any(hits)==(k=='OR')
            if k in ('sh79_network','sh79_same','sh79_interest','sh79_post_spare',
                     'sh_probe28_station','sh_dispatch_available'):
                args={key:subst(val,env) for key,val,_ in v} if isinstance(v,list) else {}
                return holds(triggers[k],stack,args)
            if k in ('any_relation','any_envoy','any_spynetwork'):
                need(here=='A','Unexpected foreign iterator '+str(where))
                options={'any_relation':['B','C'],'any_envoy':envoys,'any_spynetwork':nets}[k]
                return any(holds(v,[other]+stack,env) for other in options)
            if k in ('root','prev','prev.target','owner','target','leader'):
                obj=ref(k,stack) if k.startswith(('root','prev')) else nets[here][k]
                return holds(v,[obj]+stack,env)
            if k=='exists':
                return v in nets[here]
            if k in ('is_same_value','is_owned_by'):
                subject=here if k=='is_same_value' else ('C' if here=='foreign' else 'A')
                return subject==ref(v,stack)
            if k=='has_country_flag':
                need(here=='A','Flag checked on foreign country')
                key,sep,peer=subst(v,env).partition('@')
                return key+sep+(ref(peer,stack) if peer else '') in flags
            if k=='has_envoy_task':
                if named(v,'task')=='none':
                    return envoys[here] is None
                need(named(v,'task')=='spy_network' and named(v,'target'),'Unexpected envoy test')
                return not diverted and envoys.get(here)==ref(named(v,'target'),stack)
            if k=='any_active_first_contact':
                return contact
            if k=='count_envoy':
                count=named(v,'count')
                need(v[0].operator=='>=','Review reserve threshold')
                return sum(holds(named(v,'limit'),[e]+stack,env) for e in envoys)>=int(count)
            if k in ('is_spynetwork_level','has_available_spy_power','is_difficulty'):
                if k=='is_difficulty':
                    return 5<int(v)
                need(row.operator=='>=','Unexpected spy threshold')
                return power>=int(v)
            if k in ('sh_disputed','sh_sensitive_link','sh101_frontier','sh103_verify_terms'):
                return False
            if k in ('sh78_focus','sh93_border_question','has_communications','is_neighbor_of'):
                return True
            if k in ('has_intel','has_stale_intel','sh_trend_fresh'):
                peer=ref(subst(named(v,'who') or named(v,'PEER'),env),stack)
                need(here=='A' and peer=='B','Wrong intel subject')
                return k=='has_intel' or (not fresh if k=='has_stale_intel' else fresh)
            if k in ('has_truce','has_defensive_pact','is_in_federation_with','has_spynetwork_flag'):
                return False
            if k in ('sh_player28','sh_028_active'):
                return switched==(k=='sh_player28')
            if k in ('sh79_clear','sh78_funded','always'):
                return v=='yes'
            if k in ('sh166_verify','is_running_espionage_operation','has_envoy_cooldown'):
                return v=='no'
            raise AssertionError((k,where))
        def weight(body,scope):
            return int(named(body,'weight')) if holds(body,[scope],{}) else 0
        main={weight(menu,'N') for menu in menus}
        need(len(main)==1,'Shared network menus diverged')
        return (weight(named(named(strategy,'strategy_weight'),'modifier'),'A'),
                weight(named(named(strategy,'network_weight'),'modifier'),'N'),
                main.pop(),weight(named(named(policy,'weight'),'modifier'),'N'))

    posting=(8,20,10,0)
    wait=(0,0,0,0)
    for case,expected in [
        ({},posting), (dict(task='B'),wait), (dict(task='C'),posting),
        (dict(task='B',alternate=True),wait), (dict(task='B',diverted=True),posting),
        (dict(task='C',leader='first'),wait), (dict(leader='foreign'),wait),
        (dict(task='B',leader='first',post=False,spare=0),(8,20,10,15)),
        (dict(task='B',leader='first',power=9),posting),
        (dict(task='B',leader='first',fresh=True),wait),
        (dict(task='B',leader='first',switched=True),wait),
        (dict(post=False),wait), (dict(contact=True),wait), (dict(contact=True,spare=2),posting),
        (dict(target='C'),(8,0,0,0)),
    ]:
        result=score(**case)
        need(result==expected,f'{case}: {result} expected {expected}')
    print(f'Partner inquiry: 15 scope and timing cases, {len(menus)} shared menus. Pending 0, posted gather 15.')


if __name__=='__main__':
    check(Path(sys.argv[1]) if len(sys.argv)>1 else None)
