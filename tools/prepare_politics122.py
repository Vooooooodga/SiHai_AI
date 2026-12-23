"""Move the known incompatible feudal civic removals ahead of Communion."""
from prepare_dpe46 import block, compact, need, read
from prepare_eed80 import event_spans
from prepare_owners80 import PREFIX

REL = 'events/first_contact_dlc_situation_events.txt'
CIVICS = ('civic_landed_nobility', 'civic_flat_world_theory')
SHIFT = '\t\t\t\tshift_ethic = ethic_gestalt_consciousness\n'


def communion(source):
    hits = [source[i:j] for name, kind, i, j in event_spans(source)
            if name == 'preftl.2160' and kind == 'situation_event']
    need(len(hits) == 1, 'Review Communion event provider')
    return hits[0]


def prepare(game, entries):
    """Run after any private trace so its before/after probes remain intact."""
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
    # Both civics are excluded by the incoming ethic and already scheduled
    # for replacement by the native government draw. Leave other pairs alone.
    cleanup = """				if = {
					limit = {
						is_country_type = primitive
						has_origin = origin_default_pre_ftl
						is_gestalt = no
						is_hive_empire = no
						is_machine_empire = no
						has_civic = civic_landed_nobility
						has_civic = civic_flat_world_theory
					}
					force_remove_civic = civic_landed_nobility
					force_remove_civic = civic_flat_world_theory
				}
"""
    patched = source.replace(event, event.replace(SHIFT, cleanup + SHIFT, 1), 1)
    need(communion(patched).replace(cleanup, '', 1) == event and patched != source,
         'Unexpected Communion edit')
    entries[PREFIX + REL] = patched.encode('utf-8')

    # Stone and bronze request identical civics. Retain an existing valid
    # authority only for this exact pair instead of rerolling it. All other
    # transitions and every building, flag and population effect stay intact.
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
    entries[path]=src.replace(age,changed,1).encode('utf-8')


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
    entries[PREFIX+rel]=source.encode()


def observation_target(entries):
    """A task force callback can outlive the original pre-FTL country."""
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
            modifier = { factor = 1.5 sh_intel123_rearm = yes }
            modifier = { factor = 0.75 sh_028_active = yes is_pacifist = yes is_at_war = no }
            modifier = { factor = 0.5 sh_028_active = yes sh_deficit = yes }
"""
    entries[key]=(text[:j]+change+text[j:]).encode()
