"""Replay source agreement, delayed civil vote and both in-game diplomatic score rows.

python3 -IB tools/check_ratification279.py PLAYER [OBSERVER] [--before OLD_PLAYER]
Fixtures hold legal relations, citizenship and other motives constant. No signatures simulated.
"""
from argparse import ArgumentParser
from itertools import product
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
from check_mode264 import Replay
from check_engine_scopes import named, statements, subst
from prepare_dpe46 import need


class Vote(Replay):
    def __init__(self, mod):
        civil='sihai_ratify79.txt'
        self.effects={k:v for k,v,_ in statements(mod/'common/scripted_effects',civil)}
        self.triggers={k:v for f in (civil,'sihai_treaties97.txt')
                       for k,v,_ in statements(mod/'common/scripted_triggers',f)
                       if k not in ('sh97_pair','sh97_muster','sh97_harm','sh97_caution','sh97_constructive')}
        self.event,=[v for k,v,_ in statements(mod/'events',civil)
                     if k=='country_event' and named(v,'id')=='sihaiwater.7901']
        self.modifiers={}
        for k,v,_ in statements(mod/'common/diplomatic_actions','zzz_actions.txt'):
            if k not in ('action_form_commercial_pact','action_form_research_agreement'):
                continue
            motive=k.replace('action_form_', 'sh97_')
            self.modifiers[motive]=[]
            for action,value in [('ai_acceptance','add'),('should_ai_propose','factor')]:
                row,=[b for name,b,_ in named(v,action) if name=='modifier' and named(b,motive)=='yes']
                self.modifiers[motive].append((float(named(row,value)),[r for r in row if r[0] not in (value,'desc')]))

    def test(self,row,args):
        k,v,_=row
        if subst(k,args)=='from':
            need(len(v)==1 and v[0][0] in ('is_ai','NOT'), 'Review peer conditions')
            if v[0][0]=='is_ai':
                return self.ai==(v[0][1]=='yes')
        if k in ('has_commercial_pact','has_research_agreement'):
            need(subst(v,args)=='from','Wrong direction')
            return self.source==('trade' if k=='has_commercial_pact' else 'science')
        if k in ('exists','has_communications'):
            return subst(v,args)=='from'
        if k in ('sh_muster_peer','sh_sensitive_link','sh_hurt28_unresolved','sh_transit83_veto'):
            return False
        if k=='sh_pass37_consent':
            return True
        if k in ('is_same_value','is_at_war_with','has_rival','is_hostile','has_closed_borders',
                 'has_defensive_pact','is_in_federation_with','has_valid_civic'):
            return False
        if k=='log':
            need(v=='Q' and row[2][0].endswith('sihai_treaties97.txt'), 'Unexpected observer marker')
            return False
        if k=='always':
            return v=='yes'
        if k=='has_global_flag':
            return v=='sh_runtime40_ready'
        return super().test(row,args)

    def dispatch(self,call):
        need(named(call,'id')=='sihaiwater.7901','Unexpected event')
        self.due=self.day+int(named(call,'days'))

    def review(self):
        self.day=self.due
        need(all(self.test(row,{}) for row in named(self.event,'trigger')),'Missed hearing')
        self.execute(named(self.event,'immediate'),{})

    def submit(self,source,ai):
        self.ai,self.source,self.day=ai,source,0
        self.facts=dict(sh_028_active=True,is_ai=True,is_democratic_authority=True,is_at_war=False,
                        is_xenophile=True,sh_direction34_lab_support=True,
                        sh97_pair=True,sh97_muster=False,sh97_harm=False,sh97_caution=False,
                        sh97_constructive=True,is_megacorp=False,is_materialist=False,
                        is_oligarchic_authority=False,sh_style79_trade=False,sh_style79_science=False)
        self.until={f'sh_{prefix}_{source}@from':400 for prefix in ('assembly106','bond28')}
        self.run('sh_assembly106_review')
        need(self.live('sh_ratify97_pending@from') and self.due==75,'Missing civil submission')

    def score(self):
        key='sh97_research_agreement' if self.source=='trade' else 'sh97_commercial_pact'
        return tuple(price if all(self.test(row,{}) for row in terms) else neutral
                     for (price,terms),neutral in zip(self.modifiers[key],(0,1)))


def check(mod,old):
    r=Vote(mod)
    runs=0
    for source,ai,defer,aid,swap in product(('trade','science'),(True,False),(True,False),(True,False),
                                           ('none','before_vote','after_vote','missing','ambiguous')):
        r.submit(source,ai)
        if defer:
            r.until['sh_vote_open']=80
            r.review()
            need(r.due==150 and not r.live('sh_ratify79_vote@from'),'Election bypass')
        if aid:
            r.until['sh_aid28_proven@from']=365
        if swap=='before_vote':
            r.ai=not ai
        if swap in ('missing','ambiguous'):
            for flag in ('sh_ratify89_ai@from','sh_ratify89_human@from'):
                r.until[flag]=360 if swap=='ambiguous' else 0
        r.review()
        passed=old or swap in ('none','after_vote')
        need(r.live('sh_ratify79_vote@from')==(passed or aid),'General evidence contaminated')
        need(r.live('sh_ratify97_passed@from')==passed,'Stale civil vote')
        if swap=='after_vote':
            r.ai=not ai
        valid=old or swap=='none'
        score=(10 if source=='trade' else 8,1.2) if valid else (0,1)
        need(r.score()==score,'Unexpected resulting preference')
        need(r.test(('sh_ratify97_follow',[('PEER','from',0),('SOURCE',source,0)],0),{})==valid,
             'Stale signature attribution')
        r.day=360
        need(r.score()==(0,1),'Expired evidence reused')
        runs+=1
    print('Before' if old else 'Current',runs,'offline civil cases; controller change:',
          'research +10, trade +8, proposal x1.2' if old else 'both +0, proposal x1; unchanged partners retain preference')


if __name__=='__main__':
    p=ArgumentParser(description=__doc__)
    p.add_argument('mods',type=Path,nargs='+')
    p.add_argument('--before',type=Path)
    a=p.parse_args()
    if a.before:
        check(a.before,True)
    for mod in a.mods:
        check(mod,False)
