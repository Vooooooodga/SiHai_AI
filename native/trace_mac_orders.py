"""Read-only call-path check for Stellaris 4.6.2 (9281), Mac arm64.

Checks the actual installed file, never a running process. Does not load code,
call the game, print positions, or infer that a call happened in a campaign.
"""
import argparse
import bisect
import mmap
import struct
from functools import lru_cache
from pathlib import Path
from uuid import UUID


def need(ok, why):
    if not ok:
        raise ValueError(why)


def one(items, label):
    items = set(items)
    need(len(items) == 1, f"{label}: {len(items)} candidates")
    return items.pop()


class FleetImage:
    def __init__(self, image):
        self.image = image
        magic, count = struct.unpack_from(">II", image)
        need(magic == 0xCAFEBABE and count <= 8, "expected universal binary")
        self.base, size = one(
            ((off, n) for i in range(count)
             for cpu, _, off, n, _ in [struct.unpack_from(">5I", image, 8 + i * 20)]
             if cpu == 0x0100000C), "arm64 slice")
        need(self.base + size <= len(image) and self.word(0) == 0xFEEDFACF, "truncated image")
        cursor = 32
        starts = None
        build = None
        self.sections = {}
        for _ in range(self.word(16)):
            tag, length = self.word(cursor), self.word(cursor+4)
            need(length >= 8 and cursor + length <= size, "load command")
            if tag == 0x19:  # LC_SEGMENT_64
                for i in range(self.word(cursor+64)):
                    offset = self.base + cursor + 72 + 80*i
                    name, seg, _, n, pos = struct.unpack_from("<16s16sQQI", image, offset)
                    self.sections[seg.strip(b"\0"), name.strip(b"\0")] = (pos, pos+n)
            if tag == 0x1B:
                p = self.base + cursor + 8
                build = UUID(bytes=image[p:p+16])
            if tag == 0x26:
                starts = (self.word(cursor+8), self.word(cursor+12))
            cursor += length
        need(str(build) == "7187791d-5227-3b7c-a4d1-e39760ed1da2", "different game build")
        need(starts and sum(starts) <= size, "function boundaries unavailable")
        self.lo, self.hi = self.sections[b"__TEXT", b"__text"]
        self.data = self.sections[b"__DATA_CONST", b"__const"]
        self.functions = []
        previous = value = shift = 0
        for i in range(starts[0], sum(starts)):
            byte = image[self.base+i]
            value |= (byte & 127) << shift
            if byte >= 128:
                shift += 7
                need(shift <= 35, "invalid function boundary")
            elif value:
                previous += value
                self.functions.append(previous)
                value = shift = 0
            else:
                break
        self.entries = set(self.functions)

    def word(self, pos):
        return struct.unpack_from("<I", self.image, self.base + pos)[0]

    def locations(self, pattern, bounds):
        start, stop = bounds
        p = self.base + start
        while True:
            p = self.image.find(pattern, p, self.base+stop)
            if p < 0:
                return
            yield p-self.base
            p += 1

    def references(self, value):
        # This build uses image-relative chained pointers. Count aligned
        # references only in the immutable metadata section.
        return (p for p in self.locations(struct.pack("<I", value), self.data)
                if p % 8 == 0 and self.word(p+4) & 0x8000000F == 0)

    @lru_cache(None)
    def table(self, name):
        where = self.sections[b"__TEXT", b"__const"]
        # A pointer type may end with the same bytes as its pointee.
        # Demand an actual RTTI reference to the start of the requested name.
        strings = self.locations(name.encode()+b"\0", where)
        typeinfo = one((p for s in strings for p in self.references(s)), name + " RTTI") - 8
        return one((p+8 for p in self.references(typeinfo)
                    if self.word(p-8) == self.word(p-4) == 0
                    and self.word(p+8) in self.entries), name + " primary table")

    def method(self, name, slot):
        entry = self.word(self.table(name) + slot*8)
        need(entry in self.entries, name + " method")
        return entry

    @lru_cache(None)
    def scan(self, entry):
        # Keep direct local branches and adjacent page-relative references.
        # Unresolved indirect calls stay unknown.
        if entry not in self.entries:
            return (), frozenset()
        stop = self.functions[bisect.bisect_right(self.functions, entry)]
        pages, refs, edges = {}, set(), []
        for p in range(entry, stop, 4):
            w = self.word(p)
            if w & 0x7c000000 == 0x14000000:
                dest = p + ((w & 0x1ffffff) - (w & 0x2000000)) * 4
                if dest in self.entries and dest != entry:
                    edges.append(dest)
            dst, src = w & 31, w >> 5 & 31
            if w & 0x9f000000 == 0x90000000:
                delta = (w >> 3 & 0x1ffffc) | (w >> 29 & 3)
                delta -= 0x200000 if delta & 0x100000 else 0
                pages[dst] = ((p & ~4095) + delta * 4096, p)
            elif w & 0xffc00000 == 0x91000000 and src in pages:
                base, last = pages[src]
                if p-last <= 24:
                    value = base + (w >> 10 & 4095)
                    refs.add(value)
                    pages[dst] = value, p
                else:
                    pages.pop(dst, None)
            elif w & 0x7c000000 == 0x14000000:
                pages.clear()
            else:
                pages.pop(dst, None)
        return tuple(edges), frozenset(refs)

    def edges(self, entry):
        return self.scan(entry)[0]

    def has_type(self, entry, name):
        # Two constructor arms may share the final address-point adjustment.
        table = self.table(name)
        return bool({table, table-16} & self.scan(entry)[1])

    def mentions(self, entry, token):
        bounds = self.sections[b"__TEXT", b"__cstring"]
        return any(pos in self.scan(entry)[1]
                   for pos in self.locations(token.encode()+b"\0", bounds))

    def functions_of_size(self, low, high):
        return (p for p, q in zip(self.functions, self.functions[1:])
                if self.lo <= p < self.hi and low <= (q-p)//4 <= high)

    def accesses(self, entry, op, scale, register=None):
        # Compare field uses in the same build, without assuming object offsets.
        stop = self.functions[bisect.bisect_right(self.functions, entry)]
        return {(w >> 10 & 4095) * scale for p in range(entry, stop, 4)
                for w in (self.word(p),) if w >> 22 == op >> 22
                and (register is None or w & 31 == register)}


def crosscheck_dispatch(g, button, handoff):
    # Corroborate the pending command vector against CCountryAI's destructor.
    destructor = one(g.edges(g.method("10CCountryAI", 0)), "country AI destructor")
    need(g.has_type(destructor, "9CPdxArrayIP8CCommandiE"), "country command array")
    length = one(g.accesses(handoff, 0xb9400000, 4, 1)
                 & g.accesses(destructor, 0xb9000000, 4, 31), "pending length")
    container = one({n for n in g.accesses(handoff, 0x91000000, 1, 0)
                     if n + 20 == length and n in g.accesses(destructor, 0xf9000000, 8)},
                    "command vector")
    dispatcher = g.edges(button)[-1]
    drain = one((x for x in g.functions_of_size(16, 32)
                 if length in g.accesses(x, 0xb9400000, 4)
                 and length in g.accesses(x, 0xb9000000, 4, 31)
                 and container + 8 in g.accesses(x, 0xf9400000, 8)
                 and g.edges(x) == (dispatcher,)), "command batch")
    batch = one((x for x in g.functions_of_size(110, 160) if drain in g.edges(x)),
                "country iteration")
    one((x for x in g.functions_of_size(1100, 1400)
         if batch in g.edges(x) and g.mentions(x, "It is a new day: ")), "game tick")
    print("Game tick -> country batch -> same dispatcher as the fleet button.")


def crosscheck_command_lifetime(g, queue, execute):
    # Field roles corroborated on this build. These are different virtual
    # methods even when they all read the same owned buildable.
    destroy, copy, write, read = (g.method(queue, i) for i in (1, 13, 21, 22))
    # The original stack temporary uses slot 0. Slot 1 additionally
    # releases the outer allocation and may not be paired with delete.
    temporary = g.method(queue, 0)
    need(all(g.word(temporary+i) == g.word(destroy+i) == w
             for i, w in ((28, 0xf9401000), (60, 0xf9400508), (64, 0xd63f0100)))
         and g.word(temporary+80) == 0xd65f03c0
         and g.word(destroy+80) >> 26 == 5, "separate temporary and deleting destructors")
    need(len({destroy, copy, write, read, execute}) == 5, "queue command roles")
    fields = g.accesses(write, 0x91000000, 1, 2)
    need(len(fields) == 2 and fields == g.accesses(read, 0x91000000, 1, 1)
         and fields <= g.accesses(execute, 0xb9400000, 4), "country and queue fields")
    payload = one(set.intersection(*(g.accesses(x, 0xf9400000, 8, 0)
                                     for x in (destroy, copy, write, read))),
                  "command payload read")
    need(payload in g.accesses(read, 0xf9000000, 8)
         and payload in g.accesses(copy, 0xf9000000, 8)
         and payload in g.accesses(execute, 0xf9000000, 8, 31),
         "command payload transfer")
    print("Serialization and destruction read the same payload. Neither proves insertion.")
    # There is a common envelope around the country, queue and owned item.
    # A fresh copy resets the field used by the command diagnostic. Matching
    # the country and design alone cannot re-identify a serialized command.
    wrap, unwrap = (g.method(queue, i) for i in (3, 5))
    header = "13SInternalData"
    need(all(g.has_type(m, header) for m in (wrap, unwrap)), "command header type")
    sent = g.accesses(wrap, 0xb9400000, 4, 8)
    received = g.accesses(unwrap, 0xb9000000, 4, 8)
    need(len(sent) == 2 and sent <= received and sent.isdisjoint(fields),
         "two common command fields")
    identifier = one(sent & g.accesses(execute, 0xb9400000, 4, 20),
                     "command diagnostic field")
    need(identifier in g.accesses(copy, 0xb9000000, 4, 31),
         "copy resets diagnostic field")
    staged = g.accesses(g.method(header, 3), 0xb9400000, 4, 2)
    need(len(staged) == 2 and staged <= g.accesses(g.method(header, 5), 0x91000000, 1, 8),
         "serialized header read and write")
    print("Two header words cross the serializer. Copy clears the diagnostic id. Uniqueness unknown.")


def crosscheck_cost_path(g, target):
    """Corroborate the 9281 queue item's resource path, without calling it."""
    # Identify the insertion through its only forwarding call and the
    # resource calculation by its repeated query of the resource count.
    candidates = []
    for forward in g.edges(target):
        if len(g.edges(forward)) != 1:
            continue
        insert, = g.edges(forward)
        for step in g.edges(insert):
            calls = g.edges(step)
            if len(calls) == 5 and len(set(calls[:4])) == 1 and len(g.edges(calls[-1])) == 1:
                candidates.append((insert, step, calls[0], calls[-1], g.edges(calls[-1])[0]))
    insert, step, size, debit, account = one(candidates, "queue item resource processing")
    need(len(g.edges(insert)) >= 3 and g.edges(insert)[-3] == step
         and g.edges(account)[:2] == (size, size),
         "resource table path during insertion")
    item = g.method("22CConstructionQueueItem", 5)
    members = g.accesses(item, 0x91000000, 1, 1)
    first = one(g.accesses(step, 0x91000000, 1, 21) & members, "first resource table")
    second = one(g.accesses(step, 0x91000000, 1, 19) & members, "second resource table")
    payer = one(g.accesses(step, 0xb9000000, 4, 8) & members, "payer field")
    need(payer < first < second, "construction fields")
    # Virtual method selection still needs live confirmation. The base
    # economy implementation and the standard one do not behave alike.
    economy = "29CStandardEconomyCountryModule"
    get, put = (g.method(economy, i) for i in (20, 21))
    need(get != put and {20*8, 21*8} <= g.accesses(account, 0xf9400000, 8, 8),
         "resource read and write slots")
    stock = one(g.accesses(get, 0xf9400000, 8, 8) & g.accesses(put, 0xf9400000, 8, 24),
                "shared stock table")
    need(stock == 40 and 0x2e28 in g.accesses(debit, 0xf9400000, 8)
         and 16 in g.accesses(account, 0xf9400000, 8), "standard economy and stock view")
    need(len(set(g.edges(get)) & set(g.edges(account))) == 1,
         "resource index operation")
    print("Queue insertion reaches resource processing and account access. No live debit inferred.")


def trace(g):
    reinforce = "22CReinforceFleetCommand"
    queue = "27CAddBuildableToQueueCommand"
    ship = "14CBuildableShip"
    replacement = "27CBuildableShipReinforcement"
    button = g.method("27CFleetActionReinforceButton", 5)
    check, execute = (g.method(reinforce, i) for i in (9, 10))
    click = g.edges(button)
    need(check in click and g.has_type(button, reinforce), "reinforce button / command")
    create = one((x for x in click[:click.index(check)] if g.has_type(x, reinforce)),
                 "reinforce creation")
    need(create != check, "construction and checking are distinct")
    need(g.has_type(execute, "9CPdxArrayI19SFleetReinforcementiE"), "reinforcement list")
    plans = [y for x in set(g.edges(check)) & set(g.edges(execute))
             for y in g.edges(x) if g.mentions(y, "FLEET_REINFORCE_CANNOT_AFFORD")
             and g.mentions(y, "FLEET_REINFORCE_NO_SHIPYARD")]
    plan = one(plans, "shared fleet evaluation")
    need(g.has_type(plan, "9CPdxArrayI20CFleetTemplateDesigniE"), "template designs")
    print("Fleet button -> CReinforceFleetCommand. Check and execution share template evaluation.")
    qcheck = g.method(queue, 9)
    qexec = g.method(queue, 10)
    target = one(g.edges(qexec), "queue execution forwarding")
    need(g.mentions(target, "CAddBuildableToQueueCommand id %u adding %s"), "add to queue")
    edges = g.edges(execute)
    positions = [i for i, x in enumerate(edges) if x == qcheck]
    need(positions and all(0 < i < len(edges)-1 and edges[i+1] == target for i in positions),
         "queue check and execution")
    build = one((edges[i-1] for i in positions), "reinforcement queue constructor")
    need(g.has_type(build, queue), "queue type")
    make = one((x for x in g.edges(build) if g.has_type(x, replacement)),
               "reinforcement item")
    need(make in g.edges(plan) and g.has_type(make, "37CBuildableFederationShipReinforcement"),
         "fleet plan and federation distinction")
    print("Execution handles a list. Queue command checks precede insertion at",
          len(positions), "static sites. Normal and federation reinforcements are distinct.")

    minister = g.method("19CAIInteriorMinister", 7)
    evaluate = one((y for x in g.edges(minister) for y in g.edges(x)
                    if make in g.edges(y)), "AI reinforcement evaluation")
    choose = one((x for x in g.edges(evaluate) if g.mentions(x, "QUEUE_DISABLED")),
                 "AI queue availability")
    need(choose in g.edges(plan), "shared availability check")
    add = one((x for x in g.edges(qcheck) if g.mentions(x, "CONSTRUCTION_NOT_OWNER")),
              "owner check")
    issue = one((x for x in g.edges(evaluate)
                 if any(add in g.edges(y) for y in g.edges(x))), "AI order path")
    plain = one((x for x in g.edges(issue) if g.has_type(x, queue)
                 and any(g.has_type(y, ship) for y in g.edges(x))), "AI ship constructor")
    normal = one((x for x in g.edges(plain) if g.has_type(x, ship)), "ordinary item")
    need(plain != build and make not in g.edges(plain) and normal in g.edges(evaluate),
         "ship constructors must differ")
    print("CAIInteriorMinister reaches the reinforcement evaluator and a separate ordinary ship order.")
    screen = one((x for x in g.edges(issue) if add in g.edges(x)), "AI order check")
    country = g.method("10CCountryAI", 10)
    handoff = one(set(g.edges(country)) & set(g.edges(screen)) & set(g.edges(issue)),
                  "AI handoff")
    strategy = one((x for x in g.edges(issue) if g.has_type(x, "21CAIAddStrategyCommand")),
                   "separate strategy command")
    need(g.edges(issue).index(plain) < g.edges(issue).index(screen) <
         g.edges(issue).index(strategy) < g.edges(issue).index(handoff),
         "construction and strategy calls in unexpected order")
    need(choose in g.edges(add) and g.edges(screen).index(add) < g.edges(screen).index(handoff),
         "order eligibility and queue conditions")
    need(g.has_type(g.method(queue, 13), queue), "command copy")
    need(check not in g.edges(issue) and execute not in g.edges(issue), "unexpected direct call")
    print("Shared eligibility check and AI command path. CAIAddStrategyCommand is separate.")
    crosscheck_dispatch(g, button, handoff)
    crosscheck_command_lifetime(g, queue, target)
    crosscheck_cost_path(g, target)
    calls = button, execute, build, make, issue, screen, handoff, evaluate, plain, normal, strategy
    ordinary = domestic_ship_layout(g, calls)
    print("Static evidence only. No game command, payment or delivery observed.")
    return calls[:7], ordinary


def planning_layout(g, daily, evaluate, handoff):
    """Only the 9281 CPU AI batch, country flags and domestic ship planning."""
    # Same array metadata as the game's append operation. Check its base
    # register, not just a collection of field offsets across functions.
    append = g.edges(handoff)[2]
    need([g.word(append+i) for i in (40, 44, 48)] ==
         [0x29426408, 0x93407f39, 0x6b08033f], "pending capacity and count")
    dispatch = g.edges(g.method("10CCountryAI", 10))[7]
    need(all(g.word(dispatch+i) == w for i, w in (
        (44, 0xb9435408), (76, 0xb9835669), (92, 0xf941a668), (96, 0xf8766900),
        (100, 0xf9400008), (104, 0xf9401d08), (108, 0xd63f0100))), "minister list")
    need(g.word(daily+340) == 0xaa1303e0 and g.word(daily+344) == 0x52800001
         and g.word(daily+360) == (0x14000000 | (((evaluate-daily-360)//4) & 0x3ffffff))
         and g.word(evaluate+36) == 0xb900ce61 and g.word(evaluate+40) == 0xaa0003fc,
         "domestic owner selection")
    lookup = g.method("10CCountryAI", 5)
    need(all(g.word(lookup+i) == w for i, w in (
        (0, 0x52800308), (4, 0x9ba80029), (8, 0xb9401d28), (20, 0xf9400929),
        (52, 0xb940094b), (64, 0xb940054b), (108, 0xb9400140))),
        "AI demand records and selector fields")
    # Only read live, already-registered short flag names. Never call
    # the parser/intern function, which can allocate and mutate the table.
    flag = "15CHasCountryFlag"
    test, parse = g.method(flag, 4), g.method(flag, 5)
    scope, = g.edges(g.method(flag, 32))
    pool = 0x35a9f68
    need(pool in g.scan(scope)[1] and pool in g.scan(g.method("10CCountryAI", 10))[1]
         and all(g.word(scope+i) == w for i, w in (
             (1712, 0xf00183e8), (1716, 0x913da108), (1764, 0xb940210a),
             (1788, 0x5283c409), (1792, 0x8b090100)))
         and all(g.word(test+i) == w for i, w in (
             (80, 0x7943f295), (88, 0xf9408108), (104, 0xb9401c08),
             (120, 0xf940080a), (124, 0x7869794b), (128, 0x6b35217f))),
         "country flag set and 16-bit flag ids")
    intern = g.edges(parse)[4]
    push = g.edges(intern)[5]
    need(g.word(parse+156) == 0x7903f260 and g.word(intern+264) == 0xb9401401
         and g.word(intern+268) == 0xaa1303e2 and all(g.word(push+i) == w for i, w in (
             (40, 0x29422009), (176, 0xf9400669), (180, 0x5280050a),
             (184, 0x9b0a2515), (244, 0xf100581f), (252, 0x39005eb7))),
         "reverse flag name table and short-string length")
    adrp, add = g.word(intern+256), g.word(intern+260)
    need(adrp & 0x9f00001f == 0x90000000 and add & 0xffc003ff == 0x91000000,
         "flag name table reference")
    pages = ((adrp >> 3 & 0x1ffffc) | (adrp >> 29 & 3))
    pages -= 0x200000 if pages & 0x100000 else 0
    names = ((intern+256) & ~4095) + pages*4096 + (add >> 10 & 4095)
    need(names in g.scan(intern)[1] and names == 0x35c6420, "flag names")
    print("AI batch inputs: country flag names, minister dispatch, domestic owner and inbox layout.")
    return dict(countryPool=pool, flagNames=names)


def demand_layout(g, evaluate):
    """Check the strategy producer, consumer and later order adjustment together."""
    ai = "10CCountryAI"
    refresh = g.method(ai, 16)
    rebuild = one((f for f in set(g.edges(refresh)) if g.edges(refresh).count(f) == 2
                   and g.word(f+3352) == 0x52800121), "ship demand refresh")
    # There are three owner bands. The ordinary design uses the raw ship
    # size ID. This build registers positive deficits in list 9, detail 0.
    def verify(f, parts, reason):
        need(all(g.word(f+i) == w for i, w in parts), reason)
    verify(rebuild, (
        (172, 0xb940f6a8), (204, 0xf94076a9), (228, 0xb900f6bf),
        (244, 0xb9404d00), (248, 0x0b00040c), (1420, 0xf9400115),
        (1444, 0xb980b6a8), (1452, 0xf94056ba), (2340, 0xb9400b3c),
        (2308, 0xb8696908), (2312, 0x4b080368), (2320, 0xb8296948),
        (3328, 0xb8757904), (3332, 0x7100049f), (3336, 0x54ffff6b),
        (3344, 0xf9400908), (3352, 0x52800121), (3356, 0xaa1503e2),
        (3360, 0x52800003), (3364, 0x52800025), (3368, 0x52802ca6),
        (3372, 0xd63f0100)), "positive list-9 ship deficit producer")
    verify(evaluate, (
        (372, 0xf940011a), (376, 0xb9804f54), (600, 0xb980b748),
        (628, 0xf9405759), (920, 0xf9400338), (928, 0xf9400780),
        (936, 0xf9400008), (960, 0xf9005260), (968, 0x54fffe0b),
        (1112, 0xeb18011f), (1116, 0x54fff961)), "ordinary demand query and zero skip")
    # A positive deficit is also an input to the candidate comparison.
    # In the regular fixed-point path the denominator is quantity +
    # deficit * 100000. A smaller ratio can replace the current winner.
    # Reject a changed consumer even if the initial eligibility test survives.
    verify(evaluate, (
        (2260, 0xf9405277), (2316, 0xf9405277), (2364, 0xf9405277), (2952, 0xf9405277),
        (3036, 0x93407ee8), (3040, 0x5290d409), (3044, 0x72a00029), (3048, 0x9b095908),
        (3052, 0xb40002c8), (3156, 0x9b097ec9), (3160, 0x9ac80d28), (3220, 0xf9005268),
        (3780, 0xa94a2269), (3784, 0xeb08013f), (3788, 0x5400014a), (3804, 0xf9405268),
        (3808, 0xf9005668)), "domestic deficit ratio and winner comparison")
    def registry(f, at):
        address = f + at
        page, low = g.word(address), g.word(address+4)
        need(page & 0x9f00001f == 0x90000008 and low & 0xffc003ff == 0x91000108,
             "ship size registry reference")
        pages = (page >> 3 & 0x1ffffc) | (page >> 29 & 3)
        if pages & 0x100000:
            pages -= 0x200000
        return (address & ~4095) + pages * 4096 + (low >> 10 & 4095)
    sizes = registry(evaluate, 364)
    key = g.method("9CShipSize", 5)
    need(sizes == registry(rebuild, 232) == registry(rebuild, 1412) == registry(key, 116)
         and sizes in g.scan(evaluate)[1] & g.scan(rebuild)[1], "shared ship sizes")
    verify(key, ((40, 0xaa0003f6), (1400, 0x910042d7), (1416, 0x39c09ec8),
                 (1420, 0xf9400ac9), (1428, 0x9a97b139), (1468, 0xf100581f)),
           "size short key")
    # A successful post still sends the game's own -1 command. With no
    # corresponding positive row the updater returns without allocating
    # a negative one. Never write a synthetic row or a second adjustment.
    verify(g.method("21CAIAddStrategyCommand", 10), (
        (80, 0x29438801), (84, 0x29449003), (92, 0xf9400927), (100, 0x52800005),
        (104, 0x52802ca6), (108, 0xd61f00e0)), "strategy adjustment dispatch")
    verify(g.method(ai, 2), (
        (52, 0x36000125), (88, 0x52800308), (92, 0x9ba85028),
        (96, 0xb9401d09), (104, 0x5400042b), (160, 0xb9400c0c),
        (164, 0x6b13019f), (236, 0x710002bf), (240, 0x54fffa8d),
        (256, 0x29005c15), (260, 0x29014c16)), "absent demand cannot go negative")
    print("Verified positive ship deficits, domestic query, registry and absent-row decrement.")
    return dict(evaluateShip=evaluate, demandReturn=evaluate+960, shipSizes=sizes)


def domestic_ship_layout(g, calls):
    """Validate the domestic order and its separate demand adjustment together."""
    _, execute, build, make, issue, screen, handoff, evaluate, plain, normal, strategy = calls
    minister = "19CAIInteriorMinister"
    implementation = "25CShipDesignImplementation"
    ai = "10CCountryAI"
    command = "27CAddBuildableToQueueCommand"
    daily = one((x for x in g.edges(g.method(minister, 7)) if evaluate in g.edges(x)),
                "daily ship planner")
    candidates = g.edges(evaluate)
    order = g.edges(issue)
    destroy = g.method(command, 0)
    need(g.edges(daily).count(evaluate) == 3 and candidates.count(issue) == 1
         and {normal, make} <= set(candidates) and not {execute, build} & set(candidates)
         and order[1] == candidates[0]
         and order[2:] == (plain, screen, strategy, handoff, destroy, destroy),
         "ordinary ship winner and paired handoff")
    count = g.edges(g.method(command, 9))[0]
    budget = one((set(g.edges(screen)) & set(candidates)) - {count}, "shared AI budget")
    need(g.edges(screen)[7] == budget and g.edges(screen)[9] == handoff
         and g.word(g.method(ai, 7)) == 0xd65f03c0, "country and checked AI posting")
    # Domestic = 0, federation = size count, community = twice that count.
    offset = candidates[4]
    need(tuple(g.word(offset+i) for i in range(0, 24, 4)) == (
        0x531f7808, 0x7100043f, 0x1a8013e9, 0x7100083f, 0x1a890100, 0xd65f03c0),
        "owner-specific slot offset")
    # The same slot flows from list 9's positive demand through winner
    # selection to CAIAddStrategyCommand(list=9, slot, secondary=0, delta=-1).
    need(all(g.word(evaluate+i) == w for i, w in (
        (924, 0xb9800b17), (932, 0x0b1b02e2), (940, 0xf9401508), (944, 0x52800121),
        (948, 0xb900be62), (952, 0x52800003), (956, 0xd63f0100), (964, 0x7100041f),
        (3812, 0xf9004677), (3816, 0xb940be68), (3820, 0xb9008668),
        (784, 0x911a8261), (792, 0xf9404662), (796, 0xb9408663))),
        "size demand and selected design, queue and slot")
    need(all(g.word(issue+i) == w for i, w in (
        (52, 0xf9400680), (100, 0xb94022a0), (140, 0x340001a0),
        (160, 0x52800122), (168, 0x52800004), (172, 0x12800005)))
        and all(g.word(strategy+i) == w for i, w in (
            (36, 0x2903081f), (40, 0x29041003), (44, 0xb9002805),
            (52, 0xb9402028), (56, 0xb9002c08))), "strategy fields and rejection branch")
    stage, can_build = candidates[27:29]
    resolve = g.method(implementation, 3)
    need(candidates.count(stage) == 2 and 44 in g.accesses(stage, 0xb9400000, 4)
         and g.word(evaluate+1900) == 0xf9400408 and g.word(evaluate+2040) == 0xd2800003
         and g.accesses(g.edges(normal)[0], 0xb9400000, 4) == {0x114}
         and 0x52c in g.accesses(order[0], 0xb9400000, 4)
         and {0x530, 16} <= g.accesses(resolve, 0xb9400000, 4)
         and g.has_type(normal, implementation) and g.word(normal+312) == 0xf9000688
         and g.word(normal+316) == 0xf9429aa8 and g.word(normal+320) == 0xf9029e88,
         "design stage, size, owner kind and embedded design reference")
    print("Domestic orders use a selected ship design and queue, then a separate list-9 decrease.")
    return dict(minister=g.table(minister), country=g.table("8CCountry"),
                economy=g.table("29CStandardEconomyCountryModule"),
                implementation=g.table(implementation), design=g.table("11CShipDesign"),
                yardQueue=g.table("18CConstructionQueue"), size=g.table("9CShipSize"),
                ship=g.table("14CBuildableShip"), adjustment=g.table("21CAIAddStrategyCommand"),
                ownerCountry=order[1], validDesign=order[0], baseDesign=resolve,
                stageAt=stage, canBuild=can_build, demand=g.method(ai, 5),
                ordinaryFactory=plain, postShip=issue,
                **demand_layout(g, evaluate),
                **planning_layout(g, daily, evaluate, handoff))


def mac_trial_layout(g, path, result):
    """Generate only a local compile input for the one supported test build."""
    calls, ordinary = result
    button, execute, build, make, issue, screen, handoff = calls
    command = "27CAddBuildableToQueueCommand"
    ai = "10CCountryAI"
    owner, formation = g.edges(button)[:2]
    destroy = g.method(command, 0)
    # The single-item factory comes from the reinforcement loop. Never
    # substitute the ordinary ship constructor or the UI's bulk executor.
    need(g.edges(execute).count(build) == 2 and destroy in g.edges(execute)
         and destroy in g.edges(issue), "temporary queue command lifetime")
    need(g.accesses(execute, 0xf9400000, 8, 1) == {0x538}
         and g.accesses(make, 0xb9000000, 4, 20) == {0x55c}
         and g.accesses(g.method(command, 21), 0x91000000, 1, 2) == {40, 44}
         and 32 in g.accesses(g.method(command, 13), 0xf9400000, 8),
         "queue, template and owned reinforcement layout")
    need(g.accesses(owner, 0xb9400000, 4) == {0x438}
         and 0x3c8 in g.accesses(formation, 0xb9400000, 4)
         and 0x3a0 in g.accesses(g.edges(issue)[1], 0xb9400000, 4)
         and g.accesses(handoff, 0xb9400000, 4, 1) == {0x54c}
         and 0x538 in g.accesses(handoff, 0x91000000, 1, 0),
         "AI payer, pending orders and fleet template")
    need(g.edges(screen).count(handoff) == 1 and screen in g.edges(issue)
         and g.method(command, 9) in g.edges(execute), "AI checked submission")
    backing = "N13NExperimental25CPdxPreAllocatedAllocatorI11CFixedPointiEE"
    count, again, quote = g.edges(g.method(command, 9))
    need(count == again and (count, count, quote) == g.edges(screen)[:3]
         and g.has_type(g.method(command, 9), backing) and g.has_type(screen, backing)
         and g.mentions(quote, "CONSTRUCTION_NOT_OWNER"), "shared order quotation")
    fields = dict(countryAI=g.table(ai), queueCommand=g.table(command),
                  reinforcement=g.table("27CBuildableShipReinforcement"),
                  construct=build, destroy=destroy, quote=quote,
                  resourceCount=count, backing=g.table(backing),
                  offer=screen, fleetOwner=owner, fleetTemplate=formation)
    fields.update(ordinary)
    with path.open("x", encoding="ascii") as out:
        out.write("// Generated locally for Stellaris Mac 4.6.2 (9281) only.\n")
        for key, value in fields.items():
            out.write(f"inline constexpr std::uintptr_t {key} = {value:#x};\n")

        # This signature belongs to the validated Mac build only. Keep it
        # with the generated private build input, never in a player package.
        for name in ("evaluateShip", "demand"):
            entry = fields[name]
            need(entry in g.entries, "ordinary ship decision boundary")
            signature = ", ".join(str(octet) for octet in g.image[g.base+entry:g.base+entry+12])
            out.write(f"inline constexpr std::uint8_t {name}Signature[12] = {{" + signature + "};\n")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("executable", type=Path)
    parser.add_argument("--mac-trial-layout", type=Path, metavar="NEW_FILE",
                        help="write a local build input for mac_reinforcement.cpp")
    args = parser.parse_args()
    try:
        with args.executable.open("rb") as f, mmap.mmap(f.fileno(), 0, access=mmap.ACCESS_READ) as image:
            game = FleetImage(image)
            calls = trace(game)
            if args.mac_trial_layout:
                mac_trial_layout(game, args.mac_trial_layout, calls)
    except (OSError, ValueError, IndexError, KeyError, struct.error) as error:
        parser.exit(1, f"Unconfirmed: {error}\n")


if __name__ == "__main__":
    main()
