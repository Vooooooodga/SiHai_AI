"""Replay mineral correspondence from dispatch, through AI replies and the next search.

python3 -IB tools/check_source290.py [PLAYER ...]
Two trading peers, controlled legal draws, fixed public eligibility, no policy
changes. Expire every dispatch, receipt and review on its own script clock.
"""
from argparse import ArgumentParser
from decimal import Decimal
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
from check_engine_scopes import DEFAULT, named, statements, subst
from check_response280 import Correspondence, COMPARE
from prepare_dpe46 import need


class Peer(Correspondence):
    def __init__(self, mod):
        super().__init__(mod)
        self.clear()
        self.triggers.update({k:v for name in ('sihai','sihai_source')
            for k,v,_ in statements(mod/'common/scripted_triggers',name+'.txt')
            if k in ('sh_ready','sh_free','sh_surplus','sh_ask29_ticket','sh_ask29_public',
                     'sh_pledge28_channel','has_source_for_sihai')})
        self.events.update({named(v,'id'):v for k,v,_ in statements(mod/'events','sihai_choice.txt')
                            if k=='country_event'})
        self.facts.update(sh_alarm=False, sh_access39_free=True, sh_margin79_minerals=False,
                          sh_mode30_muster=False, sh_mineral28_channel=False)

    def test(self, row):
        k,v,_ = row
        if k in ('root','from'):
            return all(map(getattr(self.pair,k).test,v))
        if k == 'has_monthly_income' and named(v,'resource') == 'minerals':
            return COMPARE[v[-1].operator](self.net, int(named(v,'value')))
        if k == 'has_country_flag':
            return v.replace('@from','@root').replace('@prev','@'+self.peer) in self.flags
        return super().test(row)

    def apply(self, rows, args=None):
        taken = False
        args = args or {}
        for k,v,loc in rows:
            if k in ('limit','log','modifier'):
                continue
            if k in ('if','else_if','else'):
                if k=='if': taken = False
                checks = named(v,'limit',[])
                if args: checks = self.bind(checks,args)
                if not taken and all(map(self.test,checks)):
                    self.apply(v,args)
                    taken = True
            elif k == 'from':
                self.pair.other(self).apply(v,args)
            elif k == 'random_list':
                choice = self.pair.draws.pop(0)
                self.apply(named(v,choice),args)
            elif k == 'country_event':
                need(named(named(v,'scopes'),'from') == ('root' if self is not self.pair.root else 'from'),
                     'Wrong return address')
                self.pair.queue.append((self.pair.day+int(named(v,'days')),named(v,'id'),self))
            elif k in ('set_timed_country_flag','remove_country_flag'):
                key = subst(v if isinstance(v,str) else named(v,'flag'),args).replace('@from','@root')
                if k=='remove_country_flag': self.flags.pop(key,None)
                else: self.flags[key]=int(named(v,'days'))
            elif k in self.effects:
                env = {a:subst(b,args) for a,b,_ in v} if isinstance(v,list) else {}
                self.apply(self.effects[k],env)
            else:
                raise ValueError('Unhandled action '+k+' '+str(loc))


