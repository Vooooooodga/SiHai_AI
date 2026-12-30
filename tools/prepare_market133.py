"""Order existing Stellar purchases from current supply evidence, in the private kit only."""
from textwrap import indent
import re

from prepare_dpe46 import block, compact, masked, need, read
from prepare_reserve166 import INPUTS, reserve_targets

MARKET = 'common/scripted_effects/stellarai_market_effects.txt'
NAVAL = 'common/scripted_effects/stellarai_market_strategy_effects.txt'
SHIP_BUY = 'stellarai_ship_resource_market_purchase'
MATERIALS = ('alloys', 'food', 'minerals')
RESERVE_CORE = 'common/scripted_triggers/sihai_reserve166.txt'
SMALL_LOT = 100
GOODS = ('food', 'consumer_goods', 'energy', 'minerals')
BUY = 'stellarai_market_cover_deficits'
TICKETS = 'OR = { has_country_flag = sh_supplier_signal has_country_flag = sh_supplier_spot has_country_flag = sh_inquiry28_urgent has_country_flag = sh_quote_wait has_country_flag = sh_tight140_market }'


def priority(good):
    # Read the original buyer's evidence in country ROOT. Treat contradictory
    # tickets as no instruction. No partner is charged or credited here.
    if good == 'minerals':
        # The monthly worker can run days after sh_inquiry28_screen.
        # Recheck its 2/5-month alarm against *current* stocks and net flow.
        # A supplier's TIGHT answer and a domestic quote are separate cases.
        return """NOR = { has_country_flag = sh_supplier_signal has_country_flag = sh_supplier_spot }
OR = {
  sh_tight140_ticket = yes
  AND = {
    has_country_flag = sh_inquiry28_urgent
    NOR = { has_country_flag = sh_quote_wait has_country_flag = sh_tight140_market }
    sh_inquiry28_liquid = yes
    OR = {
      sh_due46 = { GOOD = minerals MONTHS = 2 }
      AND = {
        is_difficulty > 4
        NOT = { has_country_flag = sh_loss }
        sh_due46 = { GOOD = minerals MONTHS = 5 }
      }
    }
  }
  AND = {
    NOR = { has_country_flag = sh_inquiry28_urgent has_country_flag = sh_tight140_market }
    has_country_flag = sh_quote_wait
    sh_spot_open = yes
    NOR = {
      AND = { country_uses_food = yes sh_due46 = { GOOD = food MONTHS = 6 } }
      AND = { country_uses_consumer_goods = yes sh_due46 = { GOOD = consumer_goods MONTHS = 6 } }
      sh_due46 = { GOOD = energy MONTHS = 6 }
    }
  }
}"""
    topic = {'consumer_goods': 'goods', 'energy': 'power'}[good]
    return f"""has_country_flag = sh_seek_{topic}
NOR = {{ has_country_flag = sh_inquiry28_urgent has_country_flag = sh_quote_wait has_country_flag = sh_tight140_market }}
OR = {{
  AND = {{ has_country_flag = sh_supplier_signal NOT = {{ has_country_flag = sh_supplier_spot }} }}
  AND = {{ has_country_flag = sh_supplier_spot NOT = {{ has_country_flag = sh_supplier_signal }} }}
}}
sh_quote28_budget = yes"""


def available(good):
    return f"""check_variable = {{ which = stellarai_market_purchase_count value < @stellarai_market_purchase_limit }}
stellarai_market_need_{good} = yes
stellarai_market_buy_now = {{ RESOURCE = {good} }}"""


def eligible(good):
    return available(good) + f"""
can_buy_on_market = {good}
check_variable = {{ which = stellarai_market_bought_{good} value = 0 }}
check_variable = {{ which = stellarai_market_sold_{good} value = 0 }}"""


def guard(good):
    earlier = GOODS[:GOODS.index(good)]
    # Keep the original order if any earlier stock would run out this
    # quarter, and let Stellar retain its own critical rescue pathways.
    protects = [f'sh_due46 = {{ GOOD = {item} MONTHS = 3 }}' for item in earlier]
    for item in GOODS[:3]:
        if item == good == 'consumer_goods':
            # Stellar marks goods critical at <=3 months. Its own alarm
            # must not veto a <=2 month rescue. In addition to local quotes,
            # admit a verified follow-up (not an initial offer) while the
            # public price and the named source in sh_quote28_budget hold.
            # Other critical stocks still veto this change of order.
            protects.append("""AND = {
  stellarai_consumer_goods_critical = yes
  NOR = {
    AND = {
      has_country_flag = sh_supplier_spot
      has_country_flag = sh_make_consumer_goods
      sh_market65_priority = yes
    }
    AND = {
      has_country_flag = sh_supplier_signal
      has_country_flag = sh_vendor_fresh
      has_country_flag = sh_supply28_considered
      has_country_flag = sh_make_consumer_goods
      sh_supplier_quote = yes
      sh_due46 = { GOOD = consumer_goods MONTHS = 2 }
      NOR = {
        has_country_flag = sh_make_energy
        has_country_flag = sh_make_food
        has_country_flag = sh_make_minerals
        has_country_flag = sh_funds28_local
        sh_deficit = yes
        sh_due46 = { GOOD = minerals MONTHS = 2 }
      }
    }
  }
}""")
        else:
            protects.append(f'stellarai_{item}_critical = yes')
    others = ['AND = {\n' + indent(eligible(item), '  ') + '\n}' for item in earlier]
    return '\n'.join((
        priority(good), 'sh_due46 = { GOOD = '+good+' MONTHS = 12 }',
        eligible(good), 'NOR = {', indent('\n'.join(protects), '  '), '}',
        'OR = {', indent('\n'.join(others), '  '), '}'))


def purchase(good):
    return 'sh133_market_'+good+' = yes'


