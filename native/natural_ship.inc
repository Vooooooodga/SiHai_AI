// Private Mac build. Compare a zero-demand control with a single 0 -> 1
// intervention. Never call a planner twice or enqueue a command.
using Review = void (*)(void*, Word);
using Demand = std::int32_t (*)(const void*, Word, Word, Word);
inline constinit Review originalReview{};
inline constinit Demand originalDemand{};
inline constinit std::atomic<unsigned long long> activeBatch{};
inline constinit std::atomic<unsigned> skipMask{};
inline constinit std::atomic_flag firstWindow{};
#if defined(SIHAI_MAC_FRONTIER_TRIAL) && SIHAI_MAC_FRONTIER_TRIAL == 1
#include "natural_actions.inc"
#endif

struct MusterWindow {
    bool owner{};
    explicit MusterWindow(unsigned long long tick) noexcept {
        unsigned long long idle{};
        owner = tick && (frontierTrial || (musterTrial && !claimed.test())) && accepting() &&
                activeBatch.compare_exchange_strong(idle, tick);
        if (owner && !firstWindow.test_and_set())
            record(frontierTrial ? "SH_SITE window=%llu" : "SH_MUSTER window=%llu", tick);
    }
    MusterWindow(const MusterWindow&) = delete;
    ~MusterWindow() {
        if (!owner) return;
        const auto tick = activeBatch.exchange(0);
#if defined(SIHAI_MAC_FRONTIER_TRIAL) && SIHAI_MAC_FRONTIER_TRIAL == 1
        if (frontierTrial && accepting()) actions::flush(tick);
#else
        (void)tick;
#endif
    }
};

inline void noteMuster(unsigned bit, const char* reason, unsigned long long tick) noexcept {
    if (bit >= 32) return;
    if (!(skipMask.fetch_or(1u << bit) & (1u << bit)))
        record("SH_MUSTER pass=%s tick=%llu", reason, tick);
}

// Never carry a decision into another country, worker, navy or nested
// planner. The thread-local pointer is valid only during the stock call.
struct Ballot {
    const void* ai;
    unsigned long long tick;
    Word payer, slot, before;
    const char* route;
    Word roster;
    bool treatment{}, sampled{}, seen{}, otherPositive{}, repeated{};
};
inline constinit thread_local Ballot* reviewing{};
struct ReviewScope {
    Ballot* previous;
    explicit ReviewScope(Ballot* next) noexcept : previous(reviewing) { reviewing = next; }
    ReviewScope(const ReviewScope&) = delete;
    ~ReviewScope() { reviewing = previous; }
};

inline Word corvetteSlot() noexcept {
    const auto* sizes = value<const void*>(reinterpret_cast<const void*>(base + layout::shipSizes), 0);
    if (!sizes) return UINT32_MAX;
    const auto all = value<View>(sizes, 64);
    const auto military = value<View>(sizes, 168);
    if (!all.valid(4096) || !military.valid(all.count)) return UINT32_MAX;
    Word result = UINT32_MAX;
    for (Word i=0; i<military.count; ++i) {
        const auto* size = military.item(i);
        if (!matches(size, layout::size) || value<unsigned char>(size,39) != 8 ||
            std::memcmp(static_cast<const char*>(size)+16, "corvette", 9)) continue;
        const auto slot = value<Word>(size,8);
        if (result != UINT32_MAX || all.item(slot) != size) return UINT32_MAX;
        result = slot;
    }
    return result;
}

