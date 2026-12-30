"""Reserve stock snapshots and STOP witnesses for the isolated RC43 observer."""
import re
from textwrap import indent

from check_engine_scopes import ASSIGN
from prepare_dpe46 import block, compact, masked, need, read
from prepare_eed80 import event_spans


def _terms(group):
    """Split direct predicates only. Keep comparisons and nested ORs intact."""
    body = masked(group).split('{', 1)[1].rsplit('}', 1)[0]
    parts = []
    depth = end = 0
    for match in ASSIGN.finditer(body):
        depth += (match[3] == '{') - bool(match[4])
        need(depth >= 0, 'Unbalanced reserve conditions')
        if not depth:
            parts.append(' '.join(body[end:match.end()].split()))
            end = match.end()
    need(parts and not depth and not body[end:].strip(), 'Incomplete reserve conditions')
    return parts


def _fail(key, condition):
    return (f'if = {{ limit = {{ {condition} }} '
            f'log = "SIHAI168 FAIL {key} country=[Root.GetName]" }}')


# Label predicates by their source keys, never by numeric thresholds.
_GATES = {
    'has_country_flag=sh_stellar79': 'sync', 'sh_028_active=yes': 'active',
    'is_at_war=no': 'at_war', 'recently_lost_war=no': 'recently_lost_war',
    'is_nomadic=no': 'is_nomadic', 'is_subject=no': 'is_subject',
    'used_naval_capacity_percent<': 'capacity',
    'OR={sh_mode30_civil=yessh166_edge_gap=yes}': 'policy',
    'has_resource={type=energyamount': 'energy_stock',
    'resource_income_compare={resource=energyvalue': 'energy_income',
    'resource_income_compare={resource=mineralsvalue': 'minerals_income',
    'OR={country_uses_food=no': 'food_income',
    'OR={country_uses_consumer_goods=no': 'consumer_goods_income',
    'OR={sh166_food=nosh166_needs_minerals=nohas_resource=': 'mixed_minerals',
    'OR={sh166_food=nosh166_needs_minerals=noresource_income_compare=': 'mixed_mineral_income',
    'has_country_flag=sh_mode30_valid': 'mode_invalid',
    'check_variable={which=sh_mode30value=': 'not_develop',
    'has_country_flag=sh_stage48_prepare': 'gap_not_prepare',
    'has_country_flag=sh_aim31_edge': 'gap_not_edge',
    'sh_d35_hold=no': 'hold', 'sh_peace39_clear=yes': 'peace',
    'sh_task290_live=no': 'task_live', 'sh_treasury=yes': 'gap_treasury',
}


def _material(term, edge):
    # The OR must actually fail, then identify the active material. Don't
    # report unselected alternatives as shortages.
    choices = []
    for branch in _terms(term):
        selector, test = _terms(branch)
        material = {'sh166_food': 'food', 'sh166_mineral': 'minerals',
                    'sh166_alloy': 'alloys'}[selector.split()[0]]
        need(material in test and selector.endswith(' = yes'), 'Review ship inputs')
        key = 'gap_'+material if edge else 'primary_'+material+'_income'
        choices.append(_fail(key, selector))
    need(len(choices) == 3, 'Review primary material choices')
    missing = 'gap_missing' if edge else 'primary_missing'
    yield 'if = {'
    yield '    limit = { NOT = { '+term+' } }'
    for i, choice in enumerate(choices):
        yield '    '+('else_' if i else '')+choice
    yield '    else = { log = "SIHAI168 FAIL '+missing+' country=[Root.GetName]" }'
    yield '}'


def _vetoes(term):
    for veto in _terms(term):
        if veto.startswith('has_country_flag = '):
            key = veto.split()[-1]
        elif veto.startswith('sh_risk46 ='):
            key = 'gap_risk'
        else:
            need(veto in ('sh_special_danger = yes', 'sh_rationing = yes'),
                 'Review reserve veto '+veto)
            key = veto.split()[0]
        yield _fail(key, veto)


def _yard_witness(source):
    """Explain a failed live check using progressively narrower sets of bases.

    All predicates in a step must hold at one base. An intact anchorage
    cannot mask an occupied shipyard. No station or fleet is modified.
    """
    if 'sh190_can_wait' not in source:
        return [_fail('yard', 'sh150_muster_yard = no')]
    site = block(block(source, 'sh190_can_wait'), 'any_owned_starbase')
    control, size, fleet, system, module = _terms(site)
    need([control, size, fleet, system] == [
        'is_controlled_by = root', 'has_starbase_size >= starbase_starport',
        'exists = fleet', 'exists = solar_system'] and
        module.startswith('OR = {') and 'beastport' in module and 'shipyard' in module,
        'Review reserve yard diagnostics')
    steps = [
        ('module', size+' '+module),
        ('control', control),
        ('objects', fleet+' '+system),
        ('disabled', 'fleet = { is_disabled = no }'),
        ('combat', 'fleet = { is_in_combat = no }'),
        ('relief', 'fleet = { NOT = { has_fleet_flag = sh_relief_site@root } }'),
        ('sensor', 'solar_system = { is_in_sensor_range_of_country = root }'),
    ]
    rules = ['if = {', '    limit = { sh150_muster_yard = no }']
    prefix = ''
    for i, (reason, term) in enumerate(steps):
        prefix += ' '+term
        clause = _fail('yard_'+reason, 'NOT = { any_owned_starbase = {'+prefix+' } }')
        rules.append('    '+('else_' if i else '')+clause)
    # This includes the extra system and border checks for beastports.
    # Never infer a particular hostile fleet from a failed system check.
    rules.extend(['    else = { log = "SIHAI168 FAIL yard_system country=[Root.GetName]" }', '}'])
    return rules


