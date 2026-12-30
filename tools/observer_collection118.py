"""Prepare an isolated copy only. No edits to the source profile or live game."""
from argparse import ArgumentParser
from pathlib import Path
from shutil import copytree
from observer_roster85 import seed, instrument_cast
from observer_scenario85 import defaults
from prepare_owners80 import PREFIX
from prepare_dpe46 import block, compact, masked, need
from observe_fleet136 import trace_fleet136

def aid_trace(text):
    """Observe all sponsors, including non-cast empires. No orders or payouts."""
    pair='[event_target:cco_support_sponsor.GetName] / [event_target:cco_support_target.GetName]'
    for tier,alloys,influence,days in [('low',2000,75,720),('mid',4000,125,1080),('high',7000,200,1440)]:
        debit='add_resource = { alloys = -%d  influence = -%d }' % (alloys,influence)
        buff='add_modifier = { modifier = cco_support_logistics_%s%s days = %d }' % (tier,' ' if tier!='high' else '',days)
        need(text.count(debit)==text.count(buff)==1,'Review CCO tier '+tier)
        text=text.replace(debit,debit+' log = "SIHAI119 AID debit_'+tier+' '+pair+'"')
        text=text.replace(buff,buff+' if = { limit = { has_modifier = cco_support_logistics_'+tier+
                          ' } log = "SIHAI119 AID logistics_'+tier+' '+pair+'" } else = { log = "SIHAI119 AID unconfirmed_'+tier+' '+pair+'" }')
    marker='set_fleet_flag = cco_covert_support_spawned'
    need(text.count(marker)==3,'Review CCO fleet scope')
    return text.replace(marker,marker+'''
        if = {
            limit = { exists = owner owner = { is_same_value = event_target:cco_support_target } num_ships > 0 }
            log = "SIHAI119 AID populated PAIR"
        }
        else = { log = "SIHAI119 AID fleet_unconfirmed PAIR" }
'''.replace('PAIR',pair))


def prepare(game, source, dest):
    mod = Path('mod/sihai_collection_462')
    cast = mod/'events/sihai_cast80.txt'
    before=(source/cast).read_text(encoding='utf-8-sig')
    need('SIHAI85 ROSTER' not in before and not dest.exists(), 'Require a fresh profile')
    need(not any(p.is_symlink() for p in source.rglob('*')), 'No linked inputs')
    entries={}
    flags=seed(game,entries)
    # Exclude random advanced starts; the chosen origins can have restrictions.
    defaults(game,entries,advanced=0)
    after=instrument_cast(before,flags)
    copytree(source,dest)
    for key,data in entries.items():
        need(key.startswith(PREFIX), 'Unexpected staging path')
        target=dest/mod/key[len(PREFIX):]
        target.parent.mkdir(exist_ok=True,parents=True)
        with target.open('xb') as f:
            f.write(data)
    (dest/cast).write_text(after,encoding='utf-8')
    trace_support(dest)
    trace_navy(dest/mod)
    trace_subject(dest/mod)
    from trace_holdings86 import instrument as holdings
    holdings(game, dest/mod)
    trace_probe(dest/mod)
    trace_pending_inquiries(dest/mod)
    from observe_post158 import trace_postings
    trace_postings(dest/mod)
    trace_refit(dest/mod)
    trace_market(dest/mod)
    trace_delivery(dest/mod)
    trace_fleet136(dest/mod)
    # This receipt belongs to the generated player package too.
    civil=dest/mod/'common/scripted_effects/sihai_civil71.txt'
    marker=r'SIHAI117 VER score \\[Root.GetName] / \\[This.GetName]'
    body=civil.read_text()
    need(body.count(marker)==1,'Review subject score trace')
    trace_conquest(dest/mod)
    from observe_pairs import instrument as pairs
    from evidence_diplomacy import instrument as diplomacy
    from evidence_inquiry import instrument as inquiry
    from observe_decisions import instrument as decisions
    pairs(dest/mod)
    diplomacy(dest/mod)
    inquiry(dest/mod)
    decisions(dest/mod)
    from observe_reserve166 import instrument as observe_reserve
    observe_reserve(dest/mod)
    trace_quantity_targets(dest/mod)
    # Attach the ledger last so the refit observer cannot split a paid receipt.
    from prepare_market133 import NAVAL
    from observe_naval286 import instrument as naval_comparison
    naval = dest/mod/NAVAL
    from observe_hold293 import instrument as observe_wait
    src = observe_wait(naval.read_text(encoding='utf-8'))
    naval.write_text(naval_comparison(src,dest/mod),encoding='utf-8')
    trace_transfers(dest/mod)
    trace_transitions(dest/mod)
    trace_progress(dest/mod)
    trace_reports(dest/mod)
    age = dest/mod/'common/scripted_effects/pre_ftl_scripted_effects.txt'
    age.write_text(trace_machine_age(game, age.read_text(encoding='utf-8')), encoding='utf-8')
    from observe_culture291 import instrument as observe_culture
    observe_culture(game, dest/mod)
    trace_solarpunk(dest/mod)
    from observe_birth163 import instrument as observe_birth
    observe_birth(dest/mod)
    from observe_demand155 import instrument as observe_demand
    observe_demand(dest/mod)
    from observe_defence160 import instrument as observe_defence
    from observe_personality162 import instrument as observe_personality
    observe_defence(dest/mod)
    observe_personality(dest/mod)
    from observe_repeats283 import instrument as observe_repeats, access as observe_rechecks
    observe_repeats(dest/mod)
    observe_rechecks(dest/mod)
    (dest/'dlc_load.json').write_text('{"disabled_dlcs":[],"enabled_mods":["mod/sihai_collection_462.mod"]}\n',encoding='utf-8')
    print('Observer setup only. Check actual roster on start. No event outcome forced.')

def trace_reports(mod):
    """Record only the executed reward option. Preserve its random draw and effects."""
    import re
    from prepare_eed80 import event_spans
    from prepare_owners80 import spans
    path=mod/'events/!nemesis_operations_diplo_events.txt'
    data=path.read_bytes()
    source=data.decode('utf-8')
    (event,)= [source[i:j] for key,kind,i,j in event_spans(source)
               if key=='operation.7000' and kind=='espionage_operation_event']
    body=event[event.index('{')+1:-1]
    changed=body
    wanted={f'{k}_{n}' for k in ('government','diplomacy','economy','technology','military')
            for n in (1,2,3)} | {'intel_5','intel_10','intel_15'}
    inserted=[]
    for name,i,j in spans(body):
        if name!='option':
            continue
        option=body[i:j]
        (area,tier),=re.findall(r'has_espionage_operation_flag\s*=\s*intel_report_(\w+?)_(\d+)\b',
                                 masked(option))
        category={'gov':'government','dip':'diplomacy','eco':'economy','tec':'technology',
                  'mil':'military','intel':'intel'}[area]
        label=category+'_'+tier
        pay=('add_intel={amount='+tier+'who=from}' if area=='intel' else
             'add_intel_report={category='+category+'level='+tier+'days=360who=from}')
        need(label in wanted and compact(block(option,'owner'))=='owner={'+pay+'}'
             and changed.count(option)==1, 'Review gather reward '+label)
        wanted.remove(label)
        marker=(' hidden_effect = { if = { limit = { exists = owner exists = from owner = { is_ai = yes } } '
                'log = "SIHAI282 REPORT '+label+' [Owner.GetName] / [From.GetName]" } } ')
        changed=changed.replace(option,option[:-1]+marker+'}',1)
        inserted.append(marker)
    restored=changed
    for marker in inserted:
        restored=restored.replace(marker,'')
    need(not wanted and restored==body and source.count(body)==1,'Review gather option coverage')
    path.write_bytes(source.replace(body,changed,1).encode('utf-8'))


def trace_progress(mod):
    """Distinguish a handled setback from the upstream failure and restart."""
    from prepare_progress282 import TARGETS, guard
    def mark(label):
        return ('if = { limit = { exists = owner } log = "SIHAI282 PROGRESS '+label+
                ' country=[Owner.GetName]" } else = { log = "SIHAI282 PROGRESS '+label+' no_owner" }')

    def write(rel, patches):
        path = mod/rel
        source = data = path.read_bytes()
        undo = []
        for before,after in patches:
            need(data.count(before.encode())==1, 'Review pre-FTL probe '+rel)
            data = data.replace(before.encode(),after.encode())
            undo.append((after,before))
        restored = data
        for after,before in undo:
            need(restored.count(after.encode())==1, 'Overlapping pre-FTL probe')
            restored = restored.replace(after.encode(),before.encode())
        need(source==restored, 'Unexpected pre-FTL observer change')
        path.write_bytes(data)

    for rel, events in TARGETS.items():
        patches=[]
        for label,loss in events.items():
            original=guard(loss)
            debit=f'add_situation_progress = -{loss}'
            capped='set_situation_progress = 1'
            measured = original.replace(debit,debit+' '+mark(label+' debit'))
            measured = measured.replace(capped,capped+' if = { limit = { situation_progress = 1 } '
                                        +mark(label+' held')+' } else = { '+mark(label+' mismatch')+' }')
            measured += ' else = { '+mark(label+' low')+' }'
            patches.append((original,measured))
        write(rel,patches)
    line='log_error = "pre_ftl_tech_progress_situation situation failed, this is not meant to happen"'
    write('common/situations/03_AI_empire_situations.txt',[(line,mark('upstream fail')+' '+line)])


def trace_machine_age(game, source):
    """Observe the non-gestalt draw itself. Identical snapshots do not prove failure."""
    import re
    from prepare_dpe46 import read
    age = block(source, 'set_pre_ftl_age_effect')
    ordinary = block(age, r'^\t\tif')
    machine = block(ordinary, 'machine_age')
    draw = block(machine, 'change_government')
    civics = ('civic_increasing_urbanization', 'civic_atmospheric_pollution')
    need(compact(ordinary).startswith('if={limit={is_gestalt=no}switch={trigger=has_country_flag')
         and compact(draw) == 'change_government={authority=randomcivics={civic='+civics[0]+'civic='+civics[1]+'}}'
         and 'SIHAI163 PREFTL' not in source, 'Review the machine-age authority draw')
    ethics = re.findall(r'(?m)^(ethic_\w+)\s*=\s*\{', masked(read(game, 'common/ethics/00_ethics.txt')))
    authorities = re.findall(r'(?m)^(auth_\w+)\s*=\s*\{',
                             masked(read(game, 'common/governments/authorities/00_authorities.txt')))
    need(len(ethics) == 25 and len(authorities) == 8, 'Review 4.6.2 government inputs')

    def snapshot(phase):
        def log(label):
            return f'log = "SIHAI163 PREFTL machine_age {phase} {label} country=[This.GetName]"'
        rows = ['if = { limit = { is_multiplayer = no is_country_type = primitive }',
                log('origin=[This.GetOriginName]'), 'switch = { trigger = has_authority']
        rows.extend(key+' = { '+log(key)+' }' for key in authorities + ['default'])
        rows.append('}')
        if phase == 'before':
            rows.extend('if = { limit = { has_ethic = '+key+' } '+log(key)+' }' for key in ethics)
        for key in civics:
            rows.extend(('if = { limit = { has_valid_civic = '+key+' } '+log(key+' valid')+' }',
                         'else_if = { limit = { has_invalid_civic = '+key+' } '+log(key+' invalid')+' }',
                         'else_if = { limit = { has_civic = '+key+' } '+log(key+' unconfirmed')+' }',
                         'else = { '+log(key+' absent')+' }'))
        # Preserve country localization through scripted-effect expansion.
        return ('\n'.join('\t'*5+line for line in rows+['}'])).replace('[', r'\\[')

    traced = snapshot('before')+'\n'+draw+'\n'+snapshot('after')
    need(traced.count('{') == traced.count('}'), 'Unbalanced machine-age trace')
    return source.replace(age, age.replace(machine, machine.replace(draw, traced, 1), 1), 1)


