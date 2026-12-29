"""Align hull demand and offer an AI-only survey action to science ships.

Hull budgets still leave ship construction to the game. The survey action
uses a separately authorized, already existing fleet and visible target.
"""
from pathlib import Path

from check_espionage_stack import top
from prepare_dpe46 import block, compact, masked, need, read

FOLDER = Path('common/ship_sizes')
SURVEY = 'common/scripted_actions/sihai_survey234.txt'
# The interior minister tries this only after regular tasks. Keep the
# fleet/planet fields first. In possible and ai.weight, FROM is the fleet.
# Never let a leftover flag (e.g. after a transfer) substitute for the
# country's actual fleet and target. No cancellation or player automation.
SURVEY_ACTION = """sh234_survey = {
    user_scope = fleet
    scope = planet
    specific_behavior = scripted_survey_order
    context_menu_name = SURVEY_ORDER
    tooltip = AUTOMATION_SURVEY_TT
    icon = GFX_fleet_order_button_survey_small
    icon_selected = GFX_fleet_order_button_survey_small_selected
    hide_from_context_menu = { always = yes }
    button_visible = { has_fleet_flag = sh234_scout is_leased = no exists = controller controller = { is_ai = yes } }
    button_clickable = { has_fleet_flag = sh234_scout is_leased = no exists = controller controller = { is_ai = yes } }
    category = sh234_survey
    category_limit = 1
    possible = {
        from = {
            has_fleet_flag = sh234_scout
            exists = controller exists = owner exists = leader exists = solar_system
            exists = event_target:sh234_fleet@from.controller
            is_same_value = event_target:sh234_fleet@from.controller
            is_owned_by = from.controller
            is_controlled_by = from.owner
            controller = {
                is_valid = yes is_ai = yes
                has_country_flag = sh234_search sh234_eligible = yes
            }
            is_ship_class = shipclass_science_ship is_ship_size = science is_leased = no is_disabled = no
            is_in_combat = no is_mobile = yes is_system_locked = no
            NOT = { has_fleet_order = evade_hostiles_order }
        }
        solar_system = {
            has_star_flag = sh234_scout@from.controller
            exists = event_target:sh234_site@from.controller
            is_same_value = event_target:sh234_site@from.controller
            OR = { is_same_value = from.solar_system has_hyperlane_to = from.solar_system }
            has_owner = no is_in_sensor_range_of_country = from.controller
            has_access_fleet = from.controller
            is_surveyed = { who = from.controller status = no }
            NOT = { hostile_military_power = { who = from.controller safety_buffer = yes value > 0 } }
            any_neighbor_system = {
                has_hyperlane_to = prev is_owned_by = from.controller
                exists = starbase starbase = { is_controlled_by = from.controller }
            }
        }
        is_in_sensor_range_of_country = from.controller
        is_surveyed = { who = from.controller status = no }
        NOT = { is_being_surveyed = { who = from } }
        from = { can_access_system = prev.solar_system }
    }
    ai = {
        ai_minister = interior
        max_jumps = 2
        good_enough_weight = 10
        weight = {
            base = 10
            modifier = { factor = 0 from = { OR = { is_fleet_idle = no has_auto_move_target = yes } } }
        }
    }
}
"""
ROUTE = 'common/scripted_triggers/sihai_mask80_route.txt'
REFIT = 'common/scripted_triggers/sihai_refit.txt'
FOOD = 'common/ai_budget/00_food_budget.txt'
ROUTINE = 'common/ai_budget/stellarai_strategy_budgets.txt'
# Normalized file lengths and compact fraction lengths for 4.6.2 (9281).
# The three titans use absolute limits. Later growth stages aren't new orders.
SOURCES = {
    '00_ship_sizes.txt': (49972, {
        'corvette': 393, 'frigate': 434, 'destroyer': 322,
        'cruiser': 362, 'battleship': 366,
    }),
    '00_biogenesis.txt': (37820, {
        'mauler_stage_1': 321, 'weaver_stage_1': 309,
        'harbinger_stage_1': 372, 'stinger_stage_1': 311,
    }),
    '25_cosmogenesis.txt': (20232, {
        'cosmo_crisis_destroyer': 413, 'cosmo_crisis_battlecruiser': 428,
        'cosmo_crisis_mauler': 370, 'cosmo_crisis_weaver': 360,
        'cosmo_crisis_harbinger': 375, 'cosmo_crisis_stinger': 363,
    }),
}
BIO = ('mauler', 'weaver', 'harbinger', 'stinger')
CAPITAL = {
    '00_ship_sizes.txt': ('titan', 15, 'alloys'),
    '00_biogenesis.txt': ('bio_titan', 15, 'food'),
    '25_cosmogenesis.txt': ('cosmo_crisis_titan', 3, 'alloys'),
}
# An active mobilization shifts only the first recruitable light class
# per family. Multiplying every class cancels out during normalization.
# Keep this separate from SOURCES: no new postwar same-family receipts.
EXTRA = {
    '20_nemesis.txt': (8140, {'crisis_corvette': 359}),
    '07_space_monsters.txt': (18159, {'space_amoeba': 59, 'space_whale_3': 59}),
    '26_grand_archive.txt': (18254, {'voidworms_small': 59, 'cutholoids_hatchling': 59}),
}
HULLS = SOURCES | EXTRA
FAUNA = EXTRA['07_space_monsters.txt'][1].keys() | EXTRA['26_grand_archive.txt'][1].keys()
MOBILIZE = {
    'corvette': ('alloy', 'uses_standard_ship_sizes = yes'),
    'mauler_stage_1': ('food', 'country_uses_bio_ships = yes uses_fauna_ship_sizes = no'),
    'crisis_corvette': ('mineral', 'uses_fauna_ship_sizes = no'),
    'space_amoeba': ('food', 'uses_fauna_ship_sizes = yes'),
    'space_whale_3': ('food', 'uses_fauna_ship_sizes = yes'),
    'voidworms_small': ('food', 'uses_fauna_ship_sizes = yes stellarai_mineral_navy = yes'),
    # The hatchling alone asks for 1200 minerals before cost scaling.
    'cutholoids_hatchling': ('mineral', 'uses_fauna_ship_sizes = yes has_resource = { type = minerals amount >= 1200 }'),
}


