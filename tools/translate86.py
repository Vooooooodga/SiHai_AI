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


# These DPE scripted-localisation methods only emit English inflections.
# Preserve the source placeholders in TSV for review and remove just those
# inflections from the final Chinese, never names, pronouns or event links.
INFLECTION = re.compile(r'\[(?:dpe_defect_leader|dpe_duel_leader|root\.ruler|root\.leader|authoritarian)\.Get(?:IsAre|WasWere|FVes)\]')


def translations():
    result = {}
    for group in ('assembly', 'council', 'other', 'actions', 'covert', 'economy', 'politics', 'society', 'diplomacy', 'encounters', 'preftl', 'spy_events',
                  'homeworld', 'marriage', 'colonies'):
        for line in (TABLES / (group+'.tsv')).read_text(encoding='utf-8').splitlines():
            key, text = line.split('\t')
            need(key not in result and ROW.fullmatch(f' {key}:0 "{text}"') and '"' not in text
                 and HAN.search(text) and text.count('$') % 2 == 0
                 and text.count('[') == text.count(']') and text.count('£') % 2 == 0,
                 'Check translation '+key)
            result[key] = INFLECTION.sub('', text)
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
    # The original DPE locale gives the election title and description the
    # same key. Only split this exact pair in a private Simplified Chinese copy.
    base = 'mod/local_1227620643/localisation/l_simp_chinese_'
    election = base+'dpe_random_events.yml'
    title = 'dpe_election_unifying_candidate'
    desc = title+'_desc'
    raw = files.get(election, '')
    value = 'The current ruler was elected on the promise of uniting the people, who have become divided by ideological discord.'
    pair = title+': "'+value+'"'
    if (providers[title] == 2 and not providers[desc] and not {title,desc}.intersection(protected)
            and raw.count(pair)==1 and raw.count(title+': "Unifying Ruler"')==1):
        files[election] = raw.replace(pair,desc+': "'+value+'"')
        providers[title] -= 1
        providers[desc] += 1
    # Only known DPE duplicates where both values occur in this same file.
    # Preserve the existing Chinese definition, including its exact wording.
    removed = []
    done = Counter()
    untouched = defaultdict(list)
    for name, body in files.items():
        original = body
        if name in (base+'dpe_scandals.yml',base+'dpe_conspiracies.yml'):
            body = INFLECTION.sub('', body).replace('"相信魔法的傻瓜"', '“相信魔法的傻瓜”')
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
            if name.startswith(base) and providers[key] == 1 and key not in protected:
                value = old
                if key.startswith('cc_') and key.endswith('_will_be_built'):
                    value = old.replace('Once it is complete, the following will happen:', '完成后将产生以下效果：').replace(r'\nw文化',r'\n文化')
                elif key == 'cc_events_mod.6.A.desc':
                    value = old.replace('Imperial', '帝制')
                elif key == 'cc_events_mod.18.desc':
                    value = old.replace('revealed that ', '')
                elif key == 'dpe_xenomission_xenophilia_torn':
                    value = old.replace('Debate over Xenophile Marriages', '')
                elif key == 'dpe_contraband_event.900.desc':
                    value = old.replace('The closure of our border to the ', '')
                if value != old:
                    need(compatible(key, old, value), 'Review DPE placeholders '+key)
                    lines[i] = line[:row.start(2)+1]+value+line[row.end(2)-1:]
                    done[name.split('/')[1]] += 1
                    continue
            # Mixed-language rows already contain Han characters, so they
            # need explicit, narrowly scoped substitutions before is_english.
            if name.startswith('mod/local_3496262792/') and providers[key] == 1 and key not in protected:
                changes = {
                    'operation_corporate_purge_tooltip': [('Ziel:', '目标：'), ('Erfolg:', '成功后：')],
                    'corporate_purge.3.desc': [('定向 destabilization', '定向破坏')],
                    'smuggle_predators_fire_ignore_tooltip': [('掠食者 presence 增强', '掠食者活动加剧')],
                }
                if key in ('cco_fc_reassert_tt','cco_fc_seek_settlement_desc','cco_fc_seek_settlement_allow_tt'):
                    changes[key] = [('Institutional Obstruction','制度阻挠'),('Obstruction','制度阻挠'),
                                    ('Parallel Authority','平行权力机构'),('Reassert','重申控制'),
                                    ('Trace','追查网络'),('Momentum','自治势头')]
                value = old
                for source, target in changes.get(key, ()):
                    value = value.replace(source, target)
                if value != old:
                    need(compatible(key, old, value), 'Review CCO placeholders '+key)
                    lines[i] = line[:row.start(2)+1]+value+line[row.end(2)-1:]
                    done[name.split('/')[1]] += 1
                    continue
            short = key == 'dpe_royal_marriages_events.904.A' and old == 'So be it.'
            if key not in words or not (is_english(old) or short):
                continue
            if key in protected or providers[key] != 1:
                untouched['protected or duplicate'].append(key)
                continue
            if key == ELECTION:
                old = election_source(entries, name, old)
            if (name == base+'cc_colony_events.yml'
                    and key in ('job_dpe_guardian_of_the_peace_desc','job_dpe_gurus_followers_desc')
                    and old.startswith('This £pop  ') and old.count('£') == 1):
                old = old.replace('£pop  ', '£pop£ ')
            if name.startswith(base):
                old = INFLECTION.sub('', old)
            if not compatible(key, old, words[key]):
                untouched['placeholder mismatch'].append(key)
                continue
            lines[i] = line[:row.start(2)+1]+words[key]+line[row.end(2)-1:]
            check = ROW.fullmatch(lines[i].rstrip('\r\n'))
            need(check and check[1] == key and check[2][1:-1] == words[key], 'Bad translation '+key)
            done[name.split('/')[1]] += 1
        rendered = ''.join(lines)
        if rendered != original:
            entries[name] = rendered.encode('utf-8-sig')
    print('Private Chinese additions',dict(done),'DPE duplicates removed',len(removed))
    for cause, keys in untouched.items():
        print('Chinese rows kept unchanged:',cause,sorted(keys))