def trace_solarpunk(mod):
    """Check the specific transition and its outcome without choosing a personality."""
    from prepare_eed80 import event_spans
    path=mod/'events/first_contact_dlc_events.txt'
    text=path.read_text(encoding='utf-8-sig')
    if 'SIHAI COLLECTION 1.1.0 RC43"' not in (mod/'events/sihai_start.txt').read_text(encoding='utf-8-sig'):
        return
    [(a,b)]=[(a,b) for k,t,a,b in event_spans(text) if k=='fircon.5045']
    body=text[a:b]
    for key,label in [('country_remove_ethic = ethic_pacifist','preserve'),
                      ('clear_ethos = yes','reset')]:
        need(body.count(key)==1,'Review Solarpunk ethos branch')
        body=body.replace(key,'log = "SIHAI167 SOLAR '+label+' [This.GetName]"\n\t\t\t'+key,1)
    def probe(phase):
        return ('if = { limit = { has_valid_ai_personality = yes } log = "SIHAI167 SOLAR '+phase+
                ' valid [This.GetName]" }\n\t\telse = { log = "SIHAI167 SOLAR '+phase+' missing [This.GetName]" }\n\t\t')
    for key,phase in [('change_government = {','ethics'),('copy_techs_from = {','government')]:
        need(body.count(key)==1,'Review Solarpunk transition sequence')
        body=body.replace(key,probe(phase)+key,1)
    path.write_text(text[:a]+body+text[b:],encoding='utf-8')


def trace_quantity_targets(mod):
    """Sample the very same script values used as min, never recalculate a queue."""
    from prepare_hull138 import CAPITAL
    from prepare_market133 import NAVAL
    def after(path, anchor, extra):
        file=mod/path
        data=file.read_text(encoding='utf-8-sig')
        need(data.count(anchor)==1, 'Review quantity witness '+path+' '+anchor)
        file.write_text(data.replace(anchor, anchor+extra),encoding='utf-8')

    # Starting a new case 560+ days later cannot inherit this witness.
    # Both deltas have been checked already. Rejection, interruption and
    # acceptance are distinct. Never credit a bid to an unproven payment.
    for good in ('alloys','food'):
        after(NAVAL, 'log = "SIHAI142 NAVY paid '+good+r' country=\\[Root.GetName]"', '''
    if = {
     limit = { check_variable = { which = sh142_bid value = 9 } }
     set_timed_country_flag = { flag = sh152_paid_obs days = 135 }
     log = "SIHAI152 REFIT paid_'''+good+''' country=[Root.GetName]"
     if = {
      limit = { has_country_flag = sh_refit28_launch }
      if = {
       limit = { has_country_flag = sh_refit141_pair sh_refit137_serving = yes }
       log = "SIHAI152 REFIT paid_partial country=[Root.GetName]"
      }
      else = { log = "SIHAI152 REFIT paid_missing country=[Root.GetName]" }
     }
    }''')
    # The market runs as a scripted effect. Protect the name across both
    # expansions after inserting all witnesses. Leave event text unchanged.
    market=mod/NAVAL
    rows=market.read_text(encoding='utf-8').splitlines(keepends=True)
    for i,row in enumerate(rows):
        if any('log = "SIHAI'+tag in row for tag in ('142 NAVY ', '143 NAVY ', '152 REFIT ')):
            rows[i]=row.replace('country=[Root.GetName]', 'country='+chr(92)*2+'[Root.GetName]')
    market.write_text(''.join(rows),encoding='utf-8')
    after('common/scripted_effects/sihai_refit.txt','sh_refit139_interrupt = {', r'''
    if = {
        limit = { has_country_flag = sh152_paid_obs }
        remove_country_flag = sh152_paid_obs
        log = "SIHAI152 REFIT interrupted country=\\[This.GetName]"
    }''')
    review='events/sihai_refit.txt'
    after(review,'remove_country_flag = sh_refit139_first', '''
        if = {
            limit = { has_country_flag = sh152_paid_obs NOT = { has_country_flag = sh_refit28_due } }
            remove_country_flag = sh152_paid_obs
            if = {
                limit = { has_country_flag = sh_refit28_build }
                log = "SIHAI152 REFIT replacement country=[Root.GetName]"
            }
            else_if = {
                limit = { has_country_flag = sh_refit28_upgrade }
                log = "SIHAI152 REFIT upgrade country=[Root.GetName]"
            }
            else = { log = "SIHAI152 REFIT no_bid country=[Root.GetName]" }
        }''')
    # The first completion can be an old order. Count a second colony
    # ship only if two different national ships are actually present.
    after('events/sihai_national71.txt','sh_basic34_tick = yes', '''
        if = {
            limit = {
                has_country_flag = sh_aim31_edge
                ai_colonize_plans >= 2
                NOT = { has_country_flag = sh153_sample }
                check_variable_arithmetic = { which = value:sh153_colonizers value = 2 }
            }
            set_timed_country_flag = { flag = sh153_sample days = 360 }
            remove_country_flag = sh153_first
            log = "SIHAI153 TARGET colonizer country=[Root.GetName]"
        }''')
    clauses=[]
    for name,_,_ in CAPITAL.values():
        after(review,'log = "SIHAI REFIT postwar replacement priority country=[Root.GetName]"', f'''
                    if = {{
                        limit = {{
                            has_country_flag = sh_refit64_lost_{name}
                            check_variable_arithmetic = {{ which = value:sh154_{name} value = 2 }}
                        }}
                        set_timed_country_flag = {{ flag = sh154_sample_{name} days = 2160 }}
                        log = "SIHAI153 TARGET {name} country=[Root.GetName]"
                    }}''')
        clauses.append(f'''
        else_if = {{
            limit = {{ is_ship_size = {name} owner = {{ has_country_flag = sh154_sample_{name} }} }}
            owner = {{
                remove_country_flag = sh154_sample_{name}
                log = "SIHAI153 BUILT {name} country=[This.GetName]"
            }}
        }}''')
    after('common/on_actions/sihai_fleet136.txt','on_ship_built = { events = { sihaiobserve136.2',' sihaiobserve136.12')
    event=mod/'events/sihai_fleet136.txt'
    src=event.read_text(encoding='utf-8')
    need('sihaiobserve136.12' not in src, 'Repeated observer delivery event')
    event.write_text(src+'''
ship_event = {
    id = sihaiobserve136.12
    hide_window = yes
    is_triggered_only = yes
    trigger = {
        OR = { is_ship_size = colonizer is_ship_size = titan is_ship_size = bio_titan is_ship_size = cosmo_crisis_titan }
        exists = owner
        has_ship_owner_type = country
        is_controlled_by = owner
        owner = { sh_028_active = yes }
    }
    immediate = {
        if = {
            limit = { is_ship_size = colonizer owner = { has_country_flag = sh153_sample } }
            owner = {
                if = {
                    limit = { NOT = { has_country_flag = sh153_first } }
                    set_timed_country_flag = { flag = sh153_first days = 360 }
                    log = "SIHAI153 BUILT colonizer country=[This.GetName]"
                }
                if = {
                    limit = { count_owned_ship = {
                        count >= 2
                        limit = { is_ship_size = colonizer is_owned_by = prev is_controlled_by = prev }
                    } }
                    remove_country_flag = sh153_sample
                    log = "SIHAI153 BUILT two_present country=[This.GetName]"
                }
            }
        }'''+''.join(clauses)+'''
    }
}
''',encoding='utf-8')


def trace_reserve_lot(mod, text):
    """One first unmet selection condition, before any inventory changes."""
    from prepare_market133 import RESERVE_CORE, RESERVE_PROBE, reserve_lot, reserve_terms
    from prepare_reserve166 import reserve_targets
    targets = reserve_targets((mod/RESERVE_CORE).read_text(encoding='utf-8-sig'))
    need(text.count(RESERVE_PROBE) == 1 and text.count(reserve_lot(targets)) == 1,
         'Review single paid reserve decision')
    # A different bid may still make a purchase. Never attribute it to
    # the reserve. A skipped market call produces no observation at all.
    parts = [''' if = {
  limit = {
   is_same_value = root
   has_country_flag = sh166_save
   sh166_ready = no
   NAND = { is_variable_set = sh142_bid check_variable = { which = sh142_bid value = 10 } }
  }''']
    for key, term in reserve_terms(targets):
        if key in ('saving', 'stock'):
            continue
        arm = 'if' if len(parts) == 1 else 'else_if'
        parts.append(f'''  {arm} = {{
   limit = {{ NOT = {{ {term} }} }}
   log = "SIHAI142 NAVY blocked {key} country=[Root.GetName]"
  }}''')
    parts.append('''  else_if = {
   limit = { has_country_flag = sh142_supply_rest }
   log = "SIHAI142 NAVY blocked cooldown country=[Root.GetName]"
  }
  else = { log = "SIHAI142 NAVY blocked market country=[Root.GetName]" }
 }
''')
    return text.replace(RESERVE_PROBE, '\n'.join(parts))


