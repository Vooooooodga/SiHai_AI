"""Private observer. Compare one fresh neighbouring fleet report with the
other available reasons for THIS purchase. No mutation, reroll or second order.
"""
import re

from prepare_dpe46 import block, compact, masked, need
from prepare_market133 import PREFLIGHT, RECOVERY, MATERIALS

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


def without_rearm(mod):
    """Evaluate the same priority list with only sh_intel123_rearm disabled.

    A live report both enables reason 7 and vetoes two other reasons.
    Re-evaluate the vetoed branches from the installed definitions. Keep
    every inventory, yard, posture and pact check. Never hide actual intel
    from any other trigger or suppress the engine's transaction.
    """
    triggers = mod/'common/scripted_triggers'
    route = (triggers/'sihai_mask80_route.txt').read_text(encoding='utf-8-sig')
    refit = (triggers/'sihai_refit.txt').read_text(encoding='utf-8-sig')
    def body(src, key):
        return ' '.join(masked(block(src,'^'+key)).split('{',1)[1][:-1].split())

    clear = body(route,'sh135_refit_clear')
    veto = ' sh_intel123_rearm = no'
    need(clear.endswith(veto) and clear.count('sh_intel123_rearm')==1,
         'Review the intelligence veto on postwar procurement')
    def release(script):
        test = 'sh135_refit_clear = yes'
        need(script.count(test)==1, 'Unrecognized postwar priority')
        return script.replace(test, clear[:-len(veto)])

    build = [release(body(route,'sh135_build_'+item)) for item in ('alloys','food')]
    priority = release(body(refit,'sh139_refit_priority'))
    need(RECOVERY.endswith('sh139_refit_priority = yes'), 'Review recovery bid')
    catchup = alternative(RECOVERY).replace('sh139_refit_priority = yes',priority)
    # Only a sole qualifying report can be the difference. Multiple
    # neighbours keep rearm active if just one of them is removed.
    arms = ' '.join('AND = { '+term+' }' for term in [*build,alternative(PREFLIGHT),catchup])
    return 'OR = { '+arms+' } count_neighbor_country = { count = 1 limit = { sh128_pair = yes } }'


BUFFER_END = '  clear_variable = stellarai_market_buffer\n'


def ledger(src, mod):
    # Both size variables vanish before settlement. Read the real thresholds
    # before cleanup and the material only inside its confirmed paid branch.
    # A stock increase in another slot is not a ship-material purchase.
    settings = (mod/'common/scripted_variables/stellarai_vars_market.txt').read_text(encoding='utf-8-sig')
    need(src.count(BUFFER_END) == 1 and 'SIHAI287 ' not in src and
         re.findall(r'(?m)^@stellarai_market_food_mineral_buffer_mult\s*=\s*(\S+)',settings) == ['2'],
         'Review ship material thresholds')
    factors = re.findall(r'script=stellarai/market_ship_resourceRESOURCE=(\w+)BUFFER_MULT=(.+?)MAX_UNIT_PRICE=',compact(src))
    mult = '@stellarai_market_food_mineral_buffer_mult'
    normal = [('alloys','1'),('food',mult),('minerals',mult)]
    need(factors in (normal, normal[:1]+normal[:0:-1]+normal[1:]), 'Review effective ship material targets')
    threshold = (
        '  if = { limit = { is_variable_set = sh142_bid '+GATE+
        ' check_variable = { which = stellarai_market_strategic_done value = 1 } } '
        r'log = "SIHAI287 BUFFER \\[This.stellarai_market_buffer] \\[This.stellarai_market_batch_cap] '+ACTOR+'" }\n')
    src = src.replace(BUFFER_END,threshold+BUFFER_END)
    for good in MATERIALS:
        paid = 'log = "SIHAI142 NAVY paid '+good+' '+ACTOR+'"'
        need(src.count(paid)==1, 'Review receipt '+good)
        line = ('\n    if = { limit = { '+GATE+' } log = "SIHAI287 STOCK '+good+
                r' \\[This.sh142_old_'+good+r'] \\[This.sh142_received] \\[This.sh142_old_trade] \\[This.sh142_paid] '+ACTOR+'" }')
        src = src.replace(paid,paid+line)
    return src


OLD_BID = 'else_if = { limit = { sh128_ship_bias = yes } set_variable = { which = sh142_bid value = 7 } }'
LIVE_BID = OLD_BID.replace('sh128_ship_bias = yes','sh128_ship_bias = yes sh290_defer = no')
# Reached only after the same market failed reasons 1..7. A live bias here
# proves only that the new check suppressed a routine bid. No price, payment
# or use of that slot by the lower-priority alternatives is inferred.
DEFER_LINE = ('\n   else_if = { limit = { sh128_ship_bias = yes sh150_muster_yard = yes } '
              'log = "SIHAI290 DEFER topup '+ACTOR+'" }')


def instrument(src, mod):
    need(src.count(SNAPSHOT) == src.count(CLEAR) == 1 and TAG not in src, 'Review naval slots')
    route = (mod/'common/scripted_triggers/sihai_mask80_route.txt').read_text(encoding='utf-8-sig')
    need('sh_intel123_rearm=yes' in compact(block(route, '^sh128_ship_bias'))
         and 'any_neighbor_country={sh128_pair=yes}' in compact(block(route, '^sh_intel123_rearm'))
         and 'sh_trend_fresh={PEER=prevINTEL=relative_fleet}' in compact(block(route, '^sh128_pair')),
         'Ordinary ship bias no longer requires this report')
    bid=LIVE_BID if 'sh290_defer = {' in route else OLD_BID
    need(src.count(bid)==1 and 'SIHAI290 DEFER ' not in src, 'Review change of ordinary bid')
    if bid==LIVE_BID:
        src=src.replace(bid,bid+DEFER_LINE)
    gates = compact(src.partition(SNAPSHOT)[0])
    # Reason 1 is vetoed by the report, reasons 2..6 already lost to 7.
    # Reason 10 can displace 7 as well
    # as an empty bid, and has already run by the time of the snapshot.
    need('NOT={OR={stellarai_opportunity_ready=yesstellarai_war_fleet_push=yes'
         'stellarai_long_war_refit=yes}}' in gates
         and 'if={limit={OR={sh135_build_alloys=yessh135_build_food=yes}}set_variable={which=sh142_bidvalue=1}}' in gates
         and compact(bid) in gates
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
     limit = {{ {without_rearm(mod)} }}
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
    return ledger(src.replace(SNAPSHOT, SNAPSHOT+entry).replace(CLEAR, leave+CLEAR),mod)
