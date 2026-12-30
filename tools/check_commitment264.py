"""python3 -IB tools/check_commitment264.py [MOD] [isolated/game.log]

Replay a verified post acquired while its first vote was pending. The
counterfactual removes only the new consumption of the wait, not a guard.
"""
from collections import Counter, defaultdict
from pathlib import Path
import re
import sys

sys.path.insert(0,str(Path(__file__).resolve().parent))
from check_colony_weight import holds, outposts
from check_engine_scopes import named, statements
from prepare_dpe46 import need


def check(mod):
    outposts(mod)  # includes day-zero identity and the next-day callback transfer
    def event(file,num):
        item, = [v for k,v,_ in statements(mod/'events',file+'.txt') if k.endswith('_event')
                 and named(v,'id')==f'sihaiwater.{num}']
        return named(item,'immediate')
    def containing(rows,action,value):
        for key,body,_ in rows:
            if isinstance(body,list):
                if (key in ('if','else_if') and
                        any(k==action and v==value for k,v,_ in body)):
                    yield body
                yield from containing(body,action,value)
    wait = 'sh_input74_wait'
    review = event('sihai_settlement',244)
    *guards,completed,cleanup = review
    need((completed[0],cleanup[0])==('else','if'),'Review the follow-up callback branches')
    success = completed[1]
    chart = named(success,'if')
    built = named(chart,'if')
    consumed, = containing(review,'remove_country_flag',wait)
    need(named(built,'if')==consumed and [k for k,_,_ in consumed]==['limit','remove_country_flag','log']
         and named(named(consumed,'limit'),'has_country_flag')==wait,
         'Release must be inside the existing BUILT path, without a new vote or deadline')
    cleared, = containing(chart,'sh232_clear','yes')
    need(named(cleared,'remove_country_flag')=='sh_chart28_route','Review route cleanup')
    expired, = containing(event('sihai',6),'remove_country_flag',wait)
    effects = dict((k,v) for k,v,_ in statements(mod/'common/scripted_effects','sihai_plan.txt'))
    retry, = containing(effects['sh_input148_resume'],'remove_country_flag',wait)
    need(named(named(named(retry,'if'),'country_event'),'id')=='sihaiwater.554','Review first-vote dispatch')
    ticket, = [v for k,v,_ in statements(mod/'common/scripted_triggers','sihai_survey.txt') if k=='sh232_ticket']
    mandate, = [v for k,v,_ in statements(mod/'common/scripted_triggers','sihai_plan.txt') if k=='sh_input74_mandate']
    reconsider, = [v for k,v,_ in statements(mod/'common/scripted_effects','sihai_survey.txt')
                   if k=='sh_chart28_reconsider']
    need(named(event('sihai_context',20),'sh_chart28_reconsider')=='yes','Review annual survey handoff')
    target = 'event_target:sh232_site@this'
    flags = {wait,'sh232_selected','sh_advice39_edge','sh_site63_guide_post','sh_aim31_edge',
             'sh_trace44_live','sh_chart28_lead','sh_chart28_route','sh_stage48_execute','sh_input74_ruler@ruler',
             'sh_course48_term','sh_consult39_rest','sh_adopt65_independent'}
    ship = dict(has_ship_flag=set(),is_owned_by='root',exists={'solar_system'},solar_system=dict(is_same_value='from'))
    base = dict(exists={'ship'},is_controlled_by='root',ship=ship)
    site = dict(is_owned_by='root',exists={'starbase'},starbase=base,is_in_sensor_range_of_country='root',
                is_surveyed=dict(who='root',status='yes'),has_star_flag={'sh_chart28_mine@root','sh244_selected@root'})

    def replay(*,old=False,change='',at=site,active=flags,renew=False,**patch):
        state = dict(has_country_flag=set(active),has_global_flag={'sh_runtime40_ready'},exists={target,'from','ruler'},
                     sh_028_active='yes',is_nomadic='no',is_at_war='no',is_difficulty=5,country_uses_bio_ships='no',
                     sh_adopt65_changed='no',sh_direction41_single='yes',sh_bill_ready='yes',sh194_naval_first='no',
                     is_subject='no',sh_project_safe='yes',sh_chart28_witness='yes',
                     timed_flag_days_left={'sh_chart28_lead':300,'sh_course48_term':200,'sh_consult39_rest':180},
                     **{target:dict(is_same_value='from'),'from':at})
        state.update(patch)
        ids = {f'sh{family}_{suffix}':v for family in ('232','_trace44') for suffix,v in zip('abcd',(343,944,109,716))}
        if change:
            ids['sh232_'+change]+=1
        def member(row):
            key,val,_ = row
            if key=='is_variable_set':
                return val in ids
            if key=='check_variable':
                return ids[named(val,'which')]==ids[named(val,'value')]
            return holds([row],state)
        state['sh232_ticket'] = 'yes' if all(map(member,ticket)) else 'no'
        def eligible(branch):
            return holds(named(branch,'limit'),state)
        failed = any(eligible(b) for _,b,_ in guards)
        if not failed and eligible(chart):
            if eligible(built) and not old and eligible(consumed):
                state['has_country_flag'].remove(named(consumed,'remove_country_flag'))
            if eligible(cleared):
                state['has_country_flag'].remove('sh_chart28_route')
        # Supply a different, still-valid adjacent survey during the annual
        # review. It can reopen the route but cannot restore this ticket.
        if renew:
            opening = named(reconsider,'if')
            if eligible(opening):
                state['has_country_flag'].add(named(named(opening,'set_timed_country_flag'),'flag'))
        retained = wait in state['has_country_flag']
        close = eligible(expired)
        if close:
            state['has_country_flag'].discard(wait)
        # Supply a free vote and adequate stock at the next review. This
        # only tests dispatch of .554, never approval, spending or an order.
        state['sh_input74_mandate']='yes' if all(map(member,mandate)) else 'no'
        return retained,close,eligible(retry) and eligible(named(retry,'if'))

    need(replay(old=True)==(True,True,False) and replay()==(False,False,False),
         'A completed post can still expire as an unpaid request')
    need(replay(old=True,renew=True)==(True,False,True) and replay(renew=True)==(False,False,False),
         'Another survey can revive the completed ticket at first-vote review')
    need(replay(active=flags-{wait})==(False,False,False),'Wait invented for a paid or retired project')
    tests = [dict(change=s) for s in 'abcd'] + [
        {target:dict(is_same_value='other')},dict(exists={target}),dict(sh_028_active='no'),
        dict(is_at_war='yes'),dict(sh_direction41_single='no'),dict(sh_adopt65_changed='yes'),
        dict(active=flags-{'sh232_selected'}),dict(active=flags-{'sh_site63_guide_post'})]
    tests += [dict(at=dict(site,**x)) for x in (
        dict(exists=set()),dict(is_owned_by='other'),dict(starbase=dict(base,is_controlled_by='other')),
        dict(starbase=dict(base,exists=set())),dict(has_star_flag={'sh_chart28_mine@root'}),
        dict(has_star_flag={'sh244_selected@root'}),dict(is_surveyed=dict(who='root',status='no')))]
    tests += [dict(at=dict(site,starbase=dict(base,ship=dict(ship,**x)))) for x in (
        dict(is_owned_by='other'),dict(solar_system=dict(is_same_value='other')),
        dict(has_ship_flag={'sh_settle_post@root'}))]
    for case in tests:
        need(replay(**case)[0] and replay(**case)==replay(old=True,**case),'Unrelated receipt released a wait')
    print('Verified completion consumes only its own pending first vote.',len(tests),'negative controls unchanged.')


