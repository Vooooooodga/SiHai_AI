"""Replay the real day-241 script and generated paid-asset policy.

python3 -IB tools/check_inquiry_adapt262.py PLAYER/mod/sihai_collection_462
Contact, posted envoy and current agenda are inputs. Score != order or intel.
"""
from itertools import product
from operator import ge, lt, eq
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
from check_engine_scopes import statements, named
from check_espionage_stack import menu, read, rows, STRATEGIES
from prepare_dpe46 import need
from prepare_inquiry95 import PEACE


def check(mod):
    def load(folder, file, name):
        hits=[v for k,v,_ in statements(mod/folder,file+'.txt') if k==name]
        need(len(hits)==1,'Missing/duplicate '+name)
        return hits[0]

    review=load('events','sihai_retry130','country_event')
    need(named(review,'id')=='sihairetry130.1','Check appointment')
    gap=load('common/scripted_effects','sihai_covert78','sh130_check_gap')
    policy=load('common/ai_espionage/operations','sihai_gather106','sh146_hire')
    triggers={k:v for file in ('sihai_partner79.txt','sihai_covert78.txt')
              for k,v,_ in statements(mod/'common/scripted_triggers',file)}
    op='operation_acquire_asset'
    routes={s for s,o,p in menu(rows(read(mod,STRATEGIES))) if o==op and p=='sh146_hire'}
    need(routes==set(sum(PEACE.values(),())), 'Recruitment policy disconnected')
    action=load('common/espionage_operation_types','operations',op)
    cost=named(action,'resources')
    need((named(named(cost,'cost'),'influence'),named(named(cost,'upkeep'),'energy'),
          named(action,'spy_power_cost'))==('45','6','30'),'Recheck recruitment price')

    def run(need_set='t',miss='t',fresh='',*,human=False,carry=(),flags=(),known='',**opts):
        def tags(kind, topics):
            return {'sh130_'+kind+'_'+q+'@from' for k,q in [('f','fleet'),('t','treaties')] if k in topics}
        country={'sh130_pending',*tags('need',need_set),*tags('miss',miss),*flags}
        if human:
            country.add('sh130_human@from')
        network=set(carry)
        target=dict(is_same_value='from',is_primitive='no',is_wilderness_empire='no',
                    sh_player28='yes' if human else 'no', sh_active='no' if human else 'yes')
        target.update(opts.pop('peer',{}))
        owner=dict(sh_028_active='yes',is_same_value='root',exists='from',has_nemesis='yes',
                   is_at_war='no',is_running_espionage_operation='no',sh_observer28_pair='yes',
                   has_communications='prev.target',is_neighbor_of='prev.target',has_rival='none',
                   sh78_focus='yes',sh_no_reentry='no',sh_deficit='no',sh_mode30_alarm='no',
                   influence=45,energy=400,monthly=6)
        owner.update(opts.pop('country',{}))
        net=dict(sh_probe28_station='yes',is_running_espionage_operation='no',
                 is_spynetwork_max_level=50,num_espionage_assets=0,is_spynetwork_level=30,
                 has_available_spy_power=30,has_nemesis='yes',owner=owner,root=owner,target=target)
        net.update(opts)
        args={}
        def expand(v):
            for key,value in args.items():
                v=v.replace('$'+key+'$',value)
            return v.replace('@prev.target','@from')
        def test(row,scope):
            k,v,_=row
            if k in ('OR','NOR','NOT','AND'):
                hits=(test(item,scope) for item in v)
                return all(hits) if k=='AND' else any(hits)==(k=='OR')
            if k in ('root','owner','target'):
                return all(test(item,scope[k]) for item in v)
            if k in ('has_country_flag','has_spynetwork_flag'):
                need(scope is (owner if k=='has_country_flag' else net),'Wrong flag scope')
                return expand(v) in (country if scope is owner else network)
            if k=='sh_trend_fresh':
                need(scope is owner and named(v,'PEER') in ('from','prev.target'),'Wrong report owner')
                return {'relative_fleet':'f','diplomatic_pacts':'t'}[expand(named(v,'INTEL'))] in fresh
            if k in ('has_resource','has_monthly_income'):
                value=next(i for i in v if i[0] in ('amount','value'))
                return value.operator=='>=' and scope[named(v,'type','monthly')]>=int(value[1])
            if k=='exists' and scope is net:
                return v in scope
            if k in ('sh114_context','sh114_can_probe'):
                return all(test(item,scope) for item in triggers[k])
            if k=='sh130_same':
                args.update({key:val for key,val,_ in v})
                same=all(test(item,scope) for item in triggers[k])
                args.clear()
                return same
            if k=='$PEER$':
                need(expand(k)=='from','Changed peer')
                return all(test(item,target) for item in v)
            if k in ('sh_observer28_pair','sh78_focus','sh_no_reentry'):
                return scope[k]=='yes'
            if isinstance(scope[k],int):
                return {'>=':ge,'<':lt,'=':eq}[row.operator](scope[k],int(v))
            return scope[k]==v

        def effects(body,scope):
            taken=False
            for k,v,loc in body:
                if k in ('limit','log') or k.startswith('sh130_retry_'):
                    continue  # receipt only
                if k in ('if','else_if','else'):
                    if k=='if':
                        taken=False
                    if not taken and all(test(i,scope) for i in named(v,'limit',[])):
                        taken=True
                        effects(v,scope)
                elif k=='random_spynetwork':
                    if all(test(i,net) for i in named(v,'limit')):
                        effects(v,net)
                elif k=='remove_country_flag':
                    country.discard(expand(v))
                elif k=='sh130_check_gap':
                    args.update({key:val for key,val,_ in v})
                    effects(gap,scope)
                    args.clear()
                elif k in ('set_timed_country_flag','set_timed_spynetwork_flag'):
                    stamp=expand(named(v,'flag'))
                    need(named(v,'days')==('1080' if stamp.startswith('sh130_miss') else '900'),
                         'Pause or source lifetime changed')
                    (country if k=='set_timed_country_flag' else network).add(stamp)
                else:
                    raise ValueError((k,loc))
        def score():
            result=0
            for k,v,_ in named(policy,'weight'):
                need(k=='modifier','Review policy order')
                if all(test(i,net) for i in v if i[0] not in ('weight','factor')):
                    result=float(named(v,'weight',result))*float(named(v,'factor','1'))
            return result
        if all(test(i,owner) for i in named(review,'trigger')):
            effects(named(review,'immediate'),owner)
        fresh+=known  # information gained after review, before the paid menu
        # Ablate only this referral. Keep even the original pause flags,
        # post-review information and the selected policy identical.
        active,added=score(),network-set(carry)
        network=set(carry)
        return score(),active,added,country

    cases=0
    for label,miss,fresh,human in product(('f','t','ft'),('','f','t','ft'),('','f','t','ft'),(False,True)):
        wanted=(set(label)&set(miss))-set(fresh)
        before,after,added,country=run(label,miss,fresh,human=human)
        expected={'sh222_'+('fleet' if k=='f' else 'terms') for k in wanted}
        if expected:
            expected.add('sh146_vacancy')
            if human:
                expected.add('sh222_human')
        need((before,after,added)==(60,90 if wanted else 60,expected),
             f'Need {label}, prior {miss}, fresh {fresh}, human {human}: {before} -> {after}, added {added}')
        for k,q in (('f','fleet'),('t','treaties')):
            need(('sh130_pause_'+q+'@from' in country)==(k in wanted),'Changed gather rest')
        cases+=1
    for opt in (dict(country={'is_at_war':'yes'}),dict(country={'is_running_espionage_operation':'yes'}),
                dict(country={'sh_observer28_pair':'no'}),dict(country={'sh_028_active':'no'}),
                dict(country={'has_nemesis':'no'}),dict(country={'is_same_value':'other'}),
                dict(peer={'is_same_value':'other'}),dict(peer={'is_wilderness_empire':'yes'}),
                dict(sh_probe28_station='no'),dict(num_espionage_assets=1),
                dict(is_spynetwork_max_level=29),dict(is_spynetwork_max_level=100),
                dict(is_running_espionage_operation='yes'),dict(carry={'sh146_vacancy'}),
                dict(carry={'sh222_fleet'}),dict(flags={'sh130_pause_treaties@from'}),
                dict(miss='',flags={'sh130_miss_treaties@other'})):
        need(not run(**opt)[2],'Invalid referral '+repr(opt))
        cases+=1
    for opt in (dict(country={'influence':44}),dict(country={'energy':399}),dict(country={'monthly':5}),
                dict(is_spynetwork_level=29),dict(has_available_spy_power=29),dict(country={'sh_deficit':'yes'}),
                dict(country={'sh_no_reentry':'yes'}),dict(country={'sh78_focus':'no'}),
                dict(country={'is_neighbor_of':'other'}),dict(flags={'sh78_rest'}),
                dict(known='t'),dict(peer={'sh_active':'no'}),dict(flags={'sh130_review@from'})):
        need(run(**opt)[:2]==(60,60),'Invalid score '+repr(opt))
        cases+=1
    print(cases,'controlled reviews;',len(routes),'paid recruitment routes; repeated gap 60 -> 90')


if __name__=='__main__':
    if len(sys.argv)<2:
        raise SystemExit(__doc__)
    from evidence_inquiry import _border_and_sources
    offers=[(241,'SIHAI262 SOURCE offered_fleet A / B'),(241,'SIHAI262 SOURCE offered_treaties A / B')]
    for message in ('opened A / B','offered_fleet A / A','offered_fleet A / [From.GetName]','offered_fleet A / B / C'):
        need(not _border_and_sources([(241,'SIHAI262 SOURCE '+message)]),'Malformed referral accepted')
    summary=_border_and_sources(offers+[(242,'SIHAI222 HIRE opened B / A')])
    need(summary[-2]=='A → B　连续缺军情转介招募 1，连续缺协定转介招募 1'
         and summary[-1]=='B → A　招募已启动 1', 'Network referral credited as a purchase or direction reversed')
    for path in sys.argv[1:]:
        check(Path(path))