def local_quote_receipt():
    # The mineral priority guard excludes urgency and TIGHT when a local
    # quote is active. Scope the receipt to its purchase, before any other
    # routine can spend trade. No foreign contact supplied these minerals.
    before = """if = {
  limit = { has_country_flag = sh_quote_wait has_country_flag = sh_quote_case }
  export_resource_stockpile_to_variable = { resource = trade variable = sh250_spot_trade }
  export_resource_stockpile_to_variable = { resource = minerals variable = sh250_spot_ore }
  set_variable = { which = sh250_spot_count value = stellarai_market_purchase_count }
}"""
    after = """if = {
  limit = { has_country_flag = sh_quote_wait has_country_flag = sh_quote_case }
  export_resource_stockpile_to_variable = { resource = trade variable = sh250_spot_paid }
  export_resource_stockpile_to_variable = { resource = minerals variable = sh250_spot_received }
  if = {
    limit = {
      is_variable_set = sh250_spot_trade
      is_variable_set = sh250_spot_ore
      is_variable_set = sh250_spot_count
      is_variable_set = sh250_spot_paid
      is_variable_set = sh250_spot_received
      check_variable = { which = stellarai_market_bought_minerals value = 1 }
      check_variable = { which = stellarai_market_purchase_count value > sh250_spot_count }
      check_variable = { which = sh250_spot_paid value < sh250_spot_trade }
      check_variable = { which = sh250_spot_received value > sh250_spot_ore }
    }
    sh_end_quote = yes
    log = "SIHAI133 MARKET settled minerals"
  }
"""
    for key in ('trade','ore','count','paid','received'):
        name = 'sh250_spot_'+key
        after += f'  if = {{ limit = {{ is_variable_set = {name} }} clear_variable = {name} }}\n'
    return before, after+'}'


def first(good):
    # The flag is explicitly zero at entry and checked immediately after
    # this one purchase routine, before other goods or buffer refills.
    if good == 'minerals':
        source = """if = {
  limit = { has_country_flag = sh_inquiry28_urgent }
  log = "SIHAI133 MARKET urgent minerals"
}
else_if = {
  limit = { has_country_flag = sh_tight140_market }
  log = "SIHAI133 MARKET tight minerals"
}
else = { log = "SIHAI133 MARKET quote minerals" }"""
    else:
        source = f"""if = {{
  limit = {{ has_country_flag = sh_supplier_signal }}
  log = "SIHAI133 MARKET signal {good}"
}}
else = {{ log = "SIHAI133 MARKET quote {good}" }}"""
    check = f"""if = {{
  limit = {{
    check_variable = {{ which = stellarai_market_bought_{good} value = 1 }}
    check_variable = {{ which = stellarai_market_purchase_count value > 0 }}
  }}
  log = "SIHAI133 MARKET marked {good}"
}}
else = {{ log = "SIHAI133 MARKET unconfirmed {good}" }}"""
    order = (good,) + tuple(item for item in GOODS if item != good)
    parts = [source, purchase(good), check]
    if good == 'minerals':
        before, after = local_quote_receipt()
        parts = [before, *parts, after]
    parts += [purchase(item) for item in order[1:]]
    body = '\n'.join(parts)
    need(tuple(re.findall(r'sh133_market_(\w+)\s*=\s*yes', masked(body))) == order,
         '采购次序或次数异常')
    return 'limit = {\n' + indent(guard(good), '  ') + '\n}\n' + body


def settle_reserve(src):
    # The fourth scripted effect is the release itself. Return from the
    # ship buyer first to keep that call within the engine's nesting limit.
    # Do not insert a decision in a skipped purchase, or after market_finish.
    refill = block(src, 'stellarai_market_refill_buffers')
    calls = list(re.finditer(r'\b'+SHIP_BUY+r'\s*=\s*yes\b', masked(refill)))
    need(len(calls) == 1 and compact(src).count(SHIP_BUY+'=yes') == 1 and
         'sh195_' not in src and compact(refill).endswith(
             'check_variable={which=stellarai_market_purchase_countvalue<@stellarai_market_purchase_limit}}'
             +SHIP_BUY+'=yes}}'), '请复核舰材采购的唯一结算位置')
    at = calls[0].end()
    settle = '''
  if = {
   limit = { is_variable_set = sh195_receipt }
   sh195_filled = yes
   clear_variable = sh195_receipt
  }'''
    return src.replace(refill, refill[:at]+settle+refill[at:], 1)


def prepare(root):
    # sh282_payable_ore matches the least expensive peacetime need lot.
    # A different floor or minimum lot requires reviewing that precheck.
    prices = masked(read(root, 'common/scripted_variables/stellarai_vars_market.txt'))
    price_path = 'common/inline_scripts/stellarai/'
    need(re.findall(r'(?m)^\s*@stellarai_market_need_trade_floor\s*=\s*(\S+)',prices)==['250']
         and 'PEACE_FLOOR=@stellarai_market_need_trade_floor' in
             compact(read(root,price_path+'market_buy_need_lot.txt'))
         and 'MARKUP=1TRADE_FLOOR=$PEACE_FLOOR$' in compact(read(root,price_path+'market_buy_by_war_state.txt'))
         and 'subtract=stellarai_market_trade_valuevalue>=$TRADE_FLOOR$' in
             compact(read(root,price_path+'market_buy_shortage.txt')),
         'Review public mineral prices and the Stellar peacetime floor')
    src = read(root, MARKET)
    entry = compact(block(src, 'stellarai_run_monthly_market'))
    need('stellarai_market_begin=yes' in entry and
         entry.endswith(BUY+'=yesstellarai_market_refill_buffers=yesstellarai_market_finish=yes}')
         and compact(src).count(BUY+'=yes') == 1, '请复核 Stellar 每月采购入口')
    cover = block(src, BUY)
    starts = [m.start() for m in re.finditer(r'(?m)^  if = \{', masked(cover))]
    need(len(starts) == 6 and 'stellarai_energy_critical=yes' in compact(cover[:starts[1]])
         and 'has_deficit=alloys' in compact(cover[starts[-1]:]), '请复核紧急救援和战时采购')
    chunks = {}
    for good, start, end in zip(GOODS, starts[1:], starts[2:]):
        part = cover[start:end].rstrip()
        limit = block(part.split('inline_script', 1)[0], 'limit')
        need(compact(limit) == compact('limit = {' + available(good) + '}')
             and compact(part).count('script=stellarai/market_buy_needRESOURCE='+good+'B1=') == 1
             and compact(block(src, 'stellarai_market_begin')).count(
                 'script=stellarai/market_marks_resetRESOURCE='+good+'}') == 1,
             '请复核 Stellar 采购条件 '+good)
        if good=='minerals':
            need('script=stellarai/market_buy_needRESOURCE=mineralsB1=100B2=' in compact(part),
                 'Review the smallest mineral need lot')
        chunks[good] = part
    # Keep one eligible path per call. Untouched emergency, war and rare
    # resource sections stay outside the choice.
    original = cover[starts[1]:starts[-1]]
    gate = """is_same_value = root
is_at_war = no
stellarai_managed_empire = yes
sh_028_active = yes
sh_mode30_supply = yes"""
    # Keep each upstream inline purchase tree in one place. No extra
    # expansion of the large nested scripts for the alternate orders.
    routines = ''.join('sh133_market_'+g+' = {\n'+chunks[g]+'\n}\n' for g in GOODS)
    default = '\n'.join(purchase(g) for g in GOODS)
    normal = '  else = {\n'+indent(default, '    ')+'\n  }\n'
    arms = []
    for good in GOODS[1:]:
        keyword = 'else_if' if arms else 'if'
        arms.append('  '+keyword+' = {\n'+indent(first(good), '    ')+'\n  }\n')
    # The ticket precheck keeps all extra buyer work off the normal path.
    choice = ('  if = {\n    limit = {\n      '+TICKETS+'\n'
              +indent(gate, '      ')+'\n    }\n'+indent(''.join(arms)+normal, '  ')+'  }\n'+normal)
    choice += '  sh_tight140_consume = yes\n'
    need(src.count(original) == 1 and 'sh133_market_' not in src and 'SIHAI133' not in src,
         '采购补丁重复')
    return settle_reserve(src.replace(cover, routines+cover.replace(original, choice)))