def _gate_names(source):
    names = dict(_GATES)
    if 'value:sh_net46|GOOD|consumer_goods|' in source:
        names['OR={country_uses_consumer_goods=no'] = 'consumer_goods_runway'
    return names


def _gates(source, plan, edge=False, section='sh166_room'):
    """Invert each actual requirement, preserving exemptions and the active material."""
    gates = _gate_names(source)
    for term in _terms(block(source, 'sh166_edge_gap' if edge else section)):
        if section == 'sh166_room' and not edge and term in ('sh190_safety = yes', 'sh190_income = yes'):
            yield from _gates(source, plan, section=term.split()[0])
            continue
        if term.startswith('NOR ='):
            yield from _vetoes(term)
            continue
        if term.startswith('OR = { AND ='):
            yield from _material(term, edge)
            continue
        shape = compact(term)
        names = [label for prefix, label in gates.items() if shape.startswith(prefix)]
        need(len(names) == 1, 'Review reserve requirement '+term)
        key = names[0]
        condition = 'NOT = { '+term+' }'
        if key == 'not_develop':
            # Don't evaluate an uninitialised state variable.
            condition = 'has_country_flag = sh_mode30_valid '+condition
        if key != 'policy':
            yield _fail(key, condition)
            continue
        # If neither branch admitted the bid, unpack the shared checks,
        # the exception, and the civil-only preparation veto.
        need(not edge, 'Unexpected policy fallback')
        prepare, = _terms(block(block(plan, 'sh_mode30_civil'), 'NOT'))
        need('sh_stage48_prepare' in prepare and 'sh_course48_short' in prepare,
             'Review civil preparation gate')
        yield 'if = {'
        yield '    limit = { '+condition+' }'
        yield '    log = "SIHAI168 FAIL policy country=[Root.GetName]"'
        yield '    '+_fail('prepare_short', prepare)
        for line in _gates(source, plan, edge=True):
            yield '    '+line
        yield '}'


def _stock(stage, choices, fleet_floor=None):
    """Read only the current ship input. Never overwrite a pre-existing variable."""
    branches = []
    for which, good, target in choices:
        prefix = f'SIHAI169 STOCK {stage} {good} {target}'
        # This is a stock snapshot, not proof that the engine read a budget.
        fleet = ''
        if good == 'alloys' and fleet_floor:
            fleet = f"""
    if = {{
        limit = {{ used_naval_capacity_percent < {fleet_floor} }}
        log = "SIHAI217 BASELINE {stage} below country=[Root.GetName]"
    }}
    else = {{ log = "SIHAI217 BASELINE {stage} met country=[Root.GetName]" }}"""
        unavailable = f'log = "{prefix} unavailable country=[Root.GetName]"'
        # Use the fleet observer's economy guard. An uninitialised ledger
        # can return zero even when the stockpile has not been read.
        branches.append(f"""if = {{
    limit = {{ {which} }}{fleet}
    if = {{
        limit = {{
            sh_028_active = yes
            NOT = {{ is_variable_set = sh169_stock }}
            OR = {{
                resource_expenses_compare = {{ resource = energy value > 0 }}
                resource_expenses_compare = {{ resource = minerals value > 0 }}
                resource_expenses_compare = {{ resource = food value > 0 }}
            }}
        }}
        set_variable = {{ which = sh169_stock value = value:sh_stock46|GOOD|{good}| }}
        if = {{
            limit = {{ is_variable_set = sh169_stock check_variable = {{ which = sh169_stock value >= 0 }} }}
            log = "{prefix} [This.sh169_stock] country=[Root.GetName]"
        }}
        else = {{ {unavailable} }}
        if = {{ limit = {{ is_variable_set = sh169_stock }} clear_variable = sh169_stock }}
    }}
    else = {{ {unavailable} }}
}}""")
    return '\nelse_'.join(branches)


