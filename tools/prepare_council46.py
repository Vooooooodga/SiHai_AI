"""Build a private, local-only senate and federation voting overlay.

Python 3.9+, with a 4.6.2 (9281) game directory. No output without --out.
Use --workshop WORKSHOP_281990 for the installed EED 4.6 / Base profile.
Keep the generated files private. They contain game scripts. Enable below
the Sihai core and matching council pack, without other replacements for
these files. No Workshop access, installation, game launch or save access.
"""
import argparse
import json
from pathlib import Path
import re

from prepare_dpe46 import block, masked, need, read, subscription

ROOT = Path(__file__).resolve().parents[1]
PUBLIC = ROOT/'integrations/council/mod/sihai_council'
STOCK = 'common/resolutions/00_resolutions.txt'
FLEET = 'common/federation_laws/02_fleet_contribution.txt'
WAR = 'common/federation_laws/08_declare_war_vote.txt'
TREATY = 'common/federation_laws/12_separate_treaties.txt'
SIZES = {STOCK:312647, FLEET:46105, WAR:4869, TREATY:2172}
DENOUNCE = ('resolution_council_denouncement','resolution_mutualdefense_castigation_denouncement')
SECTORS = ('tech','economic','administrative','military')
CATEGORIES = ('environment_technology','commerce_industry','politics_culture','defense_war')


def policies():
    # All modifiers are conditional. Zero weights remain zero for resolutions.
    # No changes to gates, spending, the effect of passage or human ballots.
    motions = {}
    for name in DENOUNCE:
        motions[name] = [
            (1.65, 'sh79_protest = yes'),
            (0.45, 'sh79_mediation = yes NOT = { has_country_flag = sh79_rebuff@from }'),
            (0.75, 'sh79_dialogue = yes NOT = { has_country_flag = sh79_rebuff@from }'),
            (0.40, 'sh79_target = yes has_country_flag = sh79_rebuff@from'),
        ]
    for sector in SECTORS:
        stake = f'sh79_stake_{sector} = yes'
        for tier in range(1,4):
            # A threatened rival matters only if the legislation affects
            # an industry that the voter itself values. No hidden rival data.
            motions[f'resolution_sanctions_{sector}_{tier}'] = [
                (1.35, f'sh79_competition = yes {stake}'),
                (0.55, f'sh79_floor = yes sh79_exposed = yes {stake}'),
            ]
            motions[f'resolution_sanctions_{sector}_repeal_{tier}'] = [
                (0.65, f'sh79_competition = yes {stake}'),
                (1.65, f'sh79_floor = yes sh79_exposed = yes {stake}'),
            ]
    # Federation law uses additive modifiers, unlike resolutions.
    fleet = {}
    for group in ('','_trade','_research','_martial','_hegemony'):
        for level in ('low','medium','high'):
            if group=='_research' and level=='high':
                continue
            preserve, rally = {'low':(12,-6), 'medium':(-15,16), 'high':(-25,22)}[level]
            fleet[f'fleet_contribution_{level}{group}'] = [
                (preserve,'sh79_guard = yes'), (rally,'sh79_joint = yes')]
    fleet['fleet_contribution_none'] = [(10,'sh79_guard = yes'),(-24,'sh79_joint = yes')]
    war = {
        'declare_war_unanimous_vote':[(20,'sh79_guard = yes'),(-14,'sh79_joint = yes')],
        'declare_war_majority_vote':[(-12,'sh79_guard = yes'),(16,'sh79_joint = yes'),(10,'sh79_consult = yes')],
        'declare_war_majority_vote_hegemony':[(-12,'sh79_guard = yes'),(16,'sh79_joint = yes'),(10,'sh79_consult = yes')],
        'declare_war_president_vote':[
            (-24,'sh79_guard = yes'),
            (-16,'sh79_consult = yes'),
            (16,'sh79_joint = yes is_federation_leader = yes has_authority = auth_imperial')],
    }
    treaties = {
        'treaties_separate_no':[(-26,'sh79_discretion = yes')],
        'treaties_separate_yes':[(18,'sh79_discretion = yes')],
    }
    return {STOCK:motions,FLEET:fleet,WAR:war,TREATY:treaties}


