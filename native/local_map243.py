"""One observer slot per AI in an isolated new game. No fleet or site nominations."""
from prepare_dpe46 import block, compact, need, read

START = 'events/sihai_start.txt'
CLEAR = 'common/scripted_effects/sihai_survey.txt'
SLOTS = '0123456789abcdefghijklmnopqrstuv'
AUTH = {'survey-control':'shvc', 'survey-once':'shvt', 'control':'shbc', 'once':'shbt'}

# Do not overlap the next 30-day pulse even if expiry runs after that pulse.
# A missing sample is preferable to combining bits from two frontiers.
LIFE = 29

# sh238_prospect also looks for an adjacent controlled base. In this
# experiment that base is already the origin of the traversal. Repeat
# only its planet predicate and verify it against the actual player mod.
WORLD = """any_system_planet = {
                is_in_sensor_range_of_country = root
                is_surveyed = { who = root status = yes }
                has_owner = no is_colony = no is_under_colonization = no
                is_terraforming = no is_colonizable = yes
                habitability = { who = root.species value >= 0.35 }
            }"""


PULSE = 'events/sihai.txt'


def pulse(mod):
    """Add a local observation to existing country pulses only in the experiment."""
    tests = read(mod, 'common/scripted_triggers/sihai_survey.txt')
    prospect = block(tests, 'sh238_prospect')
    habitat = block(tests, '^sh249_habitat')
    need('sh249_habitat=yes' in compact(prospect) and 'exists=root.species' in compact(habitat) and
         compact(block(habitat, 'any_system_planet')) == compact(WORLD),
         'Review the visible colony prospect before taking a local sample')
    survey = read(mod, 'events/sihai_survey.txt')
    need('sh234_search' not in survey and 'sh234_scout' not in survey and
         'sh234_charted = yes' in survey and 'flag = sh_chart28_mine@root' in survey and
         'is_surveyed = { who = root status = yes }' in survey,
         'Keep ordinary completion evidence')
    hulls = 'common/ship_sizes/00_ship_sizes.txt'
    need(not (mod/'common/scripted_actions/sihai_survey234.txt').exists()
         and (not (mod/hulls).exists() or 'sh234_survey' not in read(mod,hulls)),
         'Use a new local collection without ship nominations')
    events = read(mod,PULSE)
    need('sh243_' not in events and 'sh234_survey_next' not in events, 'Unexpected survey pulse')
    for number, anchor, extra in (
        (1,'        sh_d35_init = yes',
         '\n        if = { limit = { years_passed < 1 } sh243_observe = yes }'),
        (6,'            limit = { sh_active = yes }\n            # Retire only in-flight construction observations on handoff.',
         None)):
        original = block(events, r'country_event(?=\s*=\s*\{\s*id\s*=\s*sihaiwater\.'+str(number)+r'\b)')
        need(original.count(anchor)==1, 'Unexpected local observation anchor '+str(number))
        changed = anchor+extra if extra else anchor.replace('\n', '\n            sh243_observe = yes\n')
        events = events.replace(original,original.replace(anchor,changed))
    return events


def _flag(kind, key):
    return f'set_timed_{kind}_flag = {{ flag = {key}$PAIR$ days = {LIFE} }}'


def _bits(var, prefix):
    # Emit high to low. Scratch variables belong to this star for one
    # synchronous evaluation. A later observer starts from zero.
    return ''.join(f"""
        if = {{
            limit = {{ check_variable = {{ which = {var} value >= {bit} }} }}
            {_flag('star', prefix+letter)}
            subtract_variable = {{ which = {var} value = {bit} }}
        }}""" for letter, bit in zip('edcba', (16,8,4,2,1)))