def mobilize_modifier(name):
    """Feed the approved plan into ai_ship_data, not another budget multiplier.

    The player profile already reaches the trigger depth limit through
    sh149_commit and sh166_*_push. Emit their calls directly at the site.
    An active postwar replacement keeps its own class preference.
    """
    from prepare_reserve166 import front_terms
    navy, family = MOBILIZE[name]
    return f'''			modifier = {{
				factor = 1.20
				is_ai = yes
				is_same_value = root
				has_global_flag = sh_runtime40_ready
				OR = {{
					has_country_flag = sh166_push
					has_country_flag = sh_w30_ship
					has_country_flag = sh_arm43_ready
					has_country_flag = sh_mask80_orders
					has_country_flag = sh_mask121_response
					has_country_flag = sh_front41_build
				}}
				NOR = {{ has_country_flag = sh_refit28_build has_country_flag = sh_refit28_upgrade }}
				used_naval_capacity_percent < 0.95
				{family}
				stellarai_{navy}_navy = yes
				OR = {{
					AND = {{
						is_at_war = no
						stellarai_managed_empire = yes
						stellarai_energy_critical = no
						stellarai_economic_crisis = no
						stellarai_war_fleet_push = no
						OR = {{
							sh166_{navy}_push = yes
							sh149_commit = yes
							AND = {{ sh_mask80_stellar = yes sh150_muster_yard = yes }}
						}}
					}}
					AND = {{ {front_terms(navy)} }}
				}}
			}}
'''


def _capital_minimum(base, leaf, source):
    """Only the three signed-off absolute minima. Never zero a fraction."""
    name, maximum, currency = CAPITAL[leaf]
    hull = block(source, name)
    ai = block(hull, 'ai_ship_data')
    need(compact(ai) == 'ai_ship_data={min=1max='+str(maximum)+'planet_mult=0.1}'
         and ai.count('min = 1') == hull.count(ai) == source.count(hull) == 1,
         'Review capital ship target '+name)
    formula = read(base, 'common/script_values/sihai_capital154.txt')
    key = 'sh154_'+name
    expected = (key+'={base=1modifier={add=1has_country_flag=sh_refit28_build'
                'has_country_flag=sh_refit64_typedhas_country_flag=sh_refit64_lost_'+name+
                'is_ai=yesis_same_value=rootNOT={has_country_flag=sh_refit28_upgrade}'
                'sh_bid33_sh_refit28_build_'+currency+'=yessh139_refit_priority=yessh_refit68_serving=yes}}')
    need(compact(block(formula,key)) == expected, 'Review capital minimum conditions '+name)
    changed = ai.replace('min = 1','min = value:'+key)
    return source.replace(hull,hull.replace(ai,changed))


