"""Prepare an isolated copy only. No edits to the source profile or live game."""
from argparse import ArgumentParser
from pathlib import Path
from shutil import copytree
from observer_roster85 import seed, instrument_cast
from observer_scenario85 import defaults
from prepare_owners80 import PREFIX
from prepare_dpe46 import need

def aid_trace(text):
    """Observe all sponsors, including non-cast empires. No orders or payouts."""
    pair='[event_target:cco_support_sponsor.GetName] / [event_target:cco_support_target.GetName]'
    for tier,alloys,influence,days in [('low',2000,75,720),('mid',4000,125,1080),('high',7000,200,1440)]:
        debit='add_resource = { alloys = -%d  influence = -%d }' % (alloys,influence)
        buff='add_modifier = { modifier = cco_support_logistics_%s%s days = %d }' % (tier,' ' if tier!='high' else '',days)
        need(text.count(debit)==text.count(buff)==1,'Review CCO tier '+tier)
        text=text.replace(debit,debit+' log = "SIHAI119 AID debit_'+tier+' '+pair+'"')
        text=text.replace(buff,buff+' if = { limit = { has_modifier = cco_support_logistics_'+tier+
                          ' } log = "SIHAI119 AID logistics_'+tier+' '+pair+'" } else = { log = "SIHAI119 AID unconfirmed_'+tier+' '+pair+'" }')
    marker='set_fleet_flag = cco_covert_support_spawned'
    need(text.count(marker)==3,'Review CCO fleet scope')
    return text.replace(marker,marker+'''
        if = {
            limit = { exists = owner owner = { is_same_value = event_target:cco_support_target } num_ships > 0 }
            log = "SIHAI119 AID populated PAIR"
        }
        else = { log = "SIHAI119 AID fleet_unconfirmed PAIR" }
'''.replace('PAIR',pair))


def prepare(game, source, dest):
    mod = Path('mod/sihai_collection_462')
    cast = mod/'events/sihai_cast80.txt'
    before=(source/cast).read_text(encoding='utf-8-sig')
    need('SIHAI85 ROSTER' not in before and not dest.exists(), 'Require a fresh profile')
    need(not any(p.is_symlink() for p in source.rglob('*')), 'No linked inputs')
    entries={}
    flags=seed(game,entries)
    # Exclude random advanced starts; the chosen origins can have restrictions.
    defaults(game,entries,advanced=0)
    after=instrument_cast(before,flags)
    copytree(source,dest)
    for key,data in entries.items():
        need(key.startswith(PREFIX), 'Unexpected staging path')
        target=dest/mod/key[len(PREFIX):]
        target.parent.mkdir(exist_ok=True,parents=True)
        with target.open('xb') as f:
            f.write(data)
    (dest/cast).write_text(after,encoding='utf-8')
    trace_support(dest)
    (dest/'dlc_load.json').write_text('{"disabled_dlcs":[],"enabled_mods":["mod/sihai_collection_462.mod"]}\n',encoding='utf-8')
    print('Observer setup only. Check actual roster on start. No event outcome forced.')

def trace_support(dest):
    p=dest/'mod/sihai_collection_462/events/covert_support_events.txt'
    original=p.read_bytes()
    result=aid_trace(original.decode('utf-8'))
    need(result.count('{')==result.count('}'),'CCO trace imbalance')
    p.write_bytes(result.encode('utf-8'))


if __name__=='__main__':
    parser=ArgumentParser(description=__doc__)
    for arg in ('game','source','dest'):
        parser.add_argument(arg,type=Path)
    args=parser.parse_args()
    prepare(args.game,args.source,args.dest)
