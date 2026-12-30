"""Reconcile the pre-FTL Communion change with 4.6 government restrictions."""
from prepare_dpe46 import block, compact, need, read
from prepare_eed80 import event_spans
from prepare_owners80 import PREFIX

REL = 'events/first_contact_dlc_situation_events.txt'
CIVICS = ('civic_secret_of_fire', 'civic_the_wheel', 'civic_landed_nobility',
          'civic_flat_world_theory', 'civic_increasing_urbanization', 'civic_atmospheric_pollution')
SHIFT = '\t\t\t\tshift_ethic = ethic_gestalt_consciousness\n'


def communion(source):
    hits = [source[i:j] for name, kind, i, j in event_spans(source)
            if name == 'preftl.2160' and kind == 'situation_event']
    need(len(hits) == 1, 'Review Communion event provider')
    return hits[0]


def prepare(game, entries):
    """Run after any private trace so its before/after probes remain intact."""
    ruler_reward(game, entries)
    definitions = read(game, 'common/governments/civics/01_special_civics.txt')
    for civic in CIVICS:
        potential = block(block(definitions, civic), 'potential')
        need(compact(potential) == 'potential={country_type={value=primitive}'
             'ethics={NOT={value=ethic_gestalt_consciousness}}}',
             'Review pre-FTL civic restrictions for ' + civic)

    source = entries[PREFIX + REL].decode('utf-8')
    event = communion(source)
    base = communion(read(game, REL))
    # Accept only the optional two probes inserted by prepare_primitive85.
    plain = ''.join(line for line in event.splitlines(keepends=True)
                    if 'SIHAI85 PREFTL communion ' not in line)
    need(plain == base and base.count('target.owner = {\n' + SHIFT) == 1
         and event.count(SHIFT) == 1 and compact(base.split(SHIFT)[1]).startswith(
             'change_government={authority=auth_hive_mindremove_invalid_civics=yes'
             'civics=random}species={modify_species={'),
         'Review Communion transition order')
    # Syncretic Evolution vetoes Gestalt. Ocean Paradise and Lost Colony
    # can keep their origin during this change. Only the incompatible
    # pre-FTL civics need to go before the ethics validation.
    folder = 'common/governments/civics/'
    syncretic = block(read(game,folder+'00_origins.txt'), 'origin_syncretic_evolution')
    ocean = block(read(game,folder+'00_origins.txt'), 'origin_ocean_paradise')
    lost = block(read(game,folder+'00_origins.txt'), 'origin_lost_colony')
    fallback = block(read(game,folder+'01_origins_non_playable.txt'), 'origin_default_pre_ftl')
    swarm = block(read(game,folder+'02_gestalt_civics.txt'), 'civic_hive_devouring_swarm')
    need('ethics={NOT={value=ethic_gestalt_consciousness}}' in compact(block(syncretic,'possible'))
         and 'ethic_gestalt_consciousness' not in compact(ocean)
         and 'starting_colony=pc_ocean' in compact(ocean)
         and compact(block(lost, 'possible')) == 'possible={}'
         and 'ethic_gestalt_consciousness' not in compact(lost)
         and compact(block(fallback,'possible')) == 'possible={}'
         and 'authority={value=auth_hive_mind}' in compact(block(swarm,'potential')),
         'Review pre-FTL origin and swarm eligibility')
    remove = ''.join('\t'*5+'if = { limit = { has_civic = '+civic+' } force_remove_civic = '+civic+' }\n'
                     for civic in CIVICS)
    cleanup = """				if = {
					limit = {
						is_country_type = primitive
						OR = { has_origin = origin_default_pre_ftl has_origin = origin_syncretic_evolution has_origin = origin_ocean_paradise has_origin = origin_lost_colony }
						is_gestalt = no
						is_hive_empire = no
						is_machine_empire = no
					}
					if = {
						limit = { has_origin = origin_syncretic_evolution }
						set_origin = origin_default_pre_ftl
					}
					if = {
						limit = { has_origin = origin_lost_colony }
						log = "SIHAI122 PREFTL communion lost_colony before_shift"
					}
"""+remove+'\t'*4+'}\n'
    # The later 20% roll runs inside target.owner. Check this country
    # directly so a failed transition cannot give an oligarchy a hive civic.
    old_gate = '\t'*8+'owner = {\n'+'\t'*9+'NOT = {\n'+'\t'*10+(
        'has_valid_civic = civic_hive_devouring_swarm\n')+'\t'*9+'}\n'+'\t'*8+'}'
    new_gate = '\t'*8+'is_hive_empire = yes\n'+'\t'*8+'has_ethic = ethic_gestalt_consciousness\n'+(
        '\t'*8+'NOT = { has_valid_civic = civic_hive_devouring_swarm }')
    need(event.count(old_gate) == 1 and event.index(old_gate) > event.index(SHIFT),
         'Review the devouring swarm roll in Communion')
    revised = event.replace(SHIFT, cleanup + SHIFT, 1).replace(old_gate, new_gate, 1)
    patched = source.replace(event, revised, 1)
    need(communion(patched).replace(cleanup, '', 1).replace(new_gate, old_gate, 1) == event and patched != source,
         'Unexpected Communion edit')
    # The outpost may already be gone when observation terminates.
    # Keep the situation and carrier cleanup independent of the unlock.
    ended = [patched[i:j] for name, kind, i, j in event_spans(patched)
             if name == 'preftl.2049' and kind == 'situation_event']
    unlock = '\t\t\tobservation_outpost = {\n\t\t\t\tset_event_locked = no\n\t\t\t}'
    need(len(ended) == 1 and ended[0].count('target = {\n' + unlock) == 1,
         'Review preftl.2049 outpost unlock')
    safe = ('\t\t\tif = {\n\t\t\t\tlimit = { has_observation_outpost = yes }\n'
            '\t\t\t\tobservation_outpost = { set_event_locked = no }\n\t\t\t}')
    patched = patched.replace(ended[0], ended[0].replace(unlock, safe, 1), 1)
    entries[PREFIX + REL] = patched.encode('utf-8')

    # All five treasure-trove prizes share a country recipient. Only the
    # tricorne asks for a controller, which not every treasure scope has.
    rel = 'common/scripted_effects/grand_archive_effects.txt'
    need(not any(k.endswith('/'+rel) for k in entries), 'Review archive provider')
    archive = read(game, rel)
    grant = block(archive, '^give_random_treasure_trove_specimen')
    bad = 'give_specimen = { key = tricorne_of_aussan origin = "TREASURE_TROVE" targets = { prev.controller } }'
    need(grant.count(bad) == 1 and grant.count('origin = "TREASURE_TROVE" }') == 4,
         'Review treasure trove specimen grants')
    fixed = grant.replace(bad, bad.replace(' targets = { prev.controller }', ''))
    # At zero nests the cap can be zero. Do not repeatedly request
    # another fleet when the population is already at its cap.
    ending = block(archive, 'end_voidworms_crisis')
    cap = 'value >= value:voidworm_maximum_population'
    loop = '\t\t\t\twhile = {\n\t\t\t\t\tlimit = {\n'
    pick = '\t\t\t\t\trandom_owned_fleet = {\n'
    after = '\n\t\t\t\tevery_owned_fleet = {'
    need(ending.count(cap) == 1 and ending.count('while = {') == 1
         and all(ending.count(k) == 1 for k in (loop, pick, after, 'destroy_fleet = this'))
         and ending.index(loop) < ending.index(cap) < ending.index(pick) < ending.index(after),
         'Review voidworm crisis population cleanup')
    bounded = ending.replace(cap, 'value > value:voidworm_maximum_population')
    # A strictly positive excess still reached the engine's 100-pass guard.
    # One eligible fleet accounts for at least one weighted ship. Stop if
    # destruction is deferred and the live population did not fall. The
    # scratch value exists only during this effect, never across game days.
    population = 'value:voidworm_ships_owned'
    snapshot = 'set_variable = { which = sh_voidworm_before value = '+population+' }'
    target = 'any_owned_ship = { is_ship_category = voidworm }'
    bounded = bounded.replace(loop,
        '\t'*4 + snapshot + '\n'
        + '\t'*4 + 'change_variable = { which = sh_voidworm_before value = 1 }\n'
        + '\t'*4 + 'while = {\n'
        + '\t'*5 + 'count = '+population+'\n'
        + '\t'*5 + 'limit = {\n'
        + '\t'*6 + 'check_variable = { which = sh_voidworm_before value > '+population+' }\n'
        + '\t'*6 + 'any_owned_fleet = { '+target+' }\n')
    bounded = bounded.replace(pick, '\t'*5 + snapshot + '\n' + pick
                              + '\t'*6 + 'limit = { '+target+' }\n')
    bounded = bounded.replace(after, '\n'+'\t'*4+'clear_variable = sh_voidworm_before'+after)
    archive = archive.replace(ending, bounded, 1)
    entries[PREFIX+rel] = archive.replace(grant, fixed, 1).encode()

    # A depleted group may still exist until the next population update.
    key = PREFIX + 'common/scripted_effects/02_machine_age_effects.txt'
    src = entries[key].decode()
    creed = block(src, 'cyberize_creed_pops_effect')
    picker = block(creed, 'weighted_random_owned_pop_group')
    old = '[[TINY_GROUPS]\n\t\t\t\t\tpop_group_size > 0'
    need(picker.count(old) == 1 and creed.count('exists = event_target:source_pop_group') == 1,
         'Review cybernetic creed source selection')
    changed = creed.replace(picker, picker.replace(old, 'pop_group_size > 0\n\t\t\t\t[[TINY_GROUPS]'))
    changed = changed.replace('exists = event_target:source_pop_group',
                              'exists = event_target:source_pop_group\n\t\t\t\tevent_target:source_pop_group = { pop_group_size > 0 }')
    entries[key] = src.replace(creed, changed, 1).encode()

    # Factions can briefly lack an owner when a polity disappears.
    for rel, before, count in (
        ('common/pop_faction_types/00_machine_age_traditionalist.txt',
         '\t\t\towner = {\n\t\t\t\thas_country_flag = cybernetic_creed_war',4),
        ('common/inline_scripts/pop_faction_types/demands/cybernetic_creed.txt',
         '\t\towner = {\n\t\t\tis_cyborg_empire = yes',1),
        ('common/inline_scripts/pop_faction_types/demands/cybernetic_creed.txt',
         '\t\towner = {\n\t\t\thas_country_flag = cybercreed_final_form',2),
    ):
        path = PREFIX+rel
        need(not any(k != path and k.endswith('/'+rel) for k in entries),'Review faction provider')
        source = entries[path].decode() if path in entries else read(game,rel)
        need(source.count(before)==count, 'Review owner checks in '+rel)
        entries[path] = source.replace(before,before.split('owner')[0]+'exists = owner\n'+before).encode()




    # Stone and bronze request identical civics. Retain an existing valid
    # authority only for this exact pair instead of rerolling it.
    path = PREFIX + 'common/scripted_effects/pre_ftl_scripted_effects.txt'
    src = entries[path].decode('utf-8')
    age = block(src,'set_pre_ftl_age_effect')
    gov = """					change_government = {
						authority = random
						civics = {
							civic = civic_secret_of_fire
							civic = civic_the_wheel
						}
					}"""
    stone = '\t'*4+'stone_age = {\n'+gov
    bronze = '\t'*4+'bronze_age = {\n'+gov
    need(age.count(stone) == age.count(bronze) == 1 and src.count(age) == 1,
         'Review matching stone and bronze civic draws')
    updated = bronze[:-len(gov)] + """					if = {
						limit = {
							is_country_type = primitive
							has_origin = origin_default_pre_ftl
							is_gestalt = no
							is_hive_empire = no
							is_machine_empire = no
							has_valid_civic = civic_secret_of_fire
							has_valid_civic = civic_the_wheel
						}
						log = "SIHAI122 BRONZE retained"
					}
					else = {
						log = "SIHAI122 BRONZE draw"
""" + gov + '\n' + '\t'*5+'}'
    changed = age.replace(bronze,updated,1)
    need(changed.replace(updated,bronze,1)==age, 'Unexpected bronze edits')
    # preftl.699 reached industrial_age but failed the random government
    # draw in the RC33 run. The game's observation event already installs
    # exactly this civic pair without changing authority. Use that form only
    # here. Keep custom governments, country flags, buildings and population
    # effects outside this specific non-gestalt transition intact.
    industrial = ('\t'*4+'industrial_age = {\n'+'\t'*5+'change_government = {\n'
                  +'\t'*6+'authority = random\n'+'\t'*6+'civics = {\n'
                  +'\t'*7+'civic = civic_increasing_urbanization\n'
                  +'\t'*7+'civic = civic_atmospheric_pollution\n'
                  +'\t'*6+'}\n'+'\t'*5+'}')
    preserved = industrial.replace('\t'*6+'authority = random\n', '', 1)
    example = preserved[preserved.index('change_government'):]
    need(changed.count(industrial) == 1 and preserved not in changed
         and ''.join(example.split()) in ''.join(read(game, 'events/observation_events.txt').split()),
         'Review the industrial pre-FTL transition and stock observer civic pair')
    revised = changed.replace(industrial, preserved, 1)
    need(revised.replace(preserved, industrial, 1) == changed, 'Unexpected industrial edits')
    revised = preserve_feudal_realms(game, revised)
    entries[path]=src.replace(age,revised,1).encode('utf-8')