def _sample(arm):
    survey = arm.startswith('survey-')
    habitat = '' if survey else f"""
        if = {{
            limit = {{
                exists = root.species
                {WORLD}
            }}
            {_flag('star','shlh')}
        }}
        else_if = {{
            limit = {{
                check_variable = {{ which = sh243_unknown value = 0 }}
                check_variable = {{ which = sh243_risk value = 0 }}
                root = {{ sh249_seeking = yes }}
                sh250_route = yes
            }}
            {_flag('star','shli')}
        }}"""
    # Geography is sampled before applying the observer's personality.
    # Do not change the survey policy or show scouts any planet values.
    outward = '' if survey else ' has_country_flag = sh_temper31_outward'
    # A known route beyond sensor range conveys no ownership or threat.
    # Entirely unknown exits are invisible even as a count or risk bit.
    return f"""
sh243_place = {{
    set_variable = {{ which = sh243_own value = 0 }}
    set_variable = {{ which = sh243_out value = 0 }}
    set_variable = {{ which = sh243_unknown value = 0 }}
    set_variable = {{ which = sh243_risk value = 0 }}
    every_neighbor_system = {{
        limit = {{ has_hyperlane_to = prev }}
        if = {{
            limit = {{ is_in_sensor_range_of_country = root }}
            if = {{
                limit = {{ is_owned_by = root }}
                prev = {{ change_variable = {{ which = sh243_own value = 1 }} }}
            }}
            else = {{
                prev = {{ change_variable = {{ which = sh243_out value = 1 }} }}
            }}
            if = {{
                limit = {{
                    OR = {{
                        hostile_military_power = {{ who = root safety_buffer = yes value > 0 }}
                        # Occupation changes the safety of an approach,
                        # even if the border and visible fleets did not move.
                        AND = {{
                            is_owned_by = root
                            exists = starbase
                            starbase = {{ NOT = {{ is_controlled_by = root }} }}
                        }}
                        AND = {{
                            exists = owner
                            NOT = {{ is_owned_by = root }}
                            owner = {{
                                has_communications = root
                                root = {{
                                    OR = {{
                                        has_country_flag = sh_incoming_claim@prev
                                        has_country_flag = sh_defend@prev
                                    }}
                                    NOR = {{
                                        has_truce = prev has_defensive_pact = prev
                                        has_non_aggression_pact = prev is_in_federation_with = prev
                                    }}
                                }}
                            }}
                        }}
                    }}
                }}
                prev = {{ set_variable = {{ which = sh243_risk value = 1 }} }}
            }}
        }}
        else_if = {{
            limit = {{ root = {{ intel_level = {{ level >= low system = prev }} }} }}
            prev = {{ set_variable = {{ which = sh243_unknown value = 1 }} }}
        }}
    }}
    if = {{
        limit = {{
            check_variable = {{ which = sh243_own value > 0 }}
            check_variable = {{ which = sh243_own value < 32 }}
            check_variable = {{ which = sh243_out value < 32 }}
        }}
        {_bits('sh243_own','shl')}
        {_bits('sh243_out','shn')}
        if = {{
            limit = {{ check_variable = {{ which = sh243_unknown value > 0 }} }}
            {_flag('star','shlu')}
        }}
        if = {{
            limit = {{ check_variable = {{ which = sh243_risk value > 0 }} }}
            {_flag('star','shlr')}
        }}{habitat}
        {_flag('star','shlo')}
    }}
    clear_variable = sh243_own
    clear_variable = sh243_out
    clear_variable = sh243_unknown
    clear_variable = sh243_risk
}}

sh243_sample = {{
    if = {{
        limit = {{ OR = {{ is_pacifist = yes is_xenophobe = yes }} }}
        {_flag('country','shps')}
    }}
    if = {{
        limit = {{ OR = {{ sh229_tool_post = yes is_militarist = yes{outward} }} }}
        {_flag('country','shpe')}
    }}
    if = {{
        limit = {{ has_country_flag = sh_recent_defeat }}
        {_flag('country','shpd')}
    }}
    every_owned_starbase = {{
        limit = {{ is_controlled_by = root exists = solar_system }}
        solar_system = {{
            if = {{
                limit = {{ is_owned_by = root }}
                every_neighbor_system = {{
                    limit = {{
                        has_hyperlane_to = prev is_in_sensor_range_of_country = root
                        NOT = {{ has_star_flag = shlo$PAIR$ }}
                    }}
                    if = {{
                        limit = {{
                            has_owner = no
                            is_surveyed = {{ who = root status = {'no' if survey else 'yes'} }}
                            sh_chart28_open = yes
                        }}
                        sh243_place = {{ PAIR = $PAIR$ }}
                    }}
                }}
            }}
        }}
    }}
    {_flag('country', AUTH[arm])}
    set_timed_country_flag = {{ flag = sh243_sampled days = {LIFE} }}
}}
"""


