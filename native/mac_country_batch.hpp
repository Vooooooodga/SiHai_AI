#pragma once

// Source extension to TrueMultiThreadingStellaris v1.2.0's existing Mac
// country batches. The default build does not call any game function.
// No files are polled, no callback is registered by static initialization.
#include "opt_mac_ai.h"
#include "mobilization.hpp"
#include <array>
#include <atomic>
#include <cstddef>
#include <cstdint>
#include <cstdlib>
#include <cstring>
#include <pthread.h>
#include <string_view>
#if defined(SIHAI_MAC_DOMESTIC_TRIAL) && SIHAI_MAC_DOMESTIC_TRIAL == 1
#include <mach-o/dyld.h>
#include "mac_trial_guard.hpp"
#endif

namespace sihai::batch {
namespace layout {
#include "mac_462.inc"
}
namespace mt = mts::mac::mac_ai_rva;
namespace policy = ::sihai::navy::mobilization;
using Word = std::uint32_t;
using Address = std::uintptr_t;
static_assert(sizeof(Address) == 8 && layout::countryPool == mt::kGlobalCountryPoolPtr);
static_assert(mt::kAiCountryHandleOffset == 0x3a0 && mt::kCountryHandleOffset == 0x20);

inline constinit Address base{};
inline constinit mts::mac::MacLogFn record{};
inline constinit std::atomic_flag busy{};
inline constinit std::atomic<bool> running{false};
inline bool enabled() noexcept { return running.load(std::memory_order_acquire); }
// The launch configuration is immutable once registered. Closing the
// callback must not switch the host back into a different scheduling mode.
inline constinit bool standaloneBatch{};
inline constinit std::atomic<bool> closing{false};
inline constinit bool reviewRequested{};
inline bool batchOnly() noexcept { return enabled() && standaloneBatch; }
inline bool accepting() noexcept {
    return enabled() && !closing.load(std::memory_order_acquire);
}
inline void stopAccepting() noexcept {
    closing.store(true, std::memory_order_release);
}

#if defined(SIHAI_MAC_DOMESTIC_TRIAL) && SIHAI_MAC_DOMESTIC_TRIAL == 1
inline constinit bool domesticTrial{};
inline constinit std::uint64_t expectedRun{};
inline constinit std::atomic_flag claimed{};
#endif

inline bool begin(Address image, mts::mac::MacLogFn log, bool standalone) noexcept {
    const auto* mode = std::getenv("SIHAI_RC29_BATCH");
    if (!log || enabled()) return false;
    auto reject = [log](const char* why) {
        log("SH_TRIAL rejected=%s", why);
        return false;
    };
    if (!mode || !*mode) return reject("missing_mode");
    if (!image) return reject("missing_host_image");
    if (std::strcmp(mode, "observe") != 0) {
#if defined(SIHAI_MAC_DOMESTIC_TRIAL) && SIHAI_MAC_DOMESTIC_TRIAL == 1
        if (std::strcmp(mode, "domestic-once") != 0) return reject("unsupported_mode");
        const auto executable = ::sihai::trial::localImage();
        if (!executable) return reject("executable_identity");
        if (image != executable) return reject("host_image_mismatch");
        // Index zero is diagnostic only. Never trust it as authorization.
        log("SH_TRIAL executable_verified=1 first_image_is_executable=%u",
            unsigned(reinterpret_cast<Address>(_dyld_get_image_header(0)) == executable));
        const auto* expected = std::getenv("SIHAI_RC29_RUN");
        expectedRun = expected ? policy::Run::parse(expected) : 0;
        if (!expectedRun) return reject("invalid_run");
        if (const auto* review = std::getenv("SIHAI_RC29_REVIEW")) {
            if (std::strcmp(review, "routine-once") != 0 || !standalone)
                return reject("invalid_review");
            reviewRequested = true;
        }
        log("SH_TRIAL routine_permitted=%u", unsigned(reviewRequested));
        domesticTrial = true;
#else
        return reject("observer_only_build");
#endif
    }
    base = image;
    record = log;
    standaloneBatch = standalone;
    log("SIHAI BATCH mode=%s version=9281 schema=6", mode);
    log("SIHAI MANDATE version=6");
    running.store(true, std::memory_order_release);
    return true;
}

template<typename T>
T value(const void* object, std::size_t offset) noexcept {
    T result{};
    std::memcpy(&result, static_cast<const std::byte*>(object) + offset, sizeof(T));
    return result;
}
inline bool matches(const void* object, Address table) noexcept {
    return object && value<Address>(object, 0) == base + table;
}

// CPdxArray has the same metadata for flag keys, ministers and commands.
// Do not retain its buffer, or any country object, beyond this callback.
struct View {
    const void* data;
    Word capacity, count;
    bool valid(Word limit) const noexcept {
        return count <= capacity && count <= limit && (!count || data);
    }
    const void* item(Word i) const noexcept {
        return i < count ? value<const void*>(data, sizeof(void*)*i) : nullptr;
    }
};
static_assert(sizeof(View) == 16);

inline constexpr std::string_view witnessTag{"shobs_"};
static_assert(witnessTag.size() + policy::Run::digits <= 22);
struct Flags {
    bool valid{}, probe{}, proof{}, order{}, deadline{}, save{}, push{}, stellar{}, conflict{};
    policy::Decision motive{};
    policy::Context context{};
    policy::Sample sample{};
    policy::Run run{}, witness{};
    bool idle{}, sampled{};
    bool routine() const noexcept {
        return motive.confirmed() == policy::Purpose::routine;
    }
    Word sampleSlot() const noexcept {
        const bool active = save || push || routine();
        return (sampled == active && idle != active && !(save && push) &&
                !(routine() && (save || push || deadline))) ? sample.slot() : 0;
    }
    // Keep the observed script grant distinct from native admission.
    bool granted() const noexcept {
        if (!valid || !probe || !proof || !order || !stellar || save || conflict) return false;
        if (routine())
            return reviewRequested && context.reviewMaterial && !push && !deadline &&
                   sampled && !idle && context.accepts(policy::OrderPath::domesticPlanner);
        return deadline && push && !context.reviewMaterial;
    }
    policy::Veto veto() const noexcept {
        return order ? context.veto(motive.confirmed(), policy::OrderPath::domesticPlanner)
                     : policy::Veto::none;
    }
};

inline Flags readFlags(const void* country, View names) noexcept {
    const auto ids = value<View>(country, 0x1e20 + 0x10);
    if (!ids.valid(8192) || !names.valid(65535)) return {};
    Flags flags{};
    for (Word i = 0; i < ids.count; ++i) {
        const auto id = value<std::uint16_t>(ids.data, 2U*i);
        if (id >= names.count) return {};
        // All keys of interest are short. Never follow a string's heap data.
        const auto* key = static_cast<const char*>(names.data) + 40U*id;
        const auto length = static_cast<unsigned char>(key[23]);
        // Both sh_* and sh166_* are live country keys. Only skip long
        // strings. Every decision below uses an exact short-name match.
        if (length > 22) continue;
        if (key[length] != '\0') return {};
        const std::string_view name(key, length);
        flags.context.see(name);
        if (name == "sh_native_probe1") flags.probe = true;
        else if (name == "sh166_proof2") flags.proof = true;
        else if (name == "sh_native_order1") flags.order = true;
        else if (name == "sh166_push") flags.push = true;
        else if (name == "sh166_deadline") flags.deadline = true;
        else if (name == "sh169_sampled") flags.sampled = true;
        else if (name == "sh169_idle") flags.idle = true;
        else if (name == "sh_stellar79") flags.stellar = true;
        else if (name.starts_with(policy::Run::prefix)) flags.run.see(name);
        else if (name.starts_with(witnessTag)) flags.witness.see(name, witnessTag);
        else if (name.starts_with(policy::Sample::prefix)) flags.sample.see(name);
        else if (policy::conflicting(name)) {
            flags.conflict = true;
            if (name == "sh166_save") flags.save = true;
        } else if (name.starts_with("sh166_") || name.starts_with("sh169_") || name.starts_with("sh214_"))
            flags.motive.see(name);
    }
    flags.valid = true;
    return flags;
}

inline const void* interior(const void* ai) noexcept {
    const auto list = value<View>(ai, 0x348);
    if (!list.valid(64)) return nullptr;
    const void* result = nullptr;
    for (Word i = 0; i < list.count; ++i) {
        const auto* m = list.item(i);
        if (!matches(m, layout::minister)) continue;
        if (result || value<const void*>(m, 8) != ai) return nullptr;
        result = m;
    }
    return result;
}

struct Pending {
    bool valid{};
    Word total{}, builds{}, domesticPairs{};
    Word design{UINT32_MAX}, queue{UINT32_MAX}, slot{UINT32_MAX};
    Word sameBuilds{}, samePairs{};
};

// A repeated design/queue/slot is not a unique order ID. Count every
// occurrence, including a matching build without a matching adjustment.
struct Signature { Word design, queue, slot; };
inline Pending pending(const void* ai, Word payer, const Signature* compare = nullptr) noexcept {
    const auto items = value<View>(ai, 0x540);
    if (!items.valid(256)) return {};
    Pending result{true, items.count};
    for (Word i = 0; i < items.count; ++i) {
        const auto* cmd = items.item(i);
        if (!cmd) return {};
        if (!matches(cmd, layout::queueCommand)) continue;
        ++result.builds;
        const auto* item = value<const void*>(cmd, 32);
        const auto queue = value<Word>(cmd, 44);
        if (value<Word>(cmd, 40) != payer || queue == UINT32_MAX ||
            !matches(item, layout::ship) ||
            value<Address>(item, 8) != base+layout::implementation) continue;
        const auto design = value<Word>(item, 0x538);
        if (design == UINT32_MAX) continue;
        const bool same = compare && compare->design == design && compare->queue == queue;
        if (same) ++result.sameBuilds;
        const auto* next = items.item(i+1);
        if (matches(next, layout::adjustment) && value<Word>(next, 28) == 9 &&
            value<Word>(next, 32) <= INT32_MAX &&
            value<Word>(next, 36) == 0 && value<Word>(next, 40) == UINT32_MAX &&
            value<Word>(next, 44) == payer) {
            ++result.domesticPairs;
            result.design = design;
            result.queue = queue;
            result.slot = value<Word>(next, 32);
            if (same && compare->slot == result.slot) ++result.samePairs;
        }
    }
    return result;
}

struct Totals {
    Word actors{}, resolved{}, sets{}, stellar{}, probes{}, grants{}, ministers{}, pairs{};
};

#if defined(SIHAI_MAC_DOMESTIC_TRIAL) && SIHAI_MAC_DOMESTIC_TRIAL == 1
// Only the developer build contains this branch. A private trial directory,
// an explicit empty permit in that directory, and a new in-game decision
// are all necessary. consume() is shared with both existing order paths.
inline bool spendTrial() noexcept {
    const char* path = std::getenv("SIHAI_RC29_TRIAL_DIR");
    if (!path || *path != '/') return false;
    const int fd = open(path, O_DIRECTORY | O_RDONLY | O_NOFOLLOW | O_CLOEXEC);
    if (fd < 0) return false;
    struct stat token{};
    const bool ok = fstatat(fd, "sihai-domestic-once.allow", &token, AT_SYMLINK_NOFOLLOW) == 0 &&
                    S_ISREG(token.st_mode) && token.st_nlink == 1 && token.st_size == 0 &&
                    token.st_uid == geteuid() && (token.st_mode & 0777) == 0600 &&
                    ::sihai::trial::consume(fd);
    return close(fd) == 0 && ok;
}

// Only this numeric observation survives one batch. It is never used as
// authority to issue or repeat a request. Guarded by observe()'s busy flag.
struct Recheck {
    unsigned long long source{};
    Word payer{};
    Signature key{};
};
inline constinit Recheck nextBatch{};

// Retain only within the current synchronous outer batch. No pending
// request, name, country pointer or approval survives to the next day.
struct DomesticBid {
    int index{-1};
    Word payer{UINT32_MAX};
    Word slot{};
    // Borrowed only for identity comparison within this callback. Never
    // dereference a saved address or carry it across days.
    const void *firstAI{}, *firstCountry{}, *firstMinister{};
    Word firstSelection{};
    policy::ShipInput firstMaterial{};
    bool alreadyOccupied{};
    std::uint64_t seen{};
    bool unnumbered{}, wrongRun{};
    policy::Purpose purpose{policy::Purpose::none};
    policy::Veto veto{policy::Veto::none};
    bool inconsistent{};
    Word routineGrants{};

