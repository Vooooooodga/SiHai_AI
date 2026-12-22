"""Specialize a PRIVATE profile for expansions not present. Never edit subscriptions."""
from collections import Counter
import re
from prepare_dpe46 import masked, need, read
from check_save_surface import blocks

ZONES=set("""district_city has_any_dianite_zone zone_crime_fortress zone_eco_anglers
zone_eco_food zone_eco_minerals zone_education zone_energy_physics zone_exploited_minerals
zone_factory_trade zone_fiefdom_energy zone_fiefdom_food zone_fiefdom_minerals zone_food_biology
zone_foundry_fortress zone_generator_urban zone_green_energy zone_paradise_lost_trophy
zone_park zone_rw_eco_food zone_rw_green_energy zone_trade_fortress zone_urban_factory
zone_urban_foundry zone_urban_industrial zone_wrangler""".split())
CATALOG={
    'has_government':('governments',r'gov_\w+'),
    'has_trait':('traits',r'(?:eco_)?trait_\w+'),
    'has_ai_personality':('personalities',r'\w+'),
    'has_active_tradition':('traditions',r'tr_environmentalism_national_parks_enviornmentalist|tr_environmentalism_wildlife_preserves|tr_prosperity_arcadian_housing'),
    'has_technology':('technology',r'(?:eco_)?tech_\w+'),
    'has_active_building':('buildings',r'building_animal_evaluation_laboratory(?:_hive)?|building_astrometeorology_research_institute'),
    'has_policy_flag':('policies',r'matrix_energy|matrix_research|trade_policy_research|trade_league_conversion_academic|diplo_stance_secretive|worker_protect|outsider_(?:symbiotic|tolerate|exploit)|orbital_bombardment_redtoxin|eco_\w+|\w+_healthcare|healthcare_\w+|censored_media|corporate_media|state_media|free_press|\w+_union_rights|leader_enhancement_\w+_machine|technocratic_voting_rights|theocratic_voting_rights'),
    'has_deposit':('deposits',r'd_\w+'),
    'has_origin':('governments/civics',r'civic_living_hosts|origin_\w+'),
    'has_valid_civic':('governments/civics',r'eco_civic_scavenger|civic_\w+'),
    'has_civic':('governments/civics',r'civic_\w+'),
    'has_authority':('governments/authorities',r'auth_\w+'),
    'is_planet_class':('planet_classes',r'pc_\w+'),

    'is_country_type':('country_types',r'ascended_empire|lost_empire'),
    'has_tradition':('traditions',r'tr_environmentalism_finish'),
    'has_ascension_perk':('ascension_perks',r'eco_ap_land_ethic'),
    'is_pop_category':('pop_categories',r'robot_servant'),
    'has_edict':('edicts',r'universal_prosperity_mandate|psychic_union|zro_aphrodisiac(?:_robot)?|matrix_reformatting|angler_bounty_campaign(?:_machine)?|pacification_modules'),
    'has_building':('buildings',r'building_(?:dark_matter|living_metal|nanite|zro)_plant'),
    'has_relic':('relics',r'r_three_londor'),
    'is_ship_size':('ship_sizes',r'starbase_waystation_4'),
    'has_starbase_size':('ship_sizes',r'starbase_waystation_4'),
    'has_modifier':('static_modifiers',r'eco_trash_colony|pd_uncommon_gaia_world|dense_urban_design|gestation_colony|fortified_habitat|pleasure_palace|planet_composer_boost(?:_robot|_lithoid)?|(?:eco_)?(?:fragile|delicate)_ecosystem|deteriorating_ecosystem|catastrophe_approach|apocalypse|ravenous_locusts|planet_active_worm|eco_smugglers'),
}
WASTE=re.compile(r'(?m)^([ \t]*)produces\s*=\s*\{\s*trigger\s*=\s*\{(?:[^{}]|\{[^{}]*\})*\}\s*waste\s*=\s*-?\d+\s*\}')
ZONE=re.compile(r'\b(?:has_zone\s*=\s*\{\s*zone\s*=\s*(\w+)\s*\}|num_zones\s*=\s*\{\s*type\s*=\s*(\w+)\s*value\s*>\s*0\s*\})')
ATOM=re.compile(r'(?<![\w.$])('+'|'.join(CATALOG)+r')[ \t]*=[ \t]*(\w+)(?=[ \t]*(?:[}\r\n]|$))')
JOB=re.compile(r'\bjob_(?:shadow_councilor|waste_handler|waste_drone)_add\s*=')