def committed_lots(body, root, targets):
    """A small, paid replenishment margin for a live naval commitment.

    For small navies the normal target is below the minimum *opening*
    stock for postwar replacement. Aim for one small batch over that
    minimum, without raising the batch cap or bypassing any price check.
    Stellar multiplies the food and mineral targets by two. A hybrid
    saving food can finish that one reserve without buying minerals.
    """
    variables = masked(read(root, 'common/scripted_variables/stellarai_vars_market.txt'))
    for name, level in (('small_buffer', 500), ('small_batch', SMALL_LOT),
                        ('medium_navy_capacity', 200), ('food_mineral_buffer_mult', 2)):
        need(re.findall(r'(?m)^[ \t]*@stellarai_market_'+name+r'\s*=\s*(\S+)', variables) == [str(level)],
             '请复核舰材采购参数 '+name)
    entry = '  if = {\n   limit = { stellarai_alloy_navy = yes }'
    need(body.count(entry) == 1 and
         body.index('value = @stellarai_market_medium_batch') < body.index(entry) <
         body.index('script = stellarai/market_ship_resource') and
         all(compact(body).count('RESOURCE='+good+'BUFFER_MULT=@stellarai_market_food_mineral_buffer_mult') == 1
             for good in ('food', 'minerals')),
         '请复核舰材单批上限和食物、矿物换算')
    margin = '''  if = {
   limit = {
    is_variable_set = sh142_bid
    max_naval_capacity < @stellarai_market_medium_navy_capacity
    stellarai_mineral_navy = no
   }
   if = {
    limit = { check_variable = { which = sh142_bid value = 1 } }
    if = {
     limit = { stellarai_alloy_navy = yes stellarai_food_navy = no }
     set_variable = { which = stellarai_market_buffer value = 1300 }
    }
    else_if = {
     limit = { stellarai_food_navy = yes stellarai_alloy_navy = no }
     set_variable = { which = stellarai_market_buffer value = 800 }
    }
   }
   else_if = {
    limit = {
     # A small navy must already have more than 450 alloys to commit.
     # Use one 100-unit margin for either decision. Never add both.
     OR = { check_variable = { which = sh142_bid value = 2 } check_variable = { which = sh142_bid value = 4 } }
     stellarai_alloy_navy = yes stellarai_food_navy = no
    }
    set_variable = { which = stellarai_market_buffer value = 550 }
   }
  }
'''
    # The pending decision can pay for one small lot only. A bigger
    # country must not buy its full fleet reserve before the hearing.
    # Stellar doubles the buffer for both food and minerals.
    margin += '''  if = {
   limit = { is_variable_set = sh142_bid check_variable = { which = sh142_bid value = 8 } }
   set_variable = { which = stellarai_market_batch_cap value = @stellarai_market_small_batch }
   if = {
    limit = { stellarai_alloy_navy = yes }
    set_variable = { which = stellarai_market_buffer value = 550 }
   }
   else = { set_variable = { which = stellarai_market_buffer value = 375 } }
  }
'''
    # One small lot *before* postwar review. At 1100/1400 exactly, a
    # 100-unit lot could not clear the strict >1200/>1500 stock gate.
    # Use Stellar's own lot selection: a partial fill is never a pass.
    margin += '''  if = {
   limit = { is_variable_set = sh142_bid check_variable = { which = sh142_bid value = 9 } }
   set_variable = { which = stellarai_market_batch_cap value = @stellarai_market_small_batch }
   if = {
    limit = { stellarai_alloy_navy = yes }
    set_variable = { which = stellarai_market_buffer value = 1300 }
   }
   else = { set_variable = { which = stellarai_market_buffer value = 800 } }
  }
'''
    # Keep enough room for rounding. Bound the final purchase to Stellar's
    # smallest listed lot covering the gap; its price and liquidity checks
    # can still choose a smaller lot or refuse this order entirely.
    lots = masked(read(root, 'common/inline_scripts/stellarai/market_ship_resource.txt'))
    need(re.findall(r'script\s*=\s*stellarai/market_buy_strategic\s+RESOURCE\s*=\s*\$RESOURCE\$\s+AMOUNT\s*=\s*(\d+)', lots)
         == ['500','250','100','50','25'], '请复核 Stellar 舰材批次')
    margin += '''  if = {
   limit = { is_variable_set = sh142_bid check_variable = { which = sh142_bid value = 10 } }
   set_variable = { which = stellarai_market_batch_cap value = @stellarai_market_small_batch }
'''
    for _, good, kind, _, _ in INPUTS:
        scale = 1 if kind == 'alloy' else 2
        need(targets[kind] > SMALL_LOT and targets[kind] % scale == 0, '请复核储备目标 '+kind)
        margin += f'''   if = {{
    limit = {{ sh166_{kind} = yes }}
    set_variable = {{ which = stellarai_market_buffer value = {(targets[kind] + SMALL_LOT) // scale} }}
    if = {{
     limit = {{ has_resource = {{ type = {good} amount >= {targets[kind] - 25} }} }}
     set_variable = {{ which = stellarai_market_batch_cap value = 25 }}
    }}
    else_if = {{
     limit = {{ has_resource = {{ type = {good} amount >= {targets[kind] - 50} }} }}
     set_variable = {{ which = stellarai_market_batch_cap value = 50 }}
    }}
   }}
'''
    margin += '  }\n'
    body = body.replace(entry, margin+entry)
    for kind, good, threshold in (('alloy', 'alloys', 450), ('food', 'food', 650), ('mineral', 'minerals', 650)):
        # Don't spend the single purchase on a hybrid's already full
        # material, even when it would fit the ordinary market buffer.
        old = 'limit = { stellarai_'+kind+'_navy = yes }\n   inline_script = { script = stellarai/market_ship_resource RESOURCE = '+good
        need(body.count(old)==1, 'Review material purchase filter '+good)
        test = ('NAND = { is_variable_set = sh142_bid check_variable = { which = sh142_bid value = 8 } '
                'has_resource = { type = '+good+' amount > '+str(threshold)+' } }')
        # An unaffordable food lot must never fall through to a mineral
        # purchase. Other Stellar purchases and earlier bids stay intact.
        test += (' NAND = { is_variable_set = sh142_bid check_variable = { which = sh142_bid value = 10 } '
                 'sh166_'+kind+' = no }')
        body = body.replace(old, old.replace(' = yes }', ' = yes '+test+' }'))
    return order_mixed_navy(body,targets)