def preserve_feudal_realms(game, age):
    """Leave an already valid feudal government alone across same-civic ages."""
    source = read(game, 'common/governments/00_ai_governments.txt')
    possible = block(block(source, 'gov_feudal_realms'), 'possible')
    ordinary = block(age, r'^\t\tif')
    need(compact(possible) == ('possible={is_ai=yeshas_valid_civic=civic_landed_nobility'
                               'has_valid_civic=civic_flat_world_theory}')
         and compact(ordinary).startswith('if={limit={is_gestalt=no}switch={trigger=has_country_flag')
         and age.count(ordinary) == 1, 'Review pre-FTL feudal government requirements')
    original = block(block(ordinary, 'iron_age'), 'change_government')
    need(compact(original) == ('change_government={authority=randomcivics={'
                               'civic=civic_landed_nobilitycivic=civic_flat_world_theory}}'),
         'Review first feudal civic assignment')
    revised = ordinary
    for stage in ('late_medieval_age', 'renaissance_age', 'steam_age'):
        branch = block(ordinary, stage)
        draw = block(branch, 'change_government')
        need(draw == original and revised.count(branch) == 1, 'Review government at ' + stage)
        # A changed civic, special government or first assignment still uses the game draw.
        # Leave the flag, buildings, situation and subsequent population effects untouched.
        pad = '\t' * 5
        retain = '\n'.join(pad + line for line in (
            'if = {',
            '\tlimit = {',
            '\t\tis_country_type = primitive',
            '\t\tis_ai = yes',
            '\t\tis_gestalt = no',
            '\t\tis_hive_empire = no',
            '\t\tis_machine_empire = no',
            '\t\thas_government = gov_feudal_realms',
            '\t\thas_valid_civic = civic_landed_nobility',
            '\t\thas_valid_civic = civic_flat_world_theory',
            '\t}',
            '\tlog = "SIHAI282 AGE ' + stage + r' retained country=\\[This.GetName]"',
            '}',
            'else = {',
        ))
        guarded = retain + '\n' + '\n'.join('\t' + line for line in draw.splitlines()) + '\n' + pad + '}'
        revised = revised.replace(branch, branch.replace(draw, guarded, 1), 1)
    return age.replace(ordinary, revised, 1)