def trace(events, source, plan, fleet_floor=None):
    """Keep STOP through END contiguous and sample before any monthly decision."""
    (start, end), = [(a, b) for key, kind, a, b in event_spans(events)
                     if key == 'sihaiwater.16602' and kind == 'country_event']
    review = events[start:end]
    marker = 'sh166_end = yes'
    new_material = 'SIHAI166 STOP material ' in review
    expected_stops = 4 if new_material else 3
    need('SIHAI168 ' not in events and 'SIHAI169 ' not in events and review.count(marker) == expected_stops,
         'Review reserve STOP cleanup')
    outer = block(review, r'OR(?=\s*=\s*\{\s*NOT\s*=)')
    tests = _terms(outer)
    need([compact(t) for t in tests] == [
        'NOT={has_global_flag=sh_runtime40_ready}', 'sh166_room=no', 'sh166_still=no',
        'sh150_muster_yard=no', 'AND={has_country_flag=sh166_savehas_country_flag=sh166_push}'],
        'Review monthly STOP predicates')
    extra = [_fail(key, tests[i]) for key,i in
             (('runtime',0), ('motive',2), ('overlap',4))]
    extra += _yard_witness(source)
    extra += ['if = {', '    limit = { '+tests[1]+' }',
              *('    '+line for line in _gates(source, plan)), '}']
    ready = [
        'if = { limit = { sh166_ready = yes } log = "SIHAI168 READY yes country=[Root.GetName]" }',
        'else = { log = "SIHAI168 READY no country=[Root.GetName]" }',
    ]
    # Do not infer the material at cancellation from a budget read months ago.
    alternatives, = _terms(block(source, 'sh166_ready'))
    choices = []
    for option in _terms(alternatives):
        which, threshold = _terms(option)
        match = re.fullmatch(r'has_resource=\{type=(food|minerals|alloys)amount>=(\d+)\}', compact(threshold))
        need(match and which.endswith(' = yes'), 'Review release stock threshold')
        choices.append((which, match[1], match[2]))
        ready.append('if = { limit = { '+which+' } log = "SIHAI168 MATERIAL '+
                     match[1]+' '+match[2]+' country=[Root.GetName]" }')
    need(len(ready) == 5, 'Review release stock choices')
    # The SAVE receipt is in .16601. A .16602 visit can release or end
    # the mandate immediately, so take the last sample before either action.
    opening = events[:start]
    save = '                    log = "SIHAI166 SAVE country=[Root.GetName]"'
    immediate = '    immediate = {'
    need(opening.count(save) == 1 and review.count(immediate) == 1,
         'Review reserve stock observation points')
    opening = opening.replace(save, save+'\n'+indent(_stock('save', choices, fleet_floor), ' '*20))
    sample = ('        if = {\n'
              '            limit = { has_country_flag = sh166_save NOT = { has_country_flag = sh166_push } }\n'
              +indent(_stock('review', choices, fleet_floor), ' '*12)+'\n        }')
    review = review.replace(immediate, immediate+'\n'+sample)
    stop_labels = ['changed', 'timeout', 'floor']
    if new_material:
        stop_labels.append('material')
    for label in stop_labels:
        site = 'log = "SIHAI166 STOP '+label+' country=[Root.GetName]"'
        before = site+(' }' if label == 'changed' else '')+'\n'
        anchors = re.findall(re.escape(before)+r'( +)'+re.escape(marker), review)
        need(len(anchors) == 1, 'Review STOP '+label)
        padding = anchors[0]
        anchor = before+padding+marker
        if label == 'changed':
            rows = extra
        elif label == 'timeout':
            # The same deadline also ends a normal five-month PUSH.
            rows = [
                'if = { limit = { has_country_flag = sh166_push } '
                'log = "SIHAI168 FAIL push_elapsed country=[Root.GetName]" }',
                'else = { log = "SIHAI168 FAIL save_elapsed country=[Root.GetName]" }',
            ]
            # Older packages tested readiness first. Only deadline-first
            # builds can legitimately expire with the stock target met.
            if review.index(site) < review.index('sh166_release = yes'):
                rows.insert(1, 'else_if = { limit = { sh166_ready = yes } '
                            'log = "SIHAI168 FAIL save_elapsed_ready country=[Root.GetName]" }')
        else:
            rows = ['log = "SIHAI168 FAIL '+label+' country=[Root.GetName]"']
        insert = ''.join(padding+line+'\n' for line in ready+rows)
        review = review.replace(anchor, before+insert+padding+marker)
    labels = re.findall(r'SIHAI168 FAIL (\w+) ', review)
    need(set(_gate_names(source).values()) <= set(labels) and len(labels) == len(set(labels))
         and review.count('{') == review.count('}'), 'Incomplete reserve observation')
    tail = events[end:]
    if 'id = sihaiwater.16607' in tail:
        (a, b), = [(a, b) for key, kind, a, b in event_spans(tail)
                   if key == 'sihaiwater.16607' and kind == 'country_event']
        final = tail[a:b]
        need(final.count(immediate) == 1 and final.count('SIHAI166 FINAL promote ') == 1,
             'Review final stock observation point')
        final = final.replace(immediate, immediate+'\n'+indent(_stock('final', choices, fleet_floor), ' '*8))
        tail = tail[:a]+final+tail[b:]
    return opening+review+tail


def _gather_sites():
    from prepare_inquiry95 import watch_gather_terms
    terms = watch_gather_terms()
    factors = {'security': '4', 'inquiry': '2.5'}
    need(list(terms) == list(factors), 'Review WATCH gather branches')
    for key, condition in terms.items():
        start = 'modifier = { '+condition+' '
        end = 'factor = '+factors[key]+' }'
        message = '"SIHAI166 BID '+key+' country=[This.Owner.GetName] target=[This.Target.GetName]"'
        yield start+end, start+'OR = { log = '+message+' always = yes } '+end