def order_mixed_navy(body, targets):
    """Swap the two existing calls only in an ordinary intelligence bid.

    A dual-input navy can spend its single slot topping up food despite
    having the planning reserve in hand. Prefer its scarce mineral input
    when the stock difference is at least one small batch. Stellar still
    tests legality, price, surplus and the common single-purchase cap.
    """
    def branch(kind):
        return block(body, r'if(?=\s*=\s*\{\s*limit\s*=\s*\{\s*stellarai_'+kind+r'_navy\s*=\s*yes\s+NAND)')
    food, minerals = branch('food'), branch('mineral')
    normal = food+'\n'+minerals
    need(body.count(normal)==1 and all(b.count('inline_script = { script = stellarai/market_ship_resource')==1
                                     for b in (food,minerals)), 'Review adjacent ship material purchases')
    new = f'''  if = {{
   limit = {{
    is_variable_set = sh142_bid
    check_variable = {{ which = sh142_bid value = 7 }}
    stellarai_food_navy = yes
    stellarai_mineral_navy = yes
    is_variable_set = sh142_old_food
    is_variable_set = sh142_old_minerals
    has_resource = {{ type = food amount >= {targets['food']} }}
    resource_income_compare = {{ resource = food value >= 0 }}
    has_resource = {{ type = minerals amount < {targets['mineral']} }}
    check_variable_arithmetic = {{ which = sh142_old_food subtract = sh142_old_minerals value >= {SMALL_LOT} }}
   }}
{indent(minerals,' ')}
{indent(food,' ')}
  }}
  else = {{
{indent(normal,' ')}
  }}'''
    return body.replace(normal,new)


# Called only in the existing country market, after the other seven uses.
# This decision is already on the calendar. The unique neighbour must
# still be a legal objective with fresh intelligence. A market transaction
# never enters muster or renews a mandate, and cannot call the hearing.
PREFLIGHT = '''NOT = { is_variable_set = sh142_bid }
   has_country_flag = sh_w98_wait
   has_country_flag = sh_stellar79
   NOR = {
    has_country_flag = sh150_prefunded
    has_country_flag = sh_w30_hold
    has_country_flag = sh_refit28_build
    has_country_flag = sh_refit28_upgrade
    has_country_flag = sh_dispatch28_fund
   }
   sh150_review_preempted = no
   sh_posture42_hold = no
   used_naval_capacity_percent < 0.8
   has_resource = { type = energy amount > 400 }
   sh_w98_stock = no
   sh_w98_consider = yes
   NAND = { is_difficulty > 3 sh_risk46 = { MONTHS = 24 } }
   count_neighbor_country = {
    count = 1
    limit = { root = { has_country_flag = sh_w142_review@prev } }
   }
   any_neighbor_country = {
    root = {
     has_country_flag = sh_w142_review@prev
     sh151_review_rights = { PEER = prev }
    }
    sh_w30_contact = yes
   }'''


RECOVERY = '''NOT = { is_variable_set = sh142_bid }
   has_country_flag = sh_refit28_due
   stellarai_mineral_navy = no
   OR = {
    AND = { country_uses_bio_ships = no stellarai_alloy_navy = yes stellarai_food_navy = no }
    AND = { country_uses_bio_ships = yes stellarai_food_navy = yes stellarai_alloy_navy = no }
   }
   sh152_refit_gap = yes
   sh139_refit_priority = yes'''


def reserve_route(kind):
    # Dispatch by the primary SAVE material. For a mixed navy Stellar
    # names two currencies. Require its mineral budget to stay usable,
    # both before purchase and on the same-call receipt. sh166_save_live
    # also checks the mineral stock and the original yard and mandate.
    if kind == 'food':
        return ('sh166_food = yes stellarai_alloy_navy = no stellarai_food_navy = yes '
                'OR = { AND = { sh166_needs_minerals = no stellarai_mineral_navy = no } '
                'AND = { sh166_needs_minerals = yes stellarai_mineral_navy = yes '
                'has_resource = { type = minerals amount > 650 } '
                'resource_income_compare = { resource = minerals value > 6 } } }')
    navy = ' '.join('stellarai_'+k+'_navy = '+('yes' if kind == k else 'no')
                    for _, _, k, _, _ in INPUTS)
    return f'sh166_{kind} = yes {navy}'


