"""Replay the monthly voter and check the 4.6.2 joined log spelling.

python3 -IB tools/check_modes286.py [GENERATED_MOD ...] [--log game.log]
Synthetic balances are boundary tests, never estimates of historic stocks.
"""
from argparse import ArgumentParser
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
from check_mode264 import DEFAULT, GOODS, Replay
from prepare_dpe46 import need
from review_decisions import read_campaign, stability


def replay(mod):
    r = Replay(mod)
    for good in GOODS:
        r.start()
        weak = {good: (400, -100)}
        acute = {good: (200, -100)}
        need([r.tick(**weak) for _ in range(2)] == [0, 3], 'No sustained shortage')
        need([r.tick() for _ in range(2)] == [3, 3] and r.live('sh_mode30_calm'),
             'Recovery missed first clear month')
        need(r.tick(**weak) == 3 and not r.live('sh_mode30_calm'),
             'A renewed warning must invalidate the first clear reading')
        need([r.tick() for _ in range(3)] == [3, 3, 0], 'Recovery never ended')

        r.start()
        r.facts['is_at_war'] = True
        need(r.tick(**weak) == 5 and r.tick(**acute) == 6, 'War blocked acute shortage')
        need(r.tick(**weak) == 6 and r.live('sh_mode30_calm'), 'Expected first war clear')
        # A real mid-month alarm interrupts the release, but another
        # non-monthly check must not count as a new recovery observation.
        r.day += 14
        r.until['sh_ground_alert'] = r.day + 1
        r.run('sh_basic34_tick')
        r.day += 1
        r.run('sh_basic34_tick')
        need(r.mode == 6 and not r.live('sh_mode30_calm'), 'Off-cycle release')
        r.day += 15
        r.run('sh_mode30_tick')
        need(r.mode == 6 and r.tick(**weak) == 5 and r.live('sh_mode30_sustained'),
             'A four-month wartime deficit is not a two-month alarm')
        need(r.tick(**acute) == 6, 'Renewed two-month risk was ignored')


def trace():
    def report(warning, notice, who='A'):
        return '\n'.join(stability([
            (1, 'SIHAI270 WATCH ready'), (1, 'SIHAI MASTER develop A'),
            (31, 'SIHAI264 SHORTAGE repeat'+warning+' country='+who),
            (31, 'SIHAI270 VOID inquiry'+notice+' '+who),
            (31, 'SIHAI MASTER recover A'), (121, 'SIHAI MASTER develop A')]))

    canonical = report('=energy', ' 3')
    need('能量币连续告警' in canonical and '撤销等待情报的复议' in canonical,
         'No actor-level attribution')
    need(report('energy$', '3$') == report('=energy$', ' 3$') == canonical,
         'Dropped joined macro in trace')
    for warning, notice, actor in [('energy', '3', 'A'), ('energy$', '3$', 'B'),
                                   ('energy$', '3$', '[This.GetName]')]:
        wrong = report(warning, notice, actor)
        need('能量币连续告警' not in wrong and '撤销等待情报的复议' not in wrong,
             'Malformed or foreign report counted for A')


if __name__ == '__main__':
    parser = ArgumentParser(description=__doc__)
    parser.add_argument('mods', type=Path, nargs='*')
    parser.add_argument('--log', type=Path)
    args = parser.parse_args()
    trace()
    for root in [DEFAULT] + args.mods:
        replay(root)
    print('PASS: joined log markers, recovery interruption, wartime shortage and new alarm')
    if args.log:
        _, rows, _ = read_campaign(args.log)
        print('\n'.join(stability(rows)))