def trace_watch_gather(mod):
    # Eight peaceful strategies share one policy. Read its actual modifier
    # in network scope, after the predicates and before the original factor.
    from prepare_inquiry95 import POLICIES, treaty_gather_terms
    name = POLICIES+'/sihai_gather106.txt'
    source = read(mod, name)
    weight = block(block(source, 'sh106_gather'), 'weight')
    need((mod/name).stat().st_nlink == 1 and 'SIHAI166 BID ' not in source,
         'Review isolated WATCH operation policy')
    if 'sh166_blind_bid' not in masked(weight):
        return  # Earlier candidates have only the network preference.
    sites = list(_gather_sites())
    if 'sh211_pact_bid' in masked(weight):
        start = 'modifier = { '+treaty_gather_terms()+' '
        end = 'factor = 3 }'
        marker = 'OR = { log = "SIHAI211 BID claim [This.Owner.GetName] / [This.Target.GetName]" always = yes } '
        sites.append((start+end, start+marker+end))
    updated = weight
    for plain, observed in sites:
        need(weight.count(plain) == 1, 'Review WATCH gather factor')
        updated = updated.replace(plain, observed, 1)
    output = source.replace(weight, updated, 1)
    restored = output
    for plain, observed in sites:
        need(restored.count(observed) == 1, 'Misplaced WATCH gather witness')
        restored = restored.replace(observed, plain, 1)
    need(source.count(weight) == 1 and restored == source,
         'Unexpected changes outside WATCH gather factors')
    (mod/name).write_text(output, encoding='utf-8')


def trace_watch_networks(mod):
    """Record evaluations at the actual strategy, never replay its decision."""
    from prepare_inquiry95 import PEACE, STRATEGIES, watch_network_terms
    marker = 'AND = { '+watch_network_terms()+' }'
    # Same neutral OR as for budget reads. No extra weight, event or flag.
    witness = (' OR = { NOT = { owner = { timed_flag_days_left = { flag = sh166_watch value > 353 } } } '
               'log = "SIHAI166 WEIGH country=[This.Owner.GetName] target=[This.Target.GetName]" '
               'always = yes }')
    for file, names in PEACE.items():
        name = STRATEGIES+'/'+file
        source = read(mod, name)
        need((mod/name).stat().st_nlink == 1 and 'SIHAI166 WEIGH' not in source
             and source.count(marker) == len(names), 'Review isolated WATCH menu '+name)
        for strategy in names:
            network = block(block(source, strategy), 'network_weight')
            need(network.count(marker) == 1, 'Review WATCH placement '+strategy)
        (mod/name).write_text(source.replace(marker, marker[:-1]+witness+' }'), encoding='utf-8')


def _blocked(text, stage, checks, directed=False, *, prefix='SIHAI166'):
    # Observer only. Place the witnesses inside the branch that declined
    # the plan. No delayed lookup, extra poll, or inference from another AI.
    suffix = (r' country=\\[Root.GetName] target=\\[From.GetName]' if directed
              else ' country=[Root.GetName]')
    marker = 'log = "'+prefix+' '+stage+suffix+'"'
    need(text.count(marker) == 1, 'Review blocked bid '+stage)
    body = '\n'.join(checks).replace('SIHAI168 FAIL ', 'SIHAI170 BLOCK ')
    body = body.replace(' country=[Root.GetName]', suffix)
    need('SIHAI170 BLOCK ' in body and body.count('{') == body.count('}'),
         'Missing blocked bid evidence '+stage)
    body += '\nlog = "SIHAI170 DONE'+suffix+'"'
    return text.replace(marker, marker+'\n'+indent(body, ' '*16 if directed else ' '*12))


def _priority(mod):
    from prepare_reserve166 import ROUTE, channel_terms
    # Use the conditions from the player profile. Reject an older or
    # independently edited definition instead of diagnosing the wrong one.
    terms = list(channel_terms())
    expected = 'sh166_bid_open = { '+' '.join(term for _, term in terms)+' }'
    need(compact(block(read(mod, ROUTE), 'sh166_bid_open')) == compact(expected),
         'Review local Stellar admission conditions')
    return [_fail('route_'+label, 'NOT = { '+term+' }') for label, term in terms]


def _refresh_blocks(events, source, plan, priority):
    """Explain a declined day-two request at that check, before any later probe."""
    clauses = {
        'has_country_flag=sh166_push': 'no_push',
        'has_country_flag=sh166_deadline': 'no_deadline',
        'sh203_same_input=yes': 'material',
        'NOT={has_country_flag=sh166_save}': 'overlap',
        'NOT={has_country_flag=sh190_wait}': 'paused',
        'NOT={has_country_flag=sh166_rest}': 'rest',
        'sh166_floor=yes': 'floor',
        'sh166_still=yes': 'motive',
        'sh166_room=yes': 'accounts',
        'sh150_muster_yard=yes': 'yard',
    }
    reasons = []
    for term in _terms(block(source, 'sh166_push_live')):
        name = clauses.pop(compact(term), None)
        need(name, 'Review the refresh predicate '+term)
        if name == 'accounts':
            reasons.extend(['if = {', '    limit = { sh166_room = no }',
                            *('    '+line for line in _gates(source, plan)), '}'])
        elif name == 'yard':
            reasons.extend(_yard_witness(source))
        else:
            reasons.append(_fail(name, 'NOT = { '+term+' }'))
    need(not clauses, 'Missing refresh conditions '+str(clauses))
    events = _blocked(events, 'REFRESH ineligible', reasons, prefix='SIHAI199')
    return _blocked(events, 'REFRESH priority', priority, prefix='SIHAI199')


