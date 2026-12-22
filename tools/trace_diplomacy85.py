"""Private 15-entry run. Keep the public mod's eight-year logging limit."""
import re
from prepare_dpe46 import need, masked
from prepare_owners80 import PREFIX, spans


def prepare(entries, order):
    need(len(order)==15, 'Use the reviewed full collection for diplomacy tracing')
    for rel in ('common/scripted_effects/sihai_plan.txt','events/sihai_accord.txt'):
        need(PREFIX+rel not in entries, 'Unexpected diplomacy provider '+rel)
        source=entries['mod/sihai/'+rel].decode('utf-8')
        if rel.endswith('/sihai_plan.txt'):
            # Five logging scopes. Refuse changes to selection conditions.
            before='limit = { years_passed < 8 }'
            need(source.count(before)==5,'Review logging windows')
            blocks=source.split(before)[1:]
            for part in blocks:
                depth=1
                for i,c in enumerate(part):
                    depth+=(c=='{')-(c=='}')
                    if not depth:
                        break
                commands=re.findall(r'\b(\w+)\s*=',masked(part[:i]))
                need(depth==0 and 'log = "SIHAI ' in part[:i] and
                     all(k in ('if','limit','log','else','is_researching_any_technology',
                               'sh_direction36_exchange_open','sh_direction36_edge_open') or
                         re.fullmatch(r'sh_direction34_(home|lab|edge|exchange)_(ethic|civic|authority)',k)
                         for k in commands),
                     'Review the contents of the logging branch')
            changed=source.replace(before,'limit = { years_passed < 51 }')
        else:
            anchor='log = "SIHAI ACCORD no options"'
            need(source.count(anchor)==1 and 'sh_home_choice = yes' in source,
                 'Review empty diplomacy menu')
            # Only inspect our own agenda. No additional relation walks,
            # contacts, timed flags, costs or random choices.
            probe="""if = {
                        limit = { years_passed < 51 }
                        if = { limit = { has_country_flag = sh_bill_lab } log = "SIHAI85 EMPTY lab" }
                        if = { limit = { has_country_flag = sh_bill_site } log = "SIHAI85 EMPTY frontier" }
                        if = { limit = { has_country_flag = sh_bill_firm } log = "SIHAI85 EMPTY business" }
                        if = { limit = { has_country_flag = sh_bill_pact } log = "SIHAI85 EMPTY pact" }
                        if = { limit = { has_country_flag = sh_fc28_option } log = "SIHAI85 EMPTY contact eligible" }
                    }"""
            changed=source.replace(anchor,anchor+'\n                    '+probe)
        list(spans(masked(changed)))
        entries[PREFIX+rel]=changed.encode('utf-8')
    print('Private diplomacy traces: 51 years, before selection and on empty menu.')
