"""Replay .2 (pact break), .121 (recontact) and the monthly .6 mineral choice.

python3 -IB tools/check_sources274.py [MOD ...] [--before-reconnect PRIOR_MOD]
Contacts are open at the next decision. Replay referral cleanup, candidate weight
and a controlled SPARE receipt. No simulated roll, payment or trade.
"""
from argparse import ArgumentParser
from decimal import Decimal
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
from check_engine_scopes import DEFAULT, Statement, named, statements, subst
from check_quote265 import Buyer, COMPARE
from prepare_dpe46 import need


class Sources(Buyer):
    def __init__(self, mod):
        super().__init__(mod, monthly=True)
        self.effects.update({k:v for f in ('strategy','quotes','estimate')
                             for k,v,_ in statements(mod/'common/scripted_effects','sihai_'+f+'.txt')})
        self.triggers.update({k:v for f in ('sihai','sihai_memory','sihai_source')
                              for k,v,_ in statements(mod/'common/scripted_triggers',f+'.txt')
                              if k in ('sh_link','sh_contact','sh_valid_referrer','sh_valid_pick','sh_double_check')})
        event = named(self.events['sihaiwater.2'],'immediate')
        self.cancel, = (v for k,v,_ in event if k=='from' and
                        any(named(body,'sh_mineral28_cancel') for key,body,_ in v if key=='if'))
        relation = named(self.effects['sh_approach'],'random_relation')
        self.eligible = named(relation,'limit')
        self.weights = named(relation,'weights')

    def reset(self):
        self.start(400,-10)
        self.price = 130
        # Addresses in the buyer's ledger. ROOT at .4 is the supplier.
        self.flags.update({'sh_hint':200,'sh_tip_lock':225,'sh_via@broker':200,
                           'sh_pick@root':200,'sh_tip45_useful@broker':400,
                           'sh_tip45_useful@other':380,'sh_prompt@root':310})
        self.peer = 'root'
        self.stronger = False
        self.facts.update(dict.fromkeys(('is_same_value','is_at_war_with','has_commercial_pact',
            'sh_middle','sh_late','opinion','sh_role44_stake','sh_account50_partner','sh_bond28_wary',
            'sh_account28_discretion','has_stale_intel','is_neighbor_of','is_materialist','sh_conf39_verify'),False))

    def test(self, row):
        k,v,_ = row
        if k=='any_relation':
            for self.peer in ('broker','root','other'):
                if all(map(self.test,v)): return True
            return False
        if k=='has_country_flag': return v.replace('@prev','@'+self.peer) in self.flags
        if k=='has_intel' and named(v,'who')=='prev':
            intel = named(v,'intel')
            need(intel in ('resource_production','intel_economy_relative_power'),intel)
            return self.direct if intel=='resource_production' else True
        if k=='relative_power':
            need(named(v,'category')=='economy' and named(v,'who')=='prev' and
                 named(v,'value')=='equivalent','Unexpected power comparison')
            return COMPARE[v[-1].operator](-1 if self.stronger else 0,0)
        return super().test(row)

    def bound(self, body, peer):
        # Bind the event address before .6 changes the scope back to the buyer.
        def expand(rows, args):
            for row in rows:
                k,v,loc = row
                if k in self.effects and isinstance(v,list):
                    yield from expand(self.effects[k],{a:peer if b=='root' else subst(b,args) for a,b,_ in v})
                else:
                    value = list(expand(v,args)) if isinstance(v,list) else subst(v,args)
                    yield Statement(k,row.operator,value,loc)
        return list(expand(body,{'PEER':peer}))

    def break_pact(self, peer):
        need(named(named(named(self.cancel,'if'),'sh_mineral28_cancel'),'PEER')=='root','Wrong signatory')
        self.execute(self.bound(self.cancel,peer))

    def weight(self):
        self.peer = 'root'
        need(all(map(self.test,self.eligible)),'Supplier no longer eligible')
        score = Decimal(named(self.weights,'base'))
        for k,v,_ in self.weights:
            if k=='modifier' and all(self.test(r) for r in v if r[0]!='factor'):
                score *= Decimal(named(v,'factor'))
        return score

    def spare(self):
        self.answer()
        need(self.rolls==1,'No response draw')
        # Hold the public reply fixed. Stop before scheduling the day-90 review.
        for row in named(self.effects['sh_accept'],'from'):
            k,v,loc = row
            if k=='country_event':
                need(named(v,'id')=='sihaiwater.5' and 'sh_spare' in self.flags,'Wrong reply')
                return
            if k=='set_timed_country_flag' and named(v,'flag')=='$KIND$':
                v = [Statement(key,'=',subst(val,{'KIND':'sh_spare'}),at) for key,val,at in v]
            self.execute([Statement(k,row.operator,v,loc)])
        raise ValueError('Missing receipt review')