def council_traits(game, entries):
    """Use the installed council eligibility test at both draw and grant."""
    rel='events/leader_events_1.txt'
    need(not any(k.endswith('/'+rel) for k in entries),'Review leader provider')
    source=read(game,rel)
    hits=[(n,source[i:j]) for n,t,i,j in event_spans(source)
          if (n,t) in {('leader.8','country_event'),('leader.13','fleet_event')}]
    need(len(hits)==2,'Review Gale Speed events')
    for name,event in hits:
        test='leader_class = commander'
        need(event.count(test)==1 and event.count('trait = leader_trait_gale_speed\n')==2,
             'Review council eligibility '+name)
        changed=event.replace(test,test+'\n\t\t\tcan_leader_get_council_trait_trigger = yes')
        import re
        def grant(m):
            pad=m[1]
            return (pad+'if = {\n'+pad+'\tlimit = { can_leader_get_council_trait_trigger = yes }\n'
                    +pad+'\tadd_trait = { trait = leader_trait_gale_speed }\n'+pad+'}')
        changed,count=re.subn(r'(?m)^([ \t]+)add_trait = \{\s*trait = leader_trait_gale_speed\s*\}',grant,changed)
        need(count==1,'Review Gale Speed grant')
        source=source.replace(event,changed)
    # Recheck normal eligibility on both draw and grant, just as for council traits.
    for number, trait in ((5,'trickster'),(6,'aggressive'),(7,'unyielding'),(10,'cautious'),(12,'unyielding'),(15,'engineer')):
        name='leader.'+str(number)
        normal=[source[i:j] for n,t,i,j in event_spans(source) if n==name]
        need(len(normal)==1, 'Review normal trait event '+name)
        event=normal[0]
        test='leader_class = commander'
        grant=block(event,'add_trait')
        need(event.count(test)==1 and compact(grant)=='add_trait={trait=leader_trait_'+trait+'}',
             'Review normal trait grant '+name)
        guard='can_leader_get_normal_trait_trigger = yes'
        indent=grant[:grant.index('add_trait')]
        changed=event.replace(test,test+'\n'+indent+guard).replace(grant,
            indent+'if = {\n'+indent+'\tlimit = { '+guard+' }\n'+grant+'\n'+indent+'}')
        source=source.replace(event,changed,1)
    entries[PREFIX+rel]=source.encode()


