"""Same 80-day hearing, different domestic risks and visible military reports.

python3 -IB tools/check_hearing270.py PLAYER [OBSERVER] [--before OLD]
Hold one authorized research plan and its legal counterparty constant. Read
the monthly voter, .7112 and .7102 from disk. Stop at the .125 handoff.
"""
from argparse import ArgumentParser
from pathlib import Path
import sys

sys.path.insert(0,str(Path(__file__).resolve().parent))
from check_engine_scopes import named, statements
from check_mode264 import GOODS, Replay
from prepare_dpe46 import need
from review_decisions import stability


class Hearing(Replay):
    def __init__(self, mod):
        super().__init__(mod)
        folder=mod/'common/scripted_triggers'
        self.triggers.update({k:v for file in ('sihai_intel72','sihai_adaptation','sihai_plan')
                for k,v,_ in statements(folder,file+'.txt') if k in (
                    'sh_i72_current','sh_admission39_lab','sh_mode30_civil','sh_d35_hold',
                    'sh_peace39_clear','sh_unmanaged36')})
        self.events={named(b,'id'):b for file in ('sihai_civil71','sihai_national71')
                     for k,b,_ in statements(mod/'events',file+'.txt') if k=='country_event'}
        text=(mod/'events/sihai_civil71.txt').read_text()
        need('country_event = { id = sihaiwater.7112 days = 80 scopes = { from = prev } }' in text
             and all('flag = '+f+' days = 83' in text for f in ('sh_n71_hearing','sh_i72_wait',
                        'sh_i72_sponsor@ruler','sh_i72_ai@prev')), 'Changed hearing contract')

    def test(self,row,args):
        k,v,_=row
        if k=='exists':
            return v in ('ruler','from')
        if k in ('has_research_agreement','has_truce'):
            need(v=='from','Unexpected counterparty')
            return False
        if k=='sh_trend_fresh':
            need(named(v,'PEER')=='from' and named(v,'INTEL')=='relative_fleet','Foreign evidence')
            return self.intel
        if k=='relative_power':
            need(self.intel and named(v,'who')=='from' and named(v,'category')=='fleet','Hidden fleet read')
            op=next(x for x in v if x[0]=='value')
            need(op[1]=='equivalent' and op.operator in ('<','>='),'Unexpected comparison')
            return self.caution==(op.operator=='<')
        return super().test(row,args)

    def dispatch(self,call):
        event=named(call,'id')
        self.calls[event]+=1
        if event=='sihaiwater.125':
            return
        need(event in ('sihaiwater.7112','sihaiwater.7102'),'Unexpected event '+event)
        body=self.events[event]
        if all(self.test(r,{}) for r in named(body,'trigger')):
            self.calls['ran '+event]+=1
            self.execute(named(body,'immediate'),{})

    def hear(self,good,*,stock=200,drain=2,intel=True,caution=False,replace=False,
             alarm=False, new_war=False,missing=False):
        self.start()
        self.facts.update(is_nomadic=False, sh_pressure=True, sh_adopt65_changed=False,
                          is_researching_any_technology=True,sh_i72_partner_caution=False)
        self.intel,self.caution=intel,caution
        # The question was admitted on day 0. We do not model the drawing of
        # the initial agenda, only what happens while the sponsor waits.
        for f in ('sh_n71_hearing','sh_i72_wait','sh_i72_sponsor@ruler','sh_i72_ai@from'):
            self.until[f]=83
        for f in ('sh_campaign_028','sh_trace44_live','sh_consult39_rest','sh_outlook62_contested',
                  'sh_outlook_mixed','sh_advice39_lab'):
            self.until[f]=365
        self.calls.clear()
        self.tick(**{good:(stock,-drain)})
        if alarm:
            self.until['sh_home_breached']=70
        self.facts['is_at_war']=new_war
        self.tick(**{good:(stock-drain,-drain)})
        if replace:
            self.until.pop('sh_i72_sponsor@ruler',None)
        if missing:
            self.facts['sh_pressure']=False
        self.day=80
        self.dispatch([('id','sihaiwater.7112',0)])
        return self.mode,self.calls['ran sihaiwater.7112'],self.calls['sihaiwater.125']


