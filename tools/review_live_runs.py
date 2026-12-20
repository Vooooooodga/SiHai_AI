"""Read-only comparison of archived base/mod runs. Pass one or more archive roots."""
import argparse
from collections import Counter
import json
from pathlib import Path
import re

CLOCK = re.compile(r"^\[\d\d:\d\d:\d\d\]")
EFFECT = re.compile(r"\[(\d{4})\.(\d{1,2})\.(\d{1,2})\] Log effect, .*?\. SIHAI (\w+)")
FAMILIES = {"ACCORD", "DIRECT", "INDUSTRY", "ORDER", "PLAN", "PROJECT", "RAID", "REVIEW"}


def read(root, *parts):
    if any(p.is_symlink() for p in (root,*root.parents)) or not root.is_dir():
        raise ValueError
    path = root
    for part in parts:
        path = path / part
        if path.is_symlink() or part in ("..","."):
            raise ValueError
    if not path.is_file():
        raise ValueError
    return path.read_text(encoding="utf-8-sig")


def errors(log):
    # Keep source locations, paths, arguments and continuation lines for comparison only.
    records = []
    for line in log.splitlines():
        if CLOCK.match(line):
            records.append(CLOCK.sub("", line))
        elif line.strip():
            if not records:
                raise ValueError
            records[-1] += "\n" + line
    return Counter(records)


def describe(records):
    counts = Counter()
    for message, n in records.items():
        label = "other"
        if "Could not find files for mod:" in message:
            label = "missing_mod_files"
        elif "Object with key: ideological_strength_difficulty_bonus already exists" in message:
            label = "duplicate_ideological_strength_difficulty_bonus"
        elif "Compiling source for sh_erase_assessment failed for missing args: remove_country_flag" in message:
            label = "sh_erase_assessment_missing_remove_country_flag"
        counts[label] += n
    return dict(counts)


def configuration(root, side):
    # Accept only literal known descriptors, return neither paths nor names.
    config = json.loads(read(root,side,'user','dlc_load.json'))
    if not isinstance(config,dict) or set(config) != {'enabled_mods','disabled_dlcs'}:
        raise ValueError
    mods, disabled = config['enabled_mods'], config['disabled_dlcs']
    if not isinstance(mods,list) or not isinstance(disabled,list) or not all(isinstance(s,str) for s in mods):
        raise ValueError
    observer = mods.count('mod/sihai_observe.mod')
    sihai = sum(bool(re.fullmatch(r'mod/sihai(?:_\d+_\d+_\d+)?\.mod',m)) for m in mods)
    system = read(root,side,'user','logs','system.log')
    return {'enabled_count':len(mods),'observer_count':observer,'sihai_count':sihai,
            'other_count':len(mods)-sihai-observer,'disabled_dlc_count':len(disabled),
            'fullscreen':re.findall(r'\bFullscreen=(yes|no)\b',system),
            'resolution':re.findall(r'\bResolution=(\d+x\d+)\b',system)}


def review(root, side):
    start = read(root, side, "start.txt")
    end = read(root, side, "exit.txt")
    logs = (side, "user", "logs")
    game = read(root, *logs, "game.log")
    setup = read(root, *logs, "setup.log")
    records = errors(read(root, *logs, "error.log"))
    exits = re.findall(r"^exit=(-?[0-9]+)$", end, re.M)
    dates = []
    families = Counter()
    for year, month, day, kind in EFFECT.findall(game):
        dates.append((int(year), int(month), int(day)))
        families[kind if kind in FAMILIES else "other"] += 1
    bounds = [str.join(".", map(str, d)) for d in (min(dates), max(dates))] if dates else None
    return {
        "configuration": configuration(root, side),
        "start_time_recorded": bool(re.search(r"\b\d\d:\d\d:\d\d\b", start)),
        "exit": int(exits[0]) if len(exits) == 1 else None,
        "versions": re.findall(r"Game Version: [^\n]*?v([0-9.]+)", game),
        "launch_random": re.findall(r"Random seed for the launch option: random=(-?[0-9]+)", game),
        "world_specified_seed": re.findall(r"Generating World! Specified Seed: (-?[0-9]+)", game),
        "star_generations": re.findall(r"Generating Stars! Random Seed: (-?[0-9]+), Number of Stars: ([0-9]+)", setup),
        "register_versions": re.findall(r"\. SIHAI REGISTER (\d+\.\d+\.\d+) first eligible AI", game),
        "start_versions": re.findall(r"\. SIHAI START (\d+\.\d+\.\d+) single player", game),
        "setup_observer": setup.count("NAMESPACE > 'sihaiobs' is set to"),
        "setup_sihaiwater": setup.count("NAMESPACE > 'sihaiwater' is set to"),
        "error_records": sum(records.values()),
        "error_categories": describe(records),
        "sihai_log_effects": len(dates),
        "effect_families": dict(families),
        "orbital_confirmation_logs": {
            name:len(re.findall(r"\. SIHAI PROJECT "+name+r" VERIFIED\s*$",game,re.M))
            for name in ("MINING","RESEARCH")},
        "effect_date_range_only": bounds,
        "distinct_effect_dates": len(set(dates)),
    }, records


def compare(root, index):
    base, before = review(root, "base")
    mod, after = review(root, "mod")
    seed_fields = ("launch_random", "world_specified_seed", "star_generations")
    unique = all(len(record[key]) == 1 for key in seed_fields for record in (base, mod))
    return {
        "input_number": index,
        "paired_seed_record": all(base[key] == mod[key] for key in seed_fields) if unique else None,
        "base": base,
        "mod": mod,
        "common_error_records": sum((before & after).values()),
        "mod_extra": describe(after - before),
        "base_extra": describe(before - after),
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("archives", nargs="+", type=Path)
    args = parser.parse_args()
    results = []
    for index, root in enumerate(args.archives, 1):
        try:
            results.append(compare(root, index))
        except (OSError, ValueError):
            parser.error(f"input {index}: missing, unsafe or unreadable archive data")
    print(json.dumps(results, indent=2))


if __name__ == "__main__":
    main()