def ruler_reward(game, entries):
    """Respect the same normal-trait restriction as the engine after treatment."""
    providers = [k for k in entries if k.endswith('/events/dpe_fe_events.txt')]
    need(len(providers) == 1, 'Review DPE fallen empire event provider')
    key = providers[0]
    text = entries[key].decode('utf-8')
    rule = block(read(game, 'common/game_rules/00_rules.txt'), 'can_leader_get_normal_trait')
    guard = 'can_leader_get_normal_trait_trigger = yes'
    hits = [text[i:j] for name, kind, i, j in event_spans(text)
            if name == 'dpe_fe.3' and kind == 'country_event']
    need(len(hits) == 1 and compact(rule) == 'can_leader_get_normal_trait={' + compact(guard) + '}',
         'Review DPE treatment and stock ruler eligibility')
    event = hits[0]
    nl = '\r\n' if '\r\n' in event else '\n'
    reward = nl.join(['\t'*5+'add_trait = {', '\t'*6+'trait = dpe_leader_trait_reinvigorated',
                      '\t'*6+'show_message = no', '\t'*5+'}'])
    need(event.count(reward) == 3 and event.count('root.ruler = {') == 3,
         'Review the three DPE treatment branches')
    guarded = nl.join(['\t'*5+'if = {', '\t'*6+'limit = { '+guard+' }',
                       *['\t'+line for line in reward.split(nl)], '\t'*5+'}'])
    entries[key] = text.replace(event, event.replace(reward, guarded), 1).encode('utf-8')