def reserve_terms(targets):
    # A specific live mandate can refine a generic intelligence bid (#7).
    # Never displace a named commitment, preflight or postwar review.
    routes, choices = [], []
    for _, good, kind, _, _ in INPUTS:
        routes.append('AND = { '+reserve_route(kind)+' }')
        choices.append(f'AND = {{ sh166_{kind} = yes has_resource = {{ type = {good} amount >= {targets[kind] - SMALL_LOT} }} }}')
    yield 'window', 'has_country_flag = sh166_last_lot'
    yield 'saving', 'has_country_flag = sh166_save'
    yield 'priority', 'NAND = { is_variable_set = sh142_bid NOT = { check_variable = { which = sh142_bid value = 7 } } }'
    yield 'review', 'NOR = { has_country_flag = sh_w98_wait has_country_flag = sh_refit28_due }'
    yield 'stock', 'sh166_ready = no'
    yield 'navy', 'OR = { '+' '.join(routes)+' }'
    yield 'gap', 'OR = { '+' '.join(choices)+' }'
    yield 'budget', 'sh166_bid_open = yes'
    yield 'mandate', 'sh166_save_live = yes'
    # A confirmed final lot can release the SAVE immediately. The same
    # motive must still cover the next day's strategic refresh (.16606).
    yield 'refresh', 'OR = { NOT = { has_country_flag = sh166_response } sh206_alert_for = { DAYS = 1 } }'
    yield 'frontier_refresh', 'OR = { NOT = { has_country_flag = sh166_expansion } sh166_frontier = { DAYS = 1 } }'


def reserve_lot(targets):
    return '\n   '.join(term for _, term in reserve_terms(targets))


RECEIPT = 'set_variable = { which = sh195_receipt value = 1 }'


def reserve_receipt(good):
    """Certify the lot before snapshots expire. The caller reviews it on return."""
    kind = next(kind for _, item, kind, _, _ in INPUTS if item == good)
    return f'''    if = {{
     limit = {{ check_variable = {{ which = sh142_bid value = 10 }} {reserve_route(kind)} }}
     {RECEIPT}
    }}'''


RESERVE_PROBE = ' # SIHAI142 before naval material purchase\n'


def optional_topup(root, core):
    """Defer at most the last ordinary lot. All required materials must
    already cover mobilization and be within one batch of Stellar's target.
    No order, extra purchase, cooldown, or alternate budget is created here.
    """
    settings = masked(read(root, 'common/scripted_variables/stellarai_vars_market.txt'))
    def value(k):
        found = re.findall(r'(?m)^\s*@stellarai_market_'+k+r'\s*=\s*(\S+)',settings)
        need(len(found)==1 and found[0].isdigit() and int(found[0])>0,'Review fleet sizing '+k)
        return int(found[0])
    targets = reserve_targets(core)
    mult = value('food_mineral_buffer_mult')
    need(value('medium_navy_capacity')<value('large_navy_capacity') and mult==2,
         'Review market capacity tiers')
    bands=[]
    for size in ('small','medium','large'):
        cap = []
        if size!='small':
            cap.append('max_naval_capacity >= @stellarai_market_'+size+'_navy_capacity')
        if size!='large':
            next_size = 'medium' if size=='small' else 'large'
            cap.append('max_naval_capacity < @stellarai_market_'+next_size+'_navy_capacity')
        target, lot = value(size+'_buffer'),value(size+'_batch')
        need(target>lot and lot in (25,50,100,250,500), 'Review fleet batch size')
        for kind,good,scale in (('alloy','alloys',1),('food','food',mult),('mineral','minerals',mult)):
            threshold = max(targets[kind], target*scale-lot)
            cap.append('OR = { stellarai_'+kind+'_navy = no has_resource = { type = '+good+
                       ' amount >= '+str(threshold)+' } }')
        bands.append('        AND = {\n            '+'\n            '.join(cap)+'\n        }')
    return '''# Call only after sh128_ship_bias, which already requires a qualifying
# neighbour. Retain the bid if even one assessed peer is at parity or
# cannot be confirmed engaged away. Unknown deployments never count.
sh290_defer = {
    is_difficulty > 3
    OR = { stellarai_alloy_navy = yes stellarai_food_navy = yes stellarai_mineral_navy = yes }
    OR = {
'''+'\n'.join(bands)+'''
    }
    NOT = {
        any_neighbor_country = {
            sh128_pair = yes
            OR = {
                prev = { relative_power = { who = prev category = fleet value = equivalent } }
                sh289_tied = no
            }
        }
    }
}
'''


