"""Check the material gate before an AI considers ally relief, including its one retry.

python3 -IB tools/check_ability293.py [MOD ...] [--before OLD_MOD]
Replays .443 eligibility with a valid petition and visible site. Passing it
only opens the reserve scan. Fleet selection and the random response remain
separate, as does the engine's actual decision to move any fleet.
"""
import argparse
from itertools import product
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
from check_engine_scopes import DEFAULT, named, statements
from check_mode264 import Replay
from prepare_dpe46 import need


class Aid(Replay):
    def __init__(self,mod):
        super().__init__(mod)
        self.start()
        self.mode = 5
        for file,keys in (
                ('sihai', ('sh_active','sh_028_active','sh_free','sh_speaker')),
                ('sihai_plan', ('sh_mode30_war',)),
                ('sihai_reserve166', ('sh166_food','sh166_needs_minerals','sh166_alloy')),
                ('sihai_sortie', ('sh_sortie28_slot','sh_sortie28_ready'))):
            body = {k:v for k,v,_ in statements(mod/'common/scripted_triggers',file+'.txt')}
            need(all(body[k] for k in keys),'Empty aid condition')
            self.triggers.update((k,body[k]) for k in keys)
        response, = [v for k,v,_ in statements(mod/'events','sihai_aid.txt')
                     if k=='country_event' and named(v,'id')=='sihaiwater.443']
        body = named(response,'immediate')
        select, = [v for k,v,_ in body if k=='if' and named(v,'sh_aid75_scan')=='yes']
        self.gate = named(select,'limit')
        retry = named(body,'else_if')
        self.retry = named(retry,'limit')
        event = named(retry,'country_event')
        need(named(event,'id')=='sihaiwater.443' and named(event,'days')=='16'
             and named(self.gate,'sh_sortie28_ready')=='yes','Review aid schedule')
        self.facts.update(sh_unmanaged36=False,has_global_flag='sh_runtime40_ready',
                          is_multiplayer=False,is_country_type='default',is_homicidal=False,
                          is_nomadic=False,has_valid_civic='none',is_at_war=True,
                          is_in_federation_with='from',has_defensive_pact='none',
                          sh_special_danger=False,sh_exhausted=False,sh_posture42_guard=False,
                          sh_posture42_press=False,sh_war_load=False,sh_sortie28_target=True)

    def test(self,row,args):
        if row[0]=='any_owned_colony':
            return False  # controlled input, no occupied or bombarded colonies
        return super().test(row,args)

    def scan(self,kind,alloys,food,minerals,*,second=False,flags=(),energy=(601,4),
             ai=True,subject=False,site=True):
        self.facts.update(is_ai=ai,is_subject=subject,sh_sortie28_target=site,
                          country_uses_bio_ships=kind in ('food','bio_crisis'),
                          uses_fauna_ship_sizes=kind=='fauna',
                          has_ascension_perk='ap_become_the_crisis' if 'crisis' in kind else 'none',
                          has_crisis_level='crisis_level_2' if 'crisis' in kind else 'none')
        self.goods = dict(energy=energy,food=food,minerals=minerals,alloys=alloys)
        self.until = dict.fromkeys(('sh_start','sh_campaign_028','sh_mode30_valid',*flags),1)
        if second:
            self.until['sh_call44_wait'] = 1
        if all(self.test(row,{}) for row in self.gate):
            return 'scan'
        if all(self.test(row,{}) for row in self.retry):
            return 'wait'
        return 'close'


def check(mod,prior):
    ai = Aid(mod)
    old = Aid(prior) if prior else None
    cases = opened = refused = 0
    supplies = ((600,4),(601,3),(601,4))
    for kind,alloy,food,mine in product(('alloys','food','crisis','fauna','bio_crisis'),
                                        ((400,1),(401,0),(401,1),(120,-10),(121,-10)),
                                        supplies,supplies):
        # All non-ship requirements are already met, including the 300 mineral floor.
        ordinary = alloy[0]>400 and alloy[1]>0
        organic = food==(601,4)
        mineral = mine==(601,4) and alloy[0]+alloy[1]*12>0
        allowed = {'alloys':ordinary,'food':organic,'crisis':mineral,
                   'fauna':mineral and organic,'bio_crisis':mineral and organic}[kind]
        args = (kind,alloy,food,mine)
        for second in (False,True):
            actual = ai.scan(*args,second=second)
            need(actual==('scan' if allowed else 'close' if second else 'wait'),str((args,second,actual)))
            if old:
                before = old.scan(*args,second=second)
                legacy = organic if kind in ('food','bio_crisis') else ordinary
                need(before==('scan' if legacy else 'close' if second else 'wait'),'Baseline drift')
                opened += actual=='scan' and before!='scan'
                refused += actual!='scan' and before=='scan'
            cases += 1
    bulk = (601,4)
    for kind in ('alloys','food','crisis','fauna','bio_crisis'):
        args = (kind,(401,1),bulk,bulk)
        for change in (dict(ai=False),dict(subject=True),dict(site=False),
                       dict(energy=(600,4)),dict(energy=(601,3)),dict(flags=('sh_home_breached',)),
                       dict(flags=('sh_sortie28_rest',)),dict(flags=('sh_debate',))):
            need(ai.scan(*args,second=True,**change)=='close',str((kind,change)))
        need(ai.scan(*args[:-1],(300,4),second=True)=='close','Basic mineral floor')
    print(cases,'eligibility checks and 45 exclusions passed.',
          (f'{opened} restored, {refused} withheld before the reserve scan.' if old else 'No baseline.'))


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('mods',type=Path,nargs='*',default=[DEFAULT])
    parser.add_argument('--before',type=Path)
    args=parser.parse_args()
    for mod in args.mods:
        check(mod,args.before)