def plague_target(entries):
    """The observed planet may be depopulated before the next pulse."""
    def provider(rel):
        keys = [k for k in entries if k.endswith('/'+rel)]
        need(len(keys) == 1, 'Review pre-FTL plague provider for '+rel)
        return keys[0], entries[keys[0]].decode()

    situation, src = provider('common/situations/04_first_contact_dlc_situations.txt')
    original = block(src, 'situation_pre_ftl_plague')
    abort = block(original, 'abort_trigger')
    test = '\t\tOR = {\n\t\t\ttarget = {'
    species = '\t\t\t\t\ttarget.owner.species = {'
    need(abort.count(test) == 1 and abort.count('target.owner = { is_primitive = no }') == 1
         and 'exists = target.owner' not in abort and original.count(species) == 2
         and original.count('15 = preftl.2061') == 1, 'Review pre-FTL plague checks')
    updated = original.replace(abort, abort.replace(test,
        '\t\tOR = {\n\t\t\tNOT = { exists = target.owner }\n\t\t\ttarget = {'))
    updated = updated.replace(species, '\t'*5 + 'exists = target.owner.species\n'+species)

    event, events = provider('events/!first_contact_dlc_situation_diplo_events.txt')
    hits = [events[i:j] for name, kind, i, j in event_spans(events)
            if name == 'preftl.2061' and kind == 'situation_event']
    lookup = '\t\t\tlimit = {\n\t\t\t\ttarget.owner = {\n\t\t\t\t\tpop_amount '
    need(len(hits) == 1 and hits[0].count(lookup) == 2 and hits[0].count('kill_single_pop = yes') == 2,
         'Review pre-FTL plague population events')
    # The first branch can change the population before the second check.
    guarded = hits[0].replace(lookup, lookup.replace('target.owner = {',
                               'exists = target.owner\n\t\t\t\ttarget.owner = {'))
    entries[situation] = src.replace(original, updated, 1).encode()
    entries[event] = events.replace(hits[0], guarded, 1).encode()