def insert(source, entries, method):
    # Reverse insertion by original offsets. Verify by deleting each exact
    # addition and comparing with the entire original text before writing.
    plain = masked(source)
    positions = []
    need('sh79_' not in plain,'Unexpected prior Sihai changes')
    for name, rules in entries.items():
        # EED uses identically named nested switch arms. Select only a
        # column-zero top-level definition, never an effect inside a motion.
        hit, = re.finditer(r'(?m)^'+name+r'\s*=\s*\{', plain)
        need(plain[:hit.start()].count('{')==plain[:hit.start()].count('}'),
             'Unexpected nested definition '+name)
        depth=1
        for i in range(hit.end(),len(plain)):
            depth+=(plain[i]=='{')-(plain[i]=='}')
            if depth==0:
                break
        need(depth==0, 'Unclosed block '+name)
        original = source[hit.start():i+1]
        ai = block(original,'ai_weight')
        need(re.search(r'\bbase\s*=',masked(ai)),name+' lacks stock AI weight')
        if method=='factor':
            flag = 'yes' if name in DENOUNCE else 'no'
            need(re.search(r'(?m)^\s*target\s*=\s*'+flag+r'\b',masked(original)),
                 name+' changed targeting')
        else:
            need('add =' in ai and re.search(r'\bbase\s*=\s*0\b',masked(ai)),
                 'Recheck additive law '+name)
        addition = '\n'.join(
            f'\t\tmodifier = {{ desc = {name} {method} = {amount} {gate} }}'
            for amount, gate in rules)
        pos = source.index(original)+original.index(ai)+len(ai)-1
        need(source[pos]=='}' and source.count(original)==1 and original.count(ai)==1,
             'Ambiguous insertion: '+name)
        positions.append((pos,'\n'+addition+'\n\t'))
    updated = source
    for pos, entry in sorted(positions,reverse=True):
        updated = updated[:pos]+entry+updated[pos:]
    restored = updated
    for pos,entry in sorted(positions):
        need(restored[pos:pos+len(entry)]==entry,'Unexpected offset')
        restored = restored[:pos]+restored[pos+len(entry):]
    need(restored==source,'Unexpected change outside weights')
    return updated


def sanctions(eed):
    # Merge only common penalties. EED's extra upkeep, trade and diplomatic
    # components remain unchanged. Suppress our four standalone overrides.
    path='common/static_modifiers/zz_static_modifiers_vanilla_diplomacy.txt'
    standalone='common/static_modifiers/zz_sihai_sanctions.txt'
    source=read(eed,path,11427)
    standard=read(PUBLIC,standalone)
    for sector,edits in (
        ('tech',{'all_technology_research_speed':'-0.05'}),
        ('military',{'country_naval_cap_mult':'-0.1'}),
        ('economic',{'country_trade_fee':'0.1'}),
        ('administrative',{'country_unity_produces_mult':'-0.1','diplomacy_upkeep_mult':'0.25'})):
        name='resolution_sanctions_'+sector
        old=new=block(source,name)
        for field,before in edits.items():
            def value(text):
                match,=re.finditer(r'(?m)^\s*'+field+r'\s*=\s*(-?[\d.]+)',masked(text))
                return match
            pos=value(new)
            need(pos[1]==before, 'Recheck EED penalty '+field)
            replacement=value(block(standard,name))[1]
            need(abs(float(before)*1.5-float(replacement))<0.00001, 'Recheck council penalty')
            new=new[:pos.start(1)]+replacement+new[pos.end(1):]
        source=source.replace(old,new,1)
    return {path:source, standalone:'# Sihai adjustments included in EED sanctions.\n'}


