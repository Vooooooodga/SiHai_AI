// Same identifiers on all rows, so a partial log or mixed threads cannot be
// mistaken for a matched decision. A receipt does not mean an order succeeded.
namespace growth243 = ::sihai::growth;
namespace frontier { inline constexpr std::string_view alphabet{"0123456789abcdefghijklmnopqrstuv"}; }
namespace evidence243 {
// Keep control comparisons representative of more than one early country.
// One comparison per observer per batch and at most 256 per control run.
// This only bounds instrumentation. No control call changes a game result.
inline constinit std::array<std::atomic<unsigned long long>,32> last{};
inline constinit std::atomic<unsigned> count{};
inline bool done() noexcept {
    return frontierChange ? claimed.test() : count.load()>=256;
}
inline bool take(Word slot, unsigned long long tick) noexcept {
    if (!accepting() || !tick || activeBatch.load()!=tick || !slot || (slot&(slot-1))) return false;
    if (frontierChange) return !claimed.test_and_set() && spendTrial();
    return !done() && last[__builtin_ctz(slot)].exchange(tick)!=tick && count.fetch_add(1)<256;
}
}
template<class B>
inline void growthReceipt(const B& ballot, unsigned long long tick, Word slot, Word actor,
                          Word ship, unsigned persona, Word original, Word result, Word subject,
                          unsigned total, unsigned site=0) {
    const auto run=static_cast<unsigned long long>(expectedRun);
    const char label=frontier::alphabet[__builtin_ctz(slot)];
    for (std::size_t i=0;i<ballot.size;++i) {
        const auto& o=ballot.rows[i];
        record("SH_GROW option=%u tick=%llu run=%llu slot=%c country=%u fleet=%u "
               "rank=%u own=%u open=%u traits=%u value=%d",
               o.system,tick,run,label,actor,ship,unsigned(i+1),
               o.view.own,o.view.open,o.view.traits,o.score);
    }
    record("SH_GROW choice=%s tick=%llu run=%llu slot=%c country=%u fleet=%u "
           "count=%u persona=%u original=%u leader=%u result=%u subject=%u total=%u complete=%u site=%u",
           frontierChange?"rule":"control",tick,run,label,actor,ship,
           unsigned(ballot.size),persona,original,ballot.winner()->system,result,subject,
           total,unsigned(ballot.size==total),site);
}