class Pair:
    def __init__(self, mod):
        self.buyer, self.seller = Peer(mod), Peer(mod)
        self.buyer.pair = self.seller.pair = self
        self.reset(self.buyer)
        self.day = 0

    def other(self, peer):
        return self.seller if peer is self.buyer else self.buyer

    def reset(self, owner):
        self.root = owner
        setattr(self,'from',self.other(owner))

    def advance(self, day):
        need(day>=self.day,'Reversed clock')
        for country in (self.buyer,self.seller):
            country.age(day-self.day)
        self.day = day

    def contact(self, reply, *, stop=None, late=False):
        b,s = self.buyer,self.seller
        self.reset(b)
        start = self.day
        self.draws = {'confirm':['55','45'], 'correction':['55','45','80'],
                      'miss':['55','45','20'], 'decline':['40'], 'cancel':[]}[reply]
        self.queue = []
        s.stock,s.net = 600,10
        b.stock,b.net,b.price = 600,-30,180
        b.flags.update(sh_short=44,sh_confirmed_short=44)
        need(all(map(b.test,b.eligible)), 'Ineligible contact')
        before = b.orders
        b.ask()
        need(b.orders==before+1 and b.flags.get('sh_out')==360, 'No new letter')
        self.reset(b)
        seller = named(named(b.effects['sh_approach'],'random_relation'),'else_if')
        need(all(map(s.test,named(seller,'limit'))),'Unavailable seller')
        s.apply(seller)
        seen = []
        while self.queue:
            current,event,receiver = min(self.queue)
            self.queue.remove((current,event,receiver))
            self.advance(current)
            self.reset(receiver)
            day = current-start
            seen.append(day)
            # The buyer remains in a monthly deficit, unless the controlled
            # cancellation case intervenes before the first answer.
            b.flags.update(sh_short=44,sh_confirmed_short=44)
            b.stock = 600 - 30*(day//30)
            if day == 30:
                if stop=='stock': b.stock=1000
                if stop=='income': b.net=-1
                if stop=='recovery': b.net=0
                if stop=='alarm': b.flags.pop('sh_short')
                if stop=='intel': b.direct=True
                if stop=='floor': b.stock=100
            if day == 95 and late: s.flags['sh_pace']=11
            if day >= 95 and reply in ('correction','miss'): s.net=2
            v = receiver.events[event]
            eligible = all(map(receiver.test,named(v,'trigger')))
            if reply=='correction' and event=='sihaiwater.5':
                need(not eligible and 'sh_report' not in b.flags, 'Reopened corrected report')
                continue
            need(eligible,f'Inactive {event} at {day}: {b.flags} / {s.flags}')
            receiver.apply(named(v,'immediate'))
            if day==30 and reply in ('confirm','miss','correction'):
                need(b.flags.get('sh_pledge28_received@root')==100 and
                     s.flags.get('sh_pledge28_sent@root')==85 and 'sh_scored@root' not in b.flags,
                     'An initial pledge is not an update')
        need(not self.draws,'Missing decision')
        self.reset(b)
        return seen


def replay(mod):
    for reason in ('stock','income','recovery','alarm','intel','floor'):
        pair=Pair(mod)
        need(pair.contact('cancel',stop=reason)==[30],'Unnecessary seller decision')
        b=pair.buyer
        b.direct=False
        need(b.scores()==1 and b.flags.get('sh_out')==330 and
             not set(b.flags)&{'sh_asking','sh_report','sh_missed@root','sh_scored@root','sh_decline@root'},
             'Withdrawal harmed correspondent: '+reason)
    pair=Pair(mod)
    need(pair.contact('decline')==[30] and pair.buyer.flags.get('sh_decline@root')==720 and
         'sh_scored@root' not in pair.buyer.flags, 'Explicit refusal scored')
    for kind in ('confirm','correction','miss'):
        pair=Pair(mod)
        picks=[]
        for index in range(2):
            seen=pair.contact(kind,late=bool(index))
            need(seen==[30,92,95]+([107] if index else [])+([115 if not index else 117] if kind=='confirm' else [])+[120],
                 f'Unexpected {kind} schedule: {seen}')
            pair.advance((index+1)*480)
            weight=pair.buyer.scores()
            need(weight==Decimal((('1','0.5') if kind=='miss' else ('1.2','1.5'))[index]),
                 f'Wrong weight after {kind}: {weight}')
            # Hold the second legal supplier's weight at one and the draw
            # fixed. Only the contacted supplier's recorded conduct changes.
            quantile = Decimal('0.4' if kind=='miss' else '0.55')
            picks.append('prior' if quantile*(weight+1)<weight else 'other')
        expected=['prior','other'] if kind=='miss' else ['other','prior']
        need(picks==expected, 'Unchanged supplier choice after '+kind)
        if kind=='miss':
            pair.contact(kind)
            pair.advance(1440)
            need(pair.buyer.scores()==Decimal('0.4'),'Third missed follow-up not reflected')
            pair.contact('correction')
            pair.advance(1920)
            need(pair.buyer.scores()==Decimal('0.6'),'Unrepaired supplier after correction')
    print('source290',mod,'withdrawals neutral, explicit refusal, day 65/77 after receipt.',
          'Fixed draw: confirm/correct other->prior, repeated acknowledged miss prior->other.')


if __name__=='__main__':
    p=ArgumentParser(description=__doc__)
    p.add_argument('mods',nargs='*',type=Path)
    args=p.parse_args()
    for mod in (DEFAULT,*args.mods): replay(mod)
