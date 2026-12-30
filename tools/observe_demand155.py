"""Only for the isolated campaign. Mark reads at the engine's own call sites.

Neither a budget read nor an AI ship-data read proves an order. The same
modifier may be evaluated repeatedly or during a preview. The event that
samples a minimum must never execute the reader attached to ai_ship_data.
"""
from collections import Counter
import re

from prepare_dpe46 import block, compact, need, read
from prepare_hull138 import SOURCES, CAPITAL, EXTRA, HULLS, MOBILIZE, _modifier, mobilize_modifier
from prepare_stellar90 import intel_factors, patrol_factor


def witness(label, windows, *, prefix='SIHAI155'):
    # The OR is true whether or not the debug trigger returns true. The
    # time gate is evaluated first. No extra event, effect or flag writer.
    guards = ' '.join('timed_flag_days_left = { flag = %s value > %d }' %
                      (flag, life-32) for flag,life in windows)
    # Script values parse square brackets as macro syntax, even in log strings.
    # Count those evaluations without assigning them to an invented country.
    scope = ' source=ship_minimum' if label.startswith('min_') else ' country=[This.GetName]'
    return (' OR = { NOR = { '+guards+' } log = "'+prefix+' READ '+label+
            scope+'" always = yes }')


def observed(source, addition):
    end=source.rindex('}')
    return source[:end]+addition+' '+source[end:]


def insert(text, marker, label, windows, *, prefix='SIHAI155'):
    need(text.count(marker)==1, 'Review naval read site '+label)
    return text.replace(marker,observed(marker,witness(label,windows,prefix=prefix)),1)


MOBILIZE_WINDOWS = (('sh166_push',180), ('sh_w30_ship',150), ('sh_arm43_ready',120),
                    ('sh_mask80_orders',180), ('sh_mask121_response',1800), ('sh_front41_build',150))


def mobilize_sites(mod):
    # Older observer inputs have none of the extra hull providers.
    present = {leaf for leaf in EXTRA if (mod/'common/ship_sizes'/leaf).is_file()}
    need(not present or present == EXTRA.keys(), 'Incomplete mobilization hull files')
    return bool(present)


def _has_early_floor(start):
    return any(f'SIHAI COLLECTION 1.1.0 RC{rc}"' in start for rc in range(35, 44))


def reserve_sites(mod):
    # Six predicates across seven rows. Food has two additive ship budgets.
    start = (mod/'events/sihai_start.txt').read_text(encoding='utf-8-sig')
    if not any(f'SIHAI COLLECTION 1.1.0 RC{rc}"' in start for rc in range(28, 44)):
        return {}
    from prepare_reserve166 import INPUTS, reserve_targets, push_weight
    current = _has_early_floor(start)
    targets = {'alloy': 150, 'food': 225, 'mineral': 225}
    if any(f'SIHAI COLLECTION 1.1.0 RC{rc}"' in start for rc in range(29, 44)):
        core = (mod/'common/scripted_triggers/sihai_reserve166.txt').read_text(encoding='utf-8-sig')
        if 'has_country_flag=sh166_deadline' in ''.join(block(core, 'sh166_save_live').split()):
            targets = reserve_targets(core)
    sites = {
        leaf: {
            'save': ('modifier = { add = '+str(targets[material])+' sh166_'+material+'_save = yes }',390),
            'push': (push_weight(material) if current else
                     'modifier = { factor = 1.45 sh166_'+material+'_push = yes }',180),
        }
        for leaf,_,material,_,_ in INPUTS
    }
    sites['stellarai_strategy_budgets'] = {'push': sites['00_food_budget']['push']}
    return sites


def retry_sites(mod, reserve):
    # Older observers have the SAVE and PUSH rows without a retry weight.
    if not reserve:
        return {}
    from prepare_reserve166 import INPUTS, retry_modifier
    sites = {}
    for leaf, good, navy, _, _ in INPUTS:
        text = (mod/'common/ai_budget'/(leaf+'.txt')).read_text(encoding='utf-8-sig')
        if 'sh197_retry_' in text:
            sites[leaf] = (good, retry_modifier(navy), (('sh197_retry_'+navy, 180),))
    events = (mod/'events/sihai_reserve166.txt').read_text(encoding='utf-8-sig')
    expected = len(INPUTS) if 'sh197_start = yes' in events else 0
    need(len(sites) == expected, 'Reserve retry events and budgets disagree')
    return sites


