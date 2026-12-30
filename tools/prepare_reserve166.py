"""Adjust only the private collection's existing ship and buffer entries.

Run on the freshly generated profile after verifying the base food and hull
edits. 4.6.2 common/ai_budget/00_README.txt describes desired_min as a target
and weight as a relative share. Neither is an order or a payment.
"""
import re
from prepare_dpe46 import block, compact, need
from prepare_stellar90 import EXPANSION_OPPORTUNITY, expansion_discounts, intel_factors


# Resource, Stellar predicate prefix, native buffer state and weight.
INPUTS = (
    ('01_alloys_budget', 'alloys', 'alloy', 'no', '0.0'),
    ('00_food_budget', 'food', 'food', 'yes', '0.3'),
    ('00_minerals_budget', 'minerals', 'mineral', 'yes', '0.05'),
)
ROUTE = 'common/scripted_triggers/sihai_mask80_route.txt'
BASELINE = '@stellarai_baseline_fleet_target'
# Keep the live mandate at its original trigger depth. Generate both
# complements from one predicate instead of adding a scripted trigger.
EARLY_GATE = ('has_country_flag = sh166_push years_passed < 33 '
              'stellarai_hull_era_navy = no sh166_alloy_push = yes')
EARLY_FLOOR = 'modifier = { factor = 33 '+EARLY_GATE+' }'
NORMAL_FLOOR = 'modifier = { factor = trigger:years_passed NAND = { '+EARLY_GATE+' } }'

# The expansion row has its own native potential. No extra pool and no
# replacement of installation, fleet or frontier defence budgets.
POST_ROW = 'alloys_expenditure_starbases_expand'
POST_FACTORS = {'advance': '1.25', 'caution': '0.8'}
COLONY_ROW = 'alloys_expenditure_colonies_expand'
# Gate the existing ordinary Stellar row, never the infernal row or the
# desired minimum/maximum. A prior vote and a native plan can never stack.
COLONY_COMMON = (
    'has_country_flag = sh_settle_check_posts '
    'has_global_flag = sh_runtime40_ready is_ai = yes is_same_value = root '
    'has_country_flag = sh_stellar79 is_at_war = no country_uses_bio_ships = no '
    'NOR = { has_country_flag = sh166_push has_country_flag = sh166_save '
    'has_country_flag = sh_military_call has_country_flag = sh_defend '
    'has_country_flag = sh_settle_consolidate has_country_flag = sh230_advance } '
    'stellarai_managed_empire = yes stellarai_war_fleet_push = no '
    'stellarai_energy_critical = no stellarai_economic_crisis = no ')
COLONY_MODIFIER = (
    'modifier = { factor = 1.2 has_country_flag = sh_settle_funding '
    'has_country_flag = sh_settle_colony '+COLONY_COMMON+
    'sh_bid33_sh_settle_colony_alloys = yes sh239_funded = yes }')
COLONY_FOLLOW = (
    'modifier = { factor = 1.1 NOT = { has_country_flag = sh_settle_funding } '+
    COLONY_COMMON+'sh262_colony_follow = yes }')


def _colony(entry):
    weight = block(entry, 'weight')
    need(compact(entry).startswith(COLONY_ROW+'={resource=alloystype=expenditurecategory=colonies')
         and 'ai_colonize_plans>0' in compact(block(entry,'potential'))
         and compact(weight) == (
             'weight={weight=0.5'
             'modifier={factor=@stellarai_opening_colony_factorstellarai_opening_colonization_push=yes}'
             'modifier={factor=@stellarai_colony_budget_factorstellarai_colonization_push=yes'
             'NOT={stellarai_opening_colonization_push=yes}}'
             'modifier={factor=@stellarai_war_colony_budget_factorstellarai_war_fleet_push=yes}}')
         and 'sh239_' not in entry, 'Review ordinary settlement weight and eligible plans')
    return entry.replace(weight, weight[:-1].rstrip()+'\n\t\t'+COLONY_MODIFIER+'\n\t\t'+COLONY_FOLLOW+'\n\t}',1)


