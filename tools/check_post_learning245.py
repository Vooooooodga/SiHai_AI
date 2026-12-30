"""Offline replay of the post checkpoint and the next annual tie using player scripts.

python3 -IB tools/check_post_learning245.py [PLAYER_MOD [GAME]]
The actual receipt and a legally admitted candidate set are inputs. For the
object-level receipt guards run check_colony_weight.py. No orders are simulated.
"""
from decimal import Decimal as D
import operator
from pathlib import Path
import sys

sys.path.insert(0,str(Path(__file__).resolve().parent))
from check_engine_scopes import named, statements, subst
from check_colony_weight import holds
from check_passage249 import setup as survey_fixture
from prepare_dpe46 import need


def check(mod,game=None):
    def rows(where, file):
        return statements(mod/where,'sihai'+('_'+file if file else '')+'.txt')
    def collect(group, names):
        return {k:v for file in names for k,v,_ in rows('common/scripted_'+group,file)}
    tr = collect('triggers',['plan','adaptation','account','national71','survey'])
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
    flags, values, timers = set(), {}, {}
    selected, watch = 'event_target:sh232_site@root','event_target:sh245_post@this'
    sites = {}
    facts = dict(sh_028_active='yes', sh_active='yes', is_nomadic='no', is_at_war='no',
                 sh_rationing='no', sh_urgent_front='no', sh_treasury='yes', always='yes',
                 sh_direction34_edge_ethic='no', sh_direction34_edge_authority='no',
                 sh_direction34_edge_civic='no', sh_context39_edge='no', sh_direction34_home_ethic='no',
                 sh_direction34_home_authority='no', sh_direction34_home_civic='no', sh_context39_home='no',
                 is_homicidal='no',sh_mode30_civil='yes',sh_w89_mandate='yes',sh_w130_means='yes',
                 country_uses_bio_ships='no',sh_adopt65_changed='no')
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
        if k=='exists':
            return v in sites
        if k in (selected,watch,'from'):
            target = dict(sites[k])
            if named(v,'is_same_value'):
                other = named(v,'is_same_value')
                target['is_same_value'] = other if sites[k] is sites[other] else 'other'
            return holds(v,target)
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
                flag = subst(named(v,'flag'),env)
                timers[flag] = int(named(v,'days'))
                flags.add(flag)
            elif k=='remove_country_flag':
                flags.discard(subst(v,env))
            elif k==selected:
                need(named(v,'save_global_event_target_as')=='sh245_post@root','Wrong observer')
                sites[watch] = sites[selected]
            elif k==watch:
                need(k in sites and [r[0] for r in v]==['log'],'Unexpected observer mutation')
            elif k=='clear_global_event_target':
                need(v=='sh245_post@this','Cleared unrelated pointer')
                del sites[watch]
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
    # Natural building often outlives both the vote and the survey.
    def event_body(file,number):
        result, = [named(v,'immediate') for k,v,_ in rows('events',file)
                   if k.endswith('_event') and named(v,'id')=='sihaiwater.'+str(number)]
        return result
    def branch(body, key, value=None):
        matches = [v for v in calls(body,'if') if any(k==key and
                   (value is None or named(w,'WHY')==value) for k,w,_ in v)]
        result, = matches
        return [('if',result,None)]

    receipt = branch(named(event_body('settlement',244),'else'),'sh245_receipt')
    reselect = branch(event_body('plan',125),'sh245_drop','renewed')
    retire = fx['sh_adapt39_retire']
    monthly, = [v for v in calls(event_body('',6),'if') if named(named(v,'limit'),'exists')==watch
                and any(named(w,'WHY')=='expired' for w in calls(v,'sh245_drop'))]
    month = [('if',monthly,None)]
    authorization, = [int(named(v,'days')) for v in calls(fx['sh_enact'],'country_event')
                      if named(v,'id')=='sihaiwater.127']
    confirm, = [int(named(v,'days')) for v in calls(event_body('settlement',243),'country_event')
                if named(v,'id')=='sihaiwater.244']
    durations = {named(v,'flag'):int(named(v,'days')) for body in
                 (fx['sh_enact'],fx['sh_account28_start'],fx['sh_bill44_bind'],event_body('plan',125))
                 for v in calls(body,'set_timed_country_flag') if named(v,'days').isdigit()}
    need(authorization==150 and confirm==1 and
         all(durations[key]>authorization for key in ('sh_plan_midpoint','sh_task290_active',
             'sh_bill44_enacted','sh_account28_post','sh_account28_terms','sh_plan_live')) and
         durations['sh_bill44_bound']>authorization+45,'A required flag expires before the checkpoint')
    build = 360
    if game:
        stock = game/'common/ship_sizes/00_starbases.txt'
        path = mod/'common/ship_sizes'/stock.name
        if not path.exists():
            path = stock
        outpost, = [v for k,v,_ in statements(path.parent,path.name) if k=='starbase_outpost']
        build = int(named(outpost,'base_buildtime'))
        variables = stock.parent.parent/'scripted_variables/03_scripted_variables_ships.txt'
        prices = {k:v for k,v,_ in statements(variables.parent,variables.name)}
        costs = {named(cost,'alloys'):named(named(named(cost,'trigger'),'from'),'is_machine_empire')
                 for cost in calls(outpost,'cost')
                 if named(named(named(cost,'trigger'),'from'),'country_uses_bio_ships')=='no'}
        need(build==360 and costs=={'@outpost_cost':'','@outpost_machine_extra_cost':'yes'}
             and prices['@outpost_cost']=='100' and prices['@outpost_machine_extra_cost']=='50',
             'Review outpost base build time or price')
    need(authorization<durations['sh_account28_terms']<durations['sh232_selected']<build+confirm,
         'Expected the base station to outlive the normal plan and selection')

    fixture = survey_fixture(mod)
    def checkpoint_site(case):
        # A was approved because it led to a surveyed world in B. Keep
        # the recorded system but let the short spending flags expire.
        f = fixture()
        if case=='independent_mine':
            f.data['mine'] = dict(is_in_sensor_range_of_country='root', surveyed=False,
                                  has_orbital_station='no', has_deposit_for='shipclass_mining_station',
                                  num_minerals=1, has_owner='no', is_colony='no', is_under_colonization='no',
                                  is_terraforming='no', is_colonizable='no')
            f.planets['A'].append('mine')
        f.observe('A',1)
        f.observe('B',10)
        f.fund(250)
        need(f.evaluate()==(True,True),'No valid initial outpost ticket')
        # An incomplete survey advances this fixture's clock without a new site.
        f.observe('C',10+authorization,complete=False)
        f.flags.remove('sh232_live')
        a = f.data['A']
        marks = {'sh_chart28_mine@root'}
        if case in ('lost_passage','independent_mine'):
            f.data['B']['surveyed']=False
        elif case=='blocked':
            a['has_access_fleet']='other'
        elif case=='hostile':
            a['hostile_military_power']=1
        elif case=='lost_approach':
            f.data['station']['is_controlled_by']='other'
        elif case in ('just_built','no_snapshot','foreign_snapshot','foreign_system'):
            party = 'other' if case=='foreign_system' else 'root'
            a.update(has_owner='yes',owner=party,is_owned_by=party)
            if case!='no_snapshot':
                marks.add('sh244_selected@other' if case=='foreign_snapshot' else 'sh244_selected@root')
        need(not f.evaluate()[1],'Expired short preference still active')
        facts['sh232_witness']='yes' if f.witness() else 'no'
        return dict(has_star_flag=marks,is_in_sensor_range_of_country=a['is_in_sensor_range_of_country'],
                    is_surveyed=dict(who='root',status='yes'),has_owner=a['has_owner'],is_owned_by=a['is_owned_by'])

    def await_post(climate='open', *, mismatch=False, hold=False, retain=False, case=None):
        if not retain:
            sites.clear()
        flags.intersection_update({x for x in flags if x.startswith(('sh_recent39_','sh245_'))})
        flags.update(('sh_plan_midpoint','sh_task290_active','sh_plan_live','sh_bill_site',
                      'sh_site63_post','sh_chart28_route','sh_bill44_bound','sh_bill44_enacted',
                      'sh_outlook_'+climate,'sh_aim31_edge','sh232_selected','sh_advice39_edge',
                      'sh_site63_guide_post','sh_chart28_lead','sh_trace44_live'))
        run(fx['sh_account28_start'])
        for prefix in ('sh232_','sh_bill44_','sh_trace44_'):
            values.update({prefix+key:D(i+100) for i,key in enumerate('abcd')})
        if mismatch:
            values['sh_bill44_d'] += 1
        if hold:
            flags.add('sh_hold')
        star = checkpoint_site(case)
        sites[selected] = star
        run([checkpoint])
        need('sh_claim130_reviewed' not in flags and 'sh_task290_active' not in flags,
             'Waiting for a station extended the mandate or granted claim priority')
        # Retire the vote and advance past the 359-day ticket and survey window.
        run(fx['sh_bill44_clear'])
        run(fx['sh_account28_close'])
        flags.intersection_update({s for s in flags if s.startswith(('sh_recent39_','sh245_','sh_outlook_'))})
        values_copy = {k:v for k,v in values.items() if k.startswith('sh_value39_')}
        values.clear()
        values.update(values_copy)
        del sites[selected]
        star['has_star_flag'].clear()
        return star

    def finish(star, day, climate='open', new_bill=False):
        if day>=authorization+timers['sh245_'+climate]:
            flags.discard('sh245_'+climate)
        # A different bill can be live now. Its approval and climate are unrelated.
        account = {'sh_account28_terms','sh_trial39_risk','sh_bill44_bound','sh_bill44_enacted'}
        if new_bill:
            flags.update(account)
        sites['from'] = star
        run(receipt)
        need('sh_progress_site' not in flags and 'sh_claim130_reviewed' not in flags and
             (flags & account)==(account if new_bill else set()),'Receipt spent a new mandate')
    values.clear()
    for case in ('lost_passage','blocked','hostile','lost_approach','foreign_system','foreign_snapshot','no_snapshot'):
        star = await_post(case=case)
        need(watch not in sites,'Invalid observation at the 150-day review: '+case)
        sites['from'] = star
        run(receipt)
        need(not values,'Learned from an invalidated site: '+case)
    for case in ('independent_mine','just_built'):
        star = await_post(case=case)
        need(sites.get(watch) is star,'Lost valid evidence at the 150-day review: '+case)
        finish(star,authorization+confirm if case=='just_built' else build+confirm)
        need(watch not in sites and values.get('sh_value39_open_site')==D('.2'),
             'Lost the original same-system receipt: '+case)
        values.clear()
        flags.clear()
    for mismatch,hold in ((True,False),(False,True)):
        await_post(mismatch=mismatch,hold=hold)
        need(watch not in sites,'Mismatched or blocked project started watching')
    first = await_post()
    await_post(retain=True,case='lost_passage')
    need(sites.get(watch) is first,'A rejected site displaced earlier valid evidence')
    second = await_post(retain=True)
    need(sites[watch] is second,'A newer approved observation did not replace the old one')
    finish(first,361)
    need(watch in sites and not values,'Unrelated completion consumed evidence')
    sites[selected] = second
    run(reselect)
    need(watch not in sites,'A repeated selection inherited old credit')
    for failure in ('control','war','transfer','expired','revised','changed','obscured','unsurveyed','late'):
        star = await_post()
        if failure=='control':
            run(retire)
        elif failure=='war':
            facts['is_at_war']='yes'
            run(month)
            facts['is_at_war']='no'
        elif failure=='transfer':
            star.update(has_owner='yes',is_owned_by='other')
            run(month)
        elif failure=='expired':
            flags.remove('sh245_open')
            run(month)
        elif failure=='revised':
            flags.add('sh_outlook62_revised')
        elif failure=='changed':
            flags.remove('sh_outlook_open')
            flags.add('sh_outlook_risk')
        elif failure=='obscured':
            star['is_in_sensor_range_of_country']='other'
        elif failure=='unsurveyed':
            star['is_surveyed']['status']='no'
        finish(star,510 if failure=='late' else 415)
        need(watch not in sites and not values,'Wrong late observation: '+failure)
    for climate in ('open','risk'):
        field = 'sh_value39_'+climate+'_site'
        for day,goal,winner in ((build+confirm,D('.2'),home),(509,D('.32'),post)):
            star = await_post(climate)
            need(timers['sh245_'+climate]==360 and sites[watch] is star,'Observation duration or target')
            run(month)
            finish(star,day,climate,True)
            finish(star,day,climate,True)
            need(watch not in sites and values[field]==goal and ballot(2,climate)==winner,
                 'Delayed station was lost, counted twice, or ignored by next ballot')
    print('Day 150: lost route, access, control or snapshot rejected. Independent mine and own snapshot retained.')
    print('Post timeline: day 150 closed the account, confirmations on days 361 and 509 learned; day 510 expired.')
    print('Post feedback (offline): open / risk 0 -> 0.20 -> 0.32; same draws, home -> home -> edge.')
    print('Only post ID 2 changes, fixed home 100600 vs edge 100400 / 101400.')


if __name__=='__main__':
    check(Path(sys.argv[1]) if len(sys.argv)>1 else Path(__file__).resolve().parents[1]/'mod/sihai',
          Path(sys.argv[2]) if len(sys.argv)>2 else None)
