"""Check the staged Chinese text, including references, without starting Stellaris.

Considers all local Chinese providers for an ID. This cannot model DLC availability
or engine priority for duplicate definitions. Report uncertainty, never select the
best-looking string as proof that a translation wins in the UI.
"""
import argparse
from collections import Counter, defaultdict
import json
from pathlib import Path
import re

from prepare_dpe46 import need
from prepare_locale80 import HEADER, KEY, ROW, SUB
from translate86 import is_english, translations


def audit(game, profile, mod_order=None):
    if mod_order is None:
        mod_order=json.loads((profile/'dlc_load.json').read_text())['enabled_mods']
    layers=[game]
    for desc in mod_order:
        need(re.fullmatch(r'mod/(?:local_\d+|sihai\w*)\.mod',desc),'Review path '+desc)
        layers.append(profile/desc[:-4])
    sources={}
    labels=defaultdict(set)
    candidates=Counter()
    grammar=Counter()
    skipped=set()
    operations=set()
    for i,layer in enumerate(layers):
        need(layer.is_dir() and not layer.is_symlink(),'Missing layer '+str(layer))
        for path in layer.glob('common/resolution*/*.txt'):
            sources[path.relative_to(layer)]=path
        if i:
            for path in layer.glob('common/espionage_operation_types/*.txt'):
                operations.update(re.findall(r'(?m)^([ \t]*operation_\w+)[ \t]*=[ \t]*\{',
                                             path.read_text(encoding='utf-8-sig')))
        for path in (layer/'localisation').rglob('*.yml'):
            if not i and 'simp_chinese' not in path.parts and 'simp_chinese' not in path.name:
                continue
            body=path.read_text(encoding='utf-8-sig')
            if 'simp_chinese' not in HEADER.findall(body):
                continue
            for line in body.splitlines():
                if row:=ROW.fullmatch(line):
                    labels[row[1]].add(row[2][1:-1])
                    if i and is_english(row[2]):
                        if row[1].startswith(('ENGLOC_', 'FRLOC_', 'DELOC_', 'PORLOC_')):
                            grammar[row[1].split('_')[0]]+=1
                        else:
                            candidates[layer.name]+=1
                elif i and (key:=KEY.match(line)) and key[1]!='l_simp_chinese':
                    if not re.fullmatch(r'[ \t]*[\w.-]+:[ \t]*\d*[ \t]*""[ \t]*(?:#.*)?',line):
                        skipped.add(key[1])
    defs=set()
    for f in sources.values():
        defs.update(re.findall(r'(?m)^(resolution_[A-Za-z0-9_]+)\s*=\s*\{',f.read_text(encoding='utf-8-sig')))
    need(len(defs)>100,'Incomplete resolution inventory')
    focus=defs|{k+'_desc' for k in defs if not k.startswith('resolution_category_')}
    focus.update(k for k in labels if k.startswith(('gal_com_', 'mod_resolution_category_', 'resolution_')))
    words=translations()
    hits={k for k,v in words.items() if v in labels.get(k,())}
    print('Resolution files',len(sources),'definitions',len(defs),'direct checks',len(focus))
    print('Translation matches',len(hits),'of',len(words),'absent or changed (first 10)',sorted(words.keys()-hits)[:10])
    print('Possible remaining English lines (not unique or necessarily reachable)',dict(candidates))
    print('Separate non-Chinese grammar fragments',dict(grammar))
    print('Unparsed nonempty Chinese rows',len(skipped),sorted(skipped)[:12])
    # The panel generates all three keys even without literal references.
    # Do not infer activity from obsolete English keys for removed operations.
    action_keys={k.strip()+suffix for k in operations for suffix in ('','_desc','_on_success')}
    print('Collection operation panel keys',len(action_keys),'missing',len(action_keys-labels.keys()))
    seen=set()
    def visit(key, route):
        if key in route:
            problems['cycle'].add(key)
            return
        if key in seen:
            return
        seen.add(key)
        values=labels.get(key,set())
        if not values:
            problems['missing'].add(key)
        if len(values)>1:
            problems['multiple'].add(key)
        for v in values:
            if is_english(v):
                problems['possible English'].add(key)
            for ref in SUB.findall(v):
                # Per-pop job tooltips use a runtime count in vanilla 4.6.2
                # (e.g. mod_job_astral_researcher_per_pop). Still follow
                # the job name, and treat VALUE elsewhere as a reference.
                if (ref == 'VALUE' and re.fullmatch(r'mod_job_dpe_\w+_per_pop',key)
                        and v.count('$VALUE$') == 1 and '$'+key[4:-8]+'$' in v):
                    continue
                if ref != 'VARIABLE':
                    visit(ref,route+(key,))
    problems=defaultdict(set)
    for k in sorted(focus):
        visit(k,())
    print('Resolution and referenced keys checked',len(seen))
    # A translated label may still expand to an untranslated operation,
    # job or event. Follow slots against all staged providers as above.
    for k in sorted(hits):
        visit(k,())
    for k in sorted(action_keys):
        visit(k,())
    for k in ('gal_emperor_short','tr_subterfuge_shadow_recruits_effects','spe_energy_thrall',
              'cc_cleanup_events.37.tooltip','subject_ver_blood_effect','veru_misc.4005.title',
              'oppressive_terms_desc','balanced_terms_desc'):
        if k in labels:
            visit(k,())
    print('Combined resolution and translation keys checked',len(seen))
    for label,keys in sorted(problems.items()):
        print(label,len(keys),sorted(keys)[:30])
    return (len(hits)==len(words) and not skipped and
            not any(problems[k] for k in ('cycle','missing','possible English')))


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('game',type=Path)
    parser.add_argument('profile',type=Path)
    args=parser.parse_args()
    raise SystemExit(0 if audit(args.game,args.profile) else 1)