def post_modifier(stance):
    return ('modifier = { factor = '+POST_FACTORS[stance]+' has_country_flag = sh230_'+stance+
            ' has_global_flag = sh_runtime40_ready is_ai = yes is_same_value = root '
            'has_country_flag = sh_stellar79 stellarai_managed_empire = yes '
            'is_at_war = no country_uses_bio_ships = no '
            'has_country_flag = sh_site63_guide_post has_country_flag = sh_aim31_edge '
            'has_country_flag = sh_chart28_lead has_country_flag = sh_chart28_route '
            'has_country_flag = sh_mode30_valid check_variable = { which = sh_mode30 value = 0 } '
            'NOR = { has_country_flag = sh166_push has_country_flag = sh166_save '
            'has_country_flag = sh_military_call has_country_flag = sh_defend '
            'has_country_flag = sh_course48_stalled has_country_flag = sh_stage48_recover } '
            'sh232_ready = yes stellarai_energy_critical = no stellarai_economic_crisis = no }')


def _post(entry):
    weight = block(entry, 'weight')
    need(compact(entry).startswith(POST_ROW+'={resource=alloystype=expenditurecategory=starbases')
         and 'has_ai_expansion_plan=yes' in compact(block(entry, 'potential'))
         and compact(weight) == 'weight={weight=0.2modifier={factor=0.5country_uses_bio_ships=yes}}'
         and compact(block(entry, 'desired_min')) == 'desired_min={base=150}',
         'Review the existing expansion row and station minimum')
    additions = ''.join('\n\t\t'+post_modifier(key) for key in POST_FACTORS)
    return entry.replace(weight, weight[:-1].rstrip()+additions+'\n\t}', 1)


def push_weight(navy):
    # Stellar already prioritises peaceful rearmament on this row. Avoid
    # applying both multipliers to the same income allocation.
    guard = 'stellarai_fleet_readiness_focus = no ' if navy == 'alloy' else ''
    return 'modifier = { factor = 1.45 '+guard+'sh166_'+navy+'_push = yes }'


def _ship_minimum(entry):
    # 4.6.2 starts with 3 alloys per elapsed year. Replace ONLY the years
    # multiplier while the reserve is released. 33*3 fits the 350-250 margin.
    # Never multiply a late hull reserve, create a second row or grant stock.
    minimum = block(entry, 'desired_min')
    scale = block(minimum, r'modifier(?=\s*=\s*\{\s*factor\s*=)')
    plain = compact(minimum)
    need(plain.startswith('desired_min={base=0modifier={add=@ai_ship_budget_desired_min_per_year'
                          'country_uses_bio_ships=no}') and
         plain.count('add=') == 4 and plain.count('stellarai_hull_era_navy=yes') == 3 and
         compact(scale) == 'modifier={factor=trigger:years_passed}' and
         plain.endswith(compact(scale)+'}'), 'Review alloy ship minimum before release')
    revised = minimum.replace(scale, '\t\t'+NORMAL_FLOOR+'\n\t\t'+EARLY_FLOOR, 1)
    return entry.replace(minimum, revised, 1)


def reserve_targets(core):
    """Read the actual release criteria. The stock goal is not a resource grant."""
    rule = compact(block(core, 'sh166_ready'))
    targets = {}
    for _, resource, navy, _, _ in INPUTS:
        pattern = (r'AND=\{sh166_' + navy + r'=yeshas_resource=\{type=' +
                   resource + r'amount>=([1-9][0-9]*)\}\}')
        found = re.findall(pattern, rule)
        need(len(found) == 1, 'Review release rule for ' + resource)
        targets[navy] = int(found[0])
        rule = re.sub(pattern, '', rule)
    need(rule == 'sh166_ready={OR={}}', 'Review other release conditions')
    return targets