def check_reports():
    from review_decisions import plans
    key = '123 456 789 123'
    def item(name,day=0,site=''):
        return (day,'SIHAI'+name+' '+key+(' / '+site if site else ''))
    country = 'A / X'
    opened = [item('71 PROPOSAL'),item('39 ADVICE edge'),item('44 PROJECT post'),
              item('232 SELECT',0,country),item('44 STEP annual'),item('44 STEP input_wait')]
    built = item('230 BUILT',279,country)
    release = item('264 POST fulfilled',279,country)
    done = (279,'SIHAI239 POST '+country)
    label = '同一前哨已建成，结清等待'
    def result(data):
        return ' '.join(plans(data+[(500,'SIHAI END')],{}))
    positive = opened+[built,release,done]
    need(label in result(positive) and '满期未见提交' not in result(positive),'Lost station closure')
    need('满期未见提交' in result(opened+[built,done]),'A historical build cannot prove the wait cleared')
    for wrong in [opened+[built,done,release],opened+[built,release],opened+[release,done],
                  opened+[built,release,release,done],positive+[done],positive+[built],
                  positive+[opened[3]],positive+[item('230 POST close expired',297)],
                  opened+[(280,msg) for day,msg in [built,release,done]],
                  opened+[built,item('264 POST fulfilled',279,'A / Y'),done],
                  opened+[(d,s.replace(key,'987 654 321 789')) for d,s in [built,release,done]],
                  [(d,s.replace(country,'B / X')) for d,s in opened]+[built,release,done],
                  opened+[item('44 STEP withdrawn',1),built,release,done],
                  positive+[item('44 STEP input_ready',279)],
                  [(d,s.replace(country,'Unknown Empire / X')) for d,s in positive]]:
        need(label not in result(wrong),'Unconfirmed receipt accepted')
    print('Plan report rejects missing, stale, conflicting and cross-ticket completion evidence.')