__attribute__((noinline)) inline std::int32_t readDemand(const void* ai, Word list, Word slot, Word detail) {
    const auto score = originalDemand(ai,list,slot,detail);
    if (list != 9 || detail != 0 || !reviewing) return score;
    auto& b = *reviewing;
    if (b.ai != ai || (b.slot != slot && score <= 0)) return score;
    const auto from = __builtin_extract_return_addr(__builtin_return_address(0));
    if (reinterpret_cast<Address>(from) != base + layout::demandReturn) {
        noteMuster(14,"other_query",b.tick);
        return score;
    }
    // Observe a competing positive query in this exact review, including
    // after the bid. This does not imply a second buildable ship design.
    if (b.slot != slot) {
        b.otherPositive = true;
        return score;
    }
    if (b.seen) {
        b.repeated = true;
        return score;
    }
    if (claimed.test()) return score;
    b.seen = true;
    if (score != 0) {
        if (score < 0) noteMuster(20,"negative_demand",b.tick);
        else noteMuster(15,"existing_demand",b.tick);
        return score;
    }
    // A pre-existing row might absorb a decrement. Neither arm samples it.
    const auto rows = value<View>(ai,16 + 9*24);
    if (!rows.valid(16384)) {
        noteMuster(16,"invalid_demand",b.tick);
        return score;
    }
    for (Word i=0; i<rows.count; ++i) {
        const auto* row = rows.item(i);
        if (!row) {
            noteMuster(16,"invalid_demand",b.tick);
            return score;
        }
        if (value<Word>(row,8) != slot || value<Word>(row,4) != detail) continue;
        noteMuster(17,"ambiguous_row",b.tick);
        return score;
    }
    if (!accepting() || activeBatch.load() != b.tick || claimed.test_and_set()) return score;
    if (!spendTrial() || !accepting() || activeBatch.load() != b.tick) {
        noteMuster(18,"permission_or_shutdown",b.tick);
        return score;
    }
    b.sampled = true;
    const auto adjusted = b.treatment ? score + 1 : score;
    record("SH_MUSTER sample=%s tick=%llu run=%llu country=%u slot=%u before=%u route=%s old=%d new=%d actor=%u",
           b.treatment ? "treatment" : "control",
           b.tick,static_cast<unsigned long long>(expectedRun),b.payer,b.slot,b.before,b.route,
           int(score),int(adjusted),b.roster);
    return adjusted;
}

