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
    entries = {'请先阅读.md': (ROOT / 'CURRENT.zh.md').read_bytes()}
    if target.suffix != '.zip':
        raise ValueError("Choose a new ZIP path")
    for file in sorted(mod.rglob('*')):
        key = file.relative_to(ROOT).as_posix()
        if file.is_symlink():
            raise ValueError(key)
        if file.is_dir():
            continue
        if not file.is_file() or not re.fullmatch(
            r'mod/(sihai\.mod|sihai/descriptor\.mod|sihai/(events|common/[a-z_]+(/[a-z_]+)?)/sihai[a-z_]*\.txt)', key
        ):
            raise ValueError(key)
        raw = file.read_bytes()
        text = raw.decode('utf-8')
        if not text.strip() or re.search(r'\x00|/Users/|/home/|/Volumes/|remote_file_id|replace_path|https?://|MTS_OPT_', text):
            raise ValueError(key)
        entries[key] = raw
    required = ['mod/sihai/common/on_actions/' + name + '.txt'
                for name in ('sihai', 'sihai_plan', 'sihai_strategy', 'sihai_stakes', 'sihai_age',
                             'sihai_materials', 'sihai_solidarity')]
    required.extend('mod/sihai/common/' + folder + '/sihai_materials.txt'
                    for folder in ('ai_budget', 'economic_plans'))
    for feature in ('strategy', 'frontier', 'arsenal', 'bulletin', 'cabinet', 'quotes', 'reciprocity',
                    'stakes', 'workforce', 'accord', 'plan', 'materials', 'solidarity'):
        for folder in ('events', 'common/scripted_triggers', 'common/scripted_effects'):
            required.append(f'mod/sihai/{folder}/sihai_{feature}.txt')
    if not all(k in entries for k in required):
        raise ValueError("Incomplete Mod")
    outer = entries['mod/sihai.mod'].strip().splitlines()
    if outer != entries['mod/sihai/descriptor.mod'].strip().splitlines() + [b'path="mod/sihai"']:
        raise ValueError('Descriptor mismatch')
    with zipfile.ZipFile(target, 'x', compression=zipfile.ZIP_DEFLATED) as out:
        for path, data in entries.items():
            out.writestr(path, data)
    with zipfile.ZipFile(target) as z:
        if z.namelist() != list(entries) or any(z.read(k) != v for k, v in entries.items()):
            raise ValueError('Unexpected package content')
    print(len(entries) - 1, 'game files and one guide')


if __name__ == '__main__':
    if len(sys.argv) != 2:
        raise SystemExit('Usage: python3 tools/package.py NEW_OUTPUT.zip')
    package(Path(sys.argv[1]))
