#pragma once

// SiHai-owned C++ types, NOT the ABI or object layout of the game.
// One order per postwar decision, synchronous use on the simulation thread.
#include <array>
#include <cstdint>
#include <span>
#include <string_view>

namespace sihai::navy {
using Id = std::uint64_t; // generation aware; the adapter must map invalid ids to zero

struct Mandate {
    Id session{}, country{}, fleet{}, formation{}, loss{}, design{};
    std::uint32_t issued{};  // absolute game day, never wall time
    bool operator==(const Mandate&) const = default;
};

struct Line {
    Id design{};
    std::uint32_t wanted{}, present{}, building{}, inbound{};
    std::string_view shipSize{}; // native design's ship size key
};

struct Cost {
    Id resource{};
    std::int64_t available{}, reserved{}, price{};  // same native fixed-point units
};

// RC26. These are the names used by the *generated* collection. A reader
// must evaluate country triggers with that country as ROOT. For sh156_home,
// count all qualifying fleets and return the id only for a unique match.
enum class Fact : std::uint8_t { unknown, no, yes };
inline constexpr std::array<std::string_view, 3> countryTriggers{
    "sh_028_active", "sh135_build_alloys", "sh135_build_food"
};
inline constexpr std::string_view homeTrigger = "sh156_home";
inline constexpr std::array<std::string_view, 5> requireFlags{
    "sh_refit28_lock", "sh_refit28_build", "sh_refit28_watch",
    "sh_refit64_typed", "sh156_accept"
};
inline constexpr std::array<std::string_view, 5> excludeFlags{
    "sh_refit28_due", "sh_refit28_upgrade", "sh_refit141_pair",
    "sh_refit28_launch", "sh156_pending"
};
inline constexpr std::string_view lossPrefix = "sh_refit64_lost_";
inline constexpr std::array<std::string_view, 18> families{
    "corvette", "frigate", "destroyer", "cruiser", "battleship", "titan",
    "bio_titan", "mauler", "weaver", "harbinger", "stinger",
    "cosmo_crisis_destroyer", "cosmo_crisis_battlecruiser", "cosmo_crisis_titan",
    "cosmo_crisis_mauler", "cosmo_crisis_weaver", "cosmo_crisis_harbinger",
    "cosmo_crisis_stinger"
};
struct Policy {
    std::array<Fact, countryTriggers.size()> triggers{};
    std::array<Fact, requireFlags.size()> required{};
    std::array<Fact, excludeFlags.size()> excluded{};
    std::array<Fact, families.size()> lost{}; // country flag lossPrefix + family
    Id uniqueHome{};
};

// A view must be from the current tick and cease to be used before submitting.
// Unconfirmed values cannot authorize an order. Do not reconstruct missing
// queues, prices, permissions or country ids from a log, a name or a save.
struct Review {
    Mandate current{};
    std::uint32_t day{};
    Id owner{}, controller{}, payer{}, templateFleet{};
    bool singlePlayer{}, nonIronman{}, computerControlled{}, ordinaryIndependent{};
    bool peacetime{}, noEmergency{};
    Policy policy{};
    bool ordinaryMilitaryFleet{}, underCommandLimit{}, navalRoom{};
    bool yardAvailable{}, engineAllows{}, completeRoster{}, completeCosts{};
    bool previousAttemptExcluded{};  // including a load within this mandate
    std::span<const Line> ships{};
    std::span<const Cost> costs{};
};

enum class Result {
    noMandate, oldMandate, wrongActor, interrupted, unsuitable, insufficientEvidence,
    noVacancy, ambiguous, inProgress, noFunds, unavailable, ready,
    duplicate, wrongContext, declined, submitted, unknown
};

[[nodiscard]] Result assess(const Mandate&, const Review&) noexcept;

// The game-facing implementation must compare the mandate and live objects
// again, consume the single-use grant durably and use the normal, paid
// reinforce command. Only that implementation can certify submission.
enum class Send { unknown, declined, submitted };
struct Submission {
    Send state{};
    Id command{}; // an engine-confirmed request identity, not a country or a day
};
struct Host {
    virtual bool ownerThread() const noexcept = 0;
    virtual Review read(const Mandate&) noexcept = 0;
    virtual Submission submitOnce(const Mandate&, std::uint32_t day) noexcept = 0;
protected:
    ~Host() = default;
};

// Held by value for one decision. No heap, timers, globals or cached engine pointers.
struct Receipt;
enum class Stage;
class Replacement final {
    Mandate mandate_;
    bool spent_{};
    Id command_{};
public:
    explicit Replacement(Mandate key) noexcept : mandate_(key) {}
    Replacement(const Replacement&) = delete;
    Replacement& operator=(const Replacement&) = delete;
    [[nodiscard]] Result tryOnce(Host&) noexcept;
    [[nodiscard]] Stage receiptStage(const Receipt&) const noexcept;
};

// Only direct, linked callbacks qualify. A simultaneous change to national
// stocks or another completion of the same hull family is not a receipt.
struct Receipt {
    Mandate mandate{};
    Id command{}, order{}, yard{}, payer{}, orderDesign{}, orderFleet{};
    Id ship{}, shipDesign{}, shipOwner{}, shipController{}, assignedFleet{};
    std::uint32_t quantity{};
    bool confirmedNewOrder{}, paymentSettled{}, completed{}, rosterConfirmed{};
};
enum class Stage { unrelated, unverified, queued, paid, built, joined };
} // namespace sihai::navy
