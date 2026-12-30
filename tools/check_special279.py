"""Run the three special network bids with controlled country and network facts.

python3 -IB tools/check_special279.py GAME GENERATED_MOD [--before PRIOR_MOD]
Tests the added term, not Stellaris's choice of strategy, targets, or expenditure.
"""
from argparse import ArgumentParser
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
from check_engine_scopes import named, statements
from check_espionage265 import replay as questions
from check_influence268 import replay as eligibility
from prepare_inquiry95 import SPECIAL_INQUIRY, STRATEGIES, special_inquiry_slots
from prepare_dpe46 import block, compact, need


def check(game, mod, before):
    live='has_spynetwork_flag = sh86_bid_probe sh78_live = yes sh78_probe = yes'
    # Use the actual eligibility and question scripts on a posted rival network,
    # with fresh fleet estimates and missing treaties. Country traits below
    # are selected so each strategy can coexist with this peacetime example.
    terms,_=eligibility(game,mod)
    inquiry=questions(mod)
    def enabled(name, strategy, *, war=False, lost=False, retired=False, other=False,
                federation=False, fresh=False, power=10, energy=400, contact=True,
                nomination=True, leader=True):
        conditions={'is_playable':'yes','is_at_war':'yes' if war else 'no',
            'has_federation':'no','is_galactic_emperor':'yes' if name=='emperor_empire' else 'no',
            'has_ascension_perk':'ap_become_the_crisis' if name=='crisis_empire' else '',
            'is_egalitarian':'yes' if name=='insurrectionist_empire' else 'no',
            'has_galactic_emperor':'no' if name=='crisis_empire' else 'yes'}
        def test(clause):
            k,v,_=clause
            if k=='OR':
                return any(test(r) for r in v)
            return conditions[k]==v
        eligible=named(named(strategy,'strategy_weight'),'modifier')
        if not all(test(r) for r in eligible if r[0]!='weight'):
            return False
        need(int(named(eligible,'weight'))>0,'Inactive strategy')
        _,valid=terms(quote=True,topic='t',fresh='f',is_at_war=war,
                      net={'posted':not lost,'leader':leader,'nominated':nomination},
                      sh_028_active=not retired,omit=['sh86_peer@B'] if other else [],
                      energy=energy,is_in_federation_with=federation,has_communications=contact)
        return valid and inquiry('t',fresh='ft' if fresh else 'f',power=power)[2]

    count=0
    for filename,names in SPECIAL_INQUIRY.items():
        source=(mod/STRATEGIES/filename).read_text()
        definitions=dict((k,v) for k,v,_ in statements(mod/STRATEGIES,filename))
        for name in names:
            current=block(source,name)
            note=' OR = { log = "SIHAI268 READ net_'+name+' [This.Owner.GetName] / [This.Target.GetName]" always = yes }'
            if note in current:
                need(current.count(note)==1 and live+note in current,'Displaced network witness')
                current=current.replace(note,'')
            network=block(current,'network_weight')
            bonus='modifier={'+compact(live)+'add=10}'
            need(compact(network).endswith(bonus+'}') and compact(network).count('sh86_bid_probe')==1,
                 'Missing unique live bid in '+name)
            need('operation_policy=sh_special_probe' in compact(current),'Special menu changed')
            preference='\n\t\tmodifier = { '+live+' add = 10 }\n\t'
            prior=current.replace(preference,'').replace('sh_special_probe','fix_chance_10').replace('sh118_tech','spy_policy_steal_technology')
            need(prior!=current and special_inquiry_slots(prior,[name],live)==current,'Unreproducible target change')
            if before:
                prior=block((before/STRATEGIES/filename).read_text(),name)
                need(compact(current).replace(bonus,'',1)==compact(prior),
                     'Changed upstream operation or strategy '+name)
            # A future zero at the end of the upstream network must not be
            # bypassed. The generator checks the network before either slot.
            upstream=block(prior,'network_weight')
            veto=prior.replace(upstream,upstream[:-1]+'modifier = { factor = 0 } }')
            try:
                special_inquiry_slots(veto,[name],live)
            except ValueError as e:
                need('Review special network eligibility' in str(e),str(e))
            else:
                raise AssertionError('Accepted hard veto in '+name)
            profiles=[{},dict(war=True),dict(lost=True),dict(retired=True),dict(other=True),
                      dict(federation=True),dict(fresh=True),dict(power=9),dict(energy=399),
                      dict(contact=False),dict(nomination=False),dict(leader=False)]
            for case in profiles:
                need(enabled(name,definitions[name],**case)==(not case),f'{name} {case}')
                count+=1
    print(count,'controlled network evaluations. Three posted treaty bids gain +10; '
          'war, staffing, pair, question and eligibility controls preserved. Three upstream vetoes rejected.')


if __name__=='__main__':
    parser=ArgumentParser(description=__doc__)
    parser.add_argument('game',type=Path)
    parser.add_argument('mod',type=Path)
    parser.add_argument('--before',type=Path)
    check(**vars(parser.parse_args()))
