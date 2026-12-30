"""Shared personal overlay for the isolated collection and the three-mod profile."""
import json
import re
from prepare_war94 import conquest, stock_fallback, STOCK, check_war_files
from prepare_dpe46 import block, compact, masked, need, read, subscription


def shared_strategy(stellar):
    """Shared by the minimal playset and the larger local merge."""
    files={}
    # Do not infer weakness from the hidden treasury of a player or partner.
    # Keep the caller and the original recovery of old pending markers.
    aid='common/scripted_effects/111_stellarai_aid_effects.txt'
    source=read(stellar,aid,8319)
    run=block(source,'stellarai_run_monthly_aid')
    caller=compact(read(stellar,'events/111_stellarai_commitment_events.txt'))
    need(caller.count('stellarai_run_monthly_aid=yes')==1
         and caller.count('stellarai_reset_recovered_aid_episodes=yes')==1
         and 'stellarai_aid_resource=' not in caller
         and compact(run).count('stellarai_aid_resource={')==4
         and compact(source).count('stellarai_aid_resource={')==5
         and 'stellarai_reset_recovered_aid_episodes' in source,
         'Review aid entry points')
    files[aid]=source.replace(run,'stellarai_run_monthly_aid = { } # No exact-stock top-up in this profile.',1)
    path='common/scripted_triggers/stellarai_strategy_triggers.txt'
    original=read(stellar,path,15352)
    known=block(original,'^stellarai_knows_fleet_strength')
    ally=block(original,'stellarai_ally_of_size')
    need(' '.join(masked(known).split())==
         'stellarai_knows_fleet_strength = { OR = { has_intel = { who = $OTHER$ intel = relative_fleet } has_stale_intel = { who = $OTHER$ intel = relative_fleet } } }'
         and ally.count('relative_power =')==1,'Review fleet evidence')
    # Keep the exact caller scope (especially PREV inside a nested sweep).
    # No extra scripted-trigger depth on budget and diplomatic score paths.
    def fresh(peer, category='relative_fleet'):
        body='{ who = '+peer+' intel = '+category+' }'
        return ('has_communications = '+peer+' has_intel = '+body+
                ' NOT = { has_stale_intel = '+body+' }')
    current='stellarai_knows_fleet_strength = { '+fresh('$OTHER$')+' }'
    visible=ally.replace('relative_power =','root = { '+fresh('prev')+' }\n relative_power =')
    updated=original.replace(known,current,1).replace(ally,visible,1)
    for name,peer in [('stellarai_hostile_neighbor_threat','prev'),
                      ('stellarai_fair_protection_preference','$OTHER$')]:
        old=block(updated,name)
        evidence='has_intel = { who = '+peer+' intel = relative_fleet }'
        need(old.count(evidence)==1 and old.count('relative_power =')==1,
             'Review fleet comparison in '+name)
        replacement=fresh(peer)
        if 'has_communications = '+peer in old:
            replacement=replacement.removeprefix('has_communications = '+peer+' ')
        updated=updated.replace(old,old.replace(evidence,replacement),1)
    # ROOT is the evaluating AI. It needs knowledge of the target’s pacts
    # before counting partners, plus each individual partner’s fleet intel.
    old=block(updated,'stellarai_allies_too_strong')
    prefix='stellarai_allies_too_strong = {'
    need(old.startswith(prefix) and old.count('stellarai_ally_of_size =')==3,
         'Review alliance evidence')
    updated=updated.replace(old,prefix+'\n '+fresh('$OTHER$','diplomatic_pacts')+old[len(prefix):],1)
    need(compact(updated).count('NOT={has_stale_intel=')==5
         and compact(updated).count('relative_power=')==compact(original).count('relative_power='),
         'Unexpected Stellar intelligence guards')
    files[path]=updated
    # Sihai removes the vanilla difficulty ladder. Keep the paired cost and
    # capacity permit, normalized to the Ensign calculation for every level.
    for folder,size,changes in [
            ('fleet',12893,{f'difficulty_{level}_{kind}_mult':(value,'1')
                for kind,values in [('capacity',['1.25','1.5','1.75','2']),('upkeep',['0.9','0.8','0.7','0.6'])]
                for level,value in enumerate(values,3)}),
            ('diplomacy',3181,{'we_can_win_opinion':('-75','-10'),
                               'we_can_win_reach_opinion':('-75','-10'),
                               'we_can_win_overwhelming_opinion':('-150','-20'),
                               'not_to_be_provoked_opinion':('150','15'),
                               'not_to_be_provoked_pathetic_opinion':('150','15')})]:
        path='common/scripted_variables/stellarai_vars_'+folder+'.txt'
        s=read(stellar,path,size)
        for var,(old,new) in changes.items():
            expr=r'(?m)^(@stellarai_'+var+r'[ \t]*=[ \t]*)'+re.escape(old)+r'[ \t]*(?:#.*)?$'
            s,n=re.subn(expr,lambda m:m[1]+new+' # Sihai local profile',s)
            need(n==1,'Review Stellar parameter '+var)
        files[path]=s
    return files


