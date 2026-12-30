"""Read back the gather cooldown once, at the end of a paid investigation.

Call instrument(mod) only on an already staged observer. No extra pulses,
scheduled events, network scans or changes to operation scores.
"""
import re
from textwrap import indent

if __package__:
    from .prepare_dpe46 import block, compact, event_header, masked, need, read
else:
    from prepare_dpe46 import block, compact, event_header, masked, need, read


EVENT='events/sihai_covert78.txt'
PAIR='sh_observer28_pair = { PEER = prev.target }'
STAMP=('has_espionage_operation_flag = sh268_actor@root.owner',
       'has_espionage_operation_flag = sh268_target@root.spynetwork.target')
REPORTS=(('fleet_gap','sh_trend_fresh = { PEER = prev.target INTEL = relative_fleet }'),
         ('terms_gap','sh_trend_fresh = { PEER = prev.target INTEL = diplomatic_pacts }'))
DISPUTES=(('rival','has_rival = prev.target'),('claim','has_claim = prev.target'),
          ('incoming','has_country_flag = sh_incoming_claim@prev.target'),
          ('watch','has_country_flag = sh_watch79@prev.target'),
          ('attribution','sh_attribution = { PEER = prev.target }'))
PLAYER='root = { has_espionage_operation_flag = sh268_player } target = { sh_player28 = yes }'
AI='root = { NOT = { has_espionage_operation_flag = sh268_player } } target = { sh_active = yes }'
CONTROLLER='OR = { AND = { '+PLAYER+' } AND = { '+AI+' } }'
# The two standing relationships are context on a failed write. Only
# incoming claims, a watch and attribution veto the updated snapshot.
LIVE=('owner = { is_at_war = no '+PAIR+' '+' '.join(test for _,test in REPORTS)
      +' NOR = { '+' '.join(test for _,test in DISPUTES[2:])+' } }')
WRITER=("""
    if = {
        limit = { has_espionage_type = operation_gather_information sh86_link = yes
                  """+' '.join(STAMP)+""" }
        remove_espionage_operation_flag = sh268_actor@root.owner
        spynetwork = {
            remove_spynetwork_flag = sh268_ai
            remove_spynetwork_flag = sh268_player
            remove_spynetwork_flag = sh285_claim
            remove_spynetwork_flag = sh285_rival
            if = {
                limit = { """+LIVE+""" }
                if = {
                    limit = { """+PLAYER+""" }
                    set_timed_spynetwork_flag = { flag = sh268_player days = 90 }
                }
                else_if = {
                    limit = { """+AI+""" }
                    set_timed_spynetwork_flag = { flag = sh268_ai days = 90 }
                }
                if = {
                    limit = { OR = { has_spynetwork_flag = sh268_ai has_spynetwork_flag = sh268_player } }
                    if = {
                        limit = { owner = { has_claim = prev.target } }
                        set_timed_spynetwork_flag = { flag = sh285_claim days = 30 }
                    }
                    if = {
                        limit = { owner = { has_rival = prev.target } }
                        set_timed_spynetwork_flag = { flag = sh285_rival days = 30 }
                    }
                }
            }
        }
    }
""")


def _log(kind):
    # This is event text, not a scripted_effect macro. The event expands
    # names once. As for SIHAI211 EXCLUDE, THIS is the actual spy network.
    return 'log = "SIHAI283 REPEAT '+kind+' [This.Owner.GetName] / [This.Target.GetName]"'


def _mark(kind,test):
    return 'if = { limit = { '+test+' } '+_log(kind)+' }'


def _missing():
    # The original writer consumes the actor stamp. Test before it runs,
    # after establishing that both countries and the network still exist.
    marks=[_log('unset')]
    for kind,test in zip(('actor_missing','target_missing'),STAMP):
        marks.append(_mark(kind,'root = { NOT = { '+test+' } }'))
    return ('if = {\n    limit = { has_espionage_type = operation_gather_information sh86_link = yes }\n'
            '    if = {\n        limit = { NOT = { AND = { '+' '.join(STAMP)+' } } }\n'
            '        spynetwork = {\n'+indent('\n'.join(marks),' '*12)+'\n        }\n    }\n}')


def _readback():
    # The original branch has cleared BOTH old flags. An observed flag here
    # must be a result of this completion. Observe all simultaneous blockers.
    failed=[_log('unset'),_mark('war','owner = { is_at_war = yes }'),
            _mark('pair','owner = { NOT = { '+PAIR+' } }')]
    for kind,term in REPORTS:
        failed.append(_mark(kind,'owner = { NOT = { '+term+' } }'))
    for kind,term in DISPUTES:
        failed.append(_mark(kind,'owner = { '+term+' }'))
    failed.append(_mark('controller','NOT = { '+CONTROLLER+' }'))
    failed.append(_mark('write_failed',LIVE+' '+CONTROLLER))
    return (_mark('ai','has_spynetwork_flag = sh268_ai')+'\nelse_'+
            _mark('player','has_spynetwork_flag = sh268_player')+
            '\nelse = {\n'+indent('\n'.join(failed),' '*4)+'\n}')


