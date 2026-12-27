"""Log directed claims and war leaders in the isolated observer copy only."""
from pathlib import Path
import re

from prepare_dpe46 import block, compact, masked, need, read


# 4.6.2 on_claim_system gives the claimant and the owner of one or more
# claimed systems. Use .198's existing contact, identity and difficulty
# checks. Filter out the human branch; do not touch the .135 spending gate.
_CLAIM = """        if = {
            limit = { sh_028_active = yes }
            log = "SIHAI147 PAIR claim [Root.GetName] / [From.GetName]"
        }
"""

# on_war_beginning fires once per participant, FROM is the war. Count only
# the attacking leader's callback. In a proxy war this may not be the sponsor.
_WAR = """        if = {
            limit = { from = { is_scope_type = war } }
            if = {
                limit = { exists = from.attacker exists = from.defender }
                if = {
                    limit = {
                        is_same_value = from.attacker
                        NOT = { is_same_value = from.defender }
                        from = { is_war_participant = { who = root side = attackers } }
                        has_communications = from.defender
                        from.defender = {
                            is_country_type = default
                            has_communications = root
                            from = { is_war_participant = { who = prev side = defenders } }
                        }
                    }
                    from.defender = {
                        if = {
                            limit = { from = { is_from_proxy_war = yes } }
                            log = "SIHAI147 PAIR proxy [Root.GetName] / [This.GetName]"
                        }
                        else_if = {
                            limit = { from = { is_total_war = yes } }
                            log = "SIHAI147 PAIR total [Root.GetName] / [This.GetName]"
                        }
                        else_if = {
                            limit = { from = { using_war_goal = { owner = root type = wg_conquest } } }
                            log = "SIHAI147 PAIR conquest [Root.GetName] / [This.GetName]"
                        }
                        else = { log = "SIHAI147 PAIR other [Root.GetName] / [This.GetName]" }
                    }
                }
            }
        }
"""


def _insert(text, event_id, guard, trace):
    event = block(text, r'country_event(?=\s*=\s*\{\s*id\s*=\s*sihaiwater\.'+event_id+r'\b)')
    need(compact(block(event, 'trigger')) == compact('trigger = { '+guard+' }'),
         'Review participant scope in sihaiwater.'+event_id)
    body = block(event, 'immediate')
    prefix = '    immediate = {'+'\n'
    need(body.startswith(prefix) and trace.count('{') == trace.count('}'),
         'Review observer entry in sihaiwater.'+event_id)
    if 'SIHAI147 PAIR ' in text:
        need(body.startswith(prefix+trace) and text.count('SIHAI147 PAIR ') == trace.count('SIHAI147 PAIR '),
             'Incomplete or conflicting observer in sihaiwater.'+event_id)
        return text
    return text.replace(event, event.replace(body, prefix+trace+body[len(prefix):], 1), 1)


def instrument(mod: Path):
    """Run after trace_conquest. Reject the source, player builds and partial installs."""
    need(mod.name == 'sihai_collection_462' and not mod.is_symlink()
         and 'SIHAI85 ROSTER ' in read(mod, 'events/sihai_cast80.txt')
         and 'SIHAI129 POOL eligible ' in read(mod, 'common/scripted_effects/sihai_plan.txt'),
         'Require the isolated observer with roster and conquest traces')
    updates = []
    for stem, hook, event_id, guard, trace in (
        ('campaign', 'on_war_beginning', '487',
         'has_global_flag = sh_runtime40_ready sh_028_active = yes exists = from', _WAR),
        ('stakes', 'on_claim_system', '198',
         'has_global_flag = sh_runtime40_ready exists = from '
         'OR = { sh_active = yes AND = { sh_player28 = yes from = { sh_028_active = yes } } } '
         'NOT = { is_same_value = from } has_communications = from '
         'from = { sh_active = yes is_difficulty > 1 has_communications = root }', _CLAIM),
    ):
        name = 'sihai_'+stem+'.txt'
        callback = read(mod, 'common/on_actions/'+name)
        needle = r'\bsihaiwater\.'+event_id+r'\b'
        need(len(re.findall(needle, masked(callback))) == 1
             and re.search(needle, masked(block(callback, hook))), 'Review observer callback '+hook)
        path = mod/'events'/name
        text = read(mod, 'events/'+name)
        updated = _insert(text, event_id, guard, trace)
        if updated != text:
            updates.append((path, updated))
    need(len(updates) in (0, 2), 'Incomplete claim and war observer')
    for path, text in updates:
        path.write_text(text, encoding='utf-8')
