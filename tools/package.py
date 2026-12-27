"""Build the shared Sihai ZIP for manual installation on any platform."""
import argparse
import io
import os
from pathlib import Path
import re
import stat
import zipfile

ROOT = Path(__file__).resolve().parents[1]
OUTER = "mod/sihai.mod"
INNER = "mod/sihai/descriptor.mod"
LANGUAGES = "braz_por english french german japanese korean polish russian simp_chinese spanish".split()
MESSAGES = {f"mod/sihai/localisation/{lang}/sihai_l_{lang}.yml": lang for lang in LANGUAGES}
GROUPS = {
    "events", "common/ai_budget", "common/ai_espionage/operations",
    "common/ai_espionage/spynetworks", "common/decisions", "common/defines",
    "common/game_rules", "common/message_types",
    "common/on_actions", "common/opinion_modifiers", "common/script_values",
    "common/scripted_effects", "common/scripted_triggers", "common/static_modifiers",
}
SCRIPT_DIRS = {f"mod/sihai/{group}" for group in GROUPS}
FOLDERS = {"mod", "mod/sihai", "mod/sihai/common", "mod/sihai/common/ai_espionage",
           "mod/sihai/localisation"}
FOLDERS.update(SCRIPT_DIRS)
FOLDERS.update(f"mod/sihai/localisation/{lang}" for lang in LANGUAGES)


def ordinary(path, directory=False):
    info = path.lstat()
    if (getattr(info, "st_file_attributes", 0) & stat.FILE_ATTRIBUTE_REPARSE_POINT
            or not (stat.S_ISDIR if directory else stat.S_ISREG)(info.st_mode)
            or (not directory and info.st_nlink != 1)):
        raise ValueError(f"Refusing link or special file: {path}")
    return info


