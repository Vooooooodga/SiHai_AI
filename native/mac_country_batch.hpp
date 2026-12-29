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
#if defined(SIHAI_MAC_MUSTER_TRIAL) && SIHAI_MAC_MUSTER_TRIAL == 1
#include "mac_trial_guard.hpp"
#if defined(SIHAI_MAC_FRONTIER_TRIAL) && SIHAI_MAC_FRONTIER_TRIAL == 1
#include "local_growth.hpp"
#endif
#endif

namespace sihai::batch {
namespace layout {
#include "mac_462.inc"
#if defined(SIHAI_MAC_FRONTIER_TRIAL) && SIHAI_MAC_FRONTIER_TRIAL == 1
#if !defined(SIHAI_MAC_MUSTER_TRIAL) || SIHAI_MAC_MUSTER_TRIAL != 1
#error Frontier trial requires the guarded private host
#endif
#include "mac_frontier.inc"
#include "mac_actions.inc"
#endif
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
inline constexpr bool reviewRequested = false; // Legacy log decoding only.
inline bool batchOnly() noexcept { return enabled() && standaloneBatch; }
inline bool accepting() noexcept {
    return enabled() && !closing.load(std::memory_order_acquire);
}
inline void stopAccepting() noexcept {
    closing.store(true, std::memory_order_release);
}

#if defined(SIHAI_MAC_MUSTER_TRIAL) && SIHAI_MAC_MUSTER_TRIAL == 1
inline constinit bool musterTrial{};
inline constinit bool frontierTrial{}, frontierChange{}, claimTrial{}, surveyTrial{};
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
#if defined(SIHAI_MAC_MUSTER_TRIAL) && SIHAI_MAC_MUSTER_TRIAL == 1
        bool site = false;
#if defined(SIHAI_MAC_FRONTIER_TRIAL) && SIHAI_MAC_FRONTIER_TRIAL == 1
        claimTrial = !std::strcmp(mode, "claim-control") || !std::strcmp(mode, "claim-once");
        surveyTrial = !std::strcmp(mode, "survey-control") || !std::strcmp(mode, "survey-once");
        site = surveyTrial || claimTrial || !std::strcmp(mode, "frontier-control") || !std::strcmp(mode, "frontier-once");
#endif
        if ((!site && std::strcmp(mode, "muster-once")) || !standalone ||
            std::getenv("SIHAI_RC29_REVIEW")) return reject("unsupported_mode");
        if (image != ::sihai::trial::localImage()) return reject("host_image_mismatch");
        const auto* expected = std::getenv("SIHAI_RC29_RUN");
        expectedRun = expected ? policy::Run::parse(expected) : 0;
        if (!expectedRun) return reject("invalid_run");
        frontierTrial = site;
        frontierChange = site && (!std::strcmp(mode, "frontier-once") || !std::strcmp(mode,"claim-once") ||
                                  !std::strcmp(mode, "survey-once"));
        musterTrial = !site;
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
inline constexpr std::string_view controlTag{"shm4c_"}, treatmentTag{"shm4t_"};
static_assert(controlTag.size() + policy::Run::digits <= 22 &&
              treatmentTag.size() + policy::Run::digits <= 22);
struct Flags {
    bool valid{}, probe{}, proof{}, order{}, deadline{}, save{}, push{}, stellar{}, conflict{};
    policy::Decision motive{};
    policy::Context context{};
    policy::Sample sample{};
    policy::Run run{}, witness{};
    bool idle{}, sampled{};
#if defined(SIHAI_MAC_MUSTER_TRIAL) && SIHAI_MAC_MUSTER_TRIAL == 1
    policy::Run musterRun{};
    bool treatment{};
    policy::Sample roster{};
    bool alarm{}, disadvantaged{}, assessed{}, reviewed{};
    bool baseline{}, otherConflict{}, subject{};
    bool funded{}, shipBid{}, committed{}, mandateWindow{};
#endif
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
#if defined(SIHAI_MAC_MUSTER_TRIAL) && SIHAI_MAC_MUSTER_TRIAL == 1
        // The ordinary reserve veto counts a conquest bid as a rival.
        // Keep it separate only in the isolated trial. The original veto
        // still applies whenever the corresponding funding check is absent.
        if (musterTrial && name == "sh_w30_ship") { flags.shipBid = true; continue; }
        if (musterTrial && name == "sh_w30_committed") { flags.committed = true; continue; }
        if (name == "sh_w30_window") flags.mandateWindow = true;
        if (name == "sh220_funded") flags.funded = true;
        if (name == "sh222_alarm") flags.alarm = true;
        if (name == "sh222_reviewed") flags.reviewed = true;
        if (name == "sh_defend") flags.disadvantaged = true;
        if (name == "sh_any_assessment") flags.assessed = true;
        if (name.starts_with("sh222_slot")) flags.roster.see(name,"sh222_slot");
        // Run::see invalidates a repeated stamp, including mixed arms.
        if (name.starts_with(controlTag)) flags.musterRun.see(name, controlTag);
        else if (name.starts_with(treatmentTag)) {
            flags.musterRun.see(name, treatmentTag);
            flags.treatment = true;
        }
        else if (name == "sh220_base") flags.baseline = true;
        else if (name != "sh166_save" && policy::conflicting(name)) flags.otherConflict = true;
        else if (name == "sh_role65_subject") flags.subject = true;
#endif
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
};

// A pair means an ordinary request followed by its list-9 adjustment.
// It cannot identify an eventual yard order or delivery.
inline Pending pending(const void* ai, Word payer, Word start = 0) noexcept {
    const auto items = value<View>(ai, 0x540);
    if (!items.valid(256) || start > items.count) return {};
    Pending result{true, items.count};
    for (Word i = start; i < items.count; ++i) {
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
        const auto* next = items.item(i+1);
        if (matches(next, layout::adjustment) && value<Word>(next, 28) == 9 &&
            value<Word>(next, 32) <= INT32_MAX &&
            value<Word>(next, 36) == 0 && value<Word>(next, 40) == UINT32_MAX &&
            value<Word>(next, 44) == payer) {
            ++result.domesticPairs;
            result.design = design;
            result.queue = queue;
            result.slot = value<Word>(next, 32);
        }
    }
    return result;
}

struct Totals {
    Word actors{}, resolved{}, sets{}, stellar{}, probes{}, grants{}, ministers{}, pairs{};
};

#if defined(SIHAI_MAC_MUSTER_TRIAL) && SIHAI_MAC_MUSTER_TRIAL == 1
// Only the developer build contains this branch. A private trial directory,
// an explicit empty permit in that directory, and a new in-game decision
// are all necessary. consume() is shared with both existing order paths.
inline bool spendTrial() noexcept {
    const char* path = std::getenv("SIHAI_RC29_TRIAL_DIR");
    if (!path || *path != '/') return false;
    const int fd = open(path, O_DIRECTORY | O_RDONLY | O_NOFOLLOW | O_CLOEXEC);
    if (fd < 0) return false;
    struct stat token{};
    const char* permission = surveyTrial ? "sihai-survey-once.allow" :
                             claimTrial ? "sihai-claim-once.allow" :
                             frontierTrial ? "sihai-frontier-once.allow" : "sihai-muster-once.allow";
    const bool ok = fstatat(fd, permission, &token, AT_SYMLINK_NOFOLLOW) == 0 &&
                    S_ISREG(token.st_mode) && token.st_nlink == 1 && token.st_size == 0 &&
                    token.st_uid == geteuid() && (token.st_mode & 0777) == 0600 &&
                    ::sihai::trial::consume(fd);
    return close(fd) == 0 && ok;
}

#include "natural_ship.inc"
#if defined(SIHAI_MAC_FRONTIER_TRIAL) && SIHAI_MAC_FRONTIER_TRIAL == 1
#include "growth_receipt.inc"
#include "natural_frontier.inc"
#include "natural_survey.inc"
#endif
#endif

template<typename Resolve>
void observe(std::uint64_t tick, char path, void* const* countries, int end,
             Resolve resolve) noexcept {
#if defined(SIHAI_MAC_MUSTER_TRIAL) && SIHAI_MAC_MUSTER_TRIAL == 1
    // Natural purchases are witnessed in the owner's task. No second
    // country scan and no access to another AI's pending commands.
    if (musterTrial || frontierTrial) return;
#endif
    if (!accepting() || !countries || end < 1 || end > 4096 ||
        busy.test_and_set(std::memory_order_acquire)) return;
    struct Unlock { ~Unlock() { busy.clear(std::memory_order_release); } } unlock;
    const auto seq = static_cast<unsigned long long>(tick);
    const auto names = value<View>(reinterpret_cast<const void*>(base + layout::flagNames), 8);
    const int main = pthread_main_np();
    Totals total{};
    bool emittedCountry = false;
    for (int i = 0; i < end; ++i) {
        const auto* ai = countries[i];
        if (!matches(ai, layout::countryAI)) continue;
        ++total.actors;
        const auto id = value<Word>(ai, mt::kAiCountryHandleOffset);
        if (id == UINT32_MAX) continue;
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
        const auto before = pending(ai, id);
        total.pairs += before.domesticPairs;
        if (!flags.probe && !flags.order && !flags.proof) continue;
        emittedCountry = true;
        total.probes += flags.probe;
        total.grants += flags.granted();
        const auto wars = value<Word>(country, mt::kCountryWarsCntOffset);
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
    if (tick < 12 || tick % 360 == 0 || emittedCountry)
        record("SIHAI BATCH tick=%llu branch=%c main=%d count=%d ai=%u resolved=%u sets=%u "
               "names=%u stellar=%u probe=%u grants=%u ministers=%u original_pairs=%u",
               seq, path, main, end, total.actors, total.resolved, total.sets, names.count,
               total.stellar, total.probes, total.grants, total.ministers, total.pairs);
}

} // namespace sihai::batch