def refit_budgets(stellar):
    # .282 issues a short-lived bid, never an order. Only adjust the
    # existing spending weight. In particular, the routine food budget
    # remains unavailable until Stellar's own readiness criteria hold.
    changes={}
    eligible='any_owned_fleet={controller={is_same_value=root}can_be_upgraded=yes}'
    for leaf,size,key,resource,action,potential,base,length in (
        ('01_alloys_budget',28274,'alloys_expenditure_ships','alloys','build',
         'always=yes','1.0',2396),
        ('01_alloys_budget',28274,'alloys_expenditure_ship_upgrades','alloys','upgrade',
         'OR={AND={is_at_war=no'+eligible+'}AND={stellarai_long_war_refit=yesstellarai_alloy_refit_affordable=yes}}',
         '@stellarai_refit_budget_weight',583),
        ('stellarai_strategy_budgets',2034,'stellarai_food_routine_ships','food','build',
         'stellarai_food_navy=yesNOT={stellarai_war_fleet_push=yes}stellarai_fleet_readiness_focus=yes',
         '@stellarai_food_routine_ships_weight',52),
        ('~stellarai_food_budget',1376,'food_expenditure_ship_upgrades','food','upgrade',
         'country_uses_bio_ships=yesis_at_war=no'+eligible,'@stellarai_refit_budget_weight',99),
    ):
        path='common/ai_budget/'+leaf+'.txt'
        src=changes[path] if path in changes else read(stellar,path,size)
        entry=block(src,key)
        weight=block(entry,'weight')
        category='ships' if action=='build' else 'ship_upgrades'
        prefix=(key+'={resource='+resource+'type=expenditurecategory='+category+
                'potential={'+potential+'}weight={weight='+base)
        need(compact(entry).startswith(prefix) and len(compact(weight))==length
             and src.count(entry)==entry.count(weight)==1 and 'sh135_' not in entry,
             'Review Stellar postwar budget '+key)
        extra=f'\n        modifier = {{ factor = 1.25 sh135_{action}_{resource} = yes }}\n    '
        changes[path]=src.replace(entry,entry.replace(weight,weight[:-1]+extra+'}'))
    return changes


def refit_triggers():
    # Intel alert and routine bias both require sh_intel123_rearm. Keep
    # the deeper dispatch, mask and bid checks directly below the entry
    # trigger (8 levels including the bid), behind both cheap flag tests.
    rules="""
sh135_refit_clear = {
    NOT = { has_country_flag = sh_w30_ship }
    stellarai_managed_empire = yes
    stellarai_mineral_navy = no
    sh_mask80_route = yes
    sh_intel123_rearm = no
}
"""
    for action,other in (('build','upgrade'),('upgrade','build')):
        for resource,bio in (('alloys','no'),('food','yes')):
            # The existing upgrade predicate is resource-neutral despite
            # its name. Select the actual resource here, also for bio fleets.
            bid=action+'_'+resource if action=='build' else 'upgrade_alloys'
            rules+=f"""sh135_{action}_{resource} = {{
    has_country_flag = sh_refit28_{action}
    NOT = {{ has_country_flag = sh_refit28_{other} }}
    country_uses_bio_ships = {bio}
    sh135_refit_clear = yes
    sh132_dispatch = no
    sh_mask80_stellar = no
    sh_bid33_sh_refit28_{bid} = yes
}}
"""
    return rules


