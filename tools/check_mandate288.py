"""Replay day 241 with one live network, before and after the relationship changes.

python3 -IB tools/check_mandate288.py PLAYER [OBSERVER] --before PRIOR
python3 -IB tools/check_mandate288.py PRIOR --preview
The fixture measures questions, pauses and recruitment scores, never a purchase.
"""
from argparse import ArgumentParser
from itertools import product
from pathlib import Path
import sys
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parent))
from check_engine_scopes import named, statements
from check_inquiry_adapt262 import replay
from prepare_dpe46 import compact, need

ADAPTER = Path(__file__).resolve().parents[1]/'integrations/espionage/mod/sihai_espionage'


def follow_up(mod, run):
    # Isolate the single post-hire multiplier, leaving the two competing
    # priorities inactive. The network flag is a receipt, not an asset.
    policy, = [v for k,v,_ in statements(mod/'common/ai_espionage/operations','sihai_gather106.txt')
               if k=='sh106_gather']
    fit, = [v for k,v,_ in named(policy,'weight') if k=='modifier' and named(v,'sh223_fit')=='yes']
    for key, stamp, topic, asset in [('t','sh223_terms','treaties','asset_clerk'),
                                     ('f','sh223_fleet','fleet','asset_junior_officer')]:
        def factor(**data):
            args = dict(post_hire=fit, carry={stamp}, num_espionage_assets=1,
                        has_espionage_asset=asset, sh166_blind_bid='no', sh211_pact_bid='no')
            return run('', '', **{**args, **data})
        need(factor()==1.25 and factor(fresh='ft'.replace(key,''))==1.25, 'Lost relevant asset')
        for opt in (dict(num_espionage_assets=0), dict(has_espionage_asset='asset_scientist'),
                    dict(carry=()), dict(fresh=key), dict(country={'is_at_war':'yes'}),
                    dict(country={'sh_observer28_pair':'no'}), dict(human=True),
                    dict(flags={'sh130_pause_'+topic+'@from'}), dict(sh166_blind_bid='yes'),
                    dict(sh211_pact_bid='yes')):
            need(factor(**opt)==1, 'Unjustified asset follow-up '+repr(opt))


def check(mod, old=False):
    hooks = compact((mod/'common/on_actions/sihai_covert78.txt').read_text(encoding='utf-8-sig'))
    for phase in ('on_war_beginning','on_war_entered','on_becoming_subject'):
        need(phase+'={events={sihaicovert.9}}' in hooks, 'Lost interruption '+phase)
    stop, = [v for k,v,_ in statements(mod/'events','sihai_covert78.txt')
             if k=='country_event' and named(v,'id')=='sihaicovert.9']
    removed = {v for k,v,_ in named(stop,'immediate') if k=='remove_country_flag'}
    need({'sh130_pending','sh78_window','sh79_partner'} <= removed, 'Unpaid mandate survived war')
    run, _ = replay(mod)
    follow_up(mod, run)
    invalid = [
        dict(country={key:'prev.target'}) for key in
        ('has_defensive_pact','is_in_federation_with','has_overlord')
    ] + [dict(country={'is_neighbor_of':'other'}), dict(country={'sh78_focus':'no'}),
         dict(country={'sh_no_reentry':'yes'}), dict(flags=['sh_watch79@from'])]
    need(run()[1] == 90 and run(known='t')[1] == 60, 'Late report did not lower the hire score')
    for index, opt in enumerate(invalid):
        _, score, opened, flags = run(**opt)
        need(bool(opened) == old and ('sh130_pause_treaties@from' in flags) == old
             and ('sh130_miss_treaties@from' in flags) != old, 'Invalid target '+repr(opt))
        if index < 3:
            need(score == (90 if old else 60), 'Incorrect source preference')
        need(('sh130_miss_treaties@from' in run(miss='',**opt)[3]) == old,
             'First miss invented after relationship changed')
    for opt in (dict(country={'is_at_war':'yes'}), dict(country={'sh_observer28_pair':'no'}),
                dict(peer={'sh_player28':'yes','sh_active':'no'})):
        _, score, opened, flags = run(**opt)
        need(score==60 and not opened and flags=={'sh130_miss_treaties@from'},
             'War, lost contact or another controller consumed the question')
    for peer in (dict(country={'is_neighbor_of':'other','has_rival':'prev.target'}),
                 dict(country={'is_neighbor_of':'other'},flags=['sh_incoming_claim@from'])):
        need(run(**peer)[1] == 90, 'A remote dispute is still eligible')

    for key,human in product(('f','t'),(False,True)):
        topic,other = ('fleet','treaties') if key=='f' else ('treaties','fleet')
        previous = run('ft','',human=human)[3] | {'sh130_miss_'+topic+'@other'}
        _, score, opened, flags = run('ft','',key,flags=previous,human=human,
                                      country={'is_running_espionage_operation':'yes'})
        cleared = {'sh130_miss_'+topic+'@from','sh130_miss_human_'+topic+'@from'}
        need(score == 60 and not opened and flags == (previous if old else previous-cleared),
             'Busy actor lost a different question or retained an answered one')
        reviews = ['sh130_review@from'] if key=='t' else ['sh120_review@from','sh130_review_fleet@from']
        for guard in reviews+['sh130_pause_'+topic+'@from']:
            _, _, opened, after = run('ft','',flags=previous|{guard},human=human)
            need(('sh130_miss_'+topic+'@from' in after) != old and guard in after,
                 'Overwrote a pending receipt or an existing pause')
            need(('sh222_'+('fleet' if key=='f' else 'terms') in opened)
                 == (old and guard in reviews), 'Recruiter took an unresolved receipt')
            need('sh130_pause_'+other+'@from' in after and
                 'sh222_'+('terms' if key=='f' else 'fleet') in opened,
                 'Lost the independently eligible second question')
    print('Prior' if old else 'Updated', 'defensive pact hire score', 90 if old else 60,
          '| busy with new report:', 'old miss retained' if old else 'cleared only answered topic',
          '| tested war, controller changes, dual receipts, remote disputes')


if __name__ == '__main__':
    parser = ArgumentParser(description=__doc__)
    parser.add_argument('mods', nargs='+', type=Path)
    group = parser.add_mutually_exclusive_group()
    group.add_argument('--before', type=Path)
    group.add_argument('--preview', action='store_true')
    args = parser.parse_args()
    if args.before:
        check(args.before, True)
    for mod in args.mods:
        if args.preview:
            check(mod, True)

            def overlay(folder, name):
                if name == 'sihai_retry130.txt':
                    folder = ADAPTER/'events'
                return statements(folder, name)

            with patch('check_inquiry_adapt262.statements',overlay):
                check(mod)
        else:
            check(mod)
