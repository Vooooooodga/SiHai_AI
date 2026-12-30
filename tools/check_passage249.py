"""Replay .384 and the same outpost ticket against local, observer-specific facts.

python3 -IB tools/check_passage249.py [MOD]
Runs player scripts offline. The map, a legal hearing and an otherwise funded
ticket are fixtures. A successful test is not a ship order or a built station.
"""
import operator
from pathlib import Path
import sys
from types import SimpleNamespace

sys.path.insert(0, str(Path(__file__).resolve().parent))
from check_engine_scopes import DEFAULT, named, statements
from prepare_dpe46 import need

OPS = {'=':operator.eq,'>':operator.gt,'<':operator.lt,'>=':operator.ge,'<=':operator.le}
MARK, LEAD = 'sh_chart28_mine@root', 'sh_chart28_lead'
DIRECT = 'sh252_direct@root'
SITE = 'event_target:sh232_site@root'


def setup(mod):
    def load(folder):
        return statements(mod/folder,'sihai_survey.txt')
    triggers = {k:v for k,v,_ in load('common/scripted_triggers')}
    effects = {k:v for k,v,_ in load('common/scripted_effects')}
    event, = [v for k,v,_ in load('events') if k=='country_event' and named(v,'id')=='sihaiwater.384']
    def branches(rows):
        for k,v,_ in rows:
            if isinstance(v,list):
                if k=='if' and named(named(v,'set_timed_country_flag'),'flag') in ('sh249_via','sh251_ore'):
                    yield v
                yield from branches(v)
    leases=list(branches(list(statements(mod/'common/scripted_effects','sihai_bridge.txt'))))

    def fixture():
        # Only H is ours. A is empty, B has the single confirmed opportunity.
        # The neighbour iterator may return entries without a hyperlane.
        graph = dict(H=['A'],A=['H','B'],B=['A'])
        lanes = {frozenset((a,b)) for a,others in graph.items() for b in others}
        data = dict(
            root=dict(mineral_flow=15,is_difficulty=5,is_nomadic='no',sh_028_active='yes',
                      has_ethic='ethic_militarist',is_fanatic_militarist='no',
                      num_owned_colonies=2,ai_colonize_plans=0,is_at_war='no',
                      sh_adopt65_changed='no',country_uses_bio_ships='no',
                      sh_direction41_single='yes',sh_settle_outpost_cost='yes'),
            ship=dict(is_scope_type='ship',fleet='fleet'),
            fleet=dict(is_ship_class='shipclass_science_ship',is_owned_by='root',
                       is_controlled_by='root',is_leased='no'),
            station=dict(is_controlled_by='root',solar_system='H'),
            H=dict(has_owner='yes',has_access_fleet='root',owner='root',starbase='station',
                   is_owned_by='root',is_in_sensor_range_of_country='root'),
            world=dict(is_in_sensor_range_of_country='root',surveyed=False,has_owner='no',
                       is_colony='no',is_under_colonization='no',is_terraforming='no',
                       is_colonizable='yes',habitability=0.35,has_orbital_station='no',
                       has_deposit_for='none'))
        for star in ('A','B','C','D'):
            data[star]=dict(is_scope_type='galactic_object',solar_system=star,has_owner='no',
                            is_owned_by='none',has_access_fleet='root',hostile_military_power=0,
                            is_in_sensor_range_of_country='root',surveyed=False)
        planets = dict(A=[],B=['world'],C=[],D=[])
        refs = {'root':'root','fromfrom':'ship','root.species':'species'}
        flags = set()
        civic = set()
        variables = {}
        writes = []
        ends = {}
        now = 0

        def test(row,here,prev):
            k,v,loc=row
            obj=data[here]
            if here=='world' and k not in ('is_surveyed','is_in_sensor_range_of_country'):
                need(obj['surveyed'] and obj['is_in_sensor_range_of_country']=='root',
                     'Read an unseen or uncharted planet '+k)
            if k in ('OR','NOR','NOT','AND','NAND'):
                hits=(test(r,here,prev) for r in v)
                return (all(hits)==(k=='AND') if k in ('AND','NAND') else any(hits)==(k=='OR'))
            if k in triggers:
                need(v in ('yes','no'),'Unknown trigger arguments '+str(loc))
                return holds(triggers[k],here,prev)==(v=='yes')
            if k=='exists':
                return v in refs or v in obj
            if k in ('root','from','fromfrom','fleet','solar_system','starbase','owner',SITE,'event_target:sh230_post'):
                return holds(v,refs[k] if k in refs else obj[k],here)
            if k=='is_same_value':
                if v=='root':
                    return here=='root'
                if v=='from':
                    return here==refs['from']
                need(v=='from.solar_system','Unexpected survey from '+v)
                return here==data[refs['from']]['solar_system']
            if k=='has_hyperlane_to':
                # FROM is the event source, not necessarily the iterator's
                # centre. Do not let a fixture with FROM == PREV mask a bad scope.
                need(v=='prev' and prev in graph, 'Check a lane against the enclosing system at '+str(loc))
                return frozenset((here,prev)) in lanes
            if k=='intel_level':
                need(here=='root' and named(v,'level')=='low' and v[0].operator=='>='
                     and named(v,'system')=='prev','Intel must refer to the observing country and adjacent star')
                return data[prev].get('known',True)
            if k=='any_owned_starbase':
                need(here=='root','Wrong station owner')
                return any(holds(v,data[x]['starbase'],here) for x in graph
                           if data[x].get('is_owned_by')=='root' and 'starbase' in data[x])
            if k=='any_neighbor_system':
                return any(holds(v,x,here) for x in graph[here])
            if k=='count_neighbor_system':
                count,limit=v
                need(count[0]=='count' and limit[0]=='limit','Changed exit comparison')
                n=sum(holds(limit[1],x,here) for x in graph[here])
                return OPS[count.operator](n,int(count[1]))
            if k=='any_system_planet':
                need(obj['surveyed'] and obj['is_in_sensor_range_of_country']=='root',
                     'Inspected planets outside visible survey '+here)
                return any(holds(v,x,here) for x in planets[here])
            if k=='has_global_flag':
                # Suppress the decade diagnostics, never the actual survey.
                return v in ('sh_runtime40_ready','sh_survey34_input','sh_survey33_ship')
            if k=='has_country_flag':
                need(here=='root','Wrong actor for '+v)
                return v in flags or ends.get((here,v),0)>now
            if k=='resource_income_compare':
                need(here=='root' and named(v,'resource')=='minerals','Expected own mineral income')
                return OPS[v[-1].operator](obj['mineral_flow'],int(named(v,'value')))
            if k=='has_valid_civic':
                return v in civic
            if k=='has_star_flag':
                return ends.get((here,v),0)>now
            if k=='is_variable_set':
                return v in variables
            if k=='check_variable':
                a,b=v
                return OPS[b.operator](variables[a[1]],int(b[1]) if b[1].isdigit() else variables[b[1]])
            if k=='timed_flag_days_left':
                flag,days=v
                return OPS[days.operator](ends.get((here,flag[1]),0)-now,int(days[1]))
            if k=='is_surveyed':
                need(named(v,'who')=='root','Wrong survey observer')
                return obj['surveyed']==(named(v,'status')=='yes')
            if k in ('hostile_military_power','habitability'):
                who='root.species' if k=='habitability' else 'root'
                need(named(v,'who')==who,'Wrong observer for '+k)
                value=v[-1]
                need(value[0]=='value','Unexpected value '+str(loc))
                return OPS[value.operator](obj[k],float(value[1]))
            return OPS[row.operator](obj[k],float(v) if isinstance(obj[k],int) else v)

        def holds(v,here='root',prev=None):
            return all(test(r,here,prev) for r in v)

        def run(body,here='root',prev=None):
            taken=False
            for k,v,loc in body:
                if k in ('limit','log'):
                    continue
                if k in ('if','else_if','else'):
                    if k=='if':
                        taken=False
                    if not taken and holds(named(v,'limit',[]),here,prev):
                        run(v,here,prev)
                        taken=True
                elif k=='every_neighbor_system':
                    for other in graph[here]:
                        if holds(named(v,'limit'),other,here):
                            run(v,other,here)
                elif k in ('root','from'):
                    run(v,refs[k],here)
                elif k in ('set_timed_country_flag','set_timed_star_flag'):
                    need((k=='set_timed_country_flag')==(here=='root'),'Wrong flag scope')
                    key=(here,named(v,'flag'))
                    ends[key]=now+int(named(v,'days'))
                    writes.append(key)
                elif k=='remove_star_flag':
                    need(here in graph,'Removed evidence outside a system')
                    ends.pop((here,v),None)
                elif k in effects and v=='yes':
                    run(effects[k],here,prev)
                else:
                    raise AssertionError((k,loc))

        def observe(target,day,*,complete=True):
            nonlocal now
            now=day
            refs['from']=target
            data['fleet']['solar_system']=target
            data[target]['surveyed']=complete
            for world in planets[target]:
                data[world]['surveyed']=complete
            if holds(named(event,'trigger')):
                run(named(event,'immediate'))

        def fund(score=None,*,target='A'):
            # Bind just this station's valid 90-day ticket. The other
            # national guards are intentionally held true throughout.
            flags.update(('sh_advice39_edge','sh_site63_guide_post','sh_trace44_live',
                          'sh232_live','sh_chart28_route','sh_aim31_edge','sh232_selected'))
            for i,letter in enumerate('abcd'):
                variables['sh_trace44_'+letter]=variables['sh232_'+letter]=i+1
            refs[SITE]=target
            ends[target,'sh232_target@root']=now+90
            if score is not None:
                refs['event_target:sh230_post']=target
                variables['sh230_post_score']=score
                for lease in leases:
                    if score>0 and holds(named(lease,'limit')):
                        run(lease)

        def eligible(star='A'):
            return holds(triggers['sh229_site_post'],star) and holds(triggers['sh_chart28_witness'])

        def built(day):
            # Supply the verified A station at the existing .244 handoff.
            # Neither its construction nor completion time is inferred here.
            nonlocal now
            now=day
            refs['from']='A'
            data['station_A']=dict(is_controlled_by='root',solar_system='A')
            data['A'].update(owner='root',is_owned_by='root',has_owner='yes',starbase='station_A')
            run(effects['sh247_border'])

        def evaluate():
            return holds(triggers['sh249_passage'],'A'),holds(triggers['sh232_ready'])

        return SimpleNamespace(data=data,graph=graph,lanes=lanes,flags=flags,civics=civic,values=variables,planets=planets,
                               ends=ends,writes=writes,observe=observe,fund=fund,eligible=eligible,
                               witness=lambda: holds(triggers['sh232_witness']),
                               route=lambda: holds(triggers['sh250_route'],'A'),
                               evaluate=evaluate,built=built)

    return fixture