def observation_target(entries):
    """A task force callback can outlive the original pre-FTL country."""
    plague_target(entries)
    providers=[k for k in entries if k.endswith('/events/!observation_diplo_events.txt')]
    need(len(providers)==1,'Review observation.1104 providers')
    key=providers[0]
    text=entries[key].decode()
    hits=[text[i:j] for name,t,i,j in event_spans(text)
          if name=='observation.1104' and t=='country_event']
    need(len(hits)==1,'Review observation.1104')
    old=hits[0]
    marker='is_triggered_only = yes'
    target='event_target:pre_ftl_country = {'
    need(old.count(marker)==1 and old.count(target)==2 and 'trigger = {' not in old
         and 'remove_country_flag = defense_task_force' in old,'Review task force cleanup')
    new=old.replace(marker, marker+'\n\ttrigger = { exists = event_target:pre_ftl_country }')
    new=new.replace(target,'event_target:pre_ftl_country? = {')
    entries[key]=text.replace(old,new).encode()


def naval_request(entries):
    """Change only the AI choice, keeping the DPE event and its costs intact."""
    providers=[k for k in entries if k.endswith('/events/dpe_conspiracy_events.txt')]
    need(len(providers)==1,'Review DPE conspiracy providers')
    key=providers[0]
    text=entries[key].decode()
    label='name = dpe_conspiracy.1.B'
    need(text.count(label)==1,'Review DPE navy choice')
    i=text.index(label)
    j=text.index('ai_chance = {',i)
    need('modifier = dpe_extra_naval_expenses' in text[i:j] and 'flag = dpe_navy_might_demand_more' in text[i:j]
         and 'option = {' not in text[i:j],'Review extra naval expenses')
    j=text.index('{',j)+1
    change="""
            modifier = { factor = 1.5 OR = { sh128_alarm = yes sh128_ship_bias = yes } }
            modifier = { factor = 0.75 sh_028_active = yes is_pacifist = yes is_at_war = no }
            # DPE already scores a low mineral stock and income. Charge at
            # most one extra shortfall, and only when neither DPE cut applies.
            modifier = {
                factor = 0.75
                sh_028_active = yes
                NAND = {
                    has_country_resource = { type = minerals amount < 1250 }
                    has_monthly_income = { resource = minerals value < 75 }
                }
                OR = { sh_tight_energy = yes sh_tight_food = yes sh_tight_consumer_goods = yes }
            }
"""
    choice=compact(text[j:text.index('name = dpe_conspiracy.1.C',j)])
    for stock,income in ((1250,75),(750,50)):
        need('modifier={factor=0.33has_country_resource={type=mineralsamount<'+str(stock)
             +'}has_monthly_income={resource=mineralsvalue<'+str(income)+'}}' in choice,
             'Review DPE mineral funding thresholds')
    # The final threat check formerly queried the other fleet unconditionally.
    # Require the deciding empire to have a current comparison first.
    needle='relative_power = {'
    stop=text.index('name = dpe_conspiracy.1.C',j)
    need(text[j:stop].count(needle)==1 and 'any_relation={' in choice,
         'Review DPE external threat scope')
    evidence="""prev = { sh_trend_fresh = { PEER = prev INTEL = relative_fleet } }
                    """
    text=text[:j]+change+text[j:stop].replace(needle,evidence+needle)+text[stop:]
    entries[key]=text.encode()