def instrument(mod):
    """Add two log-only fragments. Reject another pass, a player mod or drift."""
    path=mod/EVENT
    raw=read(mod,EVENT)
    need(not mod.is_symlink() and not path.parent.is_symlink()
         and path.stat().st_nlink==1 and path.read_bytes()==raw.encode('utf-8')
         and (mod/'events/sihai_observe131.txt').is_file()
         and 'SIHAI283 REPEAT ' not in raw,'Require a clean, private observer')
    gate=block(read(mod,'common/scripted_triggers/sihai_partner79.txt'),'sh114_current')
    expected=('sh114_current = { owner = { '+' '.join(test for _,test in REPORTS)
              +' NOR = { '+' '.join(test for _,test in DISPUTES)+' } } }')
    link=block(read(mod,'common/scripted_triggers/sihai_covert78.txt'),'sh86_link')
    need(compact(gate)==compact(expected) and compact(link)==compact(
         'sh86_link = { exists = owner exists = spynetwork exists = spynetwork.target '
         'spynetwork = { exists = owner owner = { is_same_value = root.owner } } }'),
         'Review report freshness, dispute checks or network identity')
    begin=event_header(raw,'espionage_operation','sihaicovert.3').start()
    end=event_header(raw,'espionage_operation','sihaicovert.4').start()
    finish=raw[begin:end]
    anchor='        if = {\n            limit = {\n                has_espionage_type = operation_gather_information\n                sh86_link = yes\n                '+STAMP[0]
    tail='            }\n        }\n        sh146_report = yes'
    need(finish.count(anchor)==finish.count(tail)==1 and
         finish.count('SIHAI122 OP finished_probe [Root.Owner.GetName] / [This.GetName]')==1,
         'Review isolated gather completion')
    start=finish.index(anchor)
    stop=finish.index(tail,start)
    need(compact(finish[start:stop]+' } }')==compact(WRITER),'Review the 90-day memory writer')
    pre=indent(_missing(),' '*8)+'\n'
    post=indent(_readback(),' '*16)+'\n'
    allowed=set(('if else_if else limit log AND OR NOR NOT owner spynetwork root target '
                 'has_espionage_type has_espionage_operation_flag has_spynetwork_flag '
                 'has_country_flag is_at_war has_claim has_rival sh86_link sh114_current '
                 'sh_observer28_pair sh_trend_fresh sh_attribution sh_active sh_player28 '
                 'PEER INTEL').split())
    need(set(re.findall(r'([\w.]+)\s*=',masked(pre+post)))<=allowed,
         'Read-only gather observer contains an unexpected instruction')
    changed=raw[:begin+start]+pre+finish[start:stop]+post+raw[begin+stop:]
    need(changed.replace(pre,'',1).replace(post,'',1)==raw
         and all(masked(p).count('{')==masked(p).count('}') for p in (pre,post)),
         'Unexpected change to the gather handler')
    path.write_bytes(changed.encode('utf-8'))

ACCESS_MARK = (' OR = { log = "SIHAI291 CHECK wait [This.Owner.GetName] / [This.Target.GetName]" always = yes }')


def access(mod):
    """Read a rejected repeat check and a same-network early start separately."""
    from prepare_operations92 import RECHECK
    ops='common/espionage_operation_types/operations.txt'
    events='events/sihai_operation92.txt'
    src,evt=read(mod,ops),read(mod,events)
    block91=block(block(src,'operation_gather_information'),'allow')
    if 'sh268_repeat' not in block91:
        return  # previous player profile
    need((mod/'events/sihai_observe131.txt').is_file() and not mod.is_symlink()
         and all((mod/path).stat().st_nlink==1 and (mod/path).read_bytes()==text.encode('utf-8')
                 and 'SIHAI291 ' not in text for path,text in ((ops,src),(events,evt)))
         and src.count(RECHECK)==block91.count(RECHECK)==1,'Require a private repeat check')
    marked=RECHECK.replace('sh268_repeat = yes','sh268_repeat = yes'+ACCESS_MARK)
    changed=src.replace(RECHECK,marked)
    # An operation can be checked while the network is idle and started later.
    # At the new receipt the network is already busy. Compare the same facts
    # except for this unavoidable change. Never reuse the network under ROOT.
    recent=RECHECK.partition('NAND = {')[2].partition('sh268_repeat = yes')[0]
    active=block(read(mod,'common/scripted_triggers/sihai_partner79.txt'),'sh268_repeat')
    need(active.count('is_running_espionage_operation = no')==1 and 'root' not in masked(active),
         'Review post-start repeat scopes')
    current=masked(active).split('{',1)[1].rsplit('}',1)[0].replace('is_running_espionage_operation = no','')
    entry='if = { limit = { has_espionage_type = operation_gather_information } spynetwork.target = { log = "SIHAI122 OP created_probe [Root.Owner.GetName] / [This.GetName]" } }'
    seen='[This.Owner.GetName] / [This.Target.GetName]'
    probe=('\nif = { limit = { has_espionage_type = operation_gather_information } spynetwork = { '
           'if = { limit = { '+' '.join(recent.split())+' } '
           'if = { limit = { '+' '.join(current.split())+' } log = "SIHAI291 START same '+seen+'" } '
           'else = { log = "SIHAI291 START changed '+seen+'" } } } }')
    need(evt.count(entry)==1 and probe.count('{')==probe.count('}')
         and changed.replace(ACCESS_MARK,'')==src and changed.count(ACCESS_MARK)==1,
         'Review early operation markers')
    (mod/ops).write_bytes(changed.encode('utf-8'))
    (mod/events).write_bytes(evt.replace(entry,entry+probe).encode('utf-8'))
