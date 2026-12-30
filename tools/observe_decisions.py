"""Log unresolved plans and the wartime exit margin inside the observer only."""
from textwrap import indent

from prepare_dpe46 import block, compact, need, read


def _post_snapshot(stage, ticket, short):
    # WINDOW has exactly one primary reason per review. A mineral route can
    # expire while the treasury or a ship input is still short. Record those
    # facts independently, including on the annual reading before any wait.
    old_alloy = 'has_resource = { type = alloys amount <= 450 }'
    alloy = 'sh230_alloy_gap = yes' if 'sh230_alloy_gap=no' in short else old_alloy
    materials = (
        ('material_alloys', 'stellarai_alloy_navy = yes '+alloy),
        ('material_food', 'stellarai_food_navy = yes has_resource = { type = food amount <= 650 }'),
        ('material_minerals', 'stellarai_mineral_navy = yes has_resource = { type = minerals amount <= 650 }'),
    )
    need(all(compact(c.replace(' = yes', ' = no').replace(' <= ', ' > ')) in short for _,c in materials),
         'Review frontier material checks')
    post_checks = (
        ('treasury', 'sh_treasury = no'),
        ('risk', 'sh_risk46 = { MONTHS = 12 }'),
        ('risk24', 'is_difficulty > 3 NOT = { sh_risk46 = { MONTHS = 12 } } sh_risk46 = { MONTHS = 24 }'),
        *materials,
        ('route_lost', 'NOT = { has_country_flag = sh_chart28_route }'),
        ('lead_lost', 'NOT = { has_country_flag = sh_chart28_lead }'),
        ('lead_short', 'has_country_flag = sh_chart28_lead NOT = { timed_flag_days_left = { flag = sh_chart28_lead value > 125 } }'),
        ('cost_lost', 'sh_settle_outpost_cost = no'),
        ('post_closed', 'sh_site63_post_open = no'),
        ('no_scout', 'NOT = { has_country_flag = sh_scout }'),
        ('no_asset_plan', 'sh_asset_plan = no'),
        ('reserve', 'sh_route50_pause = yes'),
    )
    if alloy != old_alloy:
        post_checks += (
            ('below_200', 'sh166_alloy = yes has_resource = { type = alloys amount < 200 }'),
            ('below_150', 'sh166_alloy = yes has_resource = { type = alloys amount < 150 }'),
            ('low_net', 'sh166_alloy = yes resource_income_compare = { resource = alloys value < 10 }'),
            ('machine_cost', 'is_machine_empire = yes'),
            ('margin_used', 'stellarai_alloy_navy = yes has_resource = { type = alloys amount >= 150 } '
             'has_resource = { type = alloys amount < 200 } sh230_alloy_gap = no'),
            ('through_450_clear', 'stellarai_alloy_navy = yes '+old_alloy+' sh230_alloy_gap = no'),
            # Only snapshots, not a witness to the economic AI visiting a row.
            ('has_colony_plan', 'ai_colonize_plans > 0'),
            ('threat_50', 'highest_threat >= 50'),
            ('budget_crisis', 'OR = { stellarai_energy_critical = yes stellarai_economic_crisis = yes }'),
            ('budget_priority', 'OR = { has_country_flag = sh166_push has_country_flag = sh166_save '
             'has_country_flag = sh_military_call has_country_flag = sh_defend '
             'has_country_flag = sh_course48_stalled has_country_flag = sh_stage48_recover }'),
            ('outside_civil', 'NAND = { has_country_flag = sh_mode30_valid check_variable = { which = sh_mode30 value = 0 } }'),
        )

    def log(reason):
        return f'log = "SIHAI230 POST {stage} {reason} {ticket}"'
    body = ['if = {', '    limit = { has_country_flag = sh_trace44_live has_country_flag = sh_advice39_edge '
            'has_country_flag = sh_aim31_edge has_country_flag = sh_site63_guide_post }',
            '    if = { limit = { sh_course48_short = yes } '+log('short')+' }',
            '    else = { '+log('not_short')+' }']
    body.extend('    if = { limit = { '+check+' } '+log(reason)+' }' for reason, check in post_checks)
    return '\n'.join(body+['}', ''])


