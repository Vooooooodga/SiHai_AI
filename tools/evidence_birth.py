"""Correlate isolation logs, never equate a clock time or display name with an ID."""
from collections import Counter, defaultdict
import re


PHASES = {'start': '开局', 'created': '建国', 'changed': '国家类型改变'}
STAMP = re.compile(r'^\[(\d\d:\d\d:\d\d)\]')
ERROR = re.compile(
    r'^\[(\d\d:\d\d:\d\d)\]\[component\.cpp:\d+\]: Country (.+?) cannot build any '
    r'component in the component set (\w+) for design Temp .+? and size (\w+)$')
BIRTH = re.compile(r'SIHAI163 BIRTH (start|created|changed)(_d14)? (\w+) (yes|no|[01]{2}) country=(.+)')


def _rows(path):
    with path.open('rb') as stream:
        for line in stream:
            if line.endswith(b'\n'):
                yield line.decode('utf-8', errors='replace').rstrip('\r\n')


def _timeline(game):
    error = game.with_name('error.log')
    if (game.name != 'game.log' or game.parent.is_symlink() or
            any(p.is_symlink() or not p.is_file() for p in (game, error))):
        return ['未找到可核对的同目录游戏日志与错误日志。']
    # Only use the root diagnostic. country.cpp prints the template failure again.
    failures = defaultdict(Counter)
    for line in _rows(error):
        match = ERROR.fullmatch(line)
        if match:
            clock, name, component, hull = match.groups()
            failures[clock, name][hull + '/' + component] += 1
    if not failures:
        return ['未读到完整的临时设计缺部件记录，不能据此推断所有设计可用。']
    starts, world, related = [], [], defaultdict(set)
    times = {t for t, _ in failures}
    previous = ''
    monotone = True
    for line in _rows(game):
        stamp = STAMP.match(line)
        if not stamp:
            continue
        now = stamp[1]
        monotone &= now >= previous
        previous = now
        if 'Generating World!' in line:
            world.append(now)
        if '. SIHAI START ' in line or '. SIHAI NATIVE RESUME ' in line:
            starts.append((now, '. SIHAI START ' in line))
        if now in times and ('. SIHAI86 PERSONALITY created ' in line or '. SIHAI163 BIRTH ' in line):
            date = re.search(r'\[(\d+\.\d+\.\d+)\] Log effect,', line)
            if date:
                related[now].add(date[1])
    single = monotone and len(starts) == 1 and starts[0][1]
    out = []
    for (clock, name), items in list(failures.items())[:12]:
        context = '无可归属的建国记录'
        if not single:
            context = '存在读档、多个起点或时钟不连续，不跨段关联'
        elif len(world) == 1 and world[0] <= clock < starts[0][0]:
            context = '世界生成日志之后、四海开局日志之前'
        elif related[clock]:
            context = '同一秒有国家观察记录（' + '、'.join(sorted(related[clock])) + '），无法据此确定身份'
        details = '，'.join(f'{key} ×{n}' for key, n in sorted(items.items()))
        out.append(f'{clock}　{name}　{details}。{context}。')
    if len(failures) > 12:
        out.append(f'另有 {len(failures)-12} 组记录，详见本轮 error.log。')
    return out


def _setbacks(rows):
    labels={'debit':'执行原扣减','held':'保护后回读 1','low':'原进度不超过 1，未扣减',
            'mismatch':'保护后未读到 1','fail':'进入原有失败处理'}
    seen=Counter()
    for _,msg in rows:
        match=re.fullmatch(r'SIHAI282 PROGRESS (fircon\.2625|fircon\.2630|primitivesexpanded\.224|upstream) '
                           r'(debit|held|low|mismatch|fail) (?:country=.+|no_owner)',msg)
        if match and (match[1]=='upstream')==(match[2]=='fail'):
            seen[match[1],match[2]]+=1
    return [f'前太空科技进度　{key}　{labels[kind]} {n} 次。' for (key,kind),n in sorted(seen.items())]


def report(rows, game=None):
    out = _timeline(game) if game is not None else []
    out.extend(_setbacks(rows))
    groups = defaultdict(dict)
    bad = set()
    for day, msg in rows:
        hit = BIRTH.fullmatch(msg)
        if not hit:
            continue
        phase, delayed, key, value, name = hit.groups()
        case = (day, phase, bool(delayed), name)
        if key in groups[case] or '[' in name or ']' in name:
            bad.add(case)
        groups[case][key] = value
    if not groups:
        return out + ['未见建国科技快照，不能还原临时设计生成当刻的资格。']
    counts, details = Counter(), []
    followups = Counter()
    names = set()
    for case, values in groups.items():
        day, phase, later, name = case
        fields = [values.get(key) for key in ('fission', 'thrusters')]
        traits = [values.get(k) for k in ('bio', 'ai', 'separatist')]
        if case in bad or any(v not in ('no', 'yes') for v in fields + traits):
            counts['incomplete'] += 1
            continue
        tech = ''.join('1' if v == 'yes' else '0' for v in fields)
        if not later:
            counts['first'] += 1
            counts['missing'] += tech != '11'
            counts['not_due'] += day + 14 > rows[-1][0]
            continue
        # The scheduled event carries both initial bits even if the country
        # changes its name. Do not join two separate events using a name.
        before = values.get('initial')
        if before not in ('00', '01', '10', '11'):
            counts['incomplete'] += 1
            continue
        counts['later'] += 1
        followups[phase] += 1
        names.add(name)
        counts['recovered'] += before != '11' and tech == '11'
        counts['still_missing'] += tech != '11'
        if before != '11' or tech != '11':
            y, offset = divmod(day, 360)
            m, d = divmod(offset, 30)
            kind = '生物舰' if traits[0]=='yes' else '非生物舰'
            role = '分离起源' if traits[2]=='yes' else '其他起源'
            details.append(f'{y}.{m+1:02}.{d+1:02}　{name}　{PHASES[phase]}后 14 天　{before} → {tech}　复查时{kind}、{role}')
    out.append(f'四海启动标记后可区分的即时快照 {counts["first"]} 次，其中科技不全 {counts["missing"]} 次，'
               f'尚未到复查日 {counts["not_due"]} 次。不完整或有歧义 {counts["incomplete"]} 组。')
    if counts['later']:
        phases = '、'.join(f'{label} {followups[key]}' for key, label in PHASES.items())
        out.append(f'14 天复查 {counts["later"]} 次（{phases}），涉及 {len(names)} 个显示名。'
                   f'从缺失到齐全 {counts["recovered"]} 次，复查仍有缺项或新缺项 {counts["still_missing"]} 次。'
                   '同一国家可能多次复查。每次复查自带起始科技记录，不要求即时快照逐条可见。')
    else:
        out.append('尚未读到完整的 14 天复查。')
    if details:
        out.append('首位代表裂变能源，次位代表化学推进器，1 表示已拥有。最多列 12 条。')
        out.extend(details[:12])
    out.append('记录的是事件执行时的科技。起始事件可能晚于设计生成，科技齐全也不能保证具体部件可选。')
    return out
