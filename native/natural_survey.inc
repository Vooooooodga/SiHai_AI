// Local growth experiment. The control reads the normal ranking; the
// treatment replaces one full, locally observable survey comparison.
// No named destination, second planner pass or independent ship order.
namespace survey {
using Plan = Word (*)(void*, const void*, void*, const void*);
using Rank = void (*)(void*, void*, void*, Address, void*, Address);
inline constinit Plan stockPlan{};
inline constinit Rank stockRank{};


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
    return a.approved() && a.slots==c.slot && a.posture(c.slot)==c.persona;
}

inline void missed(unsigned bit, const char* why) noexcept {
    if (!(skipMask.fetch_or(1u<<bit) & (1u<<bit)))
        record("SH_SURVEY pass=%s", why);
}

// Keep the large scratch array out of the caller check. In the arm64
// release build Darwin's stack probe otherwise ran before clang captured
// the caller, so even the expected outer sort appeared unrelated.
__attribute__((noinline)) inline void evaluate(Context& c,void* first,void* last,
        void* compare,Address count,void* scratch,Address capacity) {
    c.ranked=true;
    auto ordinary=[&] { stockRank(first,last,compare,count,scratch,capacity); };
    auto pass=[&](unsigned bit,const char* why){ missed(bit,why); ordinary(); };
    if (!authorized(c)) return pass(1,"expired");
    constexpr Address stride=16;
    if (!count || count>growth243::limit || !first || !last ||
        reinterpret_cast<Address>(last)-reinterpret_cast<Address>(first)!=count*stride)
        return pass(2,"invalid_span");
    auto* rows=static_cast<std::byte*>(first);
    growth243::Ballot<growth243::Survey> ballot;
    for (Address i=0;i<count;++i) {
        const auto* system=value<const void*>(rows+i*stride,0);
        if (!matches(system,layout::systemTable)) return pass(3,"sequence");
        const auto id=value<Word>(system,8);
        if (frontier::resolve(layout::systemPool,id,8,layout::systemTable)!=system)
            return pass(4,"system_id");
        const auto facts=frontier::marks(system,true);
        if (!(facts.seen&c.slot)) continue;
        if (!ballot.add(id,facts.geography(c.slot),i,c.persona)) return pass(5,"ambiguous_view");
    }
    if (!ballot.winner()) return pass(9,"few_visible");
    if (frontierChange && ballot.size!=count) return pass(10,"incomplete_view");
    if (frontierChange && ballot.tied()) return pass(11,"tie");
    if (c.reentered || !authorized(c)) return pass(12,"stale");
    if (!evidence243::take(c.slot,c.tick) || !authorized(c)) return pass(13,"sample_or_permit");
    if (frontierChange) {
        if (!growth243::order<stride>(rows,count,ballot)) return pass(14,"invalid_order");
    } else {
        // Ships with a regular task never receive a second task for the control.
        ordinary();
        if (c.reentered || !authorized(c)) return missed(12,"stale");
    }
    const auto* head=value<const void*>(rows,0);
    if (!matches(head,layout::systemTable)) return missed(15,"missing_result");
    const auto result=value<Word>(head,8);
    if (frontierChange && result!=ballot.winner()->system) return missed(16,"wrong_head");
    actions::decisionTick=c.tick;
    growthReceipt(ballot,c.tick,c.slot,c.actor,c.fleet,c.persona,
                  frontierChange ? UINT32_MAX : result,result,result,unsigned(count));
}

__attribute__((noinline)) inline void rank(void* first,void* last,void* compare,
                                            Address count,void* scratch,Address capacity) {
    const auto from = __builtin_extract_return_addr(__builtin_return_address(0));
    auto* ctx = current;
    if (!ctx || ctx->ranked || ctx->reentered || evidence243::done())
        return stockRank(first,last,compare,count,scratch,capacity);
    if (reinterpret_cast<Address>(from)!=base+layout::surveySortReturn) {
        missed(8,"other_sort_site");
        return stockRank(first,last,compare,count,scratch,capacity);
    }
    evaluate(*ctx,first,last,compare,count,scratch,capacity);
}

__attribute__((noinline)) inline Word plan(void* minister,const void* fleet,void* exclusions,
                                           const void* country) {
    auto stock=[&] { return stockPlan(minister,fleet,exclusions,country); };
    if (current) {
        current->reentered=true;
        Scope nested(nullptr);
        return stock();
    }
    if (!surveyTrial || !accepting() || evidence243::done()) return stock();
    const auto tick=activeBatch.load();
    const auto from=__builtin_extract_return_addr(__builtin_return_address(0));
    if (!tick || reinterpret_cast<Address>(from)!=base+layout::surveyPlanReturn ||
        !matches(country,layout::country) || !matches(fleet,layout::fleetTable)) {
        missed(0,"context"); return stock();
    }
    const auto pair=frontier::marks(country,false);
    if (!pair.slots) { missed(6,"no_local_view"); return stock(); }
    Context c{country,fleet,value<Word>(country,mt::kCountryHandleOffset),
              value<Word>(fleet,0x30),pair.slots,pair.posture(pair.slots),tick};
    if (!authorized(c)) { missed(7,"crew_or_policy"); return stock(); }
    Scope scope(&c);
    const Word result=stock();
    if (actions::decisionTick==tick) record("SH_SURVEY return=%u tick=%llu run=%llu slot=%c country=%u fleet=%u ranked=%u tested=%u",
           result,tick,static_cast<unsigned long long>(expectedRun),
           frontier::alphabet[__builtin_ctz(c.slot)],c.actor,c.fleet,unsigned(c.ranked),
           unsigned(actions::decisionTick==tick));
    return result;
}
} // namespace survey
