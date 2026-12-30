"""Replay actual warning windows and four decision points with fixed local facts.

python3 -IB tools/check_trend_adapt262.py [GENERATED_MOD ...]
Checks pre-draw weights and policy eligibility. No engine orders are simulated.
"""
from decimal import Decimal as D
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
from check_colony_weight import holds
from check_engine_scopes import DEFAULT, named, statements
from prepare_dpe46 import need


def descendants(body, key):
    for k,v,_ in body:
        if k == key:
            yield v
        if isinstance(v,list):
            yield from descendants(v,key)


def check(root):
    def load(folder, *names):
        return {k:v for name in names for k,v,_ in statements(
            root/'common'/folder, 'sihai_'+name+'.txt', extract=lambda text:text.replace('$PEER$','prev'))}
    def event(name,num):
        (body,) = [v for k,v,_ in statements(root/'events','sihai_'+name+'.txt')
                   if k == 'country_event' and named(v,'id') == 'sihaiwater.'+str(num)]
        return named(body,'immediate')

    t = load('scripted_triggers','security','reputation','warning','intelligence')
    e = load('scripted_effects','field','vigilance','peace','intelligence')
    clocks = {named(v,'flag').replace('@from','@prev'):int(named(v,'days'))
              for v in descendants(event('warning',33),'set_timed_country_flag')}
    need(clocks['sh_warned@prev']==720 and all(clocks[k]==150 for k in
         ('sh_notice','sh_extra','sh_first@prev','sh_second@prev')), 'Review message durations')
    (guard,) = [v for v in descendants(event('context',20),'modifier') if named(v,'sh_cover')]
    need(named(guard,'factor')=='0.65' and named(guard,'sh_cover')=='yes', 'National guard weight')

    def national(day, *, second=False, withdrawn=False, gap=False, stale=False, late=False,
                 unrelated=False, revoked=False, split=False, silent=False, blind=False):
        # A receives a regional notice from B and sometimes a second from C.
        # The second may not reuse B's evidence of reliability or its sensors.
        relations = []
        notice = day < clocks['sh_notice'] and not withdrawn and not silent
        for index in range(2):
            age = day if index==0 else day-40
            sender = (index==0 or second) and age>=0 and not silent
            receipt = sender and age<clocks['sh_warned@prev']
            packet = 'sh_second@prev' if index else 'sh_first@prev'
            flags = set()
            if receipt:
                flags.add('sh_warned@prev')
            if sender and age<clocks[packet]:
                flags.add(packet)
            if notice:
                flags.add('sh_notice')
            if second and 40<=day<40+clocks['sh_extra']:
                flags.add('sh_extra')
            if not (stale or (split and index)):
                flags.update(('sh_rep28_cooperation@prev','sh_rep28_repeat@prev'))
            if gap:
                flags.add('sh_rep28_gap@prev')
            if late:
                flags.add('sh_late_peer@prev')
            sensor = not blind and index==int(second or unrelated)
            view = dict(has_country_flag=flags, is_difficulty=5, sh_028_active='yes',
                        has_communications='prev', is_neighbor_of='prev', has_defensive_pact='prev',
                        has_sensor_link_from='prev' if sensor else 'none',
                        is_at_war_with='none', is_hostile='none',has_rival='none')
            for name in ('sh_disputed','sh_sensitive_link','sh_attribution','sh_bond28_wary'):
                view[name] = {'PEER':'none'}
            view['sh_rep28_reliable'] = {'PEER':'prev' if holds(t['sh_rep28_reliable'],view) else 'none'}
            rel = dict(root=view,prev=view,sh_speaker='yes',has_communications='root',
                       is_same_value='other',has_defensive_pact='prev',
                       has_country_flag={'sh_warning59_live'} if sender and not revoked else set())
            rel['sh_warning_link'] = 'yes' if holds(t['sh_warning_link'],rel) else 'no'
            relations.append(rel)
        state = dict(is_difficulty=5,any_relation=relations,has_country_flag={'sh_notice'} if notice else set())
        state['sh_warning59_first'] = 'yes' if holds(t['sh_warning59_first'],state) else 'no'
        return holds(t['sh_cover'],state)

    # Compare the three draws at their own decision points about D. Each
    # has its own admission checks. The .229 review happens after an inquiry.
    review = named(event('intelligence',229),'else_if')
    worse = named(review,'if')
    request = named(worse,'if')
    need(named(request,'sh_probe_invest')=='yes','Review changed investment path')
    def decisions(cover, *, partner=None, loss='from', reading='weaker'):
        flags = {'sh_read_mid@from'}
        if partner:
            flags.update(('sh_consult70_read','sh_consult70_'+partner))
        def applies(row):
            k,v,where = row
            if k=='factor':
                return True
            if k in ('OR','NOR','NOT','AND'):
                return all(map(applies,v)) if k=='AND' else any(map(applies,v))==(k=='OR')
            if k=='has_country_flag':
                return v in flags
            if k=='sh_cover':
                return cover==(v=='yes')
            if k in ('has_intel','has_stale_intel'):
                need(named(v,'who')=='from' and named(v,'intel')=='relative_fleet',str(where))
                return reading=='stale' if k=='has_stale_intel' else reading!='absent'
            if k=='relative_power':
                need(named(v,'who')=='from' and named(v,'category')=='fleet' and
                     named(v,'value')=='equivalent',str(where))
                test, = [term for term in v if term[0]=='value']
                return reading=={'<':'weaker','>=':'equal'}[test.operator]
            if k=='from':
                return holds(v,{'sh_pressure':'yes'})
            if k=='sh_probe62_mandate':
                return named(v,'PEER')=='from'
            if k=='is_difficulty':
                return {'>':5>int(v),'<':5<int(v)}[row.operator]
            if k in ('has_resource','resource_income_compare','resource_income_to_expenditure_balance_ratio'):
                metric,threshold = v
                amount = {('type','energy'):1500,('type','influence'):200,('type','consumer_goods'):1000,
                          ('resource','consumer_goods'):2,('resource','alloys'):10,
                          ('resource','energy'):10}[metric[:2]]
                return {'>':amount>int(threshold[1]),'<':amount<int(threshold[1])}[threshold.operator]
            if k in ('sh_hurt28_hard_line','sh_fog45_doubt','has_valid_civic'):
                return False
            if k.startswith(('is_','sh_','has_ai_')) and v in ('yes','no'):
                return v==('yes' if k in ('sh_industry_room','sh_probe_link','sh_policy_room','sh_probe_option') else 'no')
            raise ValueError(f'Review {k} at {where}')

        def weight(rule, base, action):
            branch = named(named(e[rule],'random_list'),str(base))
            need(any(k==action for k,_,_ in branch), 'Changed action '+rule)
            result = D(base)
            for k,v,_ in branch:
                if k=='modifier' and all(map(applies,v)):
                    result *= D(named(v,'factor'))
            return result
        draws = (weight('sh_inquest28_decide',45,'sh_begin_inquiry'),
                 weight('sh_hedge28_choice',40,'sh_note_prior_choice'),
                 weight('sh_arm43_prepare',45,'sh_arm43_commit'))
        # Same sponsor. A historic defeat in another theatre cannot be
        # substituted for a loss to D, even with a current comparison.
        flags.update(('sh_outmatched@from','sh_defend@from','sh_defend','sh_lost_to@'+loss))
        policy = all(all(map(applies,body)) for body in
                     (named(review,'limit'),named(worse,'limit'),named(request,'limit'),t['sh_probe_conversion']))
        return (*draws,policy)

    # A regional notice must not affect another frontier, even when valid.
    cases = [(0,{},True),(149,{},True),(150,{},False),(719,{},False),(720,{},False),
             (149,dict(second=True),True),(150,dict(second=True),False),
             (70,dict(second=True,split=True),False)]
    cases += [(45,{k:True},False) for k in ('withdrawn','gap','stale','late','unrelated','revoked','silent','blind')]
    for day,params,expected in cases:
        cover = national(day,**params)
        result = decisions(cover)
        need(result==(45,40,45,True), f'Cross-front change at day {day} {params}: {result}')
        need(cover==expected, f'Wrong national coverage at day {day} {params}')
        need(not decisions(cover,loss='other')[-1], 'Another loss authorized a policy change')
        for reading in ('absent','stale','unknown','equal'):
            need(not decisions(cover,reading=reading)[-1], f'{reading} authorized conversion')
        for report,score in [('weaker','60.75'),('parity','24.75')]:
            need(decisions(cover,partner=report)[0]==D(score),'Lost named consultation '+report)
    need(any(named(named(v,'limit',[]),'sh_probe_conversion')=='yes' and named(v,'sh_shift_industry')=='yes'
             for v in descendants(e['sh_probe_invest'],'if')), 'No path to industrial review')
    print(f'PASS: {len(cases)} warning scenarios, inquiry 45, precaution 40, readiness 45, '
          'matching loss required. Named reports 60.75 / 24.75.')


if __name__ == '__main__':
    check(DEFAULT)
    for folder in sys.argv[1:]:
        check(Path(folder))
