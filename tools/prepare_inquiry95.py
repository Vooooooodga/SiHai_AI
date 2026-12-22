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
    # The upstream strategy may already be active when we nominate. Let a
    # probe-only nomination also compete inside its gather slot. Keep the
    # original base score everywhere else, including on expiry or recall.
    # Use the same network scope and live guards as the six-action menu.
    probe = entries[ADAPTER+POLICIES+'/sihai_covert78.txt'].decode()
    gate = block(probe, 'sh78_policy_probe')
    need('modifier={sh78_live=yeshas_spynetwork_flag=sh86_bid_probesh78_probe=yesweight=20}' in compact(gate),
         'Review live probe selector')
    live = ('has_spynetwork_flag = sh86_bid_probe '
            'NOR = { has_spynetwork_flag = sh86_bid_tech has_spynetwork_flag = sh86_bid_muster '
            'has_spynetwork_flag = sh86_bid_industry has_spynetwork_flag = sh86_bid_infiltrate '
            'has_spynetwork_flag = sh86_bid_envoy } sh78_live = yes sh78_probe = yes')
    score = 'sh106_gather'
    output = ADAPTER+POLICIES+'/sihai_gather106.txt'
    need(output not in entries, 'Duplicate investigation policy')
    entries[output] = (score+' = {\n    weight = {\n        base = 10\n'
                       '        modifier = { '+live+' factor = 6 }\n    }\n}\n').encode()
    # Multipliers leave an upstream zero score at zero. No change to the
    # separate partner selector, budgets, operation costs or target_value.
    adjustment += 'modifier = { '+live+' factor = 2 }\n\t'
    for filename,names in PEACE.items():
        path=PREFIX+STRATEGIES+'/'+filename
        before=after=entries[path].decode()
        for name in names:
            strategy=block(after,name)
            need('is_at_war=no' in compact(block(strategy,'strategy_weight')),
                 'Unexpected wartime strategy '+name)
            network=block(strategy,'network_weight')
            new=strategy.replace(network,network[:-1]+adjustment+'}',1)
            gather = block(strategy, 'operation_gather_information')
            need(compact(gather) == 'operation_gather_information={operation_policy=fix_chance_10target_value={min=1}}',
                 'Review existing gather slot: '+name)
            new = new.replace(gather, gather.replace('fix_chance_10',score), 1)
            after=after.replace(strategy,new,1)
        need(after.count(adjustment)==len(names) and after.count(score)==len(names)
             and after.replace(adjustment,'').replace(score,'fix_chance_10')==before,
             'Only the specified network scores and gather policies may change')
        entries[path]=after.encode()
    indirect_pressure(entries)
    print('Eight peacetime selectors prioritize live probe-only bids and yield staffed partner inquiries.')


def indirect_pressure(entries):
    """Only specialize the three existing peacetime slots. Never alter a shared policy."""
    cco='mod/local_3496262792/'
    privateer=block(entries[PREFIX+POLICIES+'/00_base_policies.txt'].decode(),'war_or_rival')
    aid=block(entries[cco+POLICIES+'/covert_fleet_support_policy.txt'].decode(),'covert_fleet_support_policy')
    need(compact(privateer)=='war_or_rival={weight={base=0modifier={owner={OR={has_rival=root.targetis_at_war_with=root.target}}weight=20}}}',
         'Review upstream privateer policy')
    need(compact(aid)=='covert_fleet_support_policy={weight={base=150modifier={owner={is_neighbor_of=root.target}add=50}}}',
         'Review upstream covert fleet policy')
    # The network targets a beneficiary for CCO, but a victim for EED.
    # Existing nominations and active investigations take precedence.
    common="""
            sh_mask80_ready = yes
            has_communications = root.target
            sh_deficit = no
            NOR = {
                has_country_flag = sh78_window
                has_country_flag = sh79_partner
                has_country_flag = sh_w30_committed
                has_country_flag = sh_watch
                has_country_flag = sh_observing
            }
"""
    raid="""
            has_rival = root.target
            NOT = { has_truce = root.target }
            has_resource = { type = influence amount >= 180 }
            has_monthly_income = { resource = energy value >= 12 }
"""
    relief="""
            NOR = { has_rival = root.target is_hostile = root.target }
            has_resource = { type = alloys amount >= 2000 }
            has_resource = { type = influence amount >= 225 }
            has_monthly_income = { resource = energy value >= 5 }
            has_intel = { who = root.target intel = diplomatic_pacts }
            NOT = { has_stale_intel = { who = root.target intel = diplomatic_pacts } }
            any_rival_country = {
                has_communications = prev
                prev = {
                    has_intel = { who = prev intel = diplomatic_pacts }
                    NOT = { has_stale_intel = { who = prev intel = diplomatic_pacts } }
                }
                is_at_war_with = root.target
            }
"""
    output=PREFIX+POLICIES+'/sihai_indirect109.txt'
    need(output not in entries, 'Duplicate indirect policies')
    policies=[]
    for src,key,guard in [(privateer,'sh109_raid',raid),(aid,'sh109_aid',relief)]:
        weight=block(src,'weight').strip()
        policies.append(key+' = {\n    '+weight[:-1]+'    modifier = {\n        owner = {'
                        +common+guard+'        }\n        factor = 3\n    }\n    }\n}\n')
    entries[output]=''.join(policies).encode()
    for filename,name in [('00_base_strategies.txt','agro_empire'),
                          ('01_federation_members.txt','agro_federation_empire')]:
        path=PREFIX+STRATEGIES+'/'+filename
        before=entries[path].decode()
        old=new=block(before,name)
        slots=[('operation_arm_privateers','war_or_rival','sh109_raid')]
        if name=='agro_empire':
            slots.append(('operation_covert_fleet_support_ai','covert_fleet_support_policy','sh109_aid'))
        for op,base,revised in slots:
            slot=block(new,op)
            need(slot.count(base)==1, 'Review policy for '+name+'/'+op)
            new=new.replace(slot,slot.replace(base,revised),1)
        entries[path]=before.replace(old,new,1).encode()
    # CCO checks a network flag but writes only a date. Preserve the date
    # for existing consumers and keep the intended per-network cooldown.
    rel='events/covert_support_events.txt'
    key=PREFIX+rel
    source=entries.get(key,entries[cco+rel]).decode()
    date='set_saved_date = { key = cco_covert_fleet_support_recently_active days_from_present = 3600 expires = 3600 }'
    flag='set_timed_spynetwork_flag = { flag = cco_covert_fleet_support_recently_active days = 3600 }'
    import re
    need(source.count(date)==2 and len(re.findall(r'root\.spynetwork\s*=\s*\{\s*'+re.escape(date),source))==2
         and flag not in source, 'Review CCO support cooldown')
    entries[key]=source.replace(date,date+'\n            '+flag).encode()
    indirect_receipts(entries)