def recontact(mod, old=False):
    # Break and restore the link between monthly reviews. No outstanding
    # record on the opposite side. Contacts are legal again before .6.
    b = Sources(mod)
    event, = (v for k,v,_ in statements(mod/'events','sihai_age.txt')
              if k=='country_event' and named(v,'id')=='sihaiwater.121')
    gate=named(named(event,'trigger'),'OR')
    action=named(event,'immediate')
    for side,effects,target in ((gate,action,'from'),(named(gate,'from'),named(action,'from'),'root')):
        need(named(named(side,'sh_contact_memory'),'PEER')==target and
             named(named(named(effects,'if'),'sh_break_contact'),'PEER')==target,
             'Wrong recontact address')
    trigger, = (v for k,v,_ in statements(mod/'common/scripted_triggers','sihai_stakes.txt')
                if k=='sh_contact_memory')
    need(named(named(b.effects['sh_break_contact'],'sh_tip45_cancel'),'PEER')=='$PEER$',
         'Lost referral cancellation')
    total=0
    for peer in ('broker','root','other'):
        for prior in (False,True):
            for price in (130,180):
                b.reset()
                b.stock,b.net,b.price=300,-30,price
                b.facts['sh_has_quote_memory']=False
                if not prior: del b.flags['sh_tip45_useful@broker']
                # Evaluate the installed memory selector. Only replay the
                # referral ledger of the buyer, not unrelated aid or war effects.
                gate=b.bound(trigger,peer)
                if all(map(b.test,gate)):
                    b.execute(b.bound(b.effects['sh_tip45_cancel'],peer))
                # The stale addresses are tombstones. They must not keep
                # firing .121 after the hint was retired.
                need(not all(map(b.test,gate)), 'Reopened expired endorsement')
                usable=old or peer=='other'
                need(('sh_hint' in b.flags)==usable and b.flags['sh_tip_lock']==225 and
                     b.flags['sh_prompt@root']==310,'Stale lead or damaged cooldown')
                b.ask()
                search=usable or price==180
                need((b.orders,b.flags.get('sh_quote_wait'))==((1,None) if search else (0,55)),
                     'Wrong monthly decision')
                if search:
                    boosted=prior and peer!='broker'
                    expected='1.68' if boosted else '1.2'
                    need(b.weight()==Decimal(expected if usable else '1'), 'Wrong supplier bonus')
                total+=1
    print('Recontact',total,'cases. Endpoints at 130 / 180:',
          'search / search x1.2 or x1.68' if old else 'local quote / search x1',
          '| other contacts: bonus unchanged')


def replay(mod, before=False):
    b = Sources(mod)
    for peer in ('broker','root','other'):
        b.reset()
        b.break_pact(peer)
        once = b.flags.copy()
        b.break_pact(peer)
        need(once==b.flags and b.flags['sh_tip_lock']==225 and b.flags['sh_prompt@root']==310,
             'Duplicate callback changed the lock or direct experience')
        usable = before or peer=='other'
        need(('sh_hint' in b.flags)==usable, 'Wrong introduction after break with '+peer)
        for source in ('broker','other'):
            need(('sh_tip45_useful@'+source in b.flags)==(before or peer!=source),'Wrong referral history')
        # Compare both domestic prices inside the same twelve-month window.
        b.stock,b.net = 300,-30
        b.ask()
        need((b.orders,b.flags.get('sh_quote_wait'))==((1,None) if usable else (0,55)),peer)
        # When the local quote is too expensive the supplier remains eligible
        # on its own merits. No blanket ban follows a lapsed endorsement.
        b.reset()
        b.stock,b.net = 300,-30
        b.price = 180
        b.break_pact(peer)
        b.ask()
        need(b.orders==1 and b.flags.get('sh_probe')==120,'No search after '+peer)
        need(b.weight()==(Decimal('1.68') if usable else 1),'Unexpected endorsement after '+peer)
        # A break after dispatch must also sever the exact attribution link.
        b.reset()
        del b.flags['sh_hint']
        b.flags.update({'sh_tip45_broker@broker':95,'sh_tip45_supplier@root':95,
                        'sh_tip45_lock':105,'sh_out':310,'sh_pace':40})
        b.break_pact(peer)
        for name,source in (('broker','broker'),('supplier','root')):
            need(('sh_tip45_'+name+'@'+source in b.flags)==(before or peer!=source),'Wrong '+name)
        need((b.flags['sh_tip45_lock'],b.flags['sh_out'],b.flags['sh_pace'])==(105,310,40),'Cooldown changed')
    for late in (False,True):
        for stronger in (False,True):
            b.reset()
            del b.flags['sh_hint']
            b.stronger = stronger
            if late:
                del b.flags['sh_prompt@root']
                b.flags['sh_late_peer@root'] = 300
            b.price = 180
            b.ask()
            need(b.weight()==Decimal('1.35' if stronger else '1') * Decimal('0.5' if late else '1'),
                 'Unexpected supplier weight')
            b.spare()
            need(('sh_caution' in b.flags)==late,'Economic size changed the follow-up requirement')
    print('sources274',mod,'endpoint break at 130 / 180:',
          'search / search x1.68' if before else 'local quote / search x1',
          '| unrelated: search x1.68 | attribution, cooldowns and independent follow-up OK')


if __name__=='__main__':
    parser = ArgumentParser(description=__doc__)
    parser.add_argument('mods',nargs='*',type=Path)
    parser.add_argument('--before',type=Path)
    parser.add_argument('--before-reconnect',type=Path)
    args = parser.parse_args()
    if args.before: replay(args.before,True)
    if args.before_reconnect: recontact(args.before_reconnect,True)
    for mod in (DEFAULT,*args.mods):
        replay(mod)
        recontact(mod)
