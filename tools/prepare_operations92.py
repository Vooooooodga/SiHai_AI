"""Bind operation evidence at creation in the locally assembled collection."""
from pathlib import Path
import re

from prepare_dpe46 import need, read, masked, block, compact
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
ACQUIRE="""
        if = {
            limit = {
                exists = spynetwork
                exists = owner
                spynetwork = {
                    exists = owner
                    owner = { is_same_value = root.owner }
                    has_spynetwork_flag = sh146_vacancy
                }
            }
            # Carry only an actual unstaffed case into the paid operation.
            # A start neither proves recruitment nor grants intelligence.
            if = {
                limit = {
                    sh86_link = yes
                    owner = { sh_028_active = yes sh_observer28_pair = { PEER = root.spynetwork.target } }
                    spynetwork = {
                        num_espionage_assets = 0
                        OR = {
                            AND = { has_spynetwork_flag = sh222_human target = { sh_player28 = yes } }
                            AND = { NOT = { has_spynetwork_flag = sh222_human } target = { sh_active = yes } }
                        }
                    }
                }
                if = {
                    limit = {
                        spynetwork = { has_spynetwork_flag = sh222_fleet }
                        owner = { NOT = { sh_trend_fresh = { PEER = root.spynetwork.target INTEL = relative_fleet } } }
                    }
                    set_espionage_operation_flag = sh223_fleet
                }
                if = {
                    limit = {
                        spynetwork = { has_spynetwork_flag = sh222_terms }
                        owner = { NOT = { sh_trend_fresh = { PEER = root.spynetwork.target INTEL = diplomatic_pacts } } }
                    }
                    set_espionage_operation_flag = sh223_terms
                }
                if = {
                    limit = { OR = { has_espionage_operation_flag = sh223_fleet has_espionage_operation_flag = sh223_terms } }
                    set_espionage_operation_flag = sh223_owner@root.owner
                    set_espionage_operation_flag = sh223_peer@root.spynetwork.target
                    if = {
                        limit = { spynetwork = { has_spynetwork_flag = sh222_human } }
                        set_espionage_operation_flag = sh223_human
                    }
                }
            }
            spynetwork = {
                remove_spynetwork_flag = sh146_vacancy
                remove_spynetwork_flag = sh222_fleet
                remove_spynetwork_flag = sh222_terms
                remove_spynetwork_flag = sh222_human
                remove_spynetwork_flag = sh223_fleet
                remove_spynetwork_flag = sh223_terms
                remove_spynetwork_flag = sh223_human
            }
            if = {
                limit = { has_espionage_operation_flag = sh223_owner@root.owner }
                log = "SIHAI146 HIRE started"
                spynetwork.target = { log = "SIHAI222 HIRE opened [Root.Owner.GetName] / [This.GetName]" }
            }
        }
    """


def question_release(finished):
    # Consume the operation key first. A revoked contact can release its own
    # reservation but can never sign a receipt. Keep a valid pair unavailable
    # through both next-day reviews, including after a subsequent revocation.
    hold = """
                    owner = {
                        set_timed_country_flag = { flag = sh188_reserved@root.spynetwork.target days = 4 }
                        set_timed_country_flag = { flag = sh188_contact@root.spynetwork.target days = 4 }
                    }""" if finished else ''
    return """
        if = {
            limit = {
                has_espionage_type = operation_gather_information
                sh86_link = yes
                has_espionage_operation_flag = sh188_owner@root.owner
                has_espionage_operation_flag = sh188_peer@root.spynetwork.target
                owner = { has_country_flag = sh188_reserved@root.spynetwork.target }
            }
            remove_espionage_operation_flag = sh188_owner@root.owner
            owner = { remove_country_flag = sh188_reserved@root.spynetwork.target }
            if = {
                limit = { owner = { has_country_flag = sh188_contact@root.spynetwork.target } }
                owner = { remove_country_flag = sh188_contact@root.spynetwork.target }
                if = {
                    limit = { owner = { sh_observer28_pair = { PEER = root.spynetwork.target } } }
                    set_espionage_operation_flag = sh188_valid""" + hold + """
                }
            }
        }"""


