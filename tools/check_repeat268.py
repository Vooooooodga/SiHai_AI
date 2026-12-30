"""Check the paid gather memory against generated Clausewitz scripts and an optional game.log.

python3 -IB tools/check_repeat268.py PLAYER [OBSERVER] [--before OLD_PLAYER] [--log GAME.LOG]
The replay holds unrelated preferences constant. A finish is not proof of discovery.
"""
from argparse import ArgumentParser
from collections import Counter, defaultdict
from itertools import product
from pathlib import Path
import re
import sys

sys.path.insert(0,str(Path(__file__).resolve().parent))
from check_engine_scopes import statements, named
from prepare_dpe46 import need
from evidence_inquiry import report


def check(mod, baseline=False):
    gates={k:v for k,v,_ in statements(mod/'common/scripted_triggers','sihai_partner79.txt')}
    menus={k:named(v,'weight') for k,v,_ in statements(mod/'common/ai_espionage/operations','sihai_gather106.txt')
           if k in ('sh106_gather','sh_special_probe')}
    need(len(menus)==2,'Missing gather policy')
    retained='sh268_repeat' in gates
    standing=False
    need(baseline or retained,'Missing report memory')
    special=any(named(v,'sh268_repeat') for k,v,_ in menus['sh_special_probe'] if k=='modifier')
    need((baseline or special) and (not special or retained),'Review special repeat menu')

    def event(filename,ident):
        body,=[v for k,v,_ in statements(mod/'events',filename+'.txt')
               if k=='espionage_operation_event' and named(v,'id')==ident]
        return named(named(body,'immediate'),'if')

    if retained:
        start=event('sihai_operation92','sihaioperation92.1')
        end=event('sihai_covert78','sihaicovert.3')
        opening,=[arm for k,b,_ in start if k=='if' and
                  named(named(b,'limit'),'has_espionage_type')=='operation_gather_information'
                  for j,arm,_ in b if j=='if' and named(arm,'set_espionage_operation_flag')=='sh268_target@root.spynetwork.target']
        key=named(opening,'set_timed_espionage_operation_flag')
        need(named(key,'flag')=='sh268_actor@root.owner' and named(key,'days')=='1800'
             and named(opening,'set_espionage_operation_flag')=='sh268_target@root.spynetwork.target'
             and named(named(opening,'if'),'set_espionage_operation_flag')=='sh268_player',
             'Lost actor, peer or controller')
        close,=[b for k,b,_ in end if k=='if' and named(b,'remove_espionage_operation_flag')=='sh268_actor@root.owner']
        raw=(mod/'events/sihai_covert78.txt').read_text()
        standing='sh285_claim' in raw
        need(not baseline or not standing,'Baseline already has the standing-dispute rule')
        for signal in ('claim','rival'):
            key='sh285_'+signal
            need(raw.count('flag = '+key+' days = 30')==int(standing)
                 and raw.count('remove_spynetwork_flag = '+key)==int(standing)
                 and (mod/'common/scripted_triggers/sihai_partner79.txt').read_text().count(
                     'has_spynetwork_flag = '+key)==int(standing),'Broken snapshot '+signal)
        need(raw.count('set_timed_spynetwork_flag = { flag = sh268_')==2 and
             raw.count('remove_espionage_operation_flag = sh268_actor@')==1,
             'Extra memory source or consumer')
    if (mod/'events/sihai_views123.txt').exists():
        view=(mod/'events/sihai_views123.txt').read_text()
        need(view.count('root = { is_neighbor_of = prev }')==2 and 'is_neighbor_of = root' not in view,
             'Annual census must use the observing country as the source')
    # Same two reports at finish and at score time are independently variable.
    def replay(close_info='ft', live_info='ft', age=1, controller='ai', at_read=None,
               context=False, missing='', later=None, actor=True, peer=True, operation='operation_gather_information',
               policy='sh106_gather', prior=None, same_network=True, gate=None, level=5, auto=True):
        flags={'sh268_actor@root.owner'} if actor else set()
        if peer:
            flags.add('sh268_target@root.spynetwork.target')
        if controller=='player':
            flags.add('sh268_player')
        memory=dict(prior or {})
        def signals(value):
            return {value} if isinstance(value,str) else set(value)
        initial_stop=signals(missing)
        end_stop=initial_stop if later is None else signals(later)
        closing=True

        def test(row):
            k,v,_=row
            missing=initial_stop if closing else end_stop
            if k in ('NOT','NOR','OR'):
                return any(map(test,v))==(k=='OR')
            if k=='NAND':
                return not all(map(test,v))
            if k=='is_ai':
                return auto==(v=='yes')
            if k=='is_difficulty':
                need(row.operator=='>','Review repeat tier')
                return level>int(v)
            if k=='timed_flag_days_left':
                need(not closing and v[-1].operator=='>' and named(v,'flag') in memory, 'Undated network')
                return memory[named(v,'flag')]-age > int(named(v,'value'))
            if k=='custom_tooltip':
                return all(test(t) for t in v if t[0]!='fail_text')
            if k in ('AND','owner','target','root'):
                return all(map(test,v))
            if k=='has_espionage_type':
                return operation==v
            if k=='has_espionage_operation_flag':
                return v in flags
            if k=='has_spynetwork_flag':
                return (0 if closing else age)<memory.get(v,0) or v in missing
            if k=='has_country_flag':
                return v in missing
            if k=='exists':
                return v not in missing
            if k=='sh_trend_fresh':
                need(named(v,'PEER')=='prev.target','Foreign information')
                return {'relative_fleet':'f','diplomatic_pacts':'t'}[named(v,'INTEL')] in (close_info if closing else live_info)
            if k in ('sh114_current','sh268_repeat'):
                return all(map(test,gates[k]))==(v=='yes')
            if k=='sh_observer28_pair':
                return 'contact' not in missing
            if k=='sh114_context':
                return context
            if k in ('sh_active','sh_player28'):
                return (controller if closing else at_read or controller)==('ai' if k=='sh_active' else 'player')
            if k=='log':
                return False
            if k in ('is_running_espionage_operation','is_at_war','sh166_verify','sh_joint_alert',
                     'has_rival','has_claim','sh_attribution'):
                need(k not in ('has_claim','has_rival') or v=='prev.target','Changed relation scope')
                return (k in missing)==(v!='no')
            need(k in ('always','sh_probe28_station','sh_028_active','sh86_link'),'Unexpected term '+k)
            return k not in missing

        def effects(body):
            taken=False
            for k,v,_ in body:
                if k in ('limit','log'):
                    continue
                if k in ('if','else_if','else'):
                    if k=='if':
                        taken=False
                    if not taken and (k=='else' or all(map(test,named(v,'limit')))):
                        taken=True
                        effects(v)
                elif k=='remove_spynetwork_flag':
                    memory.pop(v,None)
                elif k=='set_timed_spynetwork_flag':
                    memory[named(v,'flag')]=int(named(v,'days'))
                else:
                    raise AssertionError('Unknown network effect '+k)

        if retained and all(map(test,named(close,'limit'))):
            b=named(close,'spynetwork')
            expected={'sh268_ai','sh268_player'}
            if standing:
                expected.update(('sh285_claim','sh285_rival'))
            need({v for k,v,_ in b if k=='remove_spynetwork_flag'}==expected,
                 'Old network memory not invalidated')
            effects(b)
        closing=False
        if not same_network:
            memory.clear()
        if gate is not None:
            return all(map(test,gate))
        menu=menus[policy]
        value=float(named(menu,'base'))
        for k,v,_ in menu:
            if k=='modifier' and (named(v,'sh114_current') or named(v,'sh268_repeat')):
                if all(test(r) for r in v if r[0]!='factor'):
                    value*=float(named(v,'factor'))
        return value

    count=0
    for initial,live,kind,near,age in product(('','f','t','ft'),('','f','t','ft'),('ai','player'),
                                            (False,True),(0,89,90,91)):
        normal=5 if near and live=='ft' else 10
        want=2.5 if retained and initial==live=='ft' and age<90 else normal
        need(replay(initial,live,age,kind,context=near)==want,'Memory stacking, stale report or incorrect lifetime')
        expected_special=2.5 if special and initial==live=='ft' and age<90 else 10
        need(replay(initial,live,age,kind,context=near,policy='sh_special_probe')==expected_special,
             'Special gather cooldown must not inherit ordinary local preferences')
        count+=1
    if not baseline or special:
        for stop in ('contact','target','sh78_nominated','sh78_window','sh79_partner','sh_defend',
                     'sh_joint_alert','sh_probe28_station','sh86_link','is_running_espionage_operation',
                     'is_at_war','sh166_verify','has_claim','has_rival','sh_attribution',
                     'sh_incoming_claim@prev.target','sh_watch79@prev.target','sh_028_active'):
            for policy in menus:
                expected=2.5 if standing and stop in ('has_claim','has_rival') else 10
                need(replay(missing=stop,policy=policy)==expected,'Wrong repeat score with '+stop)
                if stop!='sh86_link':
                    need(replay(later=stop,policy=policy)==10,'Did not restore weight after '+stop)
        for case in (dict(actor=False),dict(peer=False),dict(operation='operation_steal_technology'),
                     dict(at_read='player'),dict(controller='player',at_read='ai')):
            need(all(replay(**case,policy=k)==10 for k in menus),'Changed identity should not inherit memory')
    print('Before' if baseline else 'Updated',count,'replays per menu. Same reports, ordinary outside / inside local context, special:',
          replay(),replay(context=True),replay(policy='sh_special_probe'))
    return replay


