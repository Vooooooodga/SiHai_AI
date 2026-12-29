// Offline callback regression. The real survey callbacks run against
// ordinary in-process C++ fixtures. No game or launcher is needed.
#include "local_growth.hpp"
#include <atomic>
#include <cstdarg>
#include <cstdio>
#include <string_view>
#include <type_traits>

namespace fake {
using Address=std::uintptr_t;
using Word=std::uint32_t;
constexpr bool surveyTrial=true;
constexpr Address base=0;
constexpr unsigned long long expectedRun=1234567891234567ULL;
namespace layout {
Address surveySortReturn{}, surveyPlanReturn{};
enum {country, fleetTable, systemTable, countryPool, fleetPool, systemPool};
}
namespace mt { enum { kCountryHandleOffset=0, kCountryWarsCntOffset=4 }; }
struct Country { Word id=10,wars=0; } country;
struct Fleet { Word id=23; } ship;
struct System { std::uint64_t pad=0; Word id; } a{0,22},b{0,44};
struct Row { const System* site; std::int32_t score; Word token; };
static_assert(sizeof(Row)==16);
Row rows[2];
unsigned profile{},calls{},permits{},plans{};
bool frontierChange{}, allowed{};
std::atomic<unsigned> skipMask{0};
std::atomic_flag claimed{};
std::atomic<unsigned long long> activeBatch{1};
namespace actions { inline thread_local unsigned long long decisionTick{}; }
bool accepting(){return true;}
bool spendTrial(){++permits; return allowed;}
bool matches(const void* p, int type) {
    if (type==layout::country) return p==&country;
    if (type==layout::fleetTable) return p==&ship;
    return type==layout::systemTable && (p==&a || p==&b);
}
template<class T> T value(const void* p, std::size_t field) {
    if (p==&ship) {
        if constexpr (std::is_same_v<T,Word>) return field==0x30 ? ship.id : country.id;
    }
    T result;
    std::memcpy(&result,static_cast<const std::byte*>(p)+field,sizeof(T));
    return result;
}
namespace frontier {
struct Marks : sihai::growth::Perception {
    Word slots=1;
    bool approved() const { return slots==1; }
};
enum Scenario {normal,unseen,tie,forbidden,expired,ambiguous,blocked,unsafe};
Scenario scenario;
Marks marks(const void* p,bool system) {
    Marks m;
    if (!system) {
        m.slots=(scenario==expired ? 0 : scenario==ambiguous ? 3 : 1);
        if (profile&1) m.note("shps",1,false);
        if (profile&2) m.note("shpe",1,false);
        if (profile&4) m.note("shpd",1,false);
        return m;
    }
    if (scenario==unseen && p==&b) return m;
    m.note("shlo",1,true);
    m.note("shla",1,true);
    if (scenario==forbidden) m.note("shlh",1,true);
    if (p==&b && scenario!=tie) {
        m.note(scenario==unsafe?"shna":"shnb",1,true);
        m.note("shlu",1,true);
        if (scenario==unsafe) m.note("shlr",1,true);
    }
    if (p==&a) m.note("shlr",2,true);  // A different country's evidence.
    return m;
}
const void* resolve(int,Word id,int,int) {
    if (id==country.id) return &country;
    if (id==ship.id) return &ship;
    if (id==a.id) return &a;
    return id==b.id ? &b : nullptr;
}
}
bool tested{}, ranked{};
void record(const char* format,...) {
    char text[512];
    va_list args;
    va_start(args,format);
    std::vsnprintf(text,sizeof(text),format,args);
    va_end(args);
    auto line=std::string_view(text);
    if (line.starts_with("SH_SURVEY return=")) {
        tested=line.find("tested=1")!=line.npos;
        ranked=line.find("ranked=1")!=line.npos;
    }
}
#include "growth_receipt.inc"
#include "natural_survey.inc"

// Use the identical call site for calibration and all scenarios. A second
// call site must never be admitted, even if the fixtures are identical.
survey::Rank volatile invokeRank;
survey::Plan volatile invokePlan;
__attribute__((noinline)) void calibrate(void*,void*,void*,Address,void*,Address) {
    layout::surveySortReturn=reinterpret_cast<Address>(__builtin_extract_return_addr(__builtin_return_address(0)));
}
__attribute__((noinline)) Word calibratePlan(void*,const void*,void*,const void*) {
    layout::surveyPlanReturn=reinterpret_cast<Address>(__builtin_extract_return_addr(__builtin_return_address(0)));
    return 0;
}
void ordered(void*,void*,void*,Address,void*,Address) {
    ++calls;
    if (rows[0].score < rows[1].score) std::swap(rows[0],rows[1]);
}
__attribute__((noinline)) Word ordinary(void*,const void*,void*,const void*) {
    invokeRank(rows,rows+2,nullptr,2,nullptr,0);
    ++plans;
    return rows[0].site->id;
}
__attribute__((noinline)) Word dispatch() {
    auto result=invokePlan(nullptr,&ship,nullptr,&country);
    std::atomic_signal_fence(std::memory_order_seq_cst);
    return result;
}
bool test(frontier::Scenario scenario, unsigned state, bool change, bool access,
          bool receipt, bool swaps=false, bool advance=true) {
    if (advance) ++activeBatch;
    rows[0]={&a,100,1}; rows[1]={&b,85,2};
    country.wars=scenario==frontier::blocked;
    frontier::scenario=scenario;
    profile=state; frontierChange=change; allowed=access;
    ranked=tested=false;
    const auto oldCalls=calls, oldPlans=plans, oldPermits=permits;
    const auto result=dispatch();
    auto good=ranked==receipt && tested==receipt && result==(swaps?44u:22u) &&
         rows[0].token==(swaps?2u:1u) && rows[1].token==(swaps?1u:2u) &&
         oldCalls+unsigned(!(change && receipt))==calls && oldPlans+1==plans && !survey::current &&
         !actions::decisionTick && permits==oldPermits+unsigned(change && (receipt || !access));
    std::printf("case=%u profile=%u change=%d allowed=%d tested=%d result=%u %s\n",
                unsigned(scenario),state,change,access,tested,result,good?"ok":"FAIL");
    return good;
}
}
int main() {
    using namespace fake;
    invokePlan=calibratePlan;
    dispatch();
    invokeRank=calibrate;
    rows[0]={&a,100,1};
    ordinary(nullptr,nullptr,nullptr,nullptr);
    invokePlan=survey::plan;
    invokeRank=survey::rank;
    survey::stockRank=ordered;
    survey::stockPlan=ordinary;
    ++layout::surveySortReturn;
    using namespace frontier;
    bool ok=test(normal,6,true,true,false);
    --layout::surveySortReturn;
    ok &= test(normal,6,false,true,true);
    ok &= test(normal,6,false,true,false,false,false); // same observer and tick
    ok &= test(tie,1,false,true,true);
    for (auto s : {unseen,tie,forbidden,expired,ambiguous,blocked})
        ok &= test(s,6,true,true,false);
    ok &= test(normal,6,true,false,false);
    claimed.clear();
    ok &= test(normal,6,true,true,true,true);
    ok &= test(normal,6,true,true,false);
    claimed.clear();
    ok &= test(unsafe,5,true,true,true,false);
    claimed.clear();
    ok &= test(unsafe,2,true,true,true,true);
    return ok ? 0 : 1;
}
