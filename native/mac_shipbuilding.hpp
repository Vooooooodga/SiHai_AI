#pragma once
#include "mac_reinforcement.hpp"
#include "mobilization.hpp"
#include <optional>
#include <pthread.h>

namespace sihai::navy::mac {
struct InteriorMinister;
struct Implementation;
struct Queue;
struct ShipSize;

namespace domestic {
// These refer to the generated RC29 collection. Resolve the trigger in
// the real country scope, not by treating its name as a flag.
inline constexpr std::string_view mobilization = "sh166_alloy_push";
inline constexpr std::string_view deadline = "sh166_deadline";
namespace policy = ::sihai::navy::mobilization;
using policy::conflicts;

// Exactly one domestic design. All ids use key().
struct Selection {
    Id session{}, decision{}, country{}, design{}, yard{}, queue{}, size{}, alloy{};
    std::uint32_t stage{};
    bool operator==(const Selection&) const = default;
};

// Own the approved quote from the decision, independently of the live task.
// Include every resource, even free ones. prices[resource key - 1] uses raw
// fixed-point units. Day zero is valid, an absent approval day is not.
struct Authorization {
    Selection selection{};
    policy::Purpose purpose{policy::Purpose::none};
    std::optional<std::uint32_t> day{};
    std::size_t resourceCount{};
    std::array<std::int64_t, maxItems> prices{};
    // Set only after a complete country flag read at approval. A defensive
    // authorization includes the one-day controller and selection stamp.
    std::optional<policy::Context> approvedContext{};
};

// Borrowed in one exclusive AI planning task. A producer must establish
// that this opportunity belongs to SiHai before vanilla submission and
// that it will not also be posted by the normal planner. No cross-tick use.
struct Opportunity {
    InteriorMinister& minister;
    const Implementation& design;
    const Queue& queue;
    const ShipSize& size;
    // Read these and costs independently from the current planning task.
    Selection current{};
    policy::Decision motive{};
    std::optional<std::uint32_t> currentDay{};
    pthread_t ownerThread{};
    int trialDirectory{-1};
    bool exclusiveAiTask{}, singlePlayer{}, nonIronman{}, independentComputerEmpire{};
    bool yardAndQueueVerified{}, navalRoom{}, noOtherSubmission{}, completeCosts{};
    Fact active{}, withinDeadline{};
    std::array<Fact, conflicts.size()> incompatible{};
    std::string_view sizeName{};
    std::span<const Cost> costs{};
    // Independent current read. Leave absent on partial observations.
    std::optional<policy::Context> currentContext{};
};

enum class Status {
    context, unsupported, mandate, country, policy, design, yard, demand, funds,
    payload, eligibility, quoteMismatch, accountChanged, competing, permission, unconfirmed, aiPending
};

// No engine object escapes. Preserve the two different pending-list
// outcomes even if the game returned without adding either command.
struct Report {
    Status status{Status::context};
    std::int32_t wanted{};
    std::uint32_t before{}, after{};
    bool attempted{}, prefixIntact{}, shipPending{}, adjustmentPending{};
};

[[nodiscard]] Report submitOne(const Authorization&, const Opportunity&) noexcept;
} // namespace domestic
} // namespace sihai::navy::mac
