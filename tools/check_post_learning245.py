"""Offline replay of the post checkpoint and the next annual tie using player scripts.

python3 -IB tools/check_post_learning245.py [PLAYER_MOD]
The actual receipt and a legally admitted candidate set are inputs. For the
object-level receipt guards run check_colony_weight.py. No orders are simulated.
"""
from decimal import Decimal as D
import operator
from pathlib import Path
import sys

sys.path.insert(0,str(Path(__file__).resolve().parent))
from check_engine_scopes import named, statements, subst
from prepare_dpe46 import need


def check(mod):
    def rows(where, file):
        return statements(mod/where,'sihai'+('_'+file if file else '')+'.txt')
    def collect(group, names):
        return {k:v for file in names for k,v,_ in rows('common/scripted_'+group,file)}
    tr = collect('triggers',['plan','adaptation','account','national71'])
    fx = collect('effects',['civil71','plan','adaptation','account'])
    event, = [v for k,v,_ in rows('events','plan') if k=='country_event' and named(v,'id')=='sihaiwater.127']
    checkpoint = named(event,'immediate')[0]
    need(checkpoint[0]=='if' and named(named(checkpoint[1],'limit'),'sh_task290_live')=='yes',
         'Check timing of post review')
    def calls(body, name):
        for k,v,_ in body:
            if k==name:
                yield v
            if isinstance(v,list):
                yield from calls(v,name)
    identity = {named(v,'AXIS'):v for v in calls(fx['sh_c71_regular'],'sh_c71_identity')}
    regular = fx['sh_c71_regular']
    def after_identity(body):
        for index,(key,v,_) in enumerate(body):
            if key=='sh_c71_identity' and named(v,'AXIS')=='edge':
                yield body[index+1]
            if isinstance(v,list):
                yield from after_identity(v)
    snapshot, = after_identity(regular)
    record, = [row for row in regular if row[0]=='if' and
               'sh245_post_raw' in calls(row[1],'clear_variable')]
    need(len(list(calls(record[1],'log')))==1,'Expected exactly one post comparison log')
    draw = [row for row in fx['sh_civil71_plan'] if isinstance(row[1],list) and named(row[1],'which')=='sh_c71_draw']
    need(not any(named(v,'KIND')=='site' for v in calls(fx['sh_propose'],'sh_adapt39_prefer')),
         'Generic site bill double counts post history')

    # Run the small country-only subset exercised here. Unknown keys fail.
    flags, values = set(), {}
    facts = dict(sh_028_active='yes', sh_active='yes', is_nomadic='no', is_at_war='no',
                 sh_rationing='no', sh_urgent_front='no', sh_treasury='yes', always='yes',
                 sh_direction34_edge_ethic='no', sh_direction34_edge_authority='no',
                 sh_direction34_edge_civic='no', sh_context39_edge='no', sh_direction34_home_ethic='no',
                 sh_direction34_home_authority='no', sh_direction34_home_civic='no', sh_context39_home='no',
                 is_homicidal='no',sh_mode30_civil='yes',sh_w89_mandate='yes',sh_w130_means='yes')
    def args(v, env):
        return {k:subst(r,env) for k,r,_ in v} if isinstance(v,list) else {}
    def num(val):
        return values[val] if val.startswith('sh_') else D(val)
    def test(row,env):
        k,v,_ = row
        k = subst(k,env)
        if k in ('AND','OR','NOR','NOT'):
            results = (test(e,env) for e in v)
            return all(results) if k=='AND' else any(results) == (k=='OR')
        if k=='check_variable':
            index,value = v
            return {'>':operator.gt,'<':operator.lt,'=':operator.eq}[value.operator](
                values[subst(index[1],env)],num(subst(value[1],env)))
        if k=='is_difficulty':
            need(row.operator=='>','Review difficulty comparator')
            return 5>int(v)
        if k=='has_country_flag':
            return subst(v,env) in flags
        if k=='is_variable_set':
            return subst(v,env) in values
        if k in facts:
            return facts[k]==subst(v,env)
        nested = args(v,env)
        return all(test(e,nested) for e in tr[k]) == (v!='no')
    def run(body,env=None):
        env = env or {}
        previous = False
        for k,v,_ in body:
            if k in ('if','else_if','else'):
                if k=='if':
                    previous = False
                if not previous and all(test(row,env) for row in named(v,'limit',[])):
                    run(v,env)
                    previous = True
            elif k=='clear_variable':
                values.pop(subst(v,env),None)
            elif k in ('limit','log'):
                continue
            elif k=='set_timed_country_flag':
                flags.add(subst(named(v,'flag'),env))
            elif k=='remove_country_flag':
                flags.discard(subst(v,env))
            elif k in ('set_variable','change_variable','subtract_variable','multiply_variable'):
                field = subst(named(v,'which'),env)
                delta = num(subst(named(v,'value'),env))
                values[field] = delta if k=='set_variable' else {
                    'change_variable':operator.add,'subtract_variable':operator.sub,
                    'multiply_variable':operator.mul}[k](values[field],delta)
            else:
                run(fx[k],args(v,env))

    def observe(climate='open', drop=(), add=()):
        flags.intersection_update({s for s in flags if s.startswith('sh_recent39_')})
        flags.update(('sh_plan_midpoint','sh_task290_active','sh_plan_live','sh_bill_site',
                      'sh_site63_post','sh_chart28_route','sh_bill44_bound','sh_bill44_enacted',
                      'sh_outlook_'+climate))
        if 'sh_chart28_route' in drop:
            flags.remove('sh_chart28_route')
        run(fx['sh_account28_start'])
        flags.add('sh_progress_site')
        flags.difference_update(drop)
        flags.update(add)
        run([checkpoint])
    def review_slot():
        # The existing post review also frees a later nomination. Neither
        # a live project nor persistent learning may bypass its own guards.
        flags.update(('sh_aim31_edge','sh_w130_live'))
        slot = lambda: all(test(row,{}) for row in tr['sh_claim130_slot'])
        need(not slot(),'Premature claim slot')
        flags.remove('sh_plan_midpoint')
        run(fx['sh_bill44_clear'])
        run(fx['sh_account28_close'])
        need(slot(),'Claim slot lost after a reviewed outpost')
        flags.remove('sh_claim130_reviewed')
        need(not slot(),'Expired review retained a slot')
    def ballot(site=2, climate='open', extra=()):
        flags.intersection_update({s for s in flags if s.startswith('sh_recent39_')})
        flags.update({'sh_outlook_'+climate,*extra})
        # Same two admitted alternatives, identical base points and draws.
        values.update(sh_c71_site=D(site), sh_c71_home=D(100), sh_ticket39_a=D(350), sh_c71_edge=D(100),
                      sh_ticket39_c=D(400), sh_c71_lab=D(0), sh_c71_exchange=D(0))
        run(draw)
        for axis in ('home','edge'):
            run(fx['sh_c71_identity'],args(identity[axis],{}))
        need(values['sh_c71_home']==100600,'Unrelated domestic score changed')
        run([snapshot])
        need(values.get('sh245_post_raw')==(101400 if values['sh_c71_edge']==101400 else None),
             'Receipt does not identify exactly the ballots using the extra point')
        run(fx['sh_c71_compare'])
        run([record])
        need('sh245_post_raw' not in values,'Post evidence survived its own hearing')
        return values['sh_c71_pick'],values['sh_c71_edge']

    home,post = (1,100400),(3,101400)
    for missing in ('sh_plan_midpoint','sh_task290_active','sh_chart28_route','sh_bill44_bound',
                    'sh_bill44_enacted','sh_account28_terms','sh_account28_post','sh_progress_site',
                    'sh_site63_post','sh_trial39_open','sh_outlook_open'):
        observe(drop=[missing])
        need('sh_value39_open_site' not in values,'Credited without '+missing)
    for other in ('sh_site63_colony','sh_account28_mega','sh_bill_claim','sh_outlook_mixed',
                  'sh_outlook62_revised','sh_hold','sh_after_war'):
        observe(add=[other])
        need('sh_value39_open_site' not in values,'Ambiguous or interrupted '+other)
    for key in ('is_at_war','sh_rationing','sh_urgent_front'):
        facts[key]='yes'
        observe()
        facts[key]='no'
        need('sh_value39_open_site' not in values,'Unsafe training '+key)
    need(ballot()==home,'Initial ballot')
    for climate in ('open','risk'):
        field = 'sh_value39_'+climate+'_site'
        observe(climate)
        need('sh_claim130_reviewed' in flags and values[field]==D('0.2'),'Missing or doubled milestone')
        review_slot()
        need(ballot(2,climate)==home,'A single completion changed the election')
        observe(climate)
        need(values[field]==D('0.32') and ballot(2,climate)==post,'Repeated same-context success had no effect')
        need(all(ballot(i,climate)==home for i in (1,3,4,5)),'A non-outpost project borrowed post history')
        for stale in ('sh_outlook_mixed','sh_outlook62_revised'):
            need(ballot(2,climate,[stale])==home,'Used history despite '+stale)
        other = 'risk' if climate=='open' else 'open'
        need(ballot(2,other)==home,'Wrong outlook used')
        flags.discard('sh_recent39_'+climate+'_site')
        need(ballot(2,climate)==home,'Expired history remained active')
    print('Post feedback (offline): open / risk 0 -> 0.20 -> 0.32; same draws, home -> home -> edge.')
    print('Only post ID 2 changes, fixed home 100600 vs edge 100400 / 101400.')


if __name__=='__main__':
    check(Path(sys.argv[1]) if len(sys.argv)>1 else Path(__file__).resolve().parents[1]/'mod/sihai')