def _modifier(size):
    family = size.removesuffix('_stage_1')
    material = 'food' if family.removeprefix('cosmo_crisis_') in BIO else 'alloys'
    # Cheap local checks first. The existing bid rechecks affordability,
    # the operational yard and a matching design, and excludes mineral navies.
    return f'''			modifier = {{
				factor = 1.20
				has_country_flag = sh_refit28_build
				has_country_flag = sh_refit64_typed
				has_country_flag = sh_refit64_lost_{family}
				NOT = {{ has_country_flag = sh_refit28_launch }}
				is_ai = yes
				sh135_build_{material} = yes
			}}
'''


def _patch(original, targets, refit):
    text = original
    for name, length in targets.items():
        hull = block(text, name)
        ai = block(hull, 'ai_ship_data')
        share = block(ai, 'fraction')
        fauna = name in FAUNA
        need(len(compact(share)) == length and share.endswith('\n\t\t}')
             and share.count('"ai/doctrine_composition_weight"') == int(not fauna)
             and (not fauna or compact(share) == 'fraction={base=0modifier={add=15uses_fauna_ship_sizes=yes}}')
             and ('construction_type={starbase_hatcherystarbase_beastport}' if fauna
                  else 'construction_type=starbase_shipyard') in compact(hull)
             and 'sh135_' not in masked(hull) and text.count(hull) == 1
             and hull.count(ai) == ai.count(share) == 1,
             'Review stock hull composition '+name)
        # Append at the end so zero after any doctrine/tech adjustment stays zero.
        additions = _modifier(name) if refit else ''
        if name in MOBILIZE:
            additions += mobilize_modifier(name)
        changed = share[:-3] + additions + '\t\t}'
        text = text.replace(hull, hull.replace(ai, ai.replace(share, changed)))
    return text


def _colony_target(game, base, source):
    """Change only the absolute target of the standard colony ship."""
    key = 'common/script_values/00_script_values.txt'
    original = read(game, key)
    active = read(base, key) if (base/key).exists() else original
    for name, expected in (
        ('desired_colonizers', 'desired_colonizers={set=value:desired_colonizers_base'
         'modifier={set=0OR={has_civic=civic_corporate_dominionhas_civic=civic_private_prospectors'
         'has_origin=origin_lithoid}}}'),
        ('desired_colonizers_base', 'desired_colonizers_base={modifier={set=1'
         'OR={is_country_type=defaultis_country_type=awakened_fallen_empire}ai_colonize_plans>0}}'),
    ):
        need(compact(block(original, name)) == compact(block(active, name)) == expected,
             'Review colony ship eligibility '+name)
    extra = read(base, 'common/script_values/sihai_colonizer153.txt')
    target = compact(block(extra, 'sh153_colonizers'))
    need(target.startswith('sh153_colonizers={set=value:desired_colonizersmodifier={factor=2')
         and target.count('factor=') == target.count('set=') == target.count('modifier=') == 1
         and all(k in target for k in ('has_country_flag=sh_aim31_edge', 'is_at_war=no',
             'ai_colonize_plans>=2', 'sh_mode30_build=yes', 'sh_settle_colony_cost=yes',
             'sh_guard61_yard=yes', 'count_owned_starbase={count>=2',
             'can_colonize={who=prevprevprevstatus=yes}')), 'Review second colony ship target')
    hull = block(source, 'colonizer')
    ai = block(hull, 'ai_ship_data')
    need(compact(ai) == 'ai_ship_data={min=value:desired_colonizers}'
         and hull.count(ai) == source.count(hull) == 1
         and 'construction_type={starbase_shipyardstarbase_beastport}' in compact(hull),
         'Review standard colony ship limits')
    changed = ai.replace('value:desired_colonizers', 'value:sh153_colonizers')
    need(changed != ai, 'Missing colony ship target')
    return source.replace(hull, hull.replace(ai, changed))


