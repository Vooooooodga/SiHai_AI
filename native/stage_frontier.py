"""One session, no saved credentials. Country views for growth, single proposals for claims."""
from prepare_dpe46 import read, need

SLOTS = "0123456789abcdefghijklmnopqrstuv"
START = 'events/sihai_start.txt'
BRIDGE = 'common/scripted_effects/sihai_bridge.txt'
CLEAR = 'common/scripted_effects/sihai_survey.txt'


ARMS = ('control','once','claim-control','claim-once','survey-control','survey-once')

def overlay(mod, start, run, arm):
    need(arm in ARMS and len(run) == 16
         and run.isdecimal(), 'Frontier trial parameters')
    claim = arm.startswith('claim-')
    need('SIHAI232 RULE' not in read(mod, 'common/game_rules/00_rules.txt'),
         'Do not combine site selection with a game-rule experiment')
    begin = 'log = "SIHAI START 1.1.0 single player"'
    load = 'log = "SIHAI NATIVE RESUME 1.1.0"'
    need(start.count(begin) == start.count(load) == 1 and 'sh233_' not in start,
         'Expected a fresh single-player trial')
    clear = read(mod, CLEAR)
    anchor = '    remove_country_flag = sh232_selected'
    need(clear.count(anchor)==1 and 'sh233_' not in clear,
         'Expected a clean cancellation path')
    start = start.replace(begin, begin + f"""
        if = {{
            limit = {{ is_multiplayer = no is_ironman = no NOT = {{ has_global_flag = sh233_started }} }}
            set_global_flag = sh233_started
            set_timed_global_flag = {{ flag = sh233_trial days = 18000 }}
            log = "SIHAI233 RUN {run} {arm}"
        }}""")
    if not claim:
        import local_map243
        # In both arms the host sees the same rules and its own choices.
        # No script is allowed to nominate a particular ship or destination.
        return local_map243.overlay(mod,start,clear,load,run,arm)
    entries, revoke = [], []
    label = 'shx'+('t' if arm.endswith('once') else 'c')
    for i, letter in enumerate(SLOTS):
        tag = label + letter + '_' + run
        need(len(tag) == 22, 'Short key length')
        peer = 'shxp'+letter+'_'+run
        bind = f'owner = {{ set_timed_country_flag = {{ flag = {peer} days = 90 }} }}'
        peer_read = f'owner = {{ has_country_flag = {peer} }}'
        entries.append(f"""
                        {'if' if i==0 else 'else_if'} = {{
                            limit = {{ NOT = {{ has_global_flag = sh233_used_{letter} }} }}
                            set_global_flag = sh233_used_{letter}
                            set_timed_star_flag = {{ flag = {tag} days = 90 }}
                            root = {{ set_timed_country_flag = {{ flag = {tag} days = 90 }} }}
                            {bind}
                            if = {{
                                limit = {{ has_star_flag = {tag} root = {{ has_country_flag = {tag} }} {peer_read} }}
                                log = "SIHAI233 SITE {run} {letter} [Root.sh_trace44_a] [Root.sh_trace44_b] [Root.sh_trace44_c] [Root.sh_trace44_d] / [Root.GetName] / [This.GetName]"
                            }}
                            else = {{ log = "SIHAI233 UNPAIRED {letter}" }}
                        }}""")
        revoke.append(f"    remove_country_flag = {tag}")
    removal = '\n'.join(revoke)
    # A slot is never recycled. Orphan star tags cannot authorize anyone
    # and expire on their own. No global search except at single-player load.
    clear = clear.replace(anchor, anchor + '\n' + removal)
    start = start.replace(load, load + '\n        remove_global_flag = sh233_trial'
                          '\n        every_country = {\n' + removal + '\n        }')
    bridge = read(mod, BRIDGE)
    guide = 'set_timed_country_flag = { flag = sh_site63_guide_claim days = 359 }'
    need(bridge.count(guide)==1 and 'sh_claim70_peer@prev' in bridge, 'Review peer acceptance')
    # No global target search and no effect on a human owner. Pair
    # only a visible candidate of the peer actually approved in .7110.
    attach = """
            if = {
                limit = {
                    has_global_flag = sh233_trial
                    is_ai = yes is_country_type = default is_same_value = root
                    is_at_war = no has_country_flag = sh_stellar79
                    exists = event_target:sh230_claim exists = event_target:sh229_peer
                    event_target:sh230_claim = {
                        sh229_site_claim = yes
                        owner = {
                            is_ai = yes has_communications = root
                            root = { has_country_flag = sh_claim70_peer@prev }
                        }
                    }
                }
                event_target:sh230_claim = {""" + ''.join(entries) + """
                    else = { log = "SIHAI233 FULL" }
                }
            }"""
    # This effect contains macros and needs literal log substitutions.
    attach = attach.replace('[', chr(92)*2+'[')
    return {START:start, BRIDGE:bridge.replace(guide,guide+attach), CLEAR:clear}
