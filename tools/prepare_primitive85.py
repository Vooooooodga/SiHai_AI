"""Private First Contact investigation for the 15-entry 4.6.2 run."""
import re

from prepare_dpe46 import block, compact, masked, need, read
from prepare_eed80 import event_spans
from prepare_owners80 import PREFIX, spans


def prepare(game, entries, order):
    """Trace early-space selection and the separate Communion transition."""
    need(len(order) == 15, 'Use the full collection for primitive tracing')
    rel = 'common/scripted_effects/pre_ftl_scripted_effects.txt'
    source = entries[PREFIX + rel].decode('utf-8')
    effect = block(source, 'set_pre_ftl_age_effect')
    need(effect == block(read(game, rel), 'set_pre_ftl_age_effect'),
         'Review modified primitive age effect')
    anchor = '\t\t\t\tearly_space_age = {\n\t\t\t\t\tchange_government = {\n\t\t\t\t\t\tauthority = random'
    need(effect.count(anchor) == 1 and effect.index('is_gestalt = no') < effect.index(anchor)
         and compact(effect[effect.index(anchor):]).startswith(compact("""
             early_space_age = { change_government = {
                 authority = random
                 civics = { civic = civic_increasing_urbanization civic = civic_atmospheric_pollution }
             }""")), 'Review early-space government selection')
    # A single header records the existing authority. Only present ethics,
    # unexpected civic gaps and relevant prior event flags add log lines.
    lines = ['switch = {', '\ttrigger = has_authority']
    for key in ('auth_democratic', 'auth_oligarchic', 'auth_dictatorial', 'auth_imperial',
                'auth_corporate', 'auth_hive_mind', 'auth_machine_intelligence', 'default'):
        lines.append('\t' + key + ' = { log = "SIHAI85 PREFTL early_space '
                     + key + '" }')
    lines.append('}')
    ethics = re.findall(r'(?m)^(ethic_\w+)\s*=\s*\{', masked(read(game, 'common/ethics/00_ethics.txt')))
    need(len(ethics) == 25 and 'ethic_gestalt_consciousness' in ethics, 'Review 4.6.2 ethics')
    checks = [('has_ethic = ' + k, k) for k in ethics if k != 'ethic_gestalt_consciousness']
    checks.append(('has_origin = origin_default_pre_ftl', 'default primitive origin'))
    checks += [('NOT = { has_valid_civic = ' + k + ' }', 'missing ' + k)
               for k in ('civic_increasing_urbanization', 'civic_atmospheric_pollution')]
    checks += [('has_country_flag = ' + k, k) for k in (
        'primitives_politics', 'mem_primitives_religion', 'triggered_crate_expectations',
        'triggered_heaven_ladder', 'triggered_suspicious_prophet', 'organic_singularity_communion')]
    for test, label in checks:
        lines.append('if = { limit = { ' + test + ' } log = "SIHAI85 PREFTL ' + label + '" }')
    at = source.index(effect) + effect.index(anchor) + anchor.index('change_government')
    probe = ('\n' + '\t' * 5).join(lines + [''])
    changed = source[:at] + probe + source[at:]
    list(spans(masked(changed)))
    entries[PREFIX + rel] = changed.encode('utf-8')
    print('Private pre-FTL trace before change_government at line', changed.count('\n', 0, at + len(probe)) + 1)

    rel = 'events/first_contact_dlc_situation_events.txt'
    source = entries[PREFIX + rel].decode('utf-8')
    hits = [(i, j) for k, kind, i, j in event_spans(source)
            if k == 'preftl.2160' and kind == 'situation_event']
    need(len(hits) == 1, 'Review Communion event')
    i, j = hits[0]
    event = source[i:j]
    transition = ('\t\t\t\tshift_ethic = ethic_gestalt_consciousness\n'
                  '\t\t\t\tchange_government = {\n\t\t\t\t\tauthority = auth_hive_mind\n'
                  '\t\t\t\t\tremove_invalid_civics = yes\n\t\t\t\t\tcivics = random\n\t\t\t\t}')
    need(event in read(game, rel) and event.count(transition) == 1 and
         'target.owner = {\n' + transition + '\n\t\t\t\tspecies = {' in event,
         'Review Communion government and species conversion order')
    before = ('\t\t\t\tif = { limit = { is_country_type = primitive is_gestalt = no '
              'is_hive_empire = no is_machine_empire = no has_origin = origin_default_pre_ftl '
              'has_civic = civic_landed_nobility has_civic = civic_flat_world_theory } '
              'log = "SIHAI85 PREFTL communion before regular feudal" } '
              'else = { log = "SIHAI85 PREFTL communion before other" }')
    after = ('\t\t\t\tif = { limit = { is_gestalt = yes is_hive_empire = yes } '
             'log = "SIHAI85 PREFTL communion after gestalt hive" } '
             'else_if = { limit = { is_gestalt = yes } log = "SIHAI85 PREFTL communion after gestalt nonhive" } '
             'else_if = { limit = { is_hive_empire = yes } log = "SIHAI85 PREFTL communion after individual hive" } '
             'else = { log = "SIHAI85 PREFTL communion after individual nonhive" }')
    revised = event.replace(transition, before + '\n' + transition + '\n' + after)
    entries[PREFIX + rel] = (source[:i] + revised + source[j:]).encode('utf-8')
