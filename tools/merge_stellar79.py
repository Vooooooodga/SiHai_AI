"""Merge only the inspected Expanded Mods Base / Stellar AI economic rules.

Use via a local private preparer. Inputs are plain data. Never distribute the
result. Nothing is installed or written here. Source revision guards combine
declared versions, normalized lengths, expected edit positions and key checks.
"""
from difflib import SequenceMatcher
import json
import re

from check_espionage_stack import top
from prepare_dpe46 import block, masked, need, read, subscription

# Reviewed edit spans: stock nonempty line numbers, deleted count, inserted count.
INLINE = {
    'food': ((1105,1195,1791), ((12,1,4),(25,1,4)), ((67,1,4),)),
    'industrial': ((1071,1546,1321), ((13,0,3),(22,0,24)), ((49,2,2),)),
    'industrial_factory': ((922,1397,1470), ((15,0,3),(24,0,24)), ((44,1,3),)),
    'industrial_foundry': ((868,1311,1118), ((4,2,1),(12,2,1),(16,0,3),(26,0,24)), ((47,2,2),)),
}
# Folder, stock/Base/Stellar names, then a list of (key, source block lengths,
# reviewed edit spans on each side). Whole files remain at their original paths.
GROUPS = [
    ('colony_types', '00_colony_types','undercoat_colony_types','~stellarai_colony_types',[
        ('col_factory',(1251,1981,1963),
         ((13,0,13),(31,0,11)),((17,0,4),(41,0,1),(42,1,5),(48,1,12),(53,0,2))),('col_industrial',(1684,2414,2134),
         ((13,0,13),(47,0,11)),((17,0,5),(53,0,1),(54,1,5),(65,1,1),(70,0,2)))]),
    ('colony_types','01_habitat_colony_types','undercoat_habitat_colony_types','~stellarai_colony_types',[
        ('col_habitat_factory',(1079,1389,1730),
         ((3,1,1),(20,0,11)),((6,0,4),(30,0,1),(31,1,5),(35,0,1),(36,2,12),(46,0,1))),
        ('col_habitat_foundry',(1015,1015,1522),
         (),((5,0,5),(29,0,1),(30,1,5),(36,1,1),(45,0,4))),
        ('col_habitat_industrial',(1273,1583,1802),
         ((4,1,1),(25,0,11)),((6,0,5),(33,0,1),(34,1,5),(39,1,4),(41,2,7),(45,1,2),(54,0,1)))]),
    ('colony_types','02_special_planet_colony_types','undercoat_special_world_colony_types','~stellarai_colony_types',[
        ('col_mac_factory',(937,1254,1515),
         ((3,1,1),(25,0,11)),((6,0,4),(30,0,1),(31,1,5),(37,1,8),(40,0,1),(41,0,1)))]),
    ('economic_categories','05_shroud_categories','05_shroud_categories','~stellarai_research_job_categories',[
        ('planet_experiment_engineer',(132,174,231),
         ((2,0,3),),((2,0,1),))]),
    ('economic_categories','01_job_categories','01_job_categories','~stellarai_research_job_categories',[
        ('planet_mentors',(151,162,250),
         ((4,0,1),),((3,0,1),)),('planet_politicians',(812,821,1378),
         ((4,0,1),),((49,0,2),))]),
    ('agreement_presets','01_agreement_presets_ai_vassal','01_agreement_presets_ai_vassal','zz_stellarai_fair_protection',[
        ('preset_vassal_nice_01',(1188,1224,1821),
         ((55,1,1),(58,1,1)),((5,0,5),(49,0,4)))]),
    ('zones','00_zones','00_zones','~stellarai_zones',[
        ('zone_urban',(1110,1534,1238),
         ((30,1,15),),((60,1,1),))]),
]


def lines(source):
    # Ignore inline comments but keep quoted arguments, including inline paths.
    text=re.sub(r'"(?:[^"\\\n]|\\.)*"|#[^\n]*',lambda m:'' if m[0].startswith('#') else m[0],source)
    return [row.rstrip() for row in text.splitlines() if row.strip()]


