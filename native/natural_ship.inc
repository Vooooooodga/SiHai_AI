// Included only inside sihai::batch in the opt-in Mac build.
// The host supplies this particular empire's winning ship proposal. No
// second planner, parallel scan for a different payer, or synthetic order.
using OrdinaryPost = void (*)(void*, const void*, const void*, Word);
inline constinit OrdinaryPost originalPost{};
inline constinit std::atomic<unsigned long long> activeBatch{};
inline constinit std::atomic<unsigned> skipMask{};
inline constinit std::atomic_flag firstWindow{};
// An unchanged purchase provides a control observation only. It neither
// authorizes a veto nor consumes the one permission to change a decision.
inline constinit std::atomic_flag controlSeen{};

// Bracket the original synchronous country dispatch. No AI object, queue
// or flag view is shared across worker threads or retained on return.
struct NaturalWindow {
    bool owner{};
    explicit NaturalWindow(unsigned long long tick) noexcept {
        unsigned long long idle{};
        owner = tick && naturalTrial && accepting() && !claimed.test() &&
                activeBatch.compare_exchange_strong(idle, tick);
        if (owner && !firstWindow.test_and_set()) record("SH_NATURAL window=%llu", tick);
    }
    NaturalWindow(const NaturalWindow&) = delete;
    ~NaturalWindow() { if (owner) activeBatch.store(0); }
};

// Only the first failing check of each kind is useful in a one-shot test.
// No denial here cancels or repeats a normal order.
inline void postNatural(void* minister, const void* ship, const void* yard, Word slot) {
    const auto post = [&] { originalPost(minister, ship, yard, slot); };
    const auto tick = activeBatch.load();
    if (!tick || !accepting() || claimed.test()) return post();
    const auto pass = [&](unsigned bit, const char* reason) {
        if (!(skipMask.fetch_or(1u << bit) & (1u << bit)))
            record("SH_NATURAL pass=%s tick=%llu", reason, tick);
        post();
    };
    if (!matches(minister, layout::minister) || !matches(ship, layout::implementation) ||
        !matches(yard, layout::yardQueue) || value<Word>(yard,44) != 0)
        return pass(0, "objects");
    const auto* ai = value<const void*>(minister, 8);
    if (!matches(ai, layout::countryAI) || interior(ai) != minister) return pass(1, "actor");
    const auto payer = value<Word>(ai, mt::kAiCountryHandleOffset);
    using Owner = const void* (*)(const void*);
    const auto* country = reinterpret_cast<Owner>(base + layout::ownerCountry)(ai);
    if (payer == UINT32_MAX || !matches(country, layout::country) ||
        value<Word>(country, mt::kCountryHandleOffset) != payer ||
        value<Word>(country, mt::kCountryWarsCntOffset)) return pass(2, "owner_or_war");
    const auto flags = readFlags(country, value<View>(reinterpret_cast<const void*>(base+layout::flagNames),8));
    if (!flags.valid || flags.naturalRun.invalid) return pass(3, "invalid_flags");
    if (!flags.naturalRun.id()) return pass(10, "unstamped");
    if (flags.naturalRun.id() != expectedRun) return pass(11, "wrong_session");
    if (!flags.stellar || !flags.context.start || !flags.context.campaign ||
        flags.context.retired || flags.subject) return pass(12, "ineligible_country");
    if (!flags.hold && controlSeen.test()) return post();

    // In the domestic list the raw ship size equals the slot. Federation
    // and community variants use a different owner type and a slot offset.
    const auto queue = value<Word>(yard, 8);
    const auto design = value<Word>(ship, 0x530);
    const auto stage = value<Word>(ship, 0x52c);
    using Valid = bool (*)(const void*);
    using Stage = const void* (*)(const void*, Word);
    if (queue == UINT32_MAX || design == UINT32_MAX || slot > INT32_MAX ||
        !reinterpret_cast<Valid>(base+layout::validDesign)(ship)) return pass(4, "design");
    const auto* model = reinterpret_cast<Owner>(base+layout::baseDesign)(ship);
    if (!matches(model, layout::design) || value<Word>(model,16) != design ||
        value<Word>(model,0x114) != 0 || stage >= value<Word>(model,44))
        return pass(5, "owner_type");
    const auto* variant = reinterpret_cast<Stage>(base+layout::stageAt)(model, stage);
    const auto* size = variant ? value<const void*>(variant,8) : nullptr;
    if (!matches(size, layout::size) || value<Word>(size,8) != slot)
        return pass(6, "other_navy");

    // The script confirms a live discretionary reserve today.
    // Never delay a baseline fleet, a threatened empire, an exposed actor,
    // a refit or a regular release. An unrelated pending action is fine.
    const auto& c = flags.context;
    const bool hold = flags.hold;
    if (hold && (!flags.save || !flags.deadline || !flags.expansion || flags.push))
        return pass(13, "reserve_changed");
    if (hold && (flags.otherConflict || flags.order || c.cast || !c.modeValid ||
                 !c.edge || c.alert || c.watching || c.priority || c.paused))
        return pass(14, "priority_changed");
    const auto prior = value<View>(ai, 0x540);
    std::array<const void*, 254> prefix{};
    if (!prior.valid(prefix.size())) return pass(7, "unknown_list");
    for (Word i=0; i<prior.count; ++i) {
        const auto* cmd = prior.item(i);
        if (!cmd) return pass(7, "unknown_list");
        prefix[i] = cmd;
        // Do not attribute an earlier same-queue proposal to our decision.
        if (matches(cmd, layout::queueCommand) && value<Word>(cmd,40) == payer &&
            value<Word>(cmd,44) == queue) return pass(8, "same_queue");
    }
    if (!accepting() || activeBatch.load() != tick || claimed.test()) return post();
    if (hold) {
        if (claimed.test_and_set()) return post();
        if (!spendTrial() || !accepting()) return pass(9, "permission_or_shutdown");
    } else if (controlSeen.test_and_set()) return post();
    const char* tag = hold ? "" : "control ";
    record("SH_NATURAL %sdecision=%s tick=%llu run=%llu country=%u design=%u stage=%u queue=%u "
           "slot=%u before=%u save=%u push=%u hold=%u",
           tag,hold ? "defer" : "forward", tick, static_cast<unsigned long long>(expectedRun),
           payer,design,stage,queue,slot,prior.count,unsigned(flags.save),unsigned(flags.push),
           unsigned(flags.hold));
    // The stock method makes the paired construction and demand update.
    // Omit both on defer. An ordinary purchase is forwarded exactly once.
    if (!hold) post();
    const auto after = value<View>(ai, 0x540);
    bool intact = after.valid(256) && after.count >= prior.count;
    for (Word i=0; intact && i<prior.count; ++i) intact = prefix[i] == after.item(i);
    const auto delta = intact ? pending(ai,payer,prior.count) : Pending{};
    const bool pair = !hold && delta.valid && delta.total == prior.count+2 &&
        delta.builds == 1 && delta.domesticPairs == 1 && delta.design == design &&
        delta.queue == queue && delta.slot == slot &&
        value<Word>(value<const void*>(after.item(prior.count),32),0x534) == stage;
    const char* result = pair ? "pending_pair" :
        delta.valid && delta.total == prior.count ? (hold ? "deferred" : "no_append") : "unconfirmed";
    record("SH_NATURAL %sresult=%s tick=%llu country=%u calls=%u after=%u intact=%u",
           tag,result,tick,payer,unsigned(!hold),after.count,unsigned(intact));
}
