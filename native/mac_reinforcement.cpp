// Experimental, local Stellaris 4.6.2 (9281) Apple Silicon ONLY.
// No detours, loader, input emulation, remote process or executable writes.
#include "mac_reinforcement.hpp"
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
struct Queue;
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

Address localImage() noexcept {
    constexpr std::uint8_t id[] = {
        0x71,0x87,0x79,0x1d,0x52,0x27,0x3b,0x7c,
        0xa4,0xd1,0xe3,0x97,0x60,0xed,0x1d,0xa2
    };
    const auto* h = reinterpret_cast<const mach_header_64*>(_dyld_get_image_header(0));
    if (!h || h->magic != MH_MAGIC_64 || h->cputype != CPU_TYPE_ARM64 ||
        h->filetype != MH_EXECUTE) return 0;
    const auto* p = reinterpret_cast<const std::byte*>(h + 1);
    auto left = h->sizeofcmds;
    for (Word i = 0; i < h->ncmds; ++i) {
        if (left < sizeof(load_command)) return 0;
        const auto* c = reinterpret_cast<const load_command*>(p);
        if (c->cmdsize < sizeof(*c) || c->cmdsize > left) return 0;
        if (c->cmd == LC_UUID && c->cmdsize == sizeof(uuid_command)) {
            const auto* u = reinterpret_cast<const uuid_command*>(p);
            return std::memcmp(u->uuid, id, sizeof(id)) == 0 ? reinterpret_cast<Address>(h) : 0;
        }
        left -= c->cmdsize;
        p += c->cmdsize;
    }
    return 0;
}

template<class T> T field(const void* obj, std::size_t offset) noexcept {
    T value{};
    std::memcpy(&value, static_cast<const std::byte*>(obj) + offset, sizeof(T));
    return value;
}

// One non-reusable permission per isolated trial, even on reload or
// an ambiguous return. No personal profile lookup. Never remove a marker.
bool consume(int directory) noexcept {
    struct stat s{};
    if (directory < 0 || fstat(directory, &s) || !S_ISDIR(s.st_mode) ||
        s.st_uid != geteuid() || (s.st_mode & 0077) != 0) return false;
    const int fd = openat(directory, "sihai-reinforcement.spent",
                          O_CREAT | O_EXCL | O_NOFOLLOW | O_WRONLY | O_CLOEXEC, 0600);
    if (fd == -1) return false;
    const bool ok = fsync(fd) == 0;
    return close(fd) == 0 && ok && fsync(directory) == 0;
}

struct Release {
    Destroy destroy;
    void operator()(Command* c) const noexcept {
        destroy(c);
        delete c;
    }
};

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

    bool quoted(const Command& c, std::span<const Cost> costs) const noexcept {
        const Word n = reinterpret_cast<ResourceCount>(base_ + layout::resourceCount)();
        if (n == 0 || n > maxItems || costs.size() != n) return false;
        std::array<std::int64_t, maxItems> prices{};
        Quote q{nullptr, {prices.data(), n, n, nullptr}, base_ + layout::backing,
                prices.data(), n};
        q.view = &q.local;
        q.local.backing = &q.allocator;
        if (!reinterpret_cast<Check>(base_ + layout::quote)(&c, &q, nullptr)) return false;
        step_ = Step::quoteMismatch;
        if (q.view != &q.local || q.local.items != prices.data() ||
            q.local.capacity != n || q.local.count != n || q.local.backing != &q.allocator ||
            q.allocator != base_ + layout::backing || q.storage != prices.data() ||
            q.length != n) return false;
        // assess already established distinct, non-zero resource keys.
        for (const auto& cost : costs)
            if (!cost.resource || cost.resource > n || prices[cost.resource - 1] != cost.price)
                return false;
        return true;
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
        for (const Cost& cost : r.costs) {
            if (!cost.price) continue;
            if (approved.empty() || approved.front() != Charge{cost.resource, cost.price})
                return no;
            approved = approved.subspan(1);
        }
        if (!approved.empty()) return no;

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
        if (!quoted(*cmd, r.costs)) return no;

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
        if (!returned && !n) { step_ = Step::refused; return no; }
        step_ = Step::unconfirmed;
        if (!n) return {};
        const auto* entries = field<const Command* const*>(ai, 0x540);
        if (n != 1 || !entries || !*entries || *entries == cmd.get() ||
            field<Address>(*entries, 0) != base_ + layout::queueCommand ||
            field<const void*>(*entries, 32) == payload) {
            // ABI mismatch. Never free state the game may still reference.
            // At most this one candidate can be quarantined per trial.
            (void)cmd.release();
            return {};
        }
        if (!returned || !matches(*entries, m, p)) return {};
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
} // namespace sihai::navy::mac
