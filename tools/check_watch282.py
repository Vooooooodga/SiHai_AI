"""Compare the same dated rival report at a paid WATCH receipt and an annual bid.

python3 -IB tools/check_watch282.py [MOD] [--before OLD_MOD]
Replays scripts with controlled funding and one neighbour. No operations, orders or saves.
"""
from argparse import ArgumentParser
from itertools import product
from pathlib import Path
import sys

sys.path.insert(0,str(Path(__file__).resolve().parent))
from check_recurrence281 import Border, COMPARE, DEFAULT, named, need, subst


def diagnostics(body):
    # Some observer branches have no direct log, only a nested if/else
    # choosing which reason to log. Check every branch, including else.
    found=False
    for k,v,_ in body:
        if k=='limit':
            continue
        if k=='log' and isinstance(v,str):
            found=True
        elif k in ('if','else_if','else') and isinstance(v,list) and diagnostics(v):
            found=True
        else:
            return False
    return found


class Station(Border):
    def test(self, term, args):
        k,v,where = term
        if k=='root':
            old, self.peer = self.peer, False
            try:
                return all(self.test(r,args) for r in v)
            finally:
                self.peer = old
        if k=='count_neighbor_country':
            need(not self.peer and named(v,'count')=='1', str(where))
            self.peer=True
            try:
                return all(self.test(r,args) for r in named(v,'limit'))
            finally:
                self.peer=False
        if k=='used_naval_capacity_percent':
            need(not self.peer, 'No foreign capacity')
            return COMPARE[term.operator](self.cap,float(v))
        return super().test(term,args)

    def execute(self, body, args):
        # Re-enter the observer from the selected neighbour (or vice versa).
        taken=False
        for pos,term in enumerate(body):
            k,v,loc = term
            # Block diagnostics in the observer enumerate subconditions of
            # the mocked capacity gate. Skip only standalone, log-only probes.
            if (k=='if' and diagnostics(v)
                    and (pos+1==len(body) or body[pos+1][0] not in ('else','else_if'))):
                taken=False
                continue
            if k in ('root','from'):
                old,self.peer=self.peer,k=='from'
                try:
                    self.execute(v,args)
                finally:
                    self.peer=old
            elif k in ('set_timed_country_flag','remove_country_flag'):
                need(not self.peer,'Foreign write '+str(loc))
                flag = subst(named(v,'flag') if isinstance(v,list) else v,args).replace('@prev','@from')
                if k=='remove_country_flag':
                    self.until.pop(flag,None)
                else:
                    self.until[flag]=self.day+int(named(v,'days'))
            elif k=='country_event':
                name=named(v,'id')
                need(name in ('sihaiwater.426','sihaiwater.16601'),str(loc))
                self.events.append(name)
            else:
                # Execute an entire conditional chain in order.
                if k in ('if','else_if','else'):
                    if k=='if':
                        taken=False
                    if not taken and all(self.test(x,args) for x in named(v,'limit',[])):
                        taken=True
                        self.execute(v,args)
                else:
                    super().execute([term],args)

    def request(self, paid, ai, days, rest, *, stamp=100, age=0, elected=True, cap=.95,
                transfer=False, port=True, truce=False, stale=False):
        self.reset(ai)
        self.tier, self.cap, self.events, self.stale = -1, cap, [], stale
        self.facts.update(is_militarist=True, is_democratic_authority=elected, has_rival=True,
                          sh_pressure=True, sh_free=True, sh_trend_means=True, has_truce=truce,
                          sh161_defence_open=True, sh_posture42_hold=False, sh159_port_room=port,
                          sh166_room=cap<.95, sh150_muster_yard=True, sh166_bid_open=True,
                          sh166_ready=True, sh193_reserved=paid, sh196_selected_watch=False)
        self.until.update({'sh143_navy@from':240-age, 'sh_read_mid@from':450-age,
                           'sh_defend@from':359-age,'sh_outmatched@from':730-age,
                           'sh_incoming_claim@from':days,'sh166_rest':rest})
        need(self.qualifies() or stale or truce,'Expected a valid live report')
        self.peer=True
        self.run('sh166_stamp')
        if paid:
            # A paid probe has already spent the bilateral watch. The
            # national slot and the operation-specific follow-up survive.
            self.peer=False
            self.until.update({'sh166_watch':stamp,'sh189_follow@from':200,
                               'sh166_b':stamp,'sh166_b@from':stamp,
                               'sh192_selected_ai' if ai else 'sh192_selected_player':stamp})
            if stamp<=192:
                self.until.pop('sh166_recent')
            self.ai = not ai if transfer else ai
            self.run('sh166_report')
        else:
            self.run('sh202_annual_alert')
        need(self.until['sh143_navy@from']==240-age,'Redated fleet comparison')
        if self.live('sh224_station'):
            need(all(self.until[k]==55 for k in ('sh224_station','sh_trend_ports','sh_trend_posture@from'))
                 and self.events==['sihaiwater.426'],'Wrong port permit or extra referral')
            return 'station'
        need(not self.live('sh_trend_ports') and self.events in ([],['sihaiwater.16601']),
             'Ambiguous budget source')
        return 'fleet' if self.events else 'none'


def check(mod, prior):
    now=Station(mod)
    old=Station(prior) if prior else None
    total=rest_changes=horizon_changes=0
    for ai,days,rest,elected,room in product((False,True),(1,2,30,31,55,56,120),(0,1,20),
                                              (False,True),(False,True)):
        params=dict(ai=ai,days=days,rest=rest,elected=elected,port=room)
        expected='station' if room and not rest and (not elected or days>55) else 'none'
        for paid in (False,True):
            result=now.request(paid,**params)
            need(result==expected,(str(params),paid,result))
            need(now.live('sh166_alert@from') and now.live('sh166_alert'),'Lost warning')
            if old:
                before=old.request(paid,**params)
                need(before==(expected if paid or not room else 'station'),'Baseline drift')
                if before!=result:
                    if rest:
                        rest_changes+=1
                    else:
                        horizon_changes+=1
            total+=1
    for ai,remaining,age,cap in product((False,True),(1,30,31,55,56,100),(0,1),(.94,.95)):
        params=dict(paid=True,ai=ai,days=120,rest=0,stamp=remaining,age=age,cap=cap)
        for bad in ({},{'transfer':True},{'stale':True},{'truce':True}):
            expected='none' if bad else ('station' if cap>=.95 else 'fleet')
            need(now.request(**params,**bad)==expected, str((params,bad)))
            if old:
                need(old.request(**params,**bad)==expected,'Paid controls changed')
            total+=1
    print(total, 'checks passed.')
    if old:
        print(rest_changes + horizon_changes, 'annual decisions changed,', rest_changes,
              'during rest and', horizon_changes, 'with short evidence.')


if __name__=='__main__':
    p=ArgumentParser(description=__doc__)
    p.add_argument('mod',type=Path,nargs='?',default=DEFAULT)
    p.add_argument('--before',type=Path)
    args=p.parse_args()
    check(args.mod,args.before)
