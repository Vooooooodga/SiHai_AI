"""Replay mineral feedback and the next choice from the real scripts.

python3 -IB tools/check_response280.py [GENERATED_MOD ...] [--before OLD_MOD]
Use fixed messages, contacts and economic conditions. No game RNG, policy,
local market transaction or shipment is simulated.
"""
from argparse import ArgumentParser
from decimal import Decimal as D
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
from check_engine_scopes import DEFAULT, Statement, named, statements, subst
from check_sources274 import Sources, COMPARE
from prepare_dpe46 import need


class Correspondence(Sources):
    def __init__(self, mod):
        super().__init__(mod)
        self.effects.update({k:v for f in ('source','choice')
                             for k,v,_ in statements(mod/'common/scripted_effects','sihai_'+f+'.txt')})
        self.triggers.update({k:v for k,v,_ in statements(mod/'common/scripted_triggers','sihai_source.txt')
                              if k=='sh_update_channel'})
        self.review = self.events['sihaiwater.5']

    def clear(self, level=4):
        self.reset()
        self.flags.clear()
        self.level=level
        self.facts.update(exists=True, has_source_for_sihai=True, sh_executive_room=False,sh_player28_supplier=False)

    def test(self, row):
        k,v,_=row
        if k=='timed_flag_days_left':
            return COMPARE[v[-1].operator](self.flags.get(named(v,'flag'),0),int(named(v,'value')))
        return super().test(row)

    def age(self, days):
        self.flags={k:v-days for k,v in self.flags.items() if v>days}

    def bind(self, body, args=None):
        # Name the same correspondent ROOT in receipts and FROM in .5.
        for row in body:
            k,v,at=row
            if k in self.effects and isinstance(v,list):
                yield from self.bind(self.effects[k],dict((a,b) for a,b,_ in v))
            else:
                value=(list(self.bind(v,args)) if isinstance(v,list)
                       else subst(v,args or {}).replace('@from','@root'))
                yield Statement(k,row.operator,value,at)

    def feedback(self, kind):
        if kind in ('correct','confirm'):
            self.flags.update(sh_report=115,sh_spare=115,sh_due=45,sh_short=44)
            self.flags['sh_source@root']=115
            if kind=='correct':
                receipt=named(self.effects['sh_mineral28_retract'],'from')
            else:
                arm=named(self.effects['sh_echo'],'if')
                need(all(map(self.test,named(arm,'limit'))),'No current update')
                receipt=named(arm,'from')
            self.execute(list(self.bind(receipt)))
        else:
            self.flags.update(sh_report=90,sh_spare=90,sh_due=20,sh_short=44)
            self.flags.update({'sh_source@root':90,'sh_pledge28_received@root':10})
            if kind=='miss':
                self.flags.update(sh_rx_attempt=35,sh_ask29_ack=15)
                self.flags.update({'sh_rx_open@root':15,'sh_rx28_window@root':15})
            need(all(map(self.test,self.bind(named(self.review,'trigger')))),'Review not eligible')
            self.execute(list(self.bind(named(self.review,'immediate'))))
        # Allow another question after both the 360-day outbound lock
        # and the 360-day local retry window following day 90.
        self.age(510)

    def scores(self):
        direct = self.weight()
        self.peer='other'
        need(all(map(self.test,self.eligible)),'Unrelated supplier lost')
        other = D(named(self.weights,'base'))
        for k,v,_ in self.weights:
            if k=='modifier' and all(self.test(r) for r in v if r[0]!='factor'):
                other *= D(named(v,'factor'))
        need(other==1,'History leaked to the other supplier')
        self.peer='root'
        return direct


def replay(mod, before=False):
    b=Correspondence(mod)
    for kind in ('correct','confirm'):
        b.clear()
        b.feedback(kind)
        need(b.scores()==D('1.2'),'Initial reply changed')
        b.feedback(kind)
        high=b.scores()
        need(high==D('1.2' if before else '1.5'),'Repeat reply ignored or counted twice')
        b.age(120)
        need(b.scores()==D('1.2'),'Expired second tier retained')
        b.clear(3)
        b.feedback(kind)
        b.feedback(kind)
        need(b.scores()==D('1.2'),'Second tier below difficulty four')
    b.clear()
    # Immediately unavailable supplier only logs silence. A later
    # unacknowledged promise is also distinct from a missed check-in.
    b.execute(named(named(b.effects['sh_approach'],'random_relation'),'else'))
    need(not b.flags,'Unavailable supplier changed credit or retry flags')
    b.feedback('unacknowledged')
    need(b.scores()==1 and 'sh_missed@root' not in b.flags,'Silence debited')
    b.feedback('miss')
    need(b.scores()==1 and 'sh_missed@root' in b.flags,'Ambiguous first miss debited')
    b.feedback('miss')
    need(b.scores()==D('0.5'),'Missing first debit')
    b.feedback('miss')
    low=b.scores()
    need(low==D('0.5' if before else '0.4'),'Repeated debit ignored or counted twice')
    b.feedback('correct')
    need('sh_two_late@root' not in b.flags and 'sh_missed@root' not in b.flags and
         'sh_late_peer@root' in b.flags and b.scores()==D('0.6'),'Correction did not repair one step')
    b.clear()
    b.flags.update({'sh_asking':15,'sh_wait@root':15,'sh_short':44})
    b.execute(named(b.effects['sh_mineral28_decline'],'from'))
    need(not all(map(b.test,b.eligible)) and b.flags.get('sh_decline@root')==720 and
         b.flags.get('sh_ore28_retry')==180 and 'sh_scored@root' not in b.flags,
         'Explicit refusal did not pause the correct peer neutrally')
    b.age(720)
    need(b.scores()==1,'Refusal survived its cooldown')
    # Two eligible contacts, observed correspondent first. Hold the
    # quantile fixed to isolate the change in supplier selection.
    for weight,q,selected in ((high,D('0.55'),not before),(low,D('0.30'),before)):
        need((q*(weight+1)<weight)==selected,'Wrong weighted interval')
    print('response280',mod,'repeat weight',high,'repeated debit',low,
          'peer isolation, age, recovery, refusal, silence, difficulty OK')


if __name__=='__main__':
    p=ArgumentParser(description=__doc__)
    p.add_argument('mods',nargs='*',type=Path)
    p.add_argument('--before',type=Path)
    args=p.parse_args()
    if args.before: replay(args.before,True)
    for mod in (DEFAULT,*args.mods): replay(mod)
