"""One definition per named object in the private, fixed 4.6.2 profile.

Retain the file chosen by the Mac 15-entry main-menu run, with local variables
and inline calls in place. Do not apply to unrelated mods, on_actions, events,
multi-entry economic plans, or files added by a newer game version.
"""
from collections import Counter, defaultdict
from pathlib import Path
import re

from check_collection79 import TOKEN, blocks
from prepare_dpe46 import need, read, block, compact

# Menu log (DPE + Bug Fix, FunEFork). Keys below are relative to common/.
# Each count is the number of duplicate names for which this source won.
PROVIDERS = {
    'ai_budget/~stellarai_energy_budget': 6,
    'ai_budget/~stellarai_food_budget': 2,
    'ascension_perks/dpe_xenocompatibility_overwrite': 1,
    'attitudes/diplo_attitudes': 24,
    'buildings/zz_01_pop_assembly_undercoat_buildings': 3,
    'buildings/zz_05_research_undercoat_buildings_pops': 1,
    'buildings/zz_07_amenity_undercoat_buildings': 3,
    'buildings/zz_11_primitive_undercoat_buildings': 2,
    'buildings/zz_19_cosmic_storm_undercoat_buildings': 2,
    'buildings/zz_21_wilderness_undercoat_buildings': 1,
    'buildings/~stellarai_army_buildings': 1,
    'buildings/~stellarai_government_buildings': 9,
    'buildings/~stellarai_manufacturing_buildings': 8,
    'buildings/~stellarai_research_buildings': 19,
    'buildings/~stellarai_resource_buildings': 12,
    'colony_types/undercoat_colony_types': 5,
    'colony_types/undercoat_habitat_colony_types': 3,
    'colony_types/undercoat_nomad_colony_types': 3,
    'colony_types/undercoat_special_world_colony_types': 5,
    'colony_types/~stellarai_colony_types': 18,
    'crisis_levels/diplo_crisis_levels': 2,
    'decisions/zz_02_special_undercoat_decisions': 11,
    'deposits/zz_diplo_vanilla_deposits': 1,
    'diplomatic_actions/zzz_actions': 72,
    'edicts/~stellarai_edicts': 6,
    'leader_classes/~stellarai_leader_classes': 1,
    'megastructures/17_stellarai_arc_furnace': 4,
    'policies/zz_diplo_policies': 5,
    'policies/~stellarai_trade_policy': 1,
    'pop_jobs/05_primitive_jobs': 1,
    'script_values/diplo_script_values': 1,
    'script_values/sihai_difficulty': 1,
    'scripted_effects/zz_diplo_vanilla_scripted_effects': 21,
    'scripted_effects/zz_undercoat_effects_vanilla': 5,
    'scripted_effects/zz_undercoat_start_of_game_effects': 8,
    'scripted_triggers/00_undercoat_triggers': 1,
    'scripted_triggers/diplomacy_scripted_triggers': 1,
    'scripted_triggers/leader_scripted_triggers': 3,
    'scripted_triggers/zz_government_undercoat_triggers': 2,
    'scripted_triggers/zz_job_undercoat_triggers': 11,
    'scripted_triggers/zz_planets_undercoat_triggers': 2,
    'scripted_triggers/zz_traits_undercoat_triggers': 1,
    'scripted_triggers/zz_vanilla_undercoat_triggers': 23,
    'technology/01_stellarai_hull_techs': 11,
    'technology/tech_vanilla_better_diplomacy': 13,
}
PREFIX='mod/sihai_local80/'


def spans(text):
    """Only unquoted named top-level objects. Ignore comments, keep @constants."""
    stack=0
    prev=op=None
    start=None
    for tok in TOKEN.finditer(text):
        word=tok[0]
        if word.startswith('#'):
            continue
        if word=='{':
            if stack==0:
                start=None
                if op and op[0]=='=' and prev and re.fullmatch(r'\w+',prev[0]):
                    start=prev
            stack+=1
        elif word=='}':
            stack-=1
            need(stack>=0,'Unbalanced source')
            if stack==0 and start:
                yield start[0],start.start(),tok.end()
        prev,op=op,tok
    need(stack==0,'Unclosed source')


def federation_peers(text):
    # Both native callers use any_relation. FROM may be an archaeology site.
    # Compare THIS with PREV before stepping into either country's scope.
    original = block(text, 'can_form_federation_with_empire')
    check = 'is_same_species = from'
    gate = 'AND = {'
    need(original.count(check) == 2 and original.count(gate) == 2 and
         compact(original).count('NOR={is_same_species=fromOR={') == 2,
         'Review federation species comparisons')
    revised = original.replace('\t\t\t\t\t'+check+'\n','')
    revised = re.sub(r'(?m)^(\t\tAND = \{[^\n]*)$', r'\1\n\t\t\tNOT = { is_same_species = prev }', revised)
    need(check not in revised and compact(revised).count('AND={NOT={is_same_species=prev}') == 2,
         'Missing federation peer comparison')
    return text.replace(original, revised, 1)


