"""Replay the player frontier score and ballot on known local facts.
Usage: python3 -IB tools/check_horizon248.py [MOD [PRIOR_MOD]]

Stations/candidates are supplied, already legal. No movement, spending or
engine semantics inferred. A hidden neighbour has no inspectable contents.
"""
from itertools import product
import operator
from pathlib import Path
import sys

sys.path.insert(0,str(Path(__file__).resolve().parent))
from check_engine_scopes import named, statements, subst
from prepare_dpe46 import need


def load(mod):
    fx = {k:v for k,v,_ in statements(mod/'common/scripted_effects','sihai_civil71.txt')}
    hearing, = [v for k,v,_ in fx['sh_c71_sites'] if k=='if'
                and named(named(v,'sh229_rank'),'KIND')=='post']
    submit, = [v for k,v,_ in hearing if k=='if' and named(v,'sh_c71_submit')]
    args = named(submit,'sh_c71_submit')
    need((named(args,'ID'),named(args,'DRAW'))==('2','ticket39_b'),'Recheck the post vote')
    intro=[s for s in hearing if s[0]=='if' and named(s[1],'save_event_target_as')=='sh250_near']
    if intro:
        need(len(intro)==1 and hearing.index(intro[0]) < next(i for i,s in enumerate(hearing)
             if s[0]=='sh229_rank'),'Check direct availability before scoring the full menu')
    return [*intro,*fx['sh229_rank']],fx['sh_c71_submit']


def site(name, own, external, *, retired=0, hidden=0, habitat=False, minerals=False):
    need(own>0 and 0<=retired<=own, 'Only adjacent sites are eligible')
    friendly = [dict(is_owned_by='root',is_in_sensor_range_of_country='root',
                     exits=[dict(is_owned_by='other',is_in_sensor_range_of_country='root')
                            for _ in range(1+int(j>=retired))]) for j in range(own)]
    visible = [dict(is_owned_by='other',is_in_sensor_range_of_country='root',has_hyperlane_to='prev')
               for _ in range(external)]
    # Missing fact reads must raise instead of silently returning false.
    dark = [dict(is_owned_by='unknown',is_in_sensor_range_of_country='none',known=True) for _ in range(hidden)]
    planet = dict(is_in_sensor_range_of_country='root',is_surveyed='yes',
                  has_orbital_station='no',has_deposit_for='shipclass_mining_station',
                  num_minerals=3 if minerals else 0)
    return dict(name=name,neighbours=friendly+visible+dark,has_owner='no',
                is_surveyed='yes',sh229_site_post='yes',sh229_risk_post='no',
                sh238_prospect='yes' if habitat else 'no',planets=[planet],sh249_passage='no',
                sh_chart28_mine='yes' if minerals else 'no')


def ballot(rules, candidates, flags=(), civics=(), pacifist=False, tool=False, democratic=False,
           *, militarist=False, seeking=False, income=15, other_score=100500, xenophobe=False):
    rank,submit=rules
    stations=[dict(is_controlled_by='root',solar_system=dict(is_owned_by='root',neighbours=candidates))]
    country=dict(is_at_war='no',is_pacifist='yes' if pacifist else 'no', is_xenophobe='yes' if xenophobe else 'no',
                 is_democratic_authority='yes' if democratic else 'no',
                 sh229_tool_post='yes' if tool else 'no',ai_colonize_plans=0 if seeking else 1,
                 num_owned_colonies=1, is_militarist='yes' if militarist else 'no',
                 sh249_seeking='yes' if seeking else 'no')
    values,targets={},{}
    ops={'=':operator.eq,'<':operator.lt,'>':operator.gt,'>=':operator.ge,'<=':operator.le}
    def number(v):
        return int(v) if v.lstrip('-').isdigit() else values[v]
    def test(row,scope,prev):
        k,v,_=row
        k=subst(k,params)
        if k in ('OR','AND','NOT','NOR'):
            hits=(test(r,scope,prev) for r in v)
            return all(hits) if k=='AND' else any(hits)==(k=='OR')
        if k=='check_variable':
            which,rhs=v
            return ops[rhs.operator](values[which[1]],number(rhs[1]))
        if k=='is_variable_set':
            return v in values
        if k=='has_country_flag':
            return v in flags
        if k=='has_valid_civic':
            return v in civics
        if k=='resource_income_compare':
            need(scope is country and named(v,'resource')=='minerals' and len(v)==2,
                 'Unexpected income source')
            return ops[v[1].operator](income,int(named(v,'value')))
        if k=='exists':
            v=subst(v,params)
            return v in targets if v.startswith('event_target:') else v in scope
        if k=='is_same_value':
            return scope is targets[subst(v,params)]
        if k in ('root','prev','solar_system'):
            obj=country if k=='root' else prev if k=='prev' else scope[k]
            return all(test(x,obj,scope) for x in v)
        if k in ('any_neighbor_system','any_system_planet','any_owned_starbase'):
            data=stations if k=='any_owned_starbase' else scope['planets' if k=='any_system_planet' else 'neighbours']
            return any(all(test(x,obj,scope) for x in v) for obj in data)
        if k=='count_neighbor_system':
            limit=named(v,'limit')
            cond=named(limit,'NOT')
            need(named(cond,'is_owned_by')=='root' and len(cond)==1 and len(v)==2
                 and v[0].operator=='=' and named(v,'count')=='1','Retirement predicate changed')
            return sum(all(test(r,obj,scope) for r in limit) for obj in scope['exits'])==1
        if k=='intel_level':
            need(scope is country and named(v,'level')=='low' and v[0].operator=='>='
                 and named(v,'system')=='prev','Observer or unknown-exit threshold changed')
            return prev['known']
        if k=='is_surveyed':
            need(named(v,'who')=='root','Wrong observer')
            return scope[k]==named(v,'status')
        return ops[row.operator](scope[k],int(v) if isinstance(scope[k],int) else v)

    def run(body,scope,prev=None):
        taken=False
        for k,v,_ in body:
            if k in ('log','limit'):
                continue
            if k in ('if','else_if','else'):
                if k=='if':
                    taken=False
                if not taken and (k=='else' or all(test(x,scope,prev) for x in named(v,'limit'))):
                    run(v,scope,prev)
                    taken=True
            elif k in ('every_owned_starbase','every_neighbor_system'):
                for obj in (stations if k=='every_owned_starbase' else scope['neighbours']):
                    if all(test(x,obj,scope) for x in named(v,'limit',[])):
                        run(v,obj,scope)
            elif k in ('root','prev','solar_system'):
                run(v,country if k=='root' else prev if k=='prev' else scope[k],scope)
            elif k=='save_event_target_as':
                targets['event_target:'+subst(v,params)]=scope
            elif k=='clear_variable':
                values.pop(v,None)
            elif k in ('set_variable','change_variable','subtract_variable','multiply_variable'):
                need(scope is country,'A local score wrote to another scope')
                key=named(v,'which')
                delta=number(subst(named(v,'value'),params))
                if k=='set_variable':
                    values[key]=delta
                else:
                    values[key]={'change_variable':operator.add,'subtract_variable':operator.sub,
                                 'multiply_variable':operator.mul}[k](values[key],delta)
            else:
                raise AssertionError(k)
    params={'KIND':'post'}
    run(rank,country)
    need('sh257_exits' not in values,'A local exposure count escaped the hearing')
    best=targets['event_target:sh230_post']['name']
    neutral,actual=values['sh229_plain'],values['sh229_self']
    # Two already eligible site projects. Keep the existing project at
    # 100500 and the candidate at 100600 before local adjustments.
    params={'ID':'2','DRAW':'ticket39_b'}
    values.update(sh_c71_cost=100,sh_ticket39_b=600,sh_c71_best=other_score,sh_c71_pick=1,
                  sh229_best=other_score,sh229_neutral=other_score)
    # The observer keeps the pre-memory result as a parallel ballot.
    # Seed the same incumbent as in the neutral and actual comparisons.
    if 'sh231_post' in values:
        values.update(sh231_best=other_score,sh231_pick=1)
    run(submit,country)
    return best,neutral,actual,values['sh_c71_pick']


