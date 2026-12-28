#include "replacement.hpp"
#include <algorithm>

namespace sihai::navy {
namespace {
constexpr std::uint32_t budgetDays = 90;  // sihaiwater.282, sh_refit28_build

bool valid(const Mandate& m) noexcept {
    return m.session && m.country && m.fleet && m.formation && m.loss && m.design;
}

Result checkPolicy(const Policy& policy, Id fleet, std::string_view& family) noexcept {
    const auto [active, alloy, food] = policy.triggers;
    if (active == Fact::unknown || alloy == Fact::unknown || food == Fact::unknown)
        return Result::insufficientEvidence;
    if (active != Fact::yes || alloy == food || policy.uniqueHome != fleet)
        return Result::interrupted;
    for (const auto f : policy.required)
        if (f != Fact::yes) return f == Fact::no ? Result::interrupted : Result::insufficientEvidence;
    for (const auto f : policy.excluded)
        if (f != Fact::no) return f == Fact::yes ? Result::interrupted : Result::insufficientEvidence;
    for (std::size_t i = 0; i < families.size(); ++i) {
        if (policy.lost[i] == Fact::no) continue;
        if (policy.lost[i] != Fact::yes) return Result::insufficientEvidence;
        if (!family.empty()) return Result::ambiguous;
        family = families[i];
    }
    return family.empty() ? Result::insufficientEvidence : Result::ready;
}

bool matches(std::string_view family, std::string_view size) noexcept {
    // Only the first growth stage can be a new ship of a staged bio design.
    if (family == "mauler" || family == "weaver" || family == "harbinger" || family == "stinger")
        return size.starts_with(family) && size.substr(family.size()) == "_stage_1";
    return size == family;
}

template<typename Row, typename Key>
bool distinct(std::span<const Row> rows, Key field) noexcept {
    for (std::size_t i = 0; i < rows.size(); ++i) {
        const auto id = rows[i].*field;
        if (!id) return false;
        for (std::size_t j = 0; j < i; ++j)
            if (rows[j].*field == id) return false;
    }
    return true;
}

// An insertion may change position within a queue. Removing just the new
// item must restore the entire old sequence, with no reuse or duplicates.
Stage checkInsertion(const Receipt& r) noexcept {
    const auto& change = *r.insertion;
    if (!change.complete || !change.day || !change.request || !change.dispatchedCommand ||
        !change.queue || !change.returnedOrder || change.after.size() > maxItems ||
        change.before.size() >= maxItems) return Stage::unverified;
    if (change.request != r.request || change.dispatchedCommand != r.command ||
        change.queue != r.actual.constructionQueue || change.returnedOrder != r.order ||
        change.after.size() != change.before.size() + 1) return Stage::conflicting;
    std::size_t read = 0;
    for (std::size_t i = 0; i < change.after.size(); ++i) {
        const Id entry = change.after[i];
        if (!entry) return Stage::unverified;
        for (std::size_t j = 0; j < i; ++j)
            if (change.after[j] == entry) return Stage::conflicting;
        if (entry == r.order) continue;
        if (read == change.before.size() || change.before[read] != entry)
            return Stage::conflicting;
        ++read;
    }
    return read == change.before.size() ? Stage::queued : Stage::conflicting;
}

Stage checkPayment(const Receipt& r, std::uint32_t queued,
                   std::span<const Charge> approved) noexcept {
    const auto& p = *r.payment;
    if (!p.complete || !p.session || !p.request || !p.command || !p.queue ||
        !p.order || !p.payer || !p.posting || !p.day || p.debits.empty() ||
        p.debits.size() > maxItems) return Stage::unverified;
    if (p.session != r.mandate.session || p.request != r.request || p.command != r.command ||
        p.queue != r.actual.constructionQueue || p.order != r.order || p.payer != r.payer ||
        *p.day < queued || *p.day > *r.observedDay || *p.day - r.mandate.issued >= budgetDays ||
        p.debits.size() != approved.size() || !distinct(p.debits, &Charge::resource))
        return Stage::conflicting;
    for (const auto& debit : p.debits)
        if (std::find(approved.begin(), approved.end(), debit) == approved.end())
            return Stage::conflicting;
    return Stage::paid;
}

Stage checkRoster(const Receipt& r) noexcept {
    if (!r.roster || !r.assignedFleet) return Stage::unverified;
    const auto& home = *r.roster;
    if (!home.complete || !home.day || !home.session || !home.country ||
        !home.formation || !home.fleet || home.members.size() > maxItems)
        return Stage::unverified;
    if (home.session != r.mandate.session || home.country != r.mandate.country ||
        home.formation != r.mandate.formation || home.fleet != r.mandate.fleet ||
        r.assignedFleet != home.fleet || *home.day < *r.completionDay ||
        *home.day > *r.observedDay) return Stage::conflicting;
    bool present = false;
    for (std::size_t i = 0; i < home.members.size(); ++i) {
        const auto member = home.members[i];
        if (!member) return Stage::unverified;
        const auto earlier = home.members.first(i);
        if (std::find(earlier.begin(), earlier.end(), member) != earlier.end())
            return Stage::conflicting;
        present |= member == r.ship;
    }
    return present ? Stage::joined : Stage::conflicting;
}
}

Result assess(const Mandate& m, const Review& r) noexcept {
    if (!valid(m)) return Result::noMandate;
    if (m != r.current || r.day < m.issued || r.day - m.issued >= budgetDays)
        return Result::oldMandate;
    if (!r.singlePlayer || !r.nonIronman || !r.computerControlled || !r.ordinaryIndependent ||
        r.owner != m.country || r.controller != m.country || r.payer != m.country)
        return Result::wrongActor;
    if (!r.peacetime || !r.noEmergency) return Result::interrupted;
    std::string_view family;
    const auto policy = checkPolicy(r.policy, m.fleet, family);
    if (policy != Result::ready) return policy;
    if (!r.ordinaryMilitaryFleet || r.templateFleet != m.fleet ||
        !r.underCommandLimit || !r.navalRoom)
        return Result::unsuitable;
    if (!r.previousAttemptExcluded || !r.completeRoster || r.ships.empty() ||
        r.ships.size() > maxItems || !distinct(r.ships, &Line::design))
        return Result::insufficientEvidence;

    // A fleet-wide operation can fill more than one design. Never issue it
    // on the strength of a single observed casualty alone.
    bool one = false, survivors = false;
    for (const auto& line : r.ships) {
        if (line.inbound || line.building) return Result::inProgress;
        survivors |= line.present != 0;
        if (line.present > line.wanted) return Result::ambiguous;
        const auto gap = line.wanted - line.present;
        if (gap == 0) continue;
        if (line.shipSize.empty()) return Result::insufficientEvidence;
        if (one || gap != 1 || line.design != m.design || !matches(family, line.shipSize))
            return Result::ambiguous;
        one = true;
    }
    if (!survivors) return Result::unsuitable;
    if (!one) return Result::noVacancy;
    if (!r.yardAvailable || !r.engineAllows) return Result::unavailable;
    const auto& p = r.plan;
    if (p.item == Item::unknown || !p.yard || !p.constructionQueue)
        return Result::insufficientEvidence;
    if (p.country != m.country) return Result::wrongActor;
    if (p.item != Item::reinforcement || p.formation != m.formation ||
        p.design != m.design || p.quantity != 1) return Result::unsuitable;
    if (!r.completeCosts || r.costs.empty() || r.costs.size() > maxItems ||
        !distinct(r.costs, &Cost::resource)) return Result::insufficientEvidence;
    bool paid = false;
    for (const auto& item : r.costs) {
        if (item.price < 0 || item.reserved < 0) return Result::insufficientEvidence;
        if (item.available < item.reserved || item.available - item.reserved < item.price)
            return Result::noFunds;
        paid |= item.price > 0;
    }
    return paid ? Result::ready : Result::insufficientEvidence;
}

Result Replacement::tryOnce(Host& host) noexcept {
    if (!valid(mandate_)) return Result::noMandate;
    if (!host.ownerThread()) return Result::wrongContext;
    if (spent_) return Result::duplicate;
    spent_ = true;  // before any read or command capable of re-entry
    {
        const auto view = host.read(mandate_);
        const auto why = assess(mandate_, view);
        if (why != Result::ready) return why;
        submittedDay_ = view.day;
        plan_ = view.plan;
        for (const auto& cost : view.costs)
            if (cost.price > 0) approved_[count_++] = {cost.resource, cost.price};
    }
    const auto sent = host.submitOnce(mandate_, submittedDay_, plan_, {approved_.data(), count_});
    if (sent.state == Send::declined) return Result::declined;
    if (sent.state != Send::aiPending || !sent.request) return Result::unknown;
    request_ = sent.request;
    return Result::aiPending;
}

Stage Replacement::receiptStage(const Receipt& r) noexcept {
    if (!request_ || request_ != r.request || mandate_ != r.mandate) return Stage::unrelated;
    if (!r.sequence || r.sequence <= sequence_) return Stage::unverified;
    sequence_ = r.sequence; // even an incomplete observation supersedes older ones
    if (!r.observedDay) return Stage::unverified;
    if (*r.observedDay < submittedDay_ || (observedDay_ && *r.observedDay < *observedDay_))
        return Stage::conflicting;
    // Even an incomplete receipt dates this observation of the request.
    // Do not let a later sequence silently return to an earlier game day.
    observedDay_ = r.observedDay;
    if (!r.command || !r.order) return Stage::unverified;
    if (r.actual != plan_ || r.payer != mandate_.country || r.orderFleet != mandate_.fleet ||
        (command_ && command_ != r.command) || (order_ && order_ != r.order))
        return Stage::conflicting;
    if (!order_ && !r.insertion) return Stage::unverified;
    auto queued = queuedDay_;
    if (r.insertion) {
        const Stage verified = checkInsertion(r);
        if (verified != Stage::queued) return verified;
        queued = *r.insertion->day;
        if (queued < submittedDay_ || queued > *r.observedDay ||
            queued - mandate_.issued >= budgetDays || (order_ && queued != queuedDay_))
            return Stage::conflicting;
    }
    if (r.payment) {
        const Stage verified = checkPayment(r, queued, {approved_.data(), count_});
        if (verified != Stage::paid) return verified;
        if (posting_ && (posting_ != r.payment->posting || paidDay_ != *r.payment->day))
            return Stage::conflicting;
    } else if (posting_ || r.completed) return Stage::unverified;

    if (!r.completed && (ship_ || r.completionDay || r.completedOrder || r.ship || r.shipDesign ||
                         r.shipOwner || r.shipController || r.rosterConfirmed || r.assignedFleet || r.roster))
        return Stage::conflicting;
    if (r.completed) {
        if (!r.completionDay || !r.completedOrder || !r.ship || !r.shipDesign || !r.shipOwner || !r.shipController)
            return Stage::unverified;
        // Construction and delivery may outlive the 90-day purchase grant.
        if (*r.completionDay < *r.payment->day || *r.completionDay > *r.observedDay ||
            r.completedOrder != r.order || r.shipDesign != mandate_.design ||
            r.shipOwner != mandate_.country || r.shipController != mandate_.country ||
            (ship_ && (r.ship != ship_ || *r.completionDay != completedDay_)))
            return Stage::conflicting;
        if (r.rosterConfirmed) {
            const Stage verified = checkRoster(r);
            if (verified != Stage::joined) return verified;
            if (rosterDay_ && *r.roster->day < *rosterDay_) return Stage::conflicting;
        } else if (r.roster || rosterDay_) return Stage::conflicting;
    }

    // A malformed later stage must not establish any of the order identities.
    queuedDay_ = queued;
    command_ = r.command;
    order_ = r.order;
    if (!r.payment) return Stage::queued;
    posting_ = r.payment->posting;
    paidDay_ = *r.payment->day;
    if (!r.completed) return Stage::paid;
    ship_ = r.ship;
    completedDay_ = *r.completionDay;
    if (!r.rosterConfirmed) return Stage::built;
    rosterDay_ = r.roster->day;
    return Stage::joined;
}
} // namespace sihai::navy
