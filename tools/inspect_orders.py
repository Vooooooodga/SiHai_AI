"""Compare two explicitly named, authorized local test saves. No file discovery.

Install in a Mac test directory's inspect/ beside review_decisions.py.
The two files must be made in one new test run during one marked encounter.
Only the local C++ reader sees their gamestate. Never feed results to the AI.
"""
import argparse
import os
import re
import stat
import subprocess
from contextlib import ExitStack
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZIP_STORED, BadZipFile, ZipFile
from zlib import error as CompressionError

from review_decisions import date, read_campaign


LIMIT = 256 * 1024 * 1024


def require(condition, reason):
    if not condition:
        raise ValueError(reason)


def day_number(text):
    require(re.fullmatch(r'[0-9]{1,6}\.[0-9]{1,2}\.[0-9]{1,2}', text), '日期格式应为年.月.日')
    y, m, d = map(int, text.split('.'))
    require(y and 1 <= m <= 12 and 1 <= d <= 30, '游戏日期不合法')
    return 360*y + 30*(m-1) + d-1


def samples(log, edition):
    _, records, _ = read_campaign(log, require_new_trial=True)
    require(records[0][1] == 'SIHAI START 1.1.0 single player',
            '只接受一个完整的新局日志段，不能跨读档、截断或缺少逐项观察标记')
    require([s for _, s in records if s.startswith('SIHAI COLLECTION ')] == [edition],
            '本轮合集与观察工具版本不同')
    prefix = 'SIHAI136 FLEET '
    ready = False
    cases = {}
    active = None
    for day, message in records:
        if not message.startswith(prefix):
            continue
        action = message[len(prefix):]
        if action == 'ready':
            require(not ready, '舰队观察标记重复')
            ready = True
        elif action in ('open', 'refit'):
            require(ready and active is None and day not in cases, '重叠或未登记的观察段')
            active = day
            cases[day] = [action, day + 180]
        elif action in ('close', 'refit_close', 'invalid'):
            if active is None:
                continue
            item = cases[active]
            if action == 'invalid' or (action == 'refit_close') != (item[0] == 'refit'):
                item[1] = active
            else:
                item[1] = min(item[1], day)
            if action != 'invalid':
                active = None
    require(ready, '缺少舰队观察标记')
    return cases, records[-1][0]


def matching_window(report, windows, baseline):
    # Read only the two date/phase lines authored by the native reader.
    spans = re.findall(r'^差分 ([0-9.]+) 至 ([0-9.]+)，相隔 [0-9]+ 天。', report, re.M)
    phases = re.findall(r'^(战后选择补造|战损)时取样。', report, re.M)
    require(len(spans) == 1 and len(phases) == (1 if baseline else 2)
            and len(set(phases)) == 1, '无法独立核对两份取样日期或阶段')
    earlier, later = map(day_number, spans[0])
    require(0 < later - earlier <= 180, '两份记录的日期不在同一观察范围内')
    expected = 'open' if phases[0] == '战损' else 'refit'
    matches = [start for start, (kind, end) in windows.items()
               if kind == expected and start <= later < end
               and (earlier < start if baseline else start <= earlier)]
    require(len(matches) == 1 and (not baseline or expected == 'open'),
            '日期与本轮日志未对应到同一个有效观察段，停止关联')
    return matches[0]


def part(name):
    require(name not in ('', '.', '..') and '/' not in name and '\\' not in name
            and not any(ord(c) < 32 for c in name), '请分别指定本轮目录名、战局子目录名和文件名')
    return name


def identity(f):
    info = os.fstat(f.fileno())
    require(stat.S_ISREG(info.st_mode) and info.st_nlink == 1, '只读普通的独立测试文件')
    return info.st_dev, info.st_ino, info.st_size, info.st_mtime_ns, info.st_ctime_ns


def snapshot(f, original):
    require(0 < original[2] <= LIMIT + 8 * 1024 * 1024, '测试文件尺寸异常')
    with ZipFile(f) as archive:
        records = [e for e in archive.infolist() if e.filename == 'gamestate']
        require(len(records) == 1, '需要唯一的 gamestate')
        entry = records[0]
        require(entry.compress_type in (ZIP_STORED, ZIP_DEFLATED) and not entry.flag_bits & 1
                and 0 < entry.file_size <= LIMIT, '无法读取这种游戏状态格式或状态超过 256 MiB')
        with archive.open(entry) as stream:
            text = stream.read(LIMIT+1)
        require(len(text) == entry.file_size and b'\0' not in text, '需要完整的非二进制游戏状态')
    require(identity(f) == original, '读取期间测试记录发生变化')
    return text