def trace_market(mod):
    # Count the live ticket at the actual purchase call. Exclude markers
    # from other months and separate normal priority from a missed request.
    from prepare_market133 import MARKET, NAVAL, TICKETS, RECEIPT, reserve_receipt
    f=mod/MARKET
    src=f.read_text(encoding='utf-8')
    gate='  if = {\n    limit = {\n      '+TICKETS+'\n'
    checked='      sh_mode30_supply = yes\n    }\n'
    fallback='    else = {\n      sh133_market_food = yes\n'
    need(all(src.count(m)==1 for m in (gate,checked,fallback)), 'Review purchase observation sites')
    note=('  if = {\n    limit = { '+TICKETS+' }\n'
          '    log = "SIHAI133 MARKET ticket"\n  }\n')
    src=src.replace(gate,note+gate)
    src=src.replace(checked,checked+'    log = "SIHAI133 MARKET permitted"\n')
    src=src.replace(fallback,'    else = {\n      log = "SIHAI133 MARKET original"\n      sh133_market_food = yes\n')
    # In the observer only, read the buyer's own stocks around the single
    # priority call. The routine remains unconditional and unchanged.
    site='      else = { log = "SIHAI133 MARKET quote minerals" }\n'
    buy='      sh133_market_minerals = yes\n'
    need(src.count(site+buy)==1 and 'sh140_obs_' not in src, 'Review priority mineral observation')
    before='''      if = {
        limit = { has_country_flag = sh_tight140_market }
        export_resource_stockpile_to_variable = { resource = trade variable = sh140_obs_trade }
        export_resource_stockpile_to_variable = { resource = minerals variable = sh140_obs_ore }
      }
'''
    after='''      if = {
        limit = { has_country_flag = sh_tight140_market }
        export_resource_stockpile_to_variable = { resource = trade variable = sh140_obs_paid }
        export_resource_stockpile_to_variable = { resource = minerals variable = sh140_obs_received }
        if = {
          limit = {
            is_variable_set = sh140_obs_trade
            is_variable_set = sh140_obs_paid
            is_variable_set = sh140_obs_ore
            is_variable_set = sh140_obs_received
          }
          if = {
            limit = {
              check_variable = { which = stellarai_market_bought_minerals value = 1 }
              check_variable = { which = stellarai_market_purchase_count value > 0 }
              check_variable = { which = sh140_obs_paid value < sh140_obs_trade }
              check_variable = { which = sh140_obs_received value > sh140_obs_ore }
            }
            log = "SIHAI133 MARKET exchanged minerals"
          }
          else = { log = "SIHAI133 MARKET unproven minerals" }
        }
        else = { log = "SIHAI133 MARKET unreadable minerals" }
'''
    for key in ('trade','paid','ore','received'):
        name='sh140_obs_'+key
        after+='        if = { limit = { is_variable_set = '+name+' } clear_variable = '+name+' }\n'
    src=src.replace(site+buy,site+before+buy+after+'      }\n')
    from market_receipt248 import instrument, mark_reprice, observe_reply
    import market_control274
    src=observe_reply(market_control274.instrument(instrument(src),mod),mod)
    buyer=mod/'common/scripted_effects/sihai_market.txt'
    buyer.write_text(mark_reprice(buyer.read_text(encoding='utf-8')),encoding='utf-8')
    f.write_text(src,encoding='utf-8')
    # Count attempts in the existing monthly slot. The player package
    # does not log the identity of a participant's secret programme.
    naval = mod/NAVAL
    text = trace_reserve_lot(mod, naval.read_text(encoding='utf-8'))
    tail = '  clear_variable = sh142_bid\n'
    reasons = ('refit', 'muster', 'warning', 'truce', 'secret', 'alarm', 'intel', 'preflight','recovery','reserve')
    need(text.count(tail) == 1 and text.count('SIHAI142 NAVY reason ') == len(reasons),
         'Review single naval purchase decision')
    for why in reasons:
        key = 'SIHAI142 NAVY reason '+why
        need(text.count(key+'"') == 1, 'Review naval motive '+why)
        # A successful market call without a verified receipt is inconclusive.
        # Only the matching paid branch below can clear this marker.
        pending = (' set_timed_country_flag = { flag = sh150_'+why+'_uncertain days = 150 }'
                   if why in ('muster','truce') else '')
        text = text.replace(key+'"', key+' country=[Root.GetName]"'+pending)
    # The proposed target is still under review. Record it immediately before
    # the existing market call and recheck it in that same invocation.
    snapshot = 'export_resource_stockpile_to_variable = { resource = trade variable = sh142_old_trade }'
    need(text.count(snapshot)==1,'Review preflight snapshot')
    text = text.replace(snapshot, snapshot+r'''
   if = {
    limit = { check_variable = { which = sh142_bid value = 8 } }
    if = {
     limit = { count_neighbor_country = { count = 1 limit = { root = { has_country_flag = sh_w142_review@prev } } } }
     every_neighbor_country = {
      limit = { root = { has_country_flag = sh_w142_review@prev } }
      root = { set_timed_country_flag = { flag = sh150_before@prev days = 1 } }
      log = "SIHAI150 PREFLIGHT before \\[Root.GetName] / \\[This.GetName]"
      if = {
       limit = { root = { sh_mode30_inputs = yes sh_mode30_civil = no } }
       log = "SIHAI150 PREFLIGHT preparing \\[Root.GetName] / \\[This.GetName]"
      }
     }
    }
    else = { log = "SIHAI150 PREFLIGHT unbound_before" }
   }''')
    # A paid purchase and a completed hull in the same active case are
    # stronger than a country-name join. Neither reveals the ordering date.
    for good in ('alloys', 'food'):
        paid = 'log = "SIHAI142 NAVY paid '+good+r' country=\\[Root.GetName]"'
        need(text.count(paid) == 1, 'Review naval receipt '+good)
        text = text.replace(paid, paid+'''
    if = {
     limit = {
      check_variable = { which = sh142_bid value = 1 }
      has_country_flag = sh_refit28_build
      has_country_flag = sh_refit64_typed
     }
     set_timed_country_flag = { flag = sh143_obs_paid days = 90 }
     log = "SIHAI143 NAVY funded '''+good+''' country=[Root.GetName]"
    }''')
    # Read the chosen neighbour in the same purchase that verified BOTH
    # stock deltas. No inference from names/dates or from a ship launch.
    # Keep an unbound receipt if stamps are absent or no longer unique.
    for good in ('alloys','food','minerals'):
        receipt = 'log = "SIHAI142 NAVY paid '+good+r' country=\\[Root.GetName]"'
        need(text.count(receipt)==1, 'Missing paid receipt for '+good)
        # Observe the same confirmed primary material, before core review
        # can change the mandate. Stock reaching the target is not a release.
        handoff = reserve_receipt(good)
        receipt_line = '     '+RECEIPT
        need(text.count(handoff) == handoff.count(receipt_line) == 1 and
             text.index(receipt) < text.index(handoff), 'Review reserve handoff '+good)
        witness = ('     log = "SIHAI227 LOT '+good+
                   r' \\[This.sh142_old_'+good+r'] \\[This.sh142_received] \\[This.sh142_old_trade] \\[This.sh142_paid] country=\\[Root.GetName]"'+'\n')
        witness += r'''     if = {
      limit = { sh166_ready = yes }
      log = "SIHAI142 NAVY reserve reached country=\\[Root.GetName]"
     }
     else = { log = "SIHAI142 NAVY reserve short country=\\[Root.GetName]" }
'''
        text = text.replace(handoff, handoff.replace(receipt_line, witness+receipt_line))
        traces = []
        for bid, kind, stamp, ttl in ((2,'muster','sh_w30_target',150), (4,'truce','sh_arm43_chosen',120),
                                      (8,'preflight','sh_w142_review',190)):
            target = 'root = { has_country_flag = '+stamp+'@prev }'
            tag = 'SIHAI149 PURCHASE '+kind+' '+good
            names = r'\\[Root.GetName] / \\[This.GetName]'
            uncertain = 'SIHAI149 PURCHASE unbound '+kind+' '+good
            if kind=='preflight':
                tag='SIHAI150 PREFLIGHT paid_'+good
                uncertain='SIHAI150 PREFLIGHT unbound_paid'
                receipt_check='has_country_flag = sh150_before@prev'
                clear=''
            else:
                receipt_check='has_country_flag = sh150_'+kind+'_case@prev'
                clear='remove_country_flag = sh150_'+kind+'_uncertain'
            traces.append(f'''
    if = {{
     limit = {{ check_variable = {{ which = sh142_bid value = {bid} }} }}
     if = {{
      limit = {{ count_neighbor_country = {{ count = 1 limit = {{ {target} }} }} }}
      every_neighbor_country = {{
       limit = {{ {target} }}
       if = {{
        limit = {{ root = {{ {receipt_check} }} }}
        root = {{
         set_timed_country_flag = {{ flag = sh150_{kind}_paid@prev days = {ttl} }}
         {clear}
        }}
        log = "{tag} {names}"
       }}
       else = {{ log = "{uncertain}" }}
      }}
     }}
     else = {{ log = "{uncertain}" }}
    }}''')
        text=text.replace(receipt,receipt+''.join(traces))
    # The player mod never reads or writes this diagnostic flag. It can be
    # consumed at most once per payment, including a two-loss case.
    path = mod/'events/sihai_refit.txt'
    cases = path.read_text(encoding='utf-8')
    for receipt in ('SIHAI141 REFIT partial in priority', 'SIHAI REFIT same family launched in priority'):
        marker = 'log = "'+receipt+' country=[This.GetName]'
        need(cases.count(marker) == 1, 'Review active replacement callback')
        cases = cases.replace(marker, '''if = {
                    limit = { has_country_flag = sh143_obs_paid }
                    remove_country_flag = sh143_obs_paid
                    log = "SIHAI143 NAVY received country=[This.GetName] hull=[Root.GetName]"
                }
                '''+marker)
    path.write_text(cases, encoding='utf-8')
    text = text.replace(tail, '''  if = {
   limit = { check_variable = { which = sh142_bid value = 8 } }
   every_neighbor_country = {
    limit = { root = { has_country_flag = sh150_before@prev } }
    root = { remove_country_flag = sh150_before@prev }
   }
  }
  if = {
   limit = { NOT = { check_variable = { which = stellarai_market_strategic_done value = 1 } } }
   if = {
    limit = { check_variable = { which = sh142_bid value = 10 } }
    if = {
     limit = { is_variable_set = sh142_old_trade }
     log = "SIHAI142 NAVY reserve no_deal country=[Root.GetName]"
    }
    else = {
     log = "SIHAI142 NAVY reserve no_snapshot country=[Root.GetName]"
     if = { limit = { stellarai_foundation_ready = no } log = "SIHAI227 HOLD foundation country=\\\\[Root.GetName]" }
     else_if = { limit = { stellarai_war_economy_sustainable = no } log = "SIHAI227 HOLD upkeep country=\\\\[Root.GetName]" }
     else_if = { limit = { stellarai_basic_econ_recovery_needed = yes } log = "SIHAI227 HOLD recovery country=\\\\[Root.GetName]" }
     else_if = { limit = { OR = { has_deficit = volatile_motes has_deficit = exotic_gases has_deficit = rare_crystals } } log = "SIHAI227 HOLD rare country=\\\\[Root.GetName]" }
     else = { log = "SIHAI227 HOLD unknown country=\\\\[Root.GetName]" }
    }
   }
   if = {
    limit = { is_variable_set = sh142_old_trade }
    log = "SIHAI142 NAVY waiting no_deal country=[Root.GetName]"
   }
   else = { log = "SIHAI142 NAVY waiting no_snapshot country=[Root.GetName]" }
  }
'''+tail)
    naval.write_text(text, encoding='utf-8')


def trace_delivery(mod):
    """Use the original decision's object, never a later name or a new order.

    .499 has a ship ROOT. Country-root budget triggers would always fail in
    owner scope here. Check only the still-live case, its peer and publicly
    visible interruptions. A ship can have been queued before the purchase.
    """
    def insert(path, marker, code, *, after=False):
        text = path.read_text(encoding='utf-8')
        need(text.count(marker)==1 and code.count('{')==code.count('}'),
             'Review delivery trace '+marker)
        body = marker+'\n'+code if after else code+'\n'+marker
        path.write_text(text.replace(marker,body),encoding='utf-8')

    effects = mod/'common/scripted_effects'
    peace = mod/'events/sihai_peace.txt'
    plan = effects/'sihai_plan.txt'
    for kind, file, stamp, peer, days in (
        ('muster',plan,'sh_w30_target','prev',150),
        ('truce',effects/'sihai_peace.txt','sh_arm43_chosen','from',120),
    ):
        grant = 'sh_w30_ship' if kind=='muster' else 'sh_arm43_ready'
        prefix = 'sh150_'+kind
        # A new grant must never inherit a prior grant's receipt, even if
        # both grants concern the very same neighbour.
        insert(file,f'set_timed_country_flag = {{ flag = {grant} days = {days} }}',f'''
            remove_country_flag = {prefix}_paid@{peer}
            remove_country_flag = {prefix}_uncertain
            set_timed_country_flag = {{ flag = {prefix}_case@{peer} days = {days} }}
        ''',after=True)
        target = 'root.owner = { has_country_flag = '+stamp+'@prev }'
        checks = ('sh_w81_authorized = yes NOT = { has_country_flag = sh_posture42_hold } '
                  'has_claim = prev NOR = { has_truce = prev has_defensive_pact = prev '
                  'has_non_aggression_pact = prev is_in_federation_with = prev '
                  'has_commercial_pact = prev has_research_agreement = prev }'
                  if kind=='muster' else 'is_subject = no sh_arm149_principal = yes')
        key = 'SIHAI150 DELIVERY '+kind+' '
        names = '[Root.Owner.GetName] / [This.GetName]'
        # Evaluate in .499 immediately before the existing one-shot release.
        # Only the delivery meeting the fleet threshold ends the bid. Its origin is unknown.
        insert(peace,'                remove_country_flag = '+grant,f'''
                if = {{
                    limit = {{ count_neighbor_country = {{ count = 1 limit = {{ {target} }} }} }}
                    every_neighbor_country = {{
                        limit = {{ {target} }}
                        if = {{
                            limit = {{ root.owner = {{ NOT = {{ has_country_flag = {prefix}_case@prev }} }} }}
                            log = "{key}unbound"
                        }}
                        else_if = {{
                            limit = {{
                                NOT = {{ root.owner = {{
                                    is_at_war = no has_communications = prev
                                    NOT = {{ has_country_flag = {prefix}_uncertain }}
                                    {checks}
                                }} }}
                            }}
                            log = "{key}uncertain {names}"
                        }}
                        else_if = {{
                            limit = {{ root.owner = {{ has_country_flag = {prefix}_paid@prev }} }}
                            log = "{key}after_payment {names}"
                        }}
                        else = {{ log = "{key}no_receipt {names}" }}
                        root.owner = {{
                            remove_country_flag = {prefix}_paid@prev
                            remove_country_flag = {prefix}_case@prev
                        }}
                    }}
                }}
                else = {{ log = "{key}unbound" }}
        ''')

    # The 180-day reconsideration is not a muster grant. Inspect its own
    # receipt separately, after .9801 verified the original pair and wait.
    insert(plan,'set_timed_country_flag = { flag = sh_w142_review@prev days = 190 }',
           '                            remove_country_flag = sh150_preflight_paid@prev',after=True)
    for status, label in (('preempted','preempted'),('target invalid','invalid'),
                          ('unready','unready'),('resumed','resumed')):
        insert(mod/'events/sihai_national71.txt','                log = "SIHAI98 MUSTER '+status+' ',f'''
                if = {{
                    limit = {{ exists = from has_country_flag = sh150_preflight_paid@from }}
                    remove_country_flag = sh150_preflight_paid@from
                    log = "SIHAI150 PREFLIGHT {label} [Root.GetName] / [From.GetName]"
                }}''')


