"""Compare the current player download with its sources, without Steam."""
from pathlib import Path
from sys import argv
from zipfile import ZipFile

from package import ROOT, sources
from package_integrations import ADDONS, assemble


def check(candidate):
    version, core = sources()
    parts = {'mod/': core}
    for folder, name in ADDONS.items():
        parts['integrations/'+folder+'/mod/'] = assemble(folder, name, version)

    with ZipFile(candidate) as built, ZipFile(ROOT/'playtest/Sihai-collection-kit.zip') as public:
        names = public.namelist()
        if built.namelist() != names or len(set(names)) != len(names):
            raise ValueError('Generator file list differs from checkout or contains duplicates')
        for key in names:
            if built.read(key) != public.read(key):
                raise ValueError('Update the public generator at '+key)
        for folder, entries in parts.items():
            base = 'SihaiKit/'+folder[:-4]
            if {key for key in names if key.startswith('SihaiKit/'+folder)} != {base+k for k in entries}:
                raise ValueError('Incomplete generator payload in '+folder)
            for key, data in entries.items():
                if public.read(base+key) != data:
                    raise ValueError('Packaged source differs at '+key)
        print(f'{version}: {len(names)} matching files, core and {len(ADDONS)} adapters checked')


if __name__ == '__main__':
    check(Path(argv[1]))
