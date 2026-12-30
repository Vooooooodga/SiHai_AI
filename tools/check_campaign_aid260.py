"""Exercise the actual opt-in and reject ambiguous bonus evidence.

python3 -IB tools/check_campaign_aid260.py [PLAYER_MOD] [OBSERVER_MOD]
"""
from itertools import product
from pathlib import Path
import re
import sys
import tempfile

sys.path.insert(0,str(Path(__file__).resolve().parent))
from check_colony_weight import holds
from check_engine_scopes import named, statements
from prepare_dpe46 import need
from review_decisions import campaign_aid, read_campaign, _STORY_ONLY


def check(mod):
    script=mod/'events/sihai_start.txt'
    events={named(v,'id'):v for k,v,_ in statements(script.parent,script.name)
            if k in ('event','country_event')}
    start,panel,load=(events['sihaiwater.'+n] for n in ('221','551','550'))
    triggers={k:v for leaf in ('sihai.txt','sihai_player.txt')
              for k,v,_ in statements(mod/'common/scripted_triggers',leaf)}
    choices=[v for k,v,_ in panel if k=='option']
    need([named(v,'name') for v in choices]==['SIHAI260_STANDARD','SIHAI260_ACCEPT','SIHAI260_ACTIVE']
         and named(choices[0],'default_hide_option')=='yes'
         and named(named(choices[1],'ai_chance'),'factor')=='0'
         and named(choices[1],'custom_tooltip')==named(choices[2],'custom_tooltip')=='SIHAI260_TERMS',
         'Review the default choice, consent and description')
    offer,= [v for k,v,_ in named(start,'immediate') if k=='set_timed_country_flag'
             and named(v,'flag')=='sh260_offer']
    need(named(offer,'days')=='30','Unbounded opening choice')
    reset=named(named(load,'immediate'),'every_country')
    need(reset[0][:2]==('sh260_secret_cleanup','yes')
         and named(reset[1][1],'remove_country_flag')=='sh260_offer','Pending choice restored by load')
    # A different effect or delayed event may not create another choice.
    pattern=r'\b(?:set(?:_timed)?_(?:global|country)_flag|remove_global_flag)\s*=\s*(?:{\s*flag\s*=\s*)?sh260_(?:offer|story_selected)\b'
    writers=[p for folder in ('events','common') for p in (mod/folder).rglob('*.txt')
             for _ in re.finditer(pattern,p.read_text(encoding='utf-8-sig'))]
    need(writers==[script,script], 'Unexpected campaign authority')
    for multiplayer,ai,ordinary,ready,offered,enabled in product((False,True),repeat=6):
        flags={'sh260_offer'} if offered else set()
        global_flags={'sh_runtime40_ready'} if ready else set()
        if enabled:
            global_flags.add('sh260_story_selected')
        facts=dict(is_multiplayer='yes' if multiplayer else 'no',is_ai='yes' if ai else 'no',
                   is_country_type='default' if ordinary else 'fallen_empire',
                   has_country_flag=flags,has_global_flag=global_flags)

        def refresh():
            for key in ('sh_player28','sh260_story_aid','sh260_story_offer'):
                facts[key]='yes' if holds(triggers[key],facts) else 'no'

        def click(option):
            # Execute the effect even for a stale window after control transfer.
            def run(body):
                for k,v,_ in body:
                    if k=='if':
                        if holds(named(v,'limit'),facts):
                            run(v)
                    elif k=='remove_country_flag':
                        flags.discard(v)
                    elif k=='set_global_flag':
                        global_flags.add(v)
                    else:
                        need(k in ('limit','log'),'Unexpected startup action '+k)
            run(named(option,'hidden_effect',[]))
            refresh()

        refresh()
        human=not ai and ordinary and not multiplayer
        need(holds(named(start,'trigger'),facts)==human,'Unsafe new game enrolment')
        eligible=human and ready
        allowed=eligible and offered and not enabled
        need(holds(named(panel,'trigger'),facts)==eligible,'Unsafe player prompt')
        need((facts['sh260_story_aid']=='yes')==(ready and enabled and not multiplayer),
             'Incorrect campaign-wide grant authority')
        visible=[eligible and holds(named(o,'trigger'),facts) for o in choices]
        need(visible==[eligible and not enabled,allowed,eligible and enabled],'Choice visibility')
        click(choices[1])
        need(('sh260_story_selected' in global_flags)==(enabled or allowed),'Stale click changed rules')
        if allowed:
            need(facts['sh260_story_offer']=='no' and 'sh260_offer' not in flags,'Repeatable choice')
            global_flags.discard('sh260_story_selected')
            flags.add('sh260_offer')
            refresh()
            click(choices[0])
            click(choices[1])
            need('sh260_story_selected' not in global_flags,'Default did not close invitation')
    langs=list((mod/'localisation').glob('*/sihai_l_*.yml'))
    need(len(langs)==10,'Missing startup translation')
    for p in langs:
        b=p.read_bytes()
        s=b.decode('utf-8-sig')
        need(b.startswith(b'\xef\xbb\xbf') and '四海不额外发放资源。' not in s
             and sorted(re.findall(r'^ SIHAI260_(\w+):0 ".*[^"]"$',s,re.M))==
             ['ACCEPT','ACTIVE','STANDARD','TERMS'],'Review localized campaign choices '+p.name)
    print('64 campaign contexts, stale clicks, one writer and ten localized choice sets checked.')