def question_gate(human, receipt):
    return f"""has_espionage_operation_flag = sh188_valid
                    OR = {{
                        AND = {{ has_espionage_operation_flag = {human} root.spynetwork.target = {{ sh_player28 = yes }} }}
                        AND = {{ NOT = {{ has_espionage_operation_flag = {human} }} root.spynetwork.target = {{ sh_active = yes }} }}
                    }}
                    owner = {{
                        NOR = {{
                            has_country_flag = {receipt}@root.spynetwork.target
                            has_country_flag = {receipt}_human@root.spynetwork.target
                        }}
                    }}"""


def independent_terms():
    """One review of the original treaty gap, regardless of who staffed it."""
    # sh188_valid is minted only after consuming this operation's live
    # reservation. A missing contact or an expired token never qualifies.
    # A legacy paid dispatch has no sh211 stamp, so retain its narrower
    # proof of an actual diplomatic assignment and its controller stamp.
    staff = """has_espionage_operation_flag = sh146_independent
                    has_espionage_operation_flag = sh146_owner@root.owner
                    has_espionage_operation_flag = sh146_peer@root.spynetwork.target
                    has_espionage_operation_flag = sh146_used
                    has_espionage_operation_flag = sh146_topic_terms"""
    return r"""
    if = {
        limit = {
            has_espionage_type = operation_gather_information
            has_espionage_operation_flag = sh92_checked
            sh86_link = yes
            NOR = {
                has_espionage_operation_flag = sh86_matched
                has_espionage_operation_flag = sh79_observed
            }
            OR = {
                AND = {
                    has_espionage_operation_flag = sh211_owner@root.owner
                    has_espionage_operation_flag = sh211_terms@root.spynetwork.target
                }
                AND = { STAFF }
            }
        }
        if = {
            limit = {
                owner = {
                    NOR = {
                        has_country_flag = sh78_window
                        has_country_flag = sh79_partner
                        has_country_flag = sh_cancel@root.spynetwork.target
                    }
                }
                if = {
                    limit = { has_espionage_operation_flag = sh211_terms@root.spynetwork.target }
                    NEW_GATE
                }
                else = { OLD_GATE }
            }
            owner = {
                set_timed_country_flag = { flag = sh130_review@root.spynetwork.target days = 4 }
                if = {
                    limit = { root = { has_espionage_operation_flag = sh280_passive } }
                    set_timed_country_flag = { flag = sh280_passive@root.spynetwork.target days = 4 }
                }
                if = {
                    limit = { root.spynetwork.target = { sh_player28 = yes } }
                    set_timed_country_flag = { flag = sh130_review_human@root.spynetwork.target days = 4 }
                }
                country_event = { id = sihaioperation92.5 days = 1 scopes = { from = root.spynetwork.target } }
            }
            if = {
                limit = { STAFF }
                log = "SIHAI146 REVIEW terms"
            }
            if = {
                limit = { has_espionage_operation_flag = sh211_terms@root.spynetwork.target }
                spynetwork.target = { log = "SIHAI211 TERMS scheduled \\[Root.Owner.GetName] / \\[This.GetName]" }
            }
        }
        else_if = {
            limit = { has_espionage_operation_flag = sh211_terms@root.spynetwork.target }
            spynetwork.target = { log = "SIHAI211 TERMS skipped \\[Root.Owner.GetName] / \\[This.GetName]" }
        }
    }
""".replace('STAFF',staff).replace('NEW_GATE',question_gate('sh211_human','sh130_review')).replace(
        'OLD_GATE',question_gate('sh146_human','sh130_review'))


# Network scope. Give an idle AI one monthly decision after a paid,
# still-current answer. Use the existing completion's remaining life,
# never extend it on a menu read. The test does not affect other actions.
RECHECK = """
        NAND = {
            exists = owner
            owner = { is_ai = yes is_difficulty > 2 }
            OR = {
                AND = {
                    has_spynetwork_flag = sh268_ai
                    timed_flag_days_left = { flag = sh268_ai value > 60 }
                }
                AND = {
                    has_spynetwork_flag = sh268_player
                    timed_flag_days_left = { flag = sh268_player value > 60 }
                }
            }
            sh268_repeat = yes
        }
    """


