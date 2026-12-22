"""Private profile only. Fill missing Simplified Chinese keys with local English.
No network, source edits, shared replacement layer, or redistribution. Call
after staging ALL packages. The archive-free 4.6.2 profile has loose locale
files. Recheck if the installed game moves translations into DLC archives.
"""
from collections import Counter, defaultdict
from pathlib import Path
import re

from prepare_dpe46 import need

OUTPUT = 'mod/sihai_local80/localisation/simp_chinese/sihai_fallback80_l_simp_chinese.yml'
HEADER = re.compile(r'(?m)^[ \t]*l_(\w+)[ \t]*:[ \t]*(?:#.*)?\r?$')
KEY = re.compile(r'(?m)^[ \t]*([^\s:#]+)[ \t]*:')
ROW = re.compile(r'[ \t]*([A-Za-z0-9_.-]+):[ \t]*[0-9]*[ \t]*("(?:[^"\\]|\\.)+")[ \t]*(?:#.*)?')
SUB = re.compile(r'\$([A-Za-z0-9_.-]+)(?:\|[^$\n]*)?\$')
TOKEN = re.compile(r'[A-Za-z0-9_.-]+')
# Localisations the engine derives from the ID of a loaded rule.
DERIVED = re.compile(r'^(?:job_|pop_cat_|mod_|policy_)?(.+?)(?:_title|_name|_desc|_plural|_effect|_effects|_tooltip|_add|_mult)?$')


def language(data, name):
    text=data.decode('utf-8-sig')
    headers=HEADER.findall(text)
    need(len(headers)==1, 'Review locale language: '+str(name))
    return headers[0],text


def candidates(roots,entries):
    game,*mods=map(Path,roots)
    selected={'local_'+p.name for p in mods}
    need(len(selected)==len(mods) and all(p.name.isdecimal() for p in mods),
         'Expected selected Workshop folders in load order')
    stock=game/'localisation'
    need(stock.is_dir() and not stock.is_symlink() and (stock/'simp_chinese').is_dir(),
         'Missing base Simplified Chinese')
    protected=set()
    # Use a permissive key extractor even on rows we would not copy. Retain
    # Chinese keys from every layer, including replace/ and flat legacy files.
    for f in sorted(stock.rglob('*.yml')):
        need(not f.is_symlink() and f.resolve().is_relative_to(stock.resolve()),'Linked base locale')
        if 'simp_chinese' in f.parts or 'simp_chinese' in f.name or f.parent==stock:
            if f.name=='languages.yml':
                continue
            lang,body=language(f.read_bytes(),f)
            if lang=='simp_chinese':
                protected.update(KEY.findall(body))
    need(len(protected)>100000,'Incomplete 4.6.2 Chinese inventory')
    english=defaultdict(set)
    ambiguous=set()
    references=set()
    layers=defaultdict(dict)
    order=['local_'+p.name for p in mods]
    for name,data in entries.items():
        if not name.startswith('mod/') or name.count('/')<2:
            continue
        _,package,path=name.split('/',2)
        if package not in order:
            order.append(package)
        if path.startswith('localisation/') and path.endswith('.yml'):
            lang,body=language(data,name)
            if lang=='simp_chinese':
                protected.update(KEY.findall(body))
                references.update(SUB.findall(body))
            elif lang=='english' and package in selected:
                for line in body.splitlines():
                    row=ROW.fullmatch(line)
                    if row:
                        english[row[1]].add(row[2])
                    elif (key:=KEY.match(line)):
                        ambiguous.add(key[1])
        elif path.startswith(('common/','events/','interface/')) and path.endswith(('.txt','.gui')):
            layers[package][path]=data
    # Stage must include every selected locale. In particular never rely
    # on the absence of a subscription's unstaged translation.
    for root in mods:
        folder=root/'localisation'
        need(not folder.is_symlink(),'Linked localisation folder')
        for f in folder.rglob('*.yml'):
            path='mod/local_'+root.name+'/'+f.relative_to(root).as_posix()
            need(not f.is_symlink() and f.resolve().is_relative_to(root.resolve()) and
                 path in entries and entries[path].decode('utf-8-sig')==f.read_bytes().decode('utf-8-sig'),'Locale changed: '+path)
    effective={}
    for layer in order:
        effective.update(layers[layer])
    for data in effective.values():
        code=re.sub(r'(?m)#.*$','',data.decode('utf-8-sig'))
        references.update(TOKEN.findall(code))
    options={key:next(iter(rows)) for key,rows in english.items()
             if len(rows)==1 and key not in protected and key not in ambiguous}
    pending=[k for k in options if k in references or DERIVED.fullmatch(k)[1] in references
             or (k.startswith('mod_') and k[4:] in references)
             or (k.startswith('mod_job_') and k.endswith('_add') and k[8:-4] in references)]
    result={}
    while pending:
        key=pending.pop()
        if key in result:
            continue
        result[key]=options[key]
        pending.extend(x for x in SUB.findall(result[key]) if x in options)
    # Keep runtime placeholders. Drop dangling links to untranslated
    # optional mods transitively, including cycles of localization keys.
    valid=set(protected)
    waiting=dict(result)
    result={}
    while waiting:
        ready={key for key,value in waiting.items()
               if all(ref=='VARIABLE' or ref in valid for ref in SUB.findall(value))}
        if not ready:
            break
        valid.update(ready)
        for key in ready:
            result[key]=waiting.pop(key)
    need(not protected.intersection(result),'Unexpected Chinese override')
    return result


def prepare(roots,entries):
    need(not any(k.endswith('/'+OUTPUT.split('/',2)[-1]) for k in entries),
         'Fallback path already staged')
    rows=candidates(roots,entries)
    if rows:
        body='l_simp_chinese:\n'+''.join(f' {key}:0 {rows[key]}\n' for key in sorted(rows))
        entries[OUTPUT]=body.encode('utf-8-sig')
    print('Private English fallback keys for Simplified Chinese:',len(rows))


# Optional, read-only comparison with a previous local engine log. Never
# trust the log to supply strings, choose inputs or change staged content.
MESSAGE = re.compile(
    r'Missing localization key \[([^\]]+)\]|'
    r'(?:missing [^:]*?localization(?: key| for resolution)?|missing localization key):\s*([\w.-]+)|'
    r'is missing localization for "([^"]+)"|Missing localization ([\w.-]+) for tradition|'
    r'([\w.-]+) modifier is used but not localized!', re.I)


def coverage(log,entries):
    found=Counter()
    for line in log.read_text(encoding='utf-8-sig').splitlines():
        if (m:=MESSAGE.search(line)):
            found[next(x for x in m.groups() if x)]+=1
    keys=set(KEY.findall(entries.get(OUTPUT,b'').decode('utf-8-sig')))-{'l_simp_chinese'}
    hits=keys.intersection(found)
    print('Prior log, static matches only:',sum(found[k] for k in hits),'of',sum(found.values()),
          'lines;',len(hits),'of',len(found),'distinct missing keys.')
    return found.keys()-hits
