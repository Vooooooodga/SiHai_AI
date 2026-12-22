"""Translate the staged Simplified Chinese fallback and untranslated donor rows.

After inventory checks, before writing the private profile. No extra override layer.
Never open workshop files for writing. Preserve English and existing Chinese.
"""
from collections import Counter, defaultdict
from pathlib import Path
import re

from prepare_dpe46 import block, compact, masked, need
from prepare_locale80 import HEADER, ROW, KEY, OUTPUT

TABLES = Path(__file__).resolve().parents[1] / 'integrations/translation'
HAN = re.compile(r'[\u3400-\u9fff]')
FORMAT = re.compile(r'\$[^$\n]+\$|\[[^]\n]+\]|£[^£\n]+£|§.|£|\\n|(?<!\w)[0-9]+(?:\.[0-9]+)?%?')
SLOTS = re.compile(r'\$[^$\n]+\$|\[[^]\n]+\]|£[^£\n]+£|§.|\\n')
FIX_END = {'resolution_repeal_drone_conservation_act',
           'resolution_galacticcooperation_sanctity_of_life_expanded_mega_tooltip'}


def translations():
    result = {}
    for group in ('assembly', 'council', 'other', 'actions', 'covert', 'economy', 'politics'):
        for line in (TABLES / (group+'.tsv')).read_text(encoding='utf-8').splitlines():
            key, text = line.split('\t')
            need(key not in result and ROW.fullmatch(f' {key}:0 "{text}"') and '"' not in text
                 and HAN.search(text) and text.count('$') % 2 == 0
                 and text.count('[') == text.count(']') and text.count('£') % 2 == 0,
                 'Check translation '+key)
            result[key] = text
    return result


def compatible(key, old, new):
    if key == 'diploevent.8.desc_breach':
        old = old.replace(r'$diploevent.8.desc\n', r'$diploevent.8.desc$\n')
    before = Counter(SLOTS.findall(old))
    after = Counter(SLOTS.findall(new))
    if key in FIX_END and before['§!'] < after['§!']:
        before['§!'] += 1
    return before == after


def is_english(value):
    return not HAN.search(value) and re.search(r'[A-Za-z]{3,}', FORMAT.sub('', value))


ELECTION = 'dpe_egalitarian_missions.1.A.tooltip'


def election_source(entries, name, old):
    # Only the observed DPE definition and all four five-year awards.
    # A changed provider keeps its original tooltip for manual review.
    base = 'mod/local_1227620643/'
    if name != base+'localisation/l_simp_chinese_dpe_diplo_events.yml':
        return old
    key = 'dpe_auth_held_successful_election'
    files = [masked(data.decode('utf-8-sig')) for path,data in entries.items()
             if '/common/static_modifiers/' in path and path.endswith('.txt') and key.encode() in data]
    event = masked(entries.get(base+'events/dpe_egalitarian_missions.txt', b'').decode('utf-8-sig'))
    if (len(files) != 1 or len(re.findall(r'(?m)^\s*'+key+r'\s*=\s*\{',files[0])) != 1
            or compact(block(files[0], key)) != key+'={pop_government_ethic_attraction=0.5pop_citizen_happiness=0.1}'
            or event.count(key) != 4 or compact(event).count('modifier='+key+'years=5}') != 4):
        return old
    return old.removesuffix(r'\n$MOD_COUNTRY_UNREST_UNHAPPY_POP_EFFECT_MULT$: §G-25%§!')


def prepare(entries, protected):
    words = translations()
    providers = Counter()
    files = {}
    for name, data in entries.items():
        if '/localisation/' not in name or not name.endswith('.yml'):
            continue
        body = data.decode('utf-8-sig')
        if 'simp_chinese' not in HEADER.findall(body):
            continue
        providers.update(KEY.findall(body))
        if name == OUTPUT or name.startswith('mod/local_'):
            files[name] = body
    # Only known DPE duplicates where both values occur in this same file.
    # Preserve the existing Chinese definition, including its exact wording.
    removed = []
    done = Counter()
    untouched = defaultdict(list)
    for name, body in files.items():
        lines = body.splitlines(keepends=True)
        if name == 'mod/local_1227620643/localisation/l_simp_chinese_dpe_diplo_events.yml':
            for key in ['dpe_xenomission_imprisoned_citizens'] + ['dpe_spiritualist_mission.'+str(n)+'.'+field for n in (982,983)
                        for field in ('name','desc','option')]:
                if key in protected or providers[key] != 2:
                    continue
                pair = [(i,m[2]) for i,line in enumerate(lines)
                        if (m:=ROW.fullmatch(line.rstrip('\r\n'))) and m[1] == key]
                if len(pair) == 2 and HAN.search(pair[0][1]) and is_english(pair[1][1]) and compatible(
                        key,pair[0][1],pair[1][1]):
                    lines[pair[1][0]] = ''
                    removed.append(key)
        for i, line in enumerate(lines):
            row = ROW.fullmatch(line.rstrip('\r\n'))
            if not row:
                continue
            key, old = row[1], row[2][1:-1]
            if key not in words or not is_english(old):
                continue
            if key in protected or providers[key] != 1:
                untouched['protected or duplicate'].append(key)
                continue
            if key == ELECTION:
                old = election_source(entries, name, old)
            if not compatible(key, old, words[key]):
                untouched['placeholder mismatch'].append(key)
                continue
            lines[i] = line[:row.start(2)+1]+words[key]+line[row.end(2)-1:]
            check = ROW.fullmatch(lines[i].rstrip('\r\n'))
            need(check and check[1] == key and check[2][1:-1] == words[key], 'Bad translation '+key)
            done[name.split('/')[1]] += 1
        rendered = ''.join(lines)
        if rendered != body:
            entries[name] = rendered.encode('utf-8-sig')
    print('Private Chinese additions',dict(done),'DPE duplicates removed',len(removed))
    for cause, keys in untouched.items():
        print('Chinese rows kept unchanged:',cause,sorted(keys))