def _survey_contract(stock, action):
    """Confirm actual order semantics and protect ordinary human science ships."""
    # These two scopes must be the first two fields per the installed game's
    # 99_README_SCRIPTED_ACTIONS. The override does not fire a custom callback.
    head = '={user_scope=fleetscope=planetspecific_behavior=scripted_survey_order'
    for key, text in (('arkship_survey', stock), ('sh234_survey', action)):
        possible = compact(block(text, 'possible'))
        need(compact(text).startswith(key + head)
             and 'ai_minister=interior' in compact(block(text, 'ai'))
             and 'is_surveyed={who=from.controllerstatus=no}' in possible
             and 'NOT={is_being_surveyed={who=from}}' in possible,
             'Review fleet to planet survey contract '+key)
    guard = '={has_fleet_flag=sh234_scoutis_leased=noexists=controllercontroller={is_ai=yes}}'
    script = compact(action)
    need(all(compact(block(action, k)) == k+guard for k in ('button_visible','button_clickable'))
         and 'hide_from_context_menu={always=yes}' in script
         and not any(k in script for k in ('automation=', 'shortcut=', 'on_queued=', 'on_completed=')),
         'Review human science ship controls')
    possible = compact(block(action, 'possible'))
    need('controller={is_valid=yesis_ai=yeshas_country_flag=sh234_searchsh234_eligible=yes}' in possible
         and all(('exists=event_target:'+name+'is_same_value=event_target:'+name) in possible
                 for name in ('sh234_fleet@from.controller', 'sh234_site@from.controller')),
         'Missing survey actor or system identity')


def _survey_target(game, base, source, final):
    folder = Path(SURVEY).parent
    for root in (game, base):
        need(not (root/folder).is_symlink(), 'Linked action directory')
        for path in (root/folder).glob('*'):
            if path.suffix.casefold() != '.txt':
                continue
            if final and path == base/SURVEY:
                continue
            need(path.name.casefold() != Path(SURVEY).name and all(
                key.casefold() != 'sh234_survey' for key, _ in top(masked(read(root, path.relative_to(root))))),
                'Conflicting science action in '+path.name)
    stock = block(read(game, folder/'03_arkships.txt'), 'arkship_survey')
    _survey_contract(stock, SURVEY_ACTION)
    # A stale core carrying the same loose flags would silently leave this
    # action unreachable. Require its actual country-scoped pair and cleanup.
    survey = read(base, 'common/scripted_effects/sihai_survey.txt')
    issue = compact(block(survey, 'sh234_survey_next'))
    clear = compact(block(survey, 'sh234_clear'))
    for key in ('sh234_fleet@root', 'sh234_site@root'):
        need(issue.count('save_global_event_target_as='+key) == 1
             and clear.count('clear_global_event_target='+key) == 1,
             'Review survey nomination and cleanup '+key)
    hull = block(source, 'science')
    marker = 'class = shipclass_science_ship'
    need(source.count(hull) == 1 and masked(hull).count(marker) == 1
         and hull.count(marker) == 1 and 'scripted_action=' not in compact(hull)
         and 'is_civilian=yes' in compact(hull) and 'hero_ship=' not in compact(hull),
         'Review science ship survey interface')
    return source.replace(hull, hull.replace(marker, marker+'\n\tscripted_action = { sh234_survey }'))


def _providers(root, generated):
    """Check final providers by filename AND top-level ship-size key."""
    folder = root/FOLDER
    need(not (root/'common').is_symlink() and not folder.is_symlink()
         and folder.is_dir(), 'Review collection ship size directory')
    providers = {}
    for path in sorted(folder.iterdir()):
        if path.suffix.casefold() != '.txt':
            continue
        if generated and path.name in HULLS:
            continue  # checked byte-for-byte separately
        key = path.name.casefold()
        if generated:
            need(key not in HULLS, 'Case-conflicting hull override '+path.name)
        source = masked(read(root, path.relative_to(root)))
        for size, _ in top(source):
            need(size != 'inline_script', 'Review indirect ship definitions '+path.name)
            providers.setdefault(size.casefold(), []).append(path.name)
    return providers


