#pragma once
#include "mac_reinforcement.hpp"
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
inline constexpr std::array<std::string_view, 5> conflicts{
    "sh166_save", "sh_refit28_build", "sh_refit28_upgrade",
    "sh_refit28_due", "sh_refit28_watch"
};

// Approval for exactly one domestic design, not a loss or fleet template.
// All ids use key(). Day is the game day of this approval, not the first
// day of the potentially much longer mobilization.
struct Authorization {
    Id session{}, decision{}, country{}, design{}, yard{}, queue{}, size{}, alloy{};
    std::uint32_t day{}, stage{};
    bool operator==(const Authorization&) const = default;
};

// Borrowed in one exclusive AI planning task. A producer must establish
// that this opportunity belongs to SiHai before vanilla submission and
// that it will not also be posted by the normal planner. No cross-tick use.
struct Opportunity {
    InteriorMinister& minister;
    const Implementation& design;
    const Queue& queue;
    const ShipSize& size;
    Authorization current{};
    pthread_t ownerThread{};
    int trialDirectory{-1};
    bool exclusiveAiTask{}, singlePlayer{}, nonIronman{}, independentComputerEmpire{};
    bool yardAndQueueVerified{}, navalRoom{}, noOtherSubmission{}, completeCosts{};
    Fact active{}, withinDeadline{};
    std::array<Fact, conflicts.size()> incompatible{};
    std::string_view sizeName{};
    std::span<const Cost> costs{};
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