def logs():
    start=(1,'SIHAI START 1.1.0 single player')
    base=[start,(1,'SIHAI260 MODE standard start')]
    opt=(2,'SIHAI260 MODE story chosen')
    resumed=(30,'SIHAI NATIVE RESUME 1.1.0')
    need(not campaign_aid([start]),'Mislabeled historical data')
    need('标准规则' in campaign_aid(base+[(2,'SIHAI119 FRONTIER settled X / Y')])[0],'Settlement misidentified')
    for tag in _STORY_ONLY:
        grant=(4,tag)
        need('未授权' in campaign_aid(base+[grant])[0],'Uncaught grant '+tag)
        need('未授权' in campaign_aid(base+[grant,(5,opt[1])])[0],'Retroactive authorization')
        need('已启用' in campaign_aid(base+[opt,grant])[0],'Legitimate choice ignored')
    for rows in [base+[opt,opt],base+[(31,opt[1])],[resumed,(30,'SIHAI260 MODE standard load'),(31,opt[1])]]:
        need('排除' in campaign_aid(rows)[0],'Ambiguous grant origin')
    need('已启用' in campaign_aid([resumed,(30,'SIHAI260 MODE story load')])[0],'Load lost story authority')
    need('早期' in campaign_aid([resumed,(30,'SIHAI260 MODE standard load')])[0],'Load treated as clean start')
    # The real reader must retain custom messages, discard the previous
    # timeline at a load, and never count a natural settlement as aid.
    with tempfile.TemporaryDirectory() as directory:
        path=Path(directory)/'game.log'
        def feed(seq):
            prefix='[12:00:00][effect_impl.cpp:1]: [2200.1.1] Log effect, file: events/sihai_start.txt line: 1. '
            body='\n'.join(prefix+s for s in seq)+'\n'
            path.write_text(body,encoding='utf-8')
            return '\n'.join(read_campaign(path)[0])
        version='SIHAI COLLECTION 1.1.0 RC43'
        standard=[start[1],version,base[1][1],'SIHAI119 FRONTIER settled A / B']
        need('标准规则' in feed(standard),'Missing rule header')
        need('未授权' in feed(standard+[_STORY_ONLY[0]+'A / B']),'Unobserved grant')
        reload=[resumed[1],version,'SIHAI260 MODE standard load']
        report=feed(standard+[opt[1]]+reload)
        need('早期' in report and '已启用额外补贴' not in report,'Stale mode after load')


if __name__=='__main__':
    for root in sys.argv[1:] or [Path(__file__).resolve().parents[1]/'mod/sihai']:
        check(Path(root))
    logs()
