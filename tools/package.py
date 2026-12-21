"""Package only the installable plain-text mod and instructions. Never launch a game or model."""
import re
import sys
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def package(target):
    mod = ROOT / 'mod'
    if mod.is_symlink() or mod.resolve() in target.resolve().parents:
        raise ValueError("Keep the output outside the mod directory")
    # Never ship files targeting the unversioned folder used by earlier players.
    # Keep the launcher name and both descriptors aligned with the installation.
    guide = (ROOT / 'UPDATING.zh.md').read_bytes()
    windows = {}
    for script, stamp, names in (
        ('dispatch','dispatch28_letter',['DISPATCH_TEXT']),
        ('grievance','kin28_letter',['KIN_TEXT']),
        ('player','route28_letter',['ROUTE_TEXT']),
        ('player','appeal48_letter',['APPEAL_TEXT']),
        ('player','trade28_letter',['TRADE_POWER','TRADE_FOOD','TRADE_GOODS']),
        ('player','trade28_check',['TRADE_POWER_REVIEW','TRADE_FOOD_REVIEW','TRADE_GOODS_REVIEW']),
        ('minerals','mineral28_letter',['TRADE_MINERALS']),
        ('minerals','mineral28_check',['TRADE_MINERALS_REVIEW'])):
        event = mod / 'sihai' / 'events' / ('sihai_' + script + '.txt')
        if event.is_symlink() or not event.resolve().is_relative_to(mod.resolve()):
            raise ValueError('Unexpected script path')
        dates = re.findall(r'flag = sh_' + stamp + r'@from days = (\d+)',event.read_text(encoding='utf-8-sig'))
        if len(dates) != 1:
            raise ValueError('Missing or repeated letter timer: ' + stamp)
        windows.update({'SIHAI_' + name:dates[0] for name in names})
    entries = {}
    if target.suffix != '.zip':
        raise ValueError("Choose a new ZIP path")
    locales = ('braz_por', 'english', 'french', 'german', 'japanese', 'korean',
               'polish', 'russian', 'simp_chinese', 'spanish')
    messages = {f'mod/sihai/localisation/{lang}/sihai_l_{lang}.yml': lang for lang in locales}
    for file in sorted(mod.rglob('*')):
        key = file.relative_to(ROOT).as_posix()
        if file.is_symlink():
            raise ValueError(key)
        if file.is_dir():
            continue
        if not file.is_file() or (key not in messages and not re.fullmatch(
            r'mod/(sihai\.mod|sihai/descriptor\.mod|sihai/(events|common/[a-z_]+(/[a-z_]+)?)/sihai[a-z_]*\.txt)', key
        )):
            raise ValueError(key)
        raw = file.read_bytes()
        text = raw.decode('utf-8')
        if not text.strip() or re.search(r'\x00|/Users/|/home/|/Volumes/|remote_file_id|replace_path|https?://|MTS_OPT_', text):
            raise ValueError(key)
        if key in messages:
            lines = text.splitlines()
            if lines[0] != '\ufeffl_' + messages[key] + ':':
                raise ValueError('Bad localization header ' + key)
            parts = ('START_TITLE START_TEXT AFTER_WAR_TITLE AFTER_WAR_TEXT '
                     'KIN_TITLE KIN_TEXT KIN_PROMISE KIN_DECLINE KIN_MUTE '
                     'KIN_REVIEW_TITLE KIN_BROKEN KIN_CLEAR KIN_UNKNOWN '
                     'ROUTE_TITLE ROUTE_TEXT ROUTE_DECLINE ROUTE_AGREE ROUTE_MUTE '
                     'APPEAL_TITLE APPEAL_TEXT APPEAL_PASS APPEAL_SIGNAL APPEAL_CHALLENGE APPEAL_CLOSED '
                     'ROUTE_OPEN ROUTE_KEPT ROUTE_GAP ROUTE_LAPSED ROUTE_REVOKED SECURITY_TITLE ENVOY_TITLE ENVOY_TEXT '
                     'TRADE_TITLE TRADE_POWER TRADE_FOOD TRADE_GOODS TRADE_PRIVATE '
                     'TRADE_ACK_TEXT TRADE_LAPSED_TEXT TRADE_RECEIVED_TEXT TRADE_MINERALS TRADE_SILENT TRADE_MINERALS_REVIEW '
                     'TRADE_POWER_REVIEW TRADE_FOOD_REVIEW TRADE_GOODS_REVIEW '
                     'TRADE_YES TRADE_TIGHT TRADE_MUTE TRADE_UPDATE TRADE_SKIP TRADE_KEEP TRADE_CHANGE '
                     'DISPATCH_TITLE DISPATCH_TEXT DISPATCH_SKIP DISPATCH_SEND DISPATCH_MUTE '
                     'DISPATCH_READY DISPATCH_NOTED '
                     'AID_TITLE AID_REQUEST AID_SKIP AID_TRY AID_RECEIPT_TITLE AID_ACK AID_FOUGHT AID_MUTE INBOX_AID '
                     'AID_ASK AID_SEND AID_PASS AID_OFF AID_ATTEMPT '
                     'INBOX_TEXT INBOX_CLOSE INBOX_ROUTE INBOX_TRADE INBOX_KIN INBOX_DISPATCH INBOX_BLOCKED '
                     'HOME_TITLE HOME_BRIEF HOME_SKIP HOME_CITY HOME_POWER HOME_MET HOME_MISSED '
                     'FLANK_TEXT WARNING_TITLE WARNING_TEXT UPGRADE_TITLE UPGRADE_TEXT').split()
            expected_keys = {'SIHAI_' + part for part in parts}
            expected_keys.update('SIHAI_RULES_'+str(i) for i in range(7))
            expected_keys.update(('decision_sihai_journal', 'decision_sihai_journal_desc'))
            expected_keys.update('SIHAI_JOURNAL_' + suffix for suffix in (
                'TITLE', 'DESC', 'ENERGY', 'SCIENCE', 'SKIP', 'MID_OK', 'MID_LOW',
                'MET', 'LATE', 'MISS', 'STOP'))
            expected_keys.update(('SIHAI_AID_REINFORCED','SIHAI_WAR_OVERSTRETCH', 'SIHAI_WAR_STAND'))
            expected_keys.update(('SIHAI_RUNTIME_REQUIRED', 'SIHAI_RUNTIME_READY', 'SIHAI_RUNTIME_EXPIRED_TITLE', 'SIHAI_RUNTIME_EXPIRED', 'SIHAI_RUNTIME_PARTIAL'))
            expected_keys.update(('sihai_opinion_route_kept', 'sihai_opinion_route_gap','sihai_opinion_aid_seen'))
            expected_keys.update(('sihai45_online', 'sihai45_online_desc', 'sihai45_offline', 'sihai45_offline_desc'))
            expected_keys.update(('decision_sihai_resync', 'decision_sihai_resync_desc', 'SIHAI_RESYNC_COOLDOWN', 'SIHAI_RESYNC_WAIT'))
            expected_keys.update(('decision_sihai_inbox', 'decision_sihai_inbox_desc', 'any_job_pop_group_trigger'))
            messages_by_name = {}
            for row in lines[1:]:
                match = re.fullmatch(r' (\w+):0 "([^"]+)"', row)
                if not match or match[1] in messages_by_name:
                    raise ValueError('Bad message or duplicate in ' + key)
                messages_by_name[match[1]] = match[2]
            if set(messages_by_name) != expected_keys:
                raise ValueError('Unexpected messages ' + key + str(expected_keys ^ set(messages_by_name)))
            for name, days in windows.items():
                suffix = messages_by_name[name].rsplit(r'\n\n',1)[-1]
                if re.findall(r'[0-9]+',suffix) != [days]:
                    raise ValueError('Review reply deadline ' + name + ' in ' + key)
            for name, value in messages_by_name.items():
                if name in ('SIHAI_FLANK_TEXT','SIHAI_AID_REINFORCED','SIHAI_AID_ACK','SIHAI_AID_FOUGHT','SIHAI_AID_ATTEMPT','SIHAI_DISPATCH_READY','SIHAI_DISPATCH_NOTED','SIHAI_AFTER_WAR_TEXT', 'SIHAI_KIN_BROKEN', 'SIHAI_KIN_CLEAR',
                            'SIHAI_KIN_UNKNOWN', 'SIHAI_ROUTE_OPEN', 'SIHAI_ROUTE_KEPT',
                            'SIHAI_ROUTE_GAP', 'SIHAI_ROUTE_LAPSED', 'SIHAI_ROUTE_REVOKED', 'SIHAI_APPEAL_CLOSED', 'SIHAI_ENVOY_TEXT', 'SIHAI_TRADE_ACK_TEXT', 'SIHAI_TRADE_LAPSED_TEXT',
                            'SIHAI_TRADE_RECEIVED_TEXT', 'SIHAI_WARNING_TEXT'):
                    if value.count('$SIHAI_PEER$') != 1:
                        raise ValueError('Missing peer name in ' + key + ' ' + name)
                if name in ('SIHAI_APPEAL_TEXT','SIHAI_DISPATCH_TEXT','SIHAI_KIN_TEXT', 'SIHAI_ROUTE_TEXT', 'SIHAI_TRADE_POWER',
                            'SIHAI_TRADE_FOOD', 'SIHAI_TRADE_GOODS') and value.count('[From.GetName]') != 1:
                    raise ValueError('Missing sender name in ' + key + ' ' + name)
            for prompt in ('SIHAI_AID_REQUEST','SIHAI_AID_ASK'):
                plea = messages_by_name[prompt]
                if (sorted(re.findall(r'\[[^]]+\]',plea)) != ['[From.GetName]','[FromFrom.GetName]']
                        or '15' not in plea):
                    raise ValueError('Missing or unexpected allied plea details in '+key)
            if messages_by_name['SIHAI_KIN_TEXT'].count('[FromFrom.GetName]') != 1:
                raise ValueError('Missing planet in ' + key)
            for topic, item in [('POWER', 'energy'), ('FOOD', 'food'),
                                ('GOODS', 'consumer_goods'), ('MINERALS', 'minerals')]:
                for suffix in ('', '_REVIEW'):
                    line = messages_by_name['SIHAI_TRADE_' + topic + suffix]
                    if line.count('$' + item + '$') != 1 or line.count('[From.GetName]') != 1:
                        raise ValueError('Missing commodity or source in ' + key)
        entries[key] = raw
    required = ['mod/sihai/common/on_actions/' + name + '.txt'
                for name in ('sihai', 'sihai_plan', 'sihai_strategy', 'sihai_stakes', 'sihai_age',
                             'sihai_materials', 'sihai_solidarity', 'sihai_campaign', 'sihai_development')]
    required.extend(messages)
    for feature, folders in {
        'aid': ('events','common/on_actions','common/scripted_triggers','common/scripted_effects'),
        'sortie': ('common/scripted_triggers',),
        'player': ('events', 'common/on_actions', 'common/opinion_modifiers', 'common/message_types',
                   'common/scripted_triggers', 'common/scripted_effects'),
        'envoy': ('events', 'common/message_types', 'common/scripted_triggers', 'common/scripted_effects'),
        'safeguard': ('events', 'common/scripted_triggers', 'common/scripted_effects'),
        'encounters': ('events','common/on_actions','common/scripted_effects','common/scripted_triggers'),
        'inbox': ('events','common/decisions'),
        'war': ('common/game_rules',),
        'journal': ('events', 'common/decisions', 'common/on_actions', 'common/scripted_triggers'),
        'bridge': ('common/scripted_effects',),
        'adaptation': ('common/scripted_effects', 'common/scripted_triggers'),
        'investment': ('events', 'common/on_actions'),
        'reply': ('events',),
        'survey': ('events', 'common/on_actions', 'common/scripted_triggers', 'common/scripted_effects'),
        'hazard': ('common/scripted_triggers',),
        'attention': ('common/scripted_triggers', 'common/scripted_effects'),
        'bonds': ('common/on_actions', 'events', 'common/scripted_triggers', 'common/scripted_effects'),
        'estimate': ('common/scripted_triggers', 'common/scripted_effects'),
        'vigilance': ('events', 'common/scripted_triggers', 'common/scripted_effects'),
        'employment': ('common/scripted_triggers', 'common/scripted_effects'),
        'extraction': ('events', 'common/scripted_triggers', 'common/scripted_effects'),
        'minerals': ('events', 'common/scripted_triggers', 'common/scripted_effects'),
        'trend': ('common/scripted_triggers', 'common/scripted_effects'),
        'observer': ('common/scripted_triggers',),
        'upgrade': ('events', 'common/message_types'),
        'warning': ('events', 'common/message_types', 'common/scripted_triggers', 'common/scripted_effects'),
        'peace': ('events', 'common/on_actions', 'common/message_types', 'common/scripted_effects', 'common/scripted_triggers'),
        'dispatch': ('events', 'common/on_actions', 'common/scripted_triggers', 'common/scripted_effects',
                     'common/ai_budget', 'common/message_types'),
        'service': ('events', 'common/on_actions', 'common/scripted_triggers', 'common/scripted_effects'),
        'arsenal': ('events', 'common/scripted_triggers', 'common/scripted_effects'),
        'refit': ('events', 'common/on_actions', 'common/scripted_triggers', 'common/ai_budget'),
        'council': ('events', 'common/on_actions', 'common/scripted_triggers', 'common/scripted_effects'),
        'capital': ('common/scripted_triggers', 'common/scripted_effects', 'common/ai_budget'),
        'reputation': ('common/scripted_triggers', 'common/scripted_effects'),
        'mandate': ('common/scripted_triggers', 'common/scripted_effects'),
        'grievance': ('events', 'common/message_types', 'common/scripted_triggers', 'common/scripted_effects'),
        'settlement': ('events', 'common/on_actions', 'common/scripted_triggers', 'common/scripted_effects', 'common/ai_budget'),
        'capacity': ('events', 'common/on_actions', 'common/scripted_triggers', 'common/scripted_effects', 'common/ai_budget'),
    }.items():
        required.extend('mod/sihai/' + folder + '/sihai_' + feature + '.txt' for folder in folders)
    required.extend(['mod/sihai/common/defines/sihai_concentration.txt',
                     'mod/sihai/common/script_values/sihai_forecast.txt',
                     'mod/sihai/common/message_types/sihai_start.txt',
                     'mod/sihai/events/sihai_start.txt',
                     'mod/sihai/common/scripted_effects/sihai_outlook.txt',
                     'mod/sihai/common/scripted_effects/sihai_collective.txt',
                     'mod/sihai/common/scripted_triggers/sihai_collective.txt'])
    required.extend('mod/sihai/common/' + folder + '/sihai_materials.txt'
                    for folder in ('ai_budget', 'economic_plans'))
    for feature in ('strategy', 'frontier', 'arsenal', 'bulletin', 'cabinet', 'quotes', 'reciprocity',
                    'stakes', 'workforce', 'accord', 'plan', 'materials', 'solidarity', 'campaign', 'intelligence', 'development'):
        for folder in ('events', 'common/scripted_triggers', 'common/scripted_effects'):
            required.append(f'mod/sihai/{folder}/sihai_{feature}.txt')
    if not all(k in entries for k in required):
        raise ValueError("Incomplete Mod")
    outer = entries['mod/sihai.mod'].strip().splitlines()
    if outer != entries['mod/sihai/descriptor.mod'].strip().splitlines() + [b'path="mod/sihai"']:
        raise ValueError('Descriptor mismatch')
    match = re.fullmatch(rb'version="([0-9]+\.[0-9]+\.[0-9]+)"', outer[0])
    if not match:
        raise ValueError('A release requires a numeric three-part version')
    version = match.group(1).decode('ascii')
    slug = 'sihai_' + version.replace('.', '_')
    if slug.encode() not in guide or version.encode() not in guide:
        raise ValueError('Version mismatch in installation guide')
    for key in messages:
        titles = [line for line in entries[key].splitlines()
                  if line.startswith((b' SIHAI_START_TITLE:', b' SIHAI_UPGRADE_TEXT:', b' decision_sihai_inbox:'))]
        if len(titles) != 3 or any(version.encode() not in line for line in titles):
            raise ValueError('Notification title and release version differ')
    packaged = {'请先阅读.md': guide}
    for path, data in entries.items():
        if path.endswith('.mod'):
            text = data.decode('utf-8')
            text, count = re.subn(r'(?m)^name="[^"]+"$', 'name="四海 AI • Sihai ' + version + ' (单机测试)"', text)
            if count != 1:
                raise ValueError('Missing descriptor name')
            data = text.replace('path="mod/sihai"', 'path="mod/' + slug + '"').encode('utf-8')
        key = path.replace('mod/sihai', 'mod/' + slug, 1)
        if key in packaged or not (key.startswith('mod/' + slug + '/') or key == 'mod/' + slug + '.mod'):
            raise ValueError(key)
        packaged[key] = data
    entries = packaged
    inside = entries['mod/' + slug + '/descriptor.mod'].strip().splitlines()
    expected = inside + [('path="mod/' + slug + '"').encode('ascii')]
    if entries['mod/' + slug + '.mod'].strip().splitlines() != expected:
        raise ValueError('Installation descriptors disagree')
    with zipfile.ZipFile(target, 'x', compression=zipfile.ZIP_DEFLATED) as out:
        for path, data in entries.items():
            item = zipfile.ZipInfo(path, date_time=(2026, 1, 1, 0, 0, 0))
            item.compress_type = zipfile.ZIP_DEFLATED
            item.create_system = 3
            item.external_attr = 0o100644 << 16
            out.writestr(item, data)
    with zipfile.ZipFile(target) as z:
        if z.namelist() != list(entries) or any(z.read(k) != v for k, v in entries.items()):
            raise ValueError('Unexpected package content')
    print(len(entries) - 1, 'game files and one guide')


if __name__ == '__main__':
    if len(sys.argv) != 2:
        raise SystemExit('Usage: python3 tools/package.py NEW_OUTPUT.zip')
    package(Path(sys.argv[1]))
