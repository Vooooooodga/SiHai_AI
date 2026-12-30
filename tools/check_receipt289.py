"""Replay the generated paid partner/legacy receipt before and after a handover.

python3 -IB tools/check_receipt289.py PLAYER [OBSERVER] --before OLD_PLAYER
Tests the terminal handoff and next-day gate. A review does not mean new intel.
"""
from argparse import ArgumentParser
from itertools import product
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
from check_engine_scopes import statements, named
from prepare_dpe46 import need

PEER = 'root.spynetwork.target'
DEFER = 'sh79_defer@' + PEER
QUESTIONS = {'fleet': ('sh92_gap', 'relative_fleet', 'sihaioperation92.2'),
             'treaties': ('sh103_terms', 'diplomatic_pacts', 'sihaioperation92.3')}
FILE = 'sihai_covert78.txt'


def replay(mod):
    triggers = {k:v for k,v,_ in statements(mod/'common/scripted_triggers', FILE)}
    events = {named(v, 'id'):named(v,'immediate') for k,v,_ in statements(mod/'events', FILE)
              if k == 'espionage_operation_event'}
    delayed = {named(v,'id'):v for k,v,_ in statements(mod/'events','sihai_operation92.txt')
               if k=='country_event'}
    finish = named(events['sihaicovert.3'], 'if')
    matched, = [b for k,b,_ in finish if k=='if' and
                named(named(named(b,'limit'),'OR'),'has_espionage_operation_flag')=='sh86_matched']
    cancel, = [b for k,b,_ in events['sihaicovert.4'] if k=='if' and
               named(named(b,'limit'),'has_espionage_operation_flag')=='sh79_observed']
    opening = (mod/'events/sihai_operation92.txt').read_text()
    for key in ('sh268_actor@root.owner','sh268_target@'+PEER,'sh268_player'):
        need(key in opening, 'Missing creation stamp '+key)
    need(finish.index(next(x for x in finish if x[1] is matched)) <
         next(i for i,(k,b,_) in enumerate(finish) if k=='if' and
              named(b,'remove_espionage_operation_flag')=='sh268_actor@root.owner'),
         'Owner receipt consumed too early')

    def run(question, human, *, changed=False, missing='', contact=True, link=True,
            war=False, fresh='', busy='', legacy=False, written=True, next_human=None):
        op = {'sh92_checked', 'sh86_matched' if legacy else 'sh79_observed',
              'sh268_actor@root.owner','sh268_target@'+PEER}
        if written:
            op.add(QUESTIONS[question][0]+'@'+PEER)
        if human:
            op.add('sh268_player')
        op.discard(missing)
        flags = {busy: 37} if busy else {}
        sent = []
        stamp = ''

        def test(row, scope):
            k,v,where = row
            if k in ('AND','OR','NOR','NOT'):
                results = (test(t,scope) for t in v)
                return all(results) if k=='AND' else any(results)==(k=='OR')
            if scope=='op':
                if k=='sh86_link':
                    return link==(v=='yes')
                if k=='has_espionage_type':
                    return v=='operation_gather_information'
                if k=='has_espionage_operation_flag':
                    return v in op
                if k in ('owner','spynetwork.target'):
                    need(link, 'Invalid dereference')
                    return all(test(t,k) for t in v)
                if k=='sh289_same':
                    return all(test(t,'op') for t in triggers[k])==(v=='yes')
            if scope=='owner':
                if k=='has_country_flag':
                    return v in flags
                if k=='is_at_war':
                    return war==(v=='yes')
                if k in ('sh_observer28_pair','sh_trend_fresh'):
                    need(named(v,'PEER')==PEER, 'Different peer')
                    return contact if k=='sh_observer28_pair' else named(v,'INTEL')==fresh
            if scope=='spynetwork.target' and k in ('sh_player28','sh_active'):
                return (human!=changed)==(k=='sh_player28')
            if scope=='review':
                if k=='sh130_same':
                    need(named(v,'PEER')=='from' and named(v,'HUMAN')==stamp,'Wrong handoff')
                    return all(test(t,scope) for t in triggers[k])
                if k in ('exists','has_communications'):
                    return v=='from'
                if k=='sh_028_active':
                    return v=='yes'
                if k in ('from','$PEER$'):
                    return all(test(t,'from') for t in v)
                if k=='sh_observer28_pair':
                    return named(v,'PEER')=='$PEER$' and contact
                if k=='has_country_flag':
                    need(v=='$HUMAN$@$PEER$','Wrong handoff marker')
                    return flags.get(stamp+'@'+PEER,0)>1
            if scope=='from':
                if k=='is_country_type':
                    return v=='default'
                if k in ('sh_028_active','sh_active','sh_player28'):
                    return next_human==(k=='sh_player28')
            raise ValueError('Review receipt test '+str(where))

        def apply(body, scope='op'):
            taken = False
            for k,v,where in body:
                if k in ('limit','log'):
                    continue
                if k in ('if','else_if'):
                    if k=='if':
                        taken = False
                    if not taken and all(test(t,scope) for t in named(v,'limit')):
                        apply(v,scope)
                        taken = True
                elif k in ('owner','spynetwork.target'):
                    need(scope=='op' and link,'Lost operation')
                    apply(v,k)
                elif k=='remove_espionage_operation_flag' and scope=='op':
                    op.discard(v)
                elif k=='country_event' and scope=='owner':
                    need(named(v,'days')=='1' and named(named(v,'scopes'),'from')==PEER,'Wrong receipt')
                    sent.append(named(v,'id'))
                elif k=='remove_country_flag' and scope=='owner':
                    flags.pop(v,None)
                elif k=='set_timed_country_flag' and scope=='owner':
                    flags[named(v,'flag')] = int(named(v,'days'))
                else:
                    raise ValueError('Review receipt effect '+str(where))

        saved = op.copy()
        if all(test(t,'op') for t in named(matched,'limit')):
            apply(matched)
        if next_human is not None:
            need(len(sent)==1,'Expected one delayed inquiry')
            stamp = 'sh289_human'
            return all(test(t,'review') for t in named(delayed[sent[0]],'trigger'))
        if 'sh289_human@'+PEER in flags:
            need(human and sent and flags.pop('sh289_human@'+PEER)==2,'Wrong authority marker')
        need(flags==({busy:37} if busy else {}),'Changed an existing rest on finish')
        op = saved
        if all(test(t,'op') for t in named(cancel,'limit')):
            apply(cancel)
        return sent, flags
    return run