def inspect(base, args):
    require(re.fullmatch(r'Test\.[a-zA-Z0-9]{8}', args.run), '请选择本轮启动器打印的 Test 目录名')
    runs = base.parent/'SihaiAI_110_Runs'
    trial = runs/args.run
    log = trial/'user/logs/game.log'
    require(log.resolve(strict=True) == log and not (trial/'start.txt').is_symlink(),
            '本轮入口或日志路径含链接')
    started = (trial/'start.txt').stat().st_mtime_ns
    require(log.stat().st_mtime_ns >= started, '日志早于本轮启动')
    stage = base/'profile/mod/sihai_collection_462/events/sihai_start.txt'
    headers = set(re.findall(r'log = "(SIHAI COLLECTION 1\.1\.0 RC\d+)"',stage.read_text(encoding='utf-8-sig')))
    require(len(headers) == 1, '测试工具缺少唯一的合集编号')
    edition = headers.pop()
    windows, last = samples(log, edition)
    if args.pair is None:
        live = [(s, k, e) for s, (k, e) in windows.items() if s <= last < e]
        print('最后完整日志日期', date(last), '，实际游戏可能更晚。')
        for start, kind, end in live:
            print('战损' if kind == 'open' else '战后补造',date(start),'起，第二份须早于',date(end))
        if not live:
            print('日志末尾没有可用的观察段。')
        return 0 if live else 3

    require(any(s < e for s, (_, e) in windows.items()), '没有可用的舰队观察段')
    campaign, *names = map(part, args.pair)
    require(all(n.endswith('.sav') for n in names), '只接受手动指定的两份 .sav 测试记录')
    reader = base/'sihai-fleet-state'
    require(reader.is_file() and not reader.is_symlink(), '缺少本轮状态读取器')
    with ExitStack() as stack:
        directory = None
        for folder in (runs, args.run, 'user', 'save games', campaign):
            directory = os.open(folder, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW, dir_fd=directory)
            stack.callback(os.close, directory)
        handles = [stack.enter_context(os.fdopen(os.open(n, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK,
                                                         dir_fd=directory),'rb')) for n in names]
        a, b = map(identity, handles)
        require(a[:2] != b[:2] and started <= a[3] <= b[3], '两份记录重复、顺序不符或早于本轮启动')
        first, second = (snapshot(f, info) for f, info in zip(handles, (a, b)))
        require(list(map(identity,handles)) == [a, b], '两份记录未保持不变')

    command = [str(reader), '--diff'] + (['--before-loss'] if args.before_loss else [])
    result = subprocess.run(command, input=first+b'\0'+second, capture_output=True, env={'LC_ALL':'C'})
    require(result.returncode in (0, 3), '读取器未确认版本、身份或记录结构，未关联订单')
    output = result.stdout.decode('utf-8')
    sample = matching_window(output, windows, args.before_loss)
    print(edition, '，本轮观察起点',date(sample))
    print(output, end='')
    return result.returncode


def main():
    parser = argparse.ArgumentParser(description='隔离新局造舰观察。默认只查本轮日志，不访问存档目录。')
    parser.add_argument('run', help='入口打印的 Test.XXXXXXXX 目录名')
    parser.add_argument('--pair',nargs=3,metavar=('战局子目录','前份.sav','后份.sav'),
                        help='仅在用户允许后指定本轮的两份手动测试记录')
    parser.add_argument('--before-loss',action='store_true',help='前份来自首次取样之前，后份在战损观察期内')
    args = parser.parse_args()
    if args.before_loss and not args.pair:
        parser.error('--before-loss 需要两份测试记录')
    try:
        return inspect(Path(__file__).resolve().parents[1], args)
    except ValueError as exc:
        print('停止核对。',exc)
    except (OSError, BadZipFile, EOFError, CompressionError, NotImplementedError):
        print('本轮文件不可读、归档未完成或格式不支持。')
    return 2


if __name__ == '__main__':
    raise SystemExit(main())
