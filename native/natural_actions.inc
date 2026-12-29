// Read-only receipts from the shared AI inbox. A request in this list
// is still subject to engine execution. Never log or issue under its lock.
namespace actions {
using Append = void* (*)(void*, Word, const void* const*);
inline constinit Append original{};
constexpr Word types = sizeof(layout::commands)/sizeof(layout::commands[0]);
struct Item {
    Word index, actor, fleet, subject;
    bool after;
    std::atomic<bool> ready{false};
};
// Flush order cannot establish execution order. Sample on the issuing
// worker before the insertion. A tick never carries into a later batch.
inline constinit thread_local unsigned long long decisionTick{};
inline constinit std::array<Item,256> items{};
inline constinit std::atomic<Word> tail{}, gaps{};
inline constinit std::array<std::atomic<Word>,types+1> counts{};

inline Word classify(Address object) noexcept {
    Word lo=0, hi=types;
    while (lo < hi) {
        const Word mid = lo + (hi-lo)/2;
        if (base + layout::commands[mid].id < object) lo = mid+1;
        else hi = mid;
    }
    return lo < types && base+layout::commands[lo].id == object ? lo : types;
}

__attribute__((noinline)) inline void* receive(void* inbox, Word pos, const void* const* arg) {
    const auto caller = __builtin_extract_return_addr(__builtin_return_address(0));
    const auto tick = activeBatch.load();
    // This helper is shared with non-AI code. Read no arguments from it
    // until the call site has been verified. It can reallocate the list.
    if (!tick || !frontierTrial || !accepting() ||
        reinterpret_cast<Address>(caller) != base+layout::appendReturn)
        return original(inbox,pos,arg);
    const auto* ai = reinterpret_cast<const void*>(reinterpret_cast<Address>(inbox)-0x538);
    const auto* cmd = arg ? *arg : nullptr;
    const bool after = decisionTick == tick;
    void* result = original(inbox,pos,arg);
    const auto view = value<View>(inbox,8);
    if (!cmd || !matches(ai,layout::countryAI) || !view.valid(65536) || pos>=view.count ||
        view.item(pos)!=cmd || result!=static_cast<const std::byte*>(view.data)+8u*pos ||
        tick!=activeBatch.load()) {
        gaps.fetch_add(1);
        return result;
    }
    const Word index = classify(value<Address>(cmd,0));
    const auto prior = counts[index].fetch_add(1);
    if (index == types) return result;
    const std::string_view name(layout::commands[index].name);
    const Word actor = value<Word>(ai,mt::kAiCountryHandleOffset);
    Word fleet=UINT32_MAX, subject=UINT32_MAX;
    if (name=="FleetBuildOrbitalStation" && value<unsigned char>(cmd,52)==10 &&
        value<Word>(cmd,40)==0) {
        fleet = value<Word>(cmd,28);
        subject = value<Word>(cmd,44); // planet handle of the primary star
    } else if (surveyTrial && name=="FleetSurveyDepositHolder") {
        fleet = value<Word>(cmd,28);
        subject = value<Word>(cmd,48); // whole-system orders only. A body can have no system ID.
    } else if (name=="AddSystemClaim" && value<Word>(cmd,28)==actor) {
        subject = value<Word>(cmd,32); // system handle, never a planet
    } else if (prior) return result; // bound chatter from routine fleet movement
    const auto at = tail.fetch_add(1);
    if (at < items.size()) {
        auto& r = items[at];
        r.index=index; r.actor=actor; r.fleet=fleet; r.subject=subject;
        r.after=after;
        r.ready.store(true,std::memory_order_release);
    } else gaps.fetch_add(1);
    return result;
}

// The host joins the workers before ending its outer batch. No entity,
// string or command pointers survive the append callback.
inline void flush(unsigned long long tick) noexcept {
    const auto n=tail.exchange(0);
    for (Word i=0; i<n && i<items.size(); ++i) {
        auto& r=items[i];
        if (!r.ready.load(std::memory_order_acquire)) { gaps.fetch_add(1); continue; }
        const auto& key=layout::commands[r.index];
        record("SH_ACTION tick=%llu run=%llu domain=%s kind=%s country=%u fleet=%u subject=%u after=%u",
               tick,static_cast<unsigned long long>(expectedRun),key.domain,key.name,r.actor,r.fleet,r.subject,
               unsigned(r.after));
        r.ready.store(false);
    }
    if (tick%360==0 || gaps.load()) {
        for (Word i=0; i<=types; ++i) {
            const auto total=counts[i].load();
            if (total) record("SH_TOTAL tick=%llu kind=%s count=%u",tick,
                              i==types ? "unknown" : layout::commands[i].name,total);
        }
        if (const auto lost=gaps.exchange(0)) record("SH_ACTION gap=%u tick=%llu",lost,tick);
    }
}
} // namespace actions