def eed_resolution_filters(source):
    # The old route model has no equivalent in 4.6.2. Drop only the
    # two piracy bonuses, keeping the adjacent crime weights intact.
    piracy = (r'(?m)^\t\tmodifier = \{\s*factor = 2\.5\s*is_militarist = no\s*'
              r'is_anti_corp = no\s*any_system_within_border = \{\s*has_trade_route = yes\s*'
              r'trade_intercepted_value >= 30\s*\}\s*desc = gal_com_piracy\s*\}')
    source,n = re.subn(piracy,'',source)
    need(n==2, 'Review EED piracy weights')
    source,n = re.subn(r'(?m)^\t\tshow_if_not_potential = yes(?=\s+modifier = \{\s+resolution_sanctions_)',
                       '',source)
    need(n==20,'Review EED sanctions display')
    # These unavailable optional integrations were reported by the 4.6.2
    # joint profile. Preserve NOT and OR around each missing positive test.
    missing = {
        'has_valid_civic': {'civic_machine_cult':37,'civic_agribusiness':22,
                            'civic_starvation_fearing':18,'civic_machine_crafters':10,
                            'civic_ethical_hedonism':10},
        'has_civic': {'civic_living_hosts':9,'civic_ethical_hedonism':1},
        'has_origin': {'origin_shroud_pact':24,'origin_natural_hunters':12,
                       'origin_amoeba':10,'origin_iron_despot':2},
        'has_ai_personality': {'vb_keepers_of_peace':38,'decadent_technocracy':10,
                               'egalitarian_imperialists':2,'vb_sneering_technocrats':2},
        'has_modifier': {'prepared_for_the_end':3},
        'has_technology': {'tech_selected_lineages_machine':2,'tech_capacity_boosters_machine':2},
        'has_policy_flag': {'eco_policy_environmental_exploitation':4,
                            'eco_policy_environmental_selfregulation':4,
                            'eco_policy_environmental_deregulation':3,'eco_environmental_policy_default':2,
                            'no_union_rights':2,'orbital_bombardment_redtoxin':2,
                            'leader_enhancement_selected_lineages_machine':2,
                            'leader_enhancement_capacity_boosters_machine':2},
    }
    # The EED acceptance/revocation events use matching local state in
    # prepare_eed80. No numeric modifier is granted by either script.
    for target,count in [('clouds',8),('drones',1)]:
        source,n = re.subn(r'\bhas_modifier = pacified_'+target+r'\b',
                           'has_country_flag = sh80_pacified_'+target,source)
        need(n==count,'Review EED pacification: '+target)
    for check,values in missing.items():
        for key,count in values.items():
            source,n = re.subn(r'\b'+check+' = '+key+r'\b','always = no',source)
            need(n==count, 'Review EED optional condition '+key)
    return source


