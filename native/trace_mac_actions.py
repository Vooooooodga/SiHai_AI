"""Check the installed Mac AI request inbox, without running any game code.

An RTTI match labels a class, not an AI policy. A static path means at
most that one caller has code referring to that class and to the inbox.
"""
import argparse
import mmap
import struct
from collections import Counter
from pathlib import Path

from trace_mac_orders import FleetImage, need


# Never use this table as permission to issue any command.
DOMAINS = {
    "frontier": "FleetBuildOrbitalStation FleetSurveyDepositHolder FleetColonizePlanet",
    "war": "AddSystemClaim RemoveSystemClaim AIPrepareWar StartProxyWar",
    "relations": "DiploActionPropose DiploActionRespond",
    "intelligence": "CreateEspionageOperation DestroyEspionageOperation",
    "navy": "ReinforceFleet SendFleetToLocation FollowFleet FleetCancelOrders",
}


def direct(g, pc, dest):
    need(dest in g.entries and g.word(pc) == 0x94000000 | (((dest-pc)//4) & 0x3ffffff),
         'direct AI handoff')


def contract(g):
    entry, append = 0xf32f40, 0xf4c008
    need(entry in g.edges(g.method('10CCountryAI', 10)), 'country AI ownership')
    direct(g, 0xf32fac, append)
    direct(g, 0xfabc00, entry)
    direct(g, 0xfbcae8, entry)
    need(g.has_type(0xfab860, '22CAddSystemClaimCommand') and
         g.has_type(0xfbc2b0, '32CFleetBuildOrbitalStationCommand'), 'claim and orbital issuers')
    need(all(g.word(p) == expected for p, expected in (
        (0xf32f54, 0xaa0103f3), (0xf32f74, 0xf9400268), (0xf32f80, 0xd2800001),
        (0xf32fa0, 0x9114e280), (0xf32fa4, 0xb9454e81), (0xf32fa8, 0x910063e2),
        (append, 0xa9ba6ffc), (append+4, 0xa90167fa), (append+8, 0xa9025ff8),
        (append+28, 0xaa0203f5), (append+40, 0x29426408),
        (0xf4c0c0, 0xf9400668), (0xf4c0c8, 0xf94002a9), (0xf4c0cc, 0xf82b6909),
        (0xf4c0d0, 0x1100072a), (0xf4c0d4, 0xb900166a),
        (0xf4c158, 0xf9400668), (0xf4c15c, 0x8b180d00))),
        'locked inbox destination, item and returned slot')
    # Claim payer/system, orbital fleet/target/type. The special type 10
    # identifies an outpost, not a mine or research station.
    direct(g, 0xfaba00, 0x15d438)
    direct(g, 0xfbca5c, 0x1c611c)
    direct(g, 0xfbca30, 0x1139464)
    direct(g, 0xfbca3c, 0x113943c)
    need(all(g.word(p) == expected for p, expected in (
        (0x15d464, 0xb9402028), (0x15d468, 0xb9001c08), (0x15d470, 0xb9400848),
        (0x15d474, 0x29040c08), (0xfbc438, 0x52800148), (0xfbc440, 0x1a971117),
        (0x1c6140, 0x2903041f), (0x1c6154, 0xf9400448), (0x1c6158, 0xf9001408),
        (0x1c6164, 0x3900d003), (0x1c6788, 0xb9401ea8), (0x1c67ac, 0xb94032c9))),
        'orbital and claim identifiers')
    # Locate all direct callers. Do not infer authority from a button,
    # a command copy constructor or an identical translated class name.
    callers = set()
    at = iter(g.functions)
    owner = next(at)
    end = next(at)
    view = memoryview(g.image)[g.base+g.lo:g.base+g.hi]
    for i, (opcode,) in enumerate(struct.iter_unpack('<I', view)):
        if opcode >> 26 != 0x25:
            continue
        pc = g.lo + 4*i
        if pc + 4*((opcode & 0x1ffffff)-(opcode & 0x2000000)) != entry:
            continue
        while end <= pc:
            owner, end = end, next(at, g.hi)
        callers.add(owner)
    need(0xfab860 in callers and 0xfbc2b0 in callers, 'AI issuers')
    shared = Counter()
    for f in callers:
        # Only direct references and one direct callee. No conclusions
        # from the absence of a path through virtual or indirect calls.
        points = set(g.scan(f)[1])
        for e in set(g.edges(f)) - {entry}:
            points.update(g.scan(e)[1])
        shared.update(points)
    entries = []
    for domain, names in DOMAINS.items():
        for name in names.split():
            label = 'C'+name+'Command'
            vt = g.table(str(len(label))+label)
            entries.append((vt, domain, name, bool(shared[vt] or shared[vt-16])))
    need(len(entries) == len({r[0] for r in entries}), 'unique command classes')
    return append, entries


def inspect(g, output):
    append, items = contract(g)
    print('Class labels:', len(items), 'domains:',len(DOMAINS))
    for d in DOMAINS:
        print(d, 'near handoff:', ', '.join(name for _,domain,name,hit in items if domain==d and hit) or 'unknown')
    print('References only. Not evidence of execution, control, intent or payment.')
    if output:
        with output.open('x', encoding='ascii') as out:
            sig = ','.join(map(str, g.image[g.base+append:g.base+append+12]))
            out.write(f'inline constexpr std::uintptr_t appendAI = {append:#x}, appendReturn = 0xf32fb0;\n')
            out.write('inline constexpr std::uint8_t appendSignature[12] = {'+sig+'};\n')
            out.write('struct Class { std::uintptr_t id; const char* domain; const char* name; };\n')
            out.write('inline constexpr Class commands[] = {\n')
            for vt, domain, name, _ in sorted(items):
                out.write(f'    {{{vt:#x}, "{domain}", "{name}"}},\n')
            out.write('};\n')


if __name__ == '__main__':
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('game',type=Path)
    p.add_argument('--out',type=Path)
    args = p.parse_args()
    try:
        with args.game.open('rb') as f, mmap.mmap(f.fileno(),0,access=mmap.ACCESS_READ) as image:
            inspect(FleetImage(image),args.out)
    except (ValueError, KeyError, IndexError, OSError, struct.error) as e:
        p.exit(1,f'Unconfirmed: {e}\n')
