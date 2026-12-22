"""Package first-party overlays only. No third-party data or Workshop access."""
from pathlib import Path
import argparse
import re
from zipfile import ZipFile
from package import ROOT, build_zip, ordinary, sources

ADDONS={'espionage':'sihai_espionage','council':'sihai_council','stellar':'sihai_stellar',
        'vassals':'sihai_vassals','politics':'sihai_politics'}


def assemble(folder, name, version):
    root=ROOT/'integrations'/folder
    ordinary(root,directory=True)
    entries={}
    for path in sorted((root/'mod').rglob('*')):
        if path.is_dir():
            ordinary(path,directory=True)
            continue
        ordinary(path)
        key=path.relative_to(root).as_posix()
        language=any(key==f'mod/{name}/localisation/{lang}/{name}79_l_{lang}.yml'
                     for lang in ('english','simp_chinese'))
        if not language and key not in ('mod/'+name+'.mod','mod/'+name+'/descriptor.mod') and not (
                key.startswith('mod/'+name+'/') and path.suffix=='.txt'
                and re.fullmatch(r'(?:zz_)?sihai_[a-z0-9_]+\.txt',path.name)):
            raise ValueError(key)
        data=path.read_bytes()
        text=data.decode('utf-8-sig')
        if not text.strip() or '/Users/' in text or text.startswith('#!'):
            raise ValueError(key)
        entries[key]=data
    desc=entries['mod/'+name+'/descriptor.mod'].decode()
    if (entries['mod/'+name+'.mod'].decode().splitlines()!=desc.splitlines()+[f'path="mod/{name}"']
        or desc.splitlines()[0]!=f'version="{version}"'):
        raise ValueError('Check descriptor: '+name)
    return entries


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('target',type=Path)
    parser.add_argument('--compare',action='store_true')
    args=parser.parse_args()
    version,_=sources()
    args.target.mkdir(exist_ok=False)
    for folder,name in ADDONS.items():
        entries=assemble(folder,name,version)
        path=args.target/(name+'.zip')
        path.write_bytes(build_zip(entries))
        if args.compare:
            with ZipFile(ROOT/'playtest'/path.name) as archive:
                if (sorted(entries)!=archive.namelist()
                    or any(archive.read(k)!=v for k,v in entries.items())):
                    raise ValueError('Published file mismatch: '+name)
        print(name,len(entries))