def trace_vote198(vote):
    # Enter ROOT from the selected neighbour for the assessment. Keep
    # the original ROOT -> random_list entry intact for the draw itself.
    need(vote.count('sh198_caution = yes')==vote.count('sh198_opening = yes')==1,
         'Review treaty modifiers in the muster vote')
    pair=r'\\[Root.GetName] / \\[Prev.GetName]'
    assessment=f'''            root = {{
                if = {{ limit = {{ sh198_caution = yes }} log = "SIHAI198 ASSESS caution {pair}" }}
                else_if = {{ limit = {{ sh198_opening = yes }} log = "SIHAI198 ASSESS opening {pair}" }}
                else_if = {{ limit = {{ sh_trend_fresh = {{ PEER = prev INTEL = diplomatic_pacts }} }} log = "SIHAI198 ASSESS neutral {pair}" }}
                else = {{ log = "SIHAI198 ASSESS unknown {pair}" }}
            }}
'''
    # Missing flags in the 38 branch are unconfirmed, never a decline.
    commit='sh_mode30_enter = { CODE = 4 }'
    defer=r'log = "SIHAI98 MUSTER deferred \\[This.GetName] / \\[Prev.GetName]"'
    decline=r'62 = { log = "SIHAI MUSTER declined \\[This.GetName]"'
    need(vote.count(commit)==vote.count(defer)==vote.count(decline)==1,
         'Review muster vote outcomes')
    vote=vote.replace(commit,commit+f'''
                            if = {{ limit = {{ has_country_flag = sh_w30_target@prev sh_mode30_muster = yes }} log = "SIHAI198 VOTE commit {pair}" }}''')
    vote=vote.replace(defer,defer+f'''
                            if = {{ limit = {{ has_country_flag = sh_w142_review@prev has_country_flag = sh_w98_wait }} log = "SIHAI198 VOTE defer {pair}" }}''')
    return assessment, vote.replace(decline,decline+f' log = "SIHAI198 VOTE decline {pair}"')


def trace_conquest(mod):
    # Count actual failed calls only, before any selector or budget runs.
    # A country has exactly one outcome per .125, including existing eligible.
    event=mod/'events/sihai_plan.txt'
    text=event.read_text()
    call='            sh_w30_plan = yes\n        }'
    need(text.count(call)==1 and 'sh_mode30_alarm = no sh_urgent_front = no' in text,
         'Review annual war hearing')
    outer=first_reason([
        ('alarm','OR = { sh_mode30_alarm = yes sh_urgent_front = yes }'),
        ('forecast','is_difficulty > 3 sh_risk46 = { MONTHS = 24 }'),
    ],'SIHAI145 HEARING','other_outer')
    # The annual direction is chosen *after* the muster report. Check the
    # actual first-claim pool at nomination, before the one random draw.
    # No diplomatic-bloc inspection outside the guarded gameplay predicate.
    nominate='            sh_w130_nominate = yes'
    need(text.count(nominate)==1, 'Review first-claim nomination timing')
    reasons=first_reason([
        ('rest','root = { has_country_flag = sh_w130_rest@prev }'),
        ('relations','sh_w130_open = no'),
        ('mandate','root = { sh_w89_mandate = no }'),
        ('style','root = { sh_claim103_style = no }'),
        ('fleet_unknown','root = { NOT = { sh_trend_fresh = { PEER = prev INTEL = relative_fleet } } }'),
        ('no_advantage','root = { relative_power = { who = prev category = fleet value <= equivalent } }'),
        ('traditional','root = { OR = { has_rival = prev relative_power = { who = prev category = fleet value = overwhelming } } }'),
        ('no_frontier','root = { NOT = { has_country_flag = sh_aim31_edge } }'),
        ('aid','root = { has_country_flag = sh_aid28_proven@prev }'),
        ('pacts_unknown','root = { NOT = { sh_trend_fresh = { PEER = prev INTEL = diplomatic_pacts } } }'),
        ('support','root = { NOT = { sh_claim108_initiative = { PEER = prev } } }'),
        ('bilateral','sh_claim70_response = no'),
        ('treasury','root = { sh_w130_means = no }'),
    ],'SIHAI285 CHECK','eligible').replace('country=[Root.GetName]','[Root.GetName] / [This.GetName]')
    probe='''            every_neighbor_country = {
                limit = {
                    is_country_type = default
                    has_communications = root
                    root = {
                        has_communications = prev
                        NOR = { has_claim = prev has_country_flag = sh_incoming_claim@prev }
                    }
                }
''' + reasons + '\n            }\n'
    text=text.replace(nominate,probe+nominate)
    event.write_text(text.replace(call,call+'\n        else = {\n'+outer+'\n        }'))
    # Record the real candidate pool at the original evaluation, with no draw.
    p=mod/'common/scripted_effects/sihai_plan.txt'
    s=p.read_text()
    plan=block(s,'^sh_w30_plan')
    need(plan.endswith('}') and plan.count('SIHAI89 MUSTER eligible')==1 and
         plan.rstrip().endswith('remove_country_flag = sh_w130_drawn\n    }\n}'),
         'Review annual selection outcomes')
    inner=first_reason([
        ('war','is_at_war = yes'),
        ('civil','sh_mode30_civil = no'),
        ('institution','OR = { sh_028_active = no is_difficulty < 3 is_nomadic = yes is_homicidal = yes is_pacifist = yes }'),
        ('mandate','sh_w89_mandate = no'),
        ('navy','used_naval_capacity_percent < 0.45'),
        ('yard','sh150_muster_yard = no'),
        ('finances','OR = { sh_treasury = no sh_rationing = yes sh_risk46 = { MONTHS = 12 } }'),
        ('readiness','sh_w98_base = no'),
        ('stock','sh_w98_consider = no'),
        ('busy','OR = { sh_free = no sh_task290_busy = yes }'),
        ('cooldown','OR = { has_country_flag = sh_w30_rest has_country_flag = sh_w98_wait has_country_flag = sh_strategy_rest }'),
        ('authority','sh201_mandate = no'),
    ],'SIHAI145 HEARING','other_inner')
    s=s.replace(plan,plan[:-1]+'    else = {\n'+inner.replace('[',chr(92)*2+'[')+'\n    }\n}')
    marker='        random_neighbor_country = {\n            limit = { sh_w30_contact = yes }'
    need(s.count(marker)==1,'Review conquest selector')
    checks={
        'no_claim':'root = { NOT = { has_claim = prev } }',
        'truce':'root = { has_truce = prev }',
        'agreement':'root = { OR = { has_country_flag = sh121_oath@prev is_guaranteeing = prev has_non_aggression_pact = prev has_research_agreement = prev has_commercial_pact = prev has_defensive_pact = prev is_in_federation_with = prev } }',
        'no_fleet_report':'root = { NOT = { sh_trend_fresh = { PEER = prev INTEL = relative_fleet } } }',
        'outgunned':'root = { relative_power = { who = prev category = fleet value < equivalent } }',
        'equal_nonfrontier':'root = { NOT = { has_country_flag = sh_aim31_edge } relative_power = { who = prev category = fleet value = equivalent } }',
        'stellar_balance':'root = { NOT = { sh_w145_viable = { PEER = prev } } }',
        'illegal':'root = { NOT = { can_declare_war = { target = prev attacker_war_goal = wg_conquest } } }',
        'eligible':'sh_w30_contact = yes',
    }
    probe='        every_neighbor_country = {\n            limit = { is_country_type = default has_communications = root root = { has_communications = prev } }\n'
    for pos,(label,test) in enumerate(checks.items()):
        probe+='            '+('if' if pos==0 else 'else_if')+' = { limit = { '+test+' } log = "SIHAI129 POOL '+label+' [Root.GetName] / [This.GetName]"'
        if label == 'no_fleet_report':
            # Observe both views at the actual decision date. The reverse
            # perspective is exclusively diagnostic and never stored in-game.
            probe+='''
                if = { limit = { sh_w30_contact = yes } log = "SIHAI164 INTEL conflict [Root.GetName] / [This.GetName]" }
                else = {
                    if = { limit = { root = { has_stale_intel = { who = prev intel = relative_fleet } } }
                        log = "SIHAI164 INTEL stale [Root.GetName] / [This.GetName]" }
                    else = { log = "SIHAI164 INTEL missing [Root.GetName] / [This.GetName]" }
                    if = { limit = { sh_trend_fresh = { PEER = root INTEL = relative_fleet } }
                        log = "SIHAI164 REVERSE fresh [Root.GetName] / [This.GetName]" }
                    else_if = { limit = { has_stale_intel = { who = root intel = relative_fleet } }
                        log = "SIHAI164 REVERSE stale [Root.GetName] / [This.GetName]" }
                    else = { log = "SIHAI164 REVERSE missing [Root.GetName] / [This.GetName]" }
                }
           '''
        probe+=' }\n'
    probe+='            else = { log = "SIHAI129 POOL motive_or_cost [Root.GetName] / [This.GetName]" }\n        }\n'
    # Recheck only the selected neighbour, with THIS and ROOT unchanged.
    # Use the installed gate (including Stellar), minus just the new motive.
    folder=mod/'common/scripted_triggers'
    gate=block((folder/'sihai_plan.txt').read_text(encoding='utf-8-sig'),'^sh_w30_contact')
    need('sh_trend_fresh={PEER=prevINTEL=relative_fleet}' in compact(gate),
         'Review live intelligence condition for the mobilisation observer')
    arm='sh150_frontier_interest = { PEER = prev }'
    need(gate.count(arm)==1,'Review frontier interest in contact gate')
    former=gate.replace('sh_w30_contact','sh_watch150_former_contact',1).replace(arm,'')
    with (folder/'sihai_watch150.txt').open('x',encoding='utf-8') as f:
        f.write(former+'\n')
    choice='            root = {\n                random_list = {\n                    38 = {'
    need(s.count(choice)==1 and s.index(choice)>s.index(marker),'Review frontier target scope')
    trace=r'''            if = {
                limit = { sh_watch150_former_contact = no }
                log = "SIHAI150 FRONTIER additional \\[Root.GetName] / \\[This.GetName]"
            }
            else = { log = "SIHAI150 FRONTIER existing \\[Root.GetName] / \\[This.GetName]" }
'''
    if 'sh198_' in plan:
        vote=block(plan,'random_list')
        need(s.count(vote)==1,'Review selected muster vote')
        assessment, annotated=trace_vote198(vote)
        trace+=assessment
        s=s.replace(vote,annotated)
    s=s.replace(choice,trace+choice)
    p.write_text(s.replace(marker,probe.replace('[',chr(92)*2+'[')+marker))