def channel_terms(navy=None, stage=None):
    """Both admission and actual budget reads must have a usable route."""
    yield 'ai', 'is_ai = yes'
    yield 'war', 'is_at_war = no'
    yield 'response', 'NOT = { has_country_flag = sh_mask121_response }'
    if navy is None:
        choices = ['AND = { sh166_'+key+' = yes stellarai_'+key+'_navy = yes }'
                   for _, _, key, _, _ in INPUTS]
        yield 'material', 'OR = { '+' '.join(choices)+' }'
    else:
        if navy == 'mineral' and stage == 'push':
            # Mixed fleets save food only. sh166_push_live already
            # verifies both incomes and both floors for either row.
            yield 'material', '''OR = {
        sh166_mineral = yes
        AND = {
            sh166_food = yes
            sh166_needs_minerals = yes
            stellarai_food_navy = yes
        }
    }'''
        else:
            yield 'primary', f'sh166_{navy} = yes'
        yield 'navy', f'stellarai_{navy}_navy = yes'
    if navy is None or navy == 'food':
        yield 'secondary', 'OR = { sh166_needs_minerals = no stellarai_mineral_navy = yes }'
    if stage == 'save':
        yield 'baseline', 'sh218_buffer_open = yes'
    yield 'managed', 'stellarai_managed_empire = yes'
    yield 'energy', 'stellarai_energy_critical = no'
    yield 'crisis', 'stellarai_economic_crisis = no'
    yield 'war_fleet', 'stellarai_war_fleet_push = no'
    yield 'alarm', 'sh128_alarm = no'


def _channel(navy=None, stage=None):
    return '\n    '.join(term for _, term in channel_terms(navy, stage))


def _rules(navy, stage):
    # The flag alone is never permission. Re-evaluate the mandate and the
    # applicable material when the AI reads its budget, including after a reload.
    # Existing reserves and emergency orders have priority over this plan.
    return f"""
sh166_{navy}_{stage} = {{
    has_country_flag = sh166_{stage}
    {_channel(navy, stage)}
    sh166_{stage}_live = yes
}}
"""


def retry_modifier(navy):
    # Keep the original budget predicate at its existing trigger depth.
    factor = {'alloy': '1.5', 'food': '1.15', 'mineral': '1.5'}[navy]
    return (f'modifier = {{ factor = {factor} has_country_flag = sh197_retry_{navy} '
            f'sh166_{navy}_save = yes sh166_ready = no }}')


def _buffer(entry, resource, navy, active, weight, amount):
    key = resource + '_expenditure_buffer'
    expected = (key+'={resource='+resource+'type=expenditurecategory=buffer'
                'potential={always='+active+'}weight={weight='+weight+'}}')
    need(compact(entry) == expected, 'Review stock buffer '+resource)
    # Keep food and mineral base weights and their uncapped ordinary savings.
    # The normally inactive alloy buffer has a cap only during this mandate.
    cap = ''
    if navy == 'alloy':
        # While rebuilding the baseline fleet, leave the previously disabled
        # alloy buffer off. Do not cancel the mandate, gate ordinary ships,
        # change the stock goal, or extend the original deadline.
        entry = entry.replace(block(entry, 'potential'),
                              '    potential = { sh166_alloy_save = yes }')
        weight = '0.05'
        cap = '    desired_max = { base = '+str(amount)+' }\n'
    entry = entry.replace(block(entry, 'weight'), f"""    weight = {{
        weight = {weight}
        {retry_modifier(navy)}
    }}""", 1)
    return entry[:-1] + f"""    desired_min = {{
        base = 0
        modifier = {{ add = {amount} sh166_{navy}_save = yes }}
    }}
""" + cap + '}'


# A fresh same-neighbour disadvantage plus a claim or invasion already
# selects Stellar's readiness and closes sh166_bid_open. Preserve exactly
# that weight in the expansion phase, without granting another multiplier.
ALARM_EXEMPT = (
    'NAND = { has_country_flag = sh_defend is_same_value = root '
    'stellarai_alloy_navy = yes stellarai_economic_crisis = no '
    'stellarai_energy_critical = no stellarai_machine_energy_emergency = no '
    'stellarai_machine_minerals_emergency = no sh128_alarm = yes }')


def _alloy_expansion(weight):
    # Leave ordinary colonial expansion alone. A confirmed fleet task
    # below baseline restores the normal ship weight, without a new bonus.
    for row in expansion_discounts(weight, with_muster=True).values():
        updated = row.replace(EXPANSION_OPPORTUNITY,
                              EXPANSION_OPPORTUNITY+'\n\t\t\tsh219_rebuild = no\n\t\t\t'
                              +ALARM_EXEMPT+'\n\t\t\tsh166_alloy_push = no')
        weight = weight.replace(row, updated, 1)
    return weight


