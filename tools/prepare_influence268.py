"""Prefer one live, staffed information request in the existing operations budget."""
import re

from prepare_dpe46 import block, compact, masked, need, read
from prepare_owners80 import PREFIX

STOCK = 'common/ai_budget/04_influence_budget.txt'
BUDGET = 'influence_expenditure_operations'
MARKER = 'sh78_live = yes sh78_probe = yes'

# This modifier is inside the native >250 influence / level 20 entry.
# sh90_inquiry and sh_inquiry_envelope both exclude that native potential.
# Reapply the level test on the proposed network: a different level 20
# network must not qualify a growing one. sh78_live verifies the posting,
# ownership, peace and fees; sh78_probe rechecks the original question.
BONUS = """
        modifier = {
            factor = 1.5
            has_global_flag = sh_runtime40_ready
            has_country_flag = sh78_window
            has_country_flag = sh130_pending
            has_monthly_income = { resource = influence value > 0 }
            sh_d35_hold = no
            sh_mode30_inputs = no
            NOR = {
                has_country_flag = sh79_partner
                sh_joint_alert = yes
                has_country_flag = sh_hit_unknown
                has_country_flag = sh_observing
                has_country_flag = sh_gathering
                has_country_flag = sh_defend
                count_spynetwork = {
                    count >= 2
                    limit = { owner = { is_same_value = root } exists = leader }
                }
            }
            any_spynetwork = {
                owner = { is_same_value = root }
                has_spynetwork_flag = sh86_bid_probe
                is_spynetwork_level >= 20
                exists = target
                target = { is_primitive = no }
                """ + MARKER + """
            }
        }
"""
_DECL = re.compile(r'\b'+BUDGET+r'\s*=', re.I)


def revised(game):
    """Only insert a relative weight. Keep all other local game bytes intact."""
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
    need(text.count(root)==1 and root.count(weight)==1, 'Ambiguous native operation weight')
    offset=text.index(root)+root.index(weight)+len(weight)-1
    edited=text[:offset]+BONUS+text[offset:]
    need(edited.count(MARKER)==1 and edited.replace(BONUS,'',1).encode()==raw,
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
