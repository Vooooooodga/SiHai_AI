"""Replay a council hearing interrupted by a domestic shock or a DPE reform.

python3 -IB tools/check_government292.py PLAYER [OBSERVER] [--before OLD_PLAYER]
--preview runs the old collection, then overlays only the new hearing trigger.
Inputs select the observed political result. No campaign, RNG, treaty or
upstream acceptance is simulated. Output measures the additional SiHai rows.
"""
from argparse import ArgumentParser
from itertools import product
from pathlib import Path
import sys
from unittest.mock import patch

sys.path.insert(0,str(Path(__file__).resolve().parent))
from check_engine_scopes import DEFAULT, named, statements
from check_mode264 import COMPARE
from check_politics281 import Country, events
from check_ratification279 import Vote
from prepare_dpe46 import need


def political_outcomes(mod):
    """Read the actual national result, not an invented shock flag."""
    chain = events(mod,'dpe_conspiracy_events.txt')
    start = named(chain['dpe_conspiracy.2002'],'trigger')
    need(named(start,'is_democratic_authority')=='yes','Review conspiracy participants')
    flag = named(named(chain['dpe_conspiracy.22'],'immediate'),'set_timed_country_flag')
    choice, = [v for k,v,_ in chain['dpe_conspiracy.24']
               if k=='option' and named(v,'name')=='dpe_conspiracy.24.B']
    ended, = [named(v,'set_timed_country_flag') for k,v,_ in choice
              if k=='hidden_effect' and named(v,'set_timed_country_flag')]
    need(named(named(choice,'change_government'),'authority')=='auth_dictatorial'
         and named(flag,'flag')=='dpe_uncovered_authoritarian_conspiracy'
         and named(ended,'flag')=='dpe_authoritarian_conspiracy_chain_ended',
         'Review change of government')
    return [{named(v,'flag'):360*int(named(v,'years'))} for v in (flag,ended)]


class Republic(Country):
    """Supply one local revolt while using the generated crisis threshold."""
    revolt = None

    def test(self,term,args):
        k,v,_ = term
        if k=='any_situation':
            return self.revolt is not None and all(self.test(t,args) for t in v)
        if k=='is_situation_type':
            return v=='situation_planetary_revolt'
        if k=='situation_progress_percent':
            return COMPARE[term.operator](self.revolt,int(v))
        return super().test(term,args)


class Council(Vote):
    def __init__(self, mod):
        super().__init__(mod)
        self.country = Republic(mod,mod)
        self.triggers.update({k:v for k,v,_ in statements(mod/'common/scripted_triggers','sihai_treaties97.txt')
                              if k=='sh97_constructive'})
        need('sh97_constructive' in self.triggers,'No positive treaty preference gate')

    def test(self,term,args):
        if term[0]=='sh_mode30_civil':
            need(self.day==self.country.day,'Out-of-date policy sample')
            return self.country.test(term,args)
        return super().test(term,args)


def check(mod,old=False):
    plot,closed = political_outcomes(mod)
    r = Council(mod)
    c = r.country
    votes = disrupted = 0
    cases = ('quiet','plot','retired','reform','inactive','revolt','mild','after')
    choices = (False,True)
    for source,ai,late,defer,aid,case in product(('trade','science'),choices,choices,choices,choices,cases):
        # One country, one set of timed records shared by the political
        # adapter, the monthly arbiter, the hearing and the scoring rules.
        r.submit(source,ai)
        c.revolt = None
        c.start()
        c.until.update(r.until)
        r.until = c.until
        c.month(late)
        if defer:
            c.month(late)
            r.until['sh_vote_open']=80
            r.review()
            need(r.due==150 and not r.live('sh_ratify79_vote@from'),'Election bypass')
            c.month(late)
        if aid:
            r.until['sh_aid28_proven@from']=365
        if case in ('plot','retired','reform','inactive'):
            c.grant(plot)
            if case in ('retired','reform'):
                c.grant(closed)
            if case=='inactive':
                c.enabled=False
            if case=='reform':
                r.facts['is_democratic_authority']=False
        if case in ('revolt','mild'):
            c.revolt=50 if case=='revolt' else 49
        c.month(late)
        need(c.live('sh_dpe79_shock')==(case=='plot'),'Wrong political cause '+case)
        need(c.live('sh_domestic78_recent')==(case=='revolt' or (case=='plot' and not late)),
             'Unexpected monthly ordering '+case)
        # Hear day 75, or day 150 before the third intervening monthly tick.
        r.review()
        bonus=(10 if source=='trade' else 8,1.2)
        affected=case in ('plot','revolt')
        valid=case!='reform' and (old or not affected)
        need(r.live('sh_ratify97_passed@from')==valid,'Stale civil approval '+case)
        need(r.live('sh_ratify79_vote@from')==(valid or (aid and case!='reform')),
             'Independent aid lost or confused with civil access '+case)
        need(not r.live('sh_ratify97_pending@from') and not r.live('sh_ratify79_hearing@from'),
             'A new hearing was queued')
        # The political sample might run last in the month. In that case
        # even the current monthly policy cannot yet identify the shock.
        if affected:
            checkpoint=c.day
            c.day=r.day
            expect=bonus if old and late and case=='plot' else (0,1)
            need(r.score()==expect, 'Wrong in-crisis score '+case)
            c.day=checkpoint
        if case=='after':
            while c.day<=r.day:
                c.month(late)
            c.grant(plot)
            c.month(late)
            c.month(late)
            r.day=c.day
            need(c.mode==3 and r.score()==(0,1),'Existing endorsement used during crisis')
        c.revolt=None
        while c.day<330:
            c.month(late)
        r.day=c.day
        need(c.mode==0 and not c.live('sh_domestic78_recent'),f'Recovery failed {case} {defer} {late}')
        need(r.score()==(bonus if valid else (0,1)), 'Wrong post-recovery preference '+case)
        if affected:
            disrupted+=int(r.score()==bonus)
            r.facts['sh_style79_science' if source=='trade' else 'sh_style79_trade']=True
            need(r.score()==bonus,'Unrelated personality preference blocked')
        votes+=1
    print('Prior' if old else 'Updated',votes,'controlled hearings, crisis-time civil endorsements',
          disrupted,'of',votes//4,'after recovery. Independent aid and personality checked.')


if __name__=='__main__':
    p=ArgumentParser(description=__doc__)
    p.add_argument('mods',nargs='+',type=Path)
    g=p.add_mutually_exclusive_group()
    g.add_argument('--before',type=Path)
    g.add_argument('--preview',action='store_true')
    args=p.parse_args()
    if args.before:
        check(args.before,True)
    for mod in args.mods:
        if args.preview:
            check(mod,True)
            triggers=Path('common/scripted_triggers/sihai_ratify79.txt')
            read=Path.read_text
            with patch.object(Path,'read_text',lambda f,*a,**kw:
                              read(DEFAULT/triggers if f==mod/triggers else f,*a,**kw)):
                check(mod)
        else:
            check(mod)
