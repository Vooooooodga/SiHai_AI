"""Narrow corrections for the Mac 0.80.1 15-entry profile. Never change source mods."""
import re
from prepare_dpe46 import masked, need, read
from prepare_owners80 import PREFIX, spans


def prepare(game, entries, order):
    if len(order) != 15:
        return

    # Abort if any source now provides a previously absent feature.
    for folder, keys in (
        # A corporate 'holding' is a building in 4.6.2. Check this
        # database too before removing the optional branch office test.
        ('buildings', 'building_virtual_combat_arena|building_black_market'),
        ('holdings', 'building_black_market'),
        ('policies', 'healthcare|hive_healthcare'),
        ('governments/civics', 'civic_megastore')
    ):
        area='common/'+folder+'/'
        pattern=re.compile(r'\b(?:'+keys+r')\s*=\s*\{')
        for path in (game/area).rglob('*.txt'):
            need(not pattern.search(masked(read(game,path.relative_to(game)))), 'New game provider: '+keys)
        for key, data in entries.items():
            if '/'+area in key and key.endswith('.txt'):
                need(not pattern.search(masked(data.decode('utf-8-sig'))), 'New provider in '+key)
    def get(rel):
        return entries[PREFIX+'common/'+rel+'.txt'].decode('utf-8')
    def put(rel, text):
        list(spans(text))
        entries[PREFIX+'common/'+rel+'.txt']=text.encode('utf-8')
    def change(rel, pattern, new='', count=1):
        text=get(rel)
        text,n=re.subn(pattern,new,text,flags=re.M)
        need(n==count, 'Review optional block '+rel)
        put(rel,text)

    change('zones/00_zones',r'^[ \t]*building_virtual_combat_arena[ \t]*\n')
    change('scripted_triggers/zz_job_undercoat_triggers',
           r'(?<=has_branch_office = yes\n)[ \t]*has_holding\s*=\s*\{\s*holding\s*=\s*building_black_market\s*owner\s*=\s*branch_office_owner\s*\}',
           '\t\t\talways = no')
    # Both trade sources are exclusive to civic_megastore. This civic was
    # already evaluated as absent by trim_optional80. Preserve the owner guard.
    change('inline_scripts/output/factory_output',
           r'(always = no\n)[ \t]*has_policy_flag = economic_policy_(?:balanced|civilian)\n',r'\1',2)
    change('scripted_effects/zz_diplo_vanilla_scripted_effects',
           r'^[ \t]*if\s*=\s*\{\s*limit\s*=\s*\{\s*is_militarist\s*=\s*yes\s*has_global_flag\s*=\s*expanded_pops_active\s*\}\s*\}\n')

    # Remove precisely four unavailable policy changes and their cooldowns.
    # Keep the scripted effect names, resolution checks on species and every
    # other policy. Only direct children of the three reviewed effects qualify.
    rel='scripted_effects/diplo_scripted_effects'
    src=get(rel)
    counts={'breach_fix_resolution_healthcare_clonal_medicine':2,
            'breach_fix_resolution_healthcare_universal_healthcare':2,
            'lock_breach_policies':4}
    for name,i,j in reversed(list(spans(src))):
        if name not in counts:
            continue
        inner=i+src[i:j].index('{')+1
        edits=[]
        for kind,a,b in spans(src[inner:j-1]):
            part=masked(src[inner+a:inner+b])
            if kind!='if' or not re.search(r'\bpolicy\s*=\s*(?:hive_)?healthcare\b',part):
                continue
            need('has_global_flag = expanded_pops_active' in part and
                 'any_owned_species' not in part and len(re.findall(r'\bpolicy\s*=',part))==1,
                 'Review health policy guard: '+name)
            edits.append((inner+a,inner+b))
        need(len(edits)==counts.pop(name),'Changed policy actions: '+name)
        for a,b in reversed(edits):
            src=src[:a]+src[b:]
    need(not counts and not re.search(r'\b(?:policy|set_policy_cooldown)\s*=\s*(?:hive_)?healthcare\b',masked(src)),
         'Review remaining healthcare references')
    put(rel,src)

    # The selected Base definition commented out BOTH stock modifiers.
    # Restore the matched pair only, leaving its AI building affinities intact.
    rel='colony_types/undercoat_special_world_colony_types'
    stock=read(game,'common/colony_types/02_special_planet_colony_types.txt')
    def nanotech(s):
        values=[(i,j) for k,i,j in spans(s) if k=='col_nanotech_world']
        need(len(values)==1,'Changed nanotech world')
        return values[0]
    i,j=nanotech(stock)
    text=get(rel)
    a,b=nanotech(text)
    body=text[a:b]
    for field in ['planet_buildings_produces_mult = 0.15','planet_buildings_upkeep_mult = 0.1']:
        need(masked(stock[i:j]).count(field)==1 and body.count('#'+field)==body.count(field)==1,
             'Review stock pair: '+field)
        body=body.replace('#'+field,field)
    put(rel,text[:a]+body+text[b:])
    print('Reviewed optional-content corrections: Base and EED, restored stock nanotech pair')