def front_sites(mod, reserve):
    """Older observers and the extra readiness-only food row have no wartime bid."""
    if not reserve:
        return {}
    from prepare_reserve166 import FRONT_BUDGETS, front_modifier
    campaign = (mod/'common/scripted_triggers/sihai_campaign.txt').read_text(encoding='utf-8-sig')
    if 'sh150_muster_yard = yes' not in block(campaign, 'sh_front41_review'):
        return {}
    return {leaf: (label, key, front_modifier(navy), (('sh_front41_build', 150),))
            for leaf, label, key, navy in FRONT_BUDGETS}


def front_decision(mod):
    """Snapshot only Stellar's response at selection, not an engine budget read."""
    from prepare_reserve166 import FRONT_LIMITS
    path = mod/'common/scripted_effects/sihai_campaign.txt'
    mark = r'log = "SIHAI FRONT ship priority \\[Root.GetName]"'
    text = path.read_text(encoding='utf-8-sig')
    need(not path.is_symlink() and path.stat().st_nlink == 1 and
         block(text, 'sh_front41_choose').count(mark) == text.count(mark) == 1
         and 'SIHAI208 FRONT ' not in text, 'Review original front decision')
    def note(reason):
        return 'log = "SIHAI208 FRONT '+reason+r' country=\\[Root.GetName]"'
    cases = ['if = { limit = { NOT = { '+rule+' } } '+note(key)+' }'
             for key, rule in FRONT_LIMITS]
    trace = '\n            else_'.join(cases)+'\n            else = { '+note('open')+' }'
    path.write_text(text.replace(mark, mark+'\n            '+trace, 1), encoding='utf-8')


def front_blockers(mod):
    """Explain failed hearings using the actual conditions, with no extra vote."""
    from observe_reserve166 import _terms
    from prepare_eed80 import event_spans
    from prepare_reserve166 import FRONT_LIMITS, ROUTE, front_route
    path = mod/'events/sihai_campaign.txt'
    text = read(mod, 'events/sihai_campaign.txt')
    if 'sihaiwater.20901' not in text:
        return
    rules = read(mod, 'common/scripted_triggers/sihai_campaign.txt')
    need(path.stat().st_nlink == 1 and 'SIHAI209 BLOCK ' not in text and
         compact(block(read(mod, ROUTE), 'sh_front209_route')) == compact(front_route()),
         'Review installed wartime conditions')
    # Each top-level clause must have exactly one label. Read the amounts,
    # thresholds and logical groups from the assembled campaign itself.
    labels = {
        'OR={has_country_flag=sh_ground_alert': 'interest', 'sh_front39_limit=': 'exhaustion',
        'sh_mode30_war=': 'mode', 'OR={NOT={has_country_flag=sh_stage48_recover': 'recovery',
        'sh_028_active=': 'inactive', 'is_nomadic=': 'nomadic', 'is_at_war=': 'war',
        'is_difficulty>': 'difficulty', 'used_naval_capacity_percent<': 'capacity',
        'resource_income_compare={resource=energy': 'energy_income',
        'has_resource={type=energy': 'energy_stock', 'sh_exhausted=': 'fatigue',
        'sh_rationing=': 'rationing', 'OR={AND={has_country_flag=sh_ground_alert': 'runway',
        'NOR={has_country_flag=sh_reset': 'reserve', 'OR={sh166_alloy=': 'alloys',
        'OR={sh166_food=': 'food', 'OR={sh166_needs_minerals=': 'minerals',
        'sh_front41_live=': 'front', 'sh150_muster_yard=': 'yard', 'sh_free=': 'busy',
        'NOT={has_country_flag=sh_strategy_rest': 'cooldown',
        'NOT={has_country_flag=sh_front41_delivered': 'delivered',
        'OR={has_country_flag=sh_front41_loss': 'need',
    }
    terms = _terms(block(rules, 'sh_front41_review'))
    need(terms.count('sh_front41_funded = yes') == 1, 'Review war funding source')
    failures = []
    for term in [s for s in terms if s != 'sh_front41_funded = yes'] + _terms(block(rules, 'sh_front41_funded')):
        keys = [k for k in labels if compact(term).startswith(k)]
        need(len(keys) == 1, 'Unclassified war funding rule '+term)
        failures.append((labels.pop(keys[0]), term))
    need(not labels, 'Missing war funding rules '+str(labels))
    condition = 'sh_front41_review = yes sh_front209_route = yes'
    [(a,b)] = [(a,b) for key,_,a,b in event_spans(text) if key == 'sihaiwater.488']
    body = text[a:b]
    need(body.count(condition) == 1 and body.count('immediate = {') == 1,
         'Review wartime hearing')
    trace = ['if = { limit = { NAND = { '+condition+' } }',
             '    if = { limit = { has_country_flag = sh_front41_retry } '
             'log = "SIHAI209 BLOCK revisit country=[Root.GetName]" }',
             '    else = { log = "SIHAI209 BLOCK initial country=[Root.GetName]" }']
    for reason, predicate in failures + list(FRONT_LIMITS):
        trace.append('    if = { limit = { NOT = { '+predicate+' } } '
                     'log = "SIHAI209 BLOCK reason_'+reason+' country=[Root.GetName]" }')
    trace.append('}')
    body = body.replace('immediate = {', 'immediate = {\n        '+'\n        '.join(trace), 1)
    path.write_text(text[:a]+body+text[b:], encoding='utf-8')


