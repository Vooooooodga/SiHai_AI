"""Bind operation evidence at creation in the locally assembled collection."""
from pathlib import Path
import re

from prepare_dpe46 import need, read, masked, block
from prepare_owners80 import spans, PREFIX

FOLDER='common/espionage_operation_types/'
CALL='\n        espionage_operation_event = { id = sihaioperation92.1 }\n    '
EED='mod/local_2574175110/'
ADAPTER='mod/sihai_espionage/'
ACTIONS={
    'operations.txt':('gather_information','steal_technology','sabotage_starbase','industrial_sabotage'),
    'cco_infiltrate_fleet_command_operations.txt':('infiltrate_fleet_command_ai',),
    'cco_discredit_envoy_operations.txt':('discredit_envoy_ai',),
}


def prepare(game,entries,order):
    need('on_create = <effect>' in read(game,FOLDER+'example.txt') and
         order[-1]=='mod/sihai_local80.mod','Review operation creation contract')
    winners={}
    for descriptor in order:
        root=descriptor[:-4]+'/'
        for key in entries:
            if key.startswith(root+FOLDER) and key.endswith('.txt'):
                winners[key.split('/')[-1]]=key
    # Reject both duplicate IDs under different filenames and wrong precedence.
    wanted={'operation_'+op:filename for filename,ops in ACTIONS.items() for op in ops}
    seen=set()
    for filename,key in winners.items():
        for name,_,_ in spans(entries[key].decode('utf-8-sig')):
            if name in wanted:
                need(name not in seen and wanted[name]==filename,'Review provider '+name)
                seen.add(name)
    need(seen==wanted.keys(),'Missing operation types')
    for filename,ops in ACTIONS.items():
        path=FOLDER+filename
        provider=(EED if filename=='operations.txt' else PREFIX)+path
        need(winners[filename]==provider,'Unexpected operation override '+filename)
        before=after=entries[provider].decode('utf-8')
        for op in ops:
            action=block(after,'operation_'+op)
            create=block(action,'on_create')
            need(action.count(create)==1 and after.count(action)==1,'Review on_create '+op)
            after=after.replace(action,action.replace(create,create[:-1]+CALL+'}',1),1)
        need(after.replace(CALL,'')==before and after.count(CALL)==len(ops),
             'Changed another action or existing callback')
        list(spans(after))
        entries[PREFIX+path]=after.encode()
    event='events/sihai_operation92.txt'
    need(PREFIX+event not in entries,'Duplicate operation observer')
    entries[PREFIX+event]=read(Path(__file__).resolve().parents[1]/'integrations/local_templates',
                              'sihai_operation92.txt').encode()
    # Preserve chapter, terminal, cancellation and old unstamped-operation
    # handling. A checked operation retains its result across chapters.
    key=ADAPTER+'common/scripted_effects/sihai_covert78.txt'
    effect=entries[key].decode()
    guard='has_espionage_operation_flag = sh78_seen'
    need(effect.count(guard)==1 and guard in block(effect,'sh86_observe') and
         PREFIX+key[len(ADAPTER):] not in entries,'Review observation idempotence')
    entries[key]=effect.replace(guard,guard+'\n                has_espionage_operation_flag = sh92_checked').encode()
    key=ADAPTER+'events/sihai_covert78.txt'
    before=after=entries[key].decode()
    need(PREFIX+key[len(ADAPTER):] not in entries,'Review operation event precedence')
    for phase in ('chapter','finished','cancelled'):
        token='else = { log = "SIHAI86 COVERT unmatched '+phase+'" }'
        need(after.count(token)==1,'Review callback '+phase)
        replacement='''else_if = { limit = { has_espionage_operation_flag = sh92_unknown } log = "SIHAI92 UNKNOWN PHASE" }
        '''+token+'''
        if = {
            limit = { NOT = { has_espionage_operation_flag = sh92_checked } }
            log = "SIHAI92 LEGACY PHASE"
        }
        else_if = {
            limit = { OR = { has_espionage_operation_flag = sh86_matched has_espionage_operation_flag = sh79_observed } }
            log = "SIHAI92 MATCH PHASE [Root.Owner.GetName]"
        }'''
        after=after.replace(token,replacement.replace('PHASE',phase))
    mark='log = "SIHAI86 COVERT matched finished"'
    need(after.count(mark)==1,'Review operation completion')
    after=after.replace(mark,mark+"""
                if = {
                    limit = {
                        has_espionage_type = operation_gather_information
                        has_espionage_operation_flag = sh92_checked
                        sh86_link = yes
                        has_espionage_operation_flag = sh92_gap@root.spynetwork.target
                    }
                    remove_espionage_operation_flag = sh92_gap@root.spynetwork.target
                    owner = {
                        country_event = { id = sihaioperation92.2 days = 1 scopes = { from = root.spynetwork.target } }
                        log = "SIHAI92 GAP scheduled [This.GetName]"
                    }
                }
                else_if = {
                    limit = {
                        has_espionage_type = operation_gather_information
                        has_espionage_operation_flag = sh92_checked
                        has_espionage_operation_flag = sh79_observed
                        sh86_link = yes
                        has_espionage_operation_flag = sh103_terms@root.spynetwork.target
                    }
                    remove_espionage_operation_flag = sh103_terms@root.spynetwork.target
                    owner = { country_event = { id = sihaioperation92.3 days = 1 scopes = { from = root.spynetwork.target } } }
                }""")
    for number in (3,4):
        start=after.index('id = sihaicovert.'+str(number)+'\n')
        end=after.index('\n}',start)
        tag='sh86_observe = yes'
        segment=after[start:end]
        need(segment.count(tag)==1,'Review terminal callback')
        phase='finished' if number==3 else 'cancelled'
        callback="""
        if = {
            limit = {
                has_espionage_type = operation_gather_information
                sh86_link = yes
                has_espionage_operation_flag = sh120_gap@root.spynetwork.target
            }
            remove_espionage_operation_flag = sh120_gap@root.spynetwork.target
            spynetwork.target = { log = "SIHAI120 PROBE PHASE [Root.Owner.GetName] / [This.GetName]" }
            REVIEW
        }""".replace('PHASE',phase).replace('REVIEW',
            'owner = { country_event = { id = sihaioperation92.4 days = 2 scopes = { from = root.spynetwork.target } } }' if number==3 else '')
        # The two questions can share an operation, never a receipt.
        # Retain the original treaty flag names for pending reviews.
        questions = (
            ('sh130_terms', 'sh130_human', 'sh130_review', 'sihaioperation92.5', 'SIHAI130 TERMS',
             'treaties', 'diplomatic_pacts'),
            ('sh130_fleet', 'sh130_fleet_human', 'sh130_review_fleet', 'sihaioperation92.6', 'SIHAI92 GAP',
             'fleet', 'relative_fleet'),
        )
        for stamp, human, receipt, event_id, label, question, intel in questions:
            if number==3:
                scheduled = '\n                log = "SIHAI92 GAP scheduled [This.GetName]"' if stamp=='sh130_fleet' else ''
                review = f"""owner = {{
                set_timed_country_flag = {{ flag = {receipt}@root.spynetwork.target days = 4 }}
                if = {{
                    limit = {{ root = {{ has_espionage_operation_flag = {human} }} }}
                    set_timed_country_flag = {{ flag = {receipt}_human@root.spynetwork.target days = 4 }}
                }}
                country_event = {{ id = {event_id} days = 1 scopes = {{ from = root.spynetwork.target }} }}{scheduled}
            }}"""
            else:
                # A late cancellation may outlive the original window and
                # country cooldown. Use the operation's own controller stamp.
                # Leave core cancellations to sihaiwater.13 in either hook order.
                review = f"""spynetwork.target = {{ log = "{label} cancelled [Root.Owner.GetName] / [This.GetName]" }}
            if = {{
                limit = {{
                    sh_matched_finish = no
                    OR = {{
                        AND = {{ has_espionage_operation_flag = {human} root.spynetwork.target = {{ sh_player28 = yes }} }}
                        AND = {{ NOT = {{ has_espionage_operation_flag = {human} }} root.spynetwork.target = {{ sh_active = yes }} }}
                    }}
                    owner = {{
                        is_at_war = no
                        sh_observer28_pair = {{ PEER = root.spynetwork.target }}
                        NOR = {{
                            has_country_flag = sh_cancel@root.spynetwork.target
                            has_country_flag = sh130_pause_{question}@root.spynetwork.target
                            sh_trend_fresh = {{ PEER = root.spynetwork.target INTEL = {intel} }}
                        }}
                    }}
                }}
                owner = {{ set_timed_country_flag = {{ flag = sh130_pause_{question}@root.spynetwork.target days = 540 }} }}
                spynetwork.target = {{ log = "SIHAI130 RETRY cancelled_{question} [Root.Owner.GetName] / [This.GetName]" }}
            }}"""
            callback+=f"""
        if = {{
            limit = {{
                has_espionage_type = operation_gather_information
                has_espionage_operation_flag = sh92_checked
                has_espionage_operation_flag = sh86_matched
                sh86_link = yes
                has_espionage_operation_flag = {stamp}@root.spynetwork.target
            }}
            remove_espionage_operation_flag = {stamp}@root.spynetwork.target
            {review}
            remove_espionage_operation_flag = {human}
        }}"""
        terminal=segment.replace(tag,tag+callback)
        for stamp, _, _, event_id, _, question, _ in questions:
            need(terminal.count('remove_espionage_operation_flag = '+stamp+'@root.spynetwork.target')==1
                 and terminal.count('id = '+event_id)==int(number==3)
                 and terminal.count('SIHAI130 RETRY cancelled_'+question+' ')==int(number==4),
                 'Review ordinary receipt '+stamp+' '+phase)
        after=after[:start]+terminal+after[end:]
    # Avoid collapsing identical same-day skip messages from different countries.
    after,count=re.subn(r'(log = "SIHAI(?:86 COVERT skipped|87 POST|87 BUDGET) \w+)"',
                        r'\1 [Root.GetName]"',after)
    reasons = set(re.findall(r'SIHAI86 COVERT skipped (\w+) \[Root.GetName\]', after))
    need(reasons == {'dlc','war','busy','cooldown','budget','safety','no_candidate'}
         and count >= len(reasons), 'Review inquiry reason logs')
    list(spans(after))
    entries[key]=after.encode()
    print('Six operation creation callbacks. A matching start does not identify the selector.')