def trace_subject(mod):
    # Only on an existing annual review of a known direct subject/overlord.
    p=mod/'events/sihai_vassals79.txt'
    text=p.read_text()
    at='root.overlord = { log = "SIHAI117 VER review [Root.GetName] / [This.GetName]" }'
    need(text.count(at)==1,'Review agreement diagnostic scope')
    rows=["if = {", "limit = { sh_028_active = yes }"]
    for condition,yes,no in (
        ('has_loyalty < 0','negative','nonnegative'),
        ('has_monthly_loyalty < 0','declining','not_declining'),
        ('has_truce = root.overlord','truce','no_truce'),
        ('can_declare_war = { target = root.overlord attacker_war_goal = wg_independence }','allowed','blocked'),
        ('sh_trend_fresh = { PEER = root.overlord INTEL = relative_fleet }','current','unknown'),
    ):
        rows.append('if = { limit = { '+condition+' } log = "SIHAI120 SUBJECT '+yes+' PAIR" }')
        rows.append('else = { log = "SIHAI120 SUBJECT '+no+' PAIR" }')
    rows.extend([
        'if = { limit = { sh_trend_fresh = { PEER = root.overlord INTEL = relative_fleet } }',
        'if = { limit = { relative_power = { who = root.overlord category = fleet value > equivalent } } log = "SIHAI120 SUBJECT stronger PAIR" }',
        'else_if = { limit = { relative_power = { who = root.overlord category = fleet value < equivalent } } log = "SIHAI120 SUBJECT weaker PAIR" }',
        'else = { log = "SIHAI120 SUBJECT equivalent PAIR" }', '}', '}'])
    report='\n        '.join(rows).replace('PAIR','[Root.GetName] / [Root.Overlord.GetName]')
    need(report.count('{')==report.count('}'),'Subject observation imbalance')
    p.write_text(text.replace(at,at+'\n        '+report))


def trace_commitments(mod, selector, watch):
    """Read the live gate and the same selector without that gate at admission."""
    name = 'stellarai_fleet_readiness_focus'
    for reason, gate in (('truce', 'sh149_after_truce'), ('muster', 'sh149_muster')):
        other = 'sh_watch149_without_'+reason
        arm = gate+' = yes'
        need(selector.count(name)==1 and selector.count(arm)==1,
             'Review fleet readiness branch '+reason)
        watch.write(selector.replace(name, other).replace(arm, '')+'\n')

        def note(state):
            # Keep both readings on one line even if the game stops abruptly.
            key = 'SIHAI149 NAVY '+reason+' '+state
            return ('if = { limit = { sh149_commit = yes } log = "'+key+' factor country=[Root.GetName]" } '
                    'else = { log = "'+key+' base country=[Root.GetName]" }')

        snapshot = f'''
            if = {{
                limit = {{ {gate} = no }}
                if = {{ limit = {{ {other} = yes }} {note('other')} }}
                else = {{ {note('gated')} }}
            }}
            else_if = {{ limit = {{ {name} = no }} {note('inconsistent')} }}
            else_if = {{ limit = {{ {other} = yes }} {note('overlap')} }}
            else = {{ {note('additional')} }}
        '''
        need(snapshot.count('{')==snapshot.count('}'), 'Unbalanced fleet priority trace')
        if reason == 'truce':
            p = mod/'common/scripted_effects/sihai_peace.txt'
            text = p.read_text(encoding='utf-8')
            marker = 'set_timed_country_flag = { flag = sh_arm43_ready days = 120 }'
            need(text.count(marker)==1 and text.count('SIHAI ARM ship priority ')==1,
                 'Review truce priority grant')
            # Scripted effects expand names twice, unlike country events.
            p.write_text(text.replace(marker, marker+snapshot.replace('[',chr(92)*2+'[')), encoding='utf-8')
        else:
            # The objective log precedes entry to mode 4. Sample both votes
            # after entry and before the optional strategic refresh, even
            # when that refresh is ineligible. Do not count wartime rallies.
            # Record only the intersection changed in the alloy budget.
            # This admission snapshot is not an observed spend or order.
            snapshot += '''
            if = {
                limit = {
                    stellarai_alloy_navy = yes
                    sh149_muster = yes
                    stellarai_expansion_phase = yes
                    NOT = { stellarai_opportunity_ready = yes }
                }
                if = {
                    limit = { OR = { has_valid_civic = civic_machine_terminator stellarai_militant_pressure = yes } }
                    log = "SIHAI157 MUSTER militant country=[Root.GetName]"
                }
                else_if = {
                    limit = { is_machine_empire = yes }
                    log = "SIHAI157 MUSTER machine country=[Root.GetName]"
                }
                else = { log = "SIHAI157 MUSTER ordinary country=[Root.GetName]" }
            }
            '''
            marker = 'if = { limit = { sh_mode30_muster = yes has_country_flag = sh_w30_muster } sh_rally48_try = yes }'
            for path in ('events/sihai_plan.txt', 'events/sihai_national71.txt'):
                p = mod/path
                text = p.read_text(encoding='utf-8')
                need(text.count(marker)==1, 'Review muster admission in '+path)
                p.write_text(text.replace(marker, marker.replace('sh_rally48_try = yes',snapshot+'sh_rally48_try = yes')),
                             encoding='utf-8')


def trace_navy(mod):
    # Isolated diagnostics only. No changes to AI state or player package.
    # A read-only annual census independent of operation selection. Each
    # direction uses its own intelligence, never a foreign fleet comparison.
    with (mod/'common/on_actions/sihai_views123.txt').open('x') as f:
        f.write("on_yearly_pulse_country = { events = { sihaiwatch120.3 } }\n")
    with (mod/'events/sihai_views123.txt').open('x') as f:
        f.write("""namespace = sihaiwatch120
country_event = {
    id = sihaiwatch120.3
    hide_window = yes
    is_triggered_only = yes
    trigger = { sh_active = yes }
    immediate = {
        every_relation = {
            limit = { is_country_type = default has_communications = root }
            if = { limit = { root = { is_neighbor_of = prev } } log = "SIHAI123 EDGE near [Root.GetName] / [This.GetName]" }
            else = { log = "SIHAI123 EDGE far [Root.GetName] / [This.GetName]" }
            if = {
                limit = { root = { is_neighbor_of = prev } }
                root = {
                    if = {
                        limit = {
                            is_at_war = no
                            stellarai_knows_fleet_strength = { OTHER = prev }
                            stellarai_allies_too_strong = { OTHER = prev }
                        }
                        log = "SIHAI129 WAR coalition_risk [Root.GetName] / [Prev.GetName]"
                    }
                    if = { limit = { has_claim = prev } log = "SIHAI129 WAR claim [Root.GetName] / [Prev.GetName]" }
                    if = { limit = { has_truce = prev } log = "SIHAI129 WAR truce [Root.GetName] / [Prev.GetName]" }
                    if = { limit = { has_country_flag = sh_w30_target@prev has_country_flag = sh_w30_committed } log = "SIHAI129 WAR committed [Root.GetName] / [Prev.GetName]" }
                    if = { limit = { OR = { has_non_aggression_pact = prev has_defensive_pact = prev is_in_federation_with = prev has_commercial_pact = prev has_research_agreement = prev } } log = "SIHAI129 WAR pact [Root.GetName] / [Prev.GetName]" }
                    if = {
                        limit = { sh_trend_fresh = { PEER = prev INTEL = relative_fleet } }
                        if = { limit = { relative_power = { who = prev category = fleet value > equivalent } } log = "SIHAI129 WAR stronger [Root.GetName] / [Prev.GetName]" }
                        else_if = { limit = { relative_power = { who = prev category = fleet value < equivalent } } log = "SIHAI129 WAR weaker [Root.GetName] / [Prev.GetName]" }
                        else = { log = "SIHAI129 WAR parity [Root.GetName] / [Prev.GetName]" }
                    }
                }
            }
""")
        for axis in ('relative_fleet','diplomatic_pacts'):
            f.write('            if = { limit = { root = { sh_trend_fresh = { PEER = prev INTEL = '+axis+' } } } log = "SIHAI123 '+axis+' fresh [Root.GetName] / [This.GetName]" }\n')
            f.write('            else_if = { limit = { root = { has_stale_intel = { who = prev intel = '+axis+' } } } log = "SIHAI123 '+axis+' stale [Root.GetName] / [This.GetName]" }\n')
            f.write('            else = { log = "SIHAI123 '+axis+' missing [Root.GetName] / [This.GetName]" }\n')
        f.write("        }\n    }\n}\n")
    pulse=mod/'events/sihai.txt'
    text=pulse.read_text()
    marker='                sh_mode30_tick = yes'
    need(text.count(marker)==1,'Review country pulse')
    text=text.replace(marker,marker+"""
                if = {
                    limit = { has_country_flag = sh_mask80_cast }
                    if = { limit = { used_naval_capacity_percent < 0.25 } log = "SIHAI120 NAVY under25 [This.GetName]" }
                    else_if = { limit = { used_naval_capacity_percent < 0.60 } log = "SIHAI120 NAVY under60 [This.GetName]" }
                    else_if = { limit = { used_naval_capacity_percent < 0.85 } log = "SIHAI120 NAVY under85 [This.GetName]" }
                    else = { log = "SIHAI120 NAVY at_least85 [This.GetName]" }
                    if = { limit = { is_at_war = yes } log = "SIHAI120 NAVY war [This.GetName]" }
                    if = { limit = { sh_guard61_yard = no } log = "SIHAI120 NAVY yard_gate_failed [This.GetName]" }
                }""")
    # Evaluate the prior selector independently so overlap is not credited to Sihai.
    prior=(mod/'common/scripted_triggers/stellarai_reactive_triggers.txt').read_text()
    start=prior.index('stellarai_fleet_readiness_focus = {')
    end=prior.index('\n}',start)+2
    original=prior[start:end]
    need(original.count('sh128_alarm = yes')==1 and original.count('sh132_dispatch = yes')==1,
         'Review fleet selector')
    with (mod/'common/scripted_triggers/sihai_watch123.txt').open('x') as f:
        f.write(original.replace('stellarai_fleet_readiness_focus','sh_watch123_other').replace('sh128_alarm = yes','')+'\n')
        f.write(original.replace('stellarai_fleet_readiness_focus','sh_watch132_other').replace('sh132_dispatch = yes','')+'\n')
        trace_commitments(mod, original, f)
    # This is a short-lived proposal. Sample it on the day of the actual
    # reply, not at the next quarterly survey after it may have expired.
    warning=mod/'common/scripted_effects/sihai_dispatch.txt'
    grant='log = "SIHAI132 DISPATCH granted"'
    evidence=warning.read_text()
    need(evidence.count(grant)==1,'Review allied warning response')
    warning.write_text(evidence.replace(grant,grant+"""
            if = { limit = { sh132_dispatch = no } log = "SIHAI132 DISPATCH gated" }
            else_if = { limit = { sh_watch132_other = yes } log = "SIHAI132 DISPATCH overlap" }
            else_if = { limit = { stellarai_fleet_readiness_focus = yes } log = "SIHAI132 DISPATCH additional" }
            else = { log = "SIHAI132 DISPATCH inconsistent" }"""))
    # The delivery hook only runs on the higher difficulties. Keep even a
    # completed ship separate from attribution to an earlier warning.
    ships=mod/'events/sihai_dispatch.txt'
    receipt='log = "SIHAI DISPATCH domestic hull observed [This.GetName]"'
    deliveries=ships.read_text()
    need(deliveries.count(receipt)==1,'Review warning delivery scope')
    ships.write_text(deliveries.replace(receipt,receipt+"""
                if = { limit = { has_country_flag = sh_dispatch28_fund } log = "SIHAI132 DISPATCH first_during" }
                else = { log = "SIHAI132 DISPATCH first_before" }"""))
    text=text.replace(marker,marker+"""
                if = {
                    limit = { has_country_flag = sh_any_assessment }
                    if = { limit = { sh159_ports = yes } log = "SIHAI123 NAVY ports [This.GetName]" }
                    else_if = { limit = { sh159_patrol = yes } log = "SIHAI123 NAVY patrol [This.GetName]" }
                    else_if = { limit = { is_pacifist = yes } log = "SIHAI123 NAVY pacifist [This.GetName]" }
                    else_if = { limit = { is_militarist = yes }
                        if = { limit = { sh_intel123_rearm = no } log = "SIHAI123 NAVY gated [This.GetName]" }
                        else_if = { limit = { sh128_ship_bias = yes }
                            if = { limit = { sh128_weaker = yes } log = "SIHAI123 NAVY disadvantage [This.GetName]" }
                            else = { log = "SIHAI123 NAVY routine [This.GetName]" }
                        }
                        else_if = {
                            limit = {
                                sh128_alarm = no sh132_dispatch = no
                                OR = { has_country_flag = sh_w30_hold sh_posture42_hold = yes }
                            }
                            log = "SIHAI123 NAVY paused [This.GetName]"
                        }
                        else_if = { limit = { sh_watch123_other = yes } log = "SIHAI123 NAVY overlap [This.GetName]" }
                        else_if = { limit = { stellarai_fleet_readiness_focus = yes } log = "SIHAI123 NAVY additional [This.GetName]" }
                    }
                }""")
    pulse.write_text(text)
    with (mod/'common/on_actions/sihai_watch120.txt').open('x') as f:
        f.write("""on_ship_built = { events = { sihaiwatch120.1 } }
on_ship_destroyed_victim = { events = { sihaiwatch120.2 } }
""")
    with (mod/'events/sihai_watch120.txt').open('x') as f:
        f.write("""namespace = sihaiwatch120
ship_event = {
    id = sihaiwatch120.1
    hide_window = yes
    is_triggered_only = yes
    trigger = {
        exists = owner
        owner = { OR = { has_country_flag = sh_mask80_cast has_country_flag = sh_any_assessment } sh_028_active = yes }
        sh_refit28_own = { COUNTRY = root.owner }
    }
    immediate = {
        if = { limit = { owner = { has_country_flag = sh_mask80_cast } } log = "SIHAI120 NAVY built [Root.Owner.GetName] / [Root.GetName]" }
        if = { limit = { owner = { has_country_flag = sh_any_assessment } } log = "SIHAI123 NAVY built [Root.Owner.GetName] / [Root.GetName]" }
    }
}
country_event = {
    id = sihaiwatch120.2
    hide_window = yes
    is_triggered_only = yes
    trigger = {
        has_country_flag = sh_mask80_cast
        sh_028_active = yes
        exists = fromfrom
        fromfrom = { sh_refit28_own = { COUNTRY = root } }
    }
    immediate = {
        log = "SIHAI120 NAVY lost [Root.GetName] / [FromFrom.GetName]"
        # Victim callback supplies the combatant owner, not necessarily
        # a belligerent. Never infer the other side from an active war.
        if = {
            limit = { exists = from exists = fromfrom.solar_system }
            fromfrom.solar_system = {
                log = "SIHAI167 LOSS [Root.GetName] / [From.GetName] / [This.GetName]"
            }
        }
        else = { log = "SIHAI167 LOSS unresolved" }
    }
}
""")

