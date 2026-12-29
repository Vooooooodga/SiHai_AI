// Collect only the options which passed both engine checks. Do not let
// the prior national plan or a specific ship name nominate the winner.
__attribute__((noinline)) inline const void* decide(const Round& r, const Marks& auth,
        const void* original, const void* fleet, Word payer, unsigned long long tick) {
    auto stay=[&](Word bit,const char* why){ missed(bit,why); return original; };
    if (r.ambiguous) return stay(6,"ambiguous");
    if (r.finalist<2) return stay(7,"few_eligible");
    const auto slot=auth.slots;
    const auto persona=auth.posture(slot);
    const auto ship=value<Word>(fleet,0x30);
    growth243::Ballot<growth243::Outpost,64> ballot;
    std::array<unsigned,64> receipts{};
    Word old=UINT32_MAX;
    for (Word i=0;i<r.finalist;++i) {
        const auto* planet=r.candidates[i];
        const auto* star=lookup(planet);
        if (!star) return stay(8,"invalid_system");
        const auto id=value<Word>(star,8);
        if (planet==original) old=id;
        const auto facts=marks(star,true);
        if (!(facts.seen&slot)) continue;
        if (!ballot.add(id,facts.geography(slot),i,persona)) return stay(9,"ambiguous_view");
        receipts[i]=facts.receipt(slot);
    }
    if (original && old==UINT32_MAX) return stay(10,"untracked_original");
    const auto* leader=ballot.winner();
    if (!leader) return stay(11,"few_visible");
    const auto* selected=r.candidates[leader->source];
    if (frontierChange) {
        if (!original) return stay(12,"no_execution");
        if (ballot.size!=r.finalist) return stay(13,"incomplete_view");
        if (ballot.tied()) return stay(14,"tie");
        if (selected==original) return stay(15,"same_choice");
    }
    const auto still=marks(r.country,false);
    const auto* target=lookup(selected);
    if (!target || value<Word>(target,8)!=leader->system ||
        marks(target,true).geography(slot)!=leader->view ||
        !still.approved() || still.slots!=slot || still.posture(slot)!=persona ||
        value<Word>(r.country,mt::kCountryWarsCntOffset) || value<Word>(fleet,0x438)!=payer ||
        resolve(layout::countryPool,payer,mt::kCountryHandleOffset,layout::country)!=r.country ||
        resolve(layout::fleetPool,ship,0x30,layout::fleetTable)!=fleet)
        return stay(16,"stale");
    if (!evidence243::take(slot,tick) || !accepting() || activeBatch.load()!=tick) return original;
    const void* result=frontierChange ? selected : original;
    unsigned tag=0;
    for (Word i=0;i<r.finalist;++i)
        if (r.candidates[i]==result) tag=receipts[i];
    actions::decisionTick=tick;
    growthReceipt(ballot,tick,slot,payer,ship,persona,old,
                  frontierChange ? leader->system : old, result ? value<Word>(result,24) : UINT32_MAX,
                  r.finalist,tag);
    return result;
}