def expansion_sites(text, life):
    """Observe only the last veto of each otherwise applicable discount."""
    from prepare_reserve166 import ALARM_EXEMPT
    from prepare_stellar90 import expansion_discounts
    weight = block(block(text, 'alloys_expenditure_ships'), 'weight')
    gate = 'sh166_alloy_push = no'
    # Five ordinary intel modifiers also use this gate. Never instrument
    # those, or introduce an exemption into an older player profile.
    if weight.count(gate) <= 5:
        return {}
    variants = (('ordinary',''), ('machine','machine_'), ('militant','militant_'))
    discounts = [block(weight, r'modifier(?=\s*=\s*\{\s*factor\s*=\s*'
                       r'@stellarai_expansion_'+variant+r'ship_factor\b)')
                 for _,variant in variants]
    sites = {}
    for (label,_), site in zip(variants, discounts):
        # The first OR branch preserves the original discount. Only a live
        # PUSH reaches the second branch. It stays false for either log result.
        probe = ('OR = { '+gate+' AND = { timed_flag_days_left = { flag = sh166_push value > '
                 +str(life-32)+' } log = "SIHAI199 EXEMPT '+label+' country=[This.GetName]" always = no } }')
        original = site.replace(probe, gate)
        need(original.count(gate) == 1 and compact(original.split(gate)[1]) == '}',
             'Review final expansion exemption '+label)
        sites[original] = original.replace(gate, probe)
    rebuild = 'sh219_rebuild = no'
    if 'sh219_rebuild' in weight:
        need(all(site.count(rebuild) == 1 and site.index(rebuild) < site.index(gate)
                 for site in sites), 'Review the fleet rebuilding exemption')
    # Keep the bilateral alarm ahead of the PUSH witness. An exemption
    # caused by a local alarm must never be attributed to mobilization.
    if 'sh128_alarm' in weight:
        need(all(site.count(ALARM_EXEMPT) == 1 and site.index(rebuild) <
                 site.index(ALARM_EXEMPT) < site.index(gate) for site in sites),
             'Review the bilateral alarm exemption')
    clean = '\n'.join(site.replace(gate, '').replace(rebuild, '').replace(ALARM_EXEMPT, '')
                      for site in sites)
    need(list(expansion_discounts(clean, with_muster=True)) == [label for label,_ in variants],
         'Review expansion conditions before the mobilization exemption')
    return sites