def intel_factors(navy, guard=''):
    # Shared by Stellar's readiness entries and the complementary base
    # food entry. Each dimension is counted at most once per budget.
    conditions = (
        ('1.10', 'sh128_ship_bias = yes sh159_patrol = no'),
        ('1.06', 'is_fanatic_militarist = yes sh128_ship_bias = yes'),
        ('1.04', 'OR = { is_imperial_authority = yes is_dictatorial_authority = yes } sh128_ship_bias = yes'),
        ('1.08', 'OR = { has_valid_civic = civic_distinguished_admiralty has_valid_civic = civic_nationalistic_zeal } sh128_ship_bias = yes'),
        ('1.10', 'sh128_ship_bias = yes sh128_weaker = yes'),
    )
    # A patrol replaces only the general military preference. Keep the
    # response to a disadvantage and the empire's independent personality.
    # A funded base instead displaces this entire set of ship preferences.
    return [f'modifier = {{ factor = {factor} {guard}stellarai_{navy}_navy = yes {condition} sh159_ports = no }}'
            for factor, condition in conditions]


def patrol_factor(navy, guard=''):
    # A second food provider handles exactly the complementary base case.
    return f'modifier = {{ factor = 1.15 {guard}stellarai_{navy}_navy = yes sh159_patrol = yes }}'


def trend_ports(source):
    """Add one preference to the existing base budget, preserving all its rules."""
    entry = block(source, 'alloys_expenditure_starbases')
    weight = block(entry, 'weight')
    need(compact(entry).startswith('alloys_expenditure_starbases={resource=alloystype=expenditure'
         'category=starbasespotential={NOT={is_country_type=fallen_empire}}weight={weight=0.4')
         and len(compact(weight)) == 805 and source.count(entry) == entry.count(weight) == 1,
         'Review Stellar primary base funding')
    extra = '\n        modifier = { factor = 1.15 sh159_ports = yes }\n    '
    return source.replace(entry, entry.replace(weight, weight[:-1]+extra+'}'))


EXPANSION_OPPORTUNITY = 'NOT = { stellarai_opportunity_ready = yes }'
MUSTER_EXEMPT = 'NAND = { stellarai_alloy_navy = yes sh149_muster = yes }'


def expansion_discounts(weight, *, with_muster):
    """Read the same three Stellar rows at both stages of collection assembly."""
    phase = 'stellarai_expansion_phase=yes'
    tail = compact((MUSTER_EXEMPT if with_muster else '')+EXPANSION_OPPORTUNITY)
    pressure = 'NOT={stellarai_militant_pressure=yes}'
    rules = (
        ('', 'is_machine_empire=no'+pressure),
        ('machine_', 'is_machine_empire=yesNOT={has_valid_civic=civic_machine_terminator}'+pressure),
        ('militant_', 'OR={has_valid_civic=civic_machine_terminatorstellarai_militant_pressure=yes}'),
    )
    need(compact(weight).count(phase) == len(rules) and
         (with_muster or 'sh149_' not in masked(weight)),
         'Review Stellar expansion ship discounts')
    discounts = {}
    for variant, condition in rules:
        factor = '@stellarai_expansion_'+variant+'ship_factor'
        modifier = block(weight, r'modifier(?=\s*=\s*\{\s*factor\s*=\s*'+factor+r'\b)')
        expected = 'modifier={factor='+factor+phase+condition+tail+'}'
        need(compact(modifier) == expected and modifier.count(EXPANSION_OPPORTUNITY) == 1,
             'Review Stellar ship discount '+factor)
        discounts[variant.rstrip('_') or 'ordinary'] = modifier
    return discounts


def muster_expansion(weight):
    """Suspend only the colony discount on an active alloy fleet muster."""
    for modifier in expansion_discounts(weight, with_muster=False).values():
        guarded = modifier.replace(EXPANSION_OPPORTUNITY, MUSTER_EXEMPT+'\n\t\t\t'+EXPANSION_OPPORTUNITY)
        weight = weight.replace(modifier, guarded, 1)
    return weight


