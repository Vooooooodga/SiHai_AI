"""Pack only the first-party sources of the private collection builder."""
from pathlib import Path
import argparse
from package import ROOT, build_zip, ordinary, sources
from package_integrations import ADDONS, assemble

TOOLS = """build_collection check_collection79 check_collection_zh86 check_espionage_stack
check_save_surface check_stellar79 merge_stellar79 package package_integrations
prepare_ariphaos46 prepare_base80 prepare_contact86 prepare_council46 prepare_covert46
prepare_dpe46 prepare_dpefix80 prepare_economy80 prepare_eed80 prepare_fiefdom86
prepare_funefork80 prepare_holding_queue87 prepare_icons80 prepare_branch268 prepare_influence268 prepare_inquiry95 prepare_lab86 prepare_locale80
prepare_nemesis115 prepare_operations92 prepare_optional82 prepare_owners80 prepare_profile80 prepare_residence82 prepare_standards86
prepare_scope122 prepare_politics122 prepare_pop122 prepare_market133 prepare_hull138 prepare_progress282 prepare_trust283
prepare_stellar90 prepare_subject91 prepare_treaties97 prepare_war94 prepare_reserve166 stage_collection79
translate86 trim_optional80""".split()


def kit():
    version, entries = sources()
    for folder, name in ADDONS.items():
        for key,data in assemble(folder,name,version).items():
            entries[f'integrations/{folder}/{key}']=data
    ordinary(ROOT/"tools/SihaiSetup.py")
    entries["SihaiSetup.py"]=(ROOT/"tools/SihaiSetup.py").read_bytes()
    files = ['tools/'+name+'.py' for name in TOOLS]
    files += ['integrations/translation/'+name+'.tsv' for name in
              ('actions','assembly','council','covert','economy','other','politics', 'society', 'diplomacy', 'encounters', 'preftl', 'spy_events',
                  'homeworld', 'marriage', 'colonies')]
    files += ['integrations/local_templates/sihai_subject_inquiry103.txt',
              'integrations/local_templates/sihai_operation92.txt','integrations/COLLECTION.zh.md']
    for rel in files:
        path=ROOT/rel
        ordinary(path)
        entries['README.md' if rel.endswith('.md') else rel]=path.read_bytes()
    assert all(key.endswith(('.mod','.txt','.yml','.py','.md','.tsv')) for key in entries)
    return build_zip({'SihaiKit/'+k:v for k,v in entries.items()})


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('target',type=Path)
    target=parser.parse_args().target
    data=kit()
    with target.open('xb') as f:
        f.write(data)
    if target.read_bytes()!=data:
        raise ValueError('ZIP readback failed')
