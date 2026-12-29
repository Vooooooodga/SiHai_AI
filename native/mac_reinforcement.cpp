// Experimental, local Stellaris 4.6.2 (9281) Apple Silicon ONLY.
// No detours, loader, input emulation, remote process or executable writes.
#include "mac_reinforcement.hpp"
#include "mac_shipbuilding.hpp"
#include "mac_trial_guard.hpp"
#include <algorithm>
#include <array>
#include <cstring>
#include <fcntl.h>
#include <mach-o/dyld.h>
#include <memory>
#include <new>
#include <pthread.h>
#include <sys/stat.h>
#include <unistd.h>

#if !defined(__APPLE__) || !defined(__aarch64__) || defined(__arm64e__)
#error Unsupported target
#endif

namespace sihai::navy::mac {
namespace {
namespace layout {
#include "mac_462.inc"
}
using Word = std::uint32_t;
using Address = std::uintptr_t;
struct Formation;

// The game's own factory returns this 48-byte temporary indirectly on
// arm64. Only the original destructor releases its owned buildable.
struct alignas(8) Command { std::byte storage[48]; };
static_assert(sizeof(Command) == 48 && sizeof(Address) == 8);
using Factory = Command (*)(Word, const Queue*, Word, const Reinforcement*);
using Destroy = void (*)(Command*);
// Mirror just the on-stack fixed-point view used by both the check
// method and the AI budget path. No general-purpose allocator or resize.
struct FixedView {
    std::int64_t* items;
    Word capacity, count;
    const void* backing;
};
struct Quote {
    FixedView* view;
    FixedView local;
    Address allocator;
    std::int64_t* storage;
    Word length;
};
static_assert(offsetof(Quote, allocator) == 32 && offsetof(Quote, length) == 48);
using ResourceCount = Word (*)();
using Check = bool (*)(const Command*, Quote*, void*);
using Offer = bool (*)(CountryAI*, const Command*);
using Owner = Word (*)(const Fleet*);
using Template = const Formation* (*)(const Fleet*);

using ::sihai::trial::localImage;
using ::sihai::trial::consume;

template<class T> T field(const void* obj, std::size_t offset) noexcept {
    T value{};
    std::memcpy(&value, static_cast<const std::byte*>(obj) + offset, sizeof(T));
    return value;
}

// The inbox stores native command pointers. Copy one pointer representation
// at a time, without indexing the storage as an array of a different type.
template<class T = void>
const T* inboxEntry(const void* entries, std::size_t index) noexcept {
    if (!entries || index >= maxItems) return nullptr;
    return field<const T*>(entries, index * sizeof(const T*));
}

struct Release {
    Destroy destroy;
    void operator()(Command* c) const noexcept {
        destroy(c);
        delete c;
    }
};

bool quoted(Address base, const Command& c, std::span<const Cost> costs,
            Step& step) noexcept {
    const Word n = reinterpret_cast<ResourceCount>(base + layout::resourceCount)();
    if (n == 0 || n > maxItems || costs.size() != n) return false;
    std::array<std::int64_t, maxItems> prices{};
    Quote q{nullptr, {prices.data(), n, n, nullptr}, base + layout::backing,
            prices.data(), n};
    q.view = &q.local;
    q.local.backing = &q.allocator;
    if (!reinterpret_cast<Check>(base + layout::quote)(&c, &q, nullptr)) return false;
    step = Step::quoteMismatch;
    if (q.view != &q.local || q.local.items != prices.data() ||
        q.local.capacity != n || q.local.count != n || q.local.backing != &q.allocator ||
        q.allocator != base + layout::backing || q.storage != prices.data() ||
        q.length != n) return false;
    std::array<bool, maxItems> seen{};
    for (const auto& cost : costs) {
        if (!cost.resource || cost.resource > n || seen[cost.resource - 1] ||
            prices[cost.resource - 1] != cost.price)
            return false;
        seen[cost.resource - 1] = true;
    }
    return true;
}

class MacHost final : public Host {
    const Evaluation& e_;
    Step& step_;
    const Address base_;