def _admission(events, source, plan):
    """Explain a valid annual motive that never reached SAVE or PUSH.

    No writes or retry. The original branch has already declined the bid.
    Do not label unrelated countries, missing motives, or the report callback
    (its own REVIEW record is already bound to a peer).
    """
    opening = block(events, r'if(?=\s*=\s*\{\s*limit\s*=\s*\{\s*NOT\s*=\s*\{\s*has_country_flag\s*=\s*sh166_rest\b)')
    need(compact(opening).startswith('if={limit={NOT={has_country_flag=sh166_rest}'
                                     'sh166_room=yessh150_muster_yard=yes}')
         and 'SIHAI166 DEFER priority' in opening, 'Review annual admission conditions')
    label = 'log = "SIHAI166 DEFER blocked country=[Root.GetName]"'
    # Use the actual order of the game's three mutually exclusive choices.
    # Keep the reason on the country, without naming an unverified target.
    frontier = ('sh166_frontier = { DAYS = 0 }' if 'sh166_frontier = { DAYS = 0 }' in opening
                else 'sh166_frontier = yes')
    motives = 'OR = { sh166_alert_live = yes sh_mask80_hidden = yes '+frontier+' }'
    need(compact(motives) in compact(opening), 'Review current annual motives')
    decline = """
        else_if = {
            limit = {
                is_same_value = from
                """ + motives + """
            }
            """ + label + """
        }"""
    reasons = [_fail('rest', 'has_country_flag = sh166_rest'),
               *_yard_witness(source),
               'if = {', '    limit = { sh166_room = no }',
               *('    '+line for line in _gates(source, plan)), '}']
    # Observe only a *new* mandate that the previous zero-loss condition
    # would have rejected. Put the receipt after the targeted handoff.
    if 'value:sh_net46|GOOD|consumer_goods|' in block(source,'sh190_safety'):
        marker = '                    sh166_annual_receipt = yes\n                }'
        need(opening.count(marker)==1, 'Review reserve admission handoff')
        recorded = opening.replace(marker, marker+"""
                if = {
                    limit = {
                        country_uses_consumer_goods = yes
                        resource_income_compare = { resource = consumer_goods value < 0 }
                        has_country_flag = sh166_deadline
                    }
                    if = {
                        limit = { has_country_flag = sh166_save NOT = { has_country_flag = sh166_push } }
                        log = "SIHAI265 COVER save country=[Root.GetName]"
                    }
                    else_if = {
                        limit = { has_country_flag = sh166_push NOT = { has_country_flag = sh166_save } }
                        log = "SIHAI265 COVER push country=[Root.GetName]"
                    }
                }""")
    else:
        recorded = opening
    return _blocked(events.replace(opening, recorded+decline, 1), 'DEFER blocked', reasons)


def _danger_vetoes(warning):
    """Inside REVIEW insufficient only, after the live contact check.

    Reuse the exact predicates in their original scopes. In particular, a
    pacifist may still have claims or invasion history, so report a failed
    alternatives group, never a veto inferred from one ethic.
    """
    # A current assessment uses today's horizon. Never leak an unbound
    # trigger parameter into the isolated event tracing that assessment.
    # Parameterised calls also use "= { ... }". Only the top-level
    # definition contains the predicates that this probe must mirror.
    from check_stellar79 import one
    definition = one(masked(warning), 'sh166_danger')
    strength, observer = _terms('trigger = { '+definition.replace('$DAYS$', '0')+' }')
    dated, exclusions, reasons = _terms(observer)
    need(strength in ('OR = { sh166_fleet = yes sh166_pressure = yes }',
                      'OR = { sh166_fleet = { DAYS = 0 } sh166_pressure = { DAYS = 0 } sh200_contest = { DAYS = 0 } }')
         and observer.startswith('prev = {') and dated == 'has_country_flag = sh143_navy@prev'
         and exclusions.startswith('NOR = {') and reasons.startswith('OR = {')
         and 'has_country_flag = sh_incoming_claim@prev' in reasons and 'is_pacifist = no' in reasons,
         'Review observer and neighbour conditions in sh166_danger')
    yield _fail('view_strength', 'from = { NOT = { '+strength+' } }')
    yield _fail('view_dated', 'from = { prev = { NOT = { '+dated+' } } }')
    keys = {'has_country_flag = sh_trend69_cut@prev':'loss',
            'has_non_aggression_pact = prev':'peace',
            'has_commercial_pact = prev':'trade',
            'has_research_agreement = prev':'research'}
    vetoes = _terms(exclusions)
    need(set(vetoes) == set(keys) and len(vetoes) == len(keys), 'Review bilateral exclusions')
    for veto in vetoes:
        yield _fail('view_'+keys[veto], 'from = { prev = { '+veto+' } }')
    yield _fail('view_reasons', 'from = { prev = { NOT = { '+reasons+' } } }')


