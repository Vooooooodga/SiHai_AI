"""Observe the first failing pre-purchase requirement. No market writes."""

from prepare_dpe46 import compact, need

# These are checked only when a bid has already been selected, no purchase
# occurred and no pre-purchase trade balance was recorded. The player script
# cannot mutate any eligible country in that branch before this diagnostic.
ANCHOR = r'log = "SIHAI142 NAVY waiting no_snapshot country=\\[Root.GetName]"'
REASONS = (
    ('yard', 'sh150_muster_yard = no'),
    ('foundation', 'stellarai_foundation_ready = no'),
    ('upkeep', 'stellarai_war_economy_sustainable = no'),
    ('recovery', 'stellarai_basic_econ_recovery_needed = yes'),
    ('rare', 'OR = { has_deficit = volatile_motes has_deficit = exotic_gases has_deficit = rare_crystals }'),
)
HOLD = '\n    if = {\n     limit = { check_variable = { which = sh142_bid value = 7 } }\n' + ''.join(
    '     '+('if' if not i else 'else_if')+' = { limit = { '+gate+' } log = "SIHAI293 HOLD '+name+
    r' country=\\[Root.GetName]" }'+'\n' for i,(name,gate) in enumerate(REASONS)
) + r'''     else = { log = "SIHAI293 HOLD unknown country=\\[Root.GetName]" }
    }'''


def instrument(src):
    body = compact(src)
    eligibility = body.partition('set_variable={which=sh142_bidvalue=10}')[2].partition(
        'export_resource_stockpile_to_variable={resource=tradevariable=sh142_old_trade}')[0]
    need('check_variable={which=sh142_bidvalue=7}' in eligibility and
         'sh150_muster_yard=yes' in eligibility and
         eligibility.endswith('stellarai_foundation_ready=yesstellarai_war_economy_sustainable=yes'
                              'NOT={stellarai_basic_econ_recovery_needed=yes}'
                              'NOR={has_deficit=volatile_moteshas_deficit=exotic_gaseshas_deficit=rare_crystals}}'
                              'if={limit={is_variable_set=sh142_bid}'),
         'Review the ship-material purchase gate before observing failed bids')
    need(src.count(ANCHOR) == 1 and 'SIHAI293 HOLD' not in src, 'Review failed naval purchase')
    return src.replace(ANCHOR, ANCHOR+HOLD)
