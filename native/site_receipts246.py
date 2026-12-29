"""Isolated outpost observation only. No player rule, target or new pulse."""
from prepare_dpe46 import need

SETTLE = 'events/sihai_settlement.txt'
DIGITS = 'abcdefghij'


def effects():
    # Each country numbers only its own already visible, eligible sites.
    # A tag lives until after this trial closes. No counter wraps and no
    # ticket is reused, even if ownership changes or the country vanishes.
    encode, decode = [], []
    for i,letter in reversed(list(enumerate(DIGITS))):
        bit = 1 << i
        encode.append(f"""
        if = {{
            limit = {{ check_variable = {{ which = sh246_tmp value >= {bit} }} }}
            set_timed_star_flag = {{ flag = shz{letter}$PAIR$ days = 18000 }}
            subtract_variable = {{ which = sh246_tmp value = {bit} }}
        }}""")
        decode.append(f"""
    if = {{
        limit = {{ has_star_flag = shz{letter}$PAIR$ }}
        change_variable = {{ which = sh246_tmp value = {bit} }}
    }}""")
    register = r"""
sh246_register = {
    if = {
        limit = {
            has_star_flag = shlo$PAIR$
            NOT = { has_star_flag = shzk$PAIR$ }
            root = {
                OR = {
                    NOT = { is_variable_set = sh246_next }
                    check_variable = { which = sh246_next value < 1023 }
                }
            }
        }
        root = {
            if = {
                limit = { NOT = { is_variable_set = sh246_next } }
                set_variable = { which = sh246_next value = 0 }
            }
            change_variable = { which = sh246_next value = 1 }
        }
        set_variable = { which = sh246_tmp value = root.sh246_next }
        log = "SIHAI246 SEEN $PAIR$ \\[This.sh246_tmp] / \\[This.GetName]"
""" + ''.join(encode) + r"""
        set_timed_star_flag = { flag = shzk$PAIR$ days = 18000 }
        clear_variable = sh246_tmp
    }
}

"""
    # Keep only the session/actor in the engine macro. Event labels must be
    # literal so a partially expanded label cannot silently lose a receipt.
    stamp = r"""
sh246_STAGE = {
    set_variable = { which = sh246_tmp value = 0 }
""" + ''.join(decode) + r"""
    log = "SIHAI246 LABEL $PAIR$ \\[This.sh246_tmp] / \\[This.GetName]"
    clear_variable = sh246_tmp
}
"""
    return register + ''.join(stamp.replace('STAGE', key.lower()).replace('LABEL', key)
                              for key in ('CHECK','POST'))


def dispatch(slots,run,step):
    # CHECK runs in the callback ship's system. POST runs from the original
    # builder country, after its next-day system, station and control checks.
    start = step == 'CHECK'
    who = 'root.owner' if start else 'root'
    entries=[]
    for c in slots:
        pair=c+'_'+run
        key='shzl'+pair
        condition = f'NOT = {{ has_star_flag = {key} }}' if start else f'has_star_flag = {key}'
        retire = f'set_timed_star_flag = {{ flag = {key} days = 18000 }}' if start else ''
        entries.append(f"""
            {'if' if not entries else 'else_if'} = {{
                limit = {{
                    {who} = {{ has_country_flag = sh243_actor_{c} }}
                    has_star_flag = shzk{pair}
                    {condition}
                }}
                {retire}
                sh246_{step.lower()} = {{ PAIR = {pair} }}
            }}""")
    return """
        if = {
            limit = { has_global_flag = sh233_trial }
""" + ''.join(entries) + """
        }"""


def wire(settle, sample, slots, run):
    place='sh243_place = { PAIR = $PAIR$ }'
    start='else = { log = "SIHAI239 CHECK open [Root.Owner.GetName] / [This.GetName]" }'
    success='log = "SIHAI239 POST [Root.GetName] / [From.GetName]"'
    need(sample.count(place)==settle.count(start)==settle.count(success)==1
         and 'sh246_' not in sample+settle and 'id = sihaiwater.244 days = 1' in settle,
         'Outpost observer requires the next-day station receipts')
    sample=sample.replace(place,place+'\n                        sh246_register = { PAIR = $PAIR$ }')
    settle=settle.replace(start,start+dispatch(slots,run,'CHECK'))
    settle=settle.replace(success,success+'\n            from = {'+dispatch(slots,run,'POST')+'\n            }')
    return settle, effects()+sample