def trace_local_alert(source, warning):
    """A matched alert only counts if none of the older danger paths suffices."""
    from check_stellar79 import one
    definition = one(masked(warning), 'sh166_pressure')
    observer, = _terms('trigger = { '+definition.replace('$DAYS$', '0')+' }')
    terms = _terms(observer)
    need(observer.startswith('prev = {') and terms[-2].startswith('OR = {')
         and terms[-1].startswith('relative_power = {'), 'Review local pressure scopes')
    paths = _terms(terms[-2])
    if len(paths)==3 and 'any_controlled_fleet' not in observer:
        return source
    old, local = paths[:-1], paths[-1]
    need(len(old)==3 and all(k in p for k,p in zip(
        ('sh_repeated_claim@prev', 'sh_hurt28_invaded@prev', 'has_rival = prev'),old))
        and 'any_controlled_fleet' in local and 'prevprev.trigger:fleet_power' in local,
        'Review independent military alarm paths')
    # Same scopes and same day as the live check. A prior trend or
    # a rival may explain the same alert even with a ship at the border.
    test = ('sh166_danger = { DAYS = 0 } NOR = { sh166_fleet = { DAYS = 0 } '
            'sh200_contest = { DAYS = 0 } prev = { OR = { '+' '.join(old)+' } } }')
    for peer,route in (('From','report'),('This','annual')):
        marker = r'log = "SIHAI166 ALERT country=\\[Root.GetName] target=\\['+peer+'.GetName]"'
        need(source.count(marker)==1, 'Review alert assignment '+route)
        condition = 'from = { '+test+' }' if peer=='From' else test
        label = marker.replace('SIHAI166 ALERT', 'SIHAI290 LOCAL '+route)
        pad = ' ' * (12 if peer=='From' else 4)
        source = source.replace(marker, 'if = { limit = { '+condition+' } '+label+' }\n'+pad+marker)
    return source


def trace_watch_followup(mod, gates, priority, yard):
    """One diagnostic snapshot. Keep the original peer, never a network pointer."""
    from prepare_inquiry95 import watch_network_terms
    name = 'common/scripted_effects/sihai_warning166.txt'
    source = read(mod, name)
    if 'sh166_report = {' in source:
        if 'sihaiwater.16605' in source:
            warning = read(mod, 'common/scripted_triggers/sihai_warning166.txt')
            source = trace_local_alert(source, warning)
            source = _blocked(source, 'REVIEW insufficient', _danger_vetoes(warning), directed=True)
        source = _blocked(source, 'REVIEW blocked', gates, directed=True)
        if yard:
            source = _blocked(source, 'REVIEW yard', yard, directed=True)
        if priority:
            source = _blocked(source, 'REVIEW priority', priority, directed=True)
    marker = r'log = "SIHAI166 WATCH country=\\[Root.GetName] target=\\[This.GetName]"'
    need(source.count(marker) == 2 and (mod/name).stat().st_nlink == 1
         and 'sihaiobserve166' not in source, 'Review the two WATCH sources')
    schedule = 'root = { country_event = { id = sihaiobserve166.1 days = 30 scopes = { from = prev } } }'

    def network(condition):
        return ('any_spynetwork = { exists = owner owner = { is_same_value = root } '
                'exists = target target = { is_same_value = from } '+condition+' }')

    # First observed obstacle, not a claim about what happened before or
    # after this day. A missing network may still be created later.
    eligibility = watch_network_terms()
    checks = [
        ('closed', 'NOT = { has_country_flag = sh166_watch@from }'),
        ('paused', 'has_country_flag = sh130_pause_fleet@from'),
        ('changed', 'NOT = { sh166_watch_live = { PEER = from } }'),
        ('reserved', 'has_country_flag = sh166_blind@from OR = { has_country_flag = sh120_reserved@from '
                     'has_country_flag = sh120_review@from }'),
        ('busy', 'is_running_espionage_operation = yes'),
        ('influence', 'NOT = { has_resource = { type = influence amount >= 20 } }'),
        ('energy_both', 'NOR = { has_resource = { type = energy amount >= 400 } has_monthly_income = { resource = energy value >= 4 } }'),
        ('energy_stock', 'NOT = { has_resource = { type = energy amount >= 400 } }'),
        ('energy_income', 'NOT = { has_monthly_income = { resource = energy value >= 4 } }'),
        ('funding', 'sh78_funded = no'),
        ('absent', 'NOT = { '+network('')+' }'),
        ('context', 'NOT = { '+network('sh114_context = yes')+' }'),
        ('personnel', 'NOT = { '+network('sh_probe28_station = yes')+' } sh79_post_spare = no'),
        ('excluded', 'NOT = { '+network(eligibility)+' }'),
        ('posting', network('NOT = { exists = leader }')),
        ('level', network('sh_probe28_station = yes is_spynetwork_level < 10')),
        ('power', network('sh_probe28_station = yes has_available_spy_power < 10')),
        ('ready', network('sh114_can_probe = yes')),
    ]
    def note(reason):
        return 'log = "SIHAI166 PATH '+reason+' country=[Root.GetName] target=[From.GetName]"'

    lines = [('else_if' if i else 'if')+' = { limit = { '+condition+' } '+note(reason)+' }'
             for i,(reason,condition) in enumerate(checks)]
    lines.append('else = { '+note('unknown')+' }')
    event = """namespace = sihaiobserve166
country_event = {
    id = sihaiobserve166.1
    is_triggered_only = yes
    hide_window = yes
    trigger = { sh_028_active = yes exists = from }
    immediate = {
        """+'\n        '.join(lines)+'\n    }\n}\n'
    need(event.count('{') == event.count('}'), 'Review WATCH follow-up predicates')
    with (mod/'events/sihaiobserve166.txt').open('x', encoding='utf-8') as f:
        f.write(event)
    (mod/name).write_text(source.replace(marker, marker+'\n                '+schedule), encoding='utf-8')