def history(log):
    from review_decisions import read_campaign
    from evidence_borders import _TICKET
    _,rows,_ = read_campaign(log,require_new_trial=True)
    watch = re.compile(r'SIHAI(71 PROPOSAL|232 SELECT|44 STEP input_wait|230 BUILT|230 POST close expired|264 POST fulfilled) '
                       +_TICKET+r'(?: / (.+?) / (.+))?')
    votes = defaultdict(lambda:defaultdict(list))
    receipts = Counter((day,text) for day,text in rows if text.startswith('SIHAI239 POST '))
    for i,(day,line) in enumerate(rows):
        if match:=watch.fullmatch(line):
            votes[match[2]][match[1]].append((i,day,match[3],match[4]))
    late,early,closed = [],[],0
    for key,v in votes.items():
        if len(v['230 BUILT'])!=1 or len(v['71 PROPOSAL'])!=1 or len(v['232 SELECT'])!=1 or len(v['44 STEP input_wait'])!=1:
            continue
        i,day,who,site = v['230 BUILT'][0]
        selected,_,country,star = v['232 SELECT'][0]
        pending,start,_,_ = v['44 STEP input_wait'][0]
        if not (v['71 PROPOSAL'][0][0]<selected<pending<i and day-start<280 and (who,site)==(country,star)
                and receipts[day,f'SIHAI239 POST {who} / {site}']==1):
            continue
        if v['264 POST fulfilled']==[(i+1,day,who,site)]:
            closed+=1
            need(not v['230 POST close expired'],'Fulfilled and expired on the same ticket '+key)
        elif len(v['230 POST close expired'])==1:
            end,when,_,_ = v['230 POST close expired'][0]
            if pending<end and when-start<280:
                (early if end<i else late).append(when-day)
    print('Single-ticket wait and completion, expiry day relative to build. Before',early,'after',late,
          'immediate settlements',closed,'No proof of spending or duplicate orders.')


if __name__=='__main__':
    check(Path(sys.argv[1]) if len(sys.argv)>1 else Path(__file__).resolve().parents[1]/'mod/sihai')
    check_reports()
    if len(sys.argv)>2:
        history(Path(sys.argv[2]))
