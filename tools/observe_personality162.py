"""Read the actual assessment and the following annual choice, without making another draw."""
from prepare_dpe46 import block, compact, need


def _field(site, key, cases, default):
    peer = 'From' if site == 'VIEW' else 'Prev'
    def log(tag):
        return (f'log = "SIHAI162 {site} {key} {tag} '
                f'[This.GetName] / [{peer}.GetName]"')
    parts = [('if' if i == 0 else 'else_if')+' = { limit = { '+guard+' } '+log(tag)+' }'
             for i,(tag,guard) in enumerate(cases)]
    return '\n'.join(parts+['else = { '+log(default)+' }']).replace('[', r'\\[')


def _identity(site):
    return [
        _field(site, 'ethic', (
            ('fanatic_military','is_fanatic_militarist = yes'),
            ('military','is_militarist = yes'),
            ('fanatic_peace','is_fanatic_pacifist = yes'),
            ('peace','is_pacifist = yes')), 'other'),
        _field(site, 'authority', (
            ('democracy','is_democratic_authority = yes'),
            ('command','OR = { is_imperial_authority = yes is_dictatorial_authority = yes }')),
            'other'),
        _field(site, 'civic', [('navy','OR = { has_valid_civic = civic_distinguished_admiralty '
                                'has_valid_civic = civic_nationalistic_zeal }')], 'other'),
    ]


def _view(route):
    # Extract non-ethic prerequisites from the actual country rule. Test
    # FROM against its own bilateral conditions, never another neighbour's.
    rule = block(route,'sh_intel123_rearm')
    ethics = 'is_militarist = yes'
    peer = 'any_neighbor_country = { sh128_pair = yes }'
    need(rule.count(ethics) == rule.count(peer) == 1, 'Review ordinary defence assessment')
    common = rule[rule.index('{')+1:-1].replace(ethics,'').replace(peer,'').strip()
    alarm = block(block(block(route,'sh128_alarm'), 'any_neighbor_country'), 'prev')
    threat = alarm[alarm.index('{')+1:-1].strip().replace('@prev','@from')
    bias = block(route,'sh128_ship_bias')
    need('sh_intel123_rearm = yes' in bias and 'sh128_alarm = no' in bias and
         threat.count('@from') == 3, 'Review claims and commitments')
    free = bias[bias.index('sh128_alarm = no')+len('sh128_alarm = no'):-1].strip()
    fields = [
        _field('VIEW','tier', (
            ('behind','relative_power = { who = from category = fleet value < equivalent }'),
            ('even','relative_power = { who = from category = fleet value = equivalent }')),
            'ahead'),
        *_identity('VIEW'),
        _field('VIEW','eligible', (
            ('pair_blocked','NOT = { from = { sh128_pair = yes } }'),
            ('country_blocked','NOT = { '+common+' }')), 'shared'),
        _field('VIEW','threat',[('yes',threat)],'no'),
        _field('VIEW','free',[('yes',free)],'no'),
        # The national budget may react to a different neighbour.
        _field('VIEW','country', (
            ('ports','sh159_ports = yes'), ('patrol','sh159_patrol = yes'),
            ('alarm','sh128_alarm = yes'), ('routine','sh128_ship_bias = yes')), 'none')
    ]
    return ('if = {\n    limit = { is_neighbor_of = from '
            'sh_trend_fresh = { PEER = from INTEL = relative_fleet } }\n'
            +'\n'.join(fields)+'\n}')


def _year(choice):
    # PREV is the actual neighbour. Observe before any branch writes flags.
    cases = {
        'site': 'sh159_port_room = yes',
        'yard': 'sh161_patrol_room = yes',
        'evidence': 'OR = { has_country_flag = sh_lost_to@prev has_country_flag = sh_repeated_claim@prev }',
        'loss': 'has_country_flag = sh_trend69_cut@prev',
        'race': 'has_country_flag = sh_trend69_race@prev',
        'front': 'has_country_flag = sh_edge_gap has_country_flag = sh_edge_check@prev',
        'economy': 'sh_trend_fresh = { PEER = prev INTEL = intel_economy_relative_power } '
                   'sh_trend_still_down = { PEER = prev AXIS = economy }',
        'breach': 'has_country_flag = sh_home_breached',
    }
    draw = compact(block(choice, 'random_list'))
    expected = dict(cases, site='sh159_port_room = no', yard='sh161_patrol_room = no',
                    evidence=cases['evidence'].replace('OR =','NOR ='))
    need(draw.count('modifier={factor=') == 10 and
         all(compact(expr) in draw for expr in expected.values())
         and 'OR={is_democratic_authority=yesis_pacifist=yes}' in draw
         and 'factor=1.55is_militarist=yes' in draw and 'factor=1.6is_pacifist=yes' in draw,
         'Review annual personality factors')
    fields = [_field('YEAR','baseline', (
        ('lead','has_country_flag = sh_trend_fleet_slip@prev'),
        ('even','has_country_flag = sh_trend_fleet_gap@prev')), 'unknown'), *_identity('YEAR')]
    fields.extend(_field('YEAR',key,[('yes',expr)],'no') for key,expr in cases.items())
    return '\n'.join(fields)


def instrument(mod):
    common = mod/'common'
    route = (common/'scripted_triggers/sihai_mask80_route.txt').read_text(encoding='utf-8-sig')
    military = common/'scripted_effects/sihai_military.txt'
    trend = common/'scripted_effects/sihai_trend.txt'
    start = mod/'events/sihai_start.txt'
    assessment = block(military.read_text(), 'sh_assess_visible')
    choice = block(trend.read_text(), 'sh_trend_defence')
    at = 'sh_trend_observe = yes'
    draw = 'random_list = {'
    need('sh_date_assessment = yes\n        '+at in assessment and
         'root={random_list={' in compact(choice) and choice.count(draw)==1,
         'Review the current observer and neighbour scopes')
    for path, marker, addition, before, count in (
            (military, at, _view(route), False, 1),
            (trend, draw, _year(choice), True, 1),
            (start, 'log = "SIHAI147 OBS ready"', 'log = "SIHAI162 OBS ready"', False, 2)):
        original = path.read_text()
        need('SIHAI162 ' not in original and original.count(marker) == count and
             addition.count('{') == addition.count('}'), 'Review assessment site '+path.name)
        replacement = addition+'\n'+marker if before else marker+'\n'+addition
        path.write_text(original.replace(marker, replacement), encoding='utf-8')
