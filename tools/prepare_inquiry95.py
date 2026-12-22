"""Share one live verification check between EED/CCO and the inquiry menu."""
from check_espionage_stack import STRATEGIES, POLICIES, top, menu
from prepare_dpe46 import block, compact, masked, need
from prepare_owners80 import PREFIX
from prepare_operations92 import ADAPTER

PEACE = {
    '00_base_strategies.txt': ('default_empire', 'agro_empire', 'corp_empire', 'diplo_empire'),
    '01_federation_members.txt': ('federation_empire', 'agro_federation_empire',
                                   'corp_federation_empire', 'diplo_federation_empire'),
}
# These are spy-network weights. Do not zero a country's strategy, block
# another target, touch a running operation or alter any action's cost.
# Copy the policy conditions at generation time. Wrapping sh79_network
# in one more trigger would exceed our eight-level budget including stock.
def prepare(entries, order):
    need(order[-1]=='mod/sihai_local80.mod', 'Review final network provider')
    inquiry=entries[ADAPTER+STRATEGIES+'/sihai_partner79.txt'].decode()
    need(list(menu(top(masked(inquiry))))==[
        ('sh79_partner_inquiry','operation_gather_information','sh79_policy_partner')],
        'Verification must only gather information')
    triggers=ADAPTER+'common/scripted_triggers/sihai_partner79.txt'
    gates=entries[triggers].decode()
    need(compact(block(gates,'sh79_network'))==
         'sh79_network={exists=ownerexists=targetowner={has_country_flag=sh79_partner'
         'sh79_clear=yessh78_funded=yessh79_same={PEER=prev.target}}is_running_espionage_operation=no}',
         'Review funding, target and cancellation guards')
    path=ADAPTER+POLICIES+'/sihai_partner79.txt'
    policy=entries[path].decode()
    check=block(policy,'modifier')
    need(compact(check)=='modifier={sh79_network=yessh_probe28_station=yesis_spynetwork_level>=10'
         'has_available_spy_power>=10weight=15}', 'Review gather eligibility')
    conditions=check.split('{',1)[1].split('weight = 15')[0].strip()
    need(compact(conditions)+'weight=15}'==compact(check).split('{',1)[1],
         'Unexpected inquiry policy layout')
    # Short-circuit unrelated networks before the full funding checks.
    ready='exists = owner exists = target owner = { has_country_flag = sh79_partner has_country_flag = sh79_peer@prev.target } '+conditions
    adjustment='\n\t\tmodifier = { '+ready+' factor = 0 }\n\t'
    # Only inspect the selected network, after the observer and subject
    # identities have been recorded. No new monthly scan or country flags.
    event=ADAPTER+'events/sihai_covert78.txt'
    source=entries[event].decode()
    staff='else = { log = "SIHAI79 PARTNER proposed staffed" }\n                    }'
    need(source.count(staff)==1,'Review staffed nomination scope')
    note='\n                    if = { limit = { '+ready+' } log = "SIHAI95 VERIFY ready [Root.GetName] / [This.Target.GetName]" }'
    entries[event]=source.replace(staff,staff+note).encode()
    for filename,names in PEACE.items():
        path=PREFIX+STRATEGIES+'/'+filename
        before=after=entries[path].decode()
        for name in names:
            strategy=block(after,name)
            need('is_at_war=no' in compact(block(strategy,'strategy_weight')),
                 'Unexpected wartime strategy '+name)
            network=block(strategy,'network_weight')
            new=strategy.replace(network,network[:-1]+adjustment+'}',1)
            after=after.replace(strategy,new,1)
        need(after.count(adjustment)==len(names) and after.replace(adjustment,'')==before and
             list(menu(top(masked(after))))==list(menu(top(masked(before)))),
             'Only ordinary peacetime network scores may change')
        entries[path]=after.encode()
    print('Eight peacetime selectors yield only the staffed, actionable verification network.')
