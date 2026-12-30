"""Private observer. Compare one fresh neighbouring fleet report with the
other available reasons for THIS purchase. No mutation, reroll or second order.
"""
from prepare_dpe46 import block, compact, need
from prepare_market133 import PREFLIGHT, RECOVERY

SNAPSHOT = 'export_resource_stockpile_to_variable = { resource = trade variable = sh142_old_trade }'
CLEAR = '  clear_variable = sh142_bid\n'
TAG = 'SIHAI286 NAVAL '
GATE = 'check_variable = { which = sh142_bid value = 7 }'
ACTOR = r'country=\\[Root.GetName]'


def alternative(test):
    # After suppressing the ordinary intel motive, the bid would be empty.
    # Evaluate the actual remaining eligibility without clearing that bid.
    no_bid = 'NOT = { is_variable_set = sh142_bid }'
    need(test.startswith(no_bid) and test.count('sh142_bid') == 1, 'Review subordinate motive')
    return test[len(no_bid):].strip()


def instrument(src, mod):
    need(src.count(SNAPSHOT) == src.count(CLEAR) == 1 and TAG not in src, 'Review naval slots')
    route = (mod/'common/scripted_triggers/sihai_mask80_route.txt').read_text(encoding='utf-8-sig')
    need('sh_intel123_rearm=yes' in compact(block(route, '^sh128_ship_bias'))
         and 'any_neighbor_country={sh128_pair=yes}' in compact(block(route, '^sh_intel123_rearm'))
         and 'sh_trend_fresh={PEER=prevINTEL=relative_fleet}' in compact(block(route, '^sh128_pair')),
         'Ordinary ship bias no longer requires this report')
    gates = compact(src.partition(SNAPSHOT)[0])
    # Reasons 1..6 already lost to 7. Reason 10 can displace 7 as well
    # as an empty bid, and has already run by the time of the snapshot.
    need('NOT={OR={stellarai_opportunity_ready=yesstellarai_war_fleet_push=yes'
         'stellarai_long_war_refit=yes}}' in gates
         and 'else_if={limit={sh128_ship_bias=yes}set_variable={which=sh142_bidvalue=7}}' in gates
         and all('if={limit={'+compact(test)+'}set_variable={which=sh142_bidvalue='+str(n)+'}}'
                 in gates for n,test in [(8,PREFLIGHT),(9,RECOVERY)])
         and 'NAND={is_variable_set=sh142_bidNOT={check_variable={which=sh142_bidvalue=7}}}' in gates
         and gates.index('set_variable={which=sh142_bidvalue=7}') <
             gates.index('set_variable={which=sh142_bidvalue=10}'), 'Review market priority')
    # If at least two reports independently qualify, dropping just one
    # cannot be called decisive. Keep each diagnostic local to this tick.
    entry = f'''
   if = {{
    limit = {{ {GATE} }}
    if = {{
     limit = {{ OR = {{ sh128_ship_bias = no sh150_muster_yard = no }} }}
     log = "{TAG}inconsistent {ACTOR}"
    }}
    else_if = {{
     limit = {{ OR = {{ AND = {{ {alternative(PREFLIGHT)} }} AND = {{ {alternative(RECOVERY)} }} }} }}
     log = "{TAG}alternative {ACTOR}"
    }}
    else_if = {{
     limit = {{ count_neighbor_country = {{ count = 1 limit = {{ sh128_pair = yes }} }} }}
     every_neighbor_country = {{
      limit = {{ sh128_pair = yes }}
      if = {{
       limit = {{ root = {{ relative_power = {{ who = prev category = fleet value = equivalent }} }} }}
       log = "{TAG}parity \\\\[Root.GetName] / \\\\[This.GetName]"
      }}
      else = {{ log = "{TAG}behind \\\\[Root.GetName] / \\\\[This.GetName]" }}
     }}
    }}
    else = {{ log = "{TAG}multiple {ACTOR}" }}
   }}'''
    leave = f'  if = {{ limit = {{ {GATE} }} log = "{TAG}end {ACTOR}" }}\n'
    return src.replace(SNAPSHOT, SNAPSHOT+entry).replace(CLEAR, leave+CLEAR)