inline void reviewShips(void* minister, Word kind) {
    const auto run = [&] { originalReview(minister,kind); };
    if (reviewing) {
        ReviewScope nested(nullptr);
        return run();
    }
    const auto tick = activeBatch.load();
    if (!tick || kind != 0 || !accepting() || claimed.test()) return run();
    const auto pass = [&](unsigned bit, const char* reason) {
        noteMuster(bit,reason,tick);
        run();
    };
    if (!matches(minister,layout::minister)) return pass(0,"minister");
    const auto* ai = value<const void*>(minister,8);
    if (!matches(ai, layout::countryAI) || interior(ai) != minister) return pass(1,"actor");
    const auto payer = value<Word>(ai, mt::kAiCountryHandleOffset);
    using Owner = const void* (*)(const void*);
    const auto* country = reinterpret_cast<Owner>(base + layout::ownerCountry)(ai);
    if (payer == UINT32_MAX || !matches(country, layout::country) ||
        value<Word>(country, mt::kCountryHandleOffset) != payer) return pass(2,"unknown_owner");
    if (value<Word>(country, mt::kCountryWarsCntOffset)) return pass(21,"at_war");
    const auto flags = readFlags(country, value<View>(reinterpret_cast<const void*>(base+layout::flagNames),8));
    if (!flags.valid || flags.musterRun.invalid) return pass(3,"invalid_flags");
    if (!flags.musterRun.id()) return pass(4,"unstamped");
    if (flags.musterRun.id() != expectedRun) return pass(5,"wrong_session");
    if (!flags.roster.slot()) return pass(29,"missing_actor");
    const bool mandate = flags.funded && flags.shipBid && flags.committed && flags.mandateWindow;
    // The same owner must still have an adverse assessment. A newer
    // mobilization replaces this short-lived defensive request, never adds to it.
    const bool alarm = flags.alarm && flags.disadvantaged && flags.assessed;
    if (flags.shipBid || flags.committed || flags.funded) {
        if (!mandate) return pass(19,"no_funded_mandate");
        if (flags.push || flags.baseline) return pass(22,"overlapping_bid");
    } else if (!flags.push && !alarm && !flags.baseline) return pass(6,"no_demand_signal");
    const auto& c = flags.context;
    if (!flags.stellar || !c.start || !c.campaign || c.retired || flags.subject)
        return pass(7,"ineligible_country");
    if (!c.modeValid || c.paused) return pass(23,"inactive_mode");
    if (flags.otherConflict || flags.order) return pass(24,"competing_order");
    if (c.priority) return pass(25,"other_priority");
    if (flags.save) return pass(8,"saving_reserve");
    if (!mandate && !flags.push && !alarm && c.cast) return pass(26,"secret_baseline");
    if (flags.push && !flags.deadline) return pass(27,"expired_push");
    if (flags.push && c.material != policy::ShipInput::alloy) return pass(28,"different_material");
    // Do not spend the one change during the initial fleet-share refresh.
    // The signal expires monthly and cannot outlive its own live PUSH.
    if (flags.push && !flags.reviewed) return pass(30,"awaiting_spending_review");
    const auto slot = corvetteSlot();
    if (slot == UINT32_MAX) return pass(9,"unknown_hull");
    const auto prior = value<View>(ai,0x540);
    std::array<const void*,254> prefix{};
    if (!prior.valid(prefix.size())) return pass(10,"unknown_list");
    for (Word i=0; i<prior.count; ++i) {
        const auto* cmd = prior.item(i);
        if (!cmd) return pass(10,"unknown_list");
        prefix[i] = cmd;
        if (matches(cmd,layout::queueCommand) && value<Word>(cmd,40) == payer &&
            matches(value<const void*>(cmd,32),layout::ship)) return pass(11,"pending_ship");
        if (matches(cmd,layout::adjustment) && value<Word>(cmd,28) == 9 &&
            value<Word>(cmd,32) == slot && value<Word>(cmd,44) == payer)
            return pass(12,"pending_adjustment");
    }
    const char* route = mandate ? "funded" : flags.push ? "push" : alarm ? "alarm" : "base";
    Ballot ballot{ai,tick,payer,slot,prior.count,route,flags.roster.slot(),flags.treatment};
    {
        ReviewScope scope(&ballot);
        run();
    }
    if (!ballot.sampled) {
        if (!ballot.seen && !claimed.test()) noteMuster(13,"no_query",tick);
        return;
    }
    const auto after = value<View>(ai,0x540);
    bool intact = after.valid(256) && after.count >= prior.count;
    for (Word i=0; intact && i<prior.count; ++i) intact = prefix[i] == after.item(i);
    const auto delta = intact ? pending(ai,payer,prior.count) : Pending{};
    const bool pair = delta.valid && delta.total == prior.count+2 &&
        delta.builds == 1 && delta.domesticPairs == 1;
    const char* result = pair ? (delta.slot == slot ? "pending_pair" : "other_slot") :
        delta.valid && delta.total == prior.count ? "no_append" : "unconfirmed";
    record("SH_MUSTER result=%s tick=%llu country=%u after=%u intact=%u design=%u queue=%u slot=%u other_positive=%u",
           result,tick,payer,after.count,unsigned(intact),delta.design,delta.queue,delta.slot,
           unsigned(ballot.otherPositive));
    // Never emit a positive marker from the demand callback itself. Only
    // the returned, owner-matched order pair can satisfy this check.
    record("SH_MUSTER returned tick=%llu country=%u repeat=%u",
           tick,payer,unsigned(ballot.repeated));
    if (pair && delta.slot == slot && !ballot.repeated && !ballot.otherPositive &&
        delta.design != UINT32_MAX && delta.queue != UINT32_MAX) {
        record("SH_MUSTER marker=%s tick=%llu country=%u slot=%u design=%u queue=%u",
               ballot.treatment ? "treatment_pair" : "control_pair",
               tick,payer,slot,delta.design,delta.queue);
    }
}
