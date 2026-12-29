"""Test a survey arriving after annual review. Usage: python3 -IB tools/check_post_hearing.py MOD

Run the actual hearing and site guards. A viable frontier mandate and a
surveyed, visible site are supplied facts. No vote, funding or order inferred.
"""
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
from check_colony_weight import holds
from check_engine_scopes import statements, named
from prepare_dpe46 import need


def check(mod):
    def rules(folder, file):
        return statements(mod/folder, 'sihai_'+file+'.txt')
    survey = {k:v for k,v,_ in rules('common/scripted_triggers','survey')}
    post, = [v for k,v,_ in rules('common/scripted_triggers','plan') if k=='sh_site63_post_open']
    route, = [v for k,v,_ in rules('common/scripted_effects','survey') if k=='sh_chart28_reconsider']
    reconsider = named(route,'if')
    grant = named(reconsider,'set_timed_country_flag')
    need(named(grant,'flag')=='sh_chart28_route' and named(grant,'days')=='200', 'Route lifetime drift')
    hearing, = [v for k,v,_ in rules('events','civil71') if k=='country_event'
                and named(v,'id')=='sihaiwater.7110']
    prep, plan = named(hearing,'immediate')[:2]
    need(prep[0]=='if' and named(prep[1],'sh_chart28_reconsider')=='yes'
         and plan[0]=='sh_civil71_plan', 'Missing pre-vote route review')
    receipt, = [v for k,v,_ in rules('events','survey') if k=='country_event'
                and named(v,'id')=='sihaiwater.384']
    complete, = [v for k,v,_ in named(receipt,'immediate') if k=='if'
                 and named(named(v,'limit'),'fromfrom')]
    chart, = [v for k,v,_ in complete if k=='if'
              and named(named(named(v,'limit'),'from'),'sh234_charted')=='yes']
    star_flag = named(named(chart,'from'),'set_timed_star_flag')
    lead = named(chart,'set_timed_country_flag')
    need(named(star_flag,'flag')=='sh_chart28_mine@root' and named(lead,'flag')=='sh_chart28_lead'
         and named(lead,'days')==named(star_flag,'days')=='600', 'Survey receipt or evidence drift')
    starts = (mod/'events/sihai_start.txt').read_text(encoding='utf-8-sig')
    need(starts.count('SIHAI248 CHART_DAYS ')==1 and
         starts.index('SIHAI START ') < starts.index('SIHAI248 CHART_DAYS 600"') <
         starts.index('SIHAI NATIVE RESUME '), 'Bind chart lifetime only to a fresh game')
    sites, = [v for k,v,_ in rules('common/scripted_effects','civil71') if k=='sh_c71_sites']
    rank, = [named(v,'limit') for k,v,_ in sites if k=='if'
             and named(named(v,'sh229_rank'),'KIND')=='post']

    def run(days=395, star_days=None, mine=True, visible=True, control='root', extra=(), **facts):
        mark = named(star_flag,'flag')
        star = dict(has_star_flag={mark} if mine else {mark+'other'},
                    timed_flag_days_left={mark:days if star_days is None else star_days},
                    sh234_charted='yes' if visible else 'no')
        station = dict(is_controlled_by=control, exists='solar_system',
                       solar_system=dict(is_owned_by='root',any_neighbor_system=[star]))
        flags = {'sh_n71_hearing','sh_c76_build','sh_chart28_lead',*extra}
        state = dict(has_country_flag=flags, timed_flag_days_left={'sh_chart28_lead':days},
                     any_owned_starbase=[station], is_difficulty=5, is_nomadic='no', sh_028_active='yes',
                     country_uses_bio_ships='no', sh_mode30_civil='yes', sh_project_safe='yes',
                     sh_settle_outpost_cost='yes')
        state.update(facts)
        if not holds(named(hearing,'trigger'),state):
            return False, False
        state['sh_chart28_witness'] = 'yes' if holds(survey['sh_chart28_witness'],state) else 'no'
        opened = holds(named(prep[1],'limit'),state) and holds(named(reconsider,'limit'),state)
        if opened:
            flags.add(named(grant,'flag'))
        state['sh_site63_post_open'] = 'yes' if holds(post,state) else 'no'
        return opened, holds(rank,state) and holds(survey['sh229_site_post'],star)

    need(run() == run(days=231) == (True,True), 'A fresh survey missed its hearing')
    need(run(extra={'sh_chart28_route'}) == (False,True), 'Live route renewed or blocked')
    need(not run(star_days=230)[1], 'New country lead incorrectly refreshed an old star')
    cases = [dict(days=230),dict(mine=False),dict(visible=False),dict(control='other'),
             dict(sh_settle_outpost_cost='no'),dict(sh_project_safe='no'),dict(sh_mode30_civil='no')]
    cases += [dict(extra={flag}) for flag in ('sh_consult39_rest','sh232_live','sh_input74_wait')]
    for case in cases:
        need(run(**case)==(False,False), f'Unexpected outpost comparison in {case}')
    # Keep real guard evaluation in both arms. For each possible whole-day
    # offset after the last hearing, supply just one otherwise eligible
    # meeting a year later. A survey after the ballot on day zero matters too.
    civil, = [v for k,v,_ in rules('common/scripted_effects','civil71') if k=='sh_civil71_plan']
    rest, = [v for k,v,_ in civil if k=='set_timed_country_flag' and named(v,'flag')=='sh_consult39_rest']
    cooldown = int(named(rest,'days'))
    life = int(named(star_flag,'days'))
    need(cooldown==353,'Revisit the cooldown and the single annual vote assumption')
    def eligible(age, lifetime=life, **changes):
        return run(days=lifetime-age,**changes)[1]
    for age in range(1,361):
        need(eligible(age) and eligible(age,510)==(age<280),'Wrong annual opportunity at '+str(age))
    need(eligible(cooldown) and eligible(369) and not eligible(370),'Incorrect expiry after cooldown')
    for age in (280,353,360,369):
        for case in cases[1:]:
            need(not eligible(age,**case),'Delayed hearing bypasses a live guard '+str(case))
        need(not eligible(age,star_days=230),'Newer lead revived an old site')
    print('14 survey-to-hearing checks passed. One eligible annual review at ages 1..360: '
          '279/360 prior, 360/360 current. No vote, spending or order inferred.')


if __name__=='__main__':
    check(Path(sys.argv[1]))