def ship_market(root, core):
    """Let an active fleet commitment use Stellar's own last purchase slot.

    No new transaction routine. The original three reasons always take
    precedence, so they never consume a Sihai cooldown or get credit here.
    """
    src = read(root, NAVAL)
    targets = reserve_targets(core)
    original = block(src, SHIP_BUY)
    limit = block(original.split('#', 1)[0], 'limit')
    reasons = block(limit, 'OR')
    need(compact(reasons) == 'OR={stellarai_opportunity_ready=yesstellarai_war_fleet_push=yesstellarai_long_war_refit=yes}'
         and compact(limit.replace(reasons, '')) == 'limit={stellarai_foundation_ready=yes'
         'stellarai_war_economy_sustainable=yesNOT={stellarai_basic_econ_recovery_needed=yes}'
         'NOR={has_deficit=volatile_moteshas_deficit=exotic_gaseshas_deficit=rare_crystals}}'
         and compact(src) == compact(original) and 'sh142_' not in src,
         '请复核舰船材料采购资格')
    for good in MATERIALS:
        need(compact(original).count('script=stellarai/market_ship_resourceRESOURCE='+good+'BUFFER_MULT=') == 1,
             '请复核舰船材料采购入口 '+good)
    # Choose exactly one motive under the current country ROOT. A temporary
    # variable never carries authorization across a monthly tick.
    motives = (
        ('refit', 'OR = { sh135_build_alloys = yes sh135_build_food = yes }'),
        ('muster', 'sh149_muster = yes'),
        ('warning', 'sh132_dispatch = yes'),
        ('truce', 'sh149_after_truce = yes'),
        ('secret', 'sh_mask80_stellar = yes'),
        ('alarm', 'sh128_alarm = yes'),
        ('intel', 'sh128_ship_bias = yes sh290_defer = no'),
        ('preflight', PREFLIGHT),
        ('recovery', RECOVERY),
        ('reserve', reserve_lot(targets)),
    )
    select, report = [], []
    for i, (why, check) in enumerate(motives, 1):
        arm = 'if' if i == 1 else 'else_if'
        gate = 'if' if why in ('preflight','recovery','reserve') else arm
        select.append(f'  {gate} = {{ limit = {{ {check} }} set_variable = {{ which = sh142_bid value = {i} }} }}')
        report.append(f'  {arm} = {{ limit = {{ check_variable = {{ which = sh142_bid value = {i} }} }} '
                      f'log = "SIHAI142 NAVY reason {why}" }}')
    original_gate = reasons.strip()
    extra = ''' if = { limit = { is_variable_set = sh195_receipt } clear_variable = sh195_receipt }
 if = { limit = { is_variable_set = sh142_bid } clear_variable = sh142_bid }
 if = {
  limit = {
   is_same_value = root
   is_at_war = no
   sh_028_active = yes
   stellarai_managed_empire = yes
   NOT = { has_country_flag = sh142_supply_rest }
   OR = {
    has_country_flag = sh_refit28_build
    has_country_flag = sh_refit28_due
    has_country_flag = sh_w30_ship
    has_country_flag = sh_dispatch28_fund
    has_country_flag = sh_arm43_ready
    has_country_flag = sh_w98_wait
    has_country_flag = sh_mask80_cast
    has_country_flag = sh166_last_lot
    AND = { has_country_flag = sh_any_assessment is_militarist = yes }
   }
   NOT = { ''' + original_gate + ''' }
   check_variable = { which = stellarai_market_purchase_count value < @stellarai_market_purchase_limit }
   check_variable = { which = stellarai_market_strategic_done value = 0 }
   used_naval_capacity_percent < 1
  }
  if = {
   limit = { sh_mask80_route = yes }
''' + indent('\n'.join(select[:7]), ' ') + '''
  }
''' + '\n'.join(select[7:]) + '''
 }
'''
    # Record only this invocation. Never infer a ship order from a material
    # purchase. For dual-input navies Stellar can buy at most one material.
    # The bought flags span the whole market tick. Food relief may have
    # happened before a naval mineral purchase. Only a 0 -> 1 transition
    # since this call may identify the new material, in addition to both
    # stock deltas. Stellar forbids buying the same good twice in a tick.
    snapshots = '   export_resource_stockpile_to_variable = { resource = trade variable = sh142_old_trade }\n'
    snapshots += '\n'.join(f'''   if = {{
    limit = {{ check_variable = {{ which = stellarai_market_bought_{good} value = 0 }} }}
    export_resource_stockpile_to_variable = {{ resource = {good} variable = sh142_old_{good} }}
   }}
   else_if = {{ limit = {{ is_variable_set = sh142_old_{good} }} clear_variable = sh142_old_{good} }}''' for good in MATERIALS)
    start = '''  if = {
   limit = { is_variable_set = sh142_bid }
''' + snapshots + '''
  }'''
    finish = ''' if = {
  limit = {
   is_variable_set = sh142_bid
   check_variable = { which = stellarai_market_strategic_done value = 1 }
  }
  set_timed_country_flag = { flag = sh142_supply_rest days = 180 }
  if = {
   limit = { check_variable = { which = sh142_bid value = 10 } }
   remove_country_flag = sh166_last_lot
  }
  if = {
   limit = { check_variable = { which = sh142_bid value = 8 } }
   set_timed_country_flag = { flag = sh150_prefunded days = 190 }
  }
''' + '\n'.join(report) + '''
  export_resource_stockpile_to_variable = { resource = trade variable = sh142_paid }
'''
    for i, good in enumerate(MATERIALS):
        arm = 'if' if i == 0 else 'else_if'
        # Reject ambiguous receipts before crediting any bid. A previous
        # purchase has no old snapshot and cannot be a competing transition.
        unique = '\n'.join(
            f'     NAND = {{ is_variable_set = sh142_old_{other} check_variable = {{ which = stellarai_market_bought_{other} value = 1 }} }}'
            for other in MATERIALS if other != good)
        finish += f'''  {arm} = {{
   limit = {{ is_variable_set = sh142_old_{good} check_variable = {{ which = stellarai_market_bought_{good} value = 1 }} }}
   export_resource_stockpile_to_variable = {{ resource = {good} variable = sh142_received }}
   if = {{
    limit = {{
     is_variable_set = sh142_old_trade is_variable_set = sh142_paid
     is_variable_set = sh142_old_{good} is_variable_set = sh142_received
     check_variable = {{ which = sh142_paid value < sh142_old_trade }}
     check_variable = {{ which = sh142_received value > sh142_old_{good} }}
{unique}
    }}
    log = "SIHAI142 NAVY paid {good} country=[Root.GetName]"
{reserve_receipt(good)}
   }}
   else = {{ log = "SIHAI142 NAVY unconfirmed {good} country=[Root.GetName]" }}
  }}
'''
    finish += '''  else = { log = "SIHAI142 NAVY unconfirmed unknown country=[Root.GetName]" }
 }
 if = {
  limit = { is_variable_set = sh142_bid }
  clear_variable = sh142_bid
'''
    for key in ('paid','received','old_trade',*('old_'+x for x in MATERIALS)):
        finish += '  if = { limit = { is_variable_set = sh142_'+key+' } clear_variable = sh142_'+key+' }\n'
    finish += ' }\n'
    # Protect the country name through both expansions of the market effect.
    finish = finish.replace('country=[Root.GetName]', r'country=\\[Root.GetName]')
    # sh135_build_* and sh152_refit_gap check a yard for the lost hull.
    # sh166_save_live checks the same navy-specific yard as bids 2–8. An ordinary
    # shipyard cannot qualify a fauna navy, and a beastport can.
    allowed = reasons[:-1] + ''' AND = {
     is_variable_set = sh142_bid
     OR = {
      check_variable = { which = sh142_bid value = 1 }
      check_variable = { which = sh142_bid value = 9 }
      check_variable = { which = sh142_bid value = 10 }
      AND = {
       OR = {
        check_variable = { which = sh142_bid value = 2 }
        check_variable = { which = sh142_bid value = 3 }
        check_variable = { which = sh142_bid value = 4 }
        check_variable = { which = sh142_bid value = 5 }
        check_variable = { which = sh142_bid value = 6 }
        check_variable = { which = sh142_bid value = 7 }
        check_variable = { which = sh142_bid value = 8 }
       }
       sh150_muster_yard = yes
      }
     }
    }
   }'''
    body = committed_lots(original[original.index('{')+1:-1], root, targets)
    return SHIP_BUY+' = {\n'+extra+RESERVE_PROBE+body.replace(limit, limit.replace(reasons, allowed)+'\n'+start, 1)+finish+'}\n'


