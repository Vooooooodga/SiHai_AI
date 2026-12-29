// Single-player Mac experiment. Rank a short local shortlist once, in the
// ordinary survey call. Never synthesize an order or replace the validator.
namespace survey {
using Plan = Word (*)(void*, const void*, void*, const void*);
using Rank = void (*)(void*, void*, void*, Address, void*, Address);
inline constinit Plan stockPlan{};
inline constinit Rank stockRank{};

namespace policy241 = ::sihai::survey_choice;

struct Context {
    const void* owner;
    const void* ship;
    Word actor, fleet, slot;
    unsigned persona;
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
    return a.slots==c.slot && (a.seen & c.slot) && a.posture(c.slot)==c.persona && a.search && a.started && a.campaign && a.stellar &&
           !a.retired && !a.danger && (frontier::marks(c.ship,false,false,true).slots & c.slot);
}

inline void missed(unsigned bit, const char* why) noexcept {
    if (!(skipMask.fetch_or(1u<<bit) & (1u<<bit)))
        record("SH_SURVEY pass=%s", why);
}

// Keep the large scratch array out of the caller check. In the arm64
// release build Darwin's stack probe otherwise ran before clang captured
// the caller, so even the expected outer sort appeared unrelated.
__attribute__((noinline)) inline void evaluate(Context& c,void* first,void* last,Address count) {
    c.ranked=true;
    if (!authorized(c)) return missed(1,"expired");
    constexpr Address stride=16;
    if (!count || count>policy241::limit || !first || !last ||
        reinterpret_cast<Address>(last)-reinterpret_cast<Address>(first)!=count*stride)
        return missed(2,"invalid_span");
    auto* rows=static_cast<std::byte*>(first);
    std::array<policy241::Option,policy241::limit> options;
    for (Address i=0;i<count;++i) {
        const auto* row = rows+i*stride;
        const auto* system=value<const void*>(row,0);
        if (!matches(system,layout::systemTable)) return missed(3,"sequence");
        const auto id=value<Word>(system,8);
        if (frontier::resolve(layout::systemPool,id,8,layout::systemTable)!=system)
            return missed(4,"system_id");
        const auto evidence=frontier::marks(system,true);
        options[i]={id,value<std::int32_t>(row,8),evidence.geography(c.slot),bool(evidence.slots & c.slot)};
    }
    const auto result=policy241::compare(options.data(),count,c.persona);
    if (!result.valid) return missed(5,result.reason);
    const auto position=result.proposal;
    const char* why=result.reason;
    if (result.may_select()) {
        if (c.reentered || !authorized(c)) why="stale";
        else if (claimed.test_and_set() || (frontierChange && !spendTrial()) || !authorized(c))
            why="permit_or_shutdown";
        else {
            if (frontierChange) policy241::promote<stride>(rows,position);
            actions::decisionTick=c.tick;
            why=frontierChange ? "changed" : "control";
            // Log only the local inputs used in the one accepted comparison.
            // Out-of-range options retain the stock ordering and no extra points.
            for (Address i=0;i<count;++i) {
                const auto& o=options[i];
                if (!o.terrain) continue;
                record("SH_SURVEY option=%u tick=%llu run=%llu slot=%c country=%u fleet=%u "
                       "rank=%u score=%d traits=%u",o.system,c.tick,static_cast<unsigned long long>(expectedRun),
                       frontier::alphabet[__builtin_ctz(c.slot)],c.actor,c.fleet,unsigned(i+1),o.score,o.terrain);
            }
        }
    }
    const auto* head=value<const void*>(rows,0);
    record("SH_SURVEY choice=%s tick=%llu run=%llu slot=%c country=%u fleet=%u "
           "count=%u rank=%u original=%u target=%u result=%u score=%d proposed=%d "
           "persona=%u locals=%u neutral=%u leader=%u",
           why,c.tick,static_cast<unsigned long long>(expectedRun),
           frontier::alphabet[__builtin_ctz(c.slot)],c.actor,c.fleet,
           unsigned(count),position>=count ? 0u : unsigned(position+1),options[0].system,
           position>=count ? UINT32_MAX : options[position].system,value<Word>(head,8),
           options[0].score,position>=count ? 0 : options[position].score,
           c.persona,unsigned(result.observed),options[result.neutral].system,options[result.leader].system);
}

// Only the outer call with the verified return site can move a row.
// Recursive merges and sorts for unrelated jobs remain unmodified.
__attribute__((noinline)) inline void rank(void* first,void* last,void* compare,
                                            Address count,void* scratch,Address capacity) {
    const auto from = __builtin_extract_return_addr(__builtin_return_address(0));
    auto* ctx = current;
    stockRank(first,last,compare,count,scratch,capacity);
    if (!ctx || ctx!=current || ctx->ranked || ctx->reentered || claimed.test()) return;
    if (reinterpret_cast<Address>(from)!=base+layout::surveySortReturn)
        return missed(8,"other_sort_site");
    evaluate(*ctx,first,last,count);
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
              value<Word>(fleet,0x30),pair.slots,pair.posture(pair.slots),tick};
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