def history(rows):
    """Join only unique probe phases and their same-day, same-direction views."""
    phases=Counter()
    views=defaultdict(lambda:defaultdict(list))
    events=[]
    for day,line in rows:
        op=re.fullmatch(r'SIHAI122 OP (created|finished)_(\w+) (.+ / .+)',line)
        if op:
            stage,kind,pair=op.groups()
            phases[day,stage,pair]+=1
            if kind=='probe':
                events.append((day,stage,pair))
        view=re.fullmatch(r'SIHAI122 VIEW (created|finished)_(relative_fleet|diplomatic_pacts)_(\w+) (.+ / .+)',line)
        if view:
            stage,topic,state,pair=view.groups()
            views[day,stage,pair][topic].append(state)
    last={}
    totals=Counter()
    gaps=[]
    for day,stage,pair in events:
        able=(phases[day,stage,pair]==1 and pair.count(' / ')==1 and
              all(views[day,stage,pair][t]==['fresh'] for t in ('relative_fleet','diplomatic_pacts')))
        totals[stage]+=1
        if able:
            totals[stage+'_fresh']+=1
        if stage=='finished':
            last[pair]=day if able else None
        else:
            # Use a finish at most once and respect file order within a day.
            previous=last.pop(pair,None)
            if able and previous is not None:
                gaps.append(day-previous)
    return dict(totals),sorted(gaps)