def trace_support(dest):
    p=dest/'mod/sihai_collection_462/events/covert_support_events.txt'
    original=p.read_bytes()
    result=aid_trace(original.decode('utf-8'))
    need(result.count('{')==result.count('}'),'CCO trace imbalance')
    p.write_bytes(result.encode('utf-8'))


def trace_probe(mod):
    """Observe each existing operation callback without taking action."""
    import re
    from evidence_inquiry import trace_context
    events=mod/'events'
    p=events/'sihai_operation92.txt'
    text=trace_context(mod,p.read_text())
    kinds=re.findall(r'has_espionage_type = (\w+) } log = "SIHAI117 TYPE (\w+)"',text)
    need(len(kinds)==6,'Review probe types')
    def logs(phase):
        pair='[Root.Owner.GetName] / [This.GetName]'
        lines=['if = { limit = { sh86_link = yes }']
        for kind,label in kinds:
            lines.append('if = { limit = { has_espionage_type = '+kind+' } spynetwork.target = { log = "SIHAI122 OP '+phase+'_'+label+' '+pair+'" } }')
        if phase == 'created':
            # Match the real network and current pair before sh86_observe
            # consumes a mandate. Creation does not prove which weight won.
            lines.append('if = { limit = { has_espionage_type = operation_gather_information '
                         'spynetwork = { sh166_verify = yes } } spynetwork.target = { '
                         'log = "SIHAI166 PROBE country=[Root.Owner.GetName] target=[This.GetName]" } }')
        for axis in ('relative_fleet','diplomatic_pacts'):
            lines.append('if = { limit = { owner = { sh_trend_fresh = { PEER = root.spynetwork.target INTEL = '+axis+' } } } spynetwork.target = { log = "SIHAI122 VIEW '+phase+'_'+axis+'_fresh '+pair+'" } }')
            lines.append('else = { spynetwork.target = { log = "SIHAI122 VIEW '+phase+'_'+axis+'_unknown '+pair+'" } }')
        lines.append('} else = { log = "SIHAI122 OP '+phase+'_unresolved" }')
        return '\n'.join(lines)
    at='sh86_observe = yes'
    need(text.count(at)==1,'Review creation')
    p.write_text(text.replace(at,logs('created')+'\n'+at))
    p=events/'sihai_covert78.txt'
    text=p.read_text()
    for n,phase in ((2,'chapter'),(3,'finished'),(4,'cancelled')):
        i=text.index('id = sihaicovert.'+str(n)+'\n')
        j=text.index('\n}',i)
        part=text[i:j]
        need(part.count(at)==1,'Review '+phase)
        text=text[:i]+part.replace(at,logs(phase)+'\n'+at)+text[j:]
    need(text.count('{')==text.count('}'),'Probe trace imbalance')
    p.write_text(text)


def first_reason(checks, prefix, fallback):
    """Exactly one observation. Do not run another random selector."""
    rows=[]
    for name,condition in checks:
        branch='else_if' if rows else 'if'
        rows.append(f'{branch} = {{ limit = {{ {condition} }} log = "{prefix} {name} country=[Root.GetName]" }}')
    rows.append(f'else = {{ log = "{prefix} {fallback} country=[Root.GetName]" }}')
    return '\n'.join(rows)


def trace_inquiry_targets(mod):
    """Observe the live inquiry branch inside network selection, not just operation scoring."""
    from prepare_inquiry95 import PEACE, SPECIAL_INQUIRY, STRATEGIES
    live='has_spynetwork_flag = sh86_bid_probe sh78_live = yes sh78_probe = yes'
    dedicated='sh78_live = yes sh86_menu = yes'
    for filename in sorted(set(PEACE)|set(SPECIAL_INQUIRY)|{'sihai_covert78.txt'}):
        file=mod/STRATEGIES/filename
        raw=file.read_bytes()
        names=PEACE.get(filename,())+SPECIAL_INQUIRY.get(filename,())
        if filename=='sihai_covert78.txt':
            names=('sh78_cold_rivalry',)
        need(file.stat().st_nlink==1 and b'SIHAI268 READ net_' not in raw,'Unsafe network observer')
        for name in names:
            strategy=block(raw.decode('utf-8-sig'),name)
            section=block(strategy,'network_weight')
            marker='log = "SIHAI268 READ net_'+name+' [This.Owner.GetName] / [This.Target.GetName]"'
            site=live
            if name=='sh78_cold_rivalry':
                # This policy also offers hostile operations. Trace only the
                # still-open gather, without altering the menu predicate.
                site=dedicated
                marker='AND = { has_spynetwork_flag = sh86_bid_probe sh78_probe = yes '+marker+' }'
            note=' OR = { '+marker+' always = yes }'
            need(section.count(site)==1 and raw.count(strategy.encode())==1,'Review target score '+name)
            traced=strategy.replace(section,section.replace(site,site+note),1)
            raw=raw.replace(strategy.encode(),traced.encode(),1)
        file.write_bytes(raw)


def inquiry_menu_witnesses(kind, before, after):
    """Trace progress through the existing tests, with no second eligibility pass."""
    pair = '[This.Owner.GetName] / [This.Target.GetName]'
    def mark(stage):
        return ('OR = { AND = { has_spynetwork_flag = sh78_nominated '
                'has_spynetwork_flag = sh86_bid_probe exists = owner exists = target '
                'owner = { has_country_flag = sh86_peer@prev.target } '
                f'log = "SIHAI282 CHECK {kind}_{stage} {pair}" }} always = yes }} ')
    entry, live = mark('entry'), mark('live')
    read = 'OR = { log = "SIHAI257 READ '+kind+' '+pair+'" always = yes } '
    # The dedicated policy checks sh78_live first. In every menu the bid and
    # live tests both precede the probe, so keep their original order.
    traced = entry + before.replace('sh78_probe = yes',live+'sh78_probe = yes')+' '+read+after
    need(traced.replace(entry,'').replace(live,'').replace(read,'')==before+' '+after,
         'Unexpected change to gather eligibility '+kind)
    return traced