def intel_budgets(stellar):
    # Original eligibility, base weights and wartime path stay intact. One
    # modifier per independent axis, not per neighbour or per stacked civic.
    changes=refit_budgets(stellar)
    for leaf,key in [('01_alloys_budget','alloys_expenditure_ships'),
                     ('00_minerals_budget','minerals_expenditure_ships'),
                     ('stellarai_strategy_budgets','stellarai_food_routine_ships')]:
        path='common/ai_budget/'+leaf+'.txt'
        src=changes[path] if path in changes else read(stellar,path)
        ships=block(src,key)
        w=block(ships,'weight')
        need('category=ships' in compact(ships) and 'stellarai_fleet_readiness_focus=yes' in compact(ships)
             and 'sh_intel123_rearm' not in src,'Review ship budget '+key)
        # One short commitment, replacing the routine intelligence multipliers.
        # A dual-input navy gets the factor once in each actual input budget.
        currency = {'alloys_expenditure_ships':'alloy','minerals_expenditure_ships':'mineral',
                    'stellarai_food_routine_ships':'food'}[key]
        bonus = 'modifier = { factor = 1.45 stellarai_'+currency+'_navy = yes sh149_commit = yes }'
        extra=''.join('\n        '+line for line in [bonus, *intel_factors(currency), patrol_factor(currency)])+'\n    '
        adjusted = muster_expansion(w) if currency == 'alloy' else w
        changes[path]=src.replace(ships,ships.replace(w,adjusted[:-1]+extra+'}'))
        if currency == 'alloy':
            changes[path] = trend_ports(changes[path])
    return changes


NAVAL_PLAN = 'common/scripted_triggers/sihai_plan.txt'
NAVAL_PEACE = 'common/scripted_triggers/sihai_peace.txt'
NAVAL_TREND = 'common/scripted_triggers/sihai_trend.txt'


def frontier_inputs(text):
    """Use the commitment's exact stock test during preparation and execution."""
    # The complement of >450 / >650 includes equality. Check both goods
    # for a hybrid. Keep the existing civilian and research branches intact.
    short = block(text, '^sh_course48_short')
    old = '''            has_country_flag = sh_aim31_edge
            OR = {
                AND = { sh166_food = no sh166_needs_minerals = no sh230_alloy_gap = yes }
                AND = { sh166_food = yes has_resource = { type = food amount < 650 } }
                AND = { sh166_needs_minerals = yes has_resource = { type = minerals amount < 650 } }
            }'''
    need(short.count(old) == 1, 'Review frontier preparation supplies')
    # Copy, never alter, naval reserves. Only a civilian outpost with a
    # current survey and national advice can use the smaller alloy floor.
    gap = block(text, '^sh230_alloy_gap')
    need(gap.count('amount < 450') == 1, 'Review civilian outpost threshold')
    text = text.replace(gap, gap.replace('amount < 450', 'amount <= 450'), 1)
    stock = block(text, '^sh_w98_stock').partition('{')[2].rsplit('}',1)[0]
    need(stock.count('has_resource = { type = alloys amount > 450 }') == 1,
         'Review the normal fleet reserve before applying a local exception')
    stock = stock.replace('has_resource = { type = alloys amount > 450 }', 'sh230_alloy_gap = no')
    deficit = 'NAND = {\n' + '\n'.join('                '+line.strip() for line in stock.splitlines()
                                      if line.strip()) + '\n            }'
    arm = '            has_country_flag = sh_aim31_edge\n            '+deficit
    text = text.replace(short, short.replace(old, arm), 1)

    pause = block(text, '^sh_route50_pause')
    old = '''                AND = {
                    sh166_food = no
                    sh166_needs_minerals = no
                    OR = {
                        sh230_alloy_gap = yes
                        sh_due46 = { GOOD = alloys MONTHS = 12 }
                    }
                }
                AND = {
                    sh166_food = yes
                    OR = {
                        has_resource = { type = food amount < 650 }
                        sh_due46 = { GOOD = food MONTHS = 12 }
                    }
                }
                AND = {
                    sh166_needs_minerals = yes
                    OR = {
                        has_resource = { type = minerals amount < 650 }
                        sh_due46 = { GOOD = minerals MONTHS = 12 }
                    }
                }'''
    need(pause.count(old) == 1, 'Review frontier interruption supplies')
    tests = '                '+deficit+'''
                AND = { stellarai_alloy_navy = yes sh_due46 = { GOOD = alloys MONTHS = 12 } }
                AND = { stellarai_food_navy = yes sh_due46 = { GOOD = food MONTHS = 12 } }
                AND = { stellarai_mineral_navy = yes sh_due46 = { GOOD = minerals MONTHS = 12 } }'''
    return text.replace(pause, pause.replace(old, tests), 1)


