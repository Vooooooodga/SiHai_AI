"""Read actual SHOBS1 logs from disposable 4.6.2 runs. No game or save access."""
from collections import Counter
from pathlib import Path
from statistics import median
import argparse
import json
import re
import sys

from review_live_runs import compare, read

LINE = re.compile(r'\[(\d{4})\.(\d{1,2})\.(\d{1,2})\] Log effect, file: events/sihai_observe\.txt line: \d+\. SHOBS1 (.+)$')
FIELDS = {
    'POWER': ('colonies','empire_size','fleet_power','technologies'),
    'NET': ('energy','minerals','food','consumer_goods','alloys'),
    'RESEARCH': ('physics','society','engineering'),
    'MODS': ('naval_cap_mult','resource_max_add','difficulty_modifier_mult'),
}
POINTS = {'WAR','SUBJECT'}
ACTIONS = {'QUEUED','UNQUEUED','COMPLETED','STANCE','DESTROYED'}
PHASES = ('early','middle','late')
ORIGINS = set(["democratic","oligarchic","dictatorial","imperial","corporate","hive_mind","machine_intelligence","ancient_machine_intelligence","other"])
ETHICS = set(["authoritarian","fanatic_authoritarian","absolute_authoritarian","egalitarian","fanatic_egalitarian","absolute_egalitarian","xenophobe","fanatic_xenophobe","absolute_xenophobe","xenophile","fanatic_xenophile","absolute_xenophile","militarist","fanatic_militarist","absolute_militarist","pacifist","fanatic_pacifist","absolute_pacifist","spiritualist","fanatic_spiritualist","absolute_spiritualist","materialist","fanatic_materialist","absolute_materialist","gestalt_consciousness"])


class Invalid(ValueError):
    """Messages must never contain raw text supplied by a log."""


def require(test, reason):
    if not test:
        raise Invalid(reason)


def number(raw):
    require(re.fullmatch(r'-?[0-9]{1,15}(?:\.[0-9]{1,12})?', raw), 'non_numeric_reading')
    return float(raw)


def integer(raw):
    value = number(raw)
    require(value.is_integer() and 0 <= value < 1000000000, 'invalid_count')
    return int(value)


def date(parts):
    y, m, d = map(int, parts)
    require(y >= 2200 and 1 <= m <= 12 and 1 <= d <= 30, 'invalid_date')
    return f'{y:04d}.{m:02d}.{d:02d}'


def field(rows, sites, key, args, count, gone):
    require(args, 'empty_row')
    cid = integer(args[0])
    require(1 <= cid <= count and cid not in gone, 'invalid_country')
    tail = args[1:]
    if key == 'AUTH':
        require(cid not in rows and len(tail) == 1 and tail[0] in ORIGINS, 'bad_authority')
        rows[cid] = {'AUTH': tail[0], 'ETHIC': []}
        return
    require(cid in rows, 'unbound_country')
    country = rows[cid]
    if key in FIELDS:
        require(key not in country and len(tail) == len(FIELDS[key]), 'missing_or_duplicate_field')
        values = [number(v) for v in tail]
        if key == 'POWER':
            require(min(values) >= 0 and values[0].is_integer() and values[3].is_integer(), 'invalid_power')
        country[key] = dict(zip(FIELDS[key],values))
    elif key in POINTS:
        require(not tail and key not in country, 'bad_status')
        country[key] = True
    elif key == 'ETHIC':
        require(len(tail)==1 and tail[0] in ETHICS and tail[0] not in country[key], 'bad_ethic')
        country[key].append(tail[0])
    elif key == 'SITE':
        require(len(tail) == 5, 'bad_site')
        site, capital, role, districts = map(integer,tail[:4])
        workers = number(tail[4])
        require(site > 0 and site not in sites and capital in (0,1) and role in range(5)
                and workers >= 0, 'ambiguous_site')
        sites[site] = {'observer':cid,'capital':capital,'role':role,'districts':districts,'miners':workers}
    else:
        raise Invalid('unexpected_record')


def rollup(rows):
    # Medians are conditional on observed members, never impute zero for a missing state.
    return {'countries':len(rows),
            'at_war':sum('WAR' in row for row in rows.values()),
            'subjects':sum('SUBJECT' in row for row in rows.values()),
            'authority':dict(Counter(row['AUTH'] for row in rows.values())),
            'medians':{item: median(row[key][item] for row in rows.values()) if rows else None
                       for key, items in FIELDS.items() for item in items}}