def defer_repeat(source):
    """Keep EED's own idle check, callbacks, effects and prices intact."""
    gather = block(source,'operation_gather_information')
    gate = block(gather,'allow')
    need(compact(gate)==('allow={custom_tooltip={is_running_espionage_operation=no'
                         'fail_text=operation_one_at_a_time}}')
         and source.count(gather)==1 and gather.count(gate)==1 and RECHECK not in source,
         'Review EED gather availability')
    changed = source.replace(gather,gather.replace(gate,gate[:-1]+RECHECK+'}'))
    need(changed.count(RECHECK)==1 and changed.replace(RECHECK,'')==source,
         'Unexpected change outside gather availability')
    return changed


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
    definitions={}
    for filename,ops in ACTIONS.items():
        path=FOLDER+filename
        provider=(EED if filename=='operations.txt' else PREFIX)+path
        need(winners[filename]==provider,'Unexpected operation override '+filename)
        before=after=entries[provider].decode('utf-8')
        for op in ops:
            action=block(after,'operation_'+op)
            definitions['operation_'+op]=action
            create=block(action,'on_create')
            need(action.count(create)==1 and after.count(action)==1,'Review on_create '+op)
            after=after.replace(action,action.replace(create,create[:-1]+CALL+'}',1),1)
        need(after.replace(CALL,'')==before and after.count(CALL)==len(ops),
             'Changed another action or existing callback')
        if filename=='operations.txt':
            recruitment=block(after,'operation_acquire_asset')
            entry=block(recruitment,'on_create')
            need(after.count(recruitment)==1 and re.search(r'\bspy_power_cost\s*=\s*30\b',recruitment) and
                 re.search(r'\bcost\s*=\s*\{\s*influence\s*=\s*45\s*\}',recruitment) and
                 re.search(r'\bupkeep\s*=\s*\{\s*energy\s*=\s*6\s*\}',recruitment),
                 'Review asset recruitment costs and entry')
            after=after.replace(recruitment,recruitment.replace(entry,entry[:-1]+ACQUIRE+'}',1),1)
            need(after.replace(ACQUIRE,'').replace(CALL,'')==before,'Changed asset recruitment conditions')
            after=defer_repeat(after)
        list(spans(after))
        entries[PREFIX+path]=after.encode()
    groups=check_asset_contract(game,definitions)
    staffing=PREFIX+'common/scripted_effects/sihai_assets146.txt'
    need(not any(path.endswith('/sihai_assets146.txt') for path in entries),'Review competing asset script')
    entries[staffing]=staff_assets(groups).encode()
    event='events/sihai_operation92.txt'
    need(PREFIX+event not in entries,'Duplicate operation observer')
    entries[PREFIX+event]=read(Path(__file__).resolve().parents[1]/'integrations/local_templates',
                              'sihai_operation92.txt').encode()
    # Acquisition is separate from all six nomination routes, including
    # their cooldowns. Read completion/cancellation once on the operation.
    hooks=ADAPTER+'common/on_actions/sihai_covert78.txt'
    actions=entries[hooks].decode()
    for old,new in ((3,8),(4,9)):
        hook=f'sihaicovert.{old} sihaicovert.7'
        need(actions.count(hook)==1,'Review covert terminal subscribers')
        actions=actions.replace(hook,hook+f' sihaioperation92.{new}')
    entries[hooks]=actions.encode()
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
        replacement=replacement.replace('PHASE',phase)
        if phase=='finished':
            replacement+="""
        # A finish is not proof of discovery. Re-read both reports here
        # and at selection. A cancellation or chapter never renews memory.
        if = {
            limit = {
                has_espionage_type = operation_gather_information
                sh86_link = yes
                has_espionage_operation_flag = sh268_actor@root.owner
                has_espionage_operation_flag = sh268_target@root.spynetwork.target
            }
            remove_espionage_operation_flag = sh268_actor@root.owner
            spynetwork = {
                remove_spynetwork_flag = sh268_ai
                remove_spynetwork_flag = sh268_player
                remove_spynetwork_flag = sh285_claim
                remove_spynetwork_flag = sh285_rival
                if = {
                    limit = {
                        owner = {
                            is_at_war = no
                            sh_observer28_pair = { PEER = prev.target }
                            sh_trend_fresh = { PEER = prev.target INTEL = relative_fleet }
                            sh_trend_fresh = { PEER = prev.target INTEL = diplomatic_pacts }
                            NOR = {
                                has_country_flag = sh_incoming_claim@prev.target
                                has_country_flag = sh_watch79@prev.target
                                sh_attribution = { PEER = prev.target }
                            }
                        }
                    }
                    if = {
                        limit = {
                            root = { has_espionage_operation_flag = sh268_player }
                            target = { sh_player28 = yes }
                        }
                        set_timed_spynetwork_flag = { flag = sh268_player days = 90 }
                    }
                    else_if = {
                        limit = {
                            root = { NOT = { has_espionage_operation_flag = sh268_player } }
                            target = { sh_active = yes }
                        }
                        set_timed_spynetwork_flag = { flag = sh268_ai days = 90 }
                    }
                    # Only a confirmed completion can remember a pre-existing
                    # dispute. A new claim and a new rivalry are distinct signals.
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
        sh146_report = yes"""
        if phase in ('finished','cancelled'):
            replacement+='\n        sh146_receipt = { PHASE = '+phase+' }'
            closed = ('\n            spynetwork.target = { log = "SIHAI211 TERMS cancelled '
                      '[Root.Owner.GetName] / [This.GetName]" }' if phase == 'cancelled' else '')
            replacement+="""
        if = {
            limit = {
                sh86_link = yes
                has_espionage_operation_flag = sh211_owner@root.owner
                has_espionage_operation_flag = sh211_terms@root.spynetwork.target
            }""" + closed + """
            remove_espionage_operation_flag = sh211_owner@root.owner
            remove_espionage_operation_flag = sh211_terms@root.spynetwork.target
            remove_espionage_operation_flag = sh211_human
            remove_espionage_operation_flag = sh280_passive
        }
        if = {
            limit = { has_espionage_operation_flag = sh188_valid }
            remove_espionage_operation_flag = sh188_valid
        }"""
        after=after.replace(token,replacement)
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
        # A lost contact stays invalid even if it returns before day two.
        # Keep the review lock on the observer until that callback runs.
        if number==3:
            probe_review="""if = {
                        limit = { NOT = { sh130_same = { PEER = root.spynetwork.target HUMAN = sh120_human } } }
                        remove_country_flag = sh120_contact@root.spynetwork.target
                    }
                    set_timed_country_flag = { flag = sh120_review@root.spynetwork.target days = 4 }
                    country_event = { id = sihaioperation92.4 days = 2 scopes = { from = root.spynetwork.target fromfrom = root.owner } }"""
        else:
            probe_review="""remove_country_flag = sh120_contact@root.spynetwork.target
                    remove_country_flag = sh120_human@root.spynetwork.target
                    remove_country_flag = sh189_follow@root.spynetwork.target"""
        callback=question_release(number==3)+"""
        if = {
            limit = {
                has_espionage_type = operation_gather_information
                sh86_link = yes
                has_espionage_operation_flag = sh120_gap@root.spynetwork.target
            }
            remove_espionage_operation_flag = sh120_gap@root.spynetwork.target
            spynetwork.target = { log = "SIHAI120 PROBE PHASE [Root.Owner.GetName] / [This.GetName]" }
            if = {
                limit = {
                    has_espionage_operation_flag = sh120_owner@root.owner
                    owner = { has_country_flag = sh120_reserved@root.spynetwork.target }
                }
                remove_espionage_operation_flag = sh120_owner@root.owner
                owner = {
                    remove_country_flag = sh120_reserved@root.spynetwork.target
                    REVIEW
                }
            }
        }""".replace('PHASE',phase).replace('REVIEW',probe_review)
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
                scheduled = '\n                    log = "SIHAI92 GAP scheduled [This.GetName]"' if stamp=='sh130_fleet' else ''
                review = f"""if = {{
                limit = {{
                    {question_gate(human, receipt)}
                }}
                owner = {{
                    set_timed_country_flag = {{ flag = {receipt}@root.spynetwork.target days = 4 }}
                    if = {{
                        limit = {{ root = {{ has_espionage_operation_flag = {human} }} }}
                        set_timed_country_flag = {{ flag = {receipt}_human@root.spynetwork.target days = 4 }}
                    }}
                    country_event = {{ id = {event_id} days = 1 scopes = {{ from = root.spynetwork.target }} }}{scheduled}
                }}
            }}"""
            else:
                # A late cancellation may outlive the original window and
                # country cooldown. Use the operation's own controller stamp.
                # Leave core cancellations to sihaiwater.13 in either hook order.
                review = f"""spynetwork.target = {{ log = "{label} cancelled [Root.Owner.GetName] / [This.GetName]" }}
            if = {{
                limit = {{
                    has_espionage_operation_flag = sh188_valid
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


def check_asset_contract(game, definitions):
    """Verify actual operation categories and the vanilla asset keys used at creation."""
    # Gathering has only a primary category. Its report event checks the
    # assigned asset's theme instead of a second operation category.
    operations = {
        'gather_information': ('subterfuge',),
        'steal_technology': ('subterfuge', 'technology'),
        'sabotage_starbase': ('sabotage', 'military'),
        'infiltrate_fleet_command_ai': ('sabotage', 'military'),
        'industrial_sabotage': ('sabotage', 'economy'),
        'discredit_envoy_ai': ('manipulation', 'diplomacy'),
    }
    groups = {
        ('subterfuge', 'military'): ('junior_officer', 'warrior_drone', 'war_algorithm'),
        ('subterfuge', 'diplomacy'): ('clerk', 'ephapse_relay', 'engagement_protocol'),
        ('subterfuge', 'technology'): ('scientist', 'research_drone', 'research_database'),
        ('sabotage', 'military'): ('arms_smuggler', 'weapons_platform'),
        ('sabotage', 'economy'): ('laborer', 'resource_pylon'),
        ('manipulation', 'diplomacy'): ('newscaster', 'pheromone_emitter'),
    }
    expected = {'operation_'+k: pair for k,pair in operations.items()}
    assets = {'asset_'+k: pair for pair,keys in groups.items() for k in keys}
    need(definitions.keys()==expected.keys() and len(assets)==15, 'Review operation or asset selection')
    sources = dict(definitions)
    for filename in ('00_assets_regular.txt', '01_assets_gestalt.txt'):
        text = read(game,'common/espionage_assets/'+filename)
        for key,start,end in spans(text):
            if key in assets:
                need(key not in sources, 'Duplicate asset '+key)
                sources[key] = text[start:end]
    reports = read(game,'common/scripted_triggers/02_scripted_triggers_espionage.txt')
    for name,pair in {**expected, **assets}.items():
        need(name in sources, 'Missing asset '+name)
        obj = masked(sources[name]).strip()
        need(list(spans(obj))==[(name,0,len(obj))], 'Review operation or asset '+name)
        body = obj[obj.index('{')+1:-1]
        categories = [body[i:j] for key,i,j in spans(body) if key=='categories']
        keys = ['op_cat_'+item for item in pair]
        need(len(categories)==1 and categories[0].split('{',1)[1][:-1].split()==keys,
             'Review categories for '+name)
        if name not in assets:
            continue
        active = block(obj,'active')
        need(all(re.search(r'\b'+key+r'_skill_add\s*=',active) for key in keys),
             'Review active asset skills for '+name)
        if pair[1] in ('military','diplomacy'):
            report = masked(block(reports,'^has_espionage_asset_'+pair[1]))
            need(re.fullmatch(r'\s*has_espionage_asset_\w+\s*=\s*\{\s*OR\s*=\s*\{'
                              r'(?:\s*has_espionage_asset\s*=\s*\w+)+\s*\}\s*\}',report)
                 and name in re.findall(r'has_espionage_asset\s*=\s*(\w+)',report),
                 'Review intelligence report asset '+name)
    return groups


def staff_assets(groups):
    """A single ordered choice on a paid operation, never a second roll."""
    # Only explicit questions can authorize a nominated investigation. A
    # native investigation may also help if the same peer still matters.
    fleet="""has_espionage_type = operation_gather_information
            OR = {
                has_espionage_operation_flag = sh130_fleet@root.spynetwork.target
                has_espionage_operation_flag = sh92_gap@root.spynetwork.target
                AND = {
                    has_espionage_operation_flag = sh146_independent
                    has_espionage_operation_flag = sh120_gap@root.spynetwork.target
                }
            }
            owner = {
                NOR = {
                    has_country_flag = sh130_pause_fleet@root.spynetwork.target
                    sh_trend_fresh = { PEER = root.spynetwork.target INTEL = relative_fleet }
                }
            }"""
    terms="""has_espionage_type = operation_gather_information
            has_espionage_operation_flag = sh146_treaty
            owner = {
                NOR = {
                    has_country_flag = sh130_pause_treaties@root.spynetwork.target
                    sh_trend_fresh = { PEER = root.spynetwork.target INTEL = diplomatic_pacts }
                }
            }"""
    rows=[
        ('fleet',fleet,('subterfuge','military')),
        ('terms',terms,('subterfuge','diplomacy')),
        ('tech','has_espionage_type = operation_steal_technology',('subterfuge','technology')),
        ('base','has_espionage_type = operation_sabotage_starbase',('sabotage','military')),
        ('command','has_espionage_type = operation_infiltrate_fleet_command_ai',('sabotage','military')),
        ('industry','has_espionage_type = operation_industrial_sabotage',('sabotage','economy')),
        ('envoy','has_espionage_type = operation_discredit_envoy_ai',('manipulation','diplomacy')),
    ]
    text=['sh146_select = {']
    for topic,test,pair in rows:
        if topic not in ('fleet','terms'):
            test='has_espionage_operation_flag = sh86_matched\n            '+test
        assets=groups[pair]
        options=' '.join('has_espionage_asset = asset_'+asset for asset in assets)
        text.extend(['    '+('if' if topic=='fleet' else 'else_if')+' = {',
                     '        limit = {', '            '+test,
                     '            spynetwork = { OR = { '+options+' } }', '        }'])
        for i,asset in enumerate(assets):
            text.extend(['        '+('if' if i==0 else 'else_if')+' = {',
                         '            limit = { spynetwork = { has_espionage_asset = asset_'+asset+' } }',
                         '            sh146_assign = { TYPE = asset_'+asset+' TOPIC = '+topic+' }',
                         '        }'])
        text.append('    }')
    text.extend(['    else = { log = "SIHAI146 ASSET no_fit" }','}'])
    text.append(r"""
