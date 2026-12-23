"""Give an eligible actor a preference in the native perk draw only."""
from prepare_dpe46 import STOCK, block, compact, need, read
from prepare_owners80 import PREFIX

PERK = 'ap_become_the_crisis'
BONUS = """
        modifier = {
            factor = 8
            mid_game_years_passed >= 0
            sh_mask121_actor = yes
        }
    """
# Anonymous observation after selection. No event, opinion, or public tooltip.
NOTE = """
            if = {
                limit = { sh_mask80_hidden = yes }
                log = "SIHAI115 NEMESIS hidden selection"
            }
            else_if = {
                limit = { sh_mask121_actor = yes has_country_flag = sh_mask80_exposed }
                log = "SIHAI121 NEMESIS public selection"
            }
        """


def verify(game, text):
    base = block(read(game, STOCK), PERK)
    current = block(text, PERK)
    weight = block(current, 'ai_weight')
    hidden = block(block(current, 'on_enabled'), 'hidden_effect')
    need(weight.count(BONUS) == hidden.count(NOTE) == 1 and
         current.replace(BONUS, '', 1).replace(NOTE, '', 1) == base,
         'Review crisis eligibility, AI weights or enable effects')
    need('has_nemesis=yes' in compact(block(base, 'potential')) and
         'num_ascension_perks>2' in compact(block(base, 'possible')) and
         'activate_crisis_progression=nemesis_path' in compact(base) and
         'set_ai_personality=became_the_crisis' in compact(base) and
         all('factor=0'+guard in compact(weight) for guard in (
             'NOR={is_militarist=yesis_xenophobe=yesis_gestalt=yes}',
             'galaxy_percentage<0.1', 'count_playable_country=', 'blocks_disruptive_gameplay=yes')),
         'Unexpected native Nemesis safeguards')


def prepare(game, entries):
    key = PREFIX + STOCK
    text = entries[key].decode('utf-8')
    base = block(text, PERK)
    need(base == block(read(game, STOCK), PERK) and text.count(base) == 1,
         'Unexpected provider for the Nemesis perk')
    revised = base
    for section, addition in ((block(base,'ai_weight'), BONUS),
                              (block(block(base,'on_enabled'),'hidden_effect'), NOTE)):
        need(section.endswith('}') and revised.count(section) == 1,
             'Ambiguous crisis scope')
        revised = revised.replace(section, section[:-1] + addition + '}', 1)
    updated = text.replace(base, revised, 1)
    verify(game, updated)
    entries[key] = updated.encode('utf-8')
