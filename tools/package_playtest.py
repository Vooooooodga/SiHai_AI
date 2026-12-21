"""Make a 0.70.0 source archive or a native Windows playtest. Never invoke the launcher."""
import argparse
import io
import os
from pathlib import Path
import re
import stat
from zipfile import ZIP_DEFLATED, ZipFile, ZipInfo

ROOT = Path(__file__).resolve().parents[1]
VERSION = '0.70.0'
LAUNCHER = 'run-playtest.command'
WIN_LAUNCHER = 'run-playtest.cmd'
GUIDE = 'PLAYTEST.zh.md'
RUST = {'sidecar/' + stem + '.rs' for stem in ('bridge', 'heartbeat', 'link_report', 'local_rules', 'menu', 'planner', 'profile', 'runtime', 'schedule', 'strategy')}
# The offline observer and historical README may exist in the tree, never in the ZIP.
EXCLUDED = {'sidecar/observe.py', 'sidecar/README.zh.md'}
LANGUAGES = 'braz_por english french german japanese korean polish russian simp_chinese spanish'.split()

# Each word denotes sihai_WORD.txt. A dash denotes sihai.txt.
SCRIPT_NAMES = {
    'common/ai_budget': '- frontier strategy refit settlement dispatch capacity materials context plan landscape funding capital defense',
    'common/ai_espionage/operations': '-',
    'common/ai_espionage/spynetworks': '-',
    'common/decisions': 'journal inbox',
    'common/defines': 'concentration',
    'common/economic_plans': '- materials',
    'common/game_rules': 'war',
    'common/message_types': 'warning grievance peace start dispatch upgrade player envoy',
    'common/on_actions': (
        '- outcome aid development strategy refit projects solidarity encounters campaign peace settlement service bonds '
        'dispatch survey council capacity stakes materials investment accord plan journal orders player age'),
    'common/opinion_modifiers': 'player',
    'common/script_values': 'forecast difficulty',
    'common/scripted_effects': (
        '- workforce collective estimate sortie shelter local aid warning frontier grievance development bridge runtime status '
        'bulletin arsenal strategy interrupt trend projects solidarity reciprocity encounters campaign peace settlement '
        'minerals calibration service cabinet bonds outlook dispatch survey council capacity stakes employment materials '
        'account extraction context attention accord reputation plan orders ledger player industry safeguard source '
        'market memory envoy adaptation intelligence supply age field incident passage vigilance quotes capital '
        'containment mandate screen military choice refit'),
    'common/scripted_triggers': (
        '- workforce collective estimate sortie shelter local aid warning frontier grievance development bulletin '
        'arsenal strategy response refit trend relief hazard projects solidarity reciprocity encounters campaign peace '
        'settlement minerals calibration service cabinet yard bonds dispatch survey council capacity external stakes '
        'employment materials account prerequisites extraction context attention accord reputation plan journal orders '
        'landscape player safeguard source market memory security line envoy adaptation network intelligence supply age '
        'field funding passage vigilance quotes capital observer containment mandate screen choice'),
    'common/static_modifiers': 'difficulty status',
    'events': (
        '- outcome workforce shelter local aid warning frontier grievance development bulletin arsenal strategy response refit '
        'relief projects solidarity reciprocity encounters campaign peace settlement minerals start service cabinet yard '
        'bonds dispatch survey council capacity external stakes materials extraction investment context accord plan journal '
        'upgrade orders landscape player safeguard security line envoy intelligence supply age field reply passage '
        'vigilance attack quotes inbox screen choice'),
}


def manifest():
    names = RUST | {GUIDE, LAUNCHER, WIN_LAUNCHER, 'mod/sihai.mod', 'mod/sihai/descriptor.mod'}
    for lang in LANGUAGES:
        names.add(f'mod/sihai/localisation/{lang}/sihai_l_{lang}.yml')
    for group, modules in SCRIPT_NAMES.items():
        for stem in modules.split():
            suffix = '' if stem == '-' else '_' + stem
            names.add(f'mod/sihai/{group}/sihai{suffix}.txt')
    return names