def prepare(game, workshop=None):
    meta = json.loads(read(game,'launcher-settings.json'))
    need(meta.get('gameId')=='stellaris' and meta.get('rawVersion')=='v4.6.2'
         and '(9281)' in meta.get('version',''),'Expected Stellaris 4.6.2 (9281)')
    public = read(PUBLIC,'common/scripted_triggers/sihai_council79.txt')
    events = read(PUBLIC,'events/sihai_council79.txt')
    hooks = read(PUBLIC,'common/on_actions/sihai_council79.txt')
    vanilla_hooks = read(game,'common/on_actions/00_on_actions.txt')
    eed=None
    if workshop is not None:
        subscription(workshop,'2994821528','4.6.*','v4.6.*')
        eed=subscription(workshop,'2574175110','4.6','v4.6.*')
        need(all(not (eed/p).exists() for p in (TREATY,WAR)), 'EED overrides more federation laws')
    cats = read(eed or game,'common/resolution_categories/00_resolution_categories.txt')
    for hook in ('on_resolution_passed','on_resolution_failed'):
        block(vanilla_hooks,hook)
        block(hooks,hook)
    for sector, suffix in zip(SECTORS,CATEGORIES):
        category='resolution_category_sanctions_'+suffix
        need(category in public, 'Missing category in observation')
        for tier in range(1,4):
            for repeal in ('','repeal_'):
                name=f'resolution_sanctions_{sector}_{repeal}{tier}'
                need('"'+name+'"' in block(cats,category),'Review changed category: '+name)
    paths = {}
    for path,entries in policies().items():
        source = read(game,path,SIZES[path])
        if eed and path in (STOCK,FLEET):
            source=read(eed,path,513151 if path==STOCK else 46183)
            if path==STOCK:
                source=eed_resolution_filters(source)
        paths[path] = insert(source,entries,'factor' if path==STOCK else 'add')
    if eed:
        for leaf,size,condition,count in [
                ('04_resolutions_machine_age',5604,'has_modifier = prepared_for_the_end',1),
                ('04_resolutions_grand_archive',15226,'has_modifier = pacified_cutholoids',2),
                ('diplo_resolutions',194015,'has_civic = civic_living_hosts',6)]:
            filename='common/resolutions/'+leaf+'.txt'
            source=read(eed,filename,size)
            need(masked(source).count(condition)==count and source.count(condition)==count,
                 'Review optional resolution prerequisites: '+leaf)
            paths[filename]=source.replace(condition,'always = no')
        paths.update(sanctions(eed))
    definitions=set(re.findall(r'(?m)^(sh79_\w+)\s*=\s*\{',masked(public)))
    references=set(re.findall(r'\b(sh79_\w+)\s*=\s*(?:yes|no)\b',
                              masked('\n'.join([public,events,*paths.values()]))))
    need(definitions==references,'Unexpected public trigger names: '+str(definitions^references))
    return paths


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('game',type=Path)
    parser.add_argument('--out',type=Path)
    parser.add_argument('--workshop',type=Path,help='Use EED + Expanded Mods Base input from workshop/content/281990')
    args=parser.parse_args()
    game=args.game.resolve(strict=True)
    workshop=args.workshop.resolve(strict=True) if args.workshop else None
    files=prepare(game,workshop)
    print('Profile:', 'EED + Base with merged sanctions' if workshop else 'Stock 4.6.2')
    print('Checked AI-weight insertions in 26 resolutions and 21 federation laws.')
    if not args.out:
        return
    dest=args.out.parent.resolve(strict=True)/args.out.name
    need(args.out.name not in ('','.','..') and not dest.is_symlink() and not dest.exists()
         and not any(dest.is_relative_to(p) for p in (game,ROOT,workshop) if p),'Need new private output directory')
    version,=re.findall(r'(?m)^version="([0-9.]+)"',read(PUBLIC,'descriptor.mod'))
    deps=[re.findall(r'(?m)^name="([^"]+)"',read(root,'descriptor.mod'))[0]
          for root in [ROOT/'mod/sihai',PUBLIC]]
    if workshop:
        deps[:0]=['Expanded Mods Base','Expanded Espionage and Diplomacy']
    label='EED' if workshop else 'stock'
    desc=(f'name="Sihai political weights (private {label})"\n'
          f'version="{version}"\nsupported_version="4.6.2"\n'
          'dependencies={\n'+''.join(f'    "{name}"\n' for name in deps)+'}\n')
    dest.mkdir()
    pkg=dest/'mod/sihai_political46'
    for path,s in files.items():
        f=pkg/path
        f.parent.mkdir(parents=True,exist_ok=True)
        with f.open('x',encoding='utf-8',newline='\n') as output:
            output.write(s)
        need(read(pkg,path)==s,'Readback failed: '+path)
    (pkg/'descriptor.mod').write_text(desc,encoding='utf-8')
    (pkg.parent/'sihai_political46.mod').write_text(desc+'path="mod/sihai_political46"\n',encoding='utf-8')
    print('Private files only. Never redistribute. No installation or game test.')


if __name__=='__main__':
    main()