    bool matches(const Command* c, const Mandate& m, const Plan& p) const noexcept {
        if (!c || field<Address>(c, 0) != base_ + layout::queueCommand ||
            key(field<Word>(c, 40)) != m.country ||
            key(field<Word>(c, 44)) != p.constructionQueue) return false;
        const auto* ship = field<const void*>(c, 32);
        return ship && field<Address>(ship, 0) == base_ + layout::reinforcement &&
               key(field<Word>(ship, 0x55c)) == m.formation;
    }

public:
    MacHost(const Evaluation& e, Step& step) noexcept
        : e_(e), step_(step), base_(localImage()) {}

    bool ownerThread() const noexcept override {
        step_ = Step::context;
        if (!e_.exclusiveGameTick || !pthread_main_np() || e_.trialDirectory < 0)
            return false;
        step_ = Step::build;
        return base_ != 0;
    }

    Review read(const Mandate&) noexcept override {
        step_ = Step::reviewed;
        return e_.review;
    }

    Submission submitOnce(const Mandate& m, Word day, const Plan& p,
                          std::span<const Charge> approved) noexcept override {
        constexpr Submission no{Send::declined, 0};
        if (!ownerThread()) return no;
        step_ = Step::reviewed;
        const auto& r = e_.review;
        if (!e_.verifiedSingleOffer || e_.lines != 1 || day != r.day ||
            p != r.plan || assess(m, r) != Result::ready) return no;
        std::size_t positive = 0;
        for (const Cost& cost : r.costs) {
            if (!cost.price) continue;
            ++positive;
            if (std::find(approved.begin(), approved.end(),
                          Charge{cost.resource, cost.price}) == approved.end())
                return no;
        }
        if (positive != approved.size()) return no;

        step_ = Step::actor;
        const auto* ai = &e_.actor;
        if (field<Address>(ai, 0) != base_ + layout::countryAI) return no;
        const Word payer = field<Word>(ai, 0x3a0);
        if (key(payer) != m.country) return no;
        step_ = Step::fleet;
        if (key(field<Word>(&e_.fleet, 0x30)) != m.fleet ||
            reinterpret_cast<Owner>(base_ + layout::fleetOwner)(&e_.fleet) != payer)
            return no;
        const auto* group = reinterpret_cast<Template>(base_ + layout::fleetTemplate)(&e_.fleet);
        if (!group || key(field<Word>(group, 8)) != m.formation) return no;

        step_ = Step::queue;
        const auto* queue = field<const Queue*>(&e_.line, 0x538);
        if (!queue || key(field<Word>(queue, 8)) != p.constructionQueue) return no;
        // Exercise exactly one checked buildable, never the bulk button.
        std::unique_ptr<Command, Release> cmd{
            new (std::nothrow) Command(reinterpret_cast<Factory>(base_ + layout::construct)(
                payer, queue, field<Word>(group, 8), &e_.line)),
            Release{reinterpret_cast<Destroy>(base_ + layout::destroy)}};
        step_ = Step::payload;
        if (!matches(cmd.get(), m, p)) return no;
        step_ = Step::eligibility;
        if (!quoted(base_, *cmd, r.costs, step_)) return no;

        // First trial requires an empty AI inbox (not an empty galaxy or
        // construction queue). Never infer identity from a matching ship.
        step_ = Step::queue;
        if (field<Word>(ai, 0x54c) != 0) return no;
        step_ = Step::permission;
        if (!consume(e_.trialDirectory)) return no;
        // This path runs the AI budget check and hands a clone to its own
        // command list. It may drop the clone even when returning true.
        const auto* payload = field<const void*>(cmd.get(), 32);
        const bool returned = reinterpret_cast<Offer>(base_ + layout::offer)(&e_.actor, cmd.get());
        const Word n = field<Word>(ai, 0x54c);
        step_ = Step::unconfirmed;
        if (!n) return {};
        const auto* entry = n == 1 && n <= field<Word>(ai, 0x548)
                                ? inboxEntry<Command>(field<const void*>(ai, 0x540), 0)
                                   : nullptr;
        if (!entry || entry == cmd.get() ||
            field<Address>(entry, 0) != base_ + layout::queueCommand ||
            field<const void*>(entry, 32) == payload) {
            // ABI mismatch. Never free state the game may still reference.
            // At most this one candidate can be quarantined per trial.
            (void)cmd.release();
            return {};
        }
        if (!returned || !matches(entry, m, p)) return {};
        step_ = Step::pending;
        // A local correlation key for the single loss. This is NOT an
        // engine order number and cannot prove dispatch or settlement.
        return {Send::aiPending, m.loss};
    }
};
} // namespace

Result Trial::submit(const Evaluation& evaluation) noexcept {
    MacHost host(evaluation, step_);
    return replacement_.tryOnce(host);
}

namespace domestic {
namespace {
struct Country;
struct Design;
struct DesignStage;
using OwnerCountry = const Country* (*)(const CountryAI*);
using Valid = bool (*)(const Implementation*);
using Resolve = const Design* (*)(const Implementation*);
using StageAt = const DesignStage* (*)(const Design*, Word);
using CanBuild = bool (*)(const Design*, const Country*, Word, void*);
using Demand = std::int32_t (*)(const CountryAI*, Word, Word, Word);
using OrdinaryFactory = Command (*)(Word, const Queue*, const Implementation*);
using Post = void (*)(InteriorMinister*, const Implementation*, const Queue*, Word);
constexpr Word naval = 9;

bool allowed(const Selection& a, const Opportunity& o) noexcept {
    if (o.active != Fact::yes || o.withinDeadline != Fact::yes ||
        !o.navalRoom || !o.noOtherSubmission) return false;
    for (Fact f : o.incompatible)
        if (f != Fact::no) return false;
    // First domestic trial: only the five conventional alloy hulls.
    return std::find(families.begin(), families.begin()+5, o.sizeName) != families.begin()+5 &&
           a.stage < 0x80000000U;
}

bool approvedPrices(const Authorization& approval, std::span<const Cost> costs) noexcept {
    if (costs.empty() || costs.size() > maxItems || costs.size() != approval.resourceCount)
        return false;
    std::array<bool, maxItems> seen{};
    for (const Cost& c : costs) {
        if (!c.resource || c.resource > costs.size() || seen[c.resource - 1] ||
            c.price != approval.prices[c.resource - 1]) return false;
        seen[c.resource - 1] = true;
    }
    return true;
}

bool affordable(const Selection& a, std::span<const Cost> costs) noexcept {
    bool alloy = false;
    for (const Cost& c : costs) {
        if (c.reserved < 0 || c.price < 0 || c.available < c.reserved ||
            c.available - c.reserved < c.price) return false;
        if (c.resource == a.alloy && c.price > 0) alloy = true;
    }
    return alloy;
}

// Compare the actor's standard stock account with the approved snapshot
// after quotation, in raw resource units. Never write to the account.
bool sameStock(Address base, const Country* owner, std::span<const Cost> costs) noexcept {
    const auto* economy = field<const void*>(owner, 0x2e28);
    if (!economy || field<Address>(economy, 0) != base + layout::economy ||
        field<const Country*>(economy, 16) != owner) return false;
    const auto* view = field<const void*>(economy, 40);
    if (!view || field<Word>(view, 12) != costs.size()) return false;
    const auto* amounts = field<const void*>(view, 0);
    if (!amounts) return false;
    for (const Cost& c : costs) {
        if (!c.resource || c.resource > costs.size() ||
            field<std::int64_t>(amounts, (c.resource-1)*sizeof(std::int64_t)) != c.available)
            return false;
    }
    return true;
}

bool sameShip(Address base, const void* command, const Selection& a) noexcept {
    if (!command || field<Address>(command, 0) != base + layout::queueCommand ||
        key(field<Word>(command, 40)) != a.country || key(field<Word>(command, 44)) != a.queue)
        return false;
    const auto* item = field<const void*>(command, 32);
    // The implementation starts eight bytes into a plain buildable. The
    // preceding stage is not the design reference, even when both are 0.
    return item && field<Address>(item, 0) == base + layout::ship &&
           field<Address>(item, 8) == base + layout::implementation &&
           field<Word>(item, 0x534) == a.stage && key(field<Word>(item, 0x538)) == a.design;
}

bool sameSlot(Address base, const void* command, Word slot) noexcept {
    return command && field<Address>(command, 0) == base + layout::adjustment &&
           field<Word>(command, 28) == naval && field<Word>(command, 32) == slot &&
           field<Word>(command, 36) == 0;
}

// A planner can already have unrelated commands (including in the real
// RC26 trace). Never keep a pointer to the list itself across a resize.
struct Inbox {
    std::array<const void*, maxItems> prefix{};