    // Only the explicit single-call test can nominate peers. Every peer
    // supplies its own material, minister, slot and authorization. In a
    // mixed or strategic batch retain the old last-row diagnostic and
    // refuse multiple grants. Never transfer an actual empire's mandate.
    bool routineBatch(Word grants) const noexcept {
        return reviewRequested && grants && routineGrants == grants;
    }
    void consider(int position, Word id, Word count, const Flags& flags, const Pending& inbox,
                  const void* ai, const void* country, const void* minister) noexcept {
        routineGrants += flags.routine();
        // Keep the first eligible native row in traversal order. The
        // final busy row is retained only to explain a full refusal.
        if (routineBatch(count) && index >= 0 && !alreadyOccupied && veto == policy::Veto::none)
            return;
        index = position;
        payer = id;
        slot = flags.sampleSlot();
        firstAI = ai;
        firstCountry = country;
        firstMinister = minister;
        firstSelection = flags.context.selection();
        firstMaterial = flags.context.material;
        alreadyOccupied = inbox.total != 0;
        purpose = flags.motive.confirmed();
        veto = flags.veto();
    }

    template<typename Resolve>
    void finish(unsigned long long tick, char path, const Totals& totals, int end,
                void* const* countries, Resolve resolve) const noexcept {
        if (!domesticTrial || claimed.test(std::memory_order_acquire) || !totals.grants)
            return;
        auto decline = [=, this](const char* reason) {
            record("SIHAI DOMESTIC tick=%llu country=%u skip=%s grants=%u",
                   tick, payer, reason, totals.grants);
        };
        // Branch 1 is the only outer path observed in our first local run.
        if (path != '1' || !pthread_main_np() || base != ::sihai::trial::localImage())
            return decline("context");
        if (inconsistent || (totals.grants != 1 && !routineBatch(totals.grants)) ||
            index < 0 || index >= end ||
            totals.actors != static_cast<Word>(end) || totals.sets != totals.actors)
            return decline("ambiguous_batch");
        // Require traceability in the single-use trial, in addition to
        // the existing mandate. The slot never chooses an AI or a payer.
        if (!expectedRun || wrongRun) return decline("run");
        if (unnumbered || !slot) return decline("sample");
        if (veto != policy::Veto::none) return decline("drift");
        // A pre-existing order may already have been handed off by the
        // time we look again. Do not treat its disappearance as permission.
        if (alreadyOccupied) return decline("prior_inbox");
        const auto* ai = countries[index];
        const auto* country = resolve(payer);
        if (ai != firstAI || country != firstCountry || !matches(ai, layout::countryAI) ||
            value<Word>(ai, mt::kAiCountryHandleOffset) != payer ||
            !matches(country, layout::country) ||
            value<Word>(country, mt::kCountryHandleOffset) != payer ||
            value<Word>(country, mt::kCountryWarsCntOffset) != 0)
            return decline("owner_or_war");
        const auto* minister = interior(ai);
        if (!minister || minister != firstMinister) return decline("minister");
        const auto names = value<View>(reinterpret_cast<const void*>(base + layout::flagNames), 8);
        const auto fresh = readFlags(country, names);
        if (!fresh.granted()) return decline("mandate");
        if (fresh.run.id() != expectedRun) return decline("run");
        if (fresh.sampleSlot() != slot) return decline("sample");
        if (purpose == policy::Purpose::none || purpose != fresh.motive.confirmed())
            return decline("reason");
        // A targeted trial may never consume its token on a coincident
        // strategic mobilization, or vice versa.
        if ((purpose == policy::Purpose::routine) != reviewRequested) return decline("reason");
        if (const auto now = fresh.veto(); now != policy::Veto::none)
            return decline(policy::changed(now));
        if (fresh.context.material != firstMaterial)
            return decline("recheck_material");
        if (purpose == policy::Purpose::response && fresh.context.selection() != firstSelection)
            return decline("recheck_peer");
        const auto before = pending(ai, payer);
        if (!before.valid) return decline("unknown_inbox");
        if (before.total) return decline("occupied_inbox");
        // Check only whether list 9 has entries. The game alone selects a
        // ship type with positive domestic demand and a valid design/yard.
        const auto needs = value<View>(ai, 0x10 + 9 * 24);
        if (!needs.valid(4096)) return decline("unknown_strategy_list");
        if (!needs.count) return decline("no_strategy_entries");
        if (!accepting() || claimed.test_and_set(std::memory_order_acq_rel)) return;
        if (!spendTrial()) return decline("permission_spent_or_missing");
        if (!accepting()) return;
        record("SIHAI DOMESTIC tick=%llu country=%u attempt=1 before=0 entries=%u",
               tick, payer, needs.count);
        // One evaluation with owner type 0, no forced design, demand,
        // budget bypass or manual deduction. Calling the planner does not
        // guarantee an order. Never retry, including on an empty return.
        using PlanOwnShips = void (*)(void*, Word);
        reinterpret_cast<PlanOwnShips>(base + layout::planDomestic)(
            const_cast<void*>(minister), 0);
        if (countries[index] != ai || resolve(payer) != country ||
            !matches(ai, layout::countryAI) ||
            value<Word>(ai, mt::kAiCountryHandleOffset) != payer ||
            !matches(country, layout::country) ||
            value<Word>(country, mt::kCountryHandleOffset) != payer ||
            interior(ai) != minister) {
            record("SIHAI DOMESTIC tick=%llu country=%u outcome=identity_changed", tick, payer);
            return;
        }
        const auto after = pending(ai, payer);
        if (after.valid && after.total == 2 && after.builds == 1 && after.domesticPairs == 1) {
            record("SIHAI DOMESTIC tick=%llu country=%u outcome=pending_pair "
                   "design=%u queue=%u slot=%u", tick, payer, after.design, after.queue, after.slot);
            nextBatch = {tick, payer, {after.design, after.queue, after.slot}};
        } else {
            record("SIHAI DOMESTIC tick=%llu country=%u outcome=%s valid=%u after=%u builds=%u pairs=%u",
                   tick, payer, after.valid && !after.total ? "empty" : "unconfirmed",
                   unsigned(after.valid), after.total, after.builds, after.domesticPairs);
        }
    }
};
#endif

template<typename Resolve>
void observe(std::uint64_t tick, char path, void* const* countries, int end,
             Resolve resolve) noexcept {
    if (!accepting() || !countries || end < 1 || end > 4096 ||
        busy.test_and_set(std::memory_order_acquire)) return;
    struct Unlock { ~Unlock() { busy.clear(std::memory_order_release); } } unlock;
    const auto seq = static_cast<unsigned long long>(tick);
    const auto names = value<View>(reinterpret_cast<const void*>(base + layout::flagNames), 8);
    const int main = pthread_main_np();
    Totals total{};
    bool emittedCountry = false;
#if defined(SIHAI_MAC_DOMESTIC_TRIAL) && SIHAI_MAC_DOMESTIC_TRIAL == 1
    DomesticBid bid{};
    const auto check = nextBatch;
    nextBatch = {};
    Word seenPayer{};
    std::uint64_t witness{};
    Pending sampled{};
#endif
    for (int i = 0; i < end; ++i) {
        const auto* ai = countries[i];
        if (!matches(ai, layout::countryAI)) continue;
        ++total.actors;
        const auto id = value<Word>(ai, mt::kAiCountryHandleOffset);
        if (id == UINT32_MAX) continue;
        const Signature* compare = nullptr;
#if defined(SIHAI_MAC_DOMESTIC_TRIAL) && SIHAI_MAC_DOMESTIC_TRIAL == 1
        if (check.source && id == check.payer) {
            ++seenPayer;
            compare = &check.key;
        }
#endif
        const auto* country = resolve(id);
        if (!matches(country, layout::country) || value<Word>(country, mt::kCountryHandleOffset) != id)
            continue;
        ++total.resolved;
        const auto flags = readFlags(country, names);
        if (!flags.valid) continue;
        ++total.sets;
        total.stellar += flags.stellar;
        if (!flags.stellar && !flags.probe && !flags.order && !flags.proof) continue;
        const auto* minister = interior(ai);
        total.ministers += minister != nullptr;
        const auto before = pending(ai, id, compare);
        total.pairs += before.domesticPairs;
#if defined(SIHAI_MAC_DOMESTIC_TRIAL) && SIHAI_MAC_DOMESTIC_TRIAL == 1
        if (compare) {
            witness = flags.witness.id();
            sampled = before;
        }
#endif
        if (!flags.probe && !flags.order && !flags.proof) continue;
        emittedCountry = true;
        total.probes += flags.probe;
        total.grants += flags.granted();
        const auto wars = value<Word>(country, mt::kCountryWarsCntOffset);
#if defined(SIHAI_MAC_DOMESTIC_TRIAL) && SIHAI_MAC_DOMESTIC_TRIAL == 1
        if (flags.probe != flags.proof || flags.order != flags.granted() ||
            (flags.save && flags.push) || !before.valid || !minister || wars)
            bid.inconsistent = true;
        if (!flags.run.id() || flags.run.id() != expectedRun) bid.wrongRun = true;
        const auto slot = flags.sampleSlot();
        if (slot) {
            const auto bit = std::uint64_t{1} << (slot - 1);
            if (bid.seen & bit) bid.unnumbered = true;
            bid.seen |= bit;
        } else bid.unnumbered = true;
        if (flags.granted())
            bid.consider(i, id, total.grants, flags, before, ai, country, minister);
#endif
        if (flags.order || flags.motive.ticket || flags.context.peerTicket ||
            flags.context.approvedMaterial != policy::ShipInput::none)
            record("SIHAI MANDATE tick=%llu country=%u live=%u ticket=%u selected=%u peer_ticket=%u "
                   "material=%u approved_material=%u",
                   seq, id, flags.motive.live, flags.motive.ticket,
                   flags.context.selection(), flags.context.peerTicket,
                   Word(flags.context.material), Word(flags.context.approvedMaterial));
        record("SIHAI COUNTRY tick=%llu branch=%c country=%u probe=%u proof=%u order=%u save=%u push=%u "
               "deadline=%u conflict=%u grant=%u minister=%u wars=%u valid=%u "
               "original_pending=%u original_builds=%u original_pairs=%u veto=%u slot=%u run=%llu",
               seq, path, id, unsigned(flags.probe), unsigned(flags.proof), unsigned(flags.order),
               unsigned(flags.save), unsigned(flags.push),
               unsigned(flags.deadline), unsigned(flags.conflict), unsigned(flags.granted()),
               unsigned(minister != nullptr), wars, unsigned(before.valid),
               before.total, before.builds, before.domesticPairs, Word(flags.veto()), flags.sampleSlot(),
               static_cast<unsigned long long>(flags.run.id()));
        // A single pair has identifiable fields. With two or more the
        // scratch fields in Pending describe only the last match.
        if (before.domesticPairs == 1)
            record("SIHAI BASELINE tick=%llu country=%u design=%u queue=%u demand_slot=%u",
                   seq, id, before.design, before.queue, before.slot);
    }
    // A proof or order without a probe is a disagreement, not an empty
    // batch. Close its COUNTRY records even if no complete grant exists.
#if defined(SIHAI_MAC_DOMESTIC_TRIAL) && SIHAI_MAC_DOMESTIC_TRIAL == 1
    const bool rechecking = check.source != 0;
#else
    constexpr bool rechecking = false;
#endif
    if (tick < 12 || tick % 360 == 0 || emittedCountry || rechecking)
        record("SIHAI BATCH tick=%llu branch=%c main=%d count=%d ai=%u resolved=%u sets=%u "
               "names=%u stellar=%u probe=%u grants=%u ministers=%u original_pairs=%u",
               seq, path, main, end, total.actors, total.resolved, total.sets, names.count,
               total.stellar, total.probes, total.grants, total.ministers, total.pairs);
#if defined(SIHAI_MAC_DOMESTIC_TRIAL) && SIHAI_MAC_DOMESTIC_TRIAL == 1
    if (rechecking) {
        // Inspect only the first subsequent callback, even on a gap or
        // an ambiguous sample. Do not query any additional game objects.
        const char* missing = seq <= check.source || seq - check.source != 1 ? "gap"
            : path != '1' || !main || total.sets != Word(end) ? "context"
            : seenPayer != 1 ? "payer"
            : !witness || witness != expectedRun ? "witness"
            : !sampled.valid ? "unreadable" : nullptr;
        if (missing)
            record("SIHAI RECHECK source=%llu tick=%llu country=%u missing=%s",
                   check.source, seq, check.payer, missing);
        else
            record("SIHAI RECHECK source=%llu tick=%llu country=%u design=%u queue=%u slot=%u "
                   "total=%u builds=%u pairs=%u same_builds=%u same_pairs=%u run=%llu",
                   check.source, seq, check.payer, check.key.design, check.key.queue, check.key.slot,
                   sampled.total, sampled.builds, sampled.domesticPairs, sampled.sameBuilds,
                   sampled.samePairs, static_cast<unsigned long long>(witness));
    }
    bid.finish(seq, path, total, end, countries, resolve);
#endif
}
} // namespace sihai::batch
