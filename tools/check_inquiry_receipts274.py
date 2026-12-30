"""Read actual observer trigger strings via the raw game.log parser and handoff report."""
from argparse import ArgumentParser
from pathlib import Path
from tempfile import TemporaryDirectory
import re
import sys

sys.path.insert(0,str(Path(__file__).resolve().parent))
from check_collection_log79 import EFFECT
from evidence_inquiry import report
from prepare_dpe46 import need
from review_decisions import read_campaign


def check(player,observer):
    context = 'common/ai_espionage/operations/'
    gather = context+'sihai_gather106.txt'
    fund = 'common/ai_budget/sihai_funding.txt'
    paths = {'257 READ shared':gather,'257 READ dedicated':context+'sihai_covert78.txt',
             '268 READ repeat':gather,'268 READ budget':'common/ai_budget/04_influence_budget.txt',
             '268 READ supplement':fund}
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
           trigger(4,'257 READ shared'),trigger(4,'257 READ dedicated'),
           emit(5,'92 CREATE nominated A / B'),trigger(5,'268 READ budget'),
           trigger(6,'268 READ repeat'),trigger(6,'268 READ repeat'),
           trigger(7,'268 READ supplement').replace('Log trigger','Log effect'),
           trigger(8,'268 READ supplement').replace(fund,'events/other.txt'),
           trigger(242,'268 READ supplement')]
    with TemporaryDirectory() as tmp:
        log=Path(tmp)/'game.log'
        log.write_text(''.join(lines),encoding='utf-8')
        _,events,_=read_campaign(log,require_new_trial=True)
    need(len(events)==len(lines)-2,'Lost an observer line or accepted an event imitation')
    result='\n'.join(report(events,240))
    for term in ('原有行动预算读到提名 1 天','补充调查预算读到提名 1 天',
                 '通用菜单读到提名 1 天，专用菜单 1 天','同向行动已创建','读到重复降权 1 天'):
        need(term in result,'Lost handoff in report '+term)
    print(checked,'trigger markers recognized. Five reads verified from raw lines with source, window and direction controls.')


if __name__=='__main__':
    parser=ArgumentParser(description=__doc__)
    parser.add_argument('player',type=Path)
    parser.add_argument('observer',type=Path)
    check(**vars(parser.parse_args()))