def instrument(mod):
    need(mod.name == 'sihai_collection_462' and not mod.is_symlink()
         and 'SIHAI85 ROSTER ' in read(mod, 'events/sihai_cast80.txt')
         and 'SIHAI129 POOL eligible ' in read(mod, 'common/scripted_effects/sihai_plan.txt'),
         'Expected a fresh isolated collection with roster and conquest traces')
    start = 'events/sihai_start.txt'
    pulse = 'events/sihai.txt'
    plan = 'events/sihai_plan.txt'
    mode = 'common/scripted_effects/sihai_national71.txt'
    sources = {key: read(mod, key) for key in (start, pulse, plan, mode)}
    need(not any('SIHAI230 POST ' in s.replace('SIHAI230 POST close expired ', '') or 'SIHAI147 WINDOW ' in s or 'SIHAI147 BAND ' in s
                 or 'SIHAI147 OBS ' in s for s in sources.values()), 'Decision traces already present')

    def insert(key, site, extra, before=False, count=1):
        need(sources[key].count(site) == count and extra.count('{') == extra.count('}'),
             'Review decision trace in '+key+' at '+site.strip()[:70])
        sources[key] = sources[key].replace(site, extra+site if before else site+extra)

    # Read the outstanding permission inside the unique transition branch
    # before its owner clears it. Re-entering the same mode never emits this.
    if 'sh270_risk_$GOOD$' in sources[mode]:
        insert(mode,'        remove_country_flag = sh_n71_hearing\n',
               r'''        if = {
            limit = { has_country_flag = sh_n71_hearing }
            if = { limit = { has_country_flag = sh_i72_wait } log = "SIHAI270 VOID inquiry $CODE$ \\[This.GetName]" }
            else = { log = "SIHAI270 VOID hearing $CODE$ \\[This.GetName]" }
        }
        if = { limit = { has_country_flag = sh_w98_wait } log = "SIHAI270 VOID muster $CODE$ \\[This.GetName]" }
        if = { limit = { has_country_flag = sh_mask99_wait } log = "SIHAI270 VOID standby $CODE$ \\[This.GetName]" }
''',before=True)
        insert(start,'        log = "SIHAI139 TRACK ready"\n','        log = "SIHAI270 WATCH ready"\n',count=2)

    # The four numbers belong to the existing proposal, not to a new timer.
    ticket = ' '.join('[This.sh_trace44_'+c+']' for c in 'abcd')
    def note(reason):
        return 'log = "SIHAI147 WINDOW '+reason+' '+ticket+'"'

    short = compact(block(read(mod, 'common/scripted_triggers/sihai_plan.txt'), 'sh_course48_short'))
    insert(plan, '        if = { limit = { has_country_flag = sh_trace44_live } log = "SIHAI44 STEP annual '+ticket+'" }\n',
           indent(_post_snapshot('open', ticket, short), ' '*8))
    # A successful resume consumes the wait before the pulse snapshot.
    # Observe .554 before it tests the original vote, including expired bids.
    insert(plan, '    immediate = {\n        remove_country_flag = sh_review47_pending\n',
           indent(_post_snapshot('review', ticket, short), ' '*8))

    # A ruler election or succession can clear the wait before its next review.
    for tag, suffix in [('election', '        if = {\n            limit = { has_country_flag = sh_n71_hearing }'),
                        ('succession', '        remove_country_flag = sh_new_mandate')]:
        insert(plan, '        remove_country_flag = sh_input74_wait\n'+suffix,
               '        if = { limit = { has_country_flag = sh_input74_wait has_country_flag = sh_trace44_live } '
               +note(tag)+' }\n', before=True)

    # Record a snapshot after the scheduled review if the plan is still
    # waiting. During a cooldown, take just one reading in the final month.
    conditions = (
        ('project', 'sh_task290_live = yes'),
        ('supply', 'sh_mode30_supply = yes OR = { sh_rationing = yes sh_risk46 = { MONTHS = 12 } AND = { is_difficulty > 3 sh_risk46 = { MONTHS = 24 } } }'),
        ('defence', 'sh_mode30_defence = yes'),
        ('stage', 'NOR = { has_country_flag = sh_stage48_prepare has_country_flag = sh_stage48_execute }'),
        ('energy', 'NOT = { has_resource = { type = energy amount > 350 } }'),
        ('minerals', 'NOT = { has_resource = { type = minerals amount > 250 } }'),
        ('treasury', 'sh_treasury = no'),
        ('short', 'sh_course48_short = yes'),
        ('civil', 'sh_mode30_civil = no'),
        ('term', 'NOT = { has_country_flag = sh_course48_term }'),
        ('front', 'sh_urgent_front = yes'),
        ('opportunity', 'sh_course48_feasible = no'),
        ('reserve', 'sh_route50_pause = yes'),
        ('occupied', 'OR = { sh_task290_busy = yes has_country_flag = sh_invested has_country_flag = sh_counting '
                     'AND = { OR = { has_country_flag = sh_site_queue has_country_flag = sh_home_queue } sh_account28_spare = no } }'),
        ('admission', 'sh_bill_ready = no'),
    )
    if 'sh194_naval_first = yes' in sources[plan]:
        conditions += (('naval', 'sh194_naval_first = yes'),)
    def snapshot(final):
        prefix = 'last_' if final else ''
        limit = 'has_country_flag = sh_input74_wait has_country_flag = sh_trace44_live'
        if final:
            limit += ' sh_input148_last_month = yes'
        padding = ' ' * (16 if final else 20)
        body = ['if = {', '    limit = { '+limit+' }']
        for i,(tag,check) in enumerate(conditions):
            body.append('    '+('else_' if i else '')+'if = { limit = { '+check+' } '+note(prefix+tag)+' }')
        body += ['    else = { '+note(prefix+'unknown')+' }',
                 indent(_post_snapshot('last' if final else 'check', ticket, short).rstrip(), ' '*4), '}']
        return indent('\n'.join(body)+'\n', padding)

    insert(pulse, '                if = {\n                    limit = { NOT = { has_country_flag = sh_d35_review_wait } }\n',
           snapshot(True), before=True)
    insert(pulse, '                    sh_d35_arbitrate = yes\n', snapshot(False))

    # Check both the first calm reading and the *actual* emergency exit.
    # No new decisions or random draws.
    def band(label):
        return ('        if = { limit = { sh_risk46 = { MONTHS = 3 } } '
                'log = "SIHAI147 BAND '+label+'_thin \\\\[This.GetName]" }\n'
                '        else = { log = "SIHAI147 BAND '+label+'_clear \\\\[This.GetName]" }\n')
    insert(mode, '        log = "SIHAI EMERGENCY first clear \\\\[This.GetName]"\n',
           '        if = { limit = { is_at_war = yes }\n'+band('first')+'        }\n')
    site = '    else_if = {\n        limit = { is_at_war = yes }\n        sh_mode30_enter = { CODE = 5 }'
    need(sources[mode].count(site) == 1, 'Review war release')
    check = ('        if = { limit = { has_country_flag = sh_mode30_valid check_variable = { which = sh_mode30 value = 6 } '
             'has_country_flag = sh_mode30_calm }\n'+band('exit')+'        }\n')
    sources[mode] = sources[mode].replace(site, site.replace('        sh_mode30_enter',check+'        sh_mode30_enter'))
    insert(start, '        log = "SIHAI139 TRACK ready"\n', '        log = "SIHAI147 OBS ready"\n'
           '        log = "SIHAI248 MARKET ready"\n', count=2)
    for key, src in sources.items():
        (mod/key).write_text(src, encoding='utf-8')