def check(mod,prior=None):
    rules=load(mod)
    # A rich fork and an empty gap. The additional hidden exit must not
    # make three revealed lanes free. Both outcomes are strict, not ties.
    fork=site('fork',1,3,hidden=1,habitat=True,minerals=True)
    compact=site('compact',2,1)
    def example(r):
        return ballot(r,[fork],flags={'sh_temper31_enterprising'}),ballot(r,[fork,compact])[0]
    if prior:
        base=load(prior)
        before=example(base)
        need(before==(('fork',250,500,2),'fork') and ballot(base,[compact,fork])[0]=='fork',
             'Review prior control '+str(before))
        print('Prior control:',before)
    after=example(rules)
    need(after==(('fork',-500,-250,1),'compact'),'Wrong margin or site '+str(after))
    need(ballot(rules,[compact,fork])[0]=='compact','Preference depends on candidate order')
    print('Current controlled vote:',after)

    # Unmapped exits may change neither the candidate nor its neighbours'
    # retirement. A known route with unknown ownership is still uncertain.
    probe=site('safe',1,0,retired=1)
    original=ballot(rules,[probe])
    dark=dict(is_in_sensor_range_of_country='none',known=False)
    probe['neighbours'].append(dark)
    probe['neighbours'][0]['exits'].append(dark)
    need(ballot(rules,[probe])==original,'Unseen lane changed score or retirement')
    dark.update(known=True,is_owned_by='unknown')
    need(ballot(rules,[probe])[1]<original[1],'Revealing an uncertain route changed nothing')

    count=0
    for own,external,hidden in product(range(1,5),range(5),(0,1,3)):
        for freed in range(own+1):
            here=site('x',own,external,retired=freed,hidden=hidden)
            edge=external-own
            if hidden:
                edge=max(0,edge)
            posts=int(bool(external or hidden))-freed
            raw=-edge-posts-int(bool(hidden))
            for flags,guard,peace,tool,democracy in (
                    (set(),False,False,False,False),
                    ({'sh_temper31_enterprising'},False,False,True,False),
                    ({'sh_temper31_enterprising','sh_recent_defeat'},False,False,True,False),
                    ({'sh_temper31_careful'},True,True,False,True)):
                actual=ballot(rules,[here],flags,{'civic_citizen_service'} if guard else (),
                              peace,tool,democracy)
                view=raw+(tool-peace)*(edge>0)+guard*((posts<0)-(posts>0))
                view-=int(guard and external>2 and edge>=0 and posts>=0)
                if hidden:
                    view+=(-1 if flags&{'sh_temper31_careful','sh_recent_defeat'} else
                           int('sh_temper31_enterprising' in flags))-democracy
                def cap(v):
                    return 250*min(4,max(-4,v))
                expect=('x',cap(raw),cap(view),2 if view>=0 else 1)
                need(actual==expect,f'{own}/{external}/{hidden}/{freed}: {actual} vs {expect}')
                count+=1
    print(count,'player-script ballots passed. Supplied eligible sites and draws. No ships or game orders.')


if __name__=='__main__':
    check(Path(sys.argv[1]) if len(sys.argv)>1 else Path(__file__).resolve().parents[1]/'mod/sihai',
          Path(sys.argv[2]) if len(sys.argv)>2 else None)
