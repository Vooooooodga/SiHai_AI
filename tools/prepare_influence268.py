"""Prefer one live, staffed information request in the existing operations budget."""
import re

from prepare_dpe46 import block, compact, masked, need, read
from prepare_owners80 import PREFIX

STOCK = 'common/ai_budget/04_influence_budget.txt'
BUDGET = 'influence_expenditure_operations'
MARKER = 'sh279_native_network = yes'
GATE = 'sh279_native_review = yes any_spynetwork = { ' + MARKER + ' }'
BONUS = '\n        modifier = { factor = 1.5 ' + GATE + ' }\n'


def adjustment(extra):
    # One mutually exclusive band for ceil(20 * surcharge). Test the
    # country modifier first, so only the matching band scans networks.
    # Never reduce the stock minimum or exceed the supported +25% policy.
    def threshold(op, amount):
        pct = format(amount/20,'.2f').rstrip('0').rstrip('.')
        return 'check_modifier_value = { modifier = operations_cost_mult value '+op+' '+pct+' } '
    lower = threshold('>',extra-1)
    upper = threshold('<=',extra) if extra<5 else ''
    return '        modifier = { '+lower+upper+GATE+' add = '+str(extra)+' }\n'


HIRE_MARKER = 'sh282_hire_network = yes'
HIRE_GATE = 'sh282_hire_review = yes any_spynetwork = { ' + HIRE_MARKER + ' }'


def hire_floor(price):
    # One existing operations entry. Ask for the asset price only if a
    # current paid-source option would actually receive the preference.
    # A non-positive surcharge keeps our conservative base-price estimate.
    cost = 'check_modifier_value = { modifier = operations_cost_mult value '
    if price == 45:
        guard = cost+'<= 0 } '
    else:
        # Use the very same rounded value as the menu. Never compare an
        # inexact percentage to a rounded repeating fraction of 1/45.
        guard = (cost+'> 0 } check_variable_arithmetic = { which = '
                 'value:sh_operation_units|MODIFIER|operations_cost_mult|UNITS|45| '
                 'value = '+str(price)+' } ')
    return '        modifier = { '+guard+HIRE_GATE+' add = '+str(price-20)+' }\n'


HIRE_BANDS = [(hire_floor(n),'min'+str(n)) for n in range(45,58)]
FLOOR = '\n'+''.join(adjustment(x) for x in range(1,6))+''.join(s for s,_ in HIRE_BANDS)
_DECL = re.compile(r'\b'+BUDGET+r'\s*=', re.I)


def revised(game):
    """Adjust the weight and desired minimum only. Preserve unrelated game bytes."""
    read(game, STOCK)  # reject symlinks and non-script input
    raw=(game/STOCK).read_bytes()
    text=raw.decode('utf-8')
    root=block(text,BUDGET)
    weight=block(root,'weight')
    levels=''.join('modifier={factor='+factor+'any_spynetwork={owner={is_same_value=root}'
                   'is_spynetwork_level>='+level+'}}'
                   for level,factor in [('40','2'),('60','1.5'),('80','1.5')])
    need(compact(root)==BUDGET+'={resource=influencetype=expenditurecategory=operations'
         'potential={has_resource={type=influenceamount>250}any_spynetwork={owner={is_same_value=root}'
         'is_spynetwork_level>=20}}weight={weight=0.05modifier={factor=2has_tradition=tr_subterfuge_finish}'
         +levels+'}desired_min={base=20}desired_max={base=320}}' and
         len(_DECL.findall(masked(text)))==1 and MARKER not in text, 'Review native operation terms')
    for path in (game/'common/ai_budget').glob('*.txt'):
        if path.name!=STOCK.split('/')[-1]:
            need(not _DECL.search(masked(read(game,path.relative_to(game)))),
                 'Additional native operations provider: '+path.name)
    # block() locates the real definition even in the presence of examples.
    minimum = block(root,'desired_min')
    need(text.count(root)==1 and root.count(weight)==1 and root.count(minimum)==1,
         'Ambiguous operations budget')
    body = root.replace(minimum,minimum[:-1]+FLOOR+'}').replace(weight,weight[:-1]+BONUS+'}')
    edited = text.replace(root,body)
    need(edited.count(MARKER)==6 and edited.count(HIRE_MARKER)==13 and edited.replace(FLOOR,'',1).replace(BONUS,'',1).encode()==raw,
         'Unrelated influence change')
    return edited.encode()


def prepare(game,entries):
    for key,data in entries.items():
        name=key.replace('\\','/').casefold()
        if '/common/ai_budget/' in '/'+name and name.endswith('.txt'):
            need(not ('/'+name).endswith('/'+STOCK) and
                 not _DECL.search(masked(data.decode('utf-8-sig'))),
                 'Conflicting influence provider: '+key)
    entries[PREFIX+STOCK]=revised(game)