def overlay(mod, start, clear, load, run, arm):
    """Called after stage_frontier adds its single-session trial guard."""
    begin = 'set_timed_global_flag = { flag = sh233_trial days = 18000 }'
    need(arm in AUTH and len(run) == 16 and run.isascii() and run.isdecimal()
         and start.count(begin) == start.count(load) == 1
         and 'sh243_' not in start+clear and 'sh233_used_' not in start+clear,
         'Expected a clean local perception trial')
    need('sh234_survey_next' not in clear and 'sh234_chosen' not in clear,
         'Unexpected legacy survey reference')
    # A permanent assignment is not a permit. Lost countries never free their slot.
    dispatch, revoke = [], []
    for i, letter in enumerate(SLOTS):
        suffix = letter+'_'+run
        tag = AUTH[arm]+suffix
        need(len(tag) == 22 and tag not in clear+start, 'Unexpected map key')
        revoke.extend('remove_country_flag = '+label+suffix for label in (AUTH[arm],'shps','shpe','shpd'))
        dispatch.append(rf"""
            {'if' if not i else 'else_if'} = {{
                limit = {{
                    OR = {{
                        has_country_flag = sh243_actor_{letter}
                        NOR = {{ has_country_flag = sh243_registered has_global_flag = sh233_used_{letter} }}
                    }}
                }}
                if = {{
                    limit = {{ NOT = {{ has_country_flag = sh243_registered }} }}
                    set_global_flag = sh233_used_{letter}
                    set_country_flag = sh243_actor_{letter}
                    set_country_flag = sh243_registered
                    if = {{
                        limit = {{ has_country_flag = sh243_actor_{letter} has_global_flag = sh233_used_{letter} }}
                        log = "SIHAI243 ACTOR {run} {letter} \\[Root.GetName]"
                    }}
                }}
                if = {{
                    limit = {{ has_country_flag = sh243_actor_{letter} has_global_flag = sh233_used_{letter} }}
                    sh243_sample = {{ PAIR = {suffix} }}
                }}
            }}""")
    # Start no new 29-day permit in the last month of the trial. On a
    # reload, all actors lose authority even if their star bits still exist.
    start = start.replace(begin, begin+'\n            set_timed_global_flag = { flag = sh243_open days = 17970 }')
    cleanup = '\n            '.join(revoke)
    start = start.replace(load, load+f"""
        remove_global_flag = sh233_trial
        remove_global_flag = sh243_open
        every_country = {{
            remove_country_flag = sh243_sampled
            {cleanup}
        }}""")
    entry = """sh243_observe = {
    if = {
        limit = {
            has_global_flag = sh233_trial has_global_flag = sh243_open
            is_same_value = root is_multiplayer = no is_ironman = no
            sh234_eligible = yes has_country_flag = sh_stellar79
            NOT = { has_country_flag = sh243_sampled }
        }""" + ''.join(dispatch) + """
            else_if = {
                limit = { NOT = { has_global_flag = sh233_full } }
                set_global_flag = sh233_full
                log = "SIHAI243 FULL"
            }
    }
}"""
    result = {START:start, PULSE:pulse(mod)}
    sample = _sample(arm)
    if not arm.startswith('survey-'):
        import site_receipts246 as site
        result[START] = start.replace(begin,begin+f'\n            log = "SIHAI246 READY {run}"')
        result[site.SETTLE], sample = site.wire(read(mod,site.SETTLE),sample,SLOTS,run)
    result[CLEAR] = clear+'\n'+entry+'\n'+sample
    return result
