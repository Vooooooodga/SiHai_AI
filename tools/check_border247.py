"""Replay the local discovery and stock decisions from actual player scripts."""
import operator
import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from check_engine_scopes import statements, named
from prepare_dpe46 import need


def load(mod,folder,name):
    return statements(mod/folder,'sihai_'+name+'.txt')


def check(mod):
    survey = dict((k,v) for k,v,_ in load(mod,'common/scripted_effects','survey'))
    event, = (v for k,v,_ in load(mod,'events','settlement')
              if k=='country_event' and named(v,'id')=='sihaiwater.244')
    success = named(named(event,'immediate'),'else')
    need([k for k,_,_ in success][-1]=='sh247_border' and named(success,'sh247_border')=='yes',
         'The one-ring check must follow station confirmation')
    discovery = named(survey['sh247_border'],'if')
    step = named(named(discovery,'from'),'every_neighbor_system')
    need(named(named(step,'limit'),'has_hyperlane_to')=='prev',
         'The neighbour must be connected to the iterator centre, not the event source')
    need([k for k,_,_ in step]==['limit','remove_star_flag','set_timed_star_flag','root','log','sh247_classify']
         and named(step,'remove_star_flag')=='sh_chart28_mine@root',
         'Extra writes or work at a new border')
    for flag,key in ((named(step,'set_timed_star_flag'),'sh_chart28_mine@root'),
                     (named(named(step,'root'),'set_timed_country_flag'),'sh_chart28_lead')):
        need(named(flag,'flag')==key and named(flag,'days')=='600','Local chart lifetime changed')
    gates = dict((k,v) for k,v,_ in load(mod,'common/scripted_triggers','plan'))
    gates.update((k,v) for k,v,_ in load(mod,'common/scripted_triggers','settlement'))
    operators = {'>':operator.gt,'<':operator.lt,'>=':operator.ge,
                 '<=':operator.le,'=':operator.eq}

    def holds(body,env):
        def test(row):
            k,v,_=row
            if k in ('AND','OR','NOR','NAND','NOT'):
                tested = (test(rule) for rule in v)
                return all(tested) if k=='AND' else not all(tested) if k=='NAND' else any(tested)==(k=='OR')
            if k in ('has_country_flag','has_star_flag'):
                return v in env[k]
            if k=='timed_flag_days_left':
                flag,days=v
                need(flag[1]=='sh_chart28_mine@root' and days[0]=='value','Unexpected border timer')
                return operators[days.operator](env['remaining'],int(days[1]))
            if k=='any_neighbor_system':
                return any(holds(v,neighbor) for neighbor in env['neighbors'])
            if k=='count_neighbor_system':
                count,limit=v
                need(count[0]=='count' and limit[0]=='limit','Unexpected border count')
                n=sum(holds(limit[1],neighbor) for neighbor in env['neighbors'])
                return operators[count.operator](n,int(count[1]))
            if k=='exists':
                return v in env
            if k=='starbase':
                return holds(v,env[k])
            if k in ('is_difficulty','ai_colonize_plans'):
                return operators[row.operator](env[k],int(v))
            if k in ('has_resource','resource_income_compare','has_monthly_income'):
                key,condition=v
                return operators[condition.operator](env[k][key[1]],int(condition[1]))
            need(row.operator=='=', 'Unrecognized operator '+k)
            if k=='is_surveyed':
                need(named(v,'who')=='root','Survey was not checked from the builder')
                return named(v,'status')==env[k]
            if k=='sh_risk46':
                need(named(v,'MONTHS')=='12','Review horizon')
                return env[k]
            if k in ('sh230_alloy_gap','sh_settle_outpost_cost'):
                return holds(gates[k],env)==(v=='yes')
            return env[k]==v
        return all(test(row) for row in body)

    def opens(**changes):
        # sh234_charted and sh_chart28_open are inputs from the standard
        # survey check. Only new adjacency and missing receipt change here.
        env = dict(is_nomadic='no',is_difficulty=3,has_hyperlane_to='prev',has_star_flag=set(),
                   is_surveyed='yes',sh_chart28_open='yes',sh234_charted='yes',
                   remaining=231,sh238_prospect='yes',neighbors=[station])
        env.update(changes)
        return holds(named(discovery,'limit'),env) and holds(named(step,'limit'),env)
    station=dict(has_hyperlane_to='prev',is_owned_by='root',is_same_value='from',
                 starbase=dict(is_controlled_by='root'))
    need(opens() and opens(has_star_flag={'sh_chart28_mine@other'}),'Missed already-surveyed neighbour')
    stale = dict(has_star_flag={'sh_chart28_mine@root'},remaining=230)
    need(opens(**stale),'First renewed adjacency after the old proposal lapsed was missed')
    other=dict(station,is_same_value='elsewhere')
    need(opens(**stale,neighbors=[station,other]) and
         not opens(**stale,neighbors=[station,dict(other,starbase=dict(is_controlled_by='other'))]) and
         not opens(**stale,neighbors=[station,other,other]) and
         opens(**stale,neighbors=[station,dict(other,has_hyperlane_to='none')]),
         'Only a second controlled approach or a reconnected world can renew a stale hearing')
    need(not opens(**stale,sh238_prospect='no') and
         not opens(**dict(stale,has_star_flag={'sh_chart28_mine@root','sh232_target@root'})),
         'A stale deposit alone or an active ticket received a new term')
    for case in (dict(has_hyperlane_to='elsewhere'),dict(is_difficulty=2),dict(is_nomadic='yes'),
                 dict(has_star_flag={'sh_chart28_mine@root'}),dict(is_surveyed='no'),
                 dict(sh_chart28_open='no'),dict(sh234_charted='no')):
        need(not opens(**case),'Invalid newly reachable system '+str(case))

    flags = {'sh_aim31_edge','sh_site63_guide_post','sh232_selected','sh_chart28_route',
             'sh_chart28_lead','sh232_live','sh230_advance'}
    def can_plan(amount=150,net=10,remove=(),extra=(),**kw):
        env=dict(has_country_flag=flags.difference(remove).union(extra),sh251_mine_valid='yes',
                 has_resource=dict(alloys=amount,influence=126),has_monthly_income=dict(influence=1),
                 resource_income_compare=dict(alloys=net),has_ai_expansion_plan='yes',
                 is_at_war='no',is_machine_empire='no',country_uses_bio_ships='no',
                 ai_colonize_plans=0,sh_treasury='yes',sh_risk46=False,
                 sh166_food='no',sh166_needs_minerals='no',stellarai_food_navy='no',
                 stellarai_mineral_navy='no',stellarai_alloy_navy='yes')
        env.update(kw)
        return not holds(gates['sh_course48_short'],env)

    need(can_plan() and can_plan(199) and not can_plan(149) and not can_plan(net=9),
         'Civilian alloy or monthly net margin')
    need(can_plan(200,net=0,is_machine_empire='yes') and not can_plan(199,is_machine_empire='yes'),
         'Do not discount the machine surcharge')
    for flag in flags-{'sh_aim31_edge'}:
        need(not can_plan(remove=[flag]),'Released reserve without '+flag)
    need(can_plan(200,extra=['sh249_via']),'Normal reserve unavailable for an indirect opportunity')
    need(not can_plan(199,extra=['sh251_ore'],sh251_mine_valid='no')
         and can_plan(150,extra=['sh251_ore']) and can_plan(200,extra=['sh251_ore'],sh251_mine_valid='no'),
         'Only the discretionary 150–199 allowance depends on a live mineral case')
    for danger in ('sh230_caution','sh249_via','sh166_save','sh166_push','sh_military_call','sh_defend',
                   'sh_border_risk','sh_recent_defeat'):
        need(not can_plan(extra=[danger]),'Released reserve despite '+danger)
    for case in (dict(sh_treasury='no'),dict(sh_risk46=True),dict(is_at_war='yes'),
                 dict(country_uses_bio_ships='yes'),dict(ai_colonize_plans=1),
                 dict(has_ai_expansion_plan='no'),dict(has_resource=dict(alloys=150,influence=125))):
        need(not can_plan(**case),'Unsafe preparation '+str(case))
    integrated = 'stellarai_alloy_navy' in str(gates['sh_course48_short'])
    for stock in (149,150,199,200,449,450,451):
        need(can_plan(stock,remove=['sh_site63_guide_post'])==(stock>450 if integrated else stock>=450),
             'Unrelated frontier rule drift')
    print('Replayed border and reserve rules from', 'collection' if integrated else 'core',
          'including previous surveys, 150/200 and fleet boundaries.')


if __name__=='__main__':
    check(Path(sys.argv[1]) if len(sys.argv)>1 else Path(__file__).resolve().parents[1]/'mod/sihai')