def sources():
    required = manifest()
    profile = (ROOT / 'sidecar/profile.rs').read_text(encoding='utf-8')
    runtime = (ROOT / 'sidecar/runtime.rs').read_text(encoding='utf-8')
    if f'const VERSION: &str = "{VERSION}";' not in profile:
        raise ValueError('Coordinator and package versions disagree')
    defaults = re.search(r'const SETTINGS: &\[u8\] = b"(.+)";',profile)
    if not defaults or defaults[1].split(r'\n').count(r'language=\"l_simp_chinese\"') != 1 or defaults[1].count('language=') != 1:
        raise ValueError('New session must explicitly select Simplified Chinese')
    windows = (ROOT / WIN_LAUNCHER).read_text(encoding='utf-8')
    if ('set "mode=--menu"' not in windows or
            windows.index('if not "!mode!"=="--resume" goto launch') > windows.index('import\\continue.sav')):
        raise ValueError('Menu must not require the legacy import')
    menu = (ROOT / 'sidecar/menu.rs').read_text(encoding='utf-8')
    if any(op in menu for op in ('remove_dir_all(', 'read_dir(', 'remove_file(', 'fs::copy(')):
        raise ValueError('Menu launcher must leave campaign files to Stellaris')
    for game in ('game','folder'):
        if runtime.count(f'crate::profile::stage_difficulty({game},isolated)?;') != 1:
            raise ValueError('Review startup difficulty staging on both platforms')
    if 'if rel != "mod/sihai/common/script_values/sihai_difficulty.txt"' not in profile:
        raise ValueError('Avoid staging a duplicate ideology rule')
    rows = re.findall(r'\("([^"]+)", "([^"]+)"\)', profile.split('const SCRIPTS:', 1)[1].split('];', 1)[0])
    copied = [f'mod/sihai/{folder}/sihai{"" if stem == "-" else "_" + stem}.txt'
              for folder, stems in rows for stem in stems.split()]
    expected = {name for name in required if name.startswith('mod/') and name.endswith('.txt')}
    if len(copied) != len(expected) or set(copied) != expected:
        raise ValueError(f'Rust profile script mismatch or duplicate: {sorted(set(copied) ^ expected)}')
    directories = {p.as_posix() for name in required for p in Path(name).parents if p != Path('.')}
    entries = {}

    def visit(path):
        key = path.relative_to(ROOT).as_posix()
        info = path.lstat()
        if stat.S_ISDIR(info.st_mode) and key in directories:
            for child in sorted(path.iterdir()):
                visit(child)
            return
        if not stat.S_ISREG(info.st_mode) or info.st_nlink != 1:
            raise ValueError(f'Unexpected directory, link or special file: {key}')
        if key in EXCLUDED:
            return
        if key not in required or key in entries:
            raise ValueError(f'Unexpected input: {key}')
        with path.open('rb') as stream:
            if not os.path.samestat(info, os.fstat(stream.fileno())):
                raise ValueError(f'Input changed: {key}')
            data = stream.read()
        text = data.decode('utf-8-sig')
        if not text.strip() or '\x00' in text:
            raise ValueError(f'Invalid text input: {key}')
        if key.endswith('.yml') and not data.startswith(b'\xef\xbb\xbf'):
            raise ValueError(f'Missing localisation BOM: {key}')
        entries[key] = data

    for name in ('mod', 'sidecar', GUIDE, LAUNCHER, WIN_LAUNCHER):
        visit(ROOT / name)
    missing = required - entries.keys()
    if missing:
        raise ValueError(f'Missing inputs: {sorted(missing)}')
    inner = entries['mod/sihai/descriptor.mod'].decode('utf-8-sig').splitlines()
    outer = entries['mod/sihai.mod'].decode('utf-8-sig').splitlines()
    if (outer != inner + ['path="mod/sihai"'] or
            [line for line in inner if re.match(r'^\s*version\s*=', line)] != [f'version="{VERSION}"'] or
            any(re.match(r'^\s*path\s*=', line) for line in inner)):
        raise ValueError('Descriptor version or install path mismatch')
    if VERSION.encode() not in entries[GUIDE] or not entries[LAUNCHER].startswith(b'#!'):
        raise ValueError('Guide version or launcher header missing')
    def texts(lang):
        content = entries[f'mod/sihai/localisation/{lang}/sihai_l_{lang}.yml']
        if not content.startswith(b'\xef\xbb\xbf') or content.decode('utf-8-sig').splitlines()[0] != f'l_{lang}:':
            raise ValueError('Invalid language header: '+lang)
        keys = re.findall(r'(?m)^[ \t]+(\w+):\d*\s+"[^"\r\n]+', content.decode('utf-8-sig'))
        if not keys or len(keys)!=len(set(keys)):
            raise ValueError('Missing or repeated localisation keys: '+lang)
        return set(keys)
    if texts('english') != texts('simp_chinese'):
        raise ValueError('Simplified Chinese and English localisation keys differ')
    return entries


def package(target, windows_exe=None):
    target = target.absolute()
    if target.suffix != '.zip' or '..' in target.parts:
        raise ValueError('Specify a new .zip path without parent traversal')
    if any(p.is_symlink() for p in target.parents) or target.is_symlink():
        raise ValueError('No links allowed in destination path')
    if target.exists():
        raise FileExistsError(target)
    if any(ROOT / folder in target.parents for folder in ('mod', 'sidecar')):
        raise ValueError('Keep the ZIP outside source directories')
    entries = sources()
    if windows_exe is not None:
        if windows_exe.is_symlink() or not windows_exe.is_file():
            raise ValueError("Expected a native Windows executable")
        exe = windows_exe.read_bytes()
        pe = int.from_bytes(exe[60:64], 'little')
        if exe[:2] != b'MZ' or pe < 64 or exe[pe:pe+6] != b'PE\0\0\x64\x86':
            raise ValueError("Invalid x64 PE input")
        if (VERSION.encode() not in exe or b'language="l_simp_chinese"' not in exe
                or b'language="l_english"' in exe or '等待游戏确认'.encode() not in exe):
            raise ValueError('Missing current release, Simplified Chinese session or progress text in EXE')
        entries = {k:v for k,v in entries.items() if k.startswith('mod/') or k in (GUIDE,WIN_LAUNCHER)}
        entries['SihaiAI.exe'] = exe
    buffer = io.BytesIO()
    with ZipFile(buffer, 'w') as archive:
        for name, data in sorted(entries.items()):
            item = ZipInfo(name)
            item.create_system = 3
            mode = 0o755 if name == LAUNCHER else 0o644
            item.external_attr = (stat.S_IFREG | mode) << 16
            archive.writestr(item, data, compress_type=ZIP_DEFLATED, compresslevel=9)
    with target.open('xb') as output:
        output.write(buffer.getbuffer())
    print(f'{target} ({len(entries)} files)')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('target', type=Path)
    parser.add_argument('--windows-exe', type=Path)
    args = parser.parse_args()
    package(args.target, args.windows_exe)
