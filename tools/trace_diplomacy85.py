"""Private 15-entry run. Keep the public mod's eight-year logging limit."""
import re
from prepare_dpe46 import need, masked
from prepare_owners80 import PREFIX, spans


def prepare(entries, order):
    need(len(order)==15, 'Use the reviewed full collection for diplomacy tracing')
    for rel in ('common/scripted_effects/sihai_plan.txt','events/sihai_accord.txt'):
        need(PREFIX+rel not in entries, 'Unexpected diplomacy provider '+rel)
        source=entries['mod/sihai/'+rel].decode('utf-8')
        if rel.endswith('/sihai_plan.txt'):
            # Five logging scopes. Refuse changes to selection conditions.
            before='limit = { years_passed < 8 }'
            need(source.count(before)==5,'Review logging windows')
            blocks=source.split(before)[1:]
            for part in blocks:
                depth=1
                for i,c in enumerate(part):
                    depth+=(c=='{')-(c=='}')
                    if not depth:
                        break
                commands=re.findall(r'\b(\w+)\s*=',masked(part[:i]))
                need(depth==0 and 'log = "SIHAI ' in part[:i] and
                     all(k in ('if','limit','log','else','is_researching_any_technology',
                               'sh_direction36_exchange_open','sh_direction36_edge_open') or
                         re.fullmatch(r'sh_direction34_(home|lab|edge|exchange)_(ethic|civic|authority)',k)
                         for k in commands),
                     'Review the contents of the logging branch')
            changed=source.replace(before,'limit = { years_passed < 51 }')
        else:
            anchor='log = "SIHAI ACCORD no options"'
            need(source.count(anchor)==1 and 'sh_home_choice = yes' in source,
                 'Review empty diplomacy menu')
            # Only inspect our own agenda. No additional relation walks,
            # contacts, timed flags, costs or random choices.
            probe="""if = {
                        limit = { years_passed < 51 }
                        if = { limit = { has_country_flag = sh_bill_lab } log = "SIHAI85 EMPTY lab" }
                        if = { limit = { has_country_flag = sh_bill_site } log = "SIHAI85 EMPTY frontier" }
                        if = { limit = { has_country_flag = sh_bill_firm } log = "SIHAI85 EMPTY business" }
                        if = { limit = { has_country_flag = sh_bill_pact } log = "SIHAI85 EMPTY pact" }
                    }"""
            changed=source.replace(anchor,anchor+'\n                    '+probe)
        list(spans(masked(changed)))
        entries[PREFIX+rel]=changed.encode('utf-8')
    # Read the scores on the same country before the contested-outlook
    # branch changes them. Never recompute choices or consume new draws.
    key=PREFIX+'common/scripted_effects/sihai_civil71.txt'
    source=entries[key].decode('utf-8')
    point='    sh_c71_compare = yes\n    set_variable = { which = sh_c71_choice value = sh_c71_pick }'
    need(source.count(point)==1 and 'SIHAI84 VER domestic priority considered' in source,
         'Expected the integrated subject-aware planner')
    axes=('home','lab','edge','exchange')
    fields=' '.join(r'\\[This.sh_c71_'+axis+']' for axis in axes+('choice',))
    probe='\n    if = {\n        limit = { years_passed < 51 }\n        log = "SIHAI86 SCORES '+fields+r' \\[This.GetName]"'+'\n    }'
    need(all('set_variable = { which = sh_c71_'+axis+' value = 0 }' in source.split(point)[0]
             for axis in axes), 'Missing score initialization')
    changed=source.replace(point,point+probe)
    # Count the actual scoring branches, including losing proposals. Names
    # and projected actions are deliberately omitted. No new random draw.
    for factor,points in (('ethic',3),('civic',3),('authority',2)):
        branch=('if = { limit = { sh_direction34_$AXIS$_'+factor+' = yes } '
                'change_variable = { which = sh_c71_$AXIS$ value = '+str(points)+' } }')
        need(changed.count(branch)==1,'Review identity score '+factor)
        changed=changed.replace(branch,branch[:-1]+'if = { limit = { years_passed < 51 } '
                                'log = "SIHAI87 WEIGHT $AXIS$ '+factor+'" } }')
    # Broad "frontier" observations include surveying. They do not mean
    # that a particular colony, outpost or claim reached the scoring step.
    # Add a read-only trace inside branches already evaluated by the planner.
    admission='            sh_admission39_edge = yes\n        }'
    feasible='            set_variable = { which = sh_c71_edge value = 100 }'
    need(changed.count(admission)==1 and changed.count(feasible)==1,
         'Review frontier admission and feasibility')
    changed=changed.replace(admission,admission+"""
        if = {
            limit = { years_passed < 51 }
            log = "SIHAI86 EDGE admitted"
            if = { limit = { has_country_flag = sh_scout } log = "SIHAI86 EDGE scout" }
            if = { limit = { has_ai_expansion_plan = yes } log = "SIHAI86 EDGE expansion" }
            if = { limit = { ai_colonize_plans > 0 } log = "SIHAI86 EDGE colonization" }
        }""")
    changed=changed.replace(feasible,feasible+'\n            if = { limit = { years_passed < 51 } log = "SIHAI86 EDGE scored" }')
    list(spans(masked(changed)))
    entries[key]=changed.encode('utf-8')
    # First blocking reason, once per annual hearing. Keep the real neighbour
    # selection downstream. On search only, classify each neighbour without a draw.
    key=PREFIX+'events/sihai_plan.txt'
    planned=entries[key].decode()
    need('SIHAI86 PERSONALITY created' in planned, 'Missing country registration trace')
    gate='        sh_temper31_init = yes'
    need(planned.count(gate)==1,'Review annual muster timing')
    probe="""
        if = {
            limit = { years_passed < 51 }
            if = { limit = { stellarai_managed_empire = yes } log = "SIHAI90 OWNER stellar [This.GetName]" }
            else = { log = "SIHAI90 OWNER local [This.GetName]" }
            if = { limit = { sh_mode30_alarm = yes } log = "SIHAI90 CHECK alarm" }
            else_if = { limit = { sh_urgent_front = yes } log = "SIHAI90 CHECK defence" }
            else_if = { limit = { is_difficulty > 3 sh_risk46 = { MONTHS = 24 } } log = "SIHAI90 CHECK forecast" }
            else_if = { limit = { sh_mode30_civil = no } log = "SIHAI90 CHECK busy" }
            else_if = { limit = { OR = { is_difficulty < 3 is_pacifist = yes is_subject = yes is_homicidal = yes } } log = "SIHAI90 CHECK restricted" }
            else_if = { limit = { sh_w89_mandate = no } log = "SIHAI90 CHECK mandate" }
            else_if = { limit = { sh_w98_consider = no } log = "SIHAI90 CHECK readiness" }
            else_if = { limit = { sh_free = no } log = "SIHAI90 CHECK diplomacy" }
            else_if = { limit = { sh_task290_busy = yes } log = "SIHAI90 CHECK task" }
            else_if = { limit = { sh_yard_alternative = no } log = "SIHAI90 CHECK yard" }
            else_if = { limit = { OR = { has_country_flag = sh_w30_rest has_country_flag = sh_w98_wait has_country_flag = sh_strategy_rest } } log = "SIHAI90 CHECK cooldown" }
            else = {
                log = "SIHAI90 CHECK search"
                every_neighbor_country = {
                    limit = { is_country_type = default has_communications = root root = { has_communications = prev } }
                    if = { limit = { root = { NOT = { has_claim = prev } } } log = "SIHAI107 FRONTIER unclaimed" }
                    else_if = {
                        limit = { root = { OR = {
                            has_truce = prev has_defensive_pact = prev has_non_aggression_pact = prev
                            is_in_federation_with = prev has_commercial_pact = prev has_research_agreement = prev
                        } } }
                        log = "SIHAI107 FRONTIER treaty"
                    }
                    else_if = { limit = { root = { NOT = { sh_trend_fresh = { PEER = prev INTEL = relative_fleet } } } } log = "SIHAI107 FRONTIER missing_intel" }
                    else_if = {
                        limit = { root = { OR = {
                            relative_power = { who = prev category = fleet value < equivalent }
                            AND = { NOT = { has_country_flag = sh_aim31_edge } relative_power = { who = prev category = fleet value = equivalent } }
                        } } }
                        log = "SIHAI107 FRONTIER insufficient_power"
                    }
                    else_if = { limit = { sh_w30_contact = yes } log = "SIHAI107 FRONTIER eligible" }
                    else = { log = "SIHAI107 FRONTIER motive_cost_or_law" }
                }
            }
        }"""
    adjusted=planned.replace(gate,gate+probe)
    list(spans(masked(adjusted)))
    entries[key]=adjusted.encode()
    # Only the two country callbacks in sihai_strategy and the paired
    # settlement callback use this effect. Report the named partner after
    # the flag was checked, not merely because an event was dispatched.
    rel='common/scripted_effects/sihai_peace.txt'
    need(PREFIX+rel not in entries, 'Unexpected peace effect override')
    peace=entries['mod/sihai/'+rel].decode('utf-8')
    callers=[]
    for name,data in entries.items():
        if name.endswith('.txt') and b'sh_war28_record' in data:
            callers.extend(re.findall(r'sh_war28_record\s*=\s*\{\s*PEER\s*=\s*(\w+)\s+RESULT\s*=\s*(\w+)',
                                       masked(data.decode('utf-8-sig'))))
    need(sorted(callers)==[('from','lost'),('from','settled'),('from','won'),('root','settled')],
         'Review new peace receipt scopes')
    for result in ('lost','won','settled'):
        marker=f'log = "SIHAI PEACE {result} recorded"'
        need(peace.count(marker)==1,'Review peace receipt '+result)
        pair='log = "SIHAI86 PEACE '+result+' [Root.GetName] / [From.GetName]"'
        if result=='settled':
            pair=('if = { limit = { is_same_value = root } '+pair+' } '
                  'else = { log = "SIHAI86 PEACE settled [From.GetName] / [Root.GetName]" }')
        # Inside a parameterized scripted effect, escape localization
        # lookups in the same way as the existing identity logs.
        pair=pair.replace('[', r'\\[')
        peace=peace.replace(marker,marker+' '+pair)
    list(spans(masked(peace)))
    entries[PREFIX+rel]=peace.encode('utf-8')
    # Report overlapping active alarm conditions once on transition.
    # No disclosure in the public package, action or extra monthly tick.
    rel='common/scripted_effects/sihai_national71.txt'
    need(PREFIX+rel not in entries, 'Unexpected arbiter override')
    modes=entries['mod/sihai/'+rel].decode('utf-8')
    marker=r'log = "SIHAI MASTER emergency \\[This.GetName]"'
    need(modes.count(marker)==1,'Review emergency log marker')
    detail=''
    for term,condition in (
            ('breach','has_country_flag = sh_home_breached'),
            ('ground','has_country_flag = sh_ground_alert'),
            ('crisis','has_country_flag = sh_hit_crisis'),
            ('reserve','sh_risk46 = { MONTHS = 2 }')):
        detail+='\n            if = { limit = { '+condition+' } log = "SIHAI86 ALARM '+term+r' \\[This.GetName]" }'
    modes=modes.replace(marker,marker+detail)
    list(spans(masked(modes)))
    entries[PREFIX+rel]=modes.encode('utf-8')
    # The monthly arbitration and the staggered review may both see
    # urgent shortages. Keep the previous and next focus in one record.
    for rel,source_id in (('sihai_plan','monthly'),('sihai_national71','review')):
        key=PREFIX+'common/scripted_effects/'+rel+'.txt'
        active=entries[key].decode('utf-8')
        pair=r'(?m)^([ \t]*)sh_focus34_clear = yes\n\1sh_cover46 = yes\n(?=\1log = "SIHAI BALANCE urgent )'
        hits=list(re.finditer(pair,active))
        need(len(hits)==1, 'Review emergency supply site '+rel)
        hit=hits[0]
        def label(phase):
            parts=[]
            for good in ('energy','minerals','food','consumer_goods'):
                parts.append(('else_if' if parts else 'if')+' = { limit = { has_country_flag = sh_make_'+good+
                             ' } log = "SIHAI86 RELIEF '+source_id+' '+phase+' '+good+r' \\[This.GetName]" }')
            parts.append('else = { log = "SIHAI86 RELIEF '+source_id+' '+phase+r' none \\[This.GetName]" }')
            return ''.join(hit.group(1)+line+'\n' for line in parts)
        result=active[:hit.start()]+label('before')+hit[0]+label('after')+active[hit.end():]
        list(spans(masked(result)))
        entries[key]=result.encode('utf-8')
    # Instrument only the two unresolved annual skip reasons. The original
    # budget may miss several thresholds, so report these independently.
    key='mod/sihai_espionage/events/sihai_covert78.txt'
    need(PREFIX+'events/sihai_covert78.txt' not in entries,'Covert event shadowed')
    original=entries[key].decode('utf-8')
    patched=original
    for reason,probe in (
        ('budget', """
            if = { limit = { has_resource = { type = influence amount < 20 } } log = "SIHAI87 BUDGET influence" }
            if = { limit = { has_resource = { type = energy amount < 400 } } log = "SIHAI87 BUDGET energy" }
            if = { limit = { has_monthly_income = { resource = energy value < 4 } } log = "SIHAI87 BUDGET income" }"""),
        ('no_candidate', """
                if = { limit = { sh79_clear = no } log = "SIHAI87 POST occupied" }
                else_if = { limit = { NOT = { any_envoy = { has_envoy_task = { task = none } has_envoy_cooldown = no } } } log = "SIHAI87 POST unavailable" }
                else_if = { limit = { sh79_post_spare = no } log = "SIHAI87 POST reserve" }
                else = { log = "SIHAI87 POST no_matching_relation" }""")):
        marker='log = "SIHAI86 COVERT skipped '+reason+'"'
        need(patched.count(marker)==1,'Review covert trace '+reason)
        patched=patched.replace(marker,marker+probe)
    # Both proposal sites run on the owner. Inspect the chosen pair only,
    # without a second random neighbour draw or additional periodic scans.
    for channel,peer,days in [('staffed','prev.target',120),('posting','prev',300)]:
        marker='set_timed_country_flag = { flag = sh79_peer@'+peer+' days = '+str(days)+' }'
        need(patched.count(marker)==1,'Review mandate target '+channel)
        note="""
                        if = { limit = { has_rival = PEER_SCOPE } log = "SIHAI105 CHECK rival [Root.GetName]" }
                        if = {
                            limit = { sh93_border_question = { PEER = PEER_SCOPE } }
                            log = "SIHAI93 INQUIRY CHANNEL security [Root.GetName]"
                        }
                        else_if = {
                            limit = {
                                has_country_flag = sh_mask88_intent
                                has_country_flag = sh_mask88_contact@PEER_SCOPE
                                sh_mask80_ready = yes
                                PEER_SCOPE = { sh_mask88_public = yes }
                            }
                            log = "SIHAI93 INQUIRY CHANNEL cover [Root.GetName]"
                        }
                        else = { log = "SIHAI93 INQUIRY CHANNEL partner [Root.GetName]" }"""
        patched=patched.replace(marker,marker+note.replace('PEER_SCOPE',peer).replace('CHANNEL',channel))
    annual='set_timed_country_flag = { flag = sh79_annual days = 350 }'
    need(patched.count(annual)==1 and 'SIHAI105 CHECK rival' in patched,'Check inquiry diagnostics')
    patched=patched.replace(annual,annual+'''
            if = { limit = { sh_mode30_civil = no sh_mode30_muster = no }
                log = "SIHAI105 CHECK project [Root.GetName]" }''')
    marker='log = "SIHAI86 COVERT skipped safety"'
    need(patched.count(marker)==1,'Review inquiry exclusion counters')
    patched=patched.replace(marker,marker+"""
            if = { limit = { has_country_flag = sh_observing } log = "SIHAI93 BLOCK observing [Root.GetName]" }
            if = { limit = { has_country_flag = sh_recall } log = "SIHAI93 BLOCK recall [Root.GetName]" }
            if = { limit = { has_country_flag = sh_watch } log = "SIHAI93 BLOCK watch [Root.GetName]" }
            if = { limit = { sh_mode30_civil = no sh_mode30_muster = no
                NAND = { has_country_flag = sh_mode30_valid check_variable = { which = sh_mode30 value = 0 }
                         sh_task290_live = yes sh_d35_hold = no sh_mode30_inputs = no sh_peace39_clear = yes }
            } log = "SIHAI93 BLOCK state [Root.GetName]" }
            if = { limit = { sh_d35_hold = yes } log = "SIHAI105 BLOCK hold [Root.GetName]" }
            if = { limit = { sh_mode30_inputs = yes } log = "SIHAI105 BLOCK inputs [Root.GetName]" }
            if = { limit = { sh_deficit = yes } log = "SIHAI105 BLOCK deficit [Root.GetName]" }
            if = { limit = { sh_runway_short = yes } log = "SIHAI105 BLOCK runway [Root.GetName]" }""")
    marker='log = "SIHAI86 COVERT skipped no_candidate"'
    probe="""
            else_if = { limit = { sh_mode30_civil = yes sh90_inquiry = yes } log = "SIHAI90 INQUIRY eligible at nomination" }"""
    end='            }\n        }\n        else_if = { limit = { has_nemesis = no }'
    need(patched.count(end)==1 and marker in patched.split(end)[0], 'Review annual funding scope')
    patched=patched.replace(end,'            }'+probe+end[len('            }'):])
    list(spans(masked(patched)))
    entries[key]=patched.encode('utf-8')
    print('Private diplomacy traces: 51 years, before selection and on empty menu.')
