"""Personal 4.6.2 subject preference overlay. Never redistribute generated files."""
import json
from prepare_dpe46 import block, compact, masked, need, read

STOCK='common/diplomatic_actions/00_actions.txt'
MERGED='common/diplomatic_actions/zzz_actions.txt'
ROUTE='common/scripted_triggers/sihai_vassals91_route.txt'
ON='shv91_route = { always = yes }\n'
ACTION='action_demand_subjugation'


def subject_files(game, merged=None):
    meta=json.loads(read(game,'launcher-settings.json'))
    need(meta.get('gameId')=='stellaris' and meta.get('rawVersion')=='v4.6.2'
         and '(9281)' in meta.get('version',''), 'Expected Stellaris 4.6.2 (9281)')
    need("# This = subject\n# From = subject's overlord\non_becoming_subject = {" in
         read(game,'common/on_actions/00_on_actions.txt'), 'Review subject event scopes')
    stock=read(game,STOCK)
    path,source=(STOCK,stock) if merged is None else (MERGED,merged)
    action=block(source,ACTION)
    original=block(action,'should_ai_propose')
    base=block(block(stock,ACTION),'should_ai_propose')
    first='modifier={mult=0from={trust={who=rootvalue<50}}}'
    extra='modifier={mult=0trust={who=rootvalue<50}}' if merged is not None else ''
    need(compact(base)=='should_ai_propose={'+first+'}' and
         compact(original)=='should_ai_propose={'+first+extra+'}', 'Review proposal trust checks')
    need('on_accept' not in masked(action) and 'on_decline' not in masked(action)
         and source.count(action)==1 and 'shv91_bid' not in source, 'Review proposal callbacks')
    # Multiply the existing score, never add to a zero. Do not replace
    # acceptance or use the actor's own trust in itself as a second veto.
    proposal=base[:-1]+'\tmodifier = { factor = 2 shv91_bid = yes }\n\t}'
    updated=action.replace(original,proposal,1)
    # Response telemetry is diagnostic only. Decline can include timeout.
    # Do not infer the sender from callback order or assign grievance.
    if merged is not None:
        updated=updated[:-1]+"""
    on_accept = {
        hidden_effect = {
            if = { limit = { exists = from } log = "SIHAI91 SUBJECT demand accept scopes [Root.GetName] / [From.GetName]" }
        }
    }
    on_decline = {
        hidden_effect = {
            if = { limit = { exists = from } log = "SIHAI91 SUBJECT demand decline scopes [Root.GetName] / [From.GetName]" }
        }
    }
}"""
    for key in ('potential','possible','proposable','ai_acceptance'):
        need(block(action,key)==block(updated,key), 'Changed protected subject rule: '+key)
    need(compact(block(updated,'should_ai_propose'))==
         'should_ai_propose={'+first+'modifier={factor=2shv91_bid=yes}}','Wrong subject preference')
    from prepare_treaties97 import treaty_scores, FILE, treaty_gates
    return {path:treaty_scores(source.replace(action,updated,1),merged is not None), ROUTE:ON,FILE:treaty_gates(merged is not None)}