FRONT_BUDGETS = (
    *((leaf, good, good+'_expenditure_ships', navy) for leaf, good, navy, _, _ in INPUTS),
    ('stellarai_wartime_food_budget', 'food_war', 'stellarai_wartime_food_ships', 'food'),
)
FRONT_LIMITS = (
    ('sync', 'has_country_flag = sh_stellar79'),
    ('unmanaged', 'stellarai_managed_empire = yes'),
    ('energy', 'stellarai_energy_critical = no'),
    ('economy', 'stellarai_economic_crisis = no'),
    ('no_push', 'stellarai_war_fleet_push = yes'),
)


def front_route():
    # Open only when the four billable entries are installed together.
    # The same admission applies to spending, approval and the day-145
    # review. A failed review cannot become a lesson about productivity.
    return 'sh_front209_route = {\n    '+'\n    '.join(rule for _, rule in FRONT_LIMITS)+'\n}'


def front_terms(navy):
    """One live war mandate for the ship allocation and the hull mix."""
    return ('has_country_flag = sh_front41_build '
            'has_global_flag = sh_runtime40_ready '
            'is_ai = yes is_same_value = root is_at_war = yes '
            'NOT = { has_country_flag = sh_front41_delivered } '
            f'stellarai_{navy}_navy = yes sh_front209_route = yes '
            'sh_front41_live = yes sh_front41_funded = yes sh150_muster_yard = yes')


def front_modifier(navy):
    """Scale the current Stellar war allocation once, never upkeep or upgrades."""
    # Below the 85% fleet floor Stellar ALWAYS requests a war push.
    # Requiring it to stop would make the front bid unreachable. Its
    # routine readiness boost already excludes war push. Both active food
    # rows share this bid: 1.25*(base + wartime), not two multipliers.
    return 'modifier = { factor = 1.25 '+front_terms(navy)+' }'


def _wartime_food(entry):
    need(compact(entry) == 'stellarai_wartime_food_ships={resource=foodtype=expenditurecategory=ships'
         'potential={stellarai_war_fleet_push=yesOR={country_uses_bio_ships=yesuses_fauna_ship_sizes=yes}}'
         'weight={weight=@stellarai_war_food_ship_budget_weight}}',
         'Review additive wartime food spending before scaling the ship category')
    weight = block(entry, 'weight')
    return entry.replace(weight, weight[:-1].rstrip()+'\n        '+front_modifier('food')+'\n    }', 1)


def _ships(entry, navy, routine=False):
    # Food has an additional Stellar readiness budget. Its normal intelligence
    # multipliers and those of the base budget are complementary. Scale both
    # additive rows once: 1.45*(base+routine). Scaling only the smaller base
    # while removing the routine bonus can reduce the aggregate ship weight.
    weight = block(entry, 'weight')
    if navy in ('alloy', 'mineral'):
        need(compact(weight).count('modifier={factor=@stellarai_war_ship_budget_factor'
                                   'stellarai_war_fleet_push=yes}') == 1,
             'Review Stellar war allocation for '+navy)
    need('type=expenditurecategory=ships' in compact(entry)
         and weight.count('sh128_ship_bias = yes') == 5,
         'Review ship spending for '+navy)
    guard = ('has_country_flag = sh_any_assessment stellarai_war_fleet_push = no '
             'stellarai_fleet_readiness_focus = no ') if navy == 'food' and not routine else ''
    revised = _alloy_expansion(weight) if navy == 'alloy' else weight
    for marker in intel_factors(navy, guard):
        need(revised.count(marker) == 1, 'Review ordinary intelligence share '+navy)
        revised = revised.replace(marker, marker[:-1]+'sh166_'+navy+'_push = no }', 1)
    front = '' if routine else '    '+front_modifier(navy)+'\n'
    if navy == 'alloy':
        need(compact(weight).count('modifier={factor=@stellarai_readiness_ship_factor'
                                   'NOT={stellarai_war_fleet_push=yes}stellarai_fleet_readiness_focus=yes}') == 1,
             'Review the upstream peacetime readiness multiplier')
        entry = _ship_minimum(entry)
    revised = revised[:-1]+'    '+push_weight(navy)+'\n'+front+'    }'
    need(revised.count('sh166_'+navy+'_push = no') == (8 if navy == 'alloy' else 5) and
         revised.count('sh219_rebuild = no') == (3 if navy == 'alloy' else 0) and
         revised.count(ALARM_EXEMPT) == (3 if navy == 'alloy' else 0) and
         revised.count('stellarai_'+navy+'_navy = yes sh149_commit = yes') ==
         int(navy != 'food' or routine) and
         revised.count('sh166_'+navy+'_push = yes') == 1 and
         revised.count('sh_front41_build') == int(not routine),
         'Overlapping mobilization shares '+navy)
    return entry.replace(weight, revised, 1)