def prepare(game, entries, order, political):
    expected={'common/'+p+'.txt':count for p,count in PROVIDERS.items()}
    if not political:
        del expected['common/ascension_perks/dpe_xenocompatibility_overwrite.txt']
    folders={p.rsplit('/',1)[0] for p in expected}
    sources={}
    for folder in sorted(folders):
        for p in sorted((game/folder).glob('*.txt')):
            rel=p.relative_to(game).as_posix()
            sources[rel]=read(game,rel)
    stock=set(sources)
    # Resolve equal paths first. Distinct paths may contain the same key.
    layers=defaultdict(dict)
    for name,raw in entries.items():
        if not name.endswith('.txt') or name.count('/')<3:
            continue
        _,pkg,rel=name.split('/',2)
        if rel.rsplit('/',1)[0] in folders:
            layers[pkg][rel]=raw.decode('utf-8-sig')
    for desc in order:
        sources.update(layers.pop(Path(desc).stem,{}))
    need(not layers,'Unregistered layer')
    catalog=defaultdict(list)
    for rel,src in sources.items():
        folder=rel.rsplit('/',1)[0]
        for key,i,j in spans(src):
            if key!='inline_script':
                catalog[folder,key].append((rel,i,j))
    counts=Counter()
    cuts=defaultdict(list)
    for (_,key),records in catalog.items():
        if len(records)==1:
            continue
        need(len(records)==2,'Multiple providers: '+key)
        left,right=records
        if left[0]==right[0]:
            path,i,j=left
            need(key=='is_shattered_world' and path in expected and
                 sources[path][i:j]==sources[path][right[1]:right[2]],'Non-identical repeat: '+key)
            winner,loser=right,left
        else:
            active=[r for r in records if r[0] in expected]
            need(len(active)==1,'Unreviewed winner: '+key)
            winner,=active
            loser=left if winner==right else right
            if key=='xeno_zoo_beast_nascent':
                need(loser[0]=='common/pop_jobs/00_undercoat_missing_jobs.txt'
                     and winner[0]=='common/pop_jobs/05_primitive_jobs.txt','Review pre-sapient jobs')
            else:
                need(loser[0] in stock and winner[0] not in stock and
                     sources[loser[0]]==read(game,loser[0]),'Non-stock alternative: '+key)
        counts[winner[0]]+=1
        cuts[loser[0]].append((loser[1],loser[2],key))
    need(dict(counts)==expected,'Reviewed providers changed; check updated subscriptions')
    for rel,edits in cuts.items():
        before=sources[rel]
        after=before
        # Keep other objects, the surrounding file, and its line numbers.
        for i,j,_ in sorted(edits,reverse=True):
            after=after[:i]+'\n'*before[i:j].count('\n')+after[j:]
        if not after.strip():
            after='# Definitions supplied by the selected collection provider.\n'
        old=Counter(k for k,_ in blocks(before))
        new=Counter(k for k,_ in blocks(after))
        need(new+Counter(k for _,_,k in edits)==old,'Unexpected object loss: '+rel)
        # Pre-FTL countries may briefly have no capital during policy checks.
        if rel == 'common/policies/00_policies.txt':
            query = '\t\t\tcapital_scope = {'
            guard = '\t\t\texists = capital_scope\n'
            need(after.count(query) == 6 and all(
                'is_country_type = primitive' in part.rsplit('potential = {', 1)[-1]
                and 'culture_shock_diplomacy' in following.split('}', 1)[0]
                for part, following in zip(after.split(query), after.split(query)[1:])),
                'Review pre-FTL capital queries')
            after = after.replace(query, guard + query)
        if rel == 'common/scripted_triggers/02_scripted_triggers_federations.txt':
            after = federation_peers(after)
        sources[rel]=after
        entries[PREFIX+rel]=after.encode('utf-8')
    # An independent block inventory must see one of every previous name.
    current=Counter((rel.rsplit('/',1)[0],key) for rel,src in sources.items()
                    for key,_ in blocks(src) if key and key!='inline_script' and re.fullmatch(r'\w+',key))
    need(current==Counter(catalog.keys()), 'Incomplete merged object inventory')
    print('Private definition selection:',sum(counts.values()),'repeats,',len(current),'distinct names')