def post_sites(mod):
    from prepare_reserve166 import POST_FACTORS, post_modifier
    if 'SIHAI COLLECTION 1.1.0 RC43"' not in read(mod,'events/sihai_start.txt'):
        return {}
    # Distinguish a visit during the preference window from actually
    # satisfying the weight. Both witnesses are confined to this row.
    replacements = {}
    for stance in POST_FACTORS:
        marker = post_modifier(stance)
        fields = ' '.join('[This.sh_trace44_'+c+']' for c in 'abcd')
        live = 'has_country_flag = sh230_'+stance
        need(marker.count(live)==1, 'Review the expansion window before instrumenting it')
        def trace(event):
            return ' OR = { log = "SIHAI230 '+event+' '+stance+' '+fields+' / [This.GetName]" always = yes }'
        replacements[marker] = observed(marker.replace(live,live+trace('VISIT'),1),trace('READ'))
    return replacements


def colony_sites(mod):
    from prepare_reserve166 import COLONY_MODIFIER, COLONY_FOLLOW
    if 'SIHAI COLLECTION 1.1.0 RC43"' not in read(mod,'events/sihai_start.txt'):
        return {}
    # Country-scoped budget, never infer that the engine has chosen a world.
    # These are log-only conditions with the same truth value in both arms.
    live = 'has_country_flag = sh_settle_colony'
    need(COLONY_MODIFIER.count(live) == 1, 'Review the live colony priority')
    visit = ' OR = { log = "SIHAI239 VISIT [This.GetName]" always = yes }'
    ready = ' OR = { log = "SIHAI239 READ [This.GetName]" always = yes }'
    sites = {COLONY_MODIFIER: observed(COLONY_MODIFIER.replace(live,live+visit),ready)}
    if 'sh262_colony_follow =' in read(mod,'common/scripted_triggers/sihai_settlement.txt'):
        # A native budget read is not a domestic vote or a particular planet.
        sites[COLONY_FOLLOW] = observed(COLONY_FOLLOW,' OR = { log = "SIHAI262 READ [This.GetName]" always = yes }')
    return sites