def test_report():
    rows=[(1,'SIHAI117 BID operation A / B'),(1,'SIHAI257 OPEN ordinary A / B'),
          (2,'SIHAI268 READ budget B / A'),(3,'SIHAI268 READ budget A / B'),
          (3,'SIHAI268 READ budget A / B'),(5,'SIHAI92 CREATE probe A / B'),
          (5,'SIHAI268 READ budget A / B'),(6,'SIHAI268 READ repeat A / B'),
          (6,'SIHAI268 READ repeat A / B'),(241,'SIHAI268 READ budget A / B')]
    summary='\n'.join(report(rows,240))
    need('预算读到提名 1 天' in summary and '读到重复降权 1 天' in summary,'Read attribution or deduplication')
    def snapshot(stage,pair):
        return [(1,'SIHAI122 OP '+stage+'_probe '+pair)]+[
            (1,'SIHAI122 VIEW '+stage+'_'+key+'_fresh '+pair)
            for key in ('relative_fleet','diplomatic_pacts')]
    finish=snapshot('finished','A / B')
    create=snapshot('created','A / B')
    need(history(finish+create)[1]==[0] and not history(create+finish)[1]
         and not history(finish+create+[create[1]])[1]
         and not history(finish+snapshot('created','B / A'))[1],'Ambiguous historical match')


if __name__=='__main__':
    p=ArgumentParser(description=__doc__)
    p.add_argument('profiles',nargs='+',type=Path)
    p.add_argument('--before',type=Path)
    p.add_argument('--log',type=Path)
    args=p.parse_args()
    test_report()
    if args.before:
        check(args.before,True)
    for profile in args.profiles:
        check(profile)
    if args.log:
        from review_decisions import read_campaign
        _,rows,_=read_campaign(args.log,require_new_trial=True)
        print('Historical name pairs, not operation identities:',history(rows))