def compare(mod):
    """(passage, ready) with an intact survey, then without B on the same ticket."""
    f=setup(mod)()
    f.observe('A',1)
    f.observe('B',10)
    f.fund(250)
    need(f.ends.get(('root','sh249_via'))==100,'Conditional preference outlived selection')
    before=f.evaluate()
    f.data['B']['surveyed']=False
    return before,f.evaluate()


def check(mod):
    fixture=setup(mod)
    yes,no=(True,True),(False,False)
    need(compare(mod)==(yes,no),'B must remain surveyed on the original ticket')
    def mineral_site():
        f=fixture()
        f.data['mine']=dict(is_in_sensor_range_of_country='root',surveyed=False,
                            has_orbital_station='no',has_deposit_for='shipclass_mining_station',
                            num_minerals=1,has_owner='no',is_colony='no',is_under_colonization='no',
                            is_terraforming='no',is_colonizable='no')
        f.planets['A'].append('mine')
        return f

    # An older first-hop survey can have fewer than 231 days left, making
    # it too short for a new proposal. A new second-hop fact is independent.
    for day in (371,400,600):
        f=mineral_site()
        f.observe('A',1)
        f.observe('A',day-1)
        need(f.ends['A',MARK]==601 and f.ends['A',DIRECT]==601,'A renewed its own receipt')
        f.observe('B',day)
        need(f.eligible() and f.ends=={('A',MARK):day+600,('root',LEAD):day+600},
             'First confirmed passage was lost behind a prior deposit '+str(day))
        before=f.ends.copy()
        f.observe('B',day+380)
        f.observe('A',day+381)
        need(f.ends==before and not f.eligible(),'Same evidence extended the passage')
    f=mineral_site()
    f.observe('A',1)
    f.fund()
    before=f.ends.copy()
    f.observe('B',30)
    del before['A',DIRECT]
    f.observe('B',400)
    need(f.ends==before and not f.eligible(),'A selected project acquired a new term from B')
    f=mineral_site()
    f.observe('A',1)
    before=f.ends.copy()
    f.data['fleet']['is_owned_by']='other'
    f.observe('B',400)
    need(f.ends==before and not f.eligible(),'A foreign survey refreshed A')

    for score in (250,500):
        f=mineral_site()
        f.observe('A',1)
        f.observe('B',10)
        f.fund(score)
        need(f.evaluate()==yes,'Validated mine and passage were not ready')
        # A second approach is ours, but its post was captured. H stays
        # controlled. Only a preference dependent on B should be withdrawn.
        f.graph['A'].append('C')
        f.data['C'].update(is_owned_by='root',owner='root',has_owner='yes',starbase='station_C')
        f.data['station_C']=dict(is_controlled_by='other',solar_system='C')
        need(f.evaluate()==yes,'A non-lane station blocked the route')
        f.lanes.add(frozenset('AC'))
        need(f.eligible() and f.evaluate()==(False,score>250),'Captured second approach ignored')
        f.data['C'].update(is_in_sensor_range_of_country='none',known=False)
        need(f.evaluate()==yes,'Invisible unknown station changed the route')
        f.data['C'].update(is_in_sensor_range_of_country='root')
        f.data['station_C']['is_controlled_by']='root'
        need(f.evaluate()==yes,'Recovered control failed to restore the passage')
        f.data['B']['surveyed']=False
        need(f.eligible() and f.evaluate()==(False,score>250),
             'A remaining mine must not preserve a premium earned only through B')
    for first,second in ('AB','BA'):
        f=fixture()
        f.observe(first,1)
        need(not f.writes and f.evaluate()==no,'A single survey qualified')
        f.observe(second,10)
        need(f.eligible() and f.ends=={('A',MARK):610,('root',LEAD):610},
             'Only A may enter the survey book after '+first+second)
        f.observe(first,21)
        f.observe(second,30)
        need(len(f.writes)==2 and f.ends['A',MARK]==610,'A repeated survey renewed a live entry')
        f.fund()
        need(f.evaluate()==yes,'An eligible route failed revalidation')
        f.values['sh232_c']+=1
        need(f.evaluate()==(True,False),'A different ticket borrowed the route')
        f.values['sh232_c']-=1
        need(f.evaluate()==yes,'Mismatched ticket modified the original')
        f.ends['A',MARK]=30
        need(not f.eligible() and f.evaluate()==(True,False),'Expired evidence retained a live project')

    for visible in ('root','other'):
        f=fixture()
        f.observe('A',1)
        f.observe('B',10)
        f.fund()
        f.data['B']['is_in_sensor_range_of_country']=visible
        f.built(380)
        need(not f.eligible() and f.evaluate()==no,'The old ticket migrated to a different site')
        need(f.eligible('B')==(visible=='root'),'Only a still-valid B may receive a new survey entry')
        expected={('A',MARK):610,('root',LEAD):610,('A','sh232_target@root'):100}
        if visible=='root':
            expected.update({('B',MARK):980,('B',DIRECT):980,('root',LEAD):980})
        need(f.ends==expected,'The A station changed unrelated or expired evidence')

    # B was surveyed when C was ours. A is built after C was lost or
    # while C remains. Either a reconnection or a second controlled
    # approach can now reopen B, but never renew a still eligible hearing.
    for connected,day,expected in ((True,370,601),(True,400,1000),(False,370,601),
                                   (False,371,971),(False,400,1000)):
        f=fixture()
        f.graph['B'].append('C')
        f.graph['C']=['B']
        f.lanes.add(frozenset('BC'))
        f.data['C'].update(has_owner='yes',owner='root',is_owned_by='root',starbase='station_C')
        f.data['station_C']=dict(is_controlled_by='root',solar_system='C')
        f.observe('B',1)
        need(f.eligible('B'),'B was never an ordinary C-border prospect')
        if not connected:
            f.data['C'].update(has_owner='no',is_owned_by='none')
            del f.data['C']['owner'], f.data['C']['starbase']
        f.observe('A',330)
        need(f.eligible()==(not connected),'A was credited despite a pre-existing approach to B')
        f.built(day)
        need(f.ends['B',MARK]==expected and f.eligible('B'),
             'B approval window drift after an A completion '+str((connected,day,f.ends)))

    # Re-evaluate the actual ticket. A has no mineral or colony alternative.
    cases=[('station','is_controlled_by','other'),('root','ai_colonize_plans',1),
           ('root','num_owned_colonies',4),('root','is_at_war','yes'),
           ('world','habitability',0.3499),('world','is_colonizable','no'),
           ('world','is_under_colonization','yes'),('world','is_terraforming','yes'),
           ('world','has_owner','yes'),('root','has_ethic','none')]
    for node in ('A','B','world'):
        cases += [(node,'surveyed',False),(node,'is_in_sensor_range_of_country','other')]
    for node in ('A','B'):
        cases += [(node,'has_owner','yes'),(node,'hostile_military_power',1),
                  (node,'has_access_fleet','other')]
    for node,field,value in cases:
        f=fixture()
        f.observe('A',1)
        f.observe('B',5)
        f.fund()
        need(f.evaluate()==yes,'Missing positive control')
        f.data[node][field]=value
        need(f.evaluate()==no,f'Invalid project survived {node} {field}')

    for field,value in [('is_owned_by','other'),('is_controlled_by','other'),
                        ('is_leased','yes'),('is_ship_class','shipclass_constructor')]:
        f=fixture()
        f.observe('A',1)
        f.data['fleet'][field]=value
        f.observe('B',5)
        need(not f.writes,'A survey by the wrong ship changed the register')
    for first,second in ('AB','BA'):
        f=fixture()
        f.observe(first,1)
        f.observe(second,2,complete=False)
        need(not f.writes and not f.eligible(),'Partial survey was accepted')
    for edge in ('HA','AB'):
        f=fixture()
        f.lanes.remove(frozenset(edge))
        f.observe('A',1)
        f.observe('B',5)
        need(not f.writes and f.evaluate()==no,'A non-lane contact qualified '+edge)
    for typ in ('civic','temper','neither'):
        f=fixture()
        f.data['root']['has_ethic']='none'
        if typ=='temper':
            f.flags.add('sh_temper31_outward')
        if typ=='civic':
            f.civics.add('civic_private_prospectors')
        f.observe('B',1)
        f.observe('A',2)
        need(f.eligible()==(typ!='neither'),'Wrong personality gate '+typ)

    f=fixture()
    f.observe('B',1)
    f.observe('A',2)
    f.fund()
    for flag in ('sh_recent_defeat','sh_settle_consolidate','sh_defend'):
        f.flags.add(flag)
        need(f.evaluate()==no,'Urgent competing purpose ignored '+flag)
        f.flags.remove(flag)
    f.graph['B'].append('H')
    need(f.evaluate()==yes,'A non-lane contact was treated as direct access')
    f.lanes.add(frozenset('BH'))
    need(f.evaluate()==no,'A world already reachable from H was counted twice')
    f.lanes.remove(frozenset('BH'))
    need(f.evaluate()==yes,'Original route did not recover when restored')
    f.graph['A']+=['C','D']
    f.data['C']['is_in_sensor_range_of_country']='none'
    need(f.evaluate()==yes,'Unrelated contacts changed known lane count or blocked it')
    f.lanes.add(frozenset('AC'))
    need(f.evaluate()==no,'A hidden approach was treated as clear')
    f.data['C']['known']=False
    need(f.evaluate()==yes,'An undiscovered edge vetoed a known path')
    f.data['C']['is_in_sensor_range_of_country']='root'
    need(f.evaluate()==yes,'One additional lane should be affordable')
    f.lanes.add(frozenset('AD'))
    need(f.evaluate()==no,'Two extra exposed approaches were admitted')
    f.data['D'].update(is_in_sensor_range_of_country='none',known=False)
    need(f.evaluate()==yes,'A third unknown edge was counted as visible')
    f.data['D'].update(known=True)
    need(f.evaluate()==no,'A known unresolved exit must preclude early credit')

    # A confirmed rival claim near either end blocks the speculative
    # corridor, but hidden foreign ownership cannot be used as evidence.
    for star in ('A','B'):
        f=fixture()
        f.observe('A',1)
        f.observe('B',2)
        f.fund()
        f.graph[star].append('C')
        f.lanes.add(frozenset((star,'C')))
        f.data['C'].update(owner='rival',has_owner='yes',is_owned_by='rival')
        f.data['rival']=dict(has_communications='root')
        f.flags.add('sh_incoming_claim@prev')
        f.data['root'].update(has_truce='none',has_defensive_pact='none',
                              has_non_aggression_pact='none',is_in_federation_with='none')
        need(f.evaluate()==no,'Visible rival ignored near '+star)
        if star=='B':
            f.data['C']['is_in_sensor_range_of_country']='none'
            need(f.evaluate()==yes,'Unobserved third-party claim entered the assessment')
    for hidden in (0.0,1.0):
        f=fixture()
        f.observe('B',1)
        f.data['B']['is_in_sensor_range_of_country']='none'
        f.data['world']['habitability']=hidden
        f.observe('A',2)
        need(not f.writes and f.evaluate()==no,'Hidden B changed registration')
    print(f'Both survey orders, first independent passage, no duplicate renewals, {len(cases)} single-fact '
          'withdrawals, personality, visibility, ticket identity, reconnection and occupied approaches passed offline.')


if __name__=='__main__':
    check(Path(sys.argv[1]) if len(sys.argv)>1 else DEFAULT)
