"""Shared personal overlay for the isolated collection and the three-mod profile."""
import json
from prepare_dpe46 import block, compact, need, read, subscription


def private_readiness(stellar):
    # Only a local assembly can extend Stellar's real spending selector.
    # Keep the three original arms byte-for-byte. Its own sustainability
    # check works in peace too: no crisis and positive income for every
    # required navy input, including combined food + mineral fleets.
    focus='common/scripted_triggers/stellarai_reactive_triggers.txt'
    source=read(stellar,focus,28909)
    entry='stellarai_fleet_readiness_focus = {\n  OR = {\n'
    selector=compact(block(source,'stellarai_fleet_readiness_focus'))
    need(selector=='stellarai_fleet_readiness_focus={OR={stellarai_opportunity_ready=yes'
                   'stellarai_science_lead_fleet_conversion=yesstellarai_should_rebuild_fleet=yes}}',
         'Review upstream Stellar readiness conditions')
    for budget in ('00_minerals_budget','01_alloys_budget','stellarai_strategy_budgets'):
        need('stellarai_fleet_readiness_focus=yes' in compact(read(stellar,'common/ai_budget/'+budget+'.txt')),
             'Review fleet funding in '+budget)
    need(source.count(entry)==1 and 'sh_mask80_stellar' not in source,
         'Changed Stellar military budget')
    return {
        focus:source.replace(entry,entry+'    sh_mask80_stellar = yes\n    AND = { sh_mask80_route = yes sh_stellar_owner89 = yes has_country_flag = sh_w30_ship sh_mode30_muster = yes NOT = { has_country_flag = sh_w30_hold } sh_posture42_hold = no sh_arm43_funds = yes sh_w30_ready = yes }\n',1),
        'common/scripted_triggers/sihai_mask80_route.txt':"""sh_mask80_route = {
    has_country_flag = sh_stellar79
    stellarai_war_economy_sustainable = yes
    OR = { stellarai_food_navy = no has_resource = { type = food amount > 650 } }
    OR = { stellarai_mineral_navy = no has_resource = { type = minerals amount > 650 } }
}
""",
    }


def standalone_readiness(game, ws):
    meta=json.loads(read(game,'launcher-settings.json'))
    need(meta.get('gameId')=='stellaris' and meta.get('rawVersion')=='v4.6.2'
         and '(9281)' in meta.get('version',''),'Expected Stellaris 4.6.2 (9281)')
    stellar=subscription(ws,'3610149307','0.21.8','v4.6.2')
    need('name="Stellar AI"' in read(stellar,'descriptor.mod'),'Review Stellar name')
    eligible=block(read(stellar,'common/scripted_triggers/stellarai_planning_triggers.txt'),
                   'stellarai_managed_empire')
    need(compact(eligible)=='stellarai_managed_empire={is_ai=yesis_country_type=defaultis_nomadic=no'
                            'NOT={has_origin=origin_nomadic_purger}}','Review economic ownership')
    return private_readiness(stellar)