def trace_pending_inquiries(mod):
    """Check the original pair during its bid, never keep a network alive."""
    events=mod/'events'
    p=events/'sihai_covert78.txt'
    existing=p.read_text()
    # Only when the original selector saw networks but none passed all
    # four checks. Each step must be satisfied by a single owned network.
    # No new random pick, no saved target, no reads of foreign networks.
    marker128='log = "SIHAI128 BLOCK no_ready_network [Root.GetName]"'
    own='exists = owner owner = { is_same_value = root }'
    criteria=[
        ('target','exists = target'), ('leader','exists = leader'),
        ('level','is_spynetwork_level >= 10'), ('power','has_available_spy_power >= 10'),
    ]
    missing=[]
    for label,term in criteria:
        own+=' '+term
        missing.append((label,'NOT = { any_spynetwork = { '+own+' } }'))
    need(existing.count(marker128)==1 and
         'limit = { '+missing[-1][1]+' } '+marker128 in existing,
         'Review the original no-ready-network condition')
    report128=first_reason(missing,'SIHAI217 NETWORK','changed')
    existing=existing.replace(marker128,marker128+'\n'+report128)
    marker='country_event = { id = sihairetry130.1 days = 241 scopes = { from = prev.target } }'
    need(existing.count(marker)==1,'Review ordinary inquiry dispatch')
    # At this point the owner has just recorded the missing intel on PREV,
    # its own nominated network. Store one short-lived diagnostic marker on
    # that network only. A passive sighting, partner request, other action
    # or rebuilt network cannot establish a matched investigation.
    # Preserve the historical observer when replaying an earlier package.
    dual = 'sh90_dual_repay' in masked((mod/'common/scripted_triggers/sihai_inquiry90.txt').read_text())
    extended = ('NOR = { has_resource = { type = influence amount > 250 } sh_inquiry_payback = yes } '
                'sh90_inquiry = yes')
    routes=(
        ('native','sh_grant28_native = { SELF = root }'),
        ('paused','OR = { NOT = { has_global_flag = sh_runtime40_ready } sh78_funded = no sh_d35_hold = yes sh_mode30_inputs = yes }'),
        ('mature','prev = { is_spynetwork_level >= 20 } sh90_inquiry = yes'),
        ('growing','sh90_inquiry = yes'),
        ('reserve','NOR = { has_resource = { type = influence amount > 250 } sh_inquiry_payback = yes }'),
        ('shared','any_spynetwork = { owner = { is_same_value = root } exists = leader sh90_case = no }'),
        ('other','always = yes'),
    )
    if dual:
        routes = routes[:2]+(('dual', extended),)+routes[2:]
    stamps=[]
    matched=[]
    for route,check in routes:
        flag='sh144_route_'+route
        branch='else_if' if stamps else 'if'
        stamps.append(branch+' = { limit = { '+check+' } '
                      'prev = { set_timed_spynetwork_flag = { flag = '+flag+' days = 240 } } '
                      'log = "SIHAI144 BID '+route+' [Root.GetName] / [Prev.Target.GetName]" }')
        matched.append(branch+' = { limit = { spynetwork = { has_spynetwork_flag = '+flag+' } } '
                       'spynetwork.target = { log = "SIHAI144 START '+route+' [Root.Owner.GetName] / [This.GetName]" } }')
    op=events/'sihai_operation92.txt'
    text=op.read_text()
    receipt='spynetwork.target = { log = "SIHAI92 CREATE nominated [Root.Owner.GetName] / [This.GetName]" }'
    need(text.count(receipt)==1 and text.index('sh86_observe = yes')<text.index(receipt)
         and 'sh144_route_' not in text+existing,'Review matching probe receipt')
    matched.append('else = { log = "SIHAI144 START untracked [Root.Owner.GetName]" }')
    record=('if = { limit = { has_espionage_type = operation_gather_information OR = { '
            'has_espionage_operation_flag = sh130_fleet@root.spynetwork.target '
            'has_espionage_operation_flag = sh130_terms@root.spynetwork.target } }\n'
            +'\n'.join(matched)+'\n}')
    op.write_text(text.replace(receipt,receipt+'\n'+record))
    # FROM is the original target. A lost network and a replacement
    # network with no bid must not be counted as the same failure.
    pair=('exists = owner owner = { is_same_value = root } '
          'exists = target target = { is_same_value = from }')
    def absent(test):
        return 'NOT = { any_spynetwork = { '+pair+' '+test+' } }'
    bid='has_spynetwork_flag = sh78_nominated has_spynetwork_flag = sh86_bid_probe'
    checks=(
        ('closed','NOT = { has_country_flag = sh130_pending }'),
        ('lost_target','NOT = { exists = from }'),
        ('inactive','sh_028_active = no'),
        ('changed','NOT = { sh130_same = { PEER = from HUMAN = sh130_human } }'),
        ('war','is_at_war = yes'),
        ('busy','is_running_espionage_operation = yes'),
        ('lost_network',absent('')),
        ('no_bid',absent(bid)),
        ('no_envoy',absent(bid+' exists = leader')),
        ('country_gate','sh78_funded = no'),
        ('pair_gate',absent(bid+' sh78_live = yes')),
        ('capacity',absent(bid+' is_spynetwork_level >= 10 has_available_spy_power >= 10')),
        ('resolved','sh_trend_fresh = { PEER = from INTEL = relative_fleet } '
                    'sh_trend_fresh = { PEER = from INTEL = diplomatic_pacts }'),
        ('inquiry_gate',absent(bid+' sh78_live = yes sh78_probe = yes')),
    )
    if dual:
        # This stamp makes zero reads distinguishable from older trials.
        stamps.append('log = "SIHAI257 OPEN ordinary [Root.GetName] / [Prev.Target.GetName]"')
        stamps.append('log = "SIHAI282 OPEN ordinary [Root.GetName] / [Prev.Target.GetName]"')
        # Resolve the first failing cost at the existing three checkpoints.
        # These are tests of terms, not proof of a grant or a purchase.
        # Reuse the country's actual proposal checks. A base-price probe
        # would mislabel a policy surcharge as a different domestic veto.
        payment = 'has_resource = { type = influence amount >= 20 }'
        monthly = 'has_monthly_income = { resource = energy value >= 4 }'
        funded = block((mod/'common/scripted_triggers/sihai_covert78.txt').read_text(), 'sh78_funded')
        if 'value:sh_operation_units|' in funded:
            import re
            price,upkeep = re.findall(r'check_variable_arithmetic\s*=\s*\{[^{}]+\}',masked(funded))
            need('operations_cost_mult|UNITS|20|' in price and 'operations_upkeep_mult|UNITS|4|' in upkeep,
                 'Review current operations fees before diagnosing a failed bid')
            payment = 'AND = { '+payment+' '+price+' }'
            monthly = 'AND = { '+monthly+' '+upkeep+' }'
        split = (
            ('price','NOT = { '+payment+' }'),
            ('energy','OR = { NOT = { has_resource = { type = energy amount >= 400 } } '
                      'NOT = { '+monthly+' } }'),
            ('shortfall','OR = { sh_runway_short = yes sh_deficit = yes sh_mode30_alarm = yes }'),
        )
        i = next(i for i,(kind,_) in enumerate(checks) if kind=='country_gate')
        checks = checks[:i]+split+checks[i:]+(
            ('native','sh_grant28_native = { SELF = root }'),
            ('paused','OR = { NOT = { has_global_flag = sh_runtime40_ready } sh_d35_hold = yes sh_mode30_inputs = yes }'),
            ('dual',extended),
            ('supplement','sh90_inquiry = yes'),
            ('reserve','NOT = { has_resource = { type = influence amount > 200 } }'),
            ('shared','count_spynetwork = { count >= 2 limit = { owner = { is_same_value = root } exists = leader } }'),
            ('repayment','NOR = { has_resource = { type = influence amount > 250 } sh_inquiry_payback = yes '
                         'any_spynetwork = { '+pair+' sh90_dual_repay = yes } }'),
        )
        # Distinguish an eligible proposal from a read of the live gather
        # modifier. Neither read is proof that the game chose this operation.
        for name,kind,before,after in (
            ('sihai_gather106','shared','has_spynetwork_flag = sh86_bid_probe sh78_live = yes sh78_probe = yes','factor = 4'),
            ('sihai_gather106','special','has_spynetwork_flag = sh86_bid_probe sh78_live = yes sh78_probe = yes','factor = 3'),
            ('sihai_covert78','dedicated','sh78_live = yes has_spynetwork_flag = sh86_bid_probe sh78_probe = yes','weight = 30'),
        ):
            policy = mod/'common/ai_espionage/operations'/(name+'.txt')
            raw = policy.read_text()
            site = 'modifier = { '+before+' '+after+' }'
            traced = inquiry_menu_witnesses(kind,before,after)
            amended = raw.replace(site,'modifier = { '+traced+' }')
            need(policy.stat().st_nlink==1 and raw.count(site)==1 and 'SIHAI282 CHECK '+kind+'_' not in raw,
                 'Review ordinary inquiry policy observer '+name)
            policy.write_text(amended, encoding='utf-8')
        trace_inquiry_targets(mod)
        from prepare_influence268 import BONUS, MARKER, STOCK, adjustment, HIRE_BANDS, HIRE_MARKER
        if (mod/STOCK).is_file():
            gather=mod/'common/ai_espionage/operations/sihai_gather106.txt'
            # Both menus use the same repeat check. Scope each witness to its
            # own policy so reading one can never be attributed to the other.
            # Separate the weight read from the mutually exclusive price
            # bands. Never infer that a desired minimum is an allocation.
            file=mod/STOCK
            raw=file.read_bytes()
            need(file.stat().st_nlink==1 and b'SIHAI268 READ' not in raw,'Unsafe budget observer destination')
            for section,kind in [(BONUS,'budget')]+[(adjustment(n),'min'+str(20+n)) for n in range(1,6)]:
                note=' OR = { log = "SIHAI268 READ '+kind+' [This.Owner.GetName] / [This.Target.GetName]" always = yes }'
                need(raw.count(section.encode())==1 and section.count(MARKER)==1,'Review '+kind+' budget')
                raw=raw.replace(section.encode(),section.replace(MARKER,MARKER+note).encode(),1)
            for section,kind in HIRE_BANDS:
                note=' OR = { log = "SIHAI282 FUND '+kind+' [This.Owner.GetName] / [This.Target.GetName]" always = yes }'
                need(raw.count(section.encode())==1 and section.count(HIRE_MARKER)==1,'Review hire floor')
                raw=raw.replace(section.encode(),section.replace(HIRE_MARKER,HIRE_MARKER+note).encode(),1)
            file.write_bytes(raw)
            raw=gather.read_bytes()
            section=block(raw.decode('utf-8-sig'),'sh146_hire').encode()
            note=b'OR = { log = "SIHAI282 FUND policy [This.Owner.GetName] / [This.Target.GetName]" always = yes } '
            need(gather.stat().st_nlink==1 and section.count(b'factor = 1.5')==1 and note not in raw,
                 'Review hire policy observer')
            gather.write_bytes(raw.replace(section,section.replace(b'factor = 1.5',note+b'factor = 1.5'),1))
            for file,definition,site,kind in (
                (gather,'sh106_gather','sh268_repeat = yes','repeat'),
                (gather,'sh_special_probe','sh268_repeat = yes','special_repeat'),
            ):
                raw=file.read_bytes()
                section=block(raw.decode('utf-8-sig'),definition).encode()
                site_bytes=site.encode()
                note=(' OR = { log = "SIHAI268 READ '+kind+' [This.Owner.GetName] / [This.Target.GetName]" always = yes }').encode()
                need(file.stat().st_nlink==1 and section.count(site_bytes)==1 and note not in raw,
                     'Review inquiry read observer '+kind)
                file.write_bytes(raw.replace(section,section.replace(site_bytes,site_bytes+note),1))
        # Only the supplemental entry can tell us its own potential was
        # evaluated. Diagnostic calls into sh90_inquiry must not count.
        # Read the staffed pair, not the balance of an unrelated network.
        fund=mod/'common/ai_budget/sihai_funding.txt'
        original=fund.read_text()
        edge='            sh90_inquiry = yes\n        }\n'
        witness="""        OR = {
            AND = {
                has_country_flag = sh78_window
                any_spynetwork = {
                    exists = owner exists = target exists = leader
                    has_spynetwork_flag = sh78_nominated
                    has_spynetwork_flag = sh86_bid_probe
                    owner = { is_same_value = root has_country_flag = sh86_peer@prev.target }
                    log = "SIHAI268 READ supplement [This.Owner.GetName] / [This.Target.GetName]"
                }
            }
            always = yes
        }
"""
        need(fund.stat().st_nlink==1 and original.count(edge)==1 and witness not in original,
             'Review supplemental funding observer')
        fund.write_text(original.replace(edge,edge+witness),encoding='utf-8')
    traces=['namespace = sihaiobserve131']
    requests=[]
    for day in (30,120,225):
        ident='sihaiobserve131.'+str(day)
        requests.append(f'country_event = {{ id = {ident} days = {day} scopes = {{ from = prev.target }} }}')
        lines=first_reason(checks,'SIHAI131 PROBE d'+str(day),'other_budget' if dual else 'eligible')
        traces.append('country_event = {\n    id = '+ident+
                      '\n    is_triggered_only = yes\n    hide_window = yes\n    immediate = {\n'+
                      '\n'.join('        '+row for row in lines.splitlines())+'\n    }\n}')
    with (events/'sihai_observe131.txt').open('x',encoding='utf-8') as f:
        f.write('\n'.join(traces)+'\n')
    p.write_text(existing.replace(marker,('\n'+' '*28).join([marker,*stamps,*requests])))


