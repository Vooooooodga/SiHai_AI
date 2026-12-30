"""Replay the DPE country crackdown, monthly arbitration and return to development.

python3 -IB tools/check_politics281.py PLAYER [--before PRIOR] [--workshop WORKSHOP]
PLAYER is the generated mod directory. --source substitutes only the checkout's
political adapter for testing before a rebuild. No engine or random rolls.
"""
from argparse import ArgumentParser
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
from check_engine_scopes import named, statements
from check_mode264 import Replay
from prepare_dpe46 import block, compact, need, read

ADAPTER = Path(__file__).resolve().parents[1]/'integrations/politics/mod/sihai_politics'
HOOK = 'common/on_actions/dpe_event_init_on_actions.txt'
INIT = 'zz_dpe_event_initializer.txt'
FILE = 'cc_emancipation_event.txt'
POLITICS = 'sihai_politics79.txt'
MOVEMENT = 'cc_emancipation_movement'
CRACKDOWN = 'cc_emancipation_oppress'


def events(root, filename):
    return {named(v, 'id'):v for k,v,_ in statements(root/'events',filename)
            if k in ('carrier_event','country_event')}


def children(body, key):
    for k,v,_ in body:
        if k == key:
            yield v
        if isinstance(v, list):
            yield from children(v, key)


def require_call(event, receiver, name):
    need(any(named(row,'id') == name for row in children(event, receiver)), 'Missing call to '+name)


def route(mod, workshop):
    hooks = read(mod, 'common/on_actions/ccevents_global_flag.txt')
    for name in ('on_game_start', 'on_monthly_pulse'):
        need('ccflags.999' in compact(block(hooks, name)), 'Missing DPE activation '+name)
    start = read(mod,'events/ccevents_global_flag.txt')
    need('id=ccflags.999' in compact(start) and
         'set_global_flag = "dynamic_political_events_active"' in start,
         'Review DPE activation writer')
    profiles = [mod]
    if workshop:
        dpe, fix = workshop/'1227620643', workshop/'3804350662'
        profiles.extend([dpe,fix])
        provider = fix if (fix/'events'/FILE).is_file() else dpe
        need(compact(read(mod,'events/'+FILE)) == compact(read(provider,'events/'+FILE)),
             'Review DPE event provider')
    for root in profiles:
        pulse = block(read(root,HOOK),'on_bi_yearly_pulse_country')
        need('dpe_init.1002' in compact(pulse), 'Missing DPE pulse')
        require_call(events(root,INIT)['dpe_init.1002'],'carrier_event','cc_emancipation.1000')
    chain = events(mod,FILE)
    for begin,end in [('1000','1'),('1','3'),('3','4'),('4','5')]:
        require_call(chain['cc_emancipation.'+begin],'carrier_event','cc_emancipation.'+end)
    fourth = named(chain['cc_emancipation.4'],'immediate')
    require_call(named(named(fourth,'else'),'owner'),'country_event','cc_emancipation.6')
    sixth = chain['cc_emancipation.6']
    options = {named(v,'name'):v for k,v,_ in sixth if k=='option'}
    need(named(named(options['cc_emancipation.1.A'],'set_policy'),'option') == 'slavery_not_allowed'
         and named(options['CCOPPRESS'],'ai_chance'), 'Review DPE outcomes')
    def flags(rows):
        return {named(v,'flag'):360*int(named(v,'years')) for k,v,_ in rows if k=='set_timed_country_flag'}
    default = flags(named(sixth,'immediate'))
    oppression = flags(options['CCOPPRESS'])
    need(default.get(MOVEMENT)==3600 and oppression.get(CRACKDOWN)==3600 and
         all(CRACKDOWN not in flags(v) for k,v in options.items() if k!='CCOPPRESS'),
         'Review national flag ownership, scope or duration')
    return default, oppression


