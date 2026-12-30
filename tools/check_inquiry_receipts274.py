"""Read actual observer trigger strings via the raw game.log parser and handoff report."""
from argparse import ArgumentParser
from pathlib import Path
from tempfile import TemporaryDirectory
import re
import sys

sys.path.insert(0,str(Path(__file__).resolve().parent))
from check_collection_log79 import EFFECT
from evidence_inquiry import report
from prepare_dpe46 import block, compact, need
from review_decisions import read_campaign


def check(player,observer):
    context = 'common/ai_espionage/operations/'
    gather = context+'sihai_gather106.txt'
    fund = 'common/ai_budget/sihai_funding.txt'
    # The day-30, 120 and 225 diagnoses must use the same current bill as
    # sh78_funded, or an unaffordable menu can show up as a generic veto.
    gate=block((player/'common/scripted_triggers/sihai_covert78.txt').read_text(),'sh78_funded')
    probes=(observer/'events/sihai_observe131.txt').read_text()
    evaluations=re.findall(r'check_variable_arithmetic\s*=\s*\{[^{}]+\}',gate)
    need(len(evaluations)==2,'Check both fee comparisons')
    for day in (30,120,225):
        for literal,reason in zip(evaluations,('price','energy')):
            pos=probes.index(f'SIHAI131 PROBE d{day} {reason} ')
            need(compact(literal) in compact(probes[probes.rfind('else_if =',0,pos):pos]),
                 'Fee observer diverged from the proposal')
    paths = {'257 READ shared':gather,'257 READ dedicated':context+'sihai_covert78.txt',
             '257 READ special':gather,'268 READ special_repeat':gather,
             '268 READ repeat':gather,'268 READ budget':'common/ai_budget/04_influence_budget.txt',
             '268 READ supplement':fund}
    paths.update({'268 READ min'+str(price):paths['268 READ budget'] for price in range(21,26)})
    from prepare_inquiry95 import PEACE, SPECIAL_INQUIRY, STRATEGIES
    for strategies in (PEACE,SPECIAL_INQUIRY,{'sihai_covert78.txt':('sh78_cold_rivalry',)}):
        for name,group in strategies.items():
            path=STRATEGIES+'/'+name
            for role in group:
                key='268 READ net_'+role
                paths[key]=path
                network=block(block((observer/path).read_text(),role),'network_weight')
                need(network.count('SIHAI'+key+' ')==1,'Wrong target weight witness '+role)
    for file in set(PEACE)|set(SPECIAL_INQUIRY)|{'sihai_covert78.txt'}:
        path=STRATEGIES+'/'+file
        source=(player/path).read_bytes()
        traced=(observer/path).read_bytes()
        for key,origin in paths.items():
            if origin!=path:
                continue
            marker='log = "SIHAI'+key+' [This.Owner.GetName] / [This.Target.GetName]"'
            if file=='sihai_covert78.txt':
                marker='AND = { has_spynetwork_flag = sh86_bid_probe sh78_probe = yes '+marker+' }'
            note=(' OR = { '+marker+' always = yes }').encode()
            need(traced.count(note)==1,'Wrong network witness count '+key)
            traced=traced.replace(note,b'',1)
        if file in PEACE:
            prior=(b' OR = { NOT = { owner = { timed_flag_days_left = { flag = sh166_watch value > 353 } } } '
                   b'log = "SIHAI166 WEIGH country=[This.Owner.GetName] target=[This.Target.GetName]" always = yes } ')
            need(traced.count(prior)==len(PEACE[file]),'Unexpected existing WATCH observation')
            traced=traced.replace(prior,b'')
        need(traced==source,'Observation modified network rules '+file)
    def emit(day,msg,path='events/sihai_start.txt',kind='effect'):
        m,d=divmod(day-1,30)
        return f'[10:00:00][test]: [2200.{m+1}.{d+1}] Log {kind}, file: {path} line: 5. SIHAI{msg}\n'
    def trigger(day,key,pair='A / B'):
        return emit(day,key+' '+pair,paths[key],'trigger')
    for key,path in paths.items():
        tag='SIHAI'+key+' [This.Owner.GetName] / [This.Target.GetName]'
        need((observer/path).read_text().count(tag)==1 and tag not in (player/path).read_text(),
             'Observer/source mismatch '+key)
        sample=trigger(3,key)
        need(EFFECT.search(sample) and not EFFECT.search(sample.replace(path,'events/other.txt'))
             and not EFFECT.search(sample.replace('Log trigger','Log effect')), 'Unverified read '+key)
    for name,decision,repeat in [('sh106_gather','shared','repeat'),('sh_special_probe','special','special_repeat')]:
        scope=block((observer/gather).read_text(),name)
        need('SIHAI257 READ '+decision+' ' in scope and 'SIHAI268 READ '+repeat+' ' in scope,
             'Crossed policy traces in '+name)
    # The extra logging clause is the only permissible change to this budget.
    obs=(observer/fund).read_text()
    begin=obs.index('        OR = {\n            AND = {\n                has_country_flag = sh78_window')
    end=obs.index('            always = yes\n        }\n',begin)+len('            always = yes\n        }\n')
    need(obs[:begin]+obs[end:]==(player/fund).read_text(),'Funding probe mutated existing terms')
    # Catch new trigger families which a report-only test would silently drop.
    checked=0
    for name in ('ai_espionage','ai_budget','game_rules','ai_strategies'):
        for path in (observer/'common'/name).rglob('*.txt'):
            for msg in re.findall(r'log\s*=\s*"SIHAI([^"]*)"',path.read_text(encoding='utf-8-sig')):
                src=path.relative_to(observer).as_posix()
                match=EFFECT.search(emit(1,msg,src,'trigger'))
                need(match and match[4]=='SIHAI'+msg,'Unrecognized read in '+src+' '+msg)
                checked+=1
    lines=[emit(1,' START 1.1.0 single player'),emit(1,' COLLECTION 1.1.0'),
           emit(1,'147 OBS ready'),trigger(1,'268 READ supplement'),
           emit(2,'117 BID operation A / B'),emit(2,'257 OPEN ordinary A / B'),
           trigger(2,'268 READ supplement'),trigger(2,'268 READ supplement'),
           trigger(3,'268 READ budget'),trigger(3,'268 READ supplement','B / A'),
           trigger(3,'268 READ net_default_empire'),trigger(3,'268 READ net_default_empire'),
           trigger(3,'268 READ net_crisis_empire','B / A'),
           trigger(4,'257 READ shared'),trigger(4,'257 READ dedicated'),
           trigger(4,'257 READ special'),trigger(4,'257 READ special'),
           trigger(4,'268 READ min25'),trigger(4,'268 READ min25'),trigger(4,'268 READ min24','B / A'),
           emit(5,'122 OP created_probe A / B'),emit(5,'92 CREATE nominated A / B'),
           trigger(5,'268 READ net_emperor_empire'),trigger(5,'268 READ min23'),trigger(5,'268 READ budget'),trigger(5,'257 READ special'),
           trigger(6,'268 READ repeat'),trigger(6,'268 READ repeat'),
           trigger(6,'268 READ special_repeat'),trigger(6,'268 READ special_repeat'),
           trigger(7,'268 READ special_repeat'),trigger(7,'268 READ supplement').replace('Log trigger','Log effect'),
           trigger(8,'268 READ supplement').replace(fund,'events/other.txt'),
           trigger(242,'268 READ supplement')]
    with TemporaryDirectory() as tmp:
        log=Path(tmp)/'game.log'
        log.write_text(''.join(lines),encoding='utf-8')
        _,events,_=read_campaign(log,require_new_trial=True)
    need(len(events)==len(lines)-2,'Lost an observer line or accepted an event imitation')
    result='\n'.join(report(events,240))
    for term in ('原有行动预算读到提名 1 天','补充调查预算读到提名 1 天',
                 '通用菜单读到提名 1 天，专用菜单 1 天，特殊菜单 1 天','同向收集情报已创建，匹配本次提名',
                 '原有预算最低申请额 25 影响力（1 天）','目标网络评分读到提名（default_empire 1 天）',
                 '通用菜单读到重复降权 1 天','特殊菜单读到重复降权 2 天'):
        need(term in result,'Lost handoff in report '+term)
    need('24 影响力' not in result and '23 影响力' not in result,'Leaked another bill into the report')
    stamp=next(r for r in events if '122 OP created_probe' in r[1])
    for kind,desc in [('tech','首笔为其他行动'),('probe B / A','类型未唯一核实'),
                      ('duplicate','类型未唯一核实'),('outside','未匹配本次提名'),
                      ('missing','类型未唯一核实')]:
        rows=list(events)
        ix=rows.index(stamp)
        if kind=='duplicate':
            rows.insert(ix,stamp)
        elif kind=='missing':
            rows.pop(ix)
        elif kind=='outside':
            rows[ix+1]=(stamp[0],'SIHAI92 CREATE outside A / B')
        else:
            rows[ix]=(stamp[0],'SIHAI122 OP created_'+(kind if '/' in kind else kind+' A / B'))
        revised='\n'.join(report(rows,240))
        need(desc in revised and '，匹配本次提名' not in revised,'Misattributed probe '+kind)
    print(checked,'trigger markers recognized. Verified',len(paths),'reads, five negative controls and one typed nomination.')


if __name__=='__main__':
    parser=ArgumentParser(description=__doc__)
    parser.add_argument('player',type=Path)
    parser.add_argument('observer',type=Path)
    check(**vars(parser.parse_args()))
