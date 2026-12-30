"""Read the civil ballot and ship-material triggers in a generated collection.

python3 -IB tools/check_ballot288.py PLAYER OBSERVER --before OLD_PLAYER
An eligible project and tied economic interests are inputs. No order is inferred.
"""
import argparse
import re
from itertools import product
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
from check_engine_scopes import named, statements, subst
from check_mode264 import COMPARE, Replay
from check_focus288 import REASONS, screen
from prepare_dpe46 import need


def branches(body):
    for k,v,_ in body:
        if k in ('if','else_if','else'):
            yield v
            yield from branches(v)


class Ballot(Replay):
    def __init__(self,mod):
        super().__init__(mod)
        self.effects.update((k,v) for k,v,_ in statements(mod/'common/scripted_effects','sihai_civil71.txt'))
        for f in ('sihai_reserve166.txt','sihai_plan.txt','stellarai_strategy_triggers.txt'):
            self.triggers.update((k,v) for k,v,_ in statements(mod/'common/scripted_triggers',f)
                                 if k in ('sh_w98_stock','sh166_food','sh166_needs_minerals','sh166_alloy')
                                 or k in ('stellarai_'+t+'_navy' for t in ('alloy','food','mineral')))
        observed = self.effects['sh_c71_observe']
        self.obs = [named(v,'limit') for k,v,_ in observed if k=='if' and
                    named(v,'set_country_flag') in ('sh_c71_edge_short','sh_c71_edge_delay')]
        need(len(self.obs) in (1,2),'Check ballot observations')
        self.delay, = [b for b in branches(self.effects['sh_c71_regular'])
                       if named(named(b,'limit'),'has_country_flag') in ('sh_c71_edge_delay','sh_c71_edge_short')]
        need(named(named(self.delay,'subtract_variable'),'which')=='sh_c71_edge','Wrong penalty')
        self.draw = int(named(named(self.delay,'subtract_variable'),'value'))
        self.day = 0
        scale, fallback = self.effects['sh_c71_identity'][-2:]
        need(scale[0]=='if' and fallback[0]=='else','Review cutoff branch')
        self.score, self.zero = scale[1],fallback[1]

    def test(self,row,args):
        k,v,_ = row
        if k=='check_variable':
            a,b = v
            return COMPARE[b.operator](self.val[subst(a[1],args)],int(b[1]) if b[1].isdigit() else self.val[b[1]])
        if k=='has_monthly_income':
            field,op=v
            if field[1]=='energy':
                return COMPARE[op.operator](10,int(op[1]))
            need(field[1]=='alloys','Unexpected income')
            return COMPARE[op.operator](self.income,int(op[1]))
        return super().test(row,args)

    def run_vote(self,name,**args):
        for k,v,_ in self.effects[name]:
            if k=='sh_c71_axis':
                self.run_vote(k,**{x:y for x,y,_ in v})
            elif k=='set_variable':
                self.assign(v,args)
            else:
                need(k=='if' and all(a in ('limit','set_variable') for a,_,_ in v),'Unexpected vote action')
                if self.ok(named(v,'limit'),args):
                    for a,b,_ in v:
                        if a=='set_variable':
                            self.assign(b,args)

    def assign(self,body,args):
        key = subst(named(body,'which'),args)
        ref = subst(named(body,'value'),args)
        self.val[key] = int(ref) if ref.isdigit() else self.val[ref]

    def ok(self,body,args=None):
        return all(self.test(row,args or {}) for row in body)

    def choose(self,a=200,f=651,m=651,*,bio=False,fauna=False,crisis=False,
               flags=(),income=7,net=1,site=2):
        self.goods = dict(alloys=(a,net),minerals=(m,10),food=(f,10))
        self.facts = dict(country_uses_bio_ships=bio,uses_fauna_ship_sizes=fauna,
                          has_ascension_perk='ap_become_the_crisis' if crisis else 'none',
                          has_crisis_level='crisis_level_2' if crisis else 'none')
        self.income = income
        self.val = dict(sh_c71_site=site,sh_c71_home=100800,sh_c71_lab=0,sh_c71_exchange=0)
        self.until = dict.fromkeys(flags,1)
        for name,body in zip(('sh_c71_edge_short','sh_c71_edge_delay'),self.obs):
            if self.ok(body):
                self.until[name]=1
        penalty = self.draw if self.ok(named(self.delay,'limit')) else 0
        # Fix the other contributions and tie-breaks. Use the actual axis
        # comparator. A two-point delay puts the project behind home.
        self.val.update(sh_c71_edge=102-penalty, sh_ticket39_c=400)
        axis = dict(AXIS='edge',DRAW='ticket39_c')
        branch = self.score if self.ok(named(self.score,'limit'),axis) else self.zero
        for action,raw,_ in branch:
            if action=='limit':
                continue
            key = subst(named(raw,'which'),axis)
            value = subst(named(raw,'value'),axis)
            amount = int(value) if value.isdigit() else self.val[value]
            if action=='multiply_variable':
                self.val[key] *= amount
            elif action=='change_variable':
                self.val[key] += amount
            else:
                need(action=='set_variable','Review ballot scaling')
                self.val[key] = amount
        need(self.val['sh_c71_edge']==(100400 if penalty else 102400),'Changed scale or draw')
        self.run_vote('sh_c71_compare')
        return self.val['sh_c71_pick'],penalty


