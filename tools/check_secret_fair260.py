"""Check the hidden role's actual scripted grants, cleanup and budget gates.

python3 -IB tools/check_secret_fair260.py [GENERATED_MOD ...]
No game or save is modified. A successful grant is not a successful ship order.
"""
from itertools import product
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
from check_colony_weight import holds
from check_engine_scopes import named, statements
from prepare_dpe46 import need


def operations(body, gated=False):
    """Only an unconditional positive term of this branch's limit counts."""
    for key, value, place in body:
        if key == 'limit':
            continue
        yield key, value, place, gated
        if isinstance(value, list):
            gate = key in ('if', 'else_if') and any(
                term[:2] == ('sh260_story_aid','yes') and term.operator == '='
                for term in named(value, 'limit', []))
            yield from operations(value, gated or gate)


def check(root):
    def rules(folder, *files):
        return {k:v for file in files for k,v,_ in statements(root/'common'/folder, file)}
    effects = rules('scripted_effects', 'sihai_fund121.txt', 'sihai_secret121.txt')
    triggers = rules('scripted_triggers', 'sihai.txt', 'sihai_mask80.txt')
    mods = {'sh_secret121_growth','sh_secret121_active','sh_secret121_forced',
            'sh_secret129_capacity','sh_secret121_slot'}
    grants, transfers = set(), []
    for effect, body in effects.items():
        for k,v,place,gated in operations(body):
            if k == 'add_resource' and effect == 'sh_mask121_oath':
                need(not gated and len(v)==1, 'Real tribute must not depend on a bonus')
                transfers.append(named(v,'alloys'))
                continue
            if k in ('add_modifier','add_resource','add_ascension_perk','create_random_fleet',
                     'sh_mask121_share','sh_fund121_launch','set_variable','change_variable',
                     'set_timed_country_flag','set_country_flag'):
                if k.endswith('_variable') and named(v,'which') not in ('sh_fund121_pool','sh_mask121_failures'):
                    continue
                if k == 'set_timed_country_flag' and named(v,'flag') not in ('sh_fund121_wait','sh_mask121_retry'):
                    continue
                if k == 'set_country_flag' and v not in ('sh_fund121_open','sh_mask121_granted'):
                    continue
                need(gated, f'Ungated {k} in {effect} at {place}')
                grants.add(named(v,'modifier') if k == 'add_modifier' else k)
    need(mods | {'add_resource','add_ascension_perk','create_random_fleet','sh_mask121_share'}
         <= grants, 'Story rewards missing')
    need(transfers == ['-200','200'], 'Tribute must debit exactly once before credit')
    oath = list(operations(effects['sh_mask121_oath']))
    need(any(k=='set_timed_country_flag' and named(v,'flag')=='sh121_paid' and
             named(v,'days')=='360' for k,v,_,_ in oath), 'Missing tribute receipt')

    # The release and monthly paths clean first, including a queued release
    # already present in an older save. Preserve identity and settled receipts.
    for key in ('sh_fund121_tick','sh_fund121_release'):
        need(effects[key][0][:2] == ('sh260_secret_cleanup','yes'), 'Cleanup order '+key)
    (load,) = [v for k,v,_ in statements(root/'events','sihai_start.txt')
               if k == 'event' and named(v,'id') == 'sihaiwater.550']
    countries = named(named(load,'immediate'),'every_country')
    need(not named(countries,'limit') and countries[0][:2] == ('sh260_secret_cleanup','yes'),
         'Cleanup must cover legacy subjects, humans and former actors')
    (branch,) = effects['sh260_secret_cleanup']
    need(branch[0]=='if', 'Unexpected cleanup dispatcher')
    cleaned = set()
    for k,v,place in branch[1][1:]:
        need(k=='if' and len(v)==2, 'Unexpected cleanup effect '+str(place))
        (test,obj,_), = named(v,'limit')
        expected = {'has_country_flag':'remove_country_flag','is_variable_set':'clear_variable',
                    'has_modifier':'remove_modifier'}[test]
        need(v[1][:2]==(expected,obj), 'Wrong cleanup target '+str(place))
        cleaned.add(obj)
    need(cleaned==mods | {'sh_fund121_open','sh_fund121_wait','sh_fund121_pool',
                          'sh_mask121_retry','sh_mask121_failures'}, 'Stale grants or lost receipts')

    # Evaluate real predicates under identical game facts with both choices.
    prep = triggers['sh_mask128_internal']
    (capacity,) = [x for x in prep if x[0]=='used_naval_capacity_percent']
    need(capacity.operator=='<' and capacity[1]=='0.85', 'Readiness threshold')
    sync = named(named(effects['sh_secret129_capacity_sync'],'if'),'limit')
    launch = named(named(effects['sh_fund121_launch'],'if'),'limit')
    cases = 0
    for story,actor,exposed,bound,opened,paid in product((False,True),repeat=6):
        flags = {'sh_mask80_cast'}
        for yes,key in ((exposed,'sh_mask80_exposed'),(bound,'sh_mask88_bound'),
                        (opened,'sh_fund121_open'),(paid,'sh_fund121_closed')):
            if yes:
                flags.add(key)
        state = dict(has_global_flag={'sh_runtime40_ready'}, has_country_flag=flags,
                     is_multiplayer='no', sh_028_active='yes' if actor else 'no',
                     is_subject='no', is_nomadic='no', is_gestalt='no', is_homicidal='no')
        if story:
            state['has_global_flag'].add('sh260_story_selected')
        for key in ('sh260_story_aid','sh_mask80_hidden','sh_mask121_actor'):
            state[key] = 'yes' if holds(triggers[key],state) else 'no'
        need(holds(named(branch[1],'limit'),state) == (not story), 'Legacy cleanup gate')
        need(holds(sync,state) == (story and actor), 'Capacity eligibility')
        need(holds(launch,state) == (story and actor and exposed and opened and not paid),
             'Unauthorized or duplicate reserve release')
        for used in (0.84,0.85):
            ready = used < float(capacity[1]) and holds([x for x in prep if x!=capacity],state)
            need(ready == (actor and not exposed and not bound and used<0.85),
                 'Normal mobilization must be independent of fund history')
            cases += 1
    print('PASS:', cases, 'role and reserve cases, legacy cleanup, opt-in grants, paid tribute')


if __name__ == '__main__':
    check(Path(__file__).resolve().parents[1]/'mod/sihai')
    for folder in sys.argv[1:]:
        check(Path(folder))