def check(mod, old):
    run = replay(mod)
    for (topic,(_,intel,event)), human in product(QUESTIONS.items(), (False,True)):
        def both(**kw):
            return run(topic,human,**kw)
        ok = ([event],{DEFER:900})
        need(both()==ok, 'Lost unresolved receipt')
        need(both(next_human=human)==(topic=='fleet' or not human),'Changed same-controller eligibility')
        need(both(next_human=not human)==(old and (topic=='fleet' or human)),
             'Next-day controller inherited a prior question')
        need(both(link=False)==([],{}), 'Lost network')
        for invalid in (dict(changed=True),dict(contact=False),dict(missing='sh268_actor@root.owner'),
                        dict(missing='sh268_target@'+PEER)):
            need(both(**invalid)==(ok if old else ([],{})), 'Stale receipt '+repr(invalid))
        need(both(written=False)==([],{DEFER:900} if old else {}),'Missing topic')
        for opt in (dict(fresh=intel),dict(war=True)):
            need(both(**opt)==(ok if old else ([event],{})), 'Unnecessary pause '+repr(opt))
        for key in (DEFER, 'sh_empty@'+PEER, 'sh_cancel@'+PEER, 'sh130_pause_'+topic+'@'+PEER):
            expected = {key:37}
            if old:
                expected[DEFER] = 900
            need(both(busy=key)==([event],expected), 'Cooldown refreshed '+key)
        for other in QUESTIONS.values():
            if intel!=other[1]:
                need(both(fresh=other[1])==ok,'Unrelated report')
        if topic=='fleet':
            need(both(legacy=True)==([event],{}),'Lost legacy review')
    print('Prior' if old else 'Updated', mod, 'changed controller finish/cancel',
          run('fleet',False,changed=True), 'existing pause on cancel',run('fleet',False,busy=DEFER)[1])


if __name__=='__main__':
    parser=ArgumentParser(description=__doc__)
    parser.add_argument('mods',type=Path,nargs='+')
    parser.add_argument('--before',type=Path)
    args=parser.parse_args()
    if args.before:
        check(args.before,True)
    for mod in args.mods:
        check(mod,False)