def naval_inputs(text, path):
    """Use the budget's own navy classes in the staged Sihai triggers only.

    A fauna navy needs BOTH food and minerals. A crisis navy may need
    minerals alone. Keep the civilian alloy solvency test independently
    of the currency used to build its ships.
    """
    def replace(rule, *, stock=None, net=None, monthly=False, indent=4, protect_alloys=False):
        nonlocal text
        section = block(text, '^'+rule)
        pad = ' '*indent
        # The two floors in each pair are alloy and bulk material. Test
        # each actual input separately, including both legs of a hybrid.
        checks = {}
        for kind, good, i in (('alloy','alloys',0), ('food','food',1), ('mineral','minerals',1)):
            terms = []
            if stock:
                terms.append(f'has_resource = {{ type = {good} amount > {stock[i]} }}')
            if net:
                terms.append(f'resource_income_compare = {{ resource = {good} value {net[i]} }}')
            if monthly:
                terms.append(f'has_monthly_income = {{ resource = {good} value > 0 }}')
            checks[kind] = terms
        if protect_alloys:
            # The old non-bio lane guaranteed a nonnegative alloy income.
            # Keep a separate 12-month solvency guard for either lane.
            old = '''    OR = {
        AND = { country_uses_bio_ships = no resource_income_compare = { resource = alloys value >= 0 } }
        AND = {
            country_uses_bio_ships = yes
            resource_income_compare = { resource = food value >= 0 }
            NOT = { sh_due46 = { GOOD = alloys MONTHS = 12 } }
        }
    }'''
        else:
            old = (pad+'OR = {\n'+pad+'    AND = { country_uses_bio_ships = no '+' '.join(checks['alloy'])+' }\n'
                   +pad+'    AND = { country_uses_bio_ships = yes '+' '.join(checks['food'])+' }\n'+pad+'}')
        need(section.count(old) == 1, 'Review original ship resource gate '+rule)
        lines = []
        if protect_alloys or rule == 'sh_arm43_funds':
            lines.append('NOT = { sh_due46 = { GOOD = alloys MONTHS = 12 } }')
        for kind, terms in checks.items():
            tests = terms[0] if len(terms) == 1 else 'AND = { '+' '.join(terms)+' }'
            lines.append('OR = { stellarai_'+kind+'_navy = no '+tests+' }')
        changed = section.replace(old, pad+('\n'+pad).join(lines))
        text = text.replace(section, changed, 1)

    full = (450, 650)
    if path == NAVAL_PLAN:
        replace('sh_w98_base', net=('> 4', '> 6'))
        replace('sh_w98_stock', stock=full)
        replace('sh_w98_consider', stock=(250, 350), indent=12)
        text = frontier_inputs(text)
        replace('sh_posture42_reserve', net=('>= 0', '>= 0'), protect_alloys=True)
        replace('sh_posture42_reserve', stock=full, monthly=True)
    elif path == NAVAL_TREND:
        replace('sh161_patrol_room', stock=(550, 750), net=('> 6', '> 8'))
    else:
        need(path == NAVAL_PEACE, 'Unrecognized ship resource gate '+str(path))
        replace('sh_arm43_funds', stock=full, net=('> 0', '> 0'))
    return text


