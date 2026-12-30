"""Audit the generated espionage grants independently of paid CCO actions.

python3 -IB tools/check_inquiry_fair260.py PLAYER/mod/sihai_collection_462
"""
from itertools import product
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
from check_colony_weight import holds
from check_engine_scopes import named, statements
from prepare_dpe46 import need


def values(body, key):
    return [v for k,v,_ in body if k == key]


def count(body, key):
    return sum((k == key) + (count(v,key) if isinstance(v,list) else 0) for k,v,_ in body)


def check(root):
    def event(filename, kind, ident):
        matches = [v for k,v,_ in statements(root/'events', filename)
                   if k == kind and named(v,'id') == ident]
        need(len(matches) == 1, 'Missing or duplicate event '+ident)
        return matches[0]

    # Both gates run in sponsor country scope. An old receipt is not authority
    # to grant aid after the sponsor has become human, exposed or retired.
    triggers = {k:v for f in ('sihai.txt','sihai_mask80.txt')
                for k,v,_ in statements(root/'common/scripted_triggers', f)}
    cases = 0
    def grant(limit, body, flag):
        nonlocal cases
        # Vary authorization, a handover to a human, exposure, cooldown, owner
        # mismatch and the original operation receipt. Old saves have no opt-in.
        network = flag == 'sh_network112_rest'
        for story,ai,hidden,free,same,receipt in product((False,True),repeat=6):
            flags = {'sh_start','sh_campaign_028','sh_mask80_cast'}
            if not hidden:
                flags.add('sh_mask80_exposed')
            if not free:
                flags.add(flag)
            global_flags = {'sh_runtime40_ready'}
            if story:
                global_flags.add('sh260_story_selected')
            state = dict(has_global_flag=global_flags, has_country_flag=flags,
                         is_multiplayer='no', is_ai='yes' if ai else 'no', is_country_type='default',
                         is_subject='no', is_nomadic='no', is_gestalt='no', is_homicidal='no',
                         is_at_war='no', has_crisis_level='none')
            for key in ('sh260_story_aid','sh_active','sh_028_active','sh_mask80_hidden','sh_mask80_ready'):
                state[key] = 'yes' if holds(triggers[key], state) else 'no'
            if network:
                state.update({'exists':{'from.owner','from.target'}, 'has_communications':'from.target',
                              'from.owner':{'is_same_value':'root' if same else 'other'},
                              'from.target':{'is_country_type':'default','is_same_value':'other'}})
            else:
                state.update(exists={'root.owner'}, is_same_value='root.owner' if same else 'other',
                             root={'has_espionage_operation_flag':{'sh109_observed'} if receipt else set()})
            expected = story and ai and hidden and free and same and (network or receipt)
            need(holds(limit,state) == expected, 'Wrong grant or cooldown decision '+flag)
            cases += 1
        cooldown = named(body,'set_timed_country_flag',[])
        need(named(cooldown,'flag') == flag and named(cooldown,'days') == '1800',
             'Wrong cooldown '+flag)

    net = event('sihai_network112.txt','country_event','sihainetwork112.1')
    gate,body = named(net,'trigger'),named(net,'immediate')
    grant(gate,body,'sh_network112_rest')
    need(named(named(gate,'from.owner',[]),'is_same_value') == 'root'
         and named(gate,'has_communications') == 'from.target'
         and named(named(body,'from',[]),'add_spy_network_level') == '20'
         and count(net,'add_spy_network_level') == count(net,'add_resource') == 1
         and {k:v for k,v,_ in named(body,'add_resource')} == {'influence':'250','energy':'600'},
         'Wrong network, owner or grant')

    # Fair sponsorship must still have the same upstream action, prices,
    # debit receipts and fleet branches. Never gate the action or observation.
    for f in ('common/ai_espionage/operations/sihai_indirect109.txt',
              'common/espionage_operation_types/cco_covert_fleet_support_operations.txt'):
        need('sh260_story' not in (root/f).read_text(encoding='utf-8-sig'), 'Gated paid action '+f)
    aid = event('covert_support_events.txt','espionage_operation_event','cco_support.3')
    need(count(aid,'sh260_story_aid') == count(aid,'create_military_fleet') == 3
         and count(aid,'add_resource') == 6, 'Unexpected CCO payments or gates')
    prices = []
    for kind,branch,_ in named(aid,'immediate'):
        if kind not in ('if','else_if'):
            continue
        sponsor = named(branch,'event_target:cco_support_sponsor',[])
        if not named(sponsor,'add_resource'):
            continue
        # Observer adds a log immediately after the debit.
        sponsor = [row for row in sponsor if row[0] != 'log']
        need([k for k,_,_ in sponsor] == ['add_resource','if','if']
             and named(sponsor[1][1],'log'), 'Expected debit then funded receipt before grant')
        price,_,refund = (v for _,v,_ in sponsor)
        prices.append((named(price,'alloys'),named(price,'influence')))
        gate = named(refund,'limit')
        grant(gate,refund,'sh_network112_aid_rest')
        need(named(gate,'exists') == named(gate,'is_same_value') == 'root.owner'
             and named(named(gate,'root',[]),'has_espionage_operation_flag') == 'sh109_observed'
             and named(named(refund,'add_resource',[]),'alloys') == '1000',
             'Wrong sponsor, receipt or reimbursement')
    need(prices == [('-2000','-75'),('-4000','-125'),('-7000','-200')], 'Changed CCO prices')
    print('PASS:', cases, 'grant gate cases, independent paid CCO branches')


if __name__ == '__main__':
    if len(sys.argv) < 2:
        raise SystemExit(__doc__)
    for folder in sys.argv[1:]:
        check(Path(folder))
