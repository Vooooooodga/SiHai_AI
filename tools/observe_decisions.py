"""Log unresolved plans and the wartime exit margin inside the observer only."""
from prepare_dpe46 import need, read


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
    need(not any('SIHAI147 WINDOW ' in s or 'SIHAI147 BAND ' in s
                 or 'SIHAI147 OBS ' in s for s in sources.values()), 'Decision traces already present')

    def insert(key, site, extra, before=False, count=1):
        need(sources[key].count(site) == count and extra.count('{') == extra.count('}'),
             'Review decision trace in '+key+' at '+site.strip()[:70])
        sources[key] = sources[key].replace(site, extra+site if before else site+extra)

    # The four numbers belong to the existing proposal, not to a new timer.
    ticket = ' '.join('[This.sh_trace44_'+c+']' for c in 'abcd')
    def note(reason):
        return 'log = "SIHAI147 WINDOW '+reason+' '+ticket+'"'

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
        indent = ' ' * (16 if final else 20)
        body = ['if = {', '    limit = { '+limit+' }']
        for i,(tag,check) in enumerate(conditions):
            body.append('    '+('else_' if i else '')+'if = { limit = { '+check+' } '+note(prefix+tag)+' }')
        body += ['    else = { '+note(prefix+'unknown')+' }', '}']
        return ''.join(indent+line+'\n' for line in body)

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
    insert(start, '        log = "SIHAI139 TRACK ready"\n', '        log = "SIHAI147 OBS ready"\n', count=2)
    for key, src in sources.items():
        (mod/key).write_text(src, encoding='utf-8')
