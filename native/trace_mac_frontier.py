"""Verify the normal Mac 4.6.2 outpost selection path on the local file only."""
import argparse
import mmap
import struct
from pathlib import Path

from trace_mac_orders import FleetImage, need, one


def contract(g):
    # Follow the registration of the seven expansion defines, not just
    # strings in the executable. Check both actual consumers independently.
    definitions = ('CUT_OFF_SYSTEM_PRIORITY', 'BORDERING_PRIORITY', 'RESOURCE_PRIORITY',
                   'COLONY_PRIORITY', 'BYPASS_PRIORITY', 'MIN_VALUE_FOR_HIGH_PRIO', 'RANDOM_AMOUNT')
    planner, select, ranking = 0xfbc2b0, 0xfbaac0, 0x104e3d8
    for i, part in enumerate(definitions):
        key = 'EXPANSION_' + part
        text = one(g.locations(key.encode() + b'\0', g.sections[b'__TEXT', b'__cstring']), key)
        store = 0x35ec388 + 16*i
        need({text, store} <= g.scan(0x39d8f4 + 32*i)[1] and
             store in g.scan(ranking if i < 5 else select)[1], key)
    need(ranking in g.edges(0xf36ce4) and ranking in g.edges(select)
         and select in g.edges(planner), 'distinct priority and final choice consumers')

    def call(pc, destination):
        need(destination in g.entries and
             g.word(pc) == (0x94000000 | (((destination-pc)//4) & 0x3ffffff)),
             'expected direct engine call')

    def check(pc, *words):
        need(all(g.word(pc+4*i) == w for i, w in enumerate(words)), 'unexpected outpost layout')

    # Only this job calls the picker. It consumes a CPlanet*, dispatches
    # through the planet's orbital component, and retains the original job.
    call(0xfbc424, select)
    check(0xfbc414, 0xaa1303e0, 0xaa1603e1, 0xaa1403e2, 0x52800003)
    check(0xfbb66c, 0xaa1803e0)
    call(0xfbab08, 0x1139c10)
    check(0x1139c10, 0xb9443800, 0xd65f03c0)
    check(0xfbafb0, 0xaa1403fc, 0xf8420f88, 0xf9404508)
    # Planet orbital (+32), virtual method 17, system reference +48+32.
    planet = g.table('7CPlanet')
    secondary = planet + 0x370
    need(g.word(secondary-16) == 0xffffffe0 and
         g.word(secondary-8) == g.word(planet-8), 'planet secondary interface')
    orbital = g.word(secondary+8*17)
    check(orbital, 0x91004000, 0x17eae404)
    check(0x111f50, 0xb9402008)
    check(0x111f74, 0xb9400809, 0x6b08013f)
    star = '19CHasStarFlagTrigger'
    need(g.method(star, 4) == g.method('15CHasCountryFlag', 4)
         and g.method(star, 32) == 0x234fb58, 'shared flag lookup')
    check(0x234fbf0, 0x911ac260)
    system_pool = 0x35aa848
    need(system_pool in g.scan(0x111f40)[1] & g.scan(0x5225e4)[1]
         and 0x35aa520 in g.scan(select)[1], 'planet / system resolution')

    # Both probes use the original return value verbatim. No candidate
    # reaches the last comparison without these two specific call sites.
    opening, last = 0x1136d0c, 0xf3fdec
    check(0xfbb10c, 0xaa1c03e0, 0xaa1903e1, 0x52800142, 0xd2800003)
    call(0xfbb11c, opening)
    check(0xfbb120, 0x34fff040)
    call(0xfbb134, ranking)
    call(0xfbb18c, 0x1049ea8)
    check(0xfbb190, 0x34ffecc0)
    call(0xfbb490, last)
    check(0xfbb494, 0x34000880)
    call(0xfbb520, 0x104b250)
    call(0xfbb5ec, 0x26d5004)
    check(0xfbb60c, 0xeb0802bf, 0x9a88c2a8, 0xf9000668, 0x9a98c298)
    # Only plain frame stores in these host registration prologues.
    # Claim evaluation, not forced ownership. Score follows the legal
    # candidate tests and is converted to AI demand family zero. A later
    # consumer compares that family before quoting an actual claim.
    claim = 0xf37180
    key = one(g.locations(b'MAX_CLAIM_DISTANCE\0', g.sections[b'__TEXT', b'__cstring']),
              'claim range')
    need({key, 0x35ec408} <= g.scan(0x39d9f4)[1] and 0x35ec408 in g.scan(0xf36138)[1]
         and 0x35a9f68 in g.scan(claim)[1] & g.scan(0x5cc14c)[1], 'claim actor and range')
    call(0xf3646c, 0x5cc14c)
    check(0x5cc15c, 0xb9562808)
    check(0x5cc180, 0xb9402009)
    check(0xf3652c, 0xaa1303e0, 0xaa1503e1)
    call(0xf36534, claim)
    check(0xf371b0, 0xb943a008)
    check(0xf36544, 0xb9400aa8, 0x12005d02)
    check(0xf36564, 0xaa1303e0, 0x52800001)
    check(0xf36574, 0x52802ca6, 0xd63f0100)
    check(0xfab9a8, 0xb940011b, 0x6b13037f)
    hooks = dict(outpostPick=select, outpostOpen=opening, outpostLast=last, claimScore=claim)
    for entry in hooks.values():
        need(all(g.word(entry+i) & 0xff4003e0 == 0xa90003e0 for i in (0, 4, 8)),
             'unexpected prologue')
    # The standard survey planner and its local sort are distinct from
    # the scripted-action fallback. Check the two argument lists, row
    # layout, consuming loop, validated command and subsequent submission.
    survey, order = 0xfbebd8, 0xfd2ff0
    check(0xfb9a04, 0xaa1303e1, 0xaa1503e2, 0xaa1603e3)
    call(0xfb9a10, survey)
    check(survey, 0x6db923e9, 0xa9016ffc, 0xa90267fa)
    check(0xfbebfc, 0xaa0303f6)
    check(0xfbec04, 0xaa0103f4)
    check(0xfbecb0, 0xf900013b, 0xb9000928)
    check(0xfbeef8, 0x8b34511a)
    check(0xfbef30, 0xd10283a2, 0xf85483a0, 0xaa1a03e1, 0xaa1803e3, 0xaa1903e4, 0xaa1b03e5)
    call(0xfbef48, order)
    check(order, 0xa9ba6ffc, 0xa90167fa, 0xa9025ff8)
    check(0xfd303c, 0xb85f82a8, 0xb9400a69, 0x6b09011f, 0x54fffe6d)
    check(0xfbefcc, 0xf868693a)
    call(0xfbf3ac, 0x1c919c)
    check(0xfbf39c, 0xf85383a1, 0xaa1a03e2)
    need(g.has_type(0x1c919c, '32CFleetSurveyDepositHolderCommand'), 'system survey command')
    check(0x1c91c8, 0xb9403028)
    check(0x1c91d4, 0xb9001c08)
    check(0x1c91f4, 0xb9400848, 0xb9003008)
    call(0xfbf3b8, 0x1c97a0)
    check(0xfbf428, 0xb9003028)
    call(0xfbf438, 0xf32f40)
    # Fleet flag namespace: follow the trigger's scope bit through the
    # actual dispatch table, then verify the fleet ID and container.
    check(g.method('13CHasFleetFlag', 15), 0x52800800)
    check(g.method('13CHasFleetFlag', 32), 0xaa0103e0, 0x1787c771)
    check(0x52a408, 0xd1000509, 0xf100fd3f, 0x54000e68, 0x90014e0a,
          0x9105d94a, 0x1000008b, 0x7869794c, 0x8b0c096b, 0xd61f0160)
    need(0x2eea176 in g.scan(0x52a250)[1] and
         0x52a42c + 4 * (g.word(0x2eea176 + 63*2) & 65535) == 0x52a970,
         'fleet flag scope dispatch')
    check(0x52a978, 0x90018408, 0x91194108)
    check(0x52a9ac, 0xb940310a)
    check(0x52a9c4, 0x91122100)
    hooks.update(surveyPlan=survey, surveySort=order)
    return dict(**hooks, claimReturn=0xf36538, outpostPickReturn=0xfbc428, outpostOpenReturn=0xfbb120,
                outpostLastReturn=0xfbb494, planet=planet, orbital=secondary,
                planetPool=0x35aa520, systemPool=system_pool, systemTable=g.table('15CGalacticObject'),
                fleetTable=g.table('6CFleet'), surveyPlanReturn=0xfb9a14, surveySortReturn=0xfbef4c,
                fleetPool=0x35aa650, fleetFlags=0x488), hooks


def write(g, output):
    fields, hooks = contract(g)
    if output:
        with output.open('x', encoding='ascii') as out:
            for key, value in fields.items():
                out.write(f'inline constexpr std::uintptr_t {key} = {value:#x};\n')
            for name, entry in hooks.items():
                sig = ','.join(map(str, g.image[g.base+entry:g.base+entry+12]))
                out.write(f'inline constexpr std::uint8_t {name}Signature[12] = {{'+sig+'};\n')
    print('Verified expansion, claims and normal survey selection, fleet flags, ranked rows and survey request.')
    print('File evidence only. No callback, dispatch, spending or construction observed.')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('executable', type=Path)
    parser.add_argument('--out', type=Path)
    args = parser.parse_args()
    try:
        with args.executable.open('rb') as f, mmap.mmap(f.fileno(), 0, access=mmap.ACCESS_READ) as data:
            write(FleetImage(data), args.out)
    except (ValueError, OSError, IndexError, KeyError, struct.error) as exc:
        parser.exit(1, f'Unconfirmed: {exc}\n')