def check(mod,old=False):
    r=Hearing(mod)
    for item in GOODS:
        actual=r.hear(item)
        need(actual==((3,0,0) if old else (0,1,1)),'Unexpected weak drain outcome '+str((item,actual)))
        if old:
            continue
        need(r.hear(item,caution=True)==(0,1,0) and r.live('sh_i72_read@from'),'Ignored adverse report')
        for hidden in (True,False):
            need(r.hear(item,caution=hidden,intel=False)==(0,1,1)
                 and r.live('sh_i72_blank@from') and not r.live('sh_i72_read@from'),'Leaked hidden power')
        for change in ('replace','missing'):
            need(r.hear(item,**{change:True})==(0,1,0),'Lost authority still acted')
        need(r.hear(item,alarm=True)==(6,0,0) and r.hear(item,new_war=True)==(5,0,0),
             'External shock did not preempt the project')
        need(r.hear(item,stock=240,drain=20)==(3,0,0),'Two 12-month warnings did not interrupt')
        need(r.hear(item,stock=241,drain=20)==(0,1,0),'Single warning should leave the decision to the hearing')
        need(r.hear(item,stock=1400,drain=200)==(0,1,0),'No high-stock buffer')
        need(r.hear(item,stock=1200,drain=200)==(3,0,0),'Two 6-month warnings missed')
        need(r.hear(item,stock=40,drain=20)==(6,0,0),'Emergency delayed')
        # A mild shortfall for B cannot authorize a national response
        # merely because A is projected to empty within 12 months.
        other=GOODS[(GOODS.index(item)+1)%len(GOODS)]
        r.start()
        for t in range(4):
            need(r.tick(**{item:(200-2*t,-2),other:(2000-150*t,-150)})==0,'Cross-product risk')
        r.start()
        r.facts.update(sh_domestic78_crisis=True)
        need(r.tick()==3,'Lost political shock')
        r.facts.update(sh_domestic78_crisis=False)
        need([r.tick(**{item:(200,-2)}) for _ in range(2)]==[3,0],'Low stock locked recovery')
    print('Before' if old else 'Updated','four goods, weak drain (mode, review, handoff)',actual)


def trace():
    sample=[(1,'SIHAI270 WATCH ready'),(1,'SIHAI MASTER develop A'),
            (61,'SIHAI270 VOID inquiry 3 A'),(61,'SIHAI MASTER recover A'),
            (61,'SIHAI270 VOID standby 6 B'),(61,'SIHAI MASTER emergency B')]
    text=' '.join(stability(sample))
    need('等待情报的复议转入休整 1' in text and '潜伏待命复查转入应急 1' in text,'Lost interrupted work')
    with_return=sample+[(91,'SIHAI MASTER develop A')]
    need('撤销等待情报的复议' in ' '.join(stability(with_return)),'No link to the short return')
    for records in (sample[1:], sample[:3], sample+sample[2:3], sample+sample[3:4],
                    sample[:3]+[(62,'SIHAI MASTER recover A')], sample[:3]+[(61,'SIHAI MASTER recover C')],
                    sample[:3]+[(61,'SIHAI MASTER war A')]):
        result=' '.join(stability(records))
        need('撤销记录' in result and '等待情报的复议转入休整' not in result,'Unpaired void')
    need('未记录到撤销' in ' '.join(stability(sample[:2])) and
         '在办资格' not in ' '.join(stability(sample[1:2])),'Absent watch mistaken for zero')


if __name__=='__main__':
    p=ArgumentParser(description=__doc__)
    p.add_argument('mods',type=Path,nargs='+')
    p.add_argument('--before',type=Path)
    a=p.parse_args()
    trace()
    if a.before:
        check(a.before,True)
    for root in a.mods:
        check(root)