def check_sites(mod):
    from prepare_reserve166 import POST_ROW, COLONY_ROW
    posts = post_sites(mod)
    colonies = colony_sites(mod)
    if colonies:
        row = block(read(mod,'common/ai_budget/01_alloys_budget.txt'),COLONY_ROW)
        need(all(block(row,'weight').count(probe)==1 for probe in colonies.values()),
             'Missing or misplaced ordinary colony reader')
    if posts:
        starbases = block(read(mod,'common/ai_budget/01_alloys_budget.txt'),POST_ROW)
        need(all(block(starbases,'weight').count(probe)==1 for probe in posts.values()),
             'Missing or misplaced expansion budget reader')
    reserve=reserve_sites(mod)
    retries=retry_sites(mod, reserve)
    fronts=front_sites(mod, reserve)
    retry_reads=0
    reserve_reads=0
    floor_reads=0
    exemptions=0
    expected={'share_'+name for _,hulls in SOURCES.values() for name in hulls}
    if mobilize_sites(mod):
        expected.update('share_mobilize_'+name for name in MOBILIZE)
    expected.update('front_'+item[0] for item in fronts.values())
    expected.update('min_'+name for name in ('colonizer',*(item[0] for item in CAPITAL.values())))
    for tag,materials in (('commit','alloys minerals food'),('intel','alloys minerals food food_base'),
                          ('patrol','alloys minerals food food_base'),('ports','alloys'),
                          ('refit','alloys food food_base')):
        expected.update(tag+'_'+item for item in materials.split())
    seen=Counter()
    refs=Counter()
    for path in mod.rglob('*.txt'):
        raw=path.read_bytes()
        for tag in (b'SIHAI239 READ ', b'SIHAI239 VISIT ', b'SIHAI262 READ '):
            markers = sum(tag.decode() in probe for probe in colonies.values())
            need(raw.count(tag) == (markers if path == mod/'common/ai_budget/01_alloys_budget.txt' else 0),
                 'Settlement evidence belongs only to the colony budget')
        need(raw.count(b'SIHAI230 READ ') == (len(posts) if path == mod/'common/ai_budget/01_alloys_budget.txt' else 0),
             'Expansion evidence belongs only to the starbase expansion row')
        if b'SIHAI223 READ ' in raw:
            from prepare_reserve166 import EARLY_FLOOR, NORMAL_FLOOR
            need(path == mod/'common/ai_budget/01_alloys_budget.txt' and raw.count(b'SIHAI223 READ ')==1,
                 'Only alloy ship minimum may report the early reserve')
            ship = block(raw.decode('utf-8-sig'),'alloys_expenditure_ships')
            minimum = block(ship,'desired_min')
            read_floor = observed(EARLY_FLOOR,witness('floor',(('sh166_push',180),),prefix='SIHAI223'))
            need(minimum.count(read_floor)==1 and minimum.count(NORMAL_FLOOR)==1,
                 'Review complementary alloy ship minima')
            floor_reads+=1
        if reserve and path == mod/'common/ai_budget/01_alloys_budget.txt':
            text = raw.decode('utf-8-sig')
            sites = expansion_sites(text, reserve[path.stem]['push'][1])
            need(text.count('SIHAI199 EXEMPT ') == len(sites) and
                 all(text.count(probe) == 1 for probe in sites.values()),
                 'Missing or misplaced alloy expansion evidence')
            exemptions = len(sites)
        else:
            need(b'SIHAI199 EXEMPT ' not in raw, 'Unexpected expansion evidence '+str(path))
        if b'SIHAI197 READ ' in raw:
            need(path.parent == mod/'common/ai_budget' and path.stem in retries
                 and raw.count(b'SIHAI197 READ ')==1, 'Misplaced reserve retry evidence')
            good, marker, windows = retries[path.stem]
            buffer = block(raw.decode('utf-8-sig'), good+'_expenditure_buffer')
            probe = witness(good, windows, prefix='SIHAI197')
            need(block(buffer, 'weight').count(observed(marker, probe)) == 1,
                 'Review reserve retry weight and read gate '+good)
            retry_reads += 1
        if b'SIHAI166 READ ' in raw:
            need(path.parent == mod/'common/ai_budget' and path.stem in reserve
                 and raw.count(b'SIHAI166 READ ')==len(reserve[path.stem]), 'Misplaced budget evidence')
            for stage,(marker,life) in reserve[path.stem].items():
                probe=witness(stage,(('sh166_'+stage,life),),prefix='SIHAI166')
                need(raw.count(observed(marker,probe).encode())==1, 'Review budget read gate '+stage)
                reserve_reads+=1
        if b'SIHAI155 READ ' not in raw and b'sh155_read_' not in raw:
            continue
        text=raw.decode('utf-8-sig')
        section=path.parent.name
        if 'SIHAI155 READ front_' in text:
            need(path.parent == mod/'common/ai_budget' and path.stem in fronts,
                 'Misplaced wartime fleet observation')
            good, key, marker, windows = fronts[path.stem]
            ships = block(text, key)
            need(block(ships, 'weight').count(observed(marker, witness('front_'+good, windows))) == 1,
                 'Read the existing wartime ship weight only for '+good)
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
    need(reserve_reads==sum(map(len,reserve.values())),'Missing reserve or mobilization budget read sites')
    need(retry_reads==len(retries), 'Missing reserve retry budget read sites')
    current = 'SIHAI199 OBS ready' in (mod/'events/sihai_start.txt').read_text(encoding='utf-8-sig')
    need(exemptions == (3 if current else 0), 'Review mobilization observer and expansion discounts together')
    need(floor_reads == int(_has_early_floor(read(mod,'events/sihai_start.txt'))),
         'Check the early alloy budget read site')
    return len(expected)+reserve_reads+retry_reads+exemptions+floor_reads


