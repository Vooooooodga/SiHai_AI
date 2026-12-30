"""Exercise two dated reversals through the actual trend, defence and alert scripts.

python3 -IB tools/check_recurrence281.py PLAYER [OBSERVER] [--before PRIOR]
Only the observer's power and already available comparison tiers are inputs.
This does not run the engine, purchase a ship or infer any rival's intent.
"""
from argparse import ArgumentParser
from decimal import Decimal
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
from check_engine_scopes import DEFAULT, named, statements, subst
from check_mode264 import Replay, COMPARE
from prepare_dpe46 import need


class Border(Replay):
    def __init__(self, mod):
        def load(kind):
            return {k:v for fname in ('sihai_trend.txt', 'sihai_warning166.txt')
                    for k,v,_ in statements(mod/'common'/kind, fname)}
        self.effects = load('scripted_effects')
        self.triggers = load('scripted_triggers')

    def reset(self, ai=True, level=5):
        self.day, self.tier, self.own, self.level = 0, 0, 100, level
        self.ai, self.contact, self.stale, self.peer = ai, True, False, False
        self.values, self.until = {}, {'sh_stellar79':9999}
        self.facts = dict(sh_028_active=True, is_at_war=False, sh_pressure=False,
                          sh236_quiet=True, is_country_type='default', is_nomadic=False,
                          is_subject=False, is_democratic_authority=False, is_pacifist=False,
                          is_militarist=False, is_xenophobe=False, is_fanatic_militarist=False,
                          has_ethic='other', sh196_selected_watch=True, sh193_reserved=False)
        return self

    def test(self, term, args):
        k,v,where = term
        if k in ('from','prev','any_neighbor_country'):
            old = self.peer
            self.peer = True if k != 'prev' else not old
            try:
                return all(self.test(x,args) for x in v)
            finally:
                self.peer = old
        if k=='is_ai':
            need(self.peer, 'Controller must refer to the observed country')
            return self.ai==(v=='yes')
        if k=='has_country_flag':
            need(not self.peer, 'Observer owns the history')
            return self.live(subst(v,args).replace('@prev','@from'))
        if k=='timed_flag_days_left':
            flag, bound = v
            key = subst(flag[1],args).replace('@prev','@from')
            return self.live(key) and COMPARE[bound.operator](self.until[key]-self.day,int(subst(bound[1],args)))
        if k=='relative_power':
            target, axis, op = v
            need(not self.peer and subst(axis[1],args)=='fleet' and op[1]=='equivalent'
                 and subst(target[1],args) in ('from','prev'), str(where))
            return COMPARE[op.operator](self.tier,0)
        if k in ('is_difficulty','fleet_power'):
            need(not self.peer, 'Private power read')
            return COMPARE[term.operator](self.level if k=='is_difficulty' else self.own, int(v))
        if k=='is_variable_set':
            return v in self.values
        if k=='check_variable':
            name, op = v
            need(not self.peer and op[1]=='trigger:fleet_power', str(where))
            return COMPARE[op.operator](self.values[name[1]],self.own)
        if k in ('has_intel','has_stale_intel'):
            need(subst(named(v,'intel'),args)=='relative_fleet', str(where))
            return self.stale if k=='has_stale_intel' else self.contact
        if k in ('has_communications','is_neighbor_of','exists'):
            return self.contact
        if k in ('has_non_aggression_pact','has_research_agreement','has_defensive_pact',
                 'has_commercial_pact','has_truce','is_in_federation_with','has_overlord',
                 'is_overlord_to','has_rival'):
            return self.facts.get(k,False)
        if k in self.facts:
            return self.facts[k]=={'yes':True,'no':False}.get(v,v)
        return super().test(term,args)

    def execute(self, body, args):
        taken = False
        for term in body:
            k,v,where = term
            if k in ('if','else_if','else'):
                if k=='if':
                    taken = False
                if not taken and all(self.test(x,args) for x in named(v,'limit',[])):
                    taken = True
                    self.execute(v,args)
            elif k=='clear_variable':
                self.values.pop(v)
            elif k in ('set_variable','multiply_variable'):
                name, value = named(v,'which'), named(v,'value')
                if k=='set_variable':
                    self.values[name] = Decimal(self.own) if value=='trigger:fleet_power' else self.values[value]
                else:
                    self.values[name] *= Decimal(value)
            else:
                super().execute([term],args)

    def read(self, day, tier, own=100):
        self.day, self.tier, self.own = day, tier, own
        self.until.update({'sh143_navy@from':day+240,'sh_read_mid@from':day+450})
        self.run('sh_trend_observe')
        return self

    def qualifies(self, days=0):
        self.peer = True
        try:
            return all(self.test(t,dict(DAYS=str(days))) for name in ('sh166_contact','sh166_danger')
                       for t in self.triggers[name])
        finally:
            self.peer = False

    def review(self):
        # One real, matching open WATCH. A short rest permits an alert but
        # leaves spending to the ordinary next monthly allocation.
        who = 'ai' if self.ai else 'player'
        for f in ('sh166_a@from','sh192_selected_'+who,'sh166_watch','sh166_watch@from'):
            self.until[f] = self.day+100
        self.until['sh166_rest'] = self.day+20
        self.run('sh166_report')
        return all(self.test(t,{}) for t in self.triggers['sh166_alert_live'])