def _refit_changes(game, base, final):
    """Bind the core decision to the same currencies as its four budget paths."""
    route = read(base, ROUTE)
    refit = read(base, REFIT)
    currency = 'sh139_refit_currency = { always = no }'
    supported = 'sh139_refit_currency = { stellarai_mineral_navy = no }'
    need(block(refit, 'sh139_refit_currency') == (supported if final else currency),
         'Review postwar currency selector')
    core = 'sh139_refit_priority = { always = no }'
    eligible = 'sh135_refit_clear = yes sh132_dispatch = no sh_mask80_stellar = no'
    admission = 'sh139_refit_priority = { '+eligible+' }'
    need(block(refit, 'sh139_refit_priority') == (admission if final else core)
         and all(compact(eligible) in compact(block(route, 'sh135_'+action+'_'+material))
                 for action in ('build', 'upgrade') for material in ('food', 'alloys')),
         'Review common refit admission before locking the next decision')
    clear = block(route, 'sh135_refit_clear')
    old, new = 'stellarai_mineral_navy = no', 'sh139_refit_currency = yes'
    need(clear.count(new if final else old) == 1 and (old if final else new) not in clear,
         'Review postwar currency gate')

    # The additional Stellar budget requires readiness. On the complementary
    # peacetime path, apply the same bid to the existing base food entry only.
    # Leave every potential and the wartime and upkeep budgets unchanged.
    routine = block(read(base, ROUTINE), 'stellarai_food_routine_ships')
    need(compact(block(routine, 'potential')) ==
         'potential={stellarai_food_navy=yesNOT={stellarai_war_fleet_push=yes}'
         'stellarai_fleet_readiness_focus=yes}'
         and compact(block(routine, 'weight')).count(
             'modifier={factor=1.25sh135_build_food=yes}') == 1,
         'Review Stellar routine food eligibility')
    key = 'food_expenditure_ships'
    stock = block(read(game, FOOD, 12180), key)
    weight = block(stock, 'weight')
    need(compact(stock).startswith(key+'={resource=foodtype=expenditurecategory=ships'
         'potential={OR={uses_fauna_ship_sizes=yescountry_uses_bio_ships=yes}}'
         'weight={weight=0.6') and len(compact(weight)) == 283 and weight.endswith('\n\t}'),
         'Review base food ship budget')
    extra = ('\n\t\tmodifier = { factor = 1.25 sh135_build_food = yes '
             'stellarai_war_fleet_push = no stellarai_fleet_readiness_focus = no }')
    # Without Stellar readiness, an empire that needs food to build ships
    # used to lose its peacetime assessment entirely on this input.
    from prepare_stellar90 import intel_factors, patrol_factor
    guard = ('has_country_flag = sh_any_assessment '
             'stellarai_war_fleet_push = no stellarai_fleet_readiness_focus = no ')
    factors = intel_factors('food', guard)
    patrol = patrol_factor('food', 'stellarai_war_fleet_push = no stellarai_fleet_readiness_focus = no ')
    upstream = compact(block(routine, 'weight'))
    need(len(factors) == 5 and upstream.count('sh128_ship_bias=yes') == len(factors)
         and upstream.count('sh159_patrol=yes') == upstream.count(compact(patrol_factor('food'))) == 1
         and upstream.count('sh159_patrol=no') == 1 and upstream.count('sh159_ports=no') == 5
         and all(upstream.count(compact(row.replace(guard, ''))) == 1 for row in factors),
         'Review military assessment in Stellar food budget')
    extra += ''.join('\n\t\t' + row for row in [*factors, patrol])
    changed = stock.replace(weight, weight[:-3]+extra+weight[-3:])
    food = read(base, FOOD)
    need(block(food, key) == (changed if final else stock)
         and compact(food).count('sh135_build_food=') == int(final)
         and compact(food).count('sh159_patrol=yes') == int(final)
         and compact(food).count('sh159_patrol=no') == int(final)
         and compact(food).count('sh159_ports=no') == 5 * int(final)
         and compact(food).count('sh128_ship_bias=') == len(factors) * int(final),
         'Unexpected base food ship spending override')
    return [(REFIT, currency+'\n'+core, supported+'\n'+admission), (ROUTE, clear, clear.replace(old, new)),
            (FOOD, stock, changed)]