def parse(game):
    output = {'snapshots':{}, 'actions':[], 'observed_lines':0}
    snaps = output['snapshots']
    count, current, previous = None, None, None
    gone = set()
    try:
        for index, line in enumerate(game.splitlines(),1):
            if 'SHOBS1' not in line:
                continue
            output['observed_lines'] += 1
            match = LINE.search(line)
            require(match and len(line) < 2048, 'unexpected_log_format')
            stamp = date(match.groups()[:3])
            require(previous is None or stamp >= previous, 'clock_regression')
            previous = stamp
            fields = match[4].split()
            require(fields, 'empty_marker')
            key, args = fields[0], fields[1:]
            require(key != 'HANDOFF','player_changed_country')
            if key == 'START':
                require(count is None and len(args)==1 and stamp.startswith('2200.'), 'invalid_start')
                count = integer(args[0])
                require(0 < count <= 1000, 'invalid_cohort')
                output.update(initial=count, start=stamp)
                continue
            require(count is not None, 'missing_start')
            if key == 'BEGIN':
                require(current is None and stamp not in snaps and len(args)==1 and integer(args[0])==count,
                        'duplicate_or_changed_census')
                if snaps:
                    prev = next(reversed(snaps))
                    require(int(stamp[:4]) == int(prev[:4])+1, 'missing_or_duplicate_annual_pulse')
                else:
                    require(stamp == output['start'], 'missing_initial_snapshot')
                current = {'date':stamp, 'rows':{}, 'sites':{}}
                continue
            if key in ACTIONS:
                require(current is None and snaps and len(args)==(1 if key=='DESTROYED' else 2),
                        'out_of_frame_action')
                cid = integer(args[0])
                require(1 <= cid <= count and cid not in gone, 'unbound_action')
                action = {'date':stamp, 'kind':key, 'country':cid}
                if key == 'DESTROYED':
                    gone.add(cid)
                elif key == 'STANCE':
                    require(args[1] in ('cooperative','expansionist','other'), 'bad_stance')
                    action['stance'] = args[1]
                else:
                    site = integer(args[1])
                    require(site > 0, 'unbound_site')
                    action['site'] = site
                output['actions'].append(action)
                continue
            require(current is not None and current['date']==stamp, 'date_or_frame_mismatch')
            if key == 'TIER':
                require(len(args)==1 and key not in current and integer(args[0]) in range(7), 'bad_tier')
                current[key] = integer(args[0])
            elif key == 'PHASE':
                require(len(args)==1 and key not in current and args[0] in PHASES, 'bad_phase')
                current[key] = args[0]
            elif key == 'END':
                require(not args and 'TIER' in current and 'PHASE' in current, 'incomplete_header')
                if snaps:
                    last=snaps[next(reversed(snaps))]
                    require(current['TIER']==last['TIER'] and
                            PHASES.index(current['PHASE'])>=PHASES.index(last['PHASE']), 'changed_game_rules')
                rows = current['rows']
                # Disappearance without the engine callback also covers a
                # change of country type. Neither case is a confirmed defeat.
                require(set(rows) == set(range(1,count+1))-gone, 'unexplained_missing_member')
                require(all(FIELDS.keys() <= row.keys() for row in rows.values()), 'incomplete_country')
                current['summary'] = rollup(rows)
                current['destroyed_callbacks'] = len(gone)
                snaps[stamp] = current
                current = None
            else:
                field(current['rows'], current['sites'], key, args, count, gone)
        require(output['observed_lines']>0, 'no_observation_records')
        require(snaps and current is None, 'truncated_census')
    except Invalid as exc:
        output['issue'] = str(exc)
        output['through_log_line'] = index if game else 0
    return output


def stage_evidence(pairs):
    """Show raw coverage separately from readings available in matched pairs."""
    raw, aligned, worlds = Counter(), {}, set()
    for pair in pairs:
        for run in pair['observations'].values():
            raw.update(s['PHASE'] for s in run['snapshots'].values())
        if pair['review_reasons']:
            continue
        report = pair['archive']['base']
        world = report['world_specified_seed'][0]
        worlds.add(world)
        steps = report['star_generations'][0][1]
        for stamp in pair['same_dates_only']:
            sample = pair['observations']['base']['snapshots'][stamp]
            key = (sample['TIER'], sample['PHASE'], int(steps))
            group = aligned.setdefault(key, {'seeds':set(),'dates':0})
            group['seeds'].add(world)
            group['dates'] += 1
    return {'raw_complete_frames':dict(raw), 'comparable_log_world_seed_count':len(worlds),
            'by_tier_phase_generation_count':[
                {'tier':tier,'phase':phase,'generating_stars_count':steps,
                 'distinct_world_seeds':len(group['seeds']), 'matched_dates':group['dates']}
                for (tier,phase,steps),group in sorted(aligned.items())]}


