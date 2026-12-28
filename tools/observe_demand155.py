"""Only for the isolated campaign. Mark reads at the engine's own call sites.

Neither a budget read nor an AI ship-data read proves an order. The same
modifier may be evaluated repeatedly or during a preview. The event that
samples a minimum must never execute the reader attached to ai_ship_data.
"""
from collections import Counter
import re

from prepare_dpe46 import block, need
from prepare_hull138 import SOURCES, CAPITAL, _modifier
from prepare_stellar90 import intel_factors, patrol_factor


def witness(label, windows):
    # The OR is true whether or not the debug trigger returns true. The
    # time gate is evaluated first. No extra event, effect or flag writer.
    guards = ' '.join('timed_flag_days_left = { flag = %s value > %d }' %
                      (flag, life-32) for flag,life in windows)
    # Script values parse square brackets as macro syntax, even in log strings.
    # Count those evaluations without assigning them to an invented country.
    scope = ' source=ship_minimum' if label.startswith('min_') else ' country=[This.GetName]'
    return (' OR = { NOR = { '+guards+' } log = "SIHAI155 READ '+label+
            scope+'" always = yes }')


def observed(source, addition):
    end=source.rindex('}')
    return source[:end]+addition+' '+source[end:]


def insert(text, marker, label, windows):
    need(text.count(marker)==1, 'Review naval read site '+label)
    return text.replace(marker,observed(marker,witness(label,windows)),1)


def check_sites(mod):
    expected={'share_'+name for _,hulls in SOURCES.values() for name in hulls}
    expected.update('min_'+name for name in ('colonizer',*(item[0] for item in CAPITAL.values())))
    for tag,materials in (('commit','alloys minerals food'),('intel','alloys minerals food food_base'),
                          ('patrol','alloys minerals food food_base'),('ports','alloys'),
                          ('refit','alloys food food_base')):
        expected.update(tag+'_'+item for item in materials.split())
    seen=Counter()
    refs=Counter()
    for path in mod.rglob('*.txt'):
        raw=path.read_bytes()
        if b'SIHAI155 READ ' not in raw and b'sh155_read_' not in raw:
            continue
        text=raw.decode('utf-8-sig')
        section=path.parent.name
        for name in re.findall(r'\bsh155_read_(\w+)',text):
            need(section in ('script_values','ship_sizes'),'Unexpected engine formula reader')
            refs[section,name]+=1
        for label in re.findall(r'SIHAI155 READ (\w+)',text):
            site=label.partition('_')[0]
            required={'share':'ship_sizes','min':'script_values'}.get(site,'ai_budget')
            need(section==required,'Misplaced demand record '+label)
            if site=='min':
                need('SIHAI155 READ '+label+' source=ship_minimum"' in text and
                     '[This.GetName]' not in text, 'Macro in ship minimum probe '+label)
            seen[label]+=1
    need(seen==Counter(expected),'Missing or duplicate naval read sites')
    need(refs==Counter((section,key[4:]) for section in ('script_values','ship_sizes')
                       for key in expected if key.startswith('min_')), 'Repeated or missing ship target reader')
    return len(expected)


def instrument(mod):
    common=mod/'common'
    refit=(('sh_refit28_build',90),)
    commit=(('sh_w30_ship',150),('sh_arm43_ready',120))
    intel=(('sh_any_assessment',735),)
    # Each reader is appended only after the existing predicate. Supply
    # signals and assessment events do not themselves print a READ.
    for leaf,material,navy in (
        ('01_alloys_budget','alloys','alloy'),
        ('00_minerals_budget','minerals','mineral'),
        ('stellarai_strategy_budgets','food','food'),
        ('00_food_budget','food_base',None),
    ):
        path=common/'ai_budget'/(leaf+'.txt')
        text=path.read_text(encoding='utf-8')
        base='stellarai_war_fleet_push = no stellarai_fleet_readiness_focus = no'
        condition='' if navy else 'has_country_flag = sh_any_assessment '+base+' '
        text=insert(text,intel_factors(navy or 'food',condition)[0],
                    'intel_'+material,intel)
        text=insert(text,patrol_factor(navy or 'food','' if navy else base+' '),
                    'patrol_'+material,(('sh_trend_patrol',55),))
        if material=='alloys':
            text=insert(text,'modifier = { factor = 1.15 sh159_ports = yes }',
                        'ports_alloys',(('sh_trend_ports',55),))
        if navy:
            text=insert(text,'modifier = { factor = 1.45 stellarai_'+navy+'_navy = yes sh149_commit = yes }',
                        'commit_'+material,commit)
        if material!='minerals':
            guard='sh135_build_'+(material if navy else 'food')+' = yes'
            if not navy:
                guard+=' '+base
            text=insert(text,'modifier = { factor = 1.25 '+guard+' }','refit_'+material,refit)
        path.write_text(text,encoding='utf-8')

    # Only ship-size definitions refer to the copies. The independent
    # event samples continue to use sh153/sh154, without a READ marker.
    output=common/'script_values/sihai_demand155.txt'
    need(not output.exists(),'Repeated ship demand instrumentation')
    values=[]
    for leaf,(_,hulls) in SOURCES.items():
        path=common/'ship_sizes'/leaf
        text=path.read_text(encoding='utf-8')
        for name in hulls:
            text=insert(text,_modifier(name),'share_'+name,refit)
        titan=CAPITAL[leaf][0]
        absolute=[(titan,'sh154_'+titan,'sihai_capital154',refit)]
        if leaf=='00_ship_sizes.txt':
            absolute.append(('colonizer','sh153_colonizers','sihai_colonizer153',(('sh153_sample',360),)))
        for hull,key,source,window in absolute:
            formula=block((common/'script_values'/(source+'.txt')).read_text(encoding='utf-8-sig'),key)
            copy='sh155_read_'+hull
            marker='min = value:'+key
            need(text.count(marker)==1 and marker in block(block(text,hull),'ai_ship_data'),
                 'Review minimum read site '+hull)
            text=text.replace(marker,'min = value:'+copy)
            updated=insert(formula,block(formula,'modifier'),'min_'+hull,window)
            values.append(updated.replace(key,copy,1))
        path.write_text(text,encoding='utf-8')
    output.write_text('\n'.join(values)+'\n',encoding='utf-8')
    check_sites(mod)
