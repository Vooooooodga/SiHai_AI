"""Prepare an isolated copy only. No edits to the source profile or live game."""
from argparse import ArgumentParser
from pathlib import Path
from shutil import copytree
from observer_roster85 import seed, instrument_cast
from observer_scenario85 import defaults
from prepare_owners80 import PREFIX
from prepare_dpe46 import need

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
    (dest/'dlc_load.json').write_text('{"disabled_dlcs":[],"enabled_mods":["mod/sihai_collection_462.mod"]}\n',encoding='utf-8')
    print('Observer setup only. Check actual roster on start. No event outcome forced.')

if __name__=='__main__':
    parser=ArgumentParser(description=__doc__)
    for arg in ('game','source','dest'):
        parser.add_argument(arg,type=Path)
    args=parser.parse_args()
    prepare(args.game,args.source,args.dest)
