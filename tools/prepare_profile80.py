"""Targeted private 4.6.2 profile edits after the DPE/FunEFork menu run."""
import re
from prepare_dpe46 import masked, need, read


def specialize(roots, db, files):
    # All edits operate on the final overlay. Never edit a workshop source.
    def source(rel):
        if rel in files:
            return files[rel]
        owners = [r for r in roots[1:] if (r/rel).is_file()]
        need(len(owners) == 1, 'Check provider for '+rel)
        return read(owners[0],rel)

    def update(rel, changes):
        text = source(rel)
        for pattern,value,expected in changes:
            text,count = re.subn(pattern,value,text,flags=re.M)
            need(count == expected, f'Review {rel}: {pattern} ({count})')
        clean = masked(text)
        need(clean.count('{') == clean.count('}'), 'Unbalanced '+rel)
        files[rel] = text

    def absent(area, names):
        need(not set(names.split()).intersection(db[area]), 'New provider in '+area)

    absent('technology','tech_ground_defense_planning_2')
    absent('buildings','building_combat_arena building_cryptographic_exchange')
    absent('traits','trait_clever trait_desert_reptile trait_succulent trait_endemic '
           'trait_seasonal trait_tormented trait_amphibious trait_tree_caretaker')
    absent('governments/civics','civic_biological_engineering civic_agribusiness civic_technocracy_corp '
           'origin_private_colony origin_militarist origin_ship_graveyard origin_paradise_lost')
    absent('governments/authorities','auth_private auth_cooperative')
    absent('deposits','d_artist_monument d_venerable_elder_site')
    absent('policies','eco_environmental_policy media_rights union_rights leader_enhancement_machine')
    absent('agreement_presets','preset_scion_auxiliary')
    for path,n in [('citizenship_types/00_citizenship_types',1),('purge_types/00_purge_types',2)]:
        update('common/species_rights/'+path+'.txt',[
            (r'any_agreement = \{ agreement_preset = preset_scion_auxiliary \}','always = no',n)])
    # Only these seven quoted literals are live triggers. The generic trimmer
    # deliberately masks strings, including tooltips and inline script arguments.
    for path,n in [('pop_jobs/00_other_jobs',1),('pop_jobs/02_specialist_jobs',3),
                   ('pop_jobs/03_worker_jobs',1),('pop_jobs/17_nomads_jobs',1),
                   ('inline_scripts/output/soldier_triggered_modifiers',1)]:
        update('common/'+path+'.txt',[
            (r'has_technology = "tech_ground_defense_planning_2"','always = no',n)])
    update('common/scripted_triggers/zz_job_undercoat_triggers.txt',[
        (r'has_holding = \{\s*holding = building_cryptographic_exchange\s*owner = branch_office_owner\s*\}',
         'always = no',1)])
    update('common/traits/02_species_traits_basic_characteristics.txt',[
        (r' "trait_clever"(?= "trait_natural_machinist")','',1),
        (r'^\s*opposites = \{ "trait_desert_reptile" "trait_succulent" \}$','',1)])
    update('common/pop_jobs/04_gestalt_jobs.txt',[
        # Both Sacred Union potentials can run on a colony without an owner.
        (r'^([ \t]*)owner = \{(?=\s+is_(?:hive|machine)_empire = yes\s+has_active_tenet = tenet_sacred_union\b)',
         r'\1exists = owner\n\1owner = {',2),
        (r'possible = \{ simple_drone_trigger = yes \}\s*possible = \{ can_think = yes \}',
         'possible = { simple_drone_trigger = yes can_think = yes }',1),
        (r'weight = @complex_drone$','weight = @complex_drone_job_weight',1)])
    # Preserve the current game's existing scripted_modifier_job_weight_mult.
    update('common/pop_jobs/03_worker_jobs.txt',[
        # The retired defence tech is already false. Don't enter an unowned
        # colony's owner scope to test that condition (worker job potential).
        (r'(potential = \{)\s*owner = \{\s*always = no\s*NOT = \{\s*'
         r'has_valid_civic = civic_dystopian_society\s*\}\s*\}',
         r'\1 always = no',1),
        (r'icon = job_crystal_farmer_desc$', 'icon = crystal_miner',1),
        (r'^[ \t]*mult = value:job_weights_multiple_resources_modifier\|JOB\|mortal_initiate\|[^\n]+'
         r'(?=\n\s*mult = value:scripted_modifier_job_weight_mult\|)','',1)])
    for name in ['paradise_lost','ship_graveyard','private_colony','militarist']:
        rel='common/inline_scripts/game_start/origin_'+name+'.txt'
        need('always = no' in masked(source(rel)), 'Expected inactive origin '+name)
    # A Lost Colony parent can inherit last_created_species from a different
    # population. Only invoke the stock transfer when its source exists on
    # this planet. Do not create replacement pops or mark the effect done.
    nascent = read(roots[0], 'common/scripted_effects/biogenesis_effects.txt')
    need(re.search(r'weighted_random_owned_pop_group\s*=\s*\{\s*limit\s*=\s*\{\s*'
                   r'has_trait = trait_nascent_stage\s+is_sapient = yes\s*\}', nascent)
         and 'save_event_target_as = nascent_stage_source_pop_group' in nascent,
         'Review source eligibility for nascent starting populations')
    update('common/scripted_effects/zz_undercoat_start_of_game_effects.txt',[
        (r'^([ \t]*)make_nascent_starting_pops = yes$',
         r'\1if = {\n\1\tlimit = { exists = owner any_owned_pop_group = { has_trait = trait_nascent_stage is_sapient = yes } }\n'
         r'\1\tmake_nascent_starting_pops = yes\n\1}',2),
        (r'^[ \t]*inline_script = "game_start/origin_(?:paradise_lost|ship_graveyard|private_colony|militarist)"$','',4),
        (r'^[ \t]*add_trait = trait_tree_caretaker$','',1)])
    update('common/scripted_effects/zz_undercoat_effects_vanilla.txt',[
        (r'^[ \t]*add_deposit = d_(?:artist_monument|venerable_elder_site)$','',2)])
    waste=(r'triggered_planet_modifier = \{\s*potential = \{\s*has_global_flag = ecology_pops_patch_flag'
           r'\s*(?:owner\? = \{ is_agrarian_empire = yes \}\s*)?\}\s*'
           r'(?:deposit_blockers_natural|planet_miners|planet_farmers)_waste_produces_add = -\d+\s*\}')
    update('common/zones/00_zones.txt',[(r'^[ \t]+building_combat_arena$','',1),(waste,'',3)])
    update('common/buildings/zz_05_research_undercoat_buildings_pops.txt',[(waste,'',1)])
    for name,n in [('static_modifiers_operations',1),('zz_static_modifiers_vanilla_diplomacy',4)]:
        update('common/static_modifiers/'+name+'.txt',[(r'\bpop_cat_slave_happiness =','pop_slave_happiness =',n)])

    # Remove only the inaccessible actions, keeping their branch boundaries,
    # especially adjacent else_if blocks. The ordinary pre-FTL bioengineering
    # branch instead retains both legal random slots.
    rel='common/scripted_effects/zz_diplo_vanilla_scripted_effects.txt'
    text=source(rel)
    for target in re.finditer(r'\b(?:authority = auth_(?:cooperative|private)|civic = civic_(?:agribusiness|technocracy_corp))\b',masked(text)):
        prior=text[:target.start()]
        need('has_global_flag = expanded_pops_active' in prior[prior.rfind('limit = {'):],
             'Unconditional government requires review')
    update(rel,[
        (r'change_government = \{\s*(?:authority = auth_(?:cooperative|private)\s*civics = \{\s*civic = (?:random|civic_worker_coop)|'
         r'civics = \{\s*civic = civic_(?:agribusiness|technocracy_corp))\s*civic = (?:random|civic_corporate_anglers)\s*\}\s*\}','',8),
        (r'civic = civic_biological_engineering$', 'civic = random',1),
        (r'^[ \t]*set_origin = origin_militarist$','',1),
        (r'else_if = \{\s*limit = \{\s*has_global_flag = expanded_megastructures_installed'
         r'(?:[^{}]|\{[^{}]*\})*?can_set_policy = \{\s*policy = leader_enhancement_machine[^{}]*\}\s*\}'
         r'\s*set_policy = \{\s*policy = leader_enhancement_machine[^{}]*\}\s*custom_tooltip = "[^"]+"\s*\}', '',2)])
    # Restrict substitutions to a whole conditional whose own limit requires
    # Expanded Pops. A policy cooldown is never left without its policy.
    rel='common/scripted_effects/diplo_scripted_effects.txt'
    def remove_policy(m):
        need('has_global_flag = expanded_pops_active' in m[0], 'Check policy gate')
        return ''
    update(rel,[
        (r'^[ \t]*remove_trait = trait_(?:endemic|seasonal|tormented|amphibious)$','',4),
        (r'^\tif = \{\n(?=(?:\t\t[^\n]*\n)+?\t\t(?:set_policy_cooldown = (?:media_rights|union_rights)|'
         r'set_policy = \{\s*policy = (?:media_rights|union_rights)))(?:\t\t[^\n]*\n)+\t\}$', remove_policy,6)])

    absent('traits','leader_trait_eager_2')
    need('leader_trait_eager' in db['traits'], 'Missing eager trait')
    update('common/game_rules/expanded_undercoat_rules.txt',[
        (r'has_trait_tier1or2 = \{ TRAIT = leader_trait_eager \}','has_trait = leader_trait_eager',1)])
    absent('governments/civics','civic_machine_caretakers civic_dimensional_worship_hive '
           'civic_dimensional_worship_machine civic_shadow_council_megacorp')
    update('common/ideologies/tenets/00_tenets.txt',[
        (r'swap_type = \{\s*trigger = \{ always = no \}\s*source_civic = civic_(?:machine_caretakers|'
         r'dimensional_worship_(?:machine|hive)|shadow_council_megacorp)\s*\}','',4)])
    absent('resolutions','resolution_rogue_state_denouncement')
    update('common/resolution_categories/00_resolution_categories.txt',[
        (r'^[ \t]+"resolution_rogue_state_denouncement"$','',1)])
    # EED extends the vanilla modifier with envoy improvement. Preserve it;
    # 4.6.2 does not accept a multiplier within this static modifier.
    update('common/inline_scripts/forceofwill/edict_broadcasting.txt',[
        (r'^[ \t]+multiplier = value:tenet_tier_as_factor\|VALUE\|1\|TENET_KEY\|tenet_propagandism_\$ETHIC\$\|$','',1)])
    update('common/static_modifiers/static_modifiers_operations.txt',[
        (r'\bplanet_cyborg_jobs_produces_mult =','planet_jobs_cyborg_worker_produces_mult =',1)])
    jobs='researcher_gestalt programmer lost_trophy administrator_gestalt supplier entertainer_gestalt '
    jobs+='enforcer_gestalt_warrior overlord_bath_attendant_machine overlord_bath_attendant overlord_bath_attendant_hive'
    absent('pop_jobs', jobs)
    update('common/static_modifiers/!!_undercoat_static_modifiers_workforce_traits.txt',[
        (r'^[ \t]+pop_(?:'+'|'.join(jobs.split())+r')_(?:bonus_)?workforce_mult = (?:1|0\.5)$','',15)])
    # Only unreachable branches of the three ecology compliance effects.
    rel='common/scripted_effects/diplo_scripted_effects.txt'
    def inactive_ecology(m):
        need('has_global_flag = ecology_pops_patch_flag' in m[0] and
             'policy = eco_environmental_policy' in m[0] and 'always = no' in m[0],
             'Review ecology enforcement')
        return m[1]+'\n}'
    update(rel,[(r'^(breach_fix_resolution_ecology_\w+ = \{)\n(?:\t[^\n]*\n)+\}$',inactive_ecology,3)])