def render_reserve(mod, events):
    """Render the complete event file, also used to admit a native observer.

    The caller supplies the *uninstrumented* events. Resolve the conditions
    from this profile because the merged frontier and Stellar rules differ
    from the core. This function does not modify the profile.
    """
    folder = 'common/scripted_triggers/'
    source = read(mod, folder+'sihai_reserve166.txt')
    plan = read(mod, folder+'sihai_plan.txt')
    from prepare_reserve166 import BASELINE, ROUTE
    budget = read(mod, 'common/ai_budget/01_alloys_budget.txt')
    potential = compact(block(block(budget, 'alloys_expenditure_buffer'), 'potential'))
    floor = BASELINE if 'used_naval_capacity_percent>='+BASELINE in potential else None
    route = read(mod, ROUTE)
    if 'sh218_buffer_open' in route:
        need('sh166_alloy_save=yes' in potential
             and 'sh218_buffer_open=yes' in compact(block(route, 'sh166_alloy_save'))
             and 'used_naval_capacity_percent>='+BASELINE in compact(block(route, 'sh218_buffer_open')),
             'Review the shared alloy buffer threshold')
        floor = BASELINE
    output = trace(events, source, plan, floor)
    if 'sh166_bid_open' in events:
        output = _admission(output, source, plan)
        priority = _priority(mod)
        if 'sh210_refresh_span' in source:
            output = _refresh_blocks(output, source, plan, priority)
        for stage in ('DEFER priority', 'WAIT priority'):
            output = _blocked(output, stage, priority)
        if 'SIHAI166 FINAL priority ' in output:
            output = _blocked(output, 'FINAL priority', priority)
            output = _blocked(output, 'FINAL safety', list(_gates(source, plan, section='sh190_safety')))
            output = _blocked(output, 'FINAL income', list(_gates(source, plan, section='sh190_income')))
            output = _blocked(output, 'FINAL yard', _yard_witness(source))
        if 'sh190_can_wait' in source:
            yard = _yard_witness(source)
            income = list(_gates(source, plan, section='sh190_income'))
            for reason, checks in [('yard', yard), ('income', income), ('both', yard+income)]:
                output = _blocked(output, 'WAIT '+reason, checks)
    return output


def trace_duplicate_bid(mod):
    """Separate an existing budget from earlier reasons to decline a new bid."""
    slot = block(read(mod, 'common/scripted_triggers/sihai_mask80.txt'), 'sh_mask81_slot')
    if 'sh166_hidden' not in slot and 'sh166_deadline' not in slot:
        return
    # The enclosing event has already declined the proposal. If all the
    # earlier predicates hold, only the final exclusion can have failed.
    # Do not evaluate the ship or market budget again for diagnostics.
    *prior, exclusion = _terms(slot)
    legacy = ('NAND={has_country_flag=sh166_hiddenused_naval_capacity_percent<0.85'
              'OR={sh166_save_live=yessh166_push_live=yes}sh166_bid_open=yes}')
    if 'sh166_deadline' in slot:
        source = read(mod, 'common/scripted_triggers/sihai_reserve166.txt')
        claim = compact(block(source, 'sh194_naval_first'))
        expected = claim.replace('sh194_naval_first=', 'NAND=', 1)
    else:
        expected = legacy
    need(len(prior) == 3 and compact(exclusion) == expected,
         'Review covert preparation and standby arbitration')
    for path, note, extra in (
            ('events/sihai_plan.txt', '81 MASK annual preempted', ''),
            ('events/sihai_mask80.txt', '99 MASK preempted', 'sh_mask80_ready = yes ')):
        anchor = 'log = "SIHAI'+note+'"'
        body = read(mod, path)
        need(body.count(anchor) == 1 and body.count('sh_mask81_slot') == 1
             and body.index('sh_mask81_slot') < body.index(anchor)
             and 'SIHAI166 RETAIN' not in body and (mod/path).stat().st_nlink == 1,
             'Review the hidden plan refusal in '+path)
        witness = '''
                if = {
                    limit = { '''+extra+' '.join(prior)+''' }
                    if = {
                        limit = { has_country_flag = sh166_save }
                        log = "SIHAI166 RETAIN save country=[Root.GetName]"
                    }
                    else_if = {
                        limit = { has_country_flag = sh166_push }
                        log = "SIHAI166 RETAIN push country=[Root.GetName]"
                    }
                }'''
        (mod/path).write_text(body.replace(anchor, anchor+witness), encoding='utf-8')