def prepare(base, game):
    """Patch checked blocks in a new local profile and preserve every other byte."""
    need(not base.is_symlink() and not (base/'descriptor.mod').exists(),
         'Require a new, unregistered collection')
    variables = (game/'common/scripted_variables/00_scripted_variables.txt').read_text(encoding='utf-8-sig')
    need(re.findall(r'(?m)^\s*@ai_ship_budget_desired_min_per_year\s*=\s*([^\s#]+)', variables) == ['3'],
         'Review the annual ship reserve before applying the early minimum')
    # Only the monthly decision may keep an unfunded intent through an
    # interruption. Every budget calculation still needs the full margin.
    core = (base/'common/scripted_triggers/sihai_reserve166.txt').read_text(encoding='utf-8-sig')
    campaign = (base/'common/scripted_triggers/sihai_campaign.txt').read_text(encoding='utf-8-sig')
    need('sh_front41_live=yessh_front41_funded=yessh150_muster_yard=yes' in
         compact(block(campaign, 'sh_front41_review')) and
         'has_war_flag=sh_front41_war@root' in compact(block(campaign, 'sh_front41_live')),
         'Review the marked wartime front and the current shipyard before using its bid')
    targets = reserve_targets(core)
    fleet_vars = base/'common/scripted_variables/stellarai_vars_fleet.txt'
    need(fleet_vars.is_file() and not fleet_vars.is_symlink() and
         fleet_vars.resolve().is_relative_to(base.resolve()),
         'Review the Stellar AI peacetime fleet target')
    levels = re.findall(r'(?m)^\s*'+re.escape(BASELINE)+r'\s*=\s*([^\s#]+)',
                        fleet_vars.read_text(encoding='utf-8-sig'))
    need(len(levels) == 1 and re.fullmatch(r'0\.60*', levels[0]),
         'Review the Stellar AI peacetime fleet target')
    room = compact(block(core, 'sh166_room'))
    safety = compact(block(core, 'sh190_safety'))
    need(compact(block(core, 'sh166_food')) ==
         'sh166_food={OR={country_uses_bio_ships=yesuses_fauna_ship_sizes=yes}}'
         and compact(block(core, 'sh166_needs_minerals')) ==
         'sh166_needs_minerals={OR={uses_fauna_ship_sizes=yes'
         'AND={has_ascension_perk=ap_become_the_crisishas_crisis_level=crisis_level_2}}}'
         and all(compact(block(core, 'sh166_'+kind)) ==
                 'sh166_'+kind+'={sh166_food=nosh166_needs_minerals='+required+'}'
                 for kind, required in (('mineral', 'yes'), ('alloy', 'no')))
         and 'OR={sh166_food=nosh166_needs_minerals=nohas_resource={type=mineralsamount>650}}' in safety,
         'Review primary naval materials and the mineral floor for mixed fleets')
    margin = compact(block(core, 'sh190_income'))
    need('AND={sh166_mineral=yesresource_income_compare={resource=mineralsvalue>6}}' in margin
         and 'OR={sh166_food=nosh166_needs_minerals=noresource_income_compare={resource=mineralsvalue>6}}' in margin,
         'Keep the secondary mineral push margin aligned with mineral-only fleets')
    pause = compact(block(core, 'sh190_can_wait'))
    gap = compact(block(core, 'sh166_edge_gap'))
    policy = 'OR={sh_mode30_civil=yessh166_edge_gap=yes}'
    need(room == 'sh166_room={sh190_safety=yes'+policy+'sh190_income=yes}'
         and policy in pause and 'sh190_safety=yes' in pause
         and all('resource_income_compare={resource='+good+'value>' in margin
                 for good in ('energy', 'food', 'minerals', 'alloys'))
         and all(term in pause for term in ('has_country_flag=sh190_spare',
                 'has_country_flag=sh166_save', 'has_global_flag=sh_runtime40_ready',
                 'timed_flag_days_left={flag=sh166_deadlinevalue>30}', 'sh166_still=yes',
                 'sh166_bid_open=yes', 'OR={NOT={has_country_flag=sh166_response}sh191_alert_span=yes}',
                 'OR={NOT={has_country_flag=sh166_expansion}sh166_frontier={DAYS=30}}',
                 'any_owned_starbase={is_controlled_by=root',
                 'resource_income_compare={resource=energyvalue>=0}',
                 'resource_income_compare={resource=alloysvalue>=0}',
                 'resource_income_compare={resource=foodvalue>=0}'))
         and all(term in gap for term in ('has_country_flag=sh_aim31_edge',
             'check_variable={which=sh_mode30value=0}', 'sh_task290_live=no',
             'sh_treasury=yes','sh_risk46={MONTHS=12}', 'sh_peace39_clear=yes',
             'sh_d35_hold=no', 'sh166_alloy=yeshas_resource={type=alloysamount<=450}',
             'sh166_food=yeshas_resource={type=foodamount<=650}',
             'sh166_mineral=yeshas_resource={type=mineralsamount<=650}')),
         'Review material-specific saving during frontier preparation')
    prior = ('sh_debate', 'sh_refit28_build', 'sh_refit28_upgrade', 'sh_w30_ship', 'sh_arm43_ready',
             'sh_dispatch28_fund', 'sh_mask80_orders', 'sh_trend_patrol', 'sh_trend_ports')
    need(all('has_country_flag='+flag in safety for flag in prior)
         and all(check in compact(block(core, 'sh166_'+stage+'_live'))
                 for stage in ('save', 'push')
                 for check in ('sh166_room=yes', 'has_country_flag=sh166_deadline',
                               'NOT={has_country_flag=sh190_wait}', 'NOT={has_country_flag=sh166_rest}'))
         and 'sh166_ready=no' not in compact(block(core, 'sh166_save_live'))
         and 'has_country_flag=sh166_deadlinesh203_same_input=yes' in compact(block(core, 'sh166_push_live'))
         and 'sh203_same_input=' not in compact(block(core, 'sh166_save_live')),
         'Review naval priority before mobilization')
    updates = {}

    def stage(rel, edits):
        path = base/rel
        need(not path.is_symlink() and path.is_file() and path.stat().st_nlink == 1
             and path.resolve().is_relative_to(base.resolve()), 'Review budget input '+rel)
        raw = path.read_bytes()
        source = raw.decode('utf-8-sig').replace('\r\n', '\n')
        if rel == ROUTE:
            need(source.count('sh166_') == 1 and
                 compact(block(source, 'sh218_buffer_open')) == 'sh218_buffer_open={always=no}' and
                 compact(block(source, 'sh_front209_route')) == 'sh_front209_route={always=no}' and
                 compact(block(source, 'sh166_bid_open')) == 'sh166_bid_open={always=no}',
                 'Review reserve admission before installing budgets')
        else:
            need('sh166_' not in source, 'Repeated reserve pass '+rel)
        newline = b'\r\n' if b'\r\n' in raw else b'\n'
        result = raw
        restore = []
        for key, change in edits:
            old = block(source, key)
            new = change(old)
            before, after = (s.encode('utf-8').replace(b'\n', newline) for s in (old, new))
            need(result.count(before) == 1 and after not in result, 'Ambiguous budget '+key)
            result = result.replace(before, after, 1)
            restore.append((after, before))
        check = result
        for after, before in reversed(restore):
            need(check.count(after) == 1, 'Ambiguous updated budget '+rel)
            check = check.replace(after, before, 1)
        need(check == raw, 'Unexpected budget edits '+rel)
        updates[path] = result

    rules = 'sh166_bid_open = {\n    '+_channel()+'\n}\n'
    for leaf, resource, navy, active, weight in INPUTS:
        amount = targets[navy]
        rules += _rules(navy, 'save') + _rules(navy, 'push')
        extra = ((POST_ROW, _post), (COLONY_ROW, _colony)) if resource == 'alloys' else ()
        stage('common/ai_budget/'+leaf+'.txt', (
            (resource+'_expenditure_buffer',
             lambda old: _buffer(old, resource, navy, active, weight, amount)),
            (resource+'_expenditure_ships', lambda old: _ships(old, navy)),
        ) + extra)
    stage('common/ai_budget/stellarai_strategy_budgets.txt', (
        ('stellarai_food_routine_ships', lambda old: _ships(old, 'food', routine=True)),
    ))
    stage('common/ai_budget/stellarai_wartime_food_budget.txt', (
        ('stellarai_wartime_food_ships', _wartime_food),
    ))
    # The secondary input must never create a second saving target or
    # independently qualify a country for the plan.
    mineral_save = compact(block(rules, 'sh166_mineral_save'))
    mineral_push = compact(block(rules, 'sh166_mineral_push'))
    need(compact(rules).count('sh166_needs_minerals=yes') == 1
         and 'sh166_mineral=yesstellarai_mineral_navy=yes' in mineral_save
         and 'OR={sh166_mineral=yesAND={sh166_food=yessh166_needs_minerals=yes'
             'stellarai_food_navy=yes}}'
             'stellarai_mineral_navy=yes' in mineral_push
         and all('OR={sh166_needs_minerals=nostellarai_mineral_navy=yes}' in compact(block(rules, key))
                 for key in ('sh166_bid_open', 'sh166_food_push', 'sh166_food_save'))
         and 'sh166_push_live=yes' in mineral_push,
         'Review the single reserve and secondary mineral spending gate')
    # All hull families need their ordinary fleet first, including fauna
    # and mineral fleets. Only the extra reserve floor and its retry
    # depend on this gate. Native food/mineral buffers are unchanged.
    baseline = 'sh218_buffer_open = { used_naval_capacity_percent >= '+BASELINE+' }'
    need(rules.count('sh218_buffer_open') == len(INPUTS)
         and all('sh218_buffer_open=yes' in compact(block(rules, 'sh166_'+navy+'_save'))
                 for _, _, navy, _, _ in INPUTS)
         and 'OR={has_country_flag=sh166_pushsh218_buffer_open=yes}' in compact(block(core, 'sh194_naval_first')),
         'Review the peacetime fleet baseline and civil priority')
    need(targets['alloy'] == 350 and 'sh166_alloy=yeshas_resource={type=alloysamount>250}'
         in compact(block(core, 'sh166_floor')), 'Review alloy release margin')
    rules += """
sh219_rebuild = {
    sh218_buffer_open = no
    stellarai_alloy_navy = yes
    is_ai = yes
    is_at_war = no
    stellarai_managed_empire = yes
    stellarai_energy_critical = no
    stellarai_economic_crisis = no
    OR = {
        AND = { has_country_flag = sh166_save sh166_alloy = yes sh166_bid_open = yes sh166_save_live = yes }
        sh_mask80_stellar = yes
        sh149_after_truce = yes
    }
}
"""
    stage(ROUTE, (('sh166_bid_open', lambda old: rules.rstrip()),
                  ('sh218_buffer_open', lambda old: baseline),
                  ('sh_front209_route', lambda old: front_route())))
    for leaf, resource, key, navy in FRONT_BUDGETS:
        data = updates[base/'common/ai_budget'/(leaf+'.txt')].decode('utf-8-sig')
        ships = block(data, key)
        need(data.count('sh_front41_build') == 1 and
             block(ships, 'weight').count(front_modifier(navy)) == 1,
             'Review the wartime fleet supplement for '+resource)
    for path, data in updates.items():
        path.write_bytes(data)
        need(path.read_bytes() == data, 'Unexpected reserve output '+path.name)