def _expected(game, base, final):
    need(not base.is_symlink() and not base.resolve().is_relative_to(game.resolve()),
         'Do not write into the game')
    providers = _providers(game, False)
    extra = _providers(base, True)
    changes = _refit_changes(game, base, final)
    route = read(base, ROUTE)
    for material in ('alloys', 'food'):
        guard = compact(block(route, 'sh135_build_'+material))
        need('sh135_refit_clear=yes' in guard
             and 'sh_bid33_sh_refit28_build_'+material+'=yes' in guard,
             'Missing postwar budget condition '+material)
    result = {}
    for leaf, (length, targets) in HULLS.items():
        source = read(game, FOLDER/leaf, length)
        # The entire file overlays stock. Check even the unchanged hulls in it.
        for name, _ in top(masked(source)):
            need(providers[name.casefold()] == [leaf] and name.casefold() not in extra,
                 'Conflicting ship size '+name)
        if leaf == '00_ship_sizes.txt':
            source = _colony_target(game, base, source)
            source = _survey_target(game, base, source, final)
        if leaf in CAPITAL:
            source = _capital_minimum(base, leaf, source)
        result[leaf] = _patch(source, targets, leaf in SOURCES).encode('utf-8')
    return result, changes


def apply_hulls(game: Path, base: Path) -> None:
    """Check all inputs before writing the newly flattened profile."""
    folder = base/FOLDER
    need(not any((folder/name).exists() or (folder/name).is_symlink() for name in HULLS),
         'A ship size file already overrides stock')
    hulls, changes = _expected(game, base, False)
    updates = {}
    for name, old, new in changes:
        path = base/name
        raw = path.read_bytes()
        newline = b'\r\n' if b'\r\n' in raw else b'\n'
        before, after = (s.encode('utf-8').replace(b'\n', newline) for s in (old, new))
        need(raw.count(before) == 1 and path.stat().st_nlink == 1,
             'Review generated postwar input '+name)
        updates[path] = raw.replace(before, after, 1)
    (base/SURVEY).parent.mkdir(exist_ok=True)
    with (base/SURVEY).open('xb') as stream:
        stream.write(SURVEY_ACTION.encode('utf-8'))
    for name, data in hulls.items():
        with (folder/name).open('xb') as stream:
            stream.write(data)
    for path, data in updates.items():
        path.write_bytes(data)
        need(path.read_bytes() == data, 'Unexpected postwar output '+path.name)


def verify_hulls(game: Path, base: Path) -> None:
    """Re-derive from the installed originals and verify each target and guard."""
    hulls, _ = _expected(game, base, True)
    need(read(base, SURVEY) == SURVEY_ACTION and
         block(hulls['00_ship_sizes.txt'].decode('utf-8'), 'science').count('sh234_survey') == 1,
         'Unexpected science survey action or hull binding')
    remaining = set(MOBILIZE)
    for leaf, data in hulls.items():
        path = base/FOLDER/leaf
        need(not path.is_symlink() and path.is_file() and path.read_bytes() == data,
             'Unexpected final ship size file '+leaf)
        script = data.decode('utf-8')
        targets = HULLS[leaf][1]
        need(script.count('sh135_build_') == (len(targets) if leaf in SOURCES else 0)
             and script.count('sh149_commit') == len(targets.keys() & MOBILIZE.keys()), 'Extra hull bias in '+leaf)
        for name in targets:
            share = block(block(block(script, name), 'ai_ship_data'), 'fraction')
            if leaf in SOURCES:
                need(share.count(_modifier(name)) == 1, 'Missing hull condition '+name)
            if name in MOBILIZE:
                need(share.count(mobilize_modifier(name)) == 1, 'Missing mobilization demand '+name)
                remaining.remove(name)
    need(not remaining, 'Missing mobilization hulls '+str(sorted(remaining)))
    print('Verified 7 mobilization and 15 postwar fractions, 3 capital ship targets, the ordinary colony ship target and AI-only survey action.')