def trace_push_delivery(mod, start):
    # Reuse the real on_ship_built callback. No tally on the country, no
    # new poll and no inference about who commissioned the completed hull.
    path = mod/'events/sihai_watch120.txt'
    text = read(mod, 'events/sihai_watch120.txt')
    refit = masked(read(mod, 'common/scripted_triggers/sihai_refit.txt'))
    # Pre-209 observers have neither definition. Never pair a widened
    # ownership test with the old age test, which admits grown fauna.
    pair = [len(re.findall(r'(?m)^'+key+r'\s*=\s*\{', refit))
            for key in ('sh_front209_own', 'sh_front209_new_hull')]
    need(pair in ([0, 0], [1, 1]), 'Review national ship delivery triggers')
    own = 'sh_refit28_own = { COUNTRY = root.owner }'
    audience = 'OR = { has_country_flag = sh_mask80_cast has_country_flag = sh_any_assessment }'
    before = '        if = { limit = { owner = { has_country_flag = sh_mask80_cast } } log = "SIHAI120 NAVY built'
    marker = 'log = "SIHAI147 OBS ready"'
    need(text.count(audience) == text.count(before) == 1 and
         text.split(before)[0].count(own) == 1 and
         start.count(marker) == 2 and 'SIHAI199 ' not in start+text,
         'Review campaign marker and ship delivery callback')
    receipt = '''        if = {
            limit = {
                owner = {
                    has_country_flag = sh166_push
                    has_country_flag = sh166_deadline
                    is_at_war = no
                    NOR = { has_country_flag = sh166_rest has_country_flag = sh166_save has_country_flag = sh190_wait }
                }
                sh_refit68_new_hull = yes
            }
            log = "SIHAI199 HULL completed country=[Root.Owner.GetName]"
        }
'''
    text = text.replace(audience, audience[:-1]+'has_country_flag = sh166_push }')
    if pair[0]:
        # Keep the two original counters on their original hull set, even
        # when a covert empire is also mobilising. Leave the loss event alone.
        ship = block(text, 'ship_event')
        trigger = block(ship, 'trigger')
        actions = block(ship, 'immediate')
        need(own in trigger and before in actions and actions.count('SIHAI123 NAVY built ') == 1,
             'Review existing national ship counters')
        admitted = '''OR = {
            sh_refit28_own = { COUNTRY = root.owner }
            AND = {
                owner = { has_country_flag = sh166_push }
                sh_front209_own = { COUNTRY = root.owner }
            }
        }'''
        receipt = receipt.replace('sh_refit68_new_hull = yes', 'sh_front209_new_hull = yes')
        old = actions.split('{', 1)[1].rsplit('}', 1)[0].lstrip('\n').rstrip()
        revised = ('    immediate = {\n'+receipt+'        if = {\n'
                   '            limit = { '+own+' }\n'+indent(old, '    ')+'\n        }\n    }')
        text = text.replace(ship, ship.replace(trigger, trigger.replace(own, admitted))
                                      .replace(actions, revised))
    else:
        text = text.replace(before, receipt+before)
    path.write_text(text, encoding='utf-8')
    (mod/'events/sihai_start.txt').write_text(
        start.replace(marker, marker+'\n        log = "SIHAI199 OBS ready"'), encoding='utf-8')


def instrument(mod):
    start = read(mod, 'events/sihai_start.txt')
    if 'SIHAI COLLECTION 1.1.0 RC43"' not in start:
        return
    name = 'events/sihai_reserve166.txt'
    need(mod.name == 'sihai_collection_462' and not mod.is_symlink()
         and 'SIHAI147 OBS ready' in start and (mod/name).stat().st_nlink == 1,
         'Require an isolated decision observer')
    triggers = 'common/scripted_triggers/'
    events = read(mod, name)
    if 'id = sihaiwater.16606' in events:
        trace_push_delivery(mod, start)
    output = render_reserve(mod, events)
    if 'sh166_uncertain' in read(mod, triggers+'sihai_warning166.txt'):
        source = read(mod, triggers+'sihai_reserve166.txt')
        plan = read(mod, triggers+'sihai_plan.txt')
        priority = _priority(mod) if 'sh166_bid_open' in events else []
        trace_watch_networks(mod)
        trace_watch_gather(mod)
        yard = _yard_witness(source) if 'sh190_can_wait' in source else []
        trace_watch_followup(mod, _gates(source, plan), priority, yard)
        trace_duplicate_bid(mod)
    (mod/name).write_text(output, encoding='utf-8')