def check(mod, old=None):
    b = Ballot(mod)
    favour, delay = (3,0),(1,2)
    count=0
    for bio, fauna, crisis in product((False,True),repeat=3):
        for a,f,m in product((0,450,451),(0,650,651),(0,650,651)):
            ready = ((not (bio or fauna) or f>650) and (not (crisis or fauna) or m>650)
                     and (bio or fauna or crisis or a>450))
            need(b.choose(a,f,m,bio=bio,fauna=fauna,crisis=crisis,site=1)==
                 (favour if ready else delay),'Wrong currency or repeated shortage')
            count+=1
    need(b.choose()==favour and b.choose(199)==delay and b.choose(450)==favour,'Post threshold')
    for params in (dict(net=0),dict(income=6),dict(net=-1),dict(fauna=True,m=650),
                   dict(crisis=True,m=650),dict(bio=True,f=650)):
        need(b.choose(**params)==delay,str(params))
    for flag in ('sh_c71_fragile','sh_c75_refit','sh166_save','sh166_push','sh_military_call',
                 'sh_defend','sh_border_risk','sh_recent_defeat'):
        need(b.choose(flags=[flag])==delay,flag)
    for site in range(1,6):
        need(b.choose(site=site)==(favour if site==2 else delay),'Post crossed projects')
        need(b.choose(0,site=site,flags=['sh_course48_term'])==favour,'Incumbent penalized')
    if old:
        prev = Ballot(old)
        for kwargs,wanted in ((dict(a=200),favour),(dict(a=450,site=1),delay),
                              (dict(a=451,fauna=True,m=650),delay),(dict(a=0,crisis=True),favour),
                              (dict(a=451,fauna=True,f=650),delay)):
            need(b.choose(**kwargs)==wanted and prev.choose(**kwargs)!=wanted,'Missing delta '+str(kwargs))
    print(count,'material combinations, post-only allowance, prior term and reserve protections OK')


def check_probes(mod):
    b = Ballot(mod)
    # The scope parser masks every quoted string. Pair each branch with its
    # original label in file order and verify the expected branch count.
    text = (mod/'common/scripted_effects/sihai_civil71.txt').read_text()
    labels = re.findall(r'log = "SIHAI288 FOCUS (\w+) ', text)
    need(set(labels)==set(REASONS) and len(labels)==len(REASONS),'Unexpected observer labels')
    gate, = [v for v in branches(b.effects['sh_c71_regular'])
             if named(v,'log') and len(v)==2+len(labels) and named(v,'else')]
    b.triggers.pop('sh_deficit',None)
    need({key for key,_,_ in gate}=={'limit','log','if','else_if','else'},'Observer side effect')
    def probe(**changes):
        b.until=dict(sh_chart28_lead=231,sh_chart28_route=1,sh_scout=1)
        b.facts=dict(country_uses_bio_ships=False,has_ai_expansion_plan=True,
                     sh_orbital_margin=True,sh_project_safe=True,sh_deficit=False,
                     sh_settle_outpost_cost=True)
        for k,v in changes.items():
            if k in b.facts:
                b.facts[k]=v
            else:
                b.until[k]=v
        for label,(k,body,_) in zip(labels,gate[2:]):
            if k in ('if','else_if','else'):
                need(all(a in ('log','limit') for a,_,_ in body),'Observer wrote state')
                if b.ok(named(body,'limit',[])):
                    return label
    key='120 300 410 560'
    cases = dict(type=dict(country_uses_bio_ships=True),absent=dict(sh_chart28_lead=0),
                 stale=dict(sh_chart28_lead=230),plan=dict(has_ai_expansion_plan=False),
                 settle=dict(sh_settle_lock=1),influence=dict(sh_settle_outpost_cost=False),
                 route=dict(sh_chart28_route=0),risk=dict(sh_c71_fragile=1),repeat=dict(sh_repeat41_edge=1),
                 scout=dict(sh_scout=0),safety=dict(sh_orbital_margin=False),screened={})
    need(set(cases)==set(REASONS),'Missing controls')
    headings=[(2,'SIHAI247 HEARING '+key+' / A'),(2,'SIHAI247 GATE direction '+key+' / A')]
    def read(rows):
        return screen(rows,{key:{'gate':[(1,)]}},{'A':[(0,2,'direction')]})
    for expected,kw in cases.items():
        msg='SIHAI288 FOCUS '+probe(**kw)+' '+key+' / A'
        need(read(headings+[(2,msg)])=={expected:1},expected)
    for extra in ([(3,msg)],[(2,msg[:-1]+'B')],[(2,msg.replace('120','121'))],[(2,msg)]*2):
        try:
            read(headings+extra)
        except ValueError:
            continue
        raise ValueError('Unbound probe admitted')
    print('Observer only: 12 probe outcomes and 4 mismatch cases OK')


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('player',type=Path)
    parser.add_argument('observer',type=Path)
    parser.add_argument('--before',type=Path)
    a=parser.parse_args()
    check(a.player,a.before)
    check(a.observer)
    check_probes(a.observer)