class Country(Replay):
    def __init__(self, mod, adapter):
        super().__init__(mod)
        for filename in ('sihai_plan.txt','sihai_domestic78.txt'):
            self.triggers.update({k:v for k,v,_ in statements(mod/'common/scripted_triggers',filename)
                                  if k in ('sh_domestic78_crisis','sh_mode30_civil','sh_mode30_muster')})
        for root,filename,ident in [(mod,'sihai.txt','sihaiwater.6'),(adapter,POLITICS,'sihaipolitics.1')]:
            pulse = block(read(root,'common/on_actions/'+filename),'on_monthly_pulse_country')
            need(ident in compact(pulse),'Missing monthly hook '+ident)
        need('sh_mode30_tick=yes' in compact(read(mod,'events/sihai.txt')), 'Missing monthly arbiter')
        sample = events(adapter,POLITICS)['sihaipolitics.1']
        self.guard = named(sample,'trigger')
        self.effects['sample'] = named(sample,'immediate')

    def start(self):
        super().start()
        self.enabled = True
        self.facts.update(is_gestalt=False, allows_slavery=True, sh_d35_hold=False,
                          sh_unmanaged36=False,sh_peace39_clear=True)

    def test(self, term, args):
        k,v,_ = term
        if k=='has_global_flag':
            return self.enabled and v=='dynamic_political_events_active'
        if k=='any_situation':
            return False
        return super().test(term,args)

    def month(self, late=False):
        self.day += 30
        if late:
            self.run('sh_mode30_tick')
        if all(self.test(term,{}) for term in self.guard):
            self.run('sample')
        if not late:
            self.run('sh_mode30_tick')
        return self.mode

    def grant(self, effects):
        for flag,days in effects.items():
            self.until[flag]=self.day+days


def check(mod,workshop,source=False,old=False):
    general, punishment = route(mod,workshop)
    both = {**general, **punishment}
    c = Country(mod,ADAPTER if source else mod)
    for late in (False,True):
        c.start()
        c.month(late)
        c.grant(both)
        actual = [c.month(late) for _ in range(7)]
        # A 90-day shock is visible for three votes if sampled first, two
        # if sampled late. The first clear vote still holds recovery.
        expected = [0]*7 if old else ([0,3,3,3] if late else [3,3,3,3])+[0]*3
        need(actual==expected, 'Monthly modes '+str(actual)+' expected '+str(expected))
        if old:
            continue
        need('sh118_dpe_seen' in c.until, 'Shock was not consumed')
        need(c.test(('sh_mode30_civil','yes',None),{}), 'Development did not reopen')
        for _ in range(18):
            need(c.month(late)==0 and not c.live('sh_dpe79_shock'), 'Ten-year marker retriggered')
    if old:
        print('Prior adapter: crackdown left the country in development.')
        return
    for reason in ('old_save','gap','war','cooldown','gestalt','abolished','local','peaceful','incomplete',
                   'disabled','unenrolled'):
        c.start()
        if reason!='old_save':
            c.month()
        if reason=='gap':
            c.day += 60
        if reason=='cooldown':
            c.grant({'sh_dpe79_rest':60})
        c.enabled = reason!='disabled'
        c.facts['sh_028_active'] = reason!='unenrolled'
        c.facts.update(is_at_war=reason=='war',is_gestalt=reason=='gestalt',allows_slavery=reason!='abolished')
        c.grant({'local':{'cc_emancipation_first_strike':3600},'peaceful':general,
                 'incomplete':punishment}.get(reason,both))
        c.month()
        c.facts['is_at_war']=False
        c.facts['allows_slavery']=True
        c.month()
        need(not c.live('sh_dpe79_shock'), 'False shock '+reason)
    c.start()
    c.grant({'sh_w30_committed':600,'sh_w30_window':600})
    need(c.month()==4 and c.test(('sh_mode30_muster','yes',None),{}),'No initial muster')
    c.grant(both)
    need(c.month()==3 and not c.test(('sh_mode30_muster','yes',None),{})
         and not c.test(('sh_mode30_civil','yes',None),{}), 'Shock did not suspend discretionary decisions')
    c.facts['is_at_war']=True
    need(c.month()==5,'Domestic shock delayed wartime response')
    print('PASS: DPE chain, both monthly orders, 11 negative cases, muster pause, war priority, recovery.')


if __name__=='__main__':
    p = ArgumentParser(description=__doc__)
    p.add_argument('player',type=Path)
    p.add_argument('--before',type=Path)
    p.add_argument('--workshop',type=Path)
    p.add_argument('--source',action='store_true')
    args=p.parse_args()
    if args.before:
        check(args.before,None,old=True)
    if args.source:
        print('Using checkout political adapter with installed campaign rules.')
    check(args.player,args.workshop,args.source)