def collect(folder, entries):
    ordinary(folder, directory=True)
    for path in sorted(folder.iterdir()):
        key = path.relative_to(ROOT).as_posix()
        if key in FOLDERS:
            collect(path, entries)
            continue
        if key not in (OUTER, INNER) and key not in MESSAGES:
            area = path.parent.relative_to(ROOT).as_posix()
            if (area not in SCRIPT_DIRS
                    or not re.fullmatch(r"sihai(?:_[a-z0-9_]+)?\.txt", path.name)):
                raise ValueError(f"Unexpected package input: {key}")
        info = ordinary(path)
        with path.open("rb") as source:
            if not os.path.samestat(info, os.fstat(source.fileno())):
                raise ValueError(f"Changed input: {key}")
            raw = source.read()
        text = raw.decode("utf-8-sig")
        if (not text.strip() or text.startswith("#!")
                or re.search(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f\ufeff]|/Users/|/home/|/Volumes/|\b[A-Za-z]:\\|https?://|MTS_OPT_", text)):
            raise ValueError(f"Invalid text or machine-specific content: {key}")
        if key in MESSAGES and not raw.startswith(b"\xef\xbb\xbf"):
            raise ValueError(f"Missing localisation BOM: {key}")
        entries[key] = raw


def release_version(entries):
    inner = entries[INNER].decode("utf-8-sig").splitlines()
    outer = entries[OUTER].decode("utf-8-sig").splitlines()
    if outer != inner + ['path="mod/sihai"']:
        raise ValueError("Install path or descriptors disagree")
    # Exactly one version, one visible name, no other paths or Workshop IDs.
    match = re.fullmatch(
        r'version="([0-9]+\.[0-9]+\.[0-9]+)"\n'
        r'tags=\{\n(?:[ \t]+"[^"\n]+"\n)+\}\n'
        r'name="[^"\n]+"\nsupported_version="v?[0-9]+\.[0-9]+\.(?:[0-9]+|\*)"',
        "\n".join(inner))
    if not match:
        raise ValueError("Unexpected descriptor structure or version")
    return match[1]


def check_messages(entries, version):
    windows = {}
    for script, stamp, names in (
        ("border130", "border130_letter", "BORDER130_OUTREACH BORDER130_CAUTION"),
        ("dispatch", "dispatch28_letter", "DISPATCH_TEXT"),
        ("grievance", "kin28_letter", "KIN_TEXT"),
        ("player", "route28_letter", "ROUTE_TEXT"),
        ("player", "appeal48_letter", "APPEAL_TEXT"),
        ("player", "trade28_letter", "TRADE_POWER TRADE_FOOD TRADE_GOODS"),
        ("player", "trade28_check", "TRADE_POWER_REVIEW TRADE_FOOD_REVIEW TRADE_GOODS_REVIEW"),
        ("minerals", "mineral28_letter", "TRADE_MINERALS"),
        ("minerals", "mineral28_check", "TRADE_MINERALS_REVIEW"),
    ):
        content = entries[f"mod/sihai/events/sihai_{script}.txt"].decode("utf-8-sig")
        days = re.findall(r"flag = sh_" + stamp + r"@from days = (\d+)", content)
        if len(days) != 1:
            raise ValueError(f"Missing or repeated reply timer: {stamp}")
        windows.update({"SIHAI_" + name: days[0] for name in names.split()})

    expected = None
    for key, language in MESSAGES.items():
        rows = entries[key].decode("utf-8-sig").splitlines()
        if not rows or rows[0] != f"l_{language}:":
            raise ValueError(f"Bad localisation header: {key}")
        messages = {}
        for row in rows[1:]:
            item = re.fullmatch(r' (\w+):0 "([^"]+)"', row)
            if not item or item[1] in messages:
                raise ValueError(f"Bad or duplicate message in {key}: {row[:40]}")
            messages[item[1]] = item[2]
        if expected is None:
            expected = set(messages)
        if expected != messages.keys():
            raise ValueError(f"Localisation mismatch in {key}: {sorted(expected ^ messages.keys())}")
        for name in ("SIHAI_START_TITLE", "SIHAI_UPGRADE_TEXT", "decision_sihai_inbox"):
            if re.findall(r"\d+\.\d+\.\d+", messages[name]) != [version]:
                raise ValueError(f"Release version mismatch in {key}: {name}")
        for name, days in windows.items():
            if re.findall(r"[0-9]+", messages[name].rsplit(r"\n\n", 1)[-1]) != [days]:
                raise ValueError(f"Reply deadline mismatch in {key}: {name}")
        for topic, item in (("POWER", "energy"), ("FOOD", "food"),
                            ("GOODS", "consumer_goods"), ("MINERALS", "minerals")):
            for suffix in ("", "_REVIEW"):
                line = messages["SIHAI_TRADE_" + topic + suffix]
                if line.count("$" + item + "$") != 1 or line.count("[From.GetName]") != 1:
                    raise ValueError(f"Missing commodity or sender: {key}")
        for name in ("SIHAI_AID_REQUEST", "SIHAI_AID_ASK"):
            plea = messages[name]
            if (sorted(re.findall(r"\[[^]]+\]", plea)) != ["[From.GetName]", "[FromFrom.GetName]"]
                    or "15" not in plea):
                raise ValueError(f"Missing or unexpected plea details in {key}")
        if messages["SIHAI_KIN_TEXT"].count("[FromFrom.GetName]") != 1:
            raise ValueError(f"Missing planet in {key}")


def sources():
    entries = {}
    collect(ROOT / "mod", entries)
    required = {OUTER, INNER, *MESSAGES, "mod/sihai/common/on_actions/sihai.txt",
                "mod/sihai/events/sihai_civil71.txt", "mod/sihai/events/sihai_national71.txt"}
    required.update(f"mod/sihai/common/scripted_effects/sihai_{name}71.txt"
                    for name in ("civil", "national", "war"))
    required.update(f"mod/sihai/{area}/sihai_{name}73.txt"
                    for area, names in (("common/scripted_effects", ("civic", "lab")),
                                        ("common/scripted_triggers", ("civic", "lab", "pact")),
                                        ("common/on_actions", ("pact",)), ("events", ("pact",)))
                    for name in names)
    missing = required - entries.keys()
    if missing:
        raise ValueError(f"Missing game files: {sorted(missing)}")
    version = release_version(entries)
    check_messages(entries, version)
    return version, entries


def archive_path(path):
    path = Path(path).absolute()
    if (path.suffix != ".zip" or ".." in path.parts or "\\" in path.name or ":" in path.name
            or re.fullmatch(r"(?i:con|prn|aux|nul|com[0-9¹²³]|lpt[0-9¹²³])", path.name.split(".")[0].rstrip())):
        raise ValueError("Choose an ordinary .zip filename")
    for parent in reversed(path.parents):
        ordinary(parent, directory=True)
    if any(ROOT / folder in path.parents for folder in ("mod", ".git")):
        raise ValueError("Keep archives outside mod and .git")
    return path


def build_zip(entries):
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w") as archive:
        for name, data in sorted(entries.items()):
            item = zipfile.ZipInfo(name)
            item.create_system = 3
            item.external_attr = (stat.S_IFREG | 0o644) << 16
            archive.writestr(item, data, compress_type=zipfile.ZIP_DEFLATED, compresslevel=9)
    with zipfile.ZipFile(buffer) as archive:
        if archive.namelist() != sorted(entries) or any(archive.read(k) != v for k, v in entries.items()):
            raise ValueError("ZIP verification failed")
    return buffer.getvalue()


def package(target, candidate=None):
    target = archive_path(target)
    if target.exists() or target.is_symlink():
        raise FileExistsError(target)
    version, entries = sources()
    versions = re.findall(r"\d+\.\d+\.\d+", target.stem)
    if versions and versions != [version]:
        raise ValueError("Output filename conflicts with descriptor version")
    snapshot = build_zip(entries)
    if candidate is not None:
        source = archive_path(candidate)
        ordinary(source)
        with source.open("rb") as stream:
            if stream.read(len(snapshot) + 1) != snapshot:
                raise ValueError("Candidate differs from this checkout and Python build")
    with target.open("xb") as output:
        output.write(snapshot)
    print(f"Sihai {version}: {len(entries)} game files in {target}")


def main(workshop=False):
    parser = argparse.ArgumentParser(description=__doc__)
    if workshop:
        parser.add_argument("candidate", type=Path, help="Existing package for an exact offline comparison")
    parser.add_argument("target", type=Path, help="New output ZIP path")
    args = parser.parse_args()
    try:
        package(args.target, getattr(args, "candidate", None))
    except (KeyError, OSError, ValueError, zipfile.BadZipFile) as error:
        parser.exit(1, f"Packaging failed. {error}\n")


if __name__ == "__main__":
    main()