def indirect_receipts(entries):
    """Observe actual operations by a ready mask at creation, regardless of selector."""
    from prepare_eed80 import event_spans
    from prepare_operations92 import FOLDER
    actions = (
        ('RAID','operations.txt','operation_arm_privateers','operation.6202',60,180,12),
        ('AID','cco_covert_fleet_support_operations.txt','operation_covert_fleet_support_ai',
         'cco_support.3',25,150,5),
    )
    # An operation-local flag survives changes to the sponsor's role. It
    # neither authorizes a mission nor consumes a six-action nomination.
    for label,filename,name,terminal,spy,influence,energy in actions:
        path=PREFIX+FOLDER+filename
        source=entries[path].decode()
        op=block(source,name)
        create=block(op,'on_create')
        body=compact(op)
        need(all(x in body for x in ('stages=3', 'event='+terminal+'}',
             f'spy_power_cost={spy}', f'cost={{influence={influence}}}', f'upkeep={{energy={energy}}}'))
             and 'sh109_observed' not in body, 'Review operation contract '+name)
        note='''
        if = {
            limit = { exists = owner owner = { sh_mask80_ready = yes } }
            set_espionage_operation_flag = sh109_observed
            log = "SIHAI109 LABEL created"
        }
    '''.replace('LABEL',label)
        revised=source.replace(op,op.replace(create,create[:-1]+note+'}',1),1)
        need(revised.count(note)==1 and revised.replace(note,'')==source,'Review creation '+name)
        entries[path]=revised.encode()

    def observe(filename,ident,markers):
        path=PREFIX+'events/'+filename
        source=entries[path].decode()
        start,end=next((i,j) for key,kind,i,j in event_spans(source)
                       if key==ident and kind=='espionage_operation_event')
        before=after=source[start:end]
        for anchor,label,count in markers:
            need(masked(before).count(anchor)==count, 'Review '+ident+' '+label)
            note='\n            if = { limit = { root = { has_espionage_operation_flag = sh109_observed } } log = "SIHAI109 '+label+'" }'
            revised=after.replace(anchor,anchor+note)
            need(revised.count(note)==count and revised.replace(note,'')==after,'Review receipt '+label)
            after=revised
        entries[path]=(source[:start]+after+source[end:]).encode()

    # The EED launch dispatch can still lose a race in operation.6204.
    observe('nemesis_operations_events_2.txt','operation.6202',[
        ('spynetwork = { add_spy_network_level_on_success_effect = { VALUE = -60 } }','RAID launched',1)])
    support='covert_support_events.txt'
    observe(support,'cco_support.1',[
        ('owner = { country_event = { id = cco_support.120 } }','AID unfunded early',1)])
    # Only the debit branch records funding. Fleet evidence is inside the
    # created fleet effect, not the tier choice or success notification.
    charges=[('add_resource = { alloys = -%s  influence = -%s }' % (alloys,cost),'AID funded '+tier,1)
             for tier,alloys,cost in [('low',2000,75),('mid',4000,125),('high',7000,200)]]
    observe(support,'cco_support.3',charges+[
        ('country_event = { id = cco_support.120 }','AID unfunded late',1),
        ('set_fleet_flag = cco_covert_support_spawned','AID fleet',3)])

    # Terminal callbacks alone prove neither payment nor fleet creation.
    hooks=''
    events='namespace = sihaiindirect109\n'
    for index,phase in enumerate(('finished','cancelled'),1):
        ident='sihaiindirect109.'+str(index)
        hooks+='on_operation_'+phase+' = { events = { '+ident+' } }\n'
        events+='''
espionage_operation_event = {
    id = IDENT
    hide_window = yes
    is_triggered_only = yes
    trigger = { has_espionage_operation_flag = sh109_observed }
    immediate = {
        if = { limit = { has_espionage_type = operation_arm_privateers } log = "SIHAI109 RAID PHASE" }
        else_if = { limit = { has_espionage_type = operation_covert_fleet_support_ai } log = "SIHAI109 AID PHASE" }
    }
}
'''.replace('IDENT',ident).replace('PHASE',phase)
    for folder,script in [('common/on_actions/',hooks),('events/',events)]:
        path=PREFIX+folder+'sihai_indirect109.txt'
        need(path not in entries, 'Duplicate indirect receipt '+path)
        entries[path]=script.encode()