def trace_refit(mod):
    """Explain an existing day-45/57 refusal without changing the decision."""
    p=mod/'events/sihai_arsenal.txt'
    text=p.read_text()
    marker='log = "SIHAI ARSENAL decision lapsed country=[Root.GetName]"'
    need(text.count(marker)==1,'Review refit expiry trace')
    checks=(
        ('inactive','sh_028_active = no'),
        ('lost_peer','NOT = { exists = from }'),
        ('ticket','NOT = { has_country_flag = sh_arsenal_peer@from has_country_flag = sh_service28_read_peer@from }'),
        ('pair','sh_service28_pair = no'),
        ('war','NOT = { any_war = { has_war_flag = sh_service28_read@root sh_campaign_opposed = yes } }'),
        ('mode','sh_mode30_defence = no'),
        ('policy_slot','sh_policy36_forces = no'),
        ('intel','OR = { NOT = { has_intel = { who = from intel = intel_military_fleet_details } } '
                 'has_stale_intel = { who = from intel = intel_military_fleet_details } }'),
        ('owner','sh_arsenal_owner = no'),
        ('means','sh_refit_means = no'),
    )
    p.write_text(text.replace(marker,marker+'\n'+first_reason(checks,'SIHAI131 REFIT','other')))
    trace_refit_budget(mod)


def trace_refit_budget(mod):
    """Sample both eligibility checks at decision time. No budget edits or spend claims."""
    path=mod/'events/sihai_refit.txt'
    text=path.read_text(encoding='utf-8-sig')
    room=masked(block((mod/'common/scripted_triggers/sihai_refit.txt').read_text(encoding='utf-8-sig'),
                      'sh_refit28_room'))
    # Group the original conditions without duplicating stock or income cutoffs.
    # Each group can independently veto the review, only report the first.
    body=room.partition('{')[2].rsplit('}',1)[0]
    groups=(('country','sh_mode30_supply'),('defence','sh_defence_need'),
            ('reserve','sh_posture42_reserve'),('rebuild','NOT = { AND = { has_country_flag = sh_civilian_rebuild'),
            ('committed','NOR = {'),('funds','has_resource = { type = minerals'),
            ('ship_material','OR = {\n        AND = {'))
    offsets=[body.index(token) for _,token in groups]+[len(body)]
    need(not body[:offsets[0]].strip() and offsets==sorted(set(offsets)), 'Review refit conditions')
    checks=[]
    for (reason,_),begin,end in zip(groups,offsets,offsets[1:]):
        part=body[begin:end].strip()
        need(part.count('{')==part.count('}') and 'random' not in part,'Review refit group '+reason)
        checks.append((reason,'NOT = { AND = { '+part+' } }'))
    checks.extend((('ship_stock','sh152_refit_stock = no'),
                   ('executive','sh_executive_room = no'),
                   ('access','has_country_flag = sh_access_lock'),
                   ('yard','sh_refit141_yard = no'),
                   ('order','sh156_review_open = no'),
                   ('navy_currency','sh139_refit_currency = no'),
                   ('navy_budget','sh139_refit_priority = no')))
    deferred='log = "SIHAI REFIT postwar review deferred country=[Root.GetName]"'
    need(text.count(deferred)==1,'Review postwar deferral')
    text=text.replace(deferred,deferred+'\n'+first_reason(checks,'SIHAI137 DEFER','other'))
    def sample(action, resource, leaf, key):
        entry=block((mod/'common/ai_budget'/(leaf+'.txt')).read_text(encoding='utf-8-sig'), key)
        trigger='sh135_'+action+'_'+resource
        need(compact(block(entry,'weight')).count('modifier={factor=1.25'+trigger+'=yes}')==1,
             'Review refit weight '+key)
        # Only the country potential runs here. Never copy the weight calculation,
        # evaluate random chances or use a country seen through another scope.
        clause=masked(block(entry,'potential')).partition('{')[2].rsplit('}',1)[0].strip()
        need(clause and not any(word in clause.lower() for word in ('@','$','random','prev','from')),
             'Review refit potential '+key)
        mark='SIHAI137 REFIT '+action+' '+resource+' '
        alternate=''
        if action=='build' and resource=='food':
            food=masked(block((mod/'common/ai_budget/00_food_budget.txt').read_text(
                encoding='utf-8-sig'),'food_expenditure_ships'))
            need(compact(block(food, 'weight')).count(
                'modifier={factor=1.25sh135_build_food=yesstellarai_war_fleet_push=no'
                'stellarai_fleet_readiness_focus=no}')==1 and
                compact(block(food,'potential'))==
                'potential={OR={uses_fauna_ship_sizes=yescountry_uses_bio_ships=yes}}'
                and 'stellarai_fleet_readiness_focus=yes' in compact(clause),
                'Review mutually exclusive food budget paths')
            alternate=f'''
            else_if = {{
                limit = {{
                    {block(food,'potential').partition('{')[2].rsplit('}',1)[0]}
                    stellarai_war_fleet_push = no
                    stellarai_fleet_readiness_focus = no
                }}
                log = "{mark}eligible"
                log = "SIHAI139 FOOD basic"
            }}'''
        return f'''
            if = {{
                limit = {{ {trigger} = no }}
                log = "{mark}signal_closed"
            }}
            else_if = {{
                limit = {{ {clause} }}
                log = "{mark}eligible"
            }}
            {alternate}
            else = {{ log = "{mark}budget_closed" }}
        '''
    for action,label,alloy_key,food_leaf,food_key in (
        ('build','replacement','alloys_expenditure_ships','stellarai_strategy_budgets','stellarai_food_routine_ships'),
        ('upgrade','upgrade','alloys_expenditure_ship_upgrades','~stellarai_food_budget','food_expenditure_ship_upgrades'),
    ):
        marker='log = "SIHAI REFIT postwar '+label+' priority country=[Root.GetName]"'
        need(text.count(marker)==1,'Review postwar choice '+label)
        food=sample(action,'food',food_leaf,food_key)
        alloys=sample(action,'alloys','01_alloys_budget',alloy_key)
        trace='\n        if = { limit = { country_uses_bio_ships = yes }'+food+'}\n        else = {'+alloys+'}'
        if action=='build':
            # A newly eligible empire has no qualifying conventional yard.
            # Capacity at the decision date does not identify the builder.
            trace+='''
            if = {
                limit = { sh_yard_alternative = no sh_refit141_yard = yes }
                log = "SIHAI141 REFIT alternate yard country=[Root.GetName]"
            }
            if = {
                limit = { sh_refit28_ordered = yes sh156_parallel_build = yes }
                log = "SIHAI156 REFIT concurrent priority country=[Root.GetName]"
            }'''
        text=text.replace(marker,marker+trace)
    path.write_text(text,encoding='utf-8')


def trace_transfers(mod):
    # Isolated observers only. No population amounts, outcomes or event ordering changed.
    for folder in ('events','common/scripted_effects'):
        for file in (mod/folder).glob('*.txt'):
            text=file.read_bytes()
            for action,label in [(b'add_building = building_hive_capital','capital'),
                                 (b'transfer_pop_amount = {','transfer'),
                                 (b'kill_pop_group = { pop_group = this amount = 200 }','kill200')]:
                if action not in text:
                    continue
                import re
                def annotate(m):
                    return ('log = "SIHAI123 CALL '+label+' '+file.stem+'" ').encode()+m[0]
                changed=re.sub(rb'(?m)^[ \t]*'+re.escape(action),annotate,text)
                if changed!=text:
                    file.write_bytes(changed)
                    text=changed


def trace_transitions(mod):
    """Identify candidate callers without changing the new country's government."""
    import re
    from observe_birth163 import ftl_snapshot
    for folder in ('events', 'common/scripted_effects'):
        for file in (mod/folder).glob('*.txt'):
            raw=file.read_bytes()
            if not any(k in raw for k in (b'set_country_type', b'set_species_graphical_culture', b'set_graphical_culture')):
                continue
            src=raw.decode('utf-8')
            pattern=r'(?m)^([ \t]*)(set_country_type = default|set_species_graphical_culture = yes|set_graphical_culture = molluscoid_01)[ \t]*(?=\r?$)'
            def mark(m):
                label='type' if 'country_type' in m[2] else 'graphics'
                if file.name=='first_contact_dlc_events.txt' and label=='type':
                    return (m[1]+'log = "SIHAI122 TRANSITION type '+file.stem+' [This.GetName]"'+chr(10)+m[0]+chr(10)+
                            m[1]+'if = { limit = { has_valid_ai_personality = yes } log = "SIHAI123 TYPE valid [This.GetName]" }'+chr(10)+
                            m[1]+'else = { log = "SIHAI123 TYPE missing [This.GetName]" }')
                name = ' [This.GetName]' if folder == 'events' else ''
                return m[1]+'log = "SIHAI122 TRANSITION '+label+' '+file.stem+name+'"'+'\n'+m[0]
            changed,n=re.subn(pattern,mark,src)
            if n:
                extra=3*changed.count('SIHAI123 TYPE valid ')
                need(all(changed.count(b)==src.count(b)+extra for b in '{}'),'Unexpected transition probe')
                if file.name == 'zz_diplo_vanilla_scripted_effects.txt':
                    before = block(changed, 'achieve_ftl_effect')
                    after = before
                    for command, phase in [('set_species_graphical_culture = yes', 'before_graphics'),
                                           ('refresh_auto_generated_ship_designs = yes', 'refresh')]:
                        need(before.count(command) == 1, 'Review EED design witness '+phase)
                        if phase == 'refresh':
                            witness = ('log = "SIHAI122 DESIGN refresh country=[This.GetName]"\n'
                                       + command+'\n'+ftl_snapshot('after_refresh'))
                        else:
                            witness = ftl_snapshot(phase)+'\n'+command+'\n'+ftl_snapshot('after_graphics')
                        after = after.replace(command, witness, 1)
                    # Names in scripted effects must survive the engine's macro expansion.
                    after = re.sub(r'(log = "SIHAI122 DESIGN [^"\n]+country=)\[This\.GetName\]',
                                   lambda m: m[1]+r'\\[This.GetName]', after)
                    need(after.count('{') == after.count('}'), 'Unbalanced EED design witnesses')
                    changed = changed.replace(before, after, 1)
                file.write_bytes(changed.encode('utf-8'))


if __name__=='__main__':
    parser=ArgumentParser(description=__doc__)
    for arg in ('game','source','dest'):
        parser.add_argument(arg,type=Path)
    parser.add_argument('--frontier-learning',action='store_true',
                        help='Measure local frontier learning against the same ballot with experience removed.')
    parser.add_argument('--outpost-rule',choices=('observe','control','treatment'),
                        help='Isolated construction-rule experiment only. Do not combine with native site selection.')
    args=parser.parse_args()
    prepare(args.game,args.source,args.dest)
    if args.frontier_learning:
        from frontier231 import stage
        stage(args.dest/'mod/sihai_collection_462')
    if args.outpost_rule:
        from prepare_outpost232 import stage
        stage(args.dest/'mod/sihai_collection_462', args.game, arm=args.outpost_rule)