def merge(label, texts, sizes, expected):
    need(tuple(map(len,texts))==sizes,'Review updated sources: '+label)
    stock,left,right=map(lines,texts)
    edits=[]
    for source,shape in zip((left,right),expected):
        matcher=SequenceMatcher(None,list(map(str.strip,stock)),list(map(str.strip,source)),autojunk=False)
        changes=[(i,j,source[k:m]) for op,i,j,k,m in matcher.get_opcodes() if op!='equal']
        spans=tuple((i,j-i,len(new)) for i,j,new in changes)
        need(spans==shape,'Review edit spans: '+label)
        edits.extend(changes)
    if label=='planet_experiment_engineer':
        # Both add the same field on the same line, with different whitespace.
        need(' '.join(left).split()==' '.join(right).split(),'Divergent experiment modifiers')
        return texts[1]
    out=stock.copy()
    end=len(stock)+1
    for i,j,new in sorted(edits,reverse=True):
        need(i<end and j<=end,'Overlapping edits: '+label)
        out[i:j]=new
        end=i
    result='\n'.join(out)
    if label.startswith('col_'):
        need('stellarai_invalid_for_industry' in result and 'weight_modifier' in result
             and result.count('triggered_planet_modifier')==texts[1].count('triggered_planet_modifier'),
             'Designation gates changed: '+label)
    return result


def keys(text):
    depth=0
    for c in masked(text):
        depth+=(c=='{')-(c=='}')
        need(depth>=0,'Unexpected brace in economic overlay')
    need(depth==0,'Unclosed block in economic overlay')
    return [key for key,_ in top(masked(text))]


def merge_zones(game,ws,files):
    meta=json.loads(read(game,'launcher-settings.json'))
    need(meta.get('gameId')=='stellaris' and meta.get('rawVersion')=='v4.6.2'
         and '(9281)' in meta.get('version',''),'Expected Stellaris 4.6.2 (9281)')
    base=subscription(ws,'2994821528','4.6.*','v4.6.*')
    stellar=subscription(ws,'3610149307','0.21.8','v4.6.2')
    staged={}
    for name,(sizes,left,right) in INLINE.items():
        path='common/inline_scripts/zones/shared_'+name+'_zone.txt'
        sources=[read(root,path) for root in (game,base,stellar)]
        out=merge(name,sources,sizes,(left,right))
        need('ai_priority = @stellarai_' in out and 'ai_weight_coefficient = @stellarai_' in out
             and ('pc_gaia' in out if name=='food' else 'tech_basic_industry' in out
                  and out.count('expanded_pops_active')==2),'Recheck shared zone: '+name)
        keys(out)
        staged[path]=out+'\n'
    for area,original,first,second,items in GROUPS:
        g,b,s=['common/'+area+'/'+name+'.txt' for name in (original,first,second)]
        old=read(game,g)
        if b not in staged:
            staged[b]=read(base,b)
        if s not in staged:
            staged[s]=read(stellar,s)
        for key,sizes,left,right in items:
            ga,ba,sa=block(old,key),block(staged[b],key),block(staged[s],key)
            out=merge(key,[ga,ba,sa],sizes,(left,right))
            # Keep the merged definition in the Base file so that all its
            # file-local constants remain in scope. Stellar uses public variables,
            # except the vassal threshold which both files set to 0.4.
            local=set(re.findall(r'(?m)^\s*(@\w+)\s*=',masked(staged[s])))
            for name in local & set(re.findall(r'@\w+',masked(out))):
                need(name=='@protectorate_tech_threshold' and
                     all(re.search(r'(?m)^\s*'+name+r'\s*=\s*0\.4\s*$',masked(t))
                         for t in [staged[b],staged[s]]),'Unverified local macro: '+name)
            staged[b]=staged[b].replace(ba,out,1)
            staged[s]=staged[s].replace(sa,'# Joined into '+b,1)
            need(keys(staged[b]).count(key)==1 and key not in keys(staged[s]),'Duplicate '+key)
        if area=='zones':
            # Base is based on an older 00_zones list. Restore the one lost
            # 4.6.2 specialization in its stock position, not a second urban zone.
            volcanic='zone_exotic_gases_volcanic'
            need(set(keys(old))-set(keys(staged[b]))=={volcanic},'Review vanilla zone changes')
            anchor=block(staged[b],'zone_exotic_gases')
            staged[b]=staged[b].replace(anchor,anchor+'\n\n'+block(old,volcanic),1)
            need(keys(staged[b])==keys(old),'Expected exact 4.6.2 zone inventory')
    # The joined definitions now refer to the original global macro library.
    used=set(re.findall(r'@stellarai_\w+',masked('\n'.join(staged.values()))))
    defs=set()
    for p in (stellar/'common/scripted_variables').glob('stellarai_vars_*.txt'):
        defs.update(re.findall(r'(?m)^\s*(@stellarai_\w+)\s*=',masked(read(stellar,p.relative_to(stellar)))))
    need(len(used)==35 and used<=defs,'Check Stellar global variables before merging')
    need(not files.keys() & staged.keys(),'Existing overlay targets the same files')
    files.update(staged)