def pairs(archive, n):
    evidence = compare(archive,n)
    runs = {side:parse(read(archive,side,'user','logs','game.log')) for side in ('base','mod')}
    reasons = []
    if evidence['paired_seed_record'] is not True:
        reasons.append('unpaired_seeds_or_generation')
    if evidence['mod_extra'] or evidence['base_extra']:
        reasons.append('different_diagnostics')
    if any(evidence[side]['error_records'] for side in runs):
        reasons.append('diagnostics_need_manual_review')
    for side, run in runs.items():
        record = evidence[side]
        if 'issue' in run:
            reasons.append(side+'_'+run['issue'])
        if record['exit'] != 0 or not record['start_time_recorded']:
            reasons.append(side+'_process_evidence_missing_or_abnormal')
        if record['versions'] != ['4.6.2'] or record['setup_observer'] != 1:
            reasons.append(side+'_engine_or_observer_unknown')
        config=record['configuration']
        if (config['observer_count'] != 1 or config['sihai_count'] != int(side=='mod') or
                config['other_count'] or config['disabled_dlc_count'] or
                config['fullscreen'] != ['no'] or len(config['resolution']) != 1):
            reasons.append(side+'_configuration_requires_review')
        if record['setup_sihaiwater'] != int(side=='mod'):
            reasons.append(side+'_playset_mismatch')
    if evidence['base']['configuration']['resolution'] != evidence['mod']['configuration']['resolution']:
        reasons.append('different_resolution')
    if evidence['base']['sihai_log_effects'] != 0:
        reasons.append('base_has_sihai_output')
    v=evidence['mod']['register_versions']
    if len(v)!=1 or evidence['mod']['start_versions']!=v:
        reasons.append('candidate_registration_unconfirmed')
    if runs['base'].get('initial')!=runs['mod'].get('initial'):
        reasons.append('initial_cohort_mismatch')
    frames = [r['snapshots'] for r in runs.values()]
    same = sorted(frames[0].keys() & frames[1].keys())
    if frames[0].keys()!=frames[1].keys() or len(same)<2:
        reasons.append('unequal_or_short_coverage')
    if any((frames[0][s]['PHASE'],frames[0][s]['TIER']) !=
           (frames[1][s]['PHASE'],frames[1][s]['TIER']) for s in same):
        reasons.append('phase_or_tier_mismatch')
    if same:
        def profiles(snap):
            return Counter((row['AUTH'],tuple(sorted(row['ETHIC']))) for row in snap['rows'].values())
        if profiles(frames[0][same[0]]) != profiles(frames[1][same[0]]):
            reasons.append('different_initial_authority_or_ethics')
    result={'archive':evidence,'observations':runs,'review_reasons':reasons,
            'same_dates_only':same, 'paired_changes_by_date':{},
            'requires_manual_match':['game_rules','dlc','mods','user_actions','timing_and_exit']}
    # Keep diagnostic findings even if the two logs differ only in the
    # well-known duplicate key. Expose raw per-run views for review. Never
    # call a logged warning a clean run or use such a pair in coverage.
    unexplained = any(reason not in ('diagnostics_need_manual_review','different_diagnostics')
                      for reason in reasons)
    known_only = (set(evidence['mod_extra']) <= {'duplicate_ideological_strength_difficulty_bonus'}
                    and evidence['mod_extra'].get('duplicate_ideological_strength_difficulty_bonus',0)<=1
                    and not evidence['base_extra']
                    and set(evidence['base']['error_categories']) <= {'missing_mod_files'})
    if same and not unexplained and known_only:
        # Do not lump later orders (after the last common snapshot) into
        # the shared observation window, even when both menus exited cleanly.
        result['action_counts_through_last_frame']={
            side:dict(Counter(a['kind'] for a in run['actions'] if a['date']<=same[-1]))
            for side,run in runs.items()}
    # Only descriptive changes, even with clean logs. Per-country IDs and
    # site serials are deliberately never joined across separate runs.
    comparison = result['paired_changes_by_date'] if not reasons else {}
    if reasons and not unexplained and known_only:
        result['provisional_deltas_diagnostics_present'] = comparison
    if same and not unexplained and known_only:
        for stamp in same:
            a,b=[f[stamp]['summary'] for f in frames]
            comparison[stamp]={
                'countries':b['countries']-a['countries'],
                'medians':{k:b['medians'][k]-x if x is not None and b['medians'][k] is not None else None
                           for k,x in a['medians'].items()}}
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('archives',nargs='+',type=Path)
    args=parser.parse_args()
    result=[]
    for n,archive in enumerate(args.archives,1):
        try:
            result.append(pairs(archive,n))
        except (OSError,ValueError):
            parser.error(f'input {n}: missing or unreadable run archive')
    seeds={r['archive']['base']['world_specified_seed'][0] for r in result
           if r['archive']['paired_seed_record'] is True}
    print(json.dumps({'archive_world_seed_count':len(seeds), 'coverage':stage_evidence(result), 'pairs':result},ensure_ascii=False,indent=2))
    return 2 if any(r['review_reasons'] for r in result) else 0


if __name__ == '__main__':
    sys.exit(main())