sh146_assign = {
    spynetwork.target = { log = "SIHAI146 TRY $TOPIC$ \\[Root.Owner.GetName] / \\[This.GetName]" }
    assign_espionage_asset = $TYPE$
    if = {
        limit = {
            num_espionage_assets = 1
            has_espionage_asset = $TYPE$
        }
        set_espionage_operation_flag = sh146_used
        set_espionage_operation_flag = sh146_topic_$TOPIC$
        if = {
            limit = { has_espionage_operation_flag = sh146_independent }
            log = "SIHAI146 ROUTE independent"
        }
        else = { log = "SIHAI146 ROUTE nominated" }
        spynetwork.target = { log = "SIHAI146 VERIFIED $TOPIC$ \\[Root.Owner.GetName] / \\[This.GetName]" }
    }
    else = { log = "SIHAI146 ASSET unconfirmed" }
}

sh146_receipt = {
    if = {
        limit = { has_espionage_operation_flag = sh146_used }
        remove_espionage_operation_flag = sh146_used
        if = {
            limit = {
                sh86_link = yes
                has_espionage_operation_flag = sh146_owner@root.owner
                has_espionage_operation_flag = sh146_peer@root.spynetwork.target
            }
            if = { limit = { num_espionage_assets > 0 } log = "SIHAI146 SLOT occupied_$PHASE$" }
            else = { log = "SIHAI146 SLOT empty_$PHASE$" }
""")
    for topic,_,_ in rows:
        text.append('            if = { limit = { has_espionage_operation_flag = sh146_topic_'+topic+
                    ' } spynetwork.target = { log = "SIHAI146 END '+topic+r'_$PHASE$ \\[Root.Owner.GetName] / \\[This.GetName]" } }')
    text.append("""        }
        else = { log = "SIHAI146 END unverified_$PHASE$" }
    }
}
""")
    # A report flag alone does not answer the question. An independent
    # dispatch may reuse the country review, never the nomination receipt.
    text.append(r"""sh146_report = {
    if = {
        limit = {
            has_espionage_operation_flag = sh146_vacant
            has_espionage_type = operation_gather_information
            sh86_link = yes
            OR = { has_espionage_operation_flag = sh188_valid has_espionage_operation_flag = sh79_observed }
            owner = { sh_observer28_pair = { PEER = root.spynetwork.target } }
            OR = {
                AND = { has_espionage_operation_flag = sh146_human root.spynetwork.target = { sh_player28 = yes } }
                AND = { NOT = { has_espionage_operation_flag = sh146_human } root.spynetwork.target = { sh_active = yes } }
            }
            has_espionage_operation_flag = sh146_owner@root.owner
            has_espionage_operation_flag = sh146_peer@root.spynetwork.target
            num_espionage_assets = 0
            spynetwork = { num_espionage_assets = 0 }
            # A single answered referral cannot occupy the network forever.
            # Replace it only for the other, still unanswered question on
            # this paid investigation. Never refresh a repeat or a dual case.
            OR = {
                spynetwork = { NOT = { has_spynetwork_flag = sh146_vacancy } }
                AND = {
                    OR = {
                        AND = { has_espionage_operation_flag = sh146_human spynetwork = { has_spynetwork_flag = sh222_human } }
                        AND = { NOT = { has_espionage_operation_flag = sh146_human } spynetwork = { NOT = { has_spynetwork_flag = sh222_human } } }
                    }
                    OR = {
                        AND = {
                            has_espionage_operation_flag = sh146_treaty
                            spynetwork = { has_spynetwork_flag = sh222_fleet NOT = { has_spynetwork_flag = sh222_terms } }
                            owner = {
                                sh_trend_fresh = { PEER = root.spynetwork.target INTEL = relative_fleet }
                                NOT = { sh_trend_fresh = { PEER = root.spynetwork.target INTEL = diplomatic_pacts } }
                            }
                        }
                        AND = {
                            has_espionage_operation_flag = sh222_fleet
                            spynetwork = { has_spynetwork_flag = sh222_terms NOT = { has_spynetwork_flag = sh222_fleet } }
                            owner = {
                                sh_trend_fresh = { PEER = root.spynetwork.target INTEL = diplomatic_pacts }
                                NOT = { sh_trend_fresh = { PEER = root.spynetwork.target INTEL = relative_fleet } }
                            }
                        }
                    }
                }
            }
        }
        remove_espionage_operation_flag = sh146_vacant
        # Keep the original questions on this network, not the whole country.
        # An unanswered investigation can justify a paid source even while
        # another gather is deferred. A current report needs no new source.
        if = {
            limit = {
                has_espionage_operation_flag = sh222_fleet
                owner = { NOT = { sh_trend_fresh = { PEER = root.spynetwork.target INTEL = relative_fleet } } }
            }
            spynetwork = { set_timed_spynetwork_flag = { flag = sh222_fleet days = 1080 } }
            spynetwork.target = { log = "SIHAI222 HIRE fleet \\[Root.Owner.GetName] / \\[This.GetName]" }
            if = {
                limit = { spynetwork = { has_spynetwork_flag = sh146_vacancy has_spynetwork_flag = sh222_fleet } }
                spynetwork = {
                    remove_spynetwork_flag = sh222_terms
                    remove_spynetwork_flag = sh146_vacancy
                    remove_spynetwork_flag = sh222_human
                }
                spynetwork.target = { log = "SIHAI282 SWITCH fleet \\[Root.Owner.GetName] / \\[This.GetName]" }
            }
        }
        if = {
            limit = {
                has_espionage_operation_flag = sh146_treaty
                owner = { NOT = { sh_trend_fresh = { PEER = root.spynetwork.target INTEL = diplomatic_pacts } } }
            }
            spynetwork = { set_timed_spynetwork_flag = { flag = sh222_terms days = 1080 } }
            spynetwork.target = { log = "SIHAI222 HIRE terms \\[Root.Owner.GetName] / \\[This.GetName]" }
            if = {
                limit = { spynetwork = { has_spynetwork_flag = sh146_vacancy has_spynetwork_flag = sh222_terms } }
                spynetwork = {
                    remove_spynetwork_flag = sh222_fleet
                    remove_spynetwork_flag = sh146_vacancy
                    remove_spynetwork_flag = sh222_human
                }
                spynetwork.target = { log = "SIHAI282 SWITCH terms \\[Root.Owner.GetName] / \\[This.GetName]" }
            }
        }
        if = {
            limit = { spynetwork = { OR = { has_spynetwork_flag = sh222_fleet has_spynetwork_flag = sh222_terms } } }
            spynetwork = { set_timed_spynetwork_flag = { flag = sh146_vacancy days = 1080 } }
            if = {
                limit = { has_espionage_operation_flag = sh146_human }
                spynetwork = { set_timed_spynetwork_flag = { flag = sh222_human days = 1080 } }
            }
            log = "SIHAI146 HIRE considered"
        }
    }
    if = {
        limit = {
            has_espionage_operation_flag = sh146_used
            has_espionage_type = operation_gather_information
            sh86_link = yes
            has_espionage_operation_flag = sh146_owner@root.owner
            has_espionage_operation_flag = sh146_peer@root.spynetwork.target
        }""")
    for topic,code in (('fleet','mil'),('terms','dip')):
        text.append('        if = { limit = { has_espionage_operation_flag = sh146_topic_'+topic+' }')
        for level in (3,2,1):
            action='if' if level==3 else 'else_if'
            text.append(f'            {action} = {{ limit = {{ has_espionage_operation_flag = intel_report_{code}_{level} }} '
                        f'log = "SIHAI146 REPORT {topic}_{level}" }}')
        text.append('            else = { log = "SIHAI146 REPORT '+topic+'_unconfirmed" }')
        if topic == 'terms':
            # Report the asset outcome here. Schedule the question below
            # once, including when the military asset won the shared slot.
            text.append('        }')
            continue
        review, suffix = 'sh130_review_fleet', 6
        text.append(f"""            if = {{
                limit = {{
                    has_espionage_operation_flag = sh146_independent
                    {question_gate('sh146_human', review)}
                    owner = {{
                        NOR = {{
                            has_country_flag = sh78_window
                            has_country_flag = sh79_partner
                            has_country_flag = sh_cancel@root.spynetwork.target
                        }}
                    }}
                }}
                owner = {{
                    set_timed_country_flag = {{ flag = {review}@root.spynetwork.target days = 4 }}
                    if = {{
                        limit = {{ root = {{ has_espionage_operation_flag = sh146_human }} }}
                        set_timed_country_flag = {{ flag = {review}_human@root.spynetwork.target days = 4 }}
                    }}
                    country_event = {{ id = sihaioperation92.{suffix} days = 1 scopes = {{ from = root.spynetwork.target }} }}
                    log = "SIHAI146 REVIEW {topic}"
                }}
            }}
        }}""")
    text.append('    }')
    text.append(independent_terms())
    text.append('}\n')
    result='\n'.join(text)
    need([key for key,_,_ in spans(result)]==['sh146_select','sh146_assign','sh146_receipt','sh146_report'],
         'Review asset dispatch definitions')
    return result