def deployment_read(text, navy, material, condition):
    # Only in the observer, at the actual 1.10 disadvantage premium. Once
    # every other test passes, ask whether the old predicate alone would
    # have paid. The diagnostic arm must stay false even if log returns yes.
    marker = intel_factors(navy,condition)[-1][:-1]+'sh166_'+navy+'_push = no }'
    gate = 'sh128_weaker = yes '
    need(text.count(marker)==1 and marker.count(gate)==1, 'Review fleet deployment premium '+material)
    trace = ('OR = { sh128_weaker = yes AND = { any_neighbor_country = { sh128_pair = yes '
             'prev = { relative_power = { who = prev category = fleet value < equivalent } } } '
             'log = "SIHAI289 READ '+material+' country=[This.GetName]" always = no } } }')
    return text.replace(marker,marker.replace(gate,'')[:-1]+trace,1)


def instrument(mod):
    common=mod/'common'
    deployment = 'sh289_tied = no' in (common/'scripted_triggers/sihai_mask80_route.txt').read_text(encoding='utf-8-sig')
    reserve=reserve_sites(mod)
    retries=retry_sites(mod, reserve)
    fronts=front_sites(mod, reserve)
    refit=(('sh_refit28_build',90),)
    if fronts:
        front_blockers(mod)
        front_decision(mod)
        for leaf, (label, _, marker, windows) in fronts.items():
            path = common/'ai_budget'/(leaf+'.txt')
            need(not path.is_symlink() and path.stat().st_nlink == 1,
                 'Review isolated wartime budget '+leaf)
            text = path.read_text(encoding='utf-8')
            path.write_text(insert(text,marker,'front_'+label,windows),encoding='utf-8')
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
        if material == 'alloys' and leaf in reserve:
            for marker,probe in {**post_sites(mod), **colony_sites(mod)}.items():
                need(text.count(marker)==1, 'Review expansion bias')
                text=text.replace(marker,probe,1)
            from prepare_reserve166 import EARLY_FLOOR
            if EARLY_FLOOR in text:
                text=insert(text,EARLY_FLOOR,'floor',(('sh166_push',180),),prefix='SIHAI223')
            for original, probe in expansion_sites(text, reserve[leaf]['push'][1]).items():
                text = text.replace(original, probe, 1)
        for stage,(marker,life) in reserve.get(leaf,{}).items():
            text=insert(text,marker,stage,(('sh166_'+stage,life),),prefix='SIHAI166')
        if leaf in retries:
            good, marker, windows = retries[leaf]
            text=insert(text,marker,good,windows,prefix='SIHAI197')
        base='stellarai_war_fleet_push = no stellarai_fleet_readiness_focus = no'
        condition='' if navy else 'has_country_flag = sh_any_assessment '+base+' '
        marker=intel_factors(navy or 'food',condition)[0]
        if reserve:
            marker=marker[:-1]+'sh166_'+(navy or 'food')+'_push = no }'
        text=insert(text,marker,'intel_'+material,intel)
        if deployment:
            text=deployment_read(text,navy or 'food',material,condition)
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
    mobilize = mobilize_sites(mod)
    providers = HULLS if mobilize else SOURCES
    for leaf,(_,hulls) in providers.items():
        path=common/'ship_sizes'/leaf
        text=path.read_text(encoding='utf-8')
        for name in hulls:
            if leaf in SOURCES:
                text=insert(text,_modifier(name),'share_'+name,refit)
            if mobilize and name in MOBILIZE:
                # Two fauna families have identical eligibility, so insert
                # at the named ship-size site only, never file-wide.
                hull = block(text, name)
                probe = insert(hull, mobilize_modifier(name),'share_mobilize_'+name,MOBILIZE_WINDOWS)
                text = text.replace(hull,probe,1)
        absolute=[]
        if leaf in CAPITAL:
            titan=CAPITAL[leaf][0]
            absolute.append((titan,'sh154_'+titan,'sihai_capital154',refit))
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
