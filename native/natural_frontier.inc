// Isolated Mac trial. Keep the engine's own candidate list, all gates,
// random rolls, budgets and orders. Only the return of one comparison may
// change. Never pass an object outside the selecting fleet's original call.
namespace frontier {
using Pick = const void* (*)(void*, const void*, const void*, Word);
using Open = Address (*)(const void*, const void*, Address, void*);
using Check = Word (*)(const void*, const void*, const void*);
inline constinit Pick stockPick{};
inline constinit Open stockOpen{};
inline constinit Check stockLast{};

inline const void* resolve(Address table, Word id, Word handle, Address type) noexcept {
    if (id == UINT32_MAX) return nullptr;
    const auto* pool = value<const void*>(reinterpret_cast<const void*>(base + table), 0);
    const Word index = id & 0xffffff;
    if (!pool || index >= value<Word>(pool, 32)) return nullptr;
    const auto* slots = value<const void*>(pool, 24);
    if (!slots) return nullptr;
    const auto* ptr = value<const void*>(slots, Address(index)*16 + 8);
    return matches(ptr, type) && value<Word>(ptr, handle) == id ? ptr : nullptr;
}

struct Marks : growth243::Perception {
    Word slots{}, peers{};
    bool started{}, campaign{}, retired{}, bill{}, bound{}, enacted{};
    bool edge{}, guide{}, stellar{}, danger{};
    bool approved() const noexcept {
        return started && campaign && !retired && stellar && !danger &&
               slots && !(slots & (slots-1));
    }
};

inline Marks marks(const void* owner, bool system, bool peerOnly=false) noexcept {
    const auto ids = value<View>(owner, (system ? 0x6b0 : 0x1e20) + 16);
    const auto names = value<View>(reinterpret_cast<const void*>(base + layout::flagNames), 8);
    if (!ids.valid(8192) || !names.valid(65535)) return {};
    Marks m;
    for (Word i = 0; i < ids.count; ++i) {
        const auto index = value<std::uint16_t>(ids.data, 2U*i);
        if (index >= names.count) return {};
        const auto* raw = static_cast<const char*>(names.data) + 40U*index;
        const auto len = static_cast<unsigned char>(raw[23]);
        if (len > 22) continue;
        if (raw[len]) return {};
        const std::string_view key(raw, len);
        if (len == 22 && key[5] == '_' && policy::Run::parse(key.substr(6)) == expectedRun) {
            const auto slot = alphabet.find(key[4]);
            if (slot == alphabet.npos) continue;
            const auto tag = surveyTrial ? (frontierChange ? "shvt" : "shvc")
                           : claimTrial ? (frontierChange ? "shxt" : "shxc")
                                        : (frontierChange ? "shbt" : "shbc");
            const Word bit=Word(1)<<slot;
            if (key.starts_with(tag)) m.slots |= bit;
            if (claimTrial && key.starts_with("shxp")) m.peers |= bit;
            if (!claimTrial && !peerOnly) m.note(key.substr(0,4),bit,system);
        }
        if (system || peerOnly) continue;
        m.started |= key == "sh_start";
        m.campaign |= key == "sh_campaign_028";
        m.retired |= key == "sh_retired";
        m.edge |= key == "sh_aim31_edge";
        m.guide |= key == (claimTrial ? "sh_site63_guide_claim" : "sh_site63_guide_post");
        m.bill |= key == "sh_bill_claim";
        m.bound |= key == "sh_claim70_bound";
        m.enacted |= key == "sh_bill44_enacted";
        m.stellar |= key == "sh_stellar79";
        m.danger |= key == "sh_defend" || key == "sh_military_call" ||
                    key == "sh166_push" || key == "sh166_save" ||
                    key == "sh_course48_stalled" || key == "sh_stage48_recover";
    }
    return m;
}

struct Round {
    const void* country{};
    const void* current{};
    std::array<const void*,64> candidates{};
    Word finalist{};
    bool ambiguous{};
};
inline constinit thread_local Round* round{};
struct Scope {
    Round* saved;
    explicit Scope(Round* r) noexcept : saved(round) { round = r; }
    Scope(const Scope&) = delete;
    ~Scope() { round = saved; }
};

inline const void* lookup(const void* planet) noexcept {
    if (!matches(planet, layout::planet) ||
        resolve(layout::planetPool, value<Word>(planet, 24), 24, layout::planet) != planet)
        return nullptr;
    return resolve(layout::systemPool, value<Word>(planet, 80), 8, layout::systemTable);
}

__attribute__((noinline)) inline Address opening(const void* orbital, const void* country,
                                               Address kind, void* why) {
    const auto result = stockOpen(orbital, country, kind, why);
    auto* r = round;
    if (!r || reinterpret_cast<Address>(__builtin_extract_return_addr(__builtin_return_address(0)))
              != base + layout::outpostOpenReturn) return result;
    r->current = nullptr;
    if (country != r->country || kind != 10 || why || !matches(orbital,layout::orbital)) {
        r->ambiguous = true;
        return result;
    }
    const auto* planet = reinterpret_cast<const void*>(reinterpret_cast<Address>(orbital)-32);
    const auto* system = lookup(planet);
    if (!system) {
        r->ambiguous = true;
        return result;
    }
    if (Word(result)) r->current=planet;
    return result;
}

__attribute__((noinline)) inline Word last(const void* a, const void* b, const void* c) {
    const auto result = stockLast(a,b,c);
    auto* r = round;
    if (!r || reinterpret_cast<Address>(__builtin_extract_return_addr(__builtin_return_address(0)))
              != base + layout::outpostLastReturn) return result;
    // The second check is after the engine's optional high-priority
    // filter. A rejected candidate never enters the comparison.
    if (!r->current) r->ambiguous = true;
    if (r->current && result) {
        if (r->finalist < r->candidates.size()) r->candidates[r->finalist++] = r->current;
        else r->ambiguous = true;
    }
    r->current = nullptr;
    return result;
}

inline void missed(Word bit, const char* why) noexcept {
    if (!(skipMask.fetch_or(1u << bit) & (1u << bit)))
        record("SH_SITE pass=%s", why);
}

#include "outpost_choice.inc"

__attribute__((noinline)) inline const void* pick(void* minister, const void* fleet,
                                                  const void* job, Word mode) {
    const auto from = __builtin_extract_return_addr(__builtin_return_address(0));
    auto stock = [&] { return stockPick(minister,fleet,job,mode); };
    // The next assignment in this batch cannot inherit an earlier receipt.
    if (!round && !claimTrial && !surveyTrial) actions::decisionTick=0;
    if (round) {
        round->ambiguous = true;
        Scope hide(nullptr);
        return stock();
    }
    if (!accepting() || !frontierTrial || evidence243::done()) return stock();
    const auto tick = activeBatch.load();
    const auto pass = [&](Word bit,const char* why) { missed(bit,why); return stock(); };
    if (!tick) return pass(0,"outside_batch");
    if (mode || reinterpret_cast<Address>(from) != base+layout::outpostPickReturn)
        return pass(1,"other_job");
    if (!matches(fleet,layout::fleetTable)) return pass(2,"fleet_type");
    const Word payer = value<Word>(fleet,0x438);
    const auto* country = resolve(layout::countryPool,payer,mt::kCountryHandleOffset,layout::country);
    if (!country || value<Word>(country,mt::kCountryWarsCntOffset)) return pass(3,"owner_or_war");
    const auto auth = marks(country,false);
    if (!auth.slots) return pass(4,"no_local_view");
    if (!auth.approved()) return pass(5,"cancelled_or_competing");
    Round r{country};
    const void* original;
    {
        Scope scope(&r);
        original = stock();
    }
    return decide(r,auth,original,fleet,payer,tick);
}

// Separate trial. Preserve refusal, stale claims and the base game's
// eligibility and payment path. No direct change to claims or diplomacy.
using Score = std::int64_t (*)(const void*, const void*);
inline constinit Score stockScore{};
__attribute__((noinline)) inline std::int64_t claim(const void* ai, const void* system) {
    const auto raw = stockScore(ai,system);
    const auto tick = activeBatch.load();
    if (!claimTrial || !accepting() || !tick || claimed.test() ||
        reinterpret_cast<Address>(__builtin_extract_return_addr(__builtin_return_address(0)))
            != base+layout::claimReturn) return raw;
    if (!matches(ai,layout::countryAI) || !matches(system,layout::systemTable)) {
        missed(6,"claim_type");
        return raw;
    }
    const auto slot = marks(system,true).slots;
    if (!slot) { missed(7,"claim_unmarked"); return raw; }
    const auto actor = value<Word>(ai,mt::kAiCountryHandleOffset);
    const auto* self = resolve(layout::countryPool,actor,mt::kCountryHandleOffset,layout::country);
    if (!self || value<Word>(self,mt::kCountryWarsCntOffset)) return raw;
    const auto auth = marks(self,false);
    if (!(auth.slots & slot) || (auth.slots & (auth.slots-1)) ||
        !auth.started || !auth.campaign || auth.retired ||
        !auth.stellar || !auth.edge || !auth.guide || auth.danger || !auth.bill ||
        !auth.bound || !auth.enacted) { missed(8,"claim_unapproved"); return raw; }
    // Check only the script's ownership witness. A new sovereign must
    // never inherit this decision, even if it now controls the same star.
    const auto owner = value<Word>(system,0x1628);
    const auto* peer = resolve(layout::countryPool,owner,mt::kCountryHandleOffset,layout::country);
    if (!peer || owner==actor || !(marks(peer,false,true).peers & auth.slots)) {
        missed(9,"claim_owner_changed"); return raw;
    }
    constexpr std::int64_t scale = 100000;
    if (raw < scale || raw > 1000000*scale) { missed(10,"claim_no_positive_score"); return raw; }
    // Whole-point increments survive the conversion to integer demand.
    // Limit a single preference to 25 percent (minimum 1, maximum 10).
    auto points = raw / (4*scale);
    points = points < 1 ? 1 : points > 10 ? 10 : points;
    if (claimed.test_and_set()) return raw;
    if (frontierChange && !spendTrial()) { missed(11,"claim_permit"); return raw; }
    if (!accepting() || activeBatch.load()!=tick) return raw;
    const auto adjusted = frontierChange ? raw + points*scale : raw;
    actions::decisionTick = tick;
    record("SH_CLAIM mode=%s run=%llu tick=%llu slot=%c country=%u system=%u old=%lld returned=%lld",
           frontierChange ? "once" : "control",static_cast<unsigned long long>(expectedRun),tick,
           alphabet[__builtin_ctz(auth.slots)],actor,value<Word>(system,8),
           static_cast<long long>(raw),static_cast<long long>(adjusted));
    return adjusted;
}
} // namespace frontier
