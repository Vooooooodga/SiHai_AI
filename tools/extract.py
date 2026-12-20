"""Worktree-only evidence export. Keep just our events, engine version, setup namespaces and launch/exit receipts."""
from pathlib import Path
import json, re
base=Path(__file__).resolve().parents[1]
for d in sorted((base/'trials').iterdir()):
    if not d.is_dir() or not (d/'entry.txt').exists(): continue
    dst=base/'stage/project/evidence'/d.name
    dst.mkdir(parents=True,exist_ok=True)
    for name in ['entry.txt','launch.txt','user/dlc_load.json']:
        (dst/Path(name).name).write_bytes((d/name).read_bytes())
    def lines(name): return (d/'user/logs'/name).read_text(errors="replace").splitlines()
    logs=[line for line in lines('game.log') if re.search(r'SIHAI|SHLAB|SHLIVE|Game Version:|Random seed for the launch|Generating World! Specified Seed:',line)]
    (dst/'events.txt').write_text('\n'.join(logs)+'\n')
    setup=[x for x in lines('setup.log') if 'NAMESPACE' in x and re.search('sihaiwater|shlab',x)]
    errors=lines('error.log')
    known=sum('Could not find files for mod:' in line for line in errors)
    rest=[line for line in errors if line.strip() and 'Could not find files for mod:' not in line]
    # Avoid redistributing localized event prose. Keep diagnostic code, event and count.
    if d.name in ('P11','P12'):
        rest=[x.split(' in text:')[0]+' [game text omitted]' if 'game_text.cpp:' in x else x if x.startswith('[') or not re.search('[\u4e00-\u9fff]',x) else '[continued game text omitted]' for x in rest]
    assert not any('/Users/' in x for x in logs+rest+setup)
    (dst/'engine.txt').write_text('\n'.join(setup+[f'Workshop missing-file messages (IDs omitted) = {known}',f'Other nonempty lines = {len(rest)}']+rest)+'\n')
    warnings=[re.sub('/Users/.*/common/Stellaris/', '.../', x) for x in (d/'stderr').read_text(errors='replace').splitlines() if 'Failed to mount' in x or 'error messaging the mach port' in x]
    assert not any('/Users/' in x for x in warnings)
    (dst/'stderr-selected.txt').write_text('\n'.join(warnings)+'\n')
    print(d.name,len(logs),known,len(rest))