def check(mod, old=False):
    r = Border(mod)
    def twice(ai=True, level=5, first=100, last=100):
        # Intervals follow the recorded March / November / November / November
        # sequence. Absolute domestic power is controlled, never reconstructed.
        r.reset(ai,level).read(0,0).read(256,-1,first)
        need(not r.qualifies(), 'Single reversal was sufficient')
        return r.read(616,0).read(976,-1,last)

    for ai in (False,True):
        for level in range(7):
            expected = not old and level>4
            need(twice(ai,level).qualifies(55)==expected, 'Wrong defence reason')
            need(r.review()==expected, 'Wrong live alert')
    for loss in (80,99):
        need(not twice(first=loss).qualifies() and not twice(last=loss).qualifies(), 'Domestic decline')
    for veto in ('is_democratic_authority','is_pacifist','has_commercial_pact','has_defensive_pact',
                 'has_non_aggression_pact','has_research_agreement','has_truce','is_in_federation_with'):
        twice().facts[veto] = True
        need(not r.qualifies(), 'Ignored '+veto)
    twice().until['sh_aid28_proven@from'] = 1200
    need(not r.qualifies(), 'Forgot recent aid')
    twice().stale = True
    need(not r.qualifies(), 'Stale evidence')
    twice().ai = False
    need(not r.qualifies(), 'Controller changed before spending')
    r.reset().read(0,0).read(256,-1).read(616,-1).read(976,-1)
    need(not r.qualifies(), 'Repeated reading counted twice')
    r.reset().read(0,0).read(256,-1).read(616,0)
    r.ai = False
    need(not r.read(976,-1).qualifies(), 'Player inherited a prior controller’s fall')
    for delay in (1079,1080):
        r.reset().read(0,0).read(256,-1).read(256+delay-360,0).read(256+delay,-1)
        need(r.qualifies()==(delay<1080 and not old), 'Three-year boundary')
    r.reset().read(0,0).read(256,-1)
    r.until = {k.replace('@from','@other'):v for k,v in r.until.items()}
    need(not r.read(616,0).read(976,-1).qualifies(), 'Borrowed another peer’s history')
    r.reset().read(0,0).read(256,-1)
    r.run('sh_trend_clear_axis', AXIS='fleet',PEER='from')
    need(not r.read(616,0).read(976,-1).qualifies(), 'Interrupted comparison')
    twice().read(979,0)
    need(not r.read(980,-1).qualifies(), 'Reactivated a refuted comparison during rest')
    twice().day += 240
    need(not r.qualifies(), 'Expired assessment')
    need(r.reset().read(0,0).read(256,-1,120).qualifies(), 'Existing growth case lost')
    print(mod.parent.parent.name, 'repeated parity reversal -> dated alert:', not old,
          'both controllers, 7 levels, vetoes, expiry and controls passed')


if __name__=='__main__':
    parser = ArgumentParser()
    parser.add_argument('mods', type=Path, nargs='*', default=[DEFAULT])
    parser.add_argument('--before',type=Path)
    opts = parser.parse_args()
    if opts.before:
        check(opts.before,True)
    for path in opts.mods:
        check(path)