def without_jobs(text, totals):
    # Remove only a whole disabled modifier. Never delete a check while
    # leaving the effects it guarded in the active pool.
    changes=[]
    clean=masked(text)
    for name, body, _ in blocks(clean):
        if name!='triggered_planet_modifier' or not JOB.search(body):
            continue
        if not re.search(r'has_global_flag\s*=\s*(?:ecology_pops_patch_flag|expanded_pops_active)',body):
            continue
        if len(JOB.findall(body))!=1 or re.search(r'\b(?!job_)\w+_(?:add|mult)\s*=',body):
            continue
        changes.append(body)
    for body in changes:
        start=clean.index(body)
        before=re.search(r'triggered_planet_modifier\s*=\s*\{$', clean[:start])
        need(before and clean[start+len(body)]=='}','Review optional job modifier')
        end=start+len(body)+1
        clean=clean[:before.start()]+clean[end:]
        text=text[:before.start()]+text[end:]
        totals['job blocks']+=1
    return text


def trim(game, ws, stack, files):
    """Only predicates on absent literal database keys, never effects or variable keys."""
    roots=[game]+[ws/i for i in stack]
    db={}
    for area in {a for a,_ in CATALOG.values()}|{'zones','strategic_resources','agreement_presets','pop_jobs','resolutions'}:
        names=set()
        for root in roots:
            for f in (root/'common'/area).rglob('*.txt'):
                s=masked(read(root,f.relative_to(root)))
                names.update(re.findall(r'\b(\w+)\s*=\s*\{',s))
                if area=='policies':
                    for values in re.findall(r'\bpolicy_flags\s*=\s*\{([^{}]+)\}',s):
                        names.update(values.split())
        need(names,'Empty database '+area)
        db[area]=names
    need({'civic_shadow_council','civic_fanatic_purifiers','civic_machine_terminator',
          'civic_hive_devouring_swarm'} <= db['governments/civics'],'Missing original civics')
    need(not ZONES & db['zones'] and 'waste' not in db['strategic_resources'],'Optional content detected')
    totals=Counter()
    for ident in ('2994821528','2574175110'):
        apply_optional(ws/ident,roots,db,files,totals)
    from prepare_profile80 import specialize
    specialize(roots,db,files)
    need(totals['waste']==40,'Changed waste branches')
    print('Absent optional predicates and production blocks:',dict(totals))


def apply_optional(base,roots,db,files,totals):
    for f in (x for directory in ('common','events') for x in (base/directory).rglob('*.txt')):
        rel=f.relative_to(base).as_posix()
        if any((r/rel).exists() for r in roots[1:] if r != base) and rel not in files:
            continue
        source=files.get(rel,read(base,rel))
        if JOB.search(source):
            source=without_jobs(source,totals)
        edits=[]
        for m in WASTE.finditer(masked(source) if base.name=='2994821528' else ''):
            need(re.search('has_global_flag = (?:ecology_pops_patch_flag|EcologyMod_active)',m[0]),
                 'Review waste production in '+rel)
            edits.append((*m.span(),''))
            totals['waste']+=1
        for a,b,value in reversed(edits):
            source=source[:a]+value+source[b:]
        edits=[]
        for m in ZONE.finditer(masked(source)):
            if (m[1] or m[2]) in ZONES:
                edits.append((*m.span(),'always = no'))
                totals['zones']+=1
        for m in ATOM.finditer(masked(source)):
            area,pattern=CATALOG[m[1]]
            if m[2] in ('trait_lithoid_crystal','trait_mem_surveyor_freebotomites','trait_repeater'):
                continue
            if re.fullmatch(pattern,m[2]) and m[2] not in db[area]:
                # The parent NOT/NOR, if present, still inverts this exact predicate.
                edits.append((m.start(1),m.end(2),'always = no'))
                totals[m[1]]+=1
        for a,b,value in sorted(edits,reverse=True):
            source=source[:a]+value+source[b:]
        if source!=files.get(rel,read(base,rel)):
            need(masked(source).count('{')==masked(source).count('}'),'Unbalanced '+rel)
            files[rel]=source
