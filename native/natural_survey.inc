// Single-player Mac experiment. Rank a short local shortlist once, in the
// ordinary survey call. Never synthesize an order or replace the validator.
namespace survey {
using Plan = Word (*)(void*, const void*, void*, const void*);
using Rank = void (*)(void*, void*, void*, Address, void*, Address);
inline constinit Plan stockPlan{};
inline constinit Rank stockRank{};

constexpr bool competitive(std::int32_t candidate, std::int32_t best) noexcept {
    return candidate > 0 && candidate <= best &&
           std::int64_t(candidate)*4 >= std::int64_t(best)*3;
}
static_assert(competitive(75,100) && !competitive(74,100));
static_assert(!competitive(0,0) && !competitive(-1,-1));
static_assert(competitive(INT32_MAX,INT32_MAX) && !competitive(1,INT32_MAX));

struct Context {
    const void* owner;
    const void* ship;
    Word actor, fleet, slot;
    unsigned long long tick;
    bool ranked{}, reentered{};
};
inline constinit thread_local Context* current{};
struct Scope {
    Context* saved;
    unsigned long long previous;
    explicit Scope(Context* active) noexcept : saved(current), previous(actions::decisionTick) {
        current = active;
        actions::decisionTick = 0;
    }
    ~Scope() { current = saved; actions::decisionTick = previous; }
    Scope(const Scope&) = delete;
};

inline bool authorized(const Context& c) noexcept {
    if (!accepting() || !surveyTrial || !c.tick || activeBatch.load()!=c.tick ||
        !c.slot || (c.slot & (c.slot-1)) ||
        !matches(c.owner,layout::country) || !matches(c.ship,layout::fleetTable) ||
        value<Word>(c.ship,0x438)!=c.actor || value<Word>(c.ship,0x30)!=c.fleet ||
        value<Word>(c.owner,mt::kCountryWarsCntOffset) ||
        frontier::resolve(layout::countryPool,c.actor,mt::kCountryHandleOffset,layout::country)!=c.owner ||
        frontier::resolve(layout::fleetPool,c.fleet,0x30,layout::fleetTable)!=c.ship)
        return false;
    const auto a=frontier::marks(c.owner,false);
    return a.slots==c.slot && a.search && a.started && a.campaign && a.stellar &&
           !a.retired && !a.danger && (frontier::marks(c.ship,false,false,true).slots & c.slot);
}

inline void missed(unsigned bit, const char* why) noexcept {
    if (!(skipMask.fetch_or(1u<<bit) & (1u<<bit)))
        record("SH_SURVEY pass=%s", why);
}

// Only the outer call with the verified return site can move a row.
// Recursive merges and sorts for unrelated jobs remain unmodified.
__attribute__((noinline)) inline void rank(void* first,void* last,void* compare,
                                            Address count,void* scratch,Address capacity) {
    const auto from = __builtin_extract_return_addr(__builtin_return_address(0));
    auto* ctx = current;
    stockRank(first,last,compare,count,scratch,capacity);
    if (!ctx || ctx!=current || ctx->ranked || ctx->reentered || claimed.test() ||
        reinterpret_cast<Address>(from)!=base+layout::surveySortReturn) return;
    auto& c=*ctx;
    c.ranked=true;
    if (!authorized(c)) return missed(1,"expired");
    constexpr Address stride=16;
    if (!count || count>256 || !first || !last ||
        reinterpret_cast<Address>(last)-reinterpret_cast<Address>(first)!=count*stride)
        return missed(2,"invalid_span");
    auto* rows=static_cast<std::byte*>(first);
    Word original=UINT32_MAX, wanted=UINT32_MAX;
    Address position=count;
    std::int32_t best{}, target{}, previous=INT32_MAX;
    for (Address i=0;i<count;++i) {
        const auto* row = rows+i*stride;
        const auto* system=value<const void*>(row,0);
        const auto score=value<std::int32_t>(row,8);
        if (!matches(system,layout::systemTable) || score>previous)
            return missed(3,"sequence");
        const auto id=value<Word>(system,8);
        if (frontier::resolve(layout::systemPool,id,8,layout::systemTable)!=system)
            return missed(4,"system_id");
        previous=score;
        if (i==0) { original=id; best=score; }
        if (!(frontier::marks(system,true).slots & c.slot)) continue;
        if (position<count) return missed(5,"ambiguous");
        position=i;
        wanted=id;
        target=score;
    }
    // Retain the ordinary ranking for incomparable or distant options.
    // Equivalent to a 4/3 relative preference with ties to the local bid.
    const char* why;
    if (position==count) why="absent";
    else if (!position) why="agreed";
    else if (!competitive(target,best)) why="too_far";
    else if (c.reentered || !authorized(c)) why="stale";
    else if (claimed.test_and_set() || (frontierChange && !spendTrial()) || !authorized(c))
        why="permit_or_shutdown";
    else {
        if (frontierChange) {
            // Move only an engine-provided candidate. Keep the other rows
            // in their original relative order, with their scores intact.
            std::array<std::byte,stride> picked{};
            std::memcpy(picked.data(),rows+position*stride,stride);
            std::memmove(rows+stride,rows,position*stride);
            std::memcpy(rows,picked.data(),stride);
        }
        actions::decisionTick=c.tick;
        why=frontierChange ? "changed" : "control";
    }
    const auto* head=value<const void*>(rows,0);
    record("SH_SURVEY choice=%s tick=%llu run=%llu slot=%c country=%u fleet=%u "
           "count=%u rank=%u original=%u target=%u result=%u score=%d proposed=%d",
           why,c.tick,static_cast<unsigned long long>(expectedRun),
           frontier::alphabet[__builtin_ctz(c.slot)],c.actor,c.fleet,
           unsigned(count),position==count?0u:unsigned(position+1),original,wanted,
           value<Word>(head,8),best,target);
}

__attribute__((noinline)) inline Word plan(void* minister,const void* fleet,void* exclusions,
                                           const void* country) {
    auto stock=[&] { return stockPlan(minister,fleet,exclusions,country); };
    if (current) {
        current->reentered=true;
        Scope nested(nullptr);
        return stock();
    }
    if (!surveyTrial || !accepting() || claimed.test()) return stock();
    const auto tick=activeBatch.load();
    const auto from=__builtin_extract_return_addr(__builtin_return_address(0));
    if (!tick || reinterpret_cast<Address>(from)!=base+layout::surveyPlanReturn ||
        !matches(country,layout::country) || !matches(fleet,layout::fleetTable)) {
        missed(0,"context"); return stock();
    }
    const auto pair=frontier::marks(country,false);
    if (!pair.slots) { missed(6,"unassigned"); return stock(); }
    Context c{country,fleet,value<Word>(country,mt::kCountryHandleOffset),
              value<Word>(fleet,0x30),pair.slots,tick};
    if (!authorized(c)) { missed(7,"crew_or_policy"); return stock(); }
    Scope scope(&c);
    const Word result=stock();
    record("SH_SURVEY return=%u tick=%llu run=%llu slot=%c country=%u fleet=%u ranked=%u tested=%u",
           result,tick,static_cast<unsigned long long>(expectedRun),
           frontier::alphabet[__builtin_ctz(c.slot)],c.actor,c.fleet,unsigned(c.ranked),
           unsigned(actions::decisionTick==tick));
    return result;
}
} // namespace survey
