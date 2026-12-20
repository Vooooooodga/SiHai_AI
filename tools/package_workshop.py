"""Prepare an unpublished content ZIP from a matching local candidate."""
import argparse
import io
import re
import stat
import sys
import tempfile
import zipfile
from contextlib import redirect_stdout
from pathlib import Path

sys.dont_write_bytecode = True
if __package__:
    from .package import ROOT, package
else:
    from package import ROOT, package


def check_path(path, directory=False):
    info = path.lstat()
    if (getattr(info, 'st_file_attributes', 0) & stat.FILE_ATTRIBUTE_REPARSE_POINT
            or not (stat.S_ISDIR if directory else stat.S_ISREG)(info.st_mode)):
        raise ValueError('Expected an ordinary local directory or file')


def check_tree(folder):
    check_path(folder, directory=True)
    for child in folder.iterdir():
        if child.is_dir():
            check_tree(child)
        else:
            check_path(child)


def archive_path(path):
    if (path.suffix != '.zip' or ':' in path.name or '\\' in path.name
            or re.fullmatch(r'(?i:con|prn|aux|nul|com[0-9¹²³]|lpt[0-9¹²³])',
                            path.name.split('.')[0].rstrip())):
        raise ValueError('Choose an ordinary .zip filename')
    parent = path.parent.resolve(strict=True)
    if any(parent.is_relative_to(ROOT / name) for name in ('mod', '.git')):
        raise ValueError('Keep archives outside mod and .git')
    return parent / path.name


def checked_candidate(source, parent):
    # Compare before parsing. Even duplicate records, hidden data and forged
    # ZIP sizes must match the trusted build. Keep the validated snapshot.
    with tempfile.TemporaryDirectory(dir=parent) as temp:
        reference = Path(temp) / 'reference.zip'
        with redirect_stdout(io.StringIO()):
            package(reference)
        expected = reference.read_bytes()
        with source.open('rb') as stream:
            snapshot = stream.read(len(expected) + 1)
        if snapshot != expected:
            raise ValueError('Rebuild the candidate from this checkout with this Python')
        return snapshot


def export(source, target, content_only=False):
    source, target = archive_path(source), archive_path(target)
    check_path(source)
    if target.exists() or target.is_symlink():
        raise FileExistsError('Choose a new output filename')
    check_tree(ROOT / 'mod')
    check_path(ROOT / 'UPDATING.zh.md')
    snapshot = checked_candidate(source, target.parent)
    groups = {'common', 'events', 'localisation'}
    entries = {}
    with zipfile.ZipFile(io.BytesIO(snapshot)) as candidate:
        # package.py checked both descriptors and their versioned paths.
        descriptors = [key for key in candidate.namelist() if key.endswith('/descriptor.mod')]
        if len(descriptors) != 1:
            raise ValueError('Expected one inner descriptor')
        descriptor = candidate.read(descriptors[0])
        match = re.fullmatch(rb'version="([0-9]+\.[0-9]+\.[0-9]+)"', descriptor.splitlines()[0])
        if not match or re.search(rb'(?im)^\s*(path|remote_file_id)\s*=', descriptor):
            raise ValueError('Unexpected descriptor')
        slug = 'mod/sihai_' + match[1].decode('ascii').replace('.', '_')
        for key in candidate.namelist():
            if key in ('请先阅读.md', slug + '.mod'):
                continue
            if not key.startswith(slug + '/'):
                raise ValueError('Unexpected candidate folder')
            name = key[len(slug) + 1:]
            if name == 'descriptor.mod':
                if content_only:
                    continue
            elif name.partition('/')[0] not in groups:
                raise ValueError('Unexpected content type')
            if any(not re.fullmatch(r'[a-z_]+(?:\.(?:mod|txt|yml))?', part)
                   or part in ('con', 'prn', 'aux', 'nul') for part in name.split('/')):
                raise ValueError('Unsafe content path')
            entries[name] = candidate.read(key)
    if not groups.issubset({key.partition('/')[0] for key in entries}):
        raise ValueError('Missing content folder')
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, 'w') as out:
        for name, raw in entries.items():
            item = zipfile.ZipInfo(name, date_time=(2026, 1, 1, 0, 0, 0))
            item.create_system = 3
            item.external_attr = 0o100644 << 16
            out.writestr(item, raw, compress_type=zipfile.ZIP_DEFLATED)
    with zipfile.ZipFile(buffer) as result:
        if result.namelist() != list(entries) or any(result.read(k) != v for k, v in entries.items()):
            raise ValueError('Export verification failed')
    with target.open('xb') as stream:
        stream.write(buffer.getvalue())
    print(len(entries), 'files exported offline. Nothing was published.')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('candidate', type=Path)
    parser.add_argument('output', type=Path)
    parser.add_argument('--content-only', action='store_true', help='omit descriptor.mod')
    args = parser.parse_args()
    try:
        export(args.candidate, args.output, args.content_only)
    except (OSError, ValueError, zipfile.BadZipFile) as error:
        parser.exit(1, f'Export failed. {error}\n')