def apply_naval_inputs(entries):
    for path in (NAVAL_PLAN, NAVAL_PEACE, NAVAL_TREND):
        name = 'mod/sihai/'+path
        entries[name] = naval_inputs(entries[name].decode('utf-8'), path).encode('utf-8')


def private_readiness(stellar):
    # Only a local assembly can extend Stellar's real spending selector.
    # Keep the three original arms byte-for-byte. Its own sustainability
    # check works in peace too: no crisis and positive income for every
    # required navy input, including combined food + mineral fleets.
    focus='common/scripted_triggers/stellarai_reactive_triggers.txt'
    source=read(stellar,focus,28909)
    entry='stellarai_fleet_readiness_focus = {\n  OR = {\n'
    selector=compact(block(source,'stellarai_fleet_readiness_focus'))
    need(selector=='stellarai_fleet_readiness_focus={OR={stellarai_opportunity_ready=yes'
                   'stellarai_science_lead_fleet_conversion=yesstellarai_should_rebuild_fleet=yes}}',
         'Review upstream Stellar readiness conditions')
    for budget in ('00_minerals_budget','01_alloys_budget','stellarai_strategy_budgets'):
        need('stellarai_fleet_readiness_focus=yes' in compact(read(stellar,'common/ai_budget/'+budget+'.txt')),
             'Review fleet funding in '+budget)
    need(source.count(entry)==1 and 'sh_mask80_stellar' not in source,
         'Changed Stellar military budget')
    # The alarm's disadvantage test already checks sh128_pair. Share the
    # country predicates without another trigger level or neighbour scan.
    rearm = """    has_country_flag = sh_any_assessment
    is_militarist = yes
    sh_028_active = yes
    is_at_war = no
    used_naval_capacity_percent < 1
    stellarai_managed_empire = yes
    sh_mask80_route = yes
    OR = { sh_mode30_civil = yes sh_mode30_muster = yes }"""
    return {
        **conquest(stellar),
        **intel_budgets(stellar),
        focus:source.replace(entry,entry+'    sh128_alarm = yes\n    sh132_dispatch = yes\n    sh_mask80_stellar = yes\n    sh149_muster = yes\n    sh149_after_truce = yes\n',1),
        'common/scripted_triggers/sihai_mask80_route.txt':"""# Additional route into Stellar's single peacetime priority, never a second readiness factor.
# A still-valid warning from the same human ally can use that same selector.
# Check the short grant before the expensive checks. Never open a second purse.
sh132_dispatch = {
    has_country_flag = sh_dispatch28_fund
    stellarai_managed_empire = yes
    sh_mask80_route = yes
    sh_dispatch28_budget = yes
}
# The ship budget and the actual material purchase use the same decision.
# Inline the outer posture test to stay within the trigger nesting limit.
sh149_muster = {
    has_country_flag = sh_w30_ship
    is_same_value = root
    NOT = { has_country_flag = sh_w30_hold }
    sh_mode30_muster = yes
    stellarai_managed_empire = yes
    sh_mask80_route = yes
    sh150_muster_yard = yes
    NOT = { AND = {
        OR = {
            has_country_flag = sh_posture42_hold
            AND = { has_country_flag = sh_posture42_prepare sh_war76_prepared = no }
        }
        sh_adopt65_changed = no
        sh_posture42_can_hold = yes
    } }
    sh_w30_ready = yes
    sh_arm43_funds = yes
    sh_w30_target_valid = yes
}
# Only the original, still hostile neighbour after the truce. The existing
# 120-day bid yields as soon as the fleet reaches the funding limit.
sh149_after_truce = {
    has_country_flag = sh_arm43_ready
    is_same_value = root
    is_subject = no
    NOR = { has_country_flag = sh_refit28_build has_country_flag = sh_refit28_upgrade }
    stellarai_managed_empire = yes
    sh_mask80_route = yes
    sh150_muster_yard = yes
    sh_arm43_budget = yes
}
sh149_commit = {
    OR = { sh149_muster = yes sh149_after_truce = yes }
    sh128_alarm = no
    sh132_dispatch = no
    sh_mask80_stellar = no
    stellarai_war_fleet_push = no
}
sh_intel123_rearm = {
"""+rearm+"""
    any_neighbor_country = { sh128_pair = yes }
}
# This is the neighbour, PREV is the assessing country. Never combine
# the history of one neighbour with intelligence about another.
sh128_pair = {
    is_country_type = default
    NOT = { is_overlord_to = prev }
    prev = {
        has_country_flag = sh_read_short@prev
        OR = { has_country_flag = sh_defend@prev has_country_flag = sh_parity@prev }
        # Reject contradictory old records until the next live assessment.
        NOT = { AND = { has_country_flag = sh_defend@prev has_country_flag = sh_parity@prev } }
        # A truce still permits observation. Keep this neighbour out of
        # both extra ship weights and alarms while it lasts.
        NOR = {
            has_truce = prev
            has_non_aggression_pact = prev
            has_commercial_pact = prev
            has_defensive_pact = prev
            is_in_federation_with = prev
            is_overlord_to = prev
        }
        sh_trend_fresh = { PEER = prev INTEL = relative_fleet }
        relative_power = { who = prev category = fleet value <= equivalent }
        has_country_flag = sh143_navy@prev
    }
}
sh128_disadvantage = {
    sh128_pair = yes
    prev = {
        has_country_flag = sh_defend@prev
        relative_power = { who = prev category = fleet value < equivalent }
    }
}
# A recent assessment at parity can turn adverse before the next report.
# The ordinary weight follows today's visible comparison on that same pair.
sh128_weaker = {
    any_neighbor_country = {
        sh128_pair = yes
        prev = { relative_power = { who = prev category = fleet value < equivalent } }
        sh289_tied = no
    }
}
# THIS is the same stronger neighbour. Only ease the additional routine
# disadvantage premium, never the long-term assessment or a concrete alarm.
# A visible formation matching our own navy is evidence, not a claim that
# we know their total deployments. No inference from a public war notice.
sh289_tied = {
    prev = {
        is_same_value = root
        is_difficulty > 3
        fleet_power > 0
        NOT = { has_country_flag = sh_incoming_claim@prev }
        NOT = { AND = {
            has_country_flag = sh_hurt28_invaded@prev
            NOT = { has_country_flag = sh_hurt28_relief@prev }
        } }
        sh_trend_fresh = { PEER = prev INTEL = intel_military_fleet_details }
    }
    any_controlled_fleet = {
        is_in_sensor_range_of_country = root
        is_cloaked = no
        is_ship_class = shipclass_military
        is_owned_by = prev
        is_leased = no
        is_alliance_fleet = no
        has_ship_owner_type = country
        is_disabled = no
        is_in_combat = yes
        exists = solar_system
        solar_system = {
            NOR = {
                is_within_borders_of = root
                any_neighbor_system = { is_within_borders_of = root }
            }
        }
        fleet_power >= root.trigger:fleet_power
    }
    # The engaged fleet does not tie down a second independent force.
    # Reuse the local-contact pass. Keep any incursion urgent regardless
    # of its size, and compare only a visible, free, regular formation.
    NOT = { any_controlled_fleet = {
        OR = {
            sh_local_contact = yes
            AND = {
                is_in_sensor_range_of_country = root
                is_cloaked = no
                is_ship_class = shipclass_military
                is_owned_by = prev
                is_leased = no
                is_alliance_fleet = no
                has_ship_owner_type = country
                is_disabled = no
                is_in_combat = no
                exists = solar_system
                OR = {
                    fleet_power >= root.trigger:fleet_power
                    # A split reserve in one system can still match us.
                    # Only the larger half needs to look for a partner.
                    AND = {
                        check_variable_arithmetic = {
                            which = trigger:fleet_power
                            multiply = 2
                            value >= root.trigger:fleet_power
                        }
                        solar_system = {
                            any_fleet_in_system = {
                                is_in_sensor_range_of_country = root
                                is_cloaked = no
                                NOT = { is_same_value = prevprev }
                                is_ship_class = shipclass_military
                                is_owned_by = prevprevprev
                                is_controlled_by = prevprevprev
                                is_leased = no
                                is_alliance_fleet = no
                                has_ship_owner_type = country
                                is_disabled = no
                                is_in_combat = no
                                check_variable_arithmetic = {
                                    which = trigger:fleet_power
                                    add = prevprev.trigger:fleet_power
                                    value >= root.trigger:fleet_power
                                }
                            }
                        }
                    }
                }
            }
        }
    } }
}
# Only a fresh disadvantage plus a concrete bilateral threat can switch
# on Stellar's strong readiness. It never stacks with our routine bias.
sh128_alarm = {
    has_country_flag = sh_defend
"""+rearm+"""
    any_neighbor_country = {
        sh128_disadvantage = yes
        prev = {
            OR = {
                has_country_flag = sh_incoming_claim@prev
                AND = {
                    has_country_flag = sh_hurt28_invaded@prev
                    NOT = { has_country_flag = sh_hurt28_relief@prev }
                }
            }
        }
    }
}
sh128_ship_bias = {
    sh_intel123_rearm = yes
    sh128_alarm = no
    sh132_dispatch = no
    sh149_muster = no
    sh149_after_truce = no
    # Ordinary military preference yields to a financial pause. The separate
    # same-neighbour alarm and an authenticated allied dispatch stay intact.
    NOT = { has_country_flag = sh_w30_hold }
    sh_posture42_hold = no
}
# An ordinary military assessment and a trend can come from the same
# neighbour. Only an actual alarm, fiscal hold or prior commitment takes
# precedence. The budget entries resolve ordinary overlaps independently.
sh159_clear = {
    is_same_value = root
    stellarai_managed_empire = yes
    sh161_defence_open = yes
    has_country_flag = sh_stellar79
    stellarai_economic_crisis = no
    stellarai_war_fleet_push = no
    any_neighbor_country = {
        root = { has_country_flag = sh_trend_posture@prev }
        sh159_front = { DAYS = 0 }
    }
}
sh159_patrol = {
    sh_trend_patrol = yes
    NOT = { has_country_flag = sh_trend_ports }
    sh159_clear = yes
    sh_posture42_hold = no
    sh128_alarm = no
    sh_mask80_stellar = no
    sh_mask80_route = yes
}
sh159_ports = {
    sh_trend_ports = yes
    NOT = { has_country_flag = sh_trend_patrol }
    sh159_clear = yes
    sh_posture42_hold = no
    sh128_alarm = no
    sh_mask80_stellar = no
    sh159_port_room = yes
}
sh_mask80_route = {
    has_country_flag = sh_stellar79
    stellarai_war_economy_sustainable = yes
    OR = { stellarai_food_navy = no has_resource = { type = food amount > 650 } }
    OR = { stellarai_mineral_navy = no has_resource = { type = minerals amount > 650 } }
}
# This file replaces the core route. Only the final collection installs
# the reserve budgets and replaces this closed admission gate.
sh166_bid_open = { always = no }
sh218_buffer_open = { always = no }
sh_front209_route = { always = no }
"""+refit_triggers(),
    }


def standalone_readiness(game, ws):
    meta=json.loads(read(game,'launcher-settings.json'))
    need(meta.get('gameId')=='stellaris' and meta.get('rawVersion')=='v4.6.2'
         and '(9281)' in meta.get('version',''),'Expected Stellaris 4.6.2 (9281)')
    stellar=subscription(ws,'3610149307','0.21.8','v4.6.2')
    need('name="Stellar AI"' in read(stellar,'descriptor.mod'),'Review Stellar name')
    eligible=block(read(stellar,'common/scripted_triggers/stellarai_planning_triggers.txt'),
                   'stellarai_managed_empire')
    need(compact(eligible)=='stellarai_managed_empire={is_ai=yesis_country_type=defaultis_nomadic=no'
                            'NOT={has_origin=origin_nomadic_purger}}','Review economic ownership')
    shared=shared_strategy(stellar)
    readiness=private_readiness(stellar)
    need(not shared.keys() & readiness.keys(),'Duplicate Stellar override')
    files={**shared, **readiness, STOCK:stock_fallback(game)}
    check_war_files(files)
    return files