def verify(base, root):
    need(read(base, MARKET) == prepare(root), '合集内采购次序被覆盖')
    cover = compact(block(read(base, MARKET), BUY))
    need(cover.count('sh_tight140_ticket=yes') == cover.count('sh_tight140_consume=yes') == 1
         and cover.index('sh_tight140_consume=yes') > cover.rindex('sh133_market_minerals=yes'),
         '矿物答复只能用于本次市场复核')
    worker = compact(read(base, 'events/111_stellarai_commitment_events.txt'))
    need(worker.count('stellarai_run_monthly_market=yes') == 1 and
         'id=stellarai_commitment.906' in worker and
         'stellarai_run_monthly_market=yes' in worker.split('id=stellarai_commitment.906',1)[1].split('country_event={',1)[0],
         '请复核月度市场调用')
    folder = 'common/inline_scripts/stellarai/market_'
    naval = read(base, NAVAL)
    core = read(base, RESERVE_CORE)
    need(naval == ship_market(root, core), '舰船材料采购被覆盖')
    route = read(base,'common/scripted_triggers/sihai_mask80_route.txt')
    need(route.count(optional_topup(root,core))==1, '军情采购与舰容目标不符')
    gates = compact(naval)
    naval_bids = ''.join('check_variable={which=sh142_bidvalue='+str(i)+'}' for i in range(2,9))
    need(gates.count('AND={OR={'+naval_bids+'}sh150_muster_yard=yes}') == 1
         and 'sh_yard_alternative=' not in gates,
         '请复核舰材采购使用的普通船坞或兽港')
    need('has_country_flag=sh_dispatch28_fundhas_country_flag=sh_arm43_ready' in gates
         and 'limit={sh149_muster=yes}set_variable={which=sh142_bidvalue=2}' in gates
         and 'limit={sh149_after_truce=yes}set_variable={which=sh142_bidvalue=4}' in gates
         and 'OR={check_variable={which=sh142_bidvalue=2}check_variable={which=sh142_bidvalue=4}}'
             'stellarai_alloy_navy=yesstellarai_food_navy=no}set_variable={which=stellarai_market_buffervalue=550}' in gates
         and re.findall(r'log = "SIHAI142 NAVY reason (\w+)"', naval) ==
         ['refit', 'muster', 'warning', 'truce', 'secret', 'alarm', 'intel', 'preflight', 'recovery', 'reserve'],
         '请复核动员、盟友预警和战后警戒的舰材采购次序')
    need('limit={sh_mask80_route=yes}if={limit={OR={sh135_build_alloys=yes' in gates
         and 'which=sh142_bidvalue=7}}}if={limit={NOT={is_variable_set=sh142_bid}has_country_flag=sh_w98_wait' in gates
         and 'sh150_review_preempted=nosh_posture42_hold=noused_naval_capacity_percent<0.8'
             'has_resource={type=energyamount>400}sh_w98_stock=nosh_w98_consider=yes' in gates
         and 'count_neighbor_country={count=1limit={root={has_country_flag=sh_w142_review@prev}}}'
             'any_neighbor_country={root={has_country_flag=sh_w142_review@prevsh151_review_rights={PEER=prev}}'
             'sh_w30_contact=yes}}set_variable={which=sh142_bidvalue=8}' in gates
         and 'which=sh142_bidvalue=8}}sh150_muster_yard=yes' in gates
         and gates.count('flag=sh150_prefundeddays=190') == 1
         and gates.count('which=stellarai_market_batch_capvalue=@stellarai_market_small_batch') == 4
         and 'which=stellarai_market_buffervalue=375' in gates
         and 'sh_w98_commit' not in gates and 'country_event=' not in gates and 'sh_mode30_enter' not in gates,
         '请复核待审动员的原对象、支付上限和独立复查')
    need(gates.count('if={limit={'+compact(RECOVERY)+'}set_variable={which=sh142_bidvalue=9}}') == 1
         and 'which=sh142_bidvalue=1}check_variable={which=sh142_bidvalue=9}check_variable={which=sh142_bidvalue=10}AND={OR={'+naval_bids in gates
         and 'which=sh142_bidvalue=9}}set_variable={which=stellarai_market_batch_capvalue=@stellarai_market_small_batch}'
         'if={limit={stellarai_alloy_navy=yes}set_variable={which=stellarai_market_buffervalue=1300}}'
         'else={set_variable={which=stellarai_market_buffervalue=800}}' in gates
         and 'flag=sh142_supply_restdays=180' in gates,
         '请复核战后复议前的单批舰材采购')
    need(gates.count('sh166_bid_open=yessh166_save_live=yes'
                     'OR={NOT={has_country_flag=sh166_response}sh206_alert_for={DAYS=1}}'
                     'OR={NOT={has_country_flag=sh166_expansion}sh166_frontier={DAYS=1}}'
                     '}set_variable={which=sh142_bidvalue=10}}') == 1,
         '请复核末批付款前的防御和拓疆依据是否覆盖次日刷新')
    targets = reserve_targets(core)
    need(gates.count('if={limit={'+compact(reserve_lot(targets))+'}set_variable={which=sh142_bidvalue=10}}') == 1
         and gates.count('which=sh142_bidvalue=10}}remove_country_flag=sh166_last_lot') == 1
         and gates.startswith(SHIP_BUY+'={if={limit={is_variable_set=sh195_receipt}clear_variable=sh195_receipt}')
         and gates.count('sh195_receipt') == 2 + len(MATERIALS)
         and gates.count('set_variable={which=sh195_receiptvalue=1}') == len(MATERIALS)
         and 'sh195_filled=' not in gates and 'sh166_release=' not in gates,
         '请复核末批储备采购及转交核心复核的权限')
    mixed = ('sh166_needs_minerals=yesstellarai_mineral_navy=yes'
             'has_resource={type=mineralsamount>650}resource_income_compare={resource=mineralsvalue>6}')
    need(gates.count(mixed) == 2 and mixed in compact(reserve_receipt('food')),
         '请复核混合舰最后一笔食物补买的矿物余量和回执')
    # Only one arm runs. Check the original guards in both copies.
    order = re.findall(r'script=stellarai/market_ship_resourceRESOURCE=(\w+)BUFFER_MULT=', gates)
    need(order==['alloys','minerals','food','food','minerals'], 'Review mixed or normal ship purchasing order')
    for good,threshold in (('alloys',450),('food',650),('minerals',650)):
        copies = order.count(good)
        need(gates.count(f'which=sh142_bidvalue=8}}has_resource={{type={good}amount>{threshold}}}') == copies,
             '请复核待审动员所缺的舰材 '+good)
        before='limit={check_variable={which=stellarai_market_bought_'+good+'value=0}}export_resource_stockpile_to_variable={resource='+good+'variable=sh142_old_'+good+'}'
        after='limit={is_variable_set=sh142_old_'+good+'check_variable={which=stellarai_market_bought_'+good+'value=1}}'
        charge='script=stellarai/market_ship_resourceRESOURCE='+good
        kind = next(kind for _, item, kind, _, _ in INPUTS if item == good)
        guard = ('NAND={is_variable_set=sh142_bidcheck_variable={which=sh142_bidvalue=10}'
                 'sh166_'+kind+'=no}}inline_script={'+charge)
        scale = 1 if kind == 'alloy' else 2
        buffer = (targets[kind] + SMALL_LOT) // scale
        branch = f'limit={{sh166_{kind}=yes}}set_variable={{which=stellarai_market_buffervalue={buffer}}}'
        for arm, lot in (('if',25),('else_if',50)):
            branch += (arm + '={limit={has_resource={type=' + good + 'amount>=' + str(targets[kind]-lot)
                       + '}}set_variable={which=stellarai_market_batch_capvalue=' + str(lot) + '}}')
        need(gates.count(guard) == copies and gates.count(branch+'}') == 1,
             '请复核末批采购只使用当前舰制的主材 '+good)
        receipt = 'log = "SIHAI142 NAVY paid '+good+r' country=\\[Root.GetName]"'
        need(naval.count(receipt+'\n'+reserve_receipt(good)) == 1,
             '仅本笔已确认、与主材相符的末批采购可转交核心 '+good)
        confirmation = gates.split(after, 1)[-1].split('}log=', 1)[0]
        need(gates.count(before)==gates.count(after)==1 and gates.count(charge)==copies
             and gates.index(before)<gates.index(charge)<=gates.rindex(charge)<gates.index(after)
             and 'which=sh142_paidvalue<sh142_old_trade' in confirmation
             and 'which=sh142_receivedvalue>sh142_old_'+good in confirmation
             and all('NAND={is_variable_set=sh142_old_'+other+'check_variable={which=stellarai_market_bought_'+other+'value=1}}'
                     in confirmation for other in MATERIALS if other != good),
             '请复核本月先买过的物资与本次舰材交易是否分开 '+good)
    book = read(base, MARKET)
    need(compact(book).count(SHIP_BUY+'=yes') == 1 and compact(book).count('sh195_filled=yes') == 1 and
         compact(block(book, 'stellarai_market_refill_buffers')).endswith(
             'check_variable={which=stellarai_market_purchase_countvalue<@stellarai_market_purchase_limit}}'
             +SHIP_BUY+'=yesif={limit={is_variable_set=sh195_receipt}'
             'sh195_filled=yesclear_variable=sh195_receipt}}}') and
         'set_variable={which=stellarai_market_strategic_donevalue=0}' in compact(block(book, 'stellarai_market_begin')),
         '请复核民需之后的舰船采购位置')
    for suffix in ('marks_reset', 'buy_need', 'buy_need_lot', 'buy_by_war_state', 'buy_shortage',
                   'ship_resource', 'buy_strategic'):
        name = folder+suffix+'.txt'
        need(read(base, name) == read(root, name), '合集改变了采购扣款或记录 '+name)
    need(all('which=stellarai_market_'+action+'_$RESOURCE$value=0' in
             compact(read(base, folder+'marks_reset.txt')) for action in ('bought','sold')),
         '请复核每月采购标志初始化')
    charge = compact(read(base, folder+'buy_shortage.txt'))
    naval_charge = compact(read(base, folder+'buy_strategic.txt'))
    need(all(key in naval_charge for key in (
         'which=stellarai_market_purchase_countvalue<@stellarai_market_purchase_limit',
         'NOT={check_variable={which=stellarai_market_strategic_donevalue=1}}',
         'NOT={check_variable={which=stellarai_market_sold_$RESOURCE$value=1}}',
         'NOT={check_variable={which=stellarai_market_bought_$RESOURCE$value=1}}',
         'can_buy_on_market=$RESOURCE$', 'which=stellarai_market_gapvalue>=$AMOUNT$',
         'which=stellarai_market_batch_capvalue>=$AMOUNT$',
         'which=stellarai_market_trade_valuevalue<=stellarai_market_price_ceiling',
         'which=stellarai_market_trade_valuevalue<=stellarai_market_spend_limit',
         'subtract=stellarai_market_trade_valuevalue>=@stellarai_strategic_trade_floor',
         'add_resource={trade=-1mult=stellarai_market_trade_value}add_resource={$RESOURCE$=$AMOUNT$}'
         'change_variable={which=stellarai_market_purchase_countvalue=1}'
         'set_variable={which=stellarai_market_bought_$RESOURCE$value=1}'
         'set_variable={which=stellarai_market_strategic_donevalue=1}')),
         '请复核舰船材料采购的限价、限额、扣款和入账')
    need('add_resource={trade=-1mult=stellarai_market_trade_value}'
         'add_resource={$RESOURCE$=$AMOUNT$}'
         'change_variable={which=stellarai_market_purchase_countvalue=1}'
         'set_variable={which=stellarai_market_bought_$RESOURCE$value=1}' in charge,
         '请复核采购支出与买入标志')
