// Offline fixture for the same outpost comparison as the Mac experiment.
// The mock caller supplies only finalists that it considers legal.
#include "local_growth.hpp"
#include <atomic>
#include <cassert>
#include <cstdarg>
#include <cstdio>
#include <string>
#include <type_traits>

namespace simulation {
using Word=std::uint32_t;
struct Entity { Word id, owner=0; };
Entity actor{5}, fleet{6,5}, a{70}, b{71}, offList{72};
namespace mt { enum { kCountryHandleOffset=1,kCountryWarsCntOffset=2 }; }
namespace layout { enum { countryPool, country, fleetPool, fleetTable }; }
namespace actions { unsigned long long decisionTick{}; }
std::atomic<unsigned long long> activeBatch{1};
std::atomic_flag claimed{};
constexpr unsigned long long expectedRun=1234567891234567ULL;
bool frontierChange=false, allowed=false, stale=false;
unsigned permits=0, options=0, choices=0, cases=0;
bool accepting() { return true; }
bool spendTrial() { ++permits; return allowed; }
unsigned expectedSite=0;
void record(const char* format,...) {
    char text[512];
    va_list args;
    va_start(args,format);
    const int n=std::vsnprintf(text,sizeof text,format,args);
    va_end(args);
    assert(n>0 && n<int(sizeof text));
    std::string_view message(text);
    if (message.starts_with("SH_GROW choice="))
        assert(message.ends_with(" site="+std::to_string(expectedSite)));
    options+=message.starts_with("SH_GROW option=");
    choices+=message.starts_with("SH_GROW choice=");
}
#include "growth_receipt.inc"
namespace frontier {
struct Marks : growth243::Perception {
    Word slots=1;
    bool approved() const { return true; }
};
struct Round {
    const void* country=&actor;
    std::array<const void*,64> candidates{&a,&b};
    Word finalist=2;
    bool ambiguous=false;
};
Marks auth, first, second;
Marks marks(const void* obj, bool system) {
    if (system) return obj==&a ? first : second;
    auto refreshed=auth;
    if (stale) refreshed.slots=2;
    return refreshed;
}
void missed(Word, const char*) {}
const void* lookup(const void* p) { return p==&a || p==&b ? p : nullptr; }
template<class T> T value(const void* p, Word field) {
    static_assert(std::is_same_v<T,Word>);
    const auto& e=*static_cast<const Entity*>(p);
    if (p==&actor) return 0;
    return field==0x438 ? e.owner : e.id;
}
const void* resolve(int, Word id, Word, int) {
    if (id==actor.id) return &actor;
    return id==fleet.id ? &fleet : nullptr;
}
#include "outpost_choice.inc"

void check(const Round& r, const Entity* original, const Entity* expected,
           bool receipt, bool ask=false, bool advance=true) {
    ++cases;
    if (advance) ++activeBatch;
    auto before=permits, logs=choices, rows=options;
    actions::decisionTick=0;
    expectedSite=expected==&a ? 2 : expected==&b ? 1 : 0;
    auto actual=decide(r,auth,original,&fleet,actor.id,activeBatch.load());
    assert(actual==expected);
    assert(permits==before+unsigned(ask) && choices==logs+unsigned(receipt));
    assert(options==rows+(receipt?2u:0u));
    assert(actions::decisionTick==(receipt?activeBatch.load():0));
}
void run() {
    for (unsigned n=1;n<=1023;++n) {
        growth243::Perception view{};
        constexpr Word slot=1u<<31;
        for (unsigned i=0;i<10;++i)
            if (n & (1u<<i)) view.note(std::string("shz")+char('a'+i),slot,true);
        view.note("shzk",slot,false);
        assert(!view.receipt(slot));
        view.note("shzk",slot,true);
        assert(view.receipt(slot)==n && !view.receipt(1) && !view.receipt(slot|1));
        view.note("shzl",slot,true);
        assert(!view.receipt(slot));
    }
    Round r;
    first.note("shzk",1,true); first.note("shzb",1,true);
    second.note("shzk",1,true); second.note("shza",1,true);
    first.note("shlo",1,true); first.note("shla",1,true); first.note("shnb",1,true);
    first.note("shna",1,true);
    second.note("shlo",1,true); second.note("shlb",1,true); second.note("shna",1,true);
    // One player's known habitat must not influence the other.
    first.note("shlh",2,true);
    check(r,&a,&a,true);
    check(r,&a,&a,false,false,false);
    check(r,nullptr,nullptr,true);
    frontierChange=true;
    check(r,nullptr,nullptr,false);
    check(r,&offList,&offList,false);
    check(r,&b,&b,false);
    r.ambiguous=true; check(r,&a,&a,false); r.ambiguous=false;
    r.finalist=1; check(r,&a,&a,false); r.finalist=2;
    stale=true; check(r,&a,&a,false); stale=false;
    fleet.owner=9; check(r,&a,&a,false); fleet.owner=actor.id;
    second.seen=0; check(r,&a,&a,false); second.seen=1;
    auto keep=second;
    second=first; check(r,&a,&a,false); second=keep;
    check(r,&a,&a,false,true);
    claimed.clear(); allowed=true;
    check(r,&a,&b,true,true);
    check(r,&a,&a,false);
    // The same legal habitat changes the choice for neutral empires.
    claimed.clear(); first.note("shlh",1,true);
    // With the original habitat premium this particular pair was tied.
    assert(growth243::Outpost::value(first.geography(1),0,6)==
           growth243::Outpost::value(second.geography(1),0,6));
    check(r,&b,&a,true,true);
    // A recent setback plus caution shifts the preference back to closure.
    claimed.clear(); auth.note("shpd",1,false); auth.note("shps",1,false);
    std::swap(r.candidates[0],r.candidates[1]);
    check(r,&a,&b,true,true);
    // Identical legal candidates, A's exit leads to a surveyed world.
    // Use only the deciding observer's current evidence, even with the
    // two candidate IDs listed in the opposite order.
    auth={}; first={}; second={};
    for (auto* site : {&first,&second}) {
        site->note("shlo",1,true); site->note("shla",1,true);
        site->note("shzk",1,true);
    }
    first.note("shzb",1,true); second.note("shza",1,true);
    first.note("shnb",1,true); second.note("shna",1,true);
    first.note("shli",2,true);
    auth.note("shpe",1,false);
    claimed.clear();
    check(r,&b,&b,false);
    first.note("shli",1,true);
    check(r,&b,&a,true,true);
    std::swap(r.candidates[0],r.candidates[1]);
    claimed.clear(); check(r,&b,&a,true,true);
    claimed.clear(); auth.note("shps",1,false);
    check(r,&b,&b,false);
    auth={}; auth.note("shpe",1,false); auth.note("shpd",1,false);
    check(r,&b,&b,false);
    auth={}; auth.note("shpe",1,false);
    first.note("shlh",1,true); // contradictory sample, never double count
    check(r,&b,&b,false);
    for (bool reversed:{false,true}) {
        using namespace growth243;
        Ballot<Outpost,3> menu;
        View facts[]={{1,2,passage},{1,2,0},{1,6,habitable}};
        for (unsigned j=0;j<3;++j) {
            const unsigned i=reversed?2-j:j;
            assert(menu.add(i,facts[i],j,outward));
        }
        assert(!menu.tied() && menu.winner()->system==2 && menu.winner()->score==0);
        auto observed=menu.rows[reversed ? 2 : 0];
        assert(observed.view.traits==passage && observed.score==-2);
    }
    std::printf("outpost comparisons passed: %u\n",cases);
}
} // namespace frontier
} // namespace simulation
int main() { simulation::frontier::run(); }