    bool capture(Address base, const CountryAI* ai, Word slot, Report& r) noexcept {
        r.before = field<Word>(ai, 0x54c);
        const auto* p = field<const void*>(ai, 0x540);
        if (r.before > maxItems-2 || r.before > field<Word>(ai, 0x548) ||
            (r.before && !p)) return false;
        for (Word i = 0; i < r.before; ++i) {
            const auto* entry = inboxEntry(p, i);
            if (!entry || field<Address>(entry, 0) == base + layout::queueCommand ||
                sameSlot(base, entry, slot)) return false;
            prefix[i] = entry;
        }
        return true;
    }

    void check(Address base, const CountryAI* ai, Word slot,
               const Selection& a, Report& r) const noexcept {
        r.after = field<Word>(ai, 0x54c);
        const auto* p = field<const void*>(ai, 0x540);
        if (r.after < r.before || r.after > maxItems || r.after > field<Word>(ai, 0x548) ||
            (r.after && !p)) return;
        for (Word i = 0; i < r.before; ++i)
            if (inboxEntry(p, i) != prefix[i]) return;
        r.prefixIntact = true;
        if (r.after == r.before) return;
        const auto* first = inboxEntry(p, r.before);
        r.shipPending = sameShip(base, first, a);
        if (r.after > r.before+2) return;
        const auto* last = inboxEntry(p, r.after-1);
        r.adjustmentPending = sameSlot(base, last, slot) &&
                              field<Word>(last, 40) == UINT32_MAX &&
                              key(field<Word>(last, 44)) == a.country;
        if (r.after == r.before+2 && r.shipPending && r.adjustmentPending)
            r.status = Status::aiPending;
    }
};
} // namespace

Report submitOne(const Authorization& grant, const Opportunity& o) noexcept {
    Report r;
    if (!o.exclusiveAiTask || !o.ownerThread || !pthread_equal(pthread_self(), o.ownerThread) ||
        o.trialDirectory < 0 || !o.singlePlayer || !o.nonIronman ||
        !o.independentComputerEmpire) return r;
    const Address base = localImage();
    if (!base) return {Status::unsupported};
    const Authorization approval = grant;
    const auto& a = approval.selection;
    if (!a.session || !a.decision || !a.country || !a.design || !a.yard || !a.queue ||
        !a.size || !a.alloy || a != o.current || !approval.day ||
        approval.purpose == policy::Purpose::none ||
        o.motive.confirmed() != approval.purpose ||
        approval.day != o.currentDay) return {Status::mandate};
    if (!allowed(a, o) || !approval.approvedContext || !o.currentContext ||
        approval.approvedContext->veto(approval.purpose, policy::OrderPath::quotedAlloy) != policy::Veto::none ||
        o.currentContext->veto(approval.purpose, policy::OrderPath::quotedAlloy) != policy::Veto::none)
        return {Status::policy};
    // The defensive purpose can survive a change of selection. Both
    // readings must agree on the A/B window and the controller type.
    if (approval.purpose == policy::Purpose::response &&
        approval.approvedContext->selection() != o.currentContext->selection())
        return {Status::mandate};
    if (!o.completeCosts || o.costs.empty() || o.costs.size() > maxItems)
        return {Status::funds};
    // Keep a fixed snapshot across the native calls, including quotation.
    std::array<Cost, maxItems> snapshot{};
    std::copy(o.costs.begin(), o.costs.end(), snapshot.begin());
    const std::span<const Cost> costs{snapshot.data(), o.costs.size()};
    if (!approvedPrices(approval, costs)) return {Status::quoteMismatch};
    if (!affordable(a, costs)) return {Status::funds};

    if (field<Address>(&o.minister, 0) != base + layout::minister) return {Status::country};
    const auto* ai = field<const CountryAI*>(&o.minister, 8);
    if (!ai || field<Address>(ai, 0) != base + layout::countryAI) return {Status::country};
    const Word payer = field<Word>(ai, 0x3a0);
    const auto* owner = reinterpret_cast<OwnerCountry>(base + layout::ownerCountry)(ai);
    if (key(payer) != a.country || !owner || field<Address>(owner, 0) != base + layout::country ||
        field<Word>(owner, 0x20) != payer) return {Status::country};
    if (!o.yardAndQueueVerified || field<Address>(&o.queue, 0) != base + layout::yardQueue ||
        key(field<Word>(&o.queue, 8)) != a.queue || field<Word>(&o.queue, 44) != 0)
        return {Status::yard};
    const auto* ship = &o.design;
    if (field<Address>(ship, 0) != base + layout::implementation ||
        key(field<Word>(ship, 0x530)) != a.design || field<Word>(ship, 0x52c) != a.stage ||
        !reinterpret_cast<Valid>(base + layout::validDesign)(ship)) return {Status::design};
    const auto* design = reinterpret_cast<Resolve>(base + layout::baseDesign)(ship);
    if (!design || field<Address>(design, 0) != base + layout::design ||
        key(field<Word>(design, 16)) != a.design || field<Word>(design, 0x114) != 0 ||
        a.stage >= field<Word>(design, 44)) return {Status::design};
    const auto* stage = reinterpret_cast<StageAt>(base + layout::stageAt)(design, a.stage);
    if (!stage || field<const ShipSize*>(stage, 8) != &o.size ||
        field<Address>(&o.size, 0) != base + layout::size ||
        !reinterpret_cast<CanBuild>(base + layout::canBuild)(design, owner, a.stage, nullptr))
        return {Status::design};
    // Owner type zero has no federation/community offset in list 9.
    const Word slot = field<Word>(&o.size, 8);
    if (slot > INT32_MAX || key(slot) != a.size) return {Status::design};
    r.status = Status::demand;
    r.wanted = reinterpret_cast<Demand>(base + layout::demand)(ai, naval, slot, 0);
    if (r.wanted <= 0) return r;
    {
        // Own and discard a quote only. The engine creates its own order
        // and checks eligibility, the AI budget and upkeep again at post.
        std::unique_ptr<Command, Release> quote{
            new (std::nothrow) Command(reinterpret_cast<OrdinaryFactory>(
                base + layout::ordinaryFactory)(payer, &o.queue, ship)),
            Release{reinterpret_cast<Destroy>(base + layout::destroy)}};
        r.status = Status::payload;
        if (!sameShip(base, quote.get(), a)) return r;
        Step step = Step::eligibility;
        if (!quoted(base, *quote, costs, step)) {
            r.status = step == Step::quoteMismatch ? Status::quoteMismatch : Status::eligibility;
            return r;
        }
    }
    r.status = Status::accountChanged;
    if (!sameStock(base, owner, costs)) return r;
    Inbox inbox;
    r.status = Status::competing;
    if (!inbox.capture(base, ai, slot, r)) return r;
    r.status = Status::permission;
    if (!consume(o.trialDirectory)) return r;
    r.status = Status::unconfirmed;
    r.attempted = true;
    reinterpret_cast<Post>(base + layout::postShip)(&o.minister, ship, &o.queue, slot);
    inbox.check(base, ai, slot, a, r);
    return r;
}
} // namespace domestic
} // namespace sihai::navy::mac
